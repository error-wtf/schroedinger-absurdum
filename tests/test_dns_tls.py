"""DNS-wire controls over real TLS and HTTPS on loopback; no public queries."""
from contextlib import contextmanager
import http.server
import os
from pathlib import Path
import selectors
import shutil
import socket
import socketserver
import ssl
import struct
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from shield_setup import dns_plan


HOST = 'resolver.example.test'
IP = '127.0.0.1'
ANSWER = '192.0.2.77'
QUESTION = b'\x07example\x03org\x00\x00\x01\x00\x01'


def reply(query):
    if len(query) != 12 + len(QUESTION) or query[12:] != QUESTION:
        raise ValueError('unexpected DNS fixture question')
    return (query[:2] + struct.pack('!HHHHH', 0x8180, 1, 1, 0, 0) + QUESTION +
            b'\xc0\x0c' + struct.pack('!HHIH', 1, 1, 60, 4) + socket.inet_aton(ANSWER))


def cert(directory):
    pem, key = directory / 'fixture.pem', directory / 'fixture.key'
    subprocess.run(['openssl', 'req', '-x509', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:prime256v1',
                    '-nodes', '-days', '1', '-subj', f'/CN={HOST}', '-addext', f'subjectAltName=DNS:{HOST}',
                    '-keyout', str(key), '-out', str(pem)], check=True, capture_output=True, timeout=10)
    return pem, key


@contextmanager
def running(server):
    thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .02}, daemon=True)
    thread.start()
    try:
        yield server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


@contextmanager
def dot_server(material, received, names):
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(*material)
    def seen_name(_socket, name, _context):
        names.append(name)
    tls.set_servername_callback(seen_name)

    class Serve(socketserver.ThreadingTCPServer):
        daemon_threads = True

    class Handler(socketserver.BaseRequestHandler):
        def handle(self):
            self.request.settimeout(4)
            try:
                with tls.wrap_socket(self.request, server_side=True) as conn, conn.makefile('rb') as stream:
                    header = stream.read(2)
                    if len(header) != 2:
                        return
                    query = stream.read(struct.unpack('!H', header)[0])
                    received.append(query[12:])
                    response = reply(query)
                    conn.sendall(struct.pack('!H', len(response)) + response)
            except (OSError, ValueError):
                return
    with running(Serve((IP, 0), Handler)) as port:
        yield port


@contextmanager
def doh_server(directory, material, received):
    # The standards transport/ALPN is a real nginx HTTP/2 TLS endpoint. The
    # fixture backend only serves the known wire-format DNS question above.
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            authority = self.headers.get('X-Fixture-Authority', '')
            sni = self.headers.get('X-Fixture-SNI', '')
            media = self.headers.get('Content-Type', '')
            received.append((self.path, authority, sni, media))
            if (self.path != '/dns-query' or authority.split(':', 1)[0] != HOST or
                    sni != HOST or media != 'application/dns-message'):
                self.send_error(421)
                return
            try:
                length = int(self.headers.get('Content-Length', '-1'))
                if length != 12 + len(QUESTION):
                    raise ValueError('unexpected fixture length')
                response = reply(self.rfile.read(length))
            except ValueError:
                self.send_error(400)
                return
            self.send_response(200)
            self.send_header('Content-Type', 'application/dns-message')
            self.send_header('Content-Length', str(len(response)))
            self.end_headers()
            self.wfile.write(response)

        def log_message(self, format, *args):
            pass

    with socket.socket() as available:
        available.bind((IP, 0))
        port = available.getsockname()[1]
    with running(http.server.ThreadingHTTPServer((IP, 0), Handler)) as backend:
        config = directory / 'fixture.conf'
        config.write_text(f'''daemon off;
master_process off;
pid fixture.pid;
error_log stderr notice;
events {{}}
http {{
    access_log off;
    client_body_temp_path body;
    proxy_temp_path proxy;
    fastcgi_temp_path fastcgi;
    uwsgi_temp_path uwsgi;
    scgi_temp_path scgi;
    server {{
        listen {IP}:{port} ssl http2;
        server_name {HOST};
        ssl_certificate "{material[0]}";
        ssl_certificate_key "{material[1]}";
        location = /redirect {{ return 302 https://{HOST}:{port}/dns-query; }}
        location = /dns-query {{
            proxy_set_header X-Fixture-Authority $http_host;
            proxy_set_header X-Fixture-SNI $ssl_server_name;
            proxy_pass http://{IP}:{backend};
        }}
    }}
}}
''', encoding='utf-8')
        with subprocess.Popen(['nginx', '-p', str(directory) + '/', '-c', str(config), '-e', 'stderr'],
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) as nginx:
            try:
                stderr = nginx.stderr
                if stderr is None:
                    raise RuntimeError('No isolated nginx startup log')
                with selectors.DefaultSelector() as selector:
                    selector.register(stderr, selectors.EVENT_READ)
                    startup = b''
                    deadline = time.monotonic() + 5
                    while b'event method' not in startup:
                        wait = deadline - time.monotonic()
                        if wait <= 0 or not selector.select(wait):
                            raise RuntimeError('Isolated nginx did not report listener startup')
                        block = os.read(stderr.fileno(), 4096)
                        if not block or len(startup) > 32768:
                            raise RuntimeError('Isolated nginx exited before listener startup')
                        startup += block
                yield port
            finally:
                nginx.terminate()
                nginx.wait(timeout=5)


