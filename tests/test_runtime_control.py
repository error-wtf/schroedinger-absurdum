import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class LocalRuntimeTests(unittest.TestCase):
    def test_persistent_start_pause_resume_stop_and_kill_with_actual_corpus(self):
        from runtime_control import LocalRuntime

        with tempfile.TemporaryDirectory() as work:
            data = Path(work)
            clock = [1000.0]

            def runtime():
                return LocalRuntime(ROOT, data, interval=(60, 60), clock=lambda: clock[0])

            self.assertEqual('stopped', runtime().status()['state'])
            self.assertEqual([], runtime().tick())
            self.assertEqual('running', runtime().action('start')['state'])
            self.assertEqual(1060, runtime().status()['next_at'])
            clock[0] = 1059
            self.assertEqual([], runtime().tick())
            clock[0] = 1060
            batch = runtime().tick()
            self.assertEqual(2, len(batch))
            self.assertNotEqual(batch[0]['persona'], batch[1]['persona'])
            self.assertTrue(all(x['query'] and x['story']['scene'] for x in batch))
            self.assertEqual([], runtime().tick())  # second process/restart cannot replay that tick
            self.assertEqual(1, runtime().status()['cycles'])
            self.assertEqual(batch, runtime().status()['candidates'])

            self.assertEqual('paused', runtime().action('pause')['state'])
            clock[0] = 1500
            self.assertEqual([], runtime().tick())
            self.assertEqual('running', runtime().action('resume')['state'])
            self.assertEqual(1560, runtime().status()['next_at'])
            clock[0] = 1560
            next_batch = runtime().tick()
            self.assertEqual(2, len(next_batch))
            self.assertNotEqual(batch[-1]['persona'], next_batch[0]['persona'])
            self.assertEqual('stopped', runtime().action('stop')['state'])
            self.assertEqual('killed', runtime().action('kill')['state'])
            self.assertEqual('killed', runtime().action('stop')['state'])
            with self.assertRaises(ValueError):
                runtime().action('start')
            clock[0] = 2000
            self.assertEqual([], runtime().tick())
            self.assertEqual('stopped', runtime().action('reset-kill')['state'])
            self.assertEqual([], runtime().tick())

    def test_limits_and_state_transitions_fail_closed(self):
        from runtime_control import LocalRuntime

        with tempfile.TemporaryDirectory() as work:
            data = Path(work)
            for interval in ((59, 60), (60, 121), (100, 60), (60, float('nan'))):
                with self.subTest(interval=interval), self.assertRaises(ValueError):
                    LocalRuntime(ROOT, data, interval=interval)
            runtime = LocalRuntime(ROOT, data)
            for action in ('resume', 'pause', 'launch', 'reset-kill'):
                with self.subTest(action=action), self.assertRaises(ValueError):
                    runtime.action(action)
            self.assertEqual('stopped', runtime.status()['state'])
