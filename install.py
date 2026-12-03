#!/usr/bin/env python3
"""Deploy personal Herdr files using only the Python standard library."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import shlex
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parent
MERGED = {'settings.json', 'keys.json', 'programs.json'}
FILES = ['layouts/main-vim.json', 'layouts/main-vim.svg', 'my-icons/freehand.svg',
         'integrations/freehand/README.md', 'integrations/freehand/status_hook.py',
         'integrations/freehand/bridge.py', 'integrations/freehand/test_bridge.py']
MODS = ['vim-nav', 'tmux-prefix']
BEGIN = '<!-- herdr-config:begin -->'
END = '<!-- herdr-config:end -->'


def merge(base, patch):
    if isinstance(base, dict) and isinstance(patch, dict):
        result = dict(base)
        for key, value in patch.items():
            result[key] = merge(result.get(key), value)
        return result
    return patch


def read_json(path):
    value = json.loads(path.read_text())
    if not isinstance(value, dict):
        raise ValueError(f'{path}: expected a JSON object')
    return value


def notes(existing, managed):
    section = f'{BEGIN}\n{managed.rstrip()}\n{END}'
    if BEGIN in existing or END in existing:
        if existing.count(BEGIN) != 1 or existing.count(END) != 1:
            raise ValueError('AGENTS.local.md has malformed herdr-config markers')
        before, rest = existing.split(BEGIN)
        if END not in rest:
            raise ValueError('AGENTS.local.md has reversed herdr-config markers')
        _, after = rest.split(END)
        return before + section + after
    return existing.rstrip() + ('\n\n' if existing.strip() else '') + section + '\n'


def safe_target(path):
    # Replacing a linked path could update some other configuration checkout.
    for part in [path, *path.parents]:
        if part.is_symlink():
            raise ValueError(f'Refusing symlink target: {part}')
    if path.exists() and not path.is_file():
        raise ValueError(f'Expected a file: {path}')


@dataclass
class Change:
    target: Path
    relative: Path
    content: bytes
    mode: int


def freehand_hooks(current, command):
    result = dict(current)
    hooks = result.get('hooks')
    if hooks is None:
        hooks = {}
    if not isinstance(hooks, dict):
        raise ValueError('Freehand hooks must be an object; existing config was not changed')
    hooks = dict(hooks)
    for event in ('on_session_start', 'pre_bash', 'post_turn'):
        entries = hooks.get(event, [])
        if isinstance(entries, (str, dict)):
            entries = [entries]
        if not isinstance(entries, list):
            raise ValueError(f'Freehand {event} hooks must be a list, string or object')
        kept = []
        for entry in entries:
            existing = entry if isinstance(entry, str) else entry.get('command', '') if isinstance(entry, dict) else ''
            try:
                managed = any(part.endswith('/integrations/freehand/status_hook.py')
                              for part in shlex.split(existing))
            except ValueError:
                managed = False
            if not managed:
                kept.append(entry)
        hooks[event] = [*kept, {'command': command, 'timeout_s': 3}]
    result['hooks'] = hooks
    return result


def plan(config_dir, bin_dir, profile=None, freehand_dir=None):
    patches = read_json(profile) if profile else {}
    if set(patches) - MERGED or any(not isinstance(v, dict) for v in patches.values()):
        raise ValueError('Profile must contain only object patches for settings.json, keys.json, programs.json')
    payloads = {}
    for name in sorted(MERGED):
        path = config_dir / name
        safe_target(path)
        current = read_json(path) if path.exists() else {}
        shared = read_json(ROOT / 'config' / name)
        payloads[name] = (json.dumps(merge(merge(current, shared), patches.get(name, {})),
                                    indent=2, ensure_ascii=False) + '\n').encode()
    assets = [ROOT / 'config' / name for name in FILES]
    for mod in MODS:
        assets.extend(p for p in sorted((ROOT / 'config/mods' / mod).rglob('*'))
                      if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'
                      and p.name not in {'gpui-kit.d.ts', 'herdr.d.ts', 'jsconfig.json'})
    for source in assets:
        if source.is_symlink():
            raise ValueError(f'Refusing symlink source: {source}')
        if source.suffix == '.json':
            read_json(source)
        payloads[str(source.relative_to(ROOT / 'config'))] = source.read_bytes()
    local = config_dir / 'AGENTS.local.md'
    safe_target(local)
    payloads['AGENTS.local.md'] = notes(local.read_text() if local.exists() else '',
                                       (ROOT / 'config/AGENTS.local.md').read_text()).encode()
    candidates = [Change(config_dir / name, Path('config') / name, data, 0o644)
                  for name, data in payloads.items()]
    candidates.append(Change(bin_dir / 'freehand-herdr', Path('bin/freehand-herdr'),
                             (ROOT / 'bin/freehand-herdr').read_bytes(), 0o755))
    if freehand_dir is not None:
        target = freehand_dir / 'config.json'
        safe_target(target)
        current = read_json(target) if target.exists() else {}
        command = (shlex.quote(sys.executable) + ' ' +
                   shlex.quote(str(config_dir / 'integrations/freehand/status_hook.py')))
        updated = freehand_hooks(current, command)
        data = (json.dumps(updated, indent=2, ensure_ascii=False) + '\n').encode()
        mode = target.stat().st_mode & 0o777 if target.exists() else 0o600
        candidates.append(Change(target, Path('freehand/config.json'), data, mode))
    changes = []
    for change in candidates:
        safe_target(change.target)
        if change.relative.parts[0] == "config" and change.target.exists():
            change.mode = change.target.stat().st_mode & 0o777
        if (not change.target.exists() or change.target.read_bytes() != change.content
                or change.target.stat().st_mode & 0o777 != change.mode):
            changes.append(change)
    return changes


def atomic_write(path, content, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f'.{path.name}.', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content)
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def apply(changes, backup_root):
    if not changes:
        return None
    backup = backup_root / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8])
    backup.mkdir(parents=True, mode=0o700)
    manifest = []
    # Finish ALL backups before modifying any live files.
    for change in changes:
        existed = change.target.exists()
        if existed:
            saved = backup / change.relative
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(change.target, saved)
        manifest.append({'target': str(change.target), 'backup': str(change.relative) if existed else None})
    (backup / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'Backup: {backup}')
    for change in changes:
        atomic_write(change.target, change.content, change.mode)
        print(f'Installed: {change.target}')
    return backup


def check_mods():
    app = shutil.which('herdr-app')
    if not app:
        print('Warning: herdr-app not found; install it and run the mod checks before use.', file=sys.stderr)
        return
    for mod in MODS:
        subprocess.run([app, 'check', str(ROOT / 'config/mods' / mod)], check=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true', help='show planned changes without writing or running Herdr')
    parser.add_argument('--profile', type=Path, help='optional machine-specific JSON patches')
    parser.add_argument('--config-dir', type=Path, default=Path(os.environ.get('HERDR_APP_HOME', Path.home() / '.config/herdr-app')))
    parser.add_argument('--bin-dir', type=Path, default=Path.home() / '.local/bin')
    parser.add_argument('--backup-dir', type=Path,
                        default=Path(os.environ.get('XDG_STATE_HOME', Path.home() / '.local/state')) / 'herdr-config/backups')
    parser.add_argument('--freehand-dir', type=Path, default=Path(os.environ.get('FREEHAND_HOME') or Path.home() / '.freehand'))
    parser.add_argument('--no-freehand-hooks', action='store_true', help='do not register status hooks for plain freehand')
    parser.add_argument('--no-check', action='store_true', help='skip native mod preflight checks')
    parser.add_argument('--activate', action='store_true', help='switch the running Herdr window to main-vim after install')
    args = parser.parse_args(argv)
    # absolute() retains symlinks, so safe_target can reject them.
    config_dir, bin_dir = args.config_dir.expanduser().absolute(), args.bin_dir.expanduser().absolute()
    try:
        freehand_dir = None if args.no_freehand_hooks else args.freehand_dir.expanduser().absolute()
        changes = plan(config_dir, bin_dir, args.profile, freehand_dir)
        print(f'{len(changes)} file(s) to update in {config_dir} and {bin_dir}')
        if args.dry_run:
            for change in changes:
                print(f'Would install: {change.target}')
            if args.activate:
                print('Would switch layout to main-vim')
            return 0
        if not args.no_check:
            check_mods()
        apply(changes, args.backup_dir.expanduser().absolute())
        if args.activate:
            env = dict(os.environ, HERDR_APP_HOME=str(config_dir))
            subprocess.run(['herdr-app', 'do', 'layout.switch', '{"name":"main-vim"}'], env=env, check=True)
        print('Done. Ensure ~/.local/bin is on PATH. No running terminals or focus were changed'
              + (' except the requested layout switch.' if args.activate else '.'))
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f'Install failed: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
