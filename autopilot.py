"""Fully automatic 4-Pillar Autopilot Engine for SCHRÖDINGER ABSURDUM.

Runs Prevention, Obfuscation, Erasure, and Enforcement deterministically in a
single cycle or background schedule, while preserving strict PII isolation and
explicit authorization for email sending.
"""
from __future__ import annotations

import os
import threading
import time

import data_rights_center as center
import engine
from platform_support import detect_platform
from shield_setup import dns_plan
from snapshot_updates import active_snapshot


class AutopilotRunner:
    """Thread-safe 4-pillar autopilot with optional background scheduling."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self.running = False
        self.last_report: dict | None = None

    def run_cycle(
        self,
        *,
        dns_choice: str = 'adguard-public',
        dns_primary: str = '',
        launch_browser: bool = False,
        real_obfuscation_enabled: bool = True,
        include_international: bool = False,
        auto_draft_limit: int = 500,
        auto_send: bool = False,
        auto_imap: bool = False,
        smtp_password: str = '',
    ) -> dict:
        """Execute all four privacy pillars in one automatic pass."""
        with self._lock:
            report: dict = {'timestamp': int(time.time()), 'pillars': {}}

            # 1. PREVENTION
            plat = detect_platform()['platform']
            plan = dns_plan(plat, dns_choice, 'dns', dns_primary)
            report['pillars']['prevention'] = {
                'ok': True,
                'platform': plat,
                'choice': dns_choice,
                'servers': plan['servers'],
                'adapter': plan['adapter'],
            }

            # 2. OBFUSCATION (real rate-limited HTTP requests)
            obf_requests: list[dict] = []
            if real_obfuscation_enabled:
                import real_obfuscation
                obf_requests = real_obfuscation.run_real_obfuscation(count=5, delay_seconds=0.3)
            browser_info = None
            if launch_browser:
                try:
                    info = center.launch_isolated_browser_profile('autopilot-isolated')
                    browser_info = {'browser': info['browser'], 'pid': info['pid'], 'profile_dir': info['profile_dir']}
                except Exception as exc:
                    browser_info = {'error': str(exc)}
            report['pillars']['obfuscation'] = {
                'ok': True,
                'real_requests': len(obf_requests),
                'succeeded': sum(1 for r in obf_requests if r.get('ok')),
                'results': obf_requests,
                'browser': browser_info,
            }

            # 3. ENFORCEMENT PREP (Read IMAP replies, reminders & escalations FIRST so follow-ups send immediately)
            status_before = center.get_status()
            pw = smtp_password or os.environ.get('SCHROEDINGER_SMTP_PASS') or os.environ.get('FDB_SMTP_PASS') or ''
            enf_res: dict = {'ok': True, 'imap_replies': 0, 'reminders_created': 0, 'escalations_created': 0}
            if auto_imap and pw and status_before.get('you'):
                try:
                    imap_out = center.check_mailbox_readonly(password=pw)
                    enf_res['imap_replies'] = imap_out.get('new_replies', 0)
                except Exception as exc:
                    enf_res['imap_notice'] = str(exc)
            if status_before.get('you'):
                rem_out = center.create_reminder_drafts()
                enf_res['reminders_created'] = len(rem_out.get('reminders', []))
                esc_out = center.escalate_overdue_and_refused()
                enf_res['escalations_created'] = len(esc_out)

            # 4. ERASURE & AUTO-SEND (populate drafts + send follow-ups, reminders & next batch)
            auto_eu = center.auto_populate_eu_recipients(
                limit=auto_draft_limit,
                include_forms=True,
                include_international=include_international,
            )
            erasure_res: dict = {
                'ok': True,
                'profile_configured': bool(status_before.get('you')),
                'drafts_created': len(auto_eu),
                'sent': 0,
            }
            if status_before.get('you'):
                made = center.prepare_broker_drafts(limit=max(1, min(int(auto_draft_limit), 500)))
                erasure_res['drafts_created'] += len(made)
                if auto_send and pw:
                    try:
                        send_out = center.send_approved_drafts(limit=50, password=pw)
                        erasure_res['sent'] = len(send_out.get('sent', []))
                    except Exception as exc:
                        erasure_res['send_notice'] = str(exc)
            report['pillars']['erasure'] = erasure_res

            status_after = center.get_status()
            enf_res['total_cases'] = status_after.get('requests', 0)
            enf_res['overdue_count'] = status_after.get('overdue_count', 0)
            report['pillars']['enforcement'] = enf_res

            cfg = center.load_wizard_config()
            cfg.update({'completed': True, 'erasure_opt_in': bool(status_before.get('you')), 'deadline_monitoring': True})
            center.save_wizard_config(cfg)

            self.last_report = report
            return report

    def start_background(self, interval_seconds: int = 900, **cycle_kwargs) -> dict:
        """Start periodic background autopilot cycles (15 min while drafts remain, 6h for ongoing monitoring)."""
        if self.running:
            return {'running': True, 'message': 'Autopilot läuft bereits.'}
        self._stop_event.clear()
        self.running = True
        self.cycles_completed = getattr(self, 'cycles_completed', 0)
        self.last_run_ts = getattr(self, 'last_run_ts', 0)
        base_interval = max(60, int(interval_seconds))

        def _loop():
            while not self._stop_event.is_set():
                wait_for = base_interval
                try:
                    rep = self.run_cycle(**cycle_kwargs)
                    self.cycles_completed += 1
                    self.last_run_ts = int(time.time())
                    er = rep.get('pillars', {}).get('erasure', {})
                    if not er.get('drafts_created') and not er.get('sent'):
                        wait_for = max(base_interval, 21600)
                except Exception:
                    pass
                if self._stop_event.wait(wait_for):
                    break
            self.running = False

        self._thread = threading.Thread(target=_loop, daemon=True)
        self._thread.start()
        return {'running': True, 'interval_seconds': base_interval, 'cycles_completed': self.cycles_completed}

    def stop_background(self) -> dict:
        """Stop background autopilot cycles."""
        self._stop_event.set()
        self.running = False
        return {'running': False, 'cycles_completed': getattr(self, 'cycles_completed', 0)}

    def status(self) -> dict:
        return {
            'running': self.running,
            'cycles_completed': getattr(self, 'cycles_completed', 0),
            'last_run_ts': getattr(self, 'last_run_ts', 0),
        }


AUTOPILOT = AutopilotRunner()


def _resolve_account_password(acc: dict) -> str:
    pw = str(acc.get('password') or '').strip()
    if pw:
        return pw
    cmd = acc.get('password_cmd')
    if cmd:
        import subprocess
        try:
            proc = subprocess.run(cmd if isinstance(cmd, list) else ['sh', '-c', str(cmd)],
                                  capture_output=True, text=True, timeout=20, check=False)
            if proc.returncode == 0:
                return proc.stdout.strip()
        except Exception:
            pass
    return ''


def run_multi_account_service(accounts_file: str | None = None, interval_seconds: int = 900, once: bool = False) -> None:
    """Run continuous 4-pillar protection & multi-account data-broker erasure/IMAP monitoring."""
    import json
    import os
    import signal
    from pathlib import Path
    import real_obfuscation
    import system_apply

    cfg_path = Path(accounts_file or (Path.home() / '.schroedinger' / 'service_accounts.json'))
    stop_flag = threading.Event()

    def _handle_sig(_signum, _frame):
        stop_flag.set()

    signal.signal(signal.SIGTERM, _handle_sig)
    signal.signal(signal.SIGINT, _handle_sig)

    real_obfuscation.OBFUSCATION_LOOP.start(interval_seconds=6.0, batch_size=2)
    try:
        system_apply.collect_telemetry_domains(fetch_lists=True)
    except Exception:
        pass

    while not stop_flag.is_set():
        accounts: list[dict] = []
        if cfg_path.is_file():
            try:
                data = json.loads(cfg_path.read_text(encoding='utf-8'))
                accounts = data.get('accounts', []) if isinstance(data, dict) else list(data)
            except Exception:
                accounts = []

        for acc in accounts:
            if stop_flag.is_set():
                break
            email_addr = str(acc.get('email') or '').strip()
            if not email_addr:
                continue
            dr_dir = Path(acc.get('data_rights_dir') or (Path.home() / '.schroedinger' / 'accounts' / email_addr.replace('@', '_at_') / 'data_rights'))
            dr_dir.mkdir(parents=True, exist_ok=True)
            try:
                os.chmod(dr_dir, 0o700)
            except OSError:
                pass
            os.environ['SCHROEDINGER_DATA_RIGHTS_HOME'] = str(dr_dir)
            if acc.get('smtp_host'):
                os.environ['FDB_SMTP_HOST'] = str(acc['smtp_host'])
            else:
                os.environ.pop('FDB_SMTP_HOST', None)
            if acc.get('smtp_user'):
                os.environ['FDB_SMTP_USER'] = str(acc['smtp_user'])
            else:
                os.environ.pop('FDB_SMTP_USER', None)
            pw = _resolve_account_password(acc)
            try:
                status = center.get_status()
                if not status.get('profile'):
                    center.configure_profile(
                        name=str(acc.get('name') or email_addr.split('@')[0]),
                        email=email_addr,
                        place=str(acc.get('place') or 'eu'),
                    )
                rep = AUTOPILOT.run_cycle(
                    dns_choice=str(acc.get('dns_choice') or 'keep'),
                    launch_browser=False,
                    real_obfuscation_enabled=False,
                    include_international=bool(acc.get('include_international', True)),
                    auto_draft_limit=500,
                    auto_send=bool(pw),
                    auto_imap=bool(pw),
                    smtp_password=pw,
                )
                er = rep.get('pillars', {}).get('erasure', {})
                enf = rep.get('pillars', {}).get('enforcement', {})
                print(
                    f"[SERVICE] {email_addr}: cases={enf.get('total_cases', 0)} "
                    f"sent={er.get('sent', 0)} imap_replies={enf.get('imap_replies', 0)}",
                    flush=True,
                )
            except Exception as exc:
                print(f"[SERVICE] {email_addr}: error={exc}", flush=True)
        if once or stop_flag.wait(max(60, int(interval_seconds))):
            break

    real_obfuscation.OBFUSCATION_LOOP.stop()


def local_minimodel_supervise(status_summary: dict, model: str = 'qwen3:1.7b', timeout: float = 10.0) -> str | None:
    """Optional local-only Ollama minimodel check on 127.0.0.1:11434 (never contacts cloud)."""
    import json
    import urllib.request
    payload = json.dumps({
        'model': model,
        'prompt': (
            'Summarize this privacy service status in one short German sentence without inventing numbers: '
            + json.dumps(status_summary, ensure_ascii=False)[:1500]
        ),
        'stream': False,
    }).encode('utf-8')
    try:
        req = urllib.request.Request(
            'http://127.0.0.1:11434/api/generate',
            data=payload,
            headers={'Content-Type': 'application/json'},
            method='POST',
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode('utf-8', errors='replace'))
        return str(data.get('response') or '').strip() or None
    except Exception:
        return None
