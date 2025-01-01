#!/usr/bin/env python3
"""Read-only capability detection; no installation, cloud requests or model inference."""
import json, shutil, sqlite3, sys
from contextlib import closing
from io import TextIOWrapper
from platform_support import detect_platform

def detect():
    ollama=shutil.which('ollama'); hermes=shutil.which('hermes')
    try:
        with closing(sqlite3.connect(':memory:')) as db: db.execute('CREATE VIRTUAL TABLE test USING fts5(value)')
        fts=True
    except sqlite3.Error: fts=False
    return {'platform_capabilities':detect_platform(),'python':sys.version.split()[0],'sqlite':sqlite3.sqlite_version,'fts5':fts,'ollama_detected':bool(ollama),'local_models':[],'preferred_model_available':None,'local_model_check_error':None,'optional_supervisor_detected':bool(hermes),'mode':'snapshot','optional_local_generation_candidate':None,'note':'Offline check of executables and SQLite. Installed models are not queried.'}
if __name__ == '__main__':
    import argparse

    from shield_setup import DNS_CHOICES, PROTOCOLS, detect_current_dns, dns_plan

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dns-setup', action='store_true', help='Offline DNS setup plan, not an installer action')
    parser.add_argument('--choice', choices=DNS_CHOICES, default='keep')
    parser.add_argument('--protocol', choices=PROTOCOLS, default='dns')
    parser.add_argument('--primary', default='')
    parser.add_argument('--secondary', default='')
    parser.add_argument('--endpoint', default='')
    parser.add_argument('--detect-current', action='store_true', help='Read local resolver settings without changing them')
    parser.add_argument('--probe-resolver', metavar='IP', help='Test one IP from the selected DNS/DoT/DoH plan with example.org A')
    parser.add_argument('--approve-dns-probe', action='store_true', help='Explicitly allow that one query to the selected server')
    args = parser.parse_args()
    try:
        if args.dns_setup:
            platform = detect_platform()['platform']
            result = dns_plan(platform, args.choice, args.protocol, args.primary, args.secondary, args.endpoint)
            if args.detect_current:
                result['observed_dns'] = detect_current_dns(platform)
            if args.probe_resolver is not None:
                from dns_probe import probe_plan

                result['probe'] = probe_plan(result, args.probe_resolver, approved=args.approve_dns_probe)
            elif args.approve_dns_probe:
                parser.error('--approve-dns-probe benötigt --probe-resolver')
        else:
            if (args.detect_current or args.choice != 'keep' or args.protocol != 'dns' or args.approve_dns_probe
                    or args.probe_resolver is not None or any((args.primary, args.secondary, args.endpoint))):
                parser.error('DNS arguments require --dns-setup')
            result = detect()
        # JSON consumers expect UTF-8 even when Windows redirects stdout to a legacy code page.
        if isinstance(sys.stdout, TextIOWrapper):
            sys.stdout.reconfigure(encoding='utf-8')
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if 'probe' in result and not result['probe']['answers']:
            raise SystemExit(1)
    except ValueError as exc:
        parser.error(str(exc))
