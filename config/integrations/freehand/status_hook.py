#!/usr/bin/env python3
"""Report ordinary Freehand sessions through its supported lifecycle hooks."""
import json
import os
import sys

from bridge import Reporter


def state_for(event):
    if event.get('event') == 'on_session_start':
        return 'idle'
    if event.get('event') == 'pre_bash':
        return 'working'
    if event.get('event') == 'post_turn':
        status = event.get('status')
        return 'done' if status in ('done', 'replied') else 'error' if status == 'error' else 'idle'
    return None


def main():
    # The launcher observes full turns itself: don't double-report or finish early.
    terminal = os.environ.get('HC_TERMINAL_ID')
    if not terminal or os.environ.get('HERDR_FREEHAND_BRIDGE') == terminal:
        return 0
    reporter = None
    try:
        event = json.load(sys.stdin)
        state = state_for(event) if isinstance(event, dict) else None
        if state:
            reporter = Reporter()
            reporter.report(state)
    except Exception:
        pass  # A pre_bash hook must never stop the agent if status reporting fails.
    finally:
        if reporter:
            reporter.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
