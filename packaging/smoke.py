"""Assert that an installed platform's real launcher can generate and run the local Lab."""
import argparse
import json
from pathlib import Path
import subprocess


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--expect-persona')
    p.add_argument('command', nargs=argparse.REMAINDER)
    a = p.parse_args()
    cmd = a.command[1:] if a.command[:1] == ['--'] else a.command
    assert cmd, 'real launcher command required'
    def run(*items):
        return subprocess.check_output([*cmd, *items], timeout=35, encoding='utf-8')
    catalog = json.loads(run('catalog'))
    assert len(set(catalog)) >= 48 and 'BASS' in catalog and 'NOETHER' in catalog
    if a.expect_persona:
        assert a.expect_persona in catalog
    generated = [json.loads(row) for row in run('sample', '--count', '3').splitlines()]
    assert len(generated) == 3 and all(row.get('query') and row['persona'] in catalog for row in generated)
    lab = json.loads(run('lab', '--users', '40', '--seed', '193'))
    assert lab['model'] == 'categorical naive Bayes' and lab['test_users'] == 40
    assert lab['external_requests'] == 0 and len(lab['results']) >= 2
    print(json.dumps({'result': 'LAUNCHER_CATALOG_SAMPLE_LAB_OK', 'persona_count': len(catalog),
                      'sample_count': len(generated), 'lab_users': lab['test_users']}))


if __name__ == '__main__':
    main()
