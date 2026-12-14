"""Unified, strictly isolated Data Rights Center & Case Management for SCHRÖDINGER ABSURDUM.

All real personal data, case files, and mail credentials live exclusively in
SCHROEDINGER_DATA_RIGHTS_HOME (~/.schroedinger/data_rights, mode 0o700) and are
never shared with fictional personas or persona_mcp.py.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import time
from zipfile import ZIP_DEFLATED, ZipFile

import data_rights as gdpr_templates
from data_rights_core import (
    addresses,
    browser as isolated_browser,
    clock,
    errors,
    inbound,
    laws,
    outbound,
    pages,
    person,
    records,
    replies,
    roster,
    storage,
    tracker,
)

# Honest case states distinguishing claims from independent verification.
CASE_STATES = {
    'draft': 'Entwurf erstellt',
    'form': 'Webformular offen',
    'sent': 'Antrag versendet',
    'received': 'Eingang bestätigt',
    'done': 'Löschung behauptet (unbestätigt)',
    'verified_erased': 'Löschung unabhängig überprüft',
    'no_record': 'Keine Daten gespeichert',
    'refused': 'Abgelehnt',
    'wants_id': 'Ausweiskopie gefordert (nicht senden)',
    'use_form': 'Verweist auf Webformular',
    'wants_details': 'Weitere Angaben gefordert',
    'click_link': 'Bestätigungslink erhalten (manuell prüfen)',
    'bounced': 'Unzustellbar (Bounce)',
    'moved': 'Neue Adresse genannt',
    'unclear': 'Antwort unklar (manuell prüfen)',
}

EU_PLACES = {'eu', 'uk', 'switzerland'}


def data_rights_home() -> Path:
    """Return the isolated 0o700 directory for real data-rights cases."""
    return storage.home()


def wizard_state_path() -> Path:
    return data_rights_home() / 'wizard_config.json'


def load_wizard_config() -> dict:
    path = wizard_state_path()
    if not path.exists():
        return {
            'completed': False,
            'erasure_opt_in': False,
            'place': 'eu',
            'include_us_unverified_gdpr': False,
            'auto_drafts': True,
            'send_approval_required': True,
            'deadline_monitoring': True,
            'mailbox_configured': False,
        }
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_wizard_config(config: dict) -> Path:
    path = wizard_state_path()
    tmp = path.with_suffix('.tmp')
    tmp.touch(mode=0o600)
    storage.only_you(tmp, 0o600)
    tmp.write_text(json.dumps(config, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    os.replace(tmp, path)
    return path


def _gdpr_applicability(key: str, broker: dict) -> str:
    """Classify GDPR applicability without assuming US-only registries fall under GDPR."""
    only = broker.get('only')
    if only and set(only) & EU_PLACES:
        return 'eu_verified'
    if key.startswith(('ca-', 'or-', 'tx-')) and not (only and set(only) & EU_PLACES):
        return 'us_registry_unverified_gdpr'
    if key.startswith('app-'):
        return 'global_platform'
    return 'international_checked' if broker.get('checked') else 'unverified_gdpr'


def _ensure_brokers_loaded(state: dict) -> None:
    """Populate state['brokers'] from bundled offline lists if empty, without network calls."""
    if not state.get('brokers'):
        from data_rights_core import registry
        shipped = json.loads(registry.BUNDLED_LIST.read_text(encoding='utf-8')) if registry.BUNDLED_LIST.exists() else {}
        state['brokers'] = registry.usable(shipped.get('brokers', {}))
    else:
        roster.keep_current(state)


def list_brokers(query: str = '', *, place: str = 'eu', include_us_unverified: bool = False, limit: int = 200) -> list[dict]:
    """Search the broker directory with explicit GDPR applicability metadata."""
    with storage.one_at_a_time():
        state = storage.load()
        _ensure_brokers_loaded(state)
        brokers = state.get('brokers', {})
    needle = query.strip().lower()
    out = []
    for key, broker in sorted(brokers.items(), key=lambda item: item[1].get('name', '').lower()):
        if broker.get('same_as'):
            continue
        if needle and needle not in broker.get('name', '').lower() and needle not in key.lower():
            continue
        scope = _gdpr_applicability(key, broker)
        if place in EU_PLACES and not include_us_unverified and scope == 'us_registry_unverified_gdpr':
            continue
        out.append({
            'key': key,
            'name': broker.get('name', ''),
            'email': broker.get('email', ''),
            'website': broker.get('website', ''),
            'rights_url': broker.get('rights_url', ''),
            'source': broker.get('source', ''),
            'checked': broker.get('checked', ''),
            'only': broker.get('only', []),
            'gdpr_scope': scope,
        })
        if len(out) >= limit:
            break
    return out


def configure_profile(
    *,
    name: str,
    email: str,
    place: str = 'eu',
    city: str = '',
    region: str = '',
    country: str = '',
    email2: str = '',
    reply_only: bool = False,
) -> dict:
    """Save the user's minimized data-rights profile in isolated 0o600 storage."""
    with storage.one_at_a_time():
        state = storage.load()
        _ensure_brokers_loaded(state)
        profile = person.set_profile(state, name, email, city, region, country, place, email2, reply_only, '')
        tracker.redraft(state)
        storage.save(state)
        return dict(profile)


