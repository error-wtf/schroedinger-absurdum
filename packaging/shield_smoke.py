"""Exercise the Linux packaged helper and dnsmasq in a private mount and network namespace."""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
from contextlib import contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRACKER = 'tracker.lab.test'
CLEAN = 'clean.lab.test'
ORIGIN = '192.0.2.77'
ORIGIN6 = '2001:db8::77'


def run(*command, input=None, check=True):
    return subprocess.run(command, input=input, capture_output=True, timeout=30, check=check)


def py(*command, input=None, check=True):
    flags = '-IB' if Path(command[0]).name == 'shield_hosts.py' else '-B'
    return run(sys.executable, flags, *command, input=input, check=check)


def addresses(name, family):
    return {entry[4][0] for entry in socket.getaddrinfo(name, None, family, socket.SOCK_STREAM)}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'isolated-origin')

    def log_message(self, *_):
        pass


def get(host, port):
    conn = HTTPConnection(host, port, timeout=2)
    try:
        conn.request('GET', '/')
        return conn.getresponse().read()
    finally:
        conn.close()


@contextmanager
def dnsmasq(port, *extra):
    command = ('dnsmasq', '--no-daemon', '--conf-file=/dev/null', '--no-resolv', '--no-hosts',
               '--bind-interfaces', '--listen-address=127.0.0.11', f'--port={port}', *extra)
    with subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) as proc:
        try:
            query(port, CLEAN, 'A', 'NOERROR', ORIGIN)
            if proc.poll() is not None:
                raise RuntimeError('dnsmasq is not running')
            yield
        finally:
            if proc.poll() is None:
                proc.terminate()
            _, diagnostic = proc.communicate(timeout=10)
            if proc.returncode not in (0, -15):
                raise RuntimeError(diagnostic.decode('utf-8', 'replace'))


def query(port, name, record, rcode, value=None):
    actual = run('dig', '-r', '+time=1', '+tries=3', '@127.0.0.11', '-p', str(port), name, record).stdout.decode()
    assert f'status: {rcode},' in actual, actual
    if value:
        assert value in actual, actual
    return f'{name}/{record}={rcode}'


