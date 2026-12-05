"""Build the v0.8 RC exclusively from the distribution allowlist."""
import argparse
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import time
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
NAME = 'BINGSI2-SCHROEDINGER-v0.8-RC1'
DEB_VERSION = '0.8.1~rc1'
EPOCH = max(315532800, int(os.environ.get('SOURCE_DATE_EPOCH', '1735689600')))
FILES = (
    '.gitignore', 'README.md', 'BENCHMARK.md', 'CHANGELOG.md', 'DATA_RIGHTS.md', 'FEDERATION.md',
    'MAINTENANCE.md', 'MCP_API.md', 'PLATFORMS.md', 'PRIVACY_METRICS.md', 'RELEASE.md', 'SECURITY.md',
    'SELF_HOSTING.md', 'SENSITIVITY_POLICY.md', 'THREAT_MODEL.md',
    'engine.py', 'desktop.py', 'weekly_worker.py', 'platform_support.py', 'install_check.py',
    'benchmark.py', 'fetch_snapshot.py', 'persona_mcp.py', 'persona_sources.py', 'source_feed.py',
    'privacy_lab.py', 'privacy_audit.py', 'data_rights.py', 'snapshot_updates.py',
    'snapshot_verify.py', 'observable.py', 'observable_queries.json', 'sensitivity_policy.json',
    'persona_axes.json', 'benchmark_report.json', 'privacy_lab_report.json', 'denylist.txt',
    'requirements-benchmark.txt', 'requirements-maintenance.txt', 'requirements-mcp.txt',
    'assets/who-are-you.png', 'assets/icon.ico',
    'personas/*/bio.md', 'personas/*/stories.md', 'personas/*/queries.md',
    'public-release/LICENSE', 'public-release/README.md',
    'launchers/run.sh', 'launchers/run.ps1', 'launchers/installed.cmd',
    'packaging/build.py', 'packaging/release_audit.py', 'packaging/install.nsi',
    'packaging/schroedinger.desktop', 'packaging/Info.plist', 'packaging/schroedinger',
    'packaging/AppRun', 'packaging/smoke.py', 'packaging/appimage_tools.py', 'packaging/android_smoke.py',
    'tests/test_*.py', 'compose.yaml', '.env.example', '.dockerignore',
    'self-hosting/Dockerfile', 'self-hosting/nginx.conf', 'self-hosting/stdio.json',
    'self-hosting/install.py', 'self-hosting/install.sh', 'self-hosting/install.ps1',
    'self-hosting/uninstall.py', 'self-hosting/backup.py',
    'self-hosting/schroedinger-mcp.service', 'self-hosting/schroedinger-weekly.service',
    'self-hosting/schroedinger-weekly.timer',
    'android/settings.gradle', 'android/app/build.gradle', 'android/app/src/main/AndroidManifest.xml',
    'android/app/src/main/java/wtf/error/schroedinger/MainActivity.java',
    'android/app/src/main/python/mobile.py', '.github/workflows/release.yml',
)


def allowed_paths(root=ROOT):
    paths = set()
    for pattern in FILES:
        files = list(root.glob(pattern))
        if not files and '*' not in pattern:
            raise FileNotFoundError(f'Required release member missing: {pattern}')
        for path in files:
            relative = path.relative_to(root)
            if not path.is_file() or path.is_symlink() or path.resolve() != root / relative:
                raise ValueError(f'Unsafe release input: {relative.as_posix()}')
            paths.add(relative)
    if len({p.as_posix().casefold() for p in paths}) != len(paths):
        raise ValueError('Case-colliding release paths.')
    personas = {p.parent for p in paths if p.parts[0] == 'personas'}
    if len(personas) != 48 or any({p.name for p in paths if p.parent == folder} != {'bio.md', 'stories.md', 'queries.md'} for folder in personas):
        raise ValueError('The release requires all 48 bundled personas and all three documents each.')
    return sorted(paths)


def mode(relative):
    return 0o755 if relative.suffix == '.sh' or relative.name in ('schroedinger', 'AppRun') else 0o644


def normalize(root):
    for path in sorted(root.rglob('*'), key=lambda p: len(p.parts), reverse=True):
        if path.is_symlink():
            continue
        path.chmod(0o755 if path.is_dir() else mode(path))
        os.utime(path, (EPOCH, EPOCH))
    root.chmod(0o755)
    os.utime(root, (EPOCH, EPOCH))


def stage(destination):
    for relative in allowed_paths():
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, target)
    normalize(destination)


def linux_tree(target, termux=False):
    prefix = target / ('data/data/com.termux/files/usr' if termux else 'usr')
    stage(prefix / 'lib/schroedinger')
    (prefix / 'bin').mkdir(parents=True)
    launcher = prefix / 'bin/schroedinger'
    data = (ROOT / 'packaging/schroedinger').read_text(encoding='utf-8')
    if termux:
        data = data.replace('#!/bin/sh', '#!/data/data/com.termux/files/usr/bin/sh', 1)
    launcher.write_bytes(data.encode('utf-8'))
    if not termux:
        desktop = prefix / 'share/applications'
        desktop.mkdir(parents=True)
        shutil.copyfile(ROOT / 'packaging/schroedinger.desktop', desktop / 'schroedinger.desktop')
        icons = prefix / 'share/pixmaps'
        icons.mkdir()
        shutil.copyfile(ROOT / 'assets/who-are-you.png', icons / 'schroedinger.png')


