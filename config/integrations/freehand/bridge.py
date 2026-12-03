"""Local Freehand -> Herdr adapter; no changes to the installed Freehand package."""
from __future__ import annotations

import functools
import os
import threading


class Reporter:
    def __init__(self):
        self.fd = None
        self.lock = threading.Lock()
        # Never send terminal controls into pipes, JSON output, or non-Herdr sessions.
        if os.environ.get("HC_TERMINAL_ID"):
            try:
                self.fd = os.open("/dev/tty", os.O_WRONLY | os.O_NOCTTY | os.O_CLOEXEC)
            except OSError:
                pass

    def report(self, state):
        if self.fd is None:
            return
        with self.lock:
            try:
                os.write(self.fd, f"\x1b]7501;state={state}:app=freehand\x1b\\".encode())
            except OSError:
                pass  # Status reporting must never break the agent.

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


def install(agent_class, reporter, cancelled):
    """Observe the real model/tool loop, including headless and interactive turns."""
    original = agent_class.run_turn

    @functools.wraps(original)
    def run_turn(self, *args, **kwargs):
        reporter.report("working")
        try:
            result = original(self, *args, **kwargs)
        except (KeyboardInterrupt, cancelled):
            reporter.report("idle")
            raise
        except BaseException:
            reporter.report("error")
            raise
        else:
            state = result[0]
            reporter.report("done" if state in ("done", "replied") else
                            "error" if state == "error" else "idle")
            return result

    agent_class.run_turn = run_turn
    return original


def main():
    from freehand.cli import main as freehand_main
    from freehand.runtime.agent import Agent, Cancelled

    previous = os.environ.get("HERDR_FREEHAND_BRIDGE")
    os.environ["HERDR_FREEHAND_BRIDGE"] = os.environ.get("HC_TERMINAL_ID", "")
    reporter = Reporter()
    original = install(Agent, reporter, Cancelled)
    reporter.report("idle")
    try:
        return freehand_main()
    finally:
        Agent.run_turn = original
        reporter.report("clear")
        reporter.close()
        if previous is None:
            os.environ.pop("HERDR_FREEHAND_BRIDGE", None)
        else:
            os.environ["HERDR_FREEHAND_BRIDGE"] = previous


if __name__ == "__main__":
    raise SystemExit(main())
