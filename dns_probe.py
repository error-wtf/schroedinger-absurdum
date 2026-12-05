"""Explicit one-resolver diagnostic using the system's BIND dig client."""

import ipaddress
import os
import re
import shutil
import subprocess

from runtime_control import require_network_allowed
from shield_hosts import domain_name
from shield_setup import PUBLIC_IPS, _ip


QUERY_NAME = 'example.org'


def probe_plan(plan, server, *, approved=False, timeout=3, port=53, name=QUERY_NAME, query_type='A'):
    if approved is not True:
        raise ValueError('Ein einzelner DNS-Test benötigt ausdrückliche Zustimmung.')
    if (plan.get('choice') not in ('custom', 'adguard-public') or plan.get('protocol') != 'dns'
            or plan.get('fallback') != [] or plan.get('system_changed') is not False):
        raise ValueError('Test nur für einen ausdrücklich ausgewählten Klartext-DNS-Resolver, ohne Fallback.')
    selected = _ip(server)
    servers = plan.get('servers')
    if (not isinstance(servers, list) or selected not in servers
            or (plan['choice'] == 'adguard-public' and selected not in PUBLIC_IPS)):
        raise ValueError('Der Resolver muss im gewählten Plan stehen.')
    if type(port) is not int or not 1 <= port <= 65535 or type(timeout) is not int or not 1 <= timeout <= 5:
        raise ValueError('Ungültiger DNS-Port oder Timeout.')
    if query_type not in ('A', 'AAAA'):
        raise ValueError('Nur A und AAAA werden getestet.')
    question = domain_name(name) + '.'
    result = {'resolver': selected, 'port': port, 'name': question, 'type': query_type,
              'status': 'UNAVAILABLE', 'answers': [], 'fallback': [], 'system_changed': False,
              'network_attempted': False, 'filtering_proven': False}
    dig = shutil.which('dig')
    if dig is None:
        return result
    # -r ignores ~/.digrc; an explicit literal @server, one UDP attempt and
    # +ignore (no TCP retry on truncation) leave the system resolver untouched.
    args = [dig, '-r', '-p', str(port), '@' + selected, question, query_type,
            '+tries=1', f'+timeout={timeout}', '+ignore', '+noedns', '+nosearch',
            '+noall', '+comments', '+answer', '+stats']
    require_network_allowed()
    result['network_attempted'] = True
    try:
        proc = subprocess.run(args, timeout=timeout+1, capture_output=True, check=False,
                              env={**os.environ, 'LC_ALL': 'C'}, text=True, errors='replace')
    except subprocess.TimeoutExpired:
        result['status'] = 'TIMEOUT'
        return result
    except OSError:
        result['network_attempted'] = False
        return result
    text = proc.stdout
    if proc.returncode != 0:
        result['status'] = 'TIMEOUT' if 'timed out' in (text + proc.stderr).lower() else 'UNREACHABLE'
        return result
    status = re.search(r'^;; ->>HEADER<<- .*\bstatus: ([A-Z0-9]+),', text, re.M)
    flags = re.search(r'^;; flags: ([a-z ]+);', text, re.M)
    addr = re.search(r'^;; SERVER: (\S+)#([0-9]+)\(', text, re.M)
    if not status or not flags or not addr:
        result['status'] = 'INVALID_REPLY'
        return result
    try:
        matches_endpoint = _ip(addr[1]) == selected and int(addr[2]) == port
    except ValueError:
        matches_endpoint = False
    if not matches_endpoint:
        result['status'] = 'INVALID_REPLY'
    elif 'tc' in flags[1].split():
        result['status'] = 'TRUNCATED'
    else:
        result['status'] = status[1]
        if status[1] == 'NOERROR':
            for value in re.findall(rf'^\S+\s+\d+\s+IN\s+{query_type}\s+(\S+)[ \t]*$', text, re.M):
                try:
                    address = ipaddress.ip_address(value)
                except ValueError:
                    continue
                if address.version == (4 if query_type == 'A' else 6):
                    result['answers'].append(str(address))
    return result
