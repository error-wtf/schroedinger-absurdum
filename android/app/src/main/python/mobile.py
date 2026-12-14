"""Adapter used by the native Android activity."""
import json
from pathlib import Path

import engine
import privacy_lab


def sample(seed_dir, data_dir):
    records = engine.sample_local(Path(seed_dir), Path(data_dir), 8)
    return '\n\n'.join(f"{row['persona']}\n{row['query']}" for row in records)


def list_persona_names(seed_dir, data_dir):
    names = sorted(engine.catalog_ids(Path(seed_dir), Path(data_dir)))
    return json.dumps(names, ensure_ascii=False)


def obfuscate_real(seed_dir='', data_dir='', count=3, persona=''):
    import real_obfuscation
    if seed_dir:
        engine.ROOT = Path(seed_dir)
    if data_dir:
        engine.DATA_ROOT = Path(data_dir)
    personas = [persona.strip()] if persona and persona.strip() and persona.strip() != 'ALL' else None
    return json.dumps(real_obfuscation.run_real_obfuscation(personas=personas, count=int(count), delay_seconds=1.0), indent=2, ensure_ascii=False)


def start_obf_loop(seed_dir, data_dir, interval_seconds=15.0, batch_size=2, persona=''):
    import real_obfuscation
    engine.ROOT = Path(seed_dir)
    engine.DATA_ROOT = Path(data_dir)
    personas = [persona.strip()] if persona and persona.strip() and persona.strip() != 'ALL' else None
    res = real_obfuscation.OBFUSCATION_LOOP.start(
        interval_seconds=max(3.0, float(interval_seconds)),
        batch_size=max(1, min(5, int(batch_size))),
        personas=personas,
    )
    return json.dumps(res, indent=2, ensure_ascii=False)


def stop_obf_loop():
    import real_obfuscation
    return json.dumps(real_obfuscation.OBFUSCATION_LOOP.stop(), indent=2, ensure_ascii=False)


def obf_loop_status():
    import real_obfuscation
    loop = real_obfuscation.OBFUSCATION_LOOP
    return json.dumps({
        'running': loop.running,
        'total_sent': loop.total_sent,
        'last_batch': loop.last_batch[-5:] if loop.last_batch else [],
    }, indent=2, ensure_ascii=False)


def run_autopilot(seed_dir, data_dir, name, email, mail_user='', password='', smtp_host='', include_international=False, obf_loop=True):
    import os
    engine.ROOT = Path(seed_dir)
    engine.DATA_ROOT = Path(data_dir)
    os.environ['SCHROEDINGER_DATA_RIGHTS_HOME'] = str(Path(data_dir) / 'data_rights')
    if mail_user.strip():
        os.environ['FDB_SMTP_USER'] = mail_user.strip()
    else:
        os.environ.pop('FDB_SMTP_USER', None)
    if smtp_host.strip():
        os.environ['FDB_SMTP_HOST'] = smtp_host.strip()
    else:
        os.environ.pop('FDB_SMTP_HOST', None)

    import autopilot
    import data_rights_center as center
    import real_obfuscation

    if name.strip() and email.strip():
        center.configure_profile(name=name.strip(), email=email.strip(), place='eu')
    pw = password.strip()
    report = autopilot.AUTOPILOT.run_cycle(
        dns_choice='keep',
        launch_browser=False,
        real_obfuscation_enabled=True,
        include_international=bool(include_international),
        auto_draft_limit=500,
        auto_send=bool(pw),
        auto_imap=bool(pw),
        smtp_password=pw,
    )
    if obf_loop:
        report['pillars']['obfuscation']['loop'] = real_obfuscation.OBFUSCATION_LOOP.start(interval_seconds=15.0, batch_size=2)
    bg = autopilot.AUTOPILOT.start_background(
        interval_seconds=900,
        dns_choice='keep',
        include_international=bool(include_international),
        auto_send=bool(pw),
        auto_imap=bool(pw),
        smtp_password=pw,
    )
    report['background_daemon'] = bg
    return json.dumps(report, indent=2, ensure_ascii=False)


