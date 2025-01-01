"""A weekly candidate job must have exact source consent; it must not apply rules."""
import tempfile
import unittest
from pathlib import Path


class ShieldWorkerTests(unittest.TestCase):
    def test_idle_veto_and_date_check_require_no_network(self):
        from shield_worker import enroll, policy_plan, stop, tick
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / 'worker'
            self.assertEqual(tick(store)['status'], 'disabled')
            plan = policy_plan('standard', 'linux')
            self.assertEqual(plan['source_ids'], ['hagezi-light'])
            self.assertFalse(plan['apply_system'])
            with self.assertRaises(ValueError):
                enroll(store, 'strong', 'windows', plan['approval'])
            self.assertFalse(store.exists())
            enroll(store, 'standard', 'linux', plan['approval'])
            stop(store)
            self.assertEqual(tick(store)['status'], 'disabled')
            self.assertFalse((store / 'candidate.json').exists())

    def test_material_policy_change_does_not_inherit_consent(self):
        from shield_worker import enroll, policy_plan, tick
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / 'worker'
            plan = policy_plan('standard', 'linux')
            enroll(store, 'standard', 'linux', plan['approval'])
            file = store / 'consent.json'
            file.write_bytes(file.read_bytes().replace(b'hagezi-light', b'hagezi-ms'))
            with self.assertRaisesRegex(ValueError, 'consent'):
                tick(store)
