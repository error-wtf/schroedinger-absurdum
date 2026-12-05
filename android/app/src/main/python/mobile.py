"""Adapter used by the native Android activity."""
import json
from pathlib import Path

import engine
import privacy_lab


def sample(seed_dir, data_dir):
    records = engine.sample_local(Path(seed_dir), Path(data_dir), 8)
    return '\n\n'.join(f"{row['persona']}\n{row['query']}" for row in records)


def benchmark():
    result = privacy_lab.run(42, 1000)
    return json.dumps(result, indent=2, ensure_ascii=False)


def draft():
    from data_rights import render

    return render('auskunft')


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