def stop_autopilot():
    import autopilot
    import real_obfuscation
    return json.dumps({
        'autopilot': autopilot.AUTOPILOT.stop_background(),
        'obfuscation_loop': real_obfuscation.OBFUSCATION_LOOP.stop(),
    }, indent=2, ensure_ascii=False)


def autopilot_status():
    import autopilot
    import real_obfuscation
    return json.dumps({
        'autopilot': autopilot.AUTOPILOT.status(),
        'obfuscation_loop': {'running': real_obfuscation.OBFUSCATION_LOOP.running, 'total_sent': real_obfuscation.OBFUSCATION_LOOP.total_sent},
    }, indent=2, ensure_ascii=False)


def benchmark():
    result = privacy_lab.run(42, 1000)
    return json.dumps(result, indent=2, ensure_ascii=False)


def draft():
    from data_rights import render

    return render('auskunft')


def draft_action(action='auskunft'):
    from data_rights import render

    return render(action)


def dns_preview(choice, protocol='dns', primary='', secondary='', endpoint=''):
    from shield_setup import dns_plan

    row = dns_plan('android', choice, protocol, primary, secondary, endpoint)
    detail = row['endpoint'] or ', '.join(row['servers']) or '—'
    return '\n'.join(line for line in (row['choices'][choice], f'Resolver: {detail}', row['adapter'],
                     row['provider_notice'], row['checks_before_change'] or 'Kein Providerwechsel und keine Installation.',
                     'Vorschau – keine DNS- oder VPN-Änderung. Personas bleiben unabhängig.') if line)


def dns_preview_data(choice, protocol='dns', primary='', secondary='', endpoint=''):
    from shield_setup import dns_plan

    row = dns_plan('android', choice, protocol, primary, secondary, endpoint)
    return json.dumps({'display': dns_preview(choice, protocol, primary, secondary, endpoint),
                       'dot_hostname': (row['endpoint'] or '') if row['protocol'] == 'dot' else ''}, ensure_ascii=False)


def edit(seed, data, name, bio, story, topic, replace):
    from persona_sources import studio
    root, storage = Path(seed), Path(data)
    target = studio(storage, name, bio, story, topic, replace=replace, resource_root=root)
    if target.name not in engine.catalog_ids(root, storage):
        raise ValueError('Persona konnte nicht indexiert werden.')
    return f'Persona {target.name} gespeichert und indexiert.'


def export_zip(seed, data, destination):
    from persona_sources import export
    return export(Path(data), Path(destination), resource_root=Path(seed))


def import_zip(seed, data, source):
    from persona_sources import import_archive
    root, storage = Path(seed), Path(data)
    added = import_archive(storage, Path(source), resource_root=root)
    if not set(added) <= set(engine.catalog_ids(root, storage)):
        raise ValueError('Import konnte nicht indexiert werden.')
    return 'Importiert: ' + ', '.join(added)


def export_adguard_hosts(data_dir):
    import system_apply
    domains = system_apply.collect_telemetry_domains(fetch_lists=True)
    text = '# SCHROEDINGER ABSURDUM — AdGuard + HaGeZi + Android/Broker Hosts\n' + system_apply.build_hosts_block(
        domains, per_line=1, include_ipv6=False
    )
    out = Path(data_dir) / 'schroedinger-adguard-hosts.txt'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding='utf-8')
    return json.dumps({
        'ok': True,
        'domains_blocked': len(domains),
        'hosts_file': str(out),
        'hint': 'Nutze diese Datei direkt in AdAway / PersonalDNSfilter / RethinkDNS oder aktiviere AdGuard Private DNS (dns.adguard-dns.com).',
    }, ensure_ascii=False, indent=2)
