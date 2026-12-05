"""Run exact published RC3 bytes on disposable hosted runners; this never publishes."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from zipfile import ZipFile

REPO = 'https://github.com/error-wtf/schroedinger-absurdum'
OLD, NEW = '0.9.0-rc.2', '0.9.0-rc.3'
PERSONA = 'CI_FALTPAPIER'
ASSETS = {
    'old_exe': (OLD, f'SCHROEDINGER-ABSURDUM-{OLD}-Windows-x64-Setup.exe', 613498,
                '7e6302e05c65f078d4fd7e64d4e12a6698cd0a5693d9d7440490733a5337b92e'),
    'new_exe': (NEW, f'SCHROEDINGER-ABSURDUM-{NEW}-Windows-x64-Setup.exe', 632516,
                '7b007424f251821efb518a30294ac0ab9d8b2132650adc0c876cc89094978a89'),
    'windows_zip': (NEW, f'SCHROEDINGER-ABSURDUM-{NEW}-Windows-x64-Portable.zip', 329457,
                    'e7208ca366a2b3d3bcfd17f700d4d1dc87b027d48ff81868bc9918392be48123'),
    'macos_zip': (NEW, f'SCHROEDINGER-ABSURDUM-{NEW}-macOS-Portable.zip', 329065,
                  'd6897d7f97b61023b434ce50d048f354fe9460dcfd4c4ed32fd39643eab88f7d'),
    'deb_all': (NEW, f'schroedinger-absurdum_{NEW}_all.deb', 282692,
                'f66b7b995c6ed50f62f2082e4937c506052efd014807400a57546a1dc7d36dfe'),
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class ReleaseRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urlsplit(newurl)
        require(url.scheme == 'https' and url.netloc in {
            'release-assets.githubusercontent.com', 'objects.githubusercontent.com',
        }, 'Unexpected GitHub release redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def verify(data, size, digest):
    require(len(data) == size and sha(data) == digest, 'Published asset size or SHA-256 mismatch')


def download(work, key):
    version, name, size, digest = ASSETS[key]
    url = f'{REPO}/releases/download/v{version}/{name}'
    req = Request(url, headers={'User-Agent': 'Schroedinger-native-release-verifier/1', 'Accept-Encoding': 'identity'})
    with build_opener(ProxyHandler({}), ReleaseRedirects()).open(req, timeout=30) as stream:
        data = stream.read(size + 1)
    verify(data, size, digest)
    try:
        verify(bytes((data[0] ^ 1,)) + data[1:], size, digest)
    except ValueError:
        pass
    else:
        raise ValueError('Same-length tamper control passed')
    path = work / name
    with path.open('xb') as out:
        out.write(data)
    print(f'RC3_EXACT_BYTES {name} {size} {digest}', flush=True)
    return path


def unpack(path, work):
    dest = work / 'portable'
    with ZipFile(path) as archive:
        members, roots = set(), set()
        for entry in archive.infolist():
            name = entry.filename.rstrip('/')
            parts = name.split('/')
            require(re.fullmatch(r'[A-Za-z0-9._/-]+', name) and not {'', '.', '..'} & set(parts)
                    and not stat.S_ISLNK(entry.external_attr >> 16) and name.casefold() not in members,
                    'Unexpected portable ZIP member')
            members.add(name.casefold())
            roots.add(parts[0])
        require(len(roots) == 1 and sum(x.file_size for x in archive.infolist()) < 4_000_000,
                'Unexpected portable ZIP layout')
        archive.extractall(dest)
    return dest / roots.pop()


def run(cmd, env):
    return subprocess.check_output([str(x) for x in cmd], env=env, encoding='utf-8', timeout=100).strip()


def app_smoke(cmd, env, version, custom=False):
    require(run([*cmd, '--version'], env) == version, 'Launcher reported the wrong version')
    smoke = Path(__file__).resolve().parents[2] / 'packaging/smoke.py'
    opts = ['--expect-persona', PERSONA] if custom else []
    result = json.loads(run([sys.executable, '-B', smoke, *opts, '--', *cmd], env))
    require(result['result'] == 'LAUNCHER_CATALOG_SAMPLE_LAB_OK', 'Missing application result')
    return result


def hosted_work():
    require(os.environ.get('GITHUB_ACTIONS') == 'true' and os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted'
            and os.environ.get('GITHUB_REPOSITORY') == 'error-wtf/schroedinger-absurdum'
            and os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch', 'Disposable GitHub-hosted runner required')
    return Path(tempfile.mkdtemp(prefix='sa-release-', dir=os.environ['RUNNER_TEMP'])).resolve()


def windows(work, env):
    require(platform.system() == 'Windows' and platform.machine().lower() == 'amd64', 'Native Windows x64 required')
    powershell = ['pwsh', '-NoLogo', '-NoProfile', '-NonInteractive']
    dns = [*powershell, '-Command', 'ConvertTo-Json -Compress -InputObject '
           '@(Get-DnsClientServerAddress | Sort-Object InterfaceIndex,AddressFamily | '
           'Select-Object InterfaceIndex,AddressFamily,ServerAddresses)']
    before = json.loads(run(dns, env))
    require(isinstance(before, list) and before, 'DNS read-only control unavailable')
    app = work / 'installed' / 'app'
    dest = app.parent
    require(not dest.exists() and not any(ch.isspace() for ch in str(dest)), 'Fresh installer destination required')
    installer = "$ErrorActionPreference='Stop'; $p=Start-Process -FilePath $env:SA_TEST_INSTALLER -ArgumentList @('/S', ('/D=' + $env:SA_TEST_DEST)) -Wait -PassThru; exit $p.ExitCode"
    uninstall = "$ErrorActionPreference='Stop'; $p=Start-Process -FilePath $env:SA_TEST_INSTALLER -ArgumentList '/S' -Wait -PassThru; exit $p.ExitCode"
    launch = ['cmd.exe', '/d', '/c', app / 'launchers/installed.cmd']
    old = download(work, 'old_exe')
    new = download(work, 'new_exe')
    portable = unpack(download(work, 'windows_zip'), work)
    run([*powershell, '-Command', installer], env | {'SA_TEST_INSTALLER': str(old), 'SA_TEST_DEST': str(dest)})
    app_smoke(launch, env, OLD)
    run([sys.executable, '-B', app / 'persona_sources.py', 'edit', PERSONA,
         '--bio', app / 'DATA_RIGHTS.md', '--story', app / 'THREAT_MODEL.md',
         '--topic', 'Faltpapier handwerklich gestalten'], env)
    user_path = Path(env['SCHROEDINGER_DATA_DIR']) / 'custom_personas' / PERSONA
    user_files = [user_path / name for name in ('bio.md', 'stories.md', 'queries.md')]
    user_hashes = [sha(f.read_bytes()) for f in user_files]
    app_smoke(launch, env, OLD, custom=True)
    run([*powershell, '-Command', installer], env | {'SA_TEST_INSTALLER': str(new), 'SA_TEST_DEST': str(dest)})
    app_smoke(launch, env, NEW, custom=True)
    app_smoke([*powershell, '-File', portable / 'launchers/run.ps1'], env, NEW, custom=True)
    run([*powershell, '-Command', uninstall], env | {'SA_TEST_INSTALLER': str(dest / 'Uninstall.exe')})
    require(not (app / 'engine.py').exists() and [sha(f.read_bytes()) for f in user_files] == user_hashes,
            'Uninstall failed or custom persona bytes changed')
    require(json.loads(run(dns, env)) == before, 'Runner DNS adapter addresses changed')
    return 'WINDOWS_NATIVE_EXACT_SETUP_UPGRADE_UNINSTALL_AND_PORTABLE_OK'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lane', choices=['windows', 'macos', 'linux-arm64', 'download'])
    parser.add_argument('--arch', choices=['arm64', 'x86_64'])
    parser.add_argument('--local-evidence', type=Path)
    args = parser.parse_args()
    if args.lane == 'download':
        require(args.local_evidence is not None, 'Explicit local test output directory required')
        args.local_evidence.mkdir(mode=0o700)
        for asset in ASSETS:
            download(args.local_evidence, asset)
        print('RC3_ANONYMOUS_DOWNLOAD_AND_TAMPER_CONTROLS_OK')
        return
    work = hosted_work()
    env = os.environ | {'SCHROEDINGER_DATA_DIR': str(work / 'profile'), 'PYTHON': sys.executable, 'PYTHONDONTWRITEBYTECODE': '1'}
    if args.lane == 'windows':
        result = windows(work, env)
    elif args.lane == 'macos':
        require(platform.system() == 'Darwin' and platform.machine() == args.arch, 'Unexpected macOS architecture')
        app = unpack(download(work, 'macos_zip'), work)
        app_smoke(['sh', app / 'launchers/run.sh'], env, NEW)
        result = 'MACOS_NATIVE_EXACT_PORTABLE_OK'
    else:
        require(platform.system() == 'Linux' and platform.machine() == 'aarch64', 'Native Linux ARM64 required')
        package = download(work, 'deb_all')
        require(run(['dpkg-deb', '-f', package, 'Architecture'], env) == 'all', 'Unexpected DEB architecture')
        payload = work / 'unpacked'
        run(['dpkg-deb', '-x', package, payload], env)
        app_smoke([payload / 'usr/bin/schroedinger'], env, NEW)
        result = 'LINUX_ARM64_EXACT_DEB_EXTRACTED_LAUNCHER_OK'
    print(json.dumps({'result': result, 'system': platform.system(), 'arch': platform.machine(),
                      'harness_revision': os.environ['GITHUB_SHA'], 'release': NEW}), flush=True)


if __name__ == '__main__':
    main()
