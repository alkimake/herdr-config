import contextlib
import importlib.util
import io
import json
from pathlib import Path
import stat
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('installer', ROOT / 'install.py')
installer = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = installer
spec.loader.exec_module(installer)


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.config = self.root / 'config'
        self.bin = self.root / 'bin'
        self.backups = self.root / 'backups'

    def write(self, name, value):
        path = self.config / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))
        return path

    def deploy(self, profile=None):
        with contextlib.redirect_stdout(io.StringIO()):
            return installer.apply(installer.plan(self.config, self.bin, profile), self.backups)

    def test_fresh_install_and_idempotence(self):
        self.deploy()
        self.assertTrue((self.config / 'mods/vim-nav/main.js').is_file())
        self.assertTrue((self.config / 'layouts/main-vim.json').is_file())
        self.assertFalse((self.config / 'mods/vim-nav/gpui-kit.d.ts').exists())
        self.assertFalse((self.config / 'mods/vim-nav/jsconfig.json').exists())
        self.assertTrue((self.bin / 'freehand-herdr').stat().st_mode & stat.S_IXUSR)
        self.assertEqual(installer.plan(self.config, self.bin), [])
        self.assertIsNone(self.deploy())
        self.assertEqual(len(list(self.backups.iterdir())), 1)

    def test_merge_preserves_local_entries_and_state(self):
        self.write('settings.json', {'font_family':'Local Font', 'sounds':{'enabled':True, 'volume':0.2}})
        self.write('keys.json', {'global':{'local-key':'local.command'}})
        self.write('programs.json', {'programs':{'myagent':{'run':['myagent']}}})
        state = self.write('shared.json', {'sensitive':'local'})
        self.deploy()
        settings = json.loads((self.config/'settings.json').read_text())
        self.assertEqual(settings['font_family'], 'Local Font')
        self.assertEqual(settings['sounds'], {'enabled':False,'volume':0.2})
        self.assertIn('local-key', json.loads((self.config/'keys.json').read_text())['global'])
        self.assertIn('myagent', json.loads((self.config/'programs.json').read_text())['programs'])
        self.assertEqual(json.loads(state.read_text()), {'sensitive':'local'})
        self.assertFalse((self.config/'AGENTS.md').exists())
        self.assertFalse((self.config/'layouts/.state').exists())

    def test_backup_captures_previous_bytes_and_new_files(self):
        previous = self.write('settings.json', {'zoom':3})
        old = previous.read_bytes()
        backup = self.deploy()
        self.assertEqual((backup/'config/settings.json').read_bytes(), old)
        manifest = json.loads((backup/'manifest.json').read_text())
        self.assertTrue(any(row['target'].endswith('/freehand-herdr') and row['backup'] is None for row in manifest))

    def test_profile_wins(self):
        profile = self.root/'machine.json'
        profile.write_text(json.dumps({'settings.json':{'zoom':0.8}}))
        self.deploy(profile)
        self.assertEqual(json.loads((self.config/'settings.json').read_text())['zoom'], 0.8)

    def test_bad_existing_json_changes_nothing(self):
        self.config.mkdir()
        (self.config/'keys.json').write_text('broken')
        with self.assertRaises(ValueError):
            installer.plan(self.config,self.bin)
        self.assertFalse(self.bin.exists())
        self.assertFalse(self.backups.exists())
        self.assertFalse((self.config/'settings.json').exists())

    def test_profile_rejects_unmanaged_files(self):
        profile = self.root/'machine.json'
        profile.write_text('{"shared.json":{}}')
        with self.assertRaises(ValueError):
            installer.plan(self.config,self.bin,profile)

    def test_preserves_notes_and_is_repeatable(self):
        self.config.mkdir()
        (self.config/'AGENTS.local.md').write_text('My private local notes.\n')
        self.deploy()
        note = (self.config/'AGENTS.local.md').read_text()
        self.assertIn('My private local notes.',note)
        self.assertEqual(note.count(installer.BEGIN),1)
        self.assertEqual(installer.plan(self.config,self.bin),[])

    def test_rejects_linked_file_and_parent(self):
        real = self.root/'real'
        real.mkdir()
        self.config.symlink_to(real, target_is_directory=True)
        with self.assertRaises(ValueError):
            installer.plan(self.config,self.bin)
        self.config.unlink()
        self.config.mkdir()
        target = self.root/'settings.json'
        target.write_text('{}')
        (self.config/'settings.json').symlink_to(target)
        with self.assertRaises(ValueError):
            installer.plan(self.config,self.bin)

    def test_preserves_private_permissions(self):
        path = self.write('settings.json', {'zoom':3})
        path.chmod(0o600)
        self.deploy()
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_dry_run_writes_nothing(self):
        with contextlib.redirect_stdout(io.StringIO()):
            code=installer.main(['--dry-run','--config-dir',str(self.config),
                                 '--bin-dir',str(self.bin),'--backup-dir',str(self.backups),
                                 '--freehand-dir',str(self.root/'freehand')])
        self.assertEqual(code,0)
        self.assertFalse(self.config.exists())
        self.assertFalse(self.bin.exists())
        self.assertFalse(self.backups.exists())

    def test_freehand_hooks_preserve_config_and_are_idempotent(self):
        home = self.root/'freehand'
        home.mkdir()
        original = {'model':'my-model', 'mcp_servers':{'local':{'command':'server'}},
                    'hooks':{'pre_bash':'my-policy', 'post_turn':{'command':'my-notifier'}}}
        (home/'config.json').write_text(json.dumps(original))
        (home/'config.json').chmod(0o600)
        with contextlib.redirect_stdout(io.StringIO()):
            installer.apply(installer.plan(self.config,self.bin,freehand_dir=home),self.backups)
        value=json.loads((home/'config.json').read_text())
        self.assertEqual(value['model'],original['model'])
        self.assertEqual(value['mcp_servers'],original['mcp_servers'])
        self.assertEqual(value['hooks']['pre_bash'][0],'my-policy')
        self.assertEqual(value['hooks']['post_turn'][0],{'command':'my-notifier'})
        self.assertEqual((home/'config.json').stat().st_mode & 0o777,0o600)
        self.assertEqual(installer.plan(self.config,self.bin,freehand_dir=home),[])

    def test_freehand_hook_relocates_without_duplicates(self):
        old="python3 '/old config/integrations/freehand/status_hook.py'"
        updated=installer.freehand_hooks({'hooks':{'pre_bash':[{'command':old},'policy']}},'new-command')
        self.assertEqual(updated['hooks']['pre_bash'],['policy',{'command':'new-command','timeout_s':3}])

    def test_new_freehand_config_is_private(self):
        home=self.root/'freehand'
        changes=installer.plan(self.config,self.bin,freehand_dir=home)
        with contextlib.redirect_stdout(io.StringIO()):
            installer.apply(changes,self.backups)
        self.assertEqual((home/'config.json').stat().st_mode & 0o777,0o600)

    def test_malformed_freehand_hooks_stop_plan(self):
        home=self.root/'freehand'
        home.mkdir()
        (home/'config.json').write_text('{"hooks":[]}')
        with self.assertRaises(ValueError):
            installer.plan(self.config,self.bin,freehand_dir=home)
        self.assertFalse(self.config.exists())

    def test_bad_markers(self):
        for text in (installer.BEGIN, installer.END, installer.END+installer.BEGIN):
            with self.assertRaises(ValueError):
                installer.notes(text,'managed')


if __name__ == '__main__':
    unittest.main()
