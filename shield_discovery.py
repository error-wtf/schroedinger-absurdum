"""Offline analysis of explicitly imported, pre-aggregated domain counts."""
import argparse
import json
import re
from pathlib import Path

from shield import load_snapshot, read_bounded
from shield_hosts import domain_name, protected

OBS_LIMIT = 1_000_000
COUNT = re.compile(r'[1-9][0-9]{0,8}\Z', re.ASCII)


def analyze(raw, snapshot=None):
    if len(raw) > OBS_LIMIT:
        raise ValueError('observation file too large')
    lines = raw.decode('utf-8-sig').splitlines()
    if not lines or lines[0] != 'domain\tcount' or len(lines) > 10_001:
        raise ValueError('expected domain<TAB>count header and up to 10,000 rows')
    data = {}
    feeds = snapshot['domains'] if snapshot is not None else {}
    exceptions = set(snapshot['allow']) if snapshot is not None else set()
    for index, line in enumerate(lines[1:], 2):
        values = line.split('\t')
        if len(values) != 2 or not COUNT.fullmatch(values[1]):
            raise ValueError(f'line {index}: expected domain and positive count only')
        try:
            domain = domain_name(values[0])
        except ValueError as exc:
            raise ValueError(f'line {index}: invalid domain (no URL, IP or other metadata)') from exc
        if domain not in data:
            sources = feeds.get(domain, [])
            label = ('protected' if protected(domain) else 'allowlisted' if domain in exceptions else
                     'list-match-not-proof' if sources else 'unknown')
            data[domain] = {'count': 0, 'classification': label, 'sources': sources}
        data[domain]['count'] += int(values[1])
    return {'measurement': 'imported domain counters, no packet capture', 'observed_domains': len(data),
            'unknown_domains': sum(x['classification'] == 'unknown' for x in data.values()),
            'blocked_connections': None, 'proposals': [], 'domains': data}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('observations', type=Path)
    parser.add_argument('--snapshot', type=Path)
    args = parser.parse_args()
    try:
        result = analyze(read_bounded(args.observations, OBS_LIMIT),
                         load_snapshot(args.snapshot) if args.snapshot else None)
        print(json.dumps(result, ensure_ascii=False))
    except (ValueError, OSError, RecursionError) as exc:
        parser.exit(2, f'Shield Discovery: {exc}\n')


if __name__ == '__main__':
    main()
