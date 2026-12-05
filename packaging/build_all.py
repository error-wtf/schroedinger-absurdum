"""Prepare private release candidates; no upload, deployment or installation."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

import build

# Independent acceptance matrix. Lists include expected outputs even when a
# platform is unavailable. Neither directory listings nor a job's own claims
# decide whether a required output exists.
V = build.VERSION
NAME = f'SCHROEDINGER-ABSURDUM-{V}'
ZIPS = ('Source', 'Standalone', 'Windows-x64-Portable', 'Linux-x64-Portable', 'macOS-Portable',
        'Android-Termux', 'MCP-SelfHosting', 'Persona-Snapshot', 'Full-Offline')
# Every value is a tuple of output names; some native builds create more than one.
JOBS: dict[str, tuple[str, ...]] = dict(zip(('source', 'standalone', 'portable', 'linux-portable', 'macos-portable',
                 'termux-zip', 'mcp-selfhosting', 'persona-snapshot', 'full-offline'),
                ((f'{NAME}-{suffix}.zip',) for suffix in ZIPS)))
JOBS.update(**{'custom-persona-template': (f'{NAME}-Custom-Persona-Template.zip',), 'persona-schema': ('PERSONA_SCHEMA.json',)},
            deb=(f'schroedinger-absurdum_{build.DEB_VERSION}_all.deb',),
            termux=(f'schroedinger-absurdum-termux_{build.DEB_VERSION}_all.deb',),
            exe=(f'{NAME}-Windows-x64-Setup.exe',), appimage=(f'{NAME}-x86_64.AppImage',),
            dmg=(f'{NAME}-macOS-app.zip', f'{NAME}-macOS.dmg'),
            android=(f'{NAME}-Android-DEVELOPMENT.apk',))


def run(cmd, cwd, log, *, timeout=210, env=None):
    with log.open('xb') as stream:
        try:
            proc = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
                                  timeout=timeout, env=env, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            stream.write((type(exc).__name__ + '\n').encode())
            return 124 if isinstance(exc, subprocess.TimeoutExpired) else 126
    return proc.returncode


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], stderr=subprocess.DEVNULL, timeout=30)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def copy_checked_artifact(source, destination):
    shutil.copyfile(source, destination)
    if os.name == 'posix':
        mode = source.stat().st_mode & 0o777
        destination.chmod(mode)
        if destination.stat().st_mode & 0o777 != mode:
            raise RuntimeError('Copy permission read-back failed.')
    if digest(source) != digest(destination):
        raise RuntimeError('Copy checksum read-back failed.')


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + '.new')
    with temporary.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write('\n')
    temporary.replace(path)


def platform_blocker(kind, gradle):
    if kind in ('deb', 'termux') and (platform.system() != 'Linux' or not shutil.which('dpkg-deb')):
        return 'Linux dpkg-deb required'
    if kind == 'exe' and not shutil.which('makensis'):
        return 'NSIS compiler required'
    if kind == 'appimage' and (platform.system() != 'Linux' or platform.machine() != 'x86_64'
                              or not os.environ.get('SCHROEDINGER_APPIMAGE_TOOLS')):
        return 'Linux x86_64 and a provisioned, pinned AppImage toolchain required'
    if kind == 'dmg' and (platform.system() != 'Darwin' or not shutil.which('hdiutil')):
        return 'Native macOS with hdiutil and codesign required'
    if kind == 'android' and (gradle is None or not gradle.is_file() or not os.environ.get('ANDROID_HOME')):
        return 'Explicit local Gradle path and Android SDK required'
    return None


def frozen_source(project, run_dir, env):
    staging = run_dir / 'staging'
    rc = run([sys.executable, '-B', 'packaging/build.py', 'clean', staging], project,
             run_dir / 'stage.log', env=env)
    if rc:
        raise RuntimeError(f'Clean-room staging failed with code {rc}.')
    root = staging / 'schroedinger-public'
    if git(root, 'status', '--porcelain', '--untracked-files=all') or git(root, 'remote'):
        raise RuntimeError('Staging tree is not a clean, independent checkout.')
    revision = git(root, 'rev-parse', 'HEAD').decode().strip()
    if not re.fullmatch(r'[0-9a-f]{40,64}', revision) or git(root, 'rev-list', '--count', 'HEAD').strip() != b'1':
        raise RuntimeError('Staging history must contain exactly one verified Git commit.')
    paths = build.allowed_paths(root)
    tracked = {p.decode() for p in git(root, 'ls-files', '-z').split(b'\0') if p}
    if tracked != {p.as_posix() for p in paths}:
        raise RuntimeError('Tracked files do not match the clean-room allowlist.')
    manifest = {p.as_posix(): digest(root / p) for p in paths}
    write_json(run_dir / 'SOURCE_MANIFEST.json', dict(source_revision=revision, files=manifest))
    return root, revision, manifest


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('run_dir', type=Path, help='Fresh private path, creates a new run (no overwrite).')
    p.add_argument('--gradle', type=Path, help='Existing Gradle binary; uses offline build cache and development signing.')
    args = p.parse_args(argv)
    project = build.ROOT
    run_dir = args.run_dir.resolve()
    run_dir.mkdir(mode=0o700, parents=True, exist_ok=False)
    env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONUTF8': '1',
           'SOURCE_DATE_EPOCH': str(build.EPOCH), 'SYFT_CHECK_FOR_APP_UPDATE': 'false'}
    root, revision, manifest = frozen_source(project, run_dir, env)
    tests = run([sys.executable, '-B', '-m', 'unittest', 'discover', '-s', 'tests', '-v'], root,
                run_dir / 'source-tests.log', env=env)
    source_audit = run([sys.executable, '-B', 'packaging/release_audit.py', root, '--report',
                        run_dir / 'source-security.json'], root, run_dir / 'source-security.log', env=env)
    summary = {'version': V, 'source_revision': revision, 'source_tests_exit': tests,
               'source_scan_exit': source_audit, 'release_approved': False, 'artifacts': {}}
    out = run_dir / 'dist' / V
    out.mkdir(mode=0o700, parents=True)
    if tests or source_audit:
        write_json(run_dir / 'BUILD_RECEIPT.json', summary)
        print(json.dumps({k: v for k, v in summary.items() if k != 'artifacts'}))
        return 2
    for kind, names in JOBS.items():
        blocker = platform_blocker(kind, args.gradle)
        rc, reason = None, blocker
        if blocker:
            state = 'BLOCKED'
        else:
            stage = run_dir / 'outputs' / kind
            stage.mkdir(mode=0o700, parents=True)
            if kind == 'android':
                gradle = args.gradle.resolve()
                gproject = run_dir / 'android-project-cache'
                appdir = run_dir / 'android-app-build'
                rc = run([gradle, '-p', 'android', '--offline', '--no-daemon', '--max-workers=3',
                          '--project-cache-dir', gproject, f'-PschroedingerBuildDir={appdir}', 'assembleDebug'],
                         root, run_dir / f'{kind}.log', timeout=420, env=env)
                product = appdir / 'outputs/apk/debug/app-debug.apk'
                if rc == 0 and product.is_file():
                    shutil.copyfile(product, stage / names[0])
            else:
                rc = run([sys.executable, '-B', 'packaging/build.py', kind, stage], root,
                         run_dir / f'{kind}.log', timeout=180, env=env)
            present = {p.name for p in stage.iterdir()}
            if rc or present != set(names) or any(p.is_symlink() or not p.is_file() or not p.stat().st_size
                                                   for p in stage.iterdir()):
                state, reason = 'FAILED', 'Nonzero build return or output set not exact; artifacts quarantined in outputs.'
            else:
                state = 'BUILT'
                for name in names:
                    copy_checked_artifact(stage / name, out / name)
        for name in names:
            summary['artifacts'][name] = dict(kind=kind, build_status=state, reason=reason, exit_code=rc,
                                              test_status='NOT TESTED', sign_status='UNVERIFIED')
        print(kind, state, flush=True)
    if any(digest(root / path) != checksum for path, checksum in manifest.items()):
        raise RuntimeError('Clean-room source changed during builds.')
    built = {name for name, row in summary['artifacts'].items() if row['build_status'] == 'BUILT'}
    if {p.name for p in out.iterdir()} != built:
        raise RuntimeError('Build matrix disagrees with delivered names.')
    for name in built:
        path = out / name
        summary['artifacts'][name].update(bytes=path.stat().st_size, sha256=digest(path))
    summary['build_host'] = dict(system=platform.system(), architecture=platform.machine(), python=platform.python_version())
    write_json(run_dir / 'BUILD_RECEIPT.json', summary)
    return 0 if all(row['build_status'] == 'BUILT' for row in summary['artifacts'].values()) else 2


if __name__ == '__main__':
    raise SystemExit(main())
