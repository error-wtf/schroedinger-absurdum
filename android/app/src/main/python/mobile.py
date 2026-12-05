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