def zipper(tree, prefix, output):
    with ZipFile(output, 'x', compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for f in sorted(tree.rglob('*')):
            if not f.is_file() or f.is_symlink():
                continue
            relative = f.relative_to(tree)
            info = ZipInfo(f'{prefix}/{relative.as_posix()}', date_time=time.gmtime(EPOCH)[:6])
            info.create_system = 3
            info.external_attr = (0o100000 | mode(relative)) << 16
            archive.writestr(info, f.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)


def build(kind, output):
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if kind == 'clean':
        staged = output / 'schroedinger-public'
        staged.mkdir(exist_ok=False)
        stage(staged)
        subprocess.run(['git', 'init', '-q', staged], check=True)
        subprocess.run(['git', '-C', staged, '-c', 'core.hooksPath=/dev/null', 'add', '--all'], check=True)
        subprocess.run(['git', '-C', staged, '-c', 'core.hooksPath=/dev/null', '-c', 'user.name=ERROR.WTF',
                        '-c', 'user.email=release@localhost', 'commit', '-qm', 'Stage release allowlist'], check=True)
        return
    with tempfile.TemporaryDirectory() as working:
        folder = Path(working)
        if kind in ('zip', 'portable'):
            stage(folder)
            suffix = 'Python' if kind == 'zip' else 'Windows-portable'
            zipper(folder, 'SCHROEDINGER-v0.8-RC1', output / f'{NAME}-{suffix}.zip')
        elif kind in ('deb', 'termux'):
            linux_tree(folder, termux=(kind == 'termux'))
            controls = folder / 'DEBIAN'
            controls.mkdir()
            deps = 'python, termux-tools' if kind == 'termux' else 'python3 (>= 3.9), python3-tk'
            (controls / 'control').write_text(
                f'Package: schroedinger-absurdum\nVersion: {DEB_VERSION}\nArchitecture: all\n'
                f'Maintainer: ERROR.WTF\nSection: utils\nPriority: optional\nDepends: {deps}\n'
                'Description: Offline Persona-Snapshot und Datenschutzlabor\n', encoding='utf-8')
            normalize(folder)
            tag = '-termux' if kind == 'termux' else ''
            destination = output / f'schroedinger-absurdum{tag}_{DEB_VERSION}_all.deb'
            subprocess.run(['dpkg-deb', '--root-owner-group', '-Zxz', '--build', folder, destination],
                           check=True, env={**os.environ, 'SOURCE_DATE_EPOCH': str(EPOCH)})
        elif kind == 'exe':
            core = folder / 'core'
            stage(core)
            prefix = '/' if os.name == 'nt' else '-'
            subprocess.run(['makensis', f'{prefix}DCORE={core}', f'{prefix}DOUT={output / (NAME + "-Setup.exe")}',
                            ROOT / 'packaging/install.nsi'], check=True)
        elif kind == 'dmg':
            if sys_platform() != 'Darwin':
                raise OSError('A native macOS host is required for .app/.dmg packaging.')
            app = folder / 'Schroedinger.app'
            contents = app / 'Contents'
            stage(contents / 'Resources/core')
            (contents / 'MacOS').mkdir()
            shutil.copyfile(ROOT / 'packaging/schroedinger', contents / 'MacOS/schroedinger')
            shutil.copyfile(ROOT / 'packaging/Info.plist', contents / 'Info.plist')
            normalize(folder)
            subprocess.run(['codesign', '--force', '--sign', '-', app], check=True)
            subprocess.run(['ditto', '-c', '-k', '--keepParent', app, output / f'{NAME}-macOS-app.zip'], check=True)
            (folder / 'Applications').symlink_to('/Applications', target_is_directory=True)
            subprocess.run(['hdiutil', 'create', '-volname', 'Schroedinger', '-srcfolder', folder,
                            '-format', 'UDZO', output / f'{NAME}-macOS.dmg'], check=True)
        elif kind == 'appimage':
            from appimage_tools import ensure_tools
            arch = platform.machine()
            if arch != 'x86_64':
                raise ValueError('The pinned AppImage toolchain targets x86_64 only.')
            linux_tree(folder)
            for src, dst in (('packaging/schroedinger.desktop', 'schroedinger.desktop'), ('packaging/AppRun', 'AppRun'),
                             ('assets/who-are-you.png', 'schroedinger.png'), ('assets/who-are-you.png', '.DirIcon')):
                shutil.copyfile(ROOT / src, folder / dst)
            normalize(folder)
            tool_dir = Path(os.environ.get('SCHROEDINGER_APPIMAGE_TOOLS', str(output / 'toolchain')))
            appimagetool, runtime = ensure_tools(tool_dir)
            subprocess.run([appimagetool, '--runtime-file', runtime, folder, output / f'{NAME}-x86_64.AppImage'],
                           check=True, env={**os.environ, 'ARCH': arch, 'APPIMAGE_EXTRACT_AND_RUN': '1',
                                            'SOURCE_DATE_EPOCH': str(EPOCH)})
        else:
            raise ValueError('Unsupported build type.')


def sys_platform():
    return platform.system()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=['zip', 'portable', 'deb', 'termux', 'exe', 'dmg', 'appimage', 'clean'])
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    build(args.kind, args.output)
