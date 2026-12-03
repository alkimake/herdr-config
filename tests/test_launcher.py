import contextlib
import importlib.machinery
import importlib.util
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

path = Path(__file__).resolve().parents[1] / 'bin/freehand-herdr'
loader = importlib.machinery.SourceFileLoader('launcher', str(path))
spec = importlib.util.spec_from_loader(loader.name, loader)
launcher = importlib.util.module_from_spec(spec)
loader.exec_module(launcher)


class LauncherTests(unittest.TestCase):
    def test_explicit_interpreter(self):
        with patch.dict(os.environ, {'FREEHAND_PYTHON':'/some path/python'}):
            self.assertEqual(list(launcher.candidates()), [['/some path/python']])

    def test_missing_adapter(self):
        with tempfile.TemporaryDirectory() as home:
            with patch.dict(os.environ, {'HERDR_APP_HOME':home}):
                with self.assertRaisesRegex(SystemExit, 'Missing Herdr adapter'):
                    launcher.main()

    def test_passes_arguments_without_shell(self):
        with tempfile.TemporaryDirectory() as home:
            bridge = Path(home)/'integrations/freehand/bridge.py'
            bridge.parent.mkdir(parents=True)
            bridge.write_text('')
            with patch.dict(os.environ, {'HERDR_APP_HOME':home}), \
                    patch.object(launcher, 'candidates', return_value=iter([['/python']])), \
                    patch.object(launcher.subprocess, 'run') as probe, \
                    patch.object(launcher.os, 'execvpe', side_effect=RuntimeError('exec')) as execute, \
                    patch.object(launcher.sys, 'argv', ['freehand-herdr','--resume','session with spaces']):
                probe.return_value.returncode = 0
                with self.assertRaisesRegex(RuntimeError,'exec'):
                    launcher.main()
                self.assertEqual(execute.call_args.args[1], ['/python',str(bridge),'--resume','session with spaces'])


if __name__ == '__main__':
    unittest.main()
