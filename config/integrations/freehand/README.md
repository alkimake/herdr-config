# Freehand → Herdr

Two integration paths, both using OSC 7501 (no screen-text guessing):

1. **Plain `freehand`**: supported user-config hooks register the agent at
   startup, report working before shell tools, and report completion at the
   normal post-turn event. They cannot cover initial thinking or every
   interruption/error path; use the launcher for exact full-turn state.
2. **`freehand-herdr`** (the Herdr menu entry): a process-local bridge observes
   `Agent.run_turn`, including initial model work, completion and interruption.
   Native hooks are suppressed only in this launcher's own terminal so they
   cannot interfere; child terminals remain eligible for native hooks.

The normal Freehand executable and installed package files are unchanged.
The installer merges hooks into the local Freehand config and privately backs
it up. It never exports credentials, other hook commands, MCP settings, logs,
or transcripts into this repository. All reporting is local to the terminal.
Hook failures are fail-open, including pre_bash: they cannot deny tool calls.

The launcher locates Freehand using its executable's interpreter, uv's tool
location, the default uv directory, or the current Python environment. Set
`FREEHAND_PYTHON=/absolute/path/to/python` to override detection. It requires
Python 3.10+ and an existing Freehand install; it does not download software.
`HERDR_APP_HOME` selects a nondefault Herdr configuration directory.

Hooks send OSC 7501 to /dev/tty only inside Herdr, never stdout. A normal
Freehand session can pick them up at its next shell tool/turn completion.
The launcher clears status on exit; native hooks rely on core shell/exit
handling where no session-end hook exists. No blocked states are inferred.

Tested with Freehand 0.1.0 (Linux), 0.1.1 (MacBook) and herdr-core 0.1.22/23.
The launcher uses an internal Freehand API: after upgrading, run
`freehand-herdr --version`, the bridge tests, and an interactive smoke test.
Install config, agent runtime and authentication separately on each machine.
