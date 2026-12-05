"""One direct, authenticated DoT/DoH transaction; no resolver configuration."""

import ipaddress
import os
import re
import shutil
import ssl
import subprocess
from urllib.parse import urlsplit

from runtime_control import require_network_allowed

MAX_DNS_MESSAGE = 65535
MEDIA = 'application/dns-message'
_HTTP_METADATA = '%{stderr}\nSA-DNS\t%{http_code}\t%{content_type}\t%{remote_ip}\t%{remote_port}\t%{ssl_verify_result}\n'


def _curl():
    program = shutil.which('curl')
    if not program:
        return None
    try:
        proc = subprocess.run([program, '--disable', '--version'], capture_output=True, check=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return None
    version = re.match(rb'curl (\d+)\.(\d+)\.(\d+) ', proc.stdout)
    # Before 8.4.0, --max-filesize cannot enforce the limit for an unknown-length response.
    if not version or tuple(map(int, version.groups())) < (8, 4, 0):
        return None
    if not re.search(rb'^Protocols:.*\bhttps\b', proc.stdout, re.M):
        return None
    return program


def _doh(program, query, result, endpoint, timeout):
    assert endpoint.hostname is not None  # validated by the caller
    address, port = result['resolver'], result['port']
    family = ipaddress.ip_address(address).version
    bind = f'[{address}]' if family == 6 else address
    args = [program, '--disable', '--silent', '--show-error', '--proto', '=https', '--noproxy', '*',
            '--globoff', '--path-as-is', '--retry', '0', '--tlsv1.2', '--max-time', str(timeout),
            '--max-filesize', str(MAX_DNS_MESSAGE), '--resolve', f'{endpoint.hostname}:{port}:{bind}',
            '--header', f'Content-Type: {MEDIA}', '--header', f'Accept: {MEDIA}',
            '--data-binary', '@-', '--write-out', _HTTP_METADATA, '--', endpoint.geturl()]
    env = {k: v for k, v in os.environ.items() if k != 'SSLKEYLOGFILE'}
    result['network_attempted'] = True
    try:
        proc = subprocess.run(args, input=query.to_wire(), capture_output=True, check=False,
                              timeout=timeout + 1, env=env)
    except subprocess.TimeoutExpired:
        result['status'] = 'TIMEOUT'
        return None
    except OSError:
        result.update(status='UNAVAILABLE', network_attempted=False)
        return None
    if proc.returncode:
        result['status'] = {28: 'TIMEOUT', 51: 'TLS_VALIDATION_FAILED', 60: 'TLS_VALIDATION_FAILED',
                            77: 'TLS_VALIDATION_FAILED', 63: 'RESPONSE_TOO_LARGE'}.get(proc.returncode, 'UNREACHABLE')
        return None
    meta = proc.stderr.splitlines()[-1:]  # only metadata, never echo a provider response or stderr
    fields = meta[0].split(b'\t') if meta else []
    if len(fields) != 6 or fields[0] != b'SA-DNS':
        result['status'] = 'INVALID_REPLY'
        return None
    _, code, media, ip, used_port, verified = fields
    try:
        exact = ipaddress.ip_address(ip.decode('ascii')) == ipaddress.ip_address(address)
    except ValueError:
        exact = False
    if (not exact or used_port != str(port).encode() or verified != b'0' or not re.fullmatch(rb'2[0-9]{2}', code)
            or media.split(b';', 1)[0].strip().lower() != MEDIA.encode() or len(proc.stdout) > MAX_DNS_MESSAGE):
        result['status'] = 'INVALID_REPLY'
        return None
    return proc.stdout


def encrypted_probe(result, endpoint, timeout):
    try:
        import dns.exception
        import dns.flags
        import dns.message
        import dns.query
        import dns.rcode
    except ImportError:
        result['status'] = 'DNS_DEPENDENCY_UNAVAILABLE'
        return result
    # The opt-in lock pins 2.9.2. Older system builds may lack upstream fixes;
    # do not silently select them merely because they import.
    import dns.version
    if (dns.version.MAJOR, dns.version.MINOR, dns.version.MICRO) < (2, 9, 2):
        result['status'] = 'DNS_DEPENDENCY_UNAVAILABLE'
        return result
    doh = result['transport'] == 'doh'
    curl = _curl() if doh else None
    if doh and not curl:
        result['status'] = 'HTTPS_CLIENT_UNAVAILABLE'
        return result
    query = dns.message.make_query(result['name'], result['type'], use_edns=False)
    # RFC 8484 recommends ID zero, independent of the authenticated HTTP exchange.
    if doh:
        query.id = 0
    require_network_allowed()
    try:
        if doh:
            assert curl is not None
            data = _doh(curl, query, result, urlsplit(endpoint), timeout)
            if data is None:
                return result
            response = dns.message.from_wire(data)
        else:
            # Explicit TLS client context avoids inheriting TLS session-key logging.
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            tls.load_default_certs()
            tls.minimum_version = ssl.TLSVersion.TLSv1_2
            tls.set_alpn_protocols(['dot'])
            result['network_attempted'] = True
            response = dns.query.tls(query, result['resolver'], timeout=timeout, port=result['port'],
                                     server_hostname=endpoint, ssl_context=tls)
        if not query.is_response(response):
            result['status'] = 'INVALID_REPLY'
            return result
        result['certificate_verified'] = True
        if response.flags & dns.flags.TC:
            result['status'] = 'TRUNCATED'
        else:
            result['status'] = dns.rcode.to_text(response.rcode())
            if response.rcode() == dns.rcode.NOERROR:
                answer = response.resolve_chaining().answer
                if answer is not None and answer.rdtype == query.question[0].rdtype:
                    result['answers'] = [str(rr.address) for rr in answer]
    except ssl.SSLCertVerificationError:
        result['status'] = 'TLS_VALIDATION_FAILED'
    except (dns.exception.Timeout, TimeoutError):
        result['status'] = 'TIMEOUT'
    except (dns.exception.DNSException, EOFError, ValueError):
        result['status'] = 'INVALID_REPLY'
    except OSError:
        result['status'] = 'UNREACHABLE'
    return result
