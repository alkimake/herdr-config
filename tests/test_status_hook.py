import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

DIRECTORY = Path(__file__).resolve().parents[1] / 'config/integrations/freehand'
sys.path.insert(0, str(DIRECTORY))
spec = importlib.util.spec_from_file_location('status_hook', DIRECTORY / 'status_hook.py')
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)


class HookTests(unittest.TestCase):
    def test_events(self):
        self.assertEqual(hook.state_for({'event':'on_session_start'}),'idle')
        self.assertEqual(hook.state_for({'event':'pre_bash'}),'working')
        for status,expected in [('replied','done'),('done','done'),('error','error'),('stopped_max_cost','idle')]:
            self.assertEqual(hook.state_for({'event':'post_turn','status':status}),expected)
        self.assertIsNone(hook.state_for({'event':'unknown'}))

    def test_launcher_suppresses_hooks(self):
        with patch.dict(os.environ, {'HC_TERMINAL_ID':'test','HERDR_FREEHAND_BRIDGE':'test'}), \
             patch.object(hook,'Reporter') as reporter:
            self.assertEqual(hook.main(),0)
            reporter.assert_not_called()

    def test_outside_herdr_is_noop(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(hook,'Reporter') as reporter:
            self.assertEqual(hook.main(),0)
            reporter.assert_not_called()

    def test_malformed_input_never_blocks(self):
        with patch.dict(os.environ, {'HC_TERMINAL_ID':'test'},clear=True), \
             patch.object(hook.sys,'stdin',io.StringIO('not json')):
            self.assertEqual(hook.main(),0)

    def test_tty_failure_never_blocks(self):
        with patch.dict(os.environ, {'HC_TERMINAL_ID':'test'},clear=True), \
             patch.object(hook.sys,'stdin',io.StringIO('{"event":"pre_bash"}')), \
             patch.object(hook,'Reporter',side_effect=OSError('no tty')):
            self.assertEqual(hook.main(),0)

    def test_reports_and_closes(self):
        with patch.dict(os.environ, {'HC_TERMINAL_ID':'test'},clear=True), \
             patch.object(hook.sys,'stdin',io.StringIO('{"event":"pre_bash"}')), \
             patch.object(hook,'Reporter') as reporter:
            self.assertEqual(hook.main(),0)
            reporter.return_value.report.assert_called_once_with('working')
            reporter.return_value.close.assert_called_once_with()

    def test_child_terminal_does_not_inherit_suppression(self):
        with patch.dict(os.environ, {'HC_TERMINAL_ID':'child','HERDR_FREEHAND_BRIDGE':'parent'},clear=True), \
             patch.object(hook.sys,'stdin',io.StringIO('{"event":"pre_bash"}')), \
             patch.object(hook,'Reporter') as reporter:
            self.assertEqual(hook.main(),0)
            reporter.return_value.report.assert_called_once_with('working')