def supports_dns():
    try:
        from dns import version
    except ImportError:
        return False
    return (version.MAJOR, version.MINOR, version.MICRO) >= (2, 9, 2)


@unittest.skipUnless(os.name == 'posix' and shutil.which('openssl') and supports_dns(),
                     'OpenSSL and locked optional DNS dependency required')
class DnsTransport(unittest.TestCase):
    def test_dot_validates_certificate_hostname_and_never_resolves_bootstrap_name(self):
        from dns_probe import probe_plan

        with tempfile.TemporaryDirectory() as name:
            d = Path(name)
            material = cert(d)
            received, names = [], []
            with dot_server(material, received, names) as port, patch.dict(os.environ, {
                    'SCHROEDINGER_DATA_DIR': str(d / 'profile'), 'SSL_CERT_FILE': str(material[0])}):
                plan = dns_plan('linux', 'custom', 'dot', IP, '127.0.0.2', HOST)
                with self.assertRaises(ValueError):
                    probe_plan(plan, IP, port=port)
                self.assertEqual([], names)
                result = probe_plan(plan, IP, port=port, approved=True)
                self.assertEqual('NOERROR', result['status'], result)
                self.assertEqual('dot', result['transport'])
                self.assertTrue(result['certificate_verified'])
                self.assertEqual([ANSWER], result['answers'])
                self.assertEqual([QUESTION], received)
                self.assertEqual([HOST], names)
                self.assertEqual([], result['fallback'])
                wrong = dns_plan('linux', 'custom', 'dot', IP, endpoint='different.example.test')
                result = probe_plan(wrong, IP, port=port, approved=True)
                self.assertEqual('TLS_VALIDATION_FAILED', result['status'])
                self.assertEqual([], result['answers'])
                self.assertFalse(result['certificate_verified'])
                self.assertEqual([QUESTION], received, 'DNS data leaked after hostname validation failed')
                with patch.dict(os.environ, {'SSL_CERT_FILE': str(d / 'no-extra-trust.pem')}):
                    untrusted = probe_plan(plan, IP, port=port, approved=True)
                self.assertEqual('TLS_VALIDATION_FAILED', untrusted['status'])
                self.assertEqual([QUESTION], received, 'DNS data leaked to an untrusted certificate')
                from runtime_control import LocalRuntime
                LocalRuntime(d, d / 'profile').action('kill')
                attempts = len(names)
                with self.assertRaisesRegex(ValueError, 'Notstopp'):
                    probe_plan(plan, IP, port=port, approved=True)
                self.assertEqual(attempts, len(names))

    @unittest.skipUnless(shutil.which('nginx') and shutil.which('curl'), 'nginx and cURL required')
    def test_doh_validates_tls_and_http_authority_on_an_explicit_numeric_address(self):
        from dns_probe import probe_plan

        with tempfile.TemporaryDirectory() as name:
            d = Path(name)
            material = cert(d)
            seen = []
            with doh_server(d, material, seen) as port, patch.dict(os.environ, {
                    'SCHROEDINGER_DATA_DIR': str(d / 'profile'), 'CURL_CA_BUNDLE': str(material[0]),
                    'HTTPS_PROXY': 'http://127.0.0.2:1', 'ALL_PROXY': 'http://127.0.0.2:1', 'NO_PROXY': ''}):
                endpoint = f'https://{HOST}:{port}/dns-query'
                plan = dns_plan('linux', 'custom', 'doh', IP, endpoint=endpoint)
                with self.assertRaises(ValueError):
                    probe_plan(plan, '127.0.0.2', approved=True)
                self.assertEqual([], seen)
                result = probe_plan(plan, IP, approved=True)
                self.assertEqual('NOERROR', result['status'], (result, seen))
                self.assertEqual('doh', result['transport'])
                self.assertTrue(result['certificate_verified'])
                self.assertEqual([ANSWER], result['answers'])
                self.assertEqual(1, len(seen))
                self.assertEqual(f'{HOST}:{port}', seen[0][1])
                self.assertEqual(HOST, seen[0][2])
                self.assertEqual([], result['fallback'])
                self.assertFalse(result['system_changed'])
                wrong = dns_plan('linux', 'custom', 'doh', IP,
                                 endpoint=endpoint.replace(HOST, 'different.example.test'))
                self.assertEqual('TLS_VALIDATION_FAILED', probe_plan(wrong, IP, approved=True)['status'])
                redirect = dns_plan('linux', 'custom', 'doh', IP, endpoint=endpoint.replace('/dns-query', '/redirect'))
                self.assertEqual('INVALID_REPLY', probe_plan(redirect, IP, approved=True)['status'])
                self.assertEqual(1, len(seen), 'HTTP redirect or wrong TLS identity sent a second DNS question')