def get_status() -> dict:
    """Return a clean summary of profile, cases, deadlines, and verification states."""
    with storage.one_at_a_time():
        state = storage.load()
        _ensure_brokers_loaded(state)
        summary = tracker.status(state)
        now = clock.now()
        requests = state.get('requests', {})
        overdue = [
            {
                'ref': ref,
                'broker': state.get('brokers', {}).get(req.get('broker', ''), {}).get('name', req.get('broker', '')),
                'state': req.get('state', ''),
                'due_at': req.get('due_at', 0),
                'days_overdue': max(1, int((now - req.get('due_at', 0)) // clock.DAY)),
            }
            for ref, req in requests.items()
            if req.get('state') in ('sent', 'received') and req.get('due_at', 0) and req['due_at'] < now
        ]
        by_state: dict[str, int] = {}
        for req in requests.values():
            st = req.get('state', 'unknown')
            by_state[st] = by_state.get(st, 0) + 1
        summary['by_state'] = by_state
        summary['overdue'] = overdue
        summary['overdue_count'] = len(overdue)
        summary['wizard'] = load_wizard_config()
        summary['storage_dir'] = str(data_rights_home())
        return summary


def list_cases(state_filter: str = '') -> list[dict]:
    """List all tracked data-rights cases with human-readable status and deadlines."""
    with storage.one_at_a_time():
        state = storage.load()
        brokers = state.get('brokers', {})
        now = clock.now()
        cases = []
        for ref, req in sorted(state.get('requests', {}).items(), key=lambda kv: kv[1].get('sent_at', 0), reverse=True):
            st = req.get('state', 'draft')
            if state_filter and st != state_filter:
                continue
            due = req.get('due_at', 0)
            broker = brokers.get(req.get('broker', ''), {})
            cases.append({
                'ref': ref,
                'broker_key': req.get('broker', ''),
                'broker_name': broker.get('name', req.get('broker', '')),
                'email': broker.get('email', ''),
                'rights_url': broker.get('rights_url', ''),
                'action': req.get('action', 'erasure'),
                'law': req.get('law', ''),
                'state': st,
                'state_label': CASE_STATES.get(st, st),
                'overdue': bool(st in ('sent', 'received') and due and due < now),
                'sent_at': req.get('sent_at', 0),
                'due_at': due,
                'verified_at': req.get('verified_at', 0),
                'verification_note': req.get('verification_note', ''),
                'subject': req.get('subject', ''),
                'draft': req.get('draft', ''),
                'answers_count': len(req.get('answers', [])),
                'log': req.get('log', []),
            })
        return cases


def prepare_gdpr_case(action: str, recipient_name: str, recipient_email: str = '', *, note: str = '') -> dict:
    """Create a tracked local case for any of the 7 German GDPR actions (Art. 15-21, 77 DSGVO)."""
    if action not in gdpr_templates.REQUESTS:
        raise errors.Oops(f'Unbekannte DSGVO-Aktion: {action}')
    recipient_name = ' '.join(str(recipient_name or '').split())[:200]
    if not recipient_name:
        raise errors.Oops('Bitte einen Empfänger / Verantwortlichen angeben.')
    body = gdpr_templates.render(action)
    if note:
        body = f'{body}\n\nZusätzlicher Hinweis:\n{note.strip()}'
    title, _ = gdpr_templates.REQUESTS[action]
    with storage.one_at_a_time():
        state = storage.load()
        _ensure_brokers_loaded(state)
        profile = state.get('profile') or {'name': '[Name]', 'email': 'noreply@localhost'}
        if recipient_email:
            broker_key = roster.add_broker(state, recipient_name, recipient_email, '', by_assistant=False)
        else:
            broker_key = 'gdpr-' + records.new_ref()[4:]
            state['brokers'][broker_key] = {
                'name': recipient_name,
                'email': '',
                'website': '',
                'source': 'manual gdpr case',
            }
        ref = records.new_ref()
        subject = f'{title} [{ref}]'
        request = {
            'ref': ref,
            'broker': broker_key,
            'law': 'gdpr',
            'action': action,
            'state': 'draft',
            'subject': subject,
            'body': body,
            'sent_at': 0,
            'due_at': 0,
            'answers': [],
        }
        if recipient_email:
            request['draft'] = outbound.write_draft(profile, recipient_email, subject, body, ref, 'request')
        else:
            request['via'] = 'manual'
        records.log(request, f'DSGVO-Entwurf ({action}) erstellt.')
        state['requests'][ref] = request
        storage.save(state)
        return dict(request)


def prepare_broker_drafts(limit: int = 20, match: str = '', *, forms: bool = False) -> list[dict]:
    """Generate local deletion/opt-out drafts for matching brokers without sending anything."""
    with storage.one_at_a_time():
        state = storage.load()
        _ensure_brokers_loaded(state)
        made = tracker.prepare(state, limit=limit, match=match, forms=forms)
        if made:
            pages.write_send_page(state)
            if forms:
                pages.write_forms_page(state)
        storage.save(state)
        return [dict(item) for item in made]


def auto_populate_eu_recipients(
    limit: int = 500,
    *,
    include_forms: bool = True,
    include_international: bool = False,
) -> list[dict]:
    """Automatically create draft/form cases for all verified EU (and optionally international) data brokers."""
    with storage.one_at_a_time():
        state = storage.load()
        _ensure_brokers_loaded(state)
        brokers = state.get('brokers', {})
        existing = {r.get('broker') for r in state.get('requests', {}).values()}
        profile = state.get('profile') or {'name': '[Name]', 'email': 'noreply@localhost', 'place': 'eu'}
        law = laws.PLACES.get(profile.get('place', 'eu'), ('European Union', 'gdpr'))[1]
        made: list[dict] = []
        for key, broker in sorted(brokers.items(), key=lambda item: item[1].get('name', '').lower()):
            if len(made) >= limit:
                break
            if key in existing or broker.get('same_as'):
                continue
            has_email = bool(broker.get('email'))
            has_form = bool(addresses.form_url(broker))
            if not has_email and not (include_forms and has_form):
                continue
            scope = _gdpr_applicability(key, broker)
            if not include_international and scope != 'eu_verified':
                continue
            forms = not has_email
            target_law = law if scope == 'eu_verified' else ('ccpa' if key.startswith(('ca-', 'or-', 'tx-')) else law)
            ref = records.new_ref()
            subject, body = tracker.write_letter(profile, broker, key, target_law, ref, forms, False)
            req = {
                'ref': ref,
                'broker': key,
                'law': target_law,
                'action': 'loeschung',
                'state': 'form' if forms else 'draft',
                'subject': subject,
                'body': body,
                'sent_at': 0,
                'due_at': 0,
                'answers': [],
            }
            if forms:
                req['via'] = 'form'
            else:
                req['draft'] = outbound.write_draft(profile, broker['email'], subject, body, ref, 'request')
            records.log(req, 'Empfänger automatisch für vollständige Löschung angelegt.')
            state['requests'][ref] = req
            made.append(dict(req))
        if made:
            if state.get('profile'):
                pages.write_send_page(state)
                if any(r.get('via') == 'form' for r in made):
                    pages.write_forms_page(state)
            storage.save(state)
        return made


def escalate_overdue_and_refused() -> list[dict]:
    """Create formal Art. 77 DSGVO supervisory authority complaints for refused or overdue cases."""
    now = clock.now()
    created: list[dict] = []
    with storage.one_at_a_time():
        state = storage.load()
        brokers = state.get('brokers', {})
        requests = state.get('requests', {})
        already_escalated = {r.get('escalated_from') for r in requests.values() if r.get('escalated_from')}
        targets = [
            (ref, req)
            for ref, req in requests.items()
            if ref not in already_escalated
            and (
                req.get('state') in ('refused', 'wants_id')
                or (req.get('state') in ('sent', 'received') and req.get('due_at', 0) and req['due_at'] < now)
            )
        ]
    for ref, req in targets:
        broker_name = brokers.get(req.get('broker', ''), {}).get('name', req.get('broker', ''))
        note = f'Eskalation zu Fall {ref} ({broker_name}), Status: {req.get("state")}'
        esc = prepare_gdpr_case('beschwerde', f'Aufsichtsbehörde gegen {broker_name}', '', note=note)
        with storage.one_at_a_time():
            st = storage.load()
            if esc['ref'] in st.get('requests', {}):
                st['requests'][esc['ref']]['escalated_from'] = ref
                storage.save(st)
        created.append(esc)
    return created


def send_page_path() -> Path:
    """Ensure local mailto send page exists and return its path."""
    with storage.one_at_a_time():
        state = storage.load()
        if not state.get('profile'):
            raise errors.Oops('Bitte zuerst Name und E-Mail speichern, damit die Sendeseite erzeugt werden kann.')
        return Path(pages.write_send_page(state))


def mark_case_sent(refs: list[str]) -> list[str]:
    """Mark draft or form cases as sent and start their legal deadline clock."""
    with storage.one_at_a_time():
        state = storage.load()
        done = tracker.mark_sent(state, refs)
        storage.save(state)
        return done


def verify_case_erased(ref: str, note: str = 'Unabhängig durch Nutzer geprüft') -> dict:
    """Upgrade a claimed deletion ('done') or open case to independently verified ('verified_erased')."""
    with storage.one_at_a_time():
        state = storage.load()
        req = state.get('requests', {}).get(ref)
        if not req:
            raise errors.Oops(f'Unbekannte Fall-Referenz: {ref}')
        req['state'] = 'verified_erased'
        req['verified_at'] = clock.now()
        req['verification_note'] = str(note or '').strip()[:500]
        records.log(req, f'Unabhängig überprüft: {req["verification_note"]}')
        storage.save(state)
        return dict(req)


def classify_untrusted_reply(ref: str, reply_text: str) -> dict:
    """Deterministically classify an untrusted broker reply without executing links or LLM calls."""
    with storage.one_at_a_time():
        state = storage.load()
        result = replies.read_reply(state, ref, reply_text)
        storage.save(state)
        return result


def create_reminder_drafts() -> dict:
    """Find overdue cases and generate local reminder drafts without sending."""
    with storage.one_at_a_time():
        state = storage.load()
        out = tracker.chase(state)
        storage.save(state)
        return out


def send_approved_drafts(limit: int = 10, password: str | None = None) -> dict:
    """Explicitly send prepared drafts via SMTP (only when user-authorized and configured)."""
    pw = password or os.environ.get('SCHROEDINGER_SMTP_PASS') or os.environ.get('FDB_SMTP_PASS') or ''
    if not pw:
        raise errors.Oops('Kein SMTP-App-Passwort angegeben. Nutze lokale Entwürfe oder setze ein App-Passwort.')
    with storage.one_at_a_time():
        state = storage.load()
        if password:
            os.environ['FDB_SMTP_PASS'] = password
        sent = tracker.send_all(state, limit=limit)
        held = tracker.held(state)
        storage.save(state)
        return {'sent': sent, 'held': held}


def check_mailbox_readonly(password: str | None = None) -> dict:
    """Read broker replies over read-only IMAP without marking messages read."""
    pw = password or os.environ.get('SCHROEDINGER_SMTP_PASS') or os.environ.get('FDB_SMTP_PASS') or ''
    if not pw:
        raise errors.Oops('Kein IMAP-App-Passwort angegeben.')
    with storage.one_at_a_time():
        state = storage.load()
        if password:
            os.environ['FDB_SMTP_PASS'] = password
        missing: list[str] = []
        found = inbound.inbox(state, missing=missing)
        storage.save(state)
        return {'new_replies': len(found), 'replies': found, 'folders_not_found': missing}


def export_evidence_zip(destination: Path) -> Path:
    """Export all cases, audit logs, and status summaries as a verifiable ZIP archive."""
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    cases = list_cases()
    status = get_status()
    report_lines = [
        '# SCHRÖDINGER ABSURDUM — Nachweisexport (Data Rights Center)',
        '',
        f'- Exportzeitpunkt (UTC): {time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}',
        f'- Fälle gesamt: {len(cases)}',
        f'- Überfällige Fälle: {status.get("overdue_count", 0)}',
        '',
        '## Fallübersicht',
        '',
    ]
    for c in cases:
        report_lines.append(
            f"- **{c['ref']}** | {c['broker_name']} | Status: `{c['state']}` ({c['state_label']}) | Aktion: `{c['action']}`"
        )
    with ZipFile(destination, 'w', compression=ZIP_DEFLATED) as zf:
        zf.writestr('evidence_report.md', '\n'.join(report_lines) + '\n')
        zf.writestr('cases.json', json.dumps({'status': status, 'cases': cases}, indent=2, ensure_ascii=False) + '\n')
    return destination


def launch_isolated_browser_profile(profile_name: str, url: str = 'about:blank') -> dict:
    """Start Chromium/Chrome/Edge/Brave in an isolated profile over OS pipes (no TCP port)."""
    safe_name = ''.join(c if c.isalnum() or c in '-_' else '-' for c in profile_name.strip().lower()) or 'default'
    profile_dir = data_rights_home() / 'browser_profiles' / safe_name
    profile_dir.mkdir(parents=True, exist_ok=True)
    storage.only_you(profile_dir, 0o700)
    browser_name, browser_path = isolated_browser.find()
    flags = [
        f'--user-data-dir={profile_dir}',
        '--no-first-run',
        '--no-default-browser-check',
        url,
    ]
    proc, wire = isolated_browser.launch([browser_path], flags)
    return {'browser': browser_name, 'pid': proc.pid, 'profile_dir': str(profile_dir), 'wire': wire, 'process': proc}
