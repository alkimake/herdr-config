import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('bridge', Path(__file__).with_name('bridge.py'))
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)


class Cancelled(Exception):
    pass


class BridgeTests(unittest.TestCase):
    def exercise(self, result=None, error=None):
        events = []
        class Reporter:
            report = staticmethod(events.append)
        class Agent:
            def run_turn(self, *args, **kwargs):
                self.received = (args, kwargs)
                if error:
                    raise error
                return result
        original = bridge.install(Agent, Reporter(), Cancelled)
        agent = Agent()
        if error:
            with self.assertRaises(type(error)):
                agent.run_turn(True, interactive=True)
        else:
            self.assertIs(agent.run_turn(True, interactive=True), result)
        self.assertEqual(agent.received, ((True,), {'interactive': True}))
        Agent.run_turn = original
        return events

    def test_completed(self):
        for state in ('done', 'replied'):
            self.assertEqual(self.exercise((state, 'reply')), ['working', 'done'])

    def test_error_return(self):
        self.assertEqual(self.exercise(('error', 'failure')), ['working', 'error'])

    def test_stopped(self):
        self.assertEqual(self.exercise(('stopped_max_cost', 'limit')), ['working', 'idle'])

    def test_exception(self):
        self.assertEqual(self.exercise(error=RuntimeError('failure')), ['working', 'error'])

    def test_interrupt(self):
        for exc in (Cancelled(), KeyboardInterrupt()):
            self.assertEqual(self.exercise(error=exc), ['working', 'idle'])

    def test_no_tty_is_noop(self):
        reporter = bridge.Reporter.__new__(bridge.Reporter)
        reporter.fd = None
        reporter.report('working')
        reporter.close()


if __name__ == '__main__':
    unittest.main()
