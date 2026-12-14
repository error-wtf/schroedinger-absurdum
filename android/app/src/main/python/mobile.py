"""Adapter used by the native Android activity."""
import json
from pathlib import Path

import engine
import privacy_lab


def sample(seed_dir, data_dir):
    records = engine.sample_local(Path(seed_dir), Path(data_dir), 8)
    return '\n\n'.join(f"{row['persona']}\n{row['query']}" for row in records)


def obfuscate_real(count=4):
    import real_obfuscation
    return json.dumps(real_obfuscation.run_real_obfuscation(count=count, delay_seconds=0.3), indent=2, ensure_ascii=False)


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
