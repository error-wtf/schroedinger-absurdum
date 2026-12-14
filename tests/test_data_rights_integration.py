"""Tests for the integrated Data Rights Center, local MCP, isolation, and dilution metric."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

import data_rights as gdpr_templates
import data_rights_center as center
import data_rights_mcp
import privacy_lab


class DataRightsIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.prev_home = os.environ.get('SCHROEDINGER_DATA_RIGHTS_HOME')
        os.environ['SCHROEDINGER_DATA_RIGHTS_HOME'] = self.tmp.name

    def tearDown(self):
        if self.prev_home is None:
            os.environ.pop('SCHROEDINGER_DATA_RIGHTS_HOME', None)
        else:
            os.environ['SCHROEDINGER_DATA_RIGHTS_HOME'] = self.prev_home
        self.tmp.cleanup()

    def test_storage_isolation_and_wizard_config(self):
        home = center.data_rights_home()
        self.assertEqual(home, Path(self.tmp.name))
        cfg = center.load_wizard_config()
        self.assertFalse(cfg['completed'])
        cfg['completed'] = True
        cfg['erasure_opt_in'] = True
        center.save_wizard_config(cfg)
        loaded = center.load_wizard_config()
        self.assertTrue(loaded['completed'])
        self.assertTrue(loaded['erasure_opt_in'])

    def test_eu_directory_does_not_blindly_assume_us_gdpr(self):
        eu_only = center.list_brokers(place='eu', include_us_unverified=False, limit=500)
        self.assertTrue(len(eu_only) > 0)
        self.assertFalse(any(b['gdpr_scope'] == 'us_registry_unverified_gdpr' for b in eu_only))
        with_us = center.list_brokers(place='eu', include_us_unverified=True, limit=500)
        self.assertTrue(any(b['gdpr_scope'] == 'us_registry_unverified_gdpr' for b in with_us))

    def test_all_seven_gdpr_cases_and_honest_verification_states(self):
        center.configure_profile(name='Max Mustermann', email='max@example.org', place='eu')
        refs = {}
        for action in gdpr_templates.REQUESTS:
            req = center.prepare_gdpr_case(action, f'Broker {action}', 'datenschutz@example.com')
            refs[action] = req['ref']
            self.assertEqual(req['state'], 'draft')

        marked = center.mark_case_sent([refs['loeschung']])
        self.assertEqual(marked, [refs['loeschung']])

        classified = center.classify_untrusted_reply(
            refs['loeschung'],
            f'Re: [{refs["loeschung"]}] Your personal data has been deleted from our systems.',
        )
        self.assertEqual(classified['kind'], 'done')

        cases_before = {c['ref']: c for c in center.list_cases()}
        self.assertEqual(cases_before[refs['loeschung']]['state'], 'done')
        self.assertIn('behauptet', cases_before[refs['loeschung']]['state_label'])

        verified = center.verify_case_erased(refs['loeschung'], 'Kontrollsuche ohne Treffer')
        self.assertEqual(verified['state'], 'verified_erased')

        zip_path = Path(self.tmp.name) / 'evidence.zip'
        center.export_evidence_zip(zip_path)
        with ZipFile(zip_path) as zf:
            names = set(zf.namelist())
            self.assertEqual(names, {'evidence_report.md', 'cases.json'})
            payload = json.loads(zf.read('cases.json'))
            self.assertEqual(len(payload['cases']), len(gdpr_templates.REQUESTS))

    def test_local_mcp_permission_separation(self):
        ro_server = data_rights_mcp.make_server(allow_send=False)
        ro_tools = {t.name for t in ro_server._tool_manager.list_tools()}
        self.assertIn('dr_status', ro_tools)
        self.assertIn('dr_prepare_gdpr_case', ro_tools)
        self.assertNotIn('dr_send_approved', ro_tools)

        send_server = data_rights_mcp.make_server(allow_send=True)
        send_tools = {t.name for t in send_server._tool_manager.list_tools()}
        self.assertIn('dr_send_approved', send_tools)

    def test_privacy_lab_dilution_share(self):
        self.assertAlmostEqual(privacy_lab.dilution_share(600_000_000, 600_000_000), 0.5)
        self.assertAlmostEqual(privacy_lab.dilution_share(1, 9), 0.1)

    def test_modern_web_ui_api_and_token_auth(self):
        from http.server import ThreadingHTTPServer
        import threading
        import urllib.error
        import urllib.request
        import ui_web

        token = 'test-session-token'
        server = ThreadingHTTPServer(('127.0.0.1', 0), ui_web.make_handler(token))
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f'http://127.0.0.1:{port}/api/status')
            self.assertEqual(ctx.exception.code, 403)

            req = urllib.request.Request(
                f'http://127.0.0.1:{port}/api/status',
                headers={'X-Schroedinger-Token': token},
            )
            with urllib.request.urlopen(req) as resp:
                self.assertEqual(resp.status, 200)
                data = json.loads(resp.read().decode('utf-8'))
                self.assertIn('brokers_known', data)

            with urllib.request.urlopen(f'http://127.0.0.1:{port}/assets/who-are-you.png') as img:
                self.assertEqual(img.status, 200)
                self.assertTrue(len(img.read()) > 1000)
        finally:
            server.shutdown()
            server.server_close()

    def test_autopilot_four_pillars_cycle(self):
        import autopilot

        auto_eu = center.auto_populate_eu_recipients(limit=5)
        self.assertGreaterEqual(len(auto_eu), 1)
        center.configure_profile(name='Max Mustermann', email='max@example.org', place='eu')
        report = autopilot.AutopilotRunner().run_cycle(
            dns_choice='adguard-public',
            launch_browser=False,
            real_obfuscation_enabled=False,
            auto_draft_limit=5,
            auto_send=False,
            auto_imap=False,
        )
        pillars = report['pillars']
        self.assertTrue(pillars['prevention']['ok'])
        self.assertTrue(pillars['obfuscation']['ok'])
        self.assertTrue(pillars['erasure']['ok'])
        self.assertTrue(pillars['enforcement']['ok'])

    def test_german_reply_classification(self):
        center.configure_profile(name='Max Mustermann', email='max@example.org', place='eu')
        req1 = center.prepare_gdpr_case('loeschung', 'Deutscher Broker 1', 'dsb@example.de')
        center.mark_case_sent([req1['ref']])
        res1 = center.classify_untrusted_reply(req1['ref'], 'Ihre personenbezogenen Daten wurden gelöscht.')
        self.assertEqual(res1['kind'], 'done')

        req2 = center.prepare_gdpr_case('loeschung', 'Deutscher Broker 2', 'dsb2@example.de')
        center.mark_case_sent([req2['ref']])
        res2 = center.classify_untrusted_reply(req2['ref'], 'Wir haben keine Daten über Sie gespeichert.')
        self.assertEqual(res2['kind'], 'no_record')

        req3 = center.prepare_gdpr_case('loeschung', 'Deutscher Broker 3', 'dsb3@example.de')
        center.mark_case_sent([req3['ref']])
        res3 = center.classify_untrusted_reply(req3['ref'], 'Bitte senden Sie eine Ausweiskopie.')
        self.assertEqual(res3['kind'], 'wants_id')
        self.assertIsNotNone(res3.get('answer'))


if __name__ == '__main__':
    unittest.main()
