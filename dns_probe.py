"""One separately approved DNS diagnostic; never modifies OS or resolver settings."""

import ipaddress
import os
import re
import shutil
import subprocess
from urllib.parse import urlsplit

from runtime_control import require_network_allowed
from shield_hosts import domain_name
from shield_setup import PROTOCOLS, PUBLIC_PROFILES, _ip, normalize_endpoint


QUERY_NAME = 'example.org'


def probe_target(plan, server, *, port=None):
    choice, protocol = plan.get('choice'), plan.get('protocol')
    if (choice not in ('custom', *PUBLIC_PROFILES) or protocol not in PROTOCOLS
            or plan.get('fallback') != [] or plan.get('system_changed') is not False):
        raise ValueError('Test nur für einen ausdrücklich ausgewählten Resolver, ohne Fallback.')
    selected = _ip(server)
    servers, endpoint = plan.get('servers'), plan.get('endpoint')
    if not isinstance(servers, list) or selected not in servers:
        raise ValueError('Der Resolver muss als IP im gewählten Plan stehen.')
    if choice in PUBLIC_PROFILES:
        ips, dot, doh = PUBLIC_PROFILES[choice]
        if tuple(servers) != ips or endpoint != {'dns': None, 'dot': dot, 'doh': doh}[protocol]:
            raise ValueError('Das öffentliche DNS-Profil wurde verändert.')
    if protocol == 'dns':
        if endpoint is not None:
            raise ValueError('Klartext-DNS benötigt keinen verschlüsselten Endpunkt.')
        default = 53
    else:
        if not isinstance(endpoint, str) or endpoint != normalize_endpoint(protocol, endpoint):
            raise ValueError('Der verschlüsselte Endpunkt fehlt oder ist nicht kanonisch.')
        default = 853
        if protocol == 'doh':
            url = urlsplit(endpoint)
            if '%' in selected or not url.path.isascii():
                raise ValueError('DoH benötigt eine ungescopte IP und einen ASCII-URL-Pfad.')
            default = url.port or 443
            try:
                url_address = ipaddress.ip_address(url.hostname or '')
            except ValueError:
                url_address = None
            if url_address is not None and ipaddress.ip_address(selected) != url_address:
                raise ValueError('Die Test-IP widerspricht der IP in der DoH-URL.')
            if port is not None and port != default:
                raise ValueError('Der DoH-Port muss aus der bestätigten HTTPS-URL stammen.')
    used_port = default if port is None else port
    if type(used_port) is not int or not 1 <= used_port <= 65535:
        raise ValueError('Ungültiger DNS-Port.')
    return selected, protocol, endpoint, used_port


def probe_plan(plan, server, *, approved=False, timeout=3, port=None, name=QUERY_NAME, query_type='A'):
    if approved is not True:
        raise ValueError('Ein einzelner DNS-Test benötigt ausdrückliche Zustimmung.')
    selected, protocol, endpoint, port = probe_target(plan, server, port=port)
    if type(timeout) is not int or not 1 <= timeout <= 5:
        raise ValueError('Ungültiger DNS-Timeout.')
    if query_type not in ('A', 'AAAA'):
        raise ValueError('Nur A und AAAA werden getestet.')
    question = domain_name(name) + '.'
    require_network_allowed()
    result = {'resolver': selected, 'port': port, 'name': question, 'type': query_type,
              'status': 'UNAVAILABLE', 'answers': [], 'fallback': [], 'system_changed': False,
              'network_attempted': False, 'filtering_proven': False, 'transport': protocol,
              'certificate_verified': False}
    if protocol != 'dns':
        from dns_encrypted import encrypted_probe

        return encrypted_probe(result, endpoint, timeout)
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
