# Freehand → Herdr

Run `freehand-herdr` or select **Freehand** in Herdr's agent menu. The normal
`freehand` command and its installed package files are unchanged.

The launcher locates Freehand using its executable's interpreter, uv's tool
location, the default uv directory, or the current Python environment. Set
`FREEHAND_PYTHON=/absolute/path/to/python` to override detection. It requires
Python 3.10+ and an existing Freehand install; it does not download software.
`HERDR_APP_HOME` selects a nondefault Herdr configuration directory.

The process-local bridge observes `Agent.run_turn`: idle at startup, working
through model/tool execution, done on successful replies, error on failure,
idle on interruption/other stops, clear at exit. It does not infer blocked
status from screen text. OSC 7501 goes to /dev/tty only inside Herdr, not stdout.
No transcript data is collected or forwarded. Credentials stay with Freehand.

Tested initially with Freehand 0.1.0 and herdr-core 0.1.23. This is an internal
Freehand API: after upgrading, run `freehand-herdr --version`, the bridge tests,
and an interactive Herdr smoke test. Existing sessions need relaunching to use
updated adapter code. Install separately on every machine.
