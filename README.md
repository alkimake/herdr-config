# Personal Herdr configuration

Portable personal configuration for **Herdr on Linux and macOS**. Includes:

- `main-vim`: the personal main layout, with captured sidebar proportions and
  Paper/Ink light/dark themes (the active dark appearance comes from settings).
- `vim-nav`: Ctrl-h/j/k/l pane navigation, forwarding those keys to Vim/fzf.
- `tmux-prefix`: Ctrl-b opens a tmux-style command popup.
- Shared key bindings and appearance settings (dark, zoom 1.1, sounds off).
- Freehand menu entry, icon, portable launcher and real agent-status adapter.
- Supported Freehand lifecycle hooks so plain `freehand` sessions appear too.

No secrets, sessions, terminal history, remote-machine registrations, runtime
state, window positions, or Herdr-generated/shipped files belong in this repo.
The mod code uses Herdr commands and `hc` to navigate/send keys; it makes no
network requests. The installer does not download or install dependencies.

## Prerequisites

1. Install and launch [Herdr](https://herdr.dev/) at least once to populate its
   built-in layouts, mods and type definitions. Ensure `herdr-app` and `hc` are
   on PATH.
2. Install Python **3.10+**, Git, and any agents you want to use.
3. For Freehand: install `freehand-ai` (for example `uv tool install freehand-ai`)
   and authenticate with `freehand login`. Authentication is per computer and
   is never copied by this repo.
4. Ensure `~/.local/bin` is on PATH **in Herdr's terminal shell**. For bash/zsh:
   `export PATH="$HOME/.local/bin:$PATH"` in the appropriate shell startup file.

## First installation

Clone the public repo, then:

```sh
git clone https://github.com/alkimake/herdr-config.git
cd herdr-config
./install.sh --dry-run
./install.sh
# Optional: show the personal layout in the running app
herdr-app do layout.switch '{"name":"main-vim"}'
```

Herdr hot-reloads personal files. The installer does not restart the app,
close terminals, change focus, or switch layouts unless `--activate` is given.
Freehand is available from the agent-launch menu; `freehand-herdr` also works
inside a Herdr terminal. The normal `freehand` executable remains unchanged;
its user-level config receives supported status hooks (preserving existing
settings and hooks). No Freehand credentials or local config enter this repo.

## Update another computer

```sh
cd /path/to/herdr-config
./update.sh
# Or explicitly:
git pull --ff-only
./install.sh
```

`update.sh` refuses a dirty repository and a non-fast-forward pull. It requires
a configured upstream after publishing/cloning. It updates config only, not
Herdr or Freehand themselves. Run the same profile options on every update.

## Local overrides

Settings, key bindings and program entries are **deep-merged**, not replaced.
Precedence: existing local file → shared repository values → selected profile.
Unrelated local keys/agents survive. Shared conflicting values win unless a
profile overrides them. Lists are replaced as whole values; JSON null is not
a deletion operator. Malformed existing JSON stops installation before writes.

```sh
mkdir -p profiles/local
cp profiles/example.json profiles/local/laptop.json
# Edit the profile, then:
./install.sh --profile profiles/local/laptop.json
./update.sh --profile profiles/local/laptop.json
```

`profiles/local/` is Git-ignored. A profile may contain only `settings.json`,
`keys.json`, and `programs.json` object patches. Other per-machine settings can
remain in Herdr's local files if not managed by shared values. Personal layouts,
mods, icon and launcher are owned files: installation replaces them, with backup.
Existing AGENTS.local.md notes are preserved; only a delimited managed section
is updated.

The default targets are `~/.config/herdr-app` (or `$HERDR_APP_HOME`) and
`~/.local/bin`. Advanced options: `--config-dir`, `--bin-dir`, `--backup-dir`,
`--no-check`, `--activate`, `--freehand-dir`, `--no-freehand-hooks`. If using a custom config directory, also set
`HERDR_APP_HOME` for Herdr and the Freehand launcher. Symlinked target paths
are refused; this installer copies files rather than linking a Git checkout.

## Backups and recovery

Only changed files are backed up, **all before any live writes**, under
`${XDG_STATE_HOME:-~/.local/state}/herdr-config/backups/<timestamp>-<id>/`.
The printed directory contains `manifest.json`, original `config/` and `bin/`
files, with paths for newly created files marked `backup: null`. The top-level
backup directory is private. Individual writes use atomic replacement; a
whole multi-file install is not transactional. If interrupted, rerun it or
restore from the backup.

To recover, inspect the manifest, copy backed-up files to their listed targets,
and remove only newly created files you no longer want. This does not restore
running sessions or undo Herdr-internal click state. Backups are local and
may contain private local settings: do not publish them.

## Maintaining this setup

Edit files **in this repo**, run checks, install locally, then commit/push.
Changing Herdr's live files does not automatically update Git. Port intentional
UI changes back to the shared files manually. Sidebar proportions and theme
choices were captured as layout values, not by copying `layouts/.state/`.
Other computers can still make their own layout clicks; deliberate file
changes can supersede those choices according to Herdr's normal rules.

The deployment allowlist is in `install.py` (`FILES`, `MODS`, `MERGED`). Extend
it deliberately for new personal assets. Do not add whole live folders.
The layout references Herdr's built-in mods, so it needs a compatible app
version; those mods continue receiving updates from Herdr itself.

```sh
python3 -m unittest discover -s tests -v
python3 config/integrations/freehand/test_bridge.py
herdr-app check config/mods/vim-nav
herdr-app check config/mods/tmux-prefix
./install.sh --dry-run
```

## Freehand visibility across computers

A program icon/name is not agent status. Herdr lists agents only after the
program reports OSC 7501. Previously, only `freehand-herdr` did this; plain
`freehand` sessions were missing. Installation now also registers supported
`on_session_start`, `pre_bash`, and `post_turn` hooks in
`${FREEHAND_HOME:-~/.freehand}/config.json`. Existing policy/notification hooks,
model settings, MCP servers and file permissions are preserved. That local
file is backed up privately and is **never** tracked or uploaded.

- Plain `freehand`: idle at startup, working from the first shell tool, done
  after a normal turn. Native hooks do not cover initial thinking, all error
  exits or interruption; use the launcher for full turn status. No guessing
  from transcript text is involved.
- `freehand-herdr`: full turn-level status, including thinking and interruption.
- Already-running plain sessions pick up hooks at their next shell tool or
  normal turn completion; restarting is not required for that case. New plain
  sessions are listed from startup. Launcher updates need a relaunch.
- Every machine needs the config **and an actual Freehand installation/login**.
  Installing this config never installs an agent runtime automatically.
- Both Herdr cores must be connected (`hc machine ls`). Visibility is live
  status, not conversation/history synchronization. Local config updates alone
  do not create remote connections.

Use `--no-freehand-hooks` to skip new hook registration (it does not remove
previously registered hooks), or `--freehand-dir` for another Freehand home.
Custom Herdr directories are supported: hook commands target the chosen path.
If an agent is missing, inspect `hc get TERMINAL`: `reported: true` and
`status.app: freehand` confirm that it is reporting. On a connected viewer,
`hc ls --json` should show the corresponding machine-prefixed terminal.

Native checks run before installation when `herdr-app` is available. They do
not exercise deferred input handling; try navigation and the prefix popup in
the app too. GitHub CI runs offline Python checks on Linux and macOS; native
checks require an installed Herdr app. Installation has also been smoke-tested
on a MacBook; no model/provider calls are required for these checks.
The Freehand adapter uses its internal Python API; recheck it after upgrading.
See `config/integrations/freehand/README.md`.

## Repository

Public source: https://github.com/alkimake/herdr-config. Review changes before
committing/pushing; installation never uploads local files automatically.
Machine profiles, credentials and backups must remain outside tracked files.
