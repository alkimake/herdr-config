# herdr-config

Personal Herdr configuration for macOS and Linux. No package dependencies;
Python 3.10+ is required. Do not copy whole live config directories into Git.

- config/: personal layout/mods/icons and merge patches for settings/keys/programs
- bin/freehand-herdr: portable launcher; original Freehand package is untouched
- install.py: plan first, back up, atomically deploy; never copy runtime state
- profiles/local/: ignored, machine-specific JSON merge patches

Validate: `python3 -m unittest discover -s tests -v` and
`python3 config/integrations/freehand/test_bridge.py`.
Run `herdr-app check config/mods/<name>` for both personal mods and try them
in the live app. `./install.sh --dry-run` must not write anything.
Do not publish machine profiles, credentials, live sessions, layout .state,
Herdr-generated files or automatic snapshots of the full config directory.