def inner(folder, helper):
    assert os.geteuid() == 0
    for ns in ('mnt', 'net'):
        assert os.readlink(f'/proc/self/ns/{ns}') != os.readlink(f'/proc/1/ns/{ns}'), f'not in private {ns} namespace'
    run('mount', '--make-rprivate', '/')
    etc, var, runtime = (folder / item for item in ('etc', 'state', 'run'))
    for directory in (etc, var, runtime):
        directory.mkdir(mode=0o755)
    original = b'127.0.0.1 localhost\n# preserved comment without final newline'
    (etc / 'hosts').write_bytes(original)
    (etc / 'resolv.conf').write_text('nameserver 127.0.0.11\noptions attempts:1 timeout:1\n', encoding='ascii')
    (etc / 'nsswitch.conf').write_text('hosts: files dns\npasswd: files\ngroup: files\n', encoding='ascii')
    (etc / 'passwd').write_text('root:x:0:0:root:/root:/bin/sh\nnobody:x:65534:65534:nobody:/:/usr/sbin/nologin\n', encoding='ascii')
    (etc / 'group').write_text('root:x:0:\nnogroup:x:65534:\n', encoding='ascii')
    os.setxattr(etc / 'hosts', 'user.shield-smoke', b'preserve-me')
    for source, target in ((etc, '/etc'), (var, '/var/lib'), (runtime, '/run')):
        run('mount', '--bind', source, target)
    run('ip', 'link', 'set', 'lo', 'up')
    run('ip', 'addr', 'add', '127.0.0.11/32', 'dev', 'lo')
    run('ip', 'addr', 'add', ORIGIN + '/32', 'dev', 'lo')
    run('ip', '-6', 'addr', 'add', ORIGIN6 + '/128', 'dev', 'lo', 'nodad')
    scope = ('--host-record=' + CLEAN + ',' + ORIGIN + ',' + ORIGIN6,
             '--host-record=keep.tracker.lab.test,' + ORIGIN,
             '--host-record=spare.lab.test,' + ORIGIN)
    public = ('--host-record=' + TRACKER + ',' + ORIGIN + ',' + ORIGIN6,)
    hosts = Path('/etc/hosts')
    conf = Path('/etc/resolv.conf').read_bytes()
    feed, candidate = folder / 'list.txt', folder / 'candidate.json'
    feed.write_text(TRACKER + '\nspare.lab.test\n', encoding='ascii')
    py(ROOT / 'shield.py', 'compile', '--profile', 'custom', '--local', feed, '--output', candidate)
    request = py(ROOT / 'shield.py', 'request', candidate).stdout
    diff = json.loads(py(ROOT / 'shield.py', 'preview', candidate).stdout)
    with dnsmasq(53, *scope, *public), ThreadingHTTPServer((ORIGIN, 0), Handler) as http:
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            port = http.server_port
            assert addresses(TRACKER, socket.AF_INET) == {ORIGIN}
            assert addresses(TRACKER, socket.AF_INET6) == {ORIGIN6}
            assert get(TRACKER, port) == b'isolated-origin'
            args = (helper, 'apply', '--approve', diff['approval'])
            assert py(*args, input=request, check=False).returncode == 2
            assert py(helper, 'apply', '--approve', '0' * 64, '--accept-sinkhole-risk',
                      input=request, check=False).returncode == 2
            assert hosts.read_bytes() == original
            assert not (var / 'schroedinger-shield').exists()
            result = json.loads(py(*args, '--accept-sinkhole-risk', input=request).stdout)
            assert result['changed'] and result['rules'] == 2
            assert Path(result['backup']).read_bytes() == original
            assert os.getxattr(hosts, 'user.shield-smoke') == b'preserve-me'
            assert addresses(TRACKER, socket.AF_INET) == {'0.0.0.0'}
            assert addresses(TRACKER, socket.AF_INET6) == {'::'}
            try:
                get(TRACKER, port)
            except OSError:
                pass
            else:
                raise AssertionError('target origin reachable through filtered hostname')
            assert get(CLEAN, port) == b'isolated-origin'
            assert get(ORIGIN, port) == b'isolated-origin', 'direct IP not expected to be filtered by hosts'
            loopback = {}
            for family, address in ((socket.AF_INET, '127.0.0.1'), (socket.AF_INET6, '::1')):
                with socket.socket(family) as server:
                    server.bind((address, 0))
                    server.listen(1)
                    with socket.socket(family) as client:
                        client.settimeout(1)
                        client.connect((next(iter(addresses(TRACKER, family))), server.getsockname()[1]))
                        with server.accept()[0]:
                            loopback[address] = 'reachable'
            remove = json.loads(py(ROOT / 'shield.py', 'preview-remove').stdout)
            result = json.loads(py(helper, 'remove', '--approve', remove['approval']).stdout)
            assert result['changed'] and hosts.read_bytes() == original
            assert get(TRACKER, port) == b'isolated-origin'
            assert Path('/etc/resolv.conf').read_bytes() == conf
        finally:
            http.shutdown()
            thread.join(timeout=3)
    chosen = folder / 'dnsmasq.shield.conf'
    chosen.write_bytes(py(ROOT / 'shield.py', 'dnsmasq', candidate).stdout)
    run('dnsmasq', '--test', '-C', chosen)
    # The upstream knows tracker/A and AAAA; the filter must own the negative answer.
    # Check separate nonblocked, parent and sibling controls without asking a public resolver.
    with dnsmasq(53, *scope, *public), dnsmasq(5533, '--server=127.0.0.11#53', '--conf-file=' + str(chosen)):
        assert addresses(TRACKER, socket.AF_INET6) == {ORIGIN6}
        verdicts = [query(5533, TRACKER, rr, 'NXDOMAIN') for rr in ('A', 'AAAA', 'TXT')]
        verdicts.append(query(5533, 'child.' + TRACKER, 'AAAA', 'NXDOMAIN'))
        verdicts.append(query(5533, CLEAN, 'A', 'NOERROR', ORIGIN))
    print(json.dumps({'hosts': 'A/AAAA + real HTTP before/blocked origin/direct-IP control/restore',
                      'local_sinkhole_counterexample': loopback, 'dnsmasq': verdicts,
                      'denied_without_consent': True, 'private_backup_and_xattr': True,
                      'resolver_configuration_preserved': True}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('helper', type=Path)
    parser.add_argument('--child', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    folder, helper = args.folder.resolve(), args.helper.absolute()
    if args.child:
        inner(folder, helper)
        return
    if sys.platform != 'linux' or os.geteuid() != 0:
        parser.error('run the controlled namespace test as root on Linux')
    for program in ('unshare', 'mount', 'ip', 'dnsmasq', 'dig'):
        if not shutil.which(program):
            parser.error(f'missing native program: {program}')
    folder.mkdir(mode=0o700)
    out = run('unshare', '--mount', '--net', '--propagation', 'private', sys.executable,
              '-IB', Path(__file__).resolve(), folder, helper, '--child', check=False)
    sys.stdout.buffer.write(out.stdout)
    sys.stderr.buffer.write(out.stderr)
    raise SystemExit(out.returncode)


if __name__ == '__main__':
    main()
