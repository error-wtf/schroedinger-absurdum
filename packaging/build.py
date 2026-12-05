"""Stage the public allowlist and build installers on suitable hosts."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
NAME = 'BINGSI2-SCHROEDINGER-v0.8'
FILES = (
    'README.md', 'BENCHMARK.md', 'CHANGELOG.md', 'DATA_RIGHTS.md', 'FEDERATION.md',
    'MCP_API.md', 'PLATFORMS.md', 'PRIVACY_METRICS.md', 'RELEASE.md', 'SECURITY.md',
    'SELF_HOSTING.md', 'SENSITIVITY_POLICY.md', 'THREAT_MODEL.md',
    'engine.py', 'desktop.py', 'weekly_worker.py', 'platform_support.py', 'install_check.py',
    'benchmark.py', 'fetch_snapshot.py', 'persona_mcp.py', 'persona_sources.py',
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

PRIVATE = {'CODEX_MASTERPROMPT.md', 'WEEKLY_HERMES.md'}


def stage(destination):
    for pattern in FILES:
        for path in ROOT.glob(pattern):
            if not path.is_file() or path.is_symlink() or path.name in PRIVATE:
                continue
            target = destination / path.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def linux_tree(target):
    stage(target / 'usr/lib/schroedinger')
    (target / 'usr/bin').mkdir(parents=True)
    shutil.copy2(ROOT / 'packaging/schroedinger', target / 'usr/bin/schroedinger')
    desktop = target / 'usr/share/applications'
    desktop.mkdir(parents=True)
    shutil.copy2(ROOT / 'packaging/schroedinger.desktop', desktop / 'schroedinger.desktop')


def build(kind, output):
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if kind == 'clean':
        staged = output / 'schroedinger-public'
        staged.mkdir(exist_ok=False)
        stage(staged)
        subprocess.run(['git', 'init', '-q', staged], check=True)
        subprocess.run(['git', '-C', staged, 'add', '--all'], check=True)
        subprocess.run(['git', '-C', staged, '-c', 'user.name=ERROR.WTF',
                        '-c', 'user.email=release@localhost', 'commit', '-qm',
                        'Stage public source for review'], check=True)
        return
    with tempfile.TemporaryDirectory() as working:
        folder = Path(working)
        if kind == 'zip':
            staged = folder / 'SCHROEDINGER-v0.8'
            stage(staged)
            with ZipFile(output / f'{NAME}-Python.zip', 'w', compression=ZIP_DEFLATED) as archive:
                for file in sorted(staged.rglob('*')):
                    if file.is_file():
                        archive.write(file, file.relative_to(folder).as_posix())
        elif kind == 'deb':
            linux_tree(folder)
            controls = folder / 'DEBIAN'
            controls.mkdir()
            (controls / 'control').write_text(
                'Package: schroedinger-absurdum\nVersion: 0.8.0\nArchitecture: all\n'
                'Maintainer: error.wtf\nSection: utils\nPriority: optional\n'
                'Depends: python3 (>= 3.9), python3-tk\n'
                'Description: Offline Persona-Snapshot und Datenschutzlabor\n', encoding='utf-8')
            subprocess.run(['dpkg-deb', '--root-owner-group', '--build', folder,
                            output / 'schroedinger-absurdum_0.8.0_all.deb'], check=True)
        elif kind == 'exe':
            core = folder / 'core'
            stage(core)
            prefix = '/' if os.name == 'nt' else '-'
            subprocess.run(['makensis', f'{prefix}DCORE={core}', f'{prefix}DOUT={output / (NAME + "-Setup.exe")}',
                            ROOT / 'packaging/install.nsi'], check=True)
        elif kind == 'dmg':
            contents = folder / 'Schroedinger.app/Contents'
            stage(contents / 'Resources/core')
            (contents / 'MacOS').mkdir()
            shutil.copy2(ROOT / 'packaging/schroedinger', contents / 'MacOS/schroedinger')
            shutil.copy2(ROOT / 'packaging/Info.plist', contents / 'Info.plist')
            (folder / 'Applications').symlink_to('/Applications')
            subprocess.run(['hdiutil', 'create', '-volname', 'Schroedinger', '-srcfolder', folder,
                            '-format', 'UDZO', output / f'{NAME}.dmg'], check=True)
        else:
            linux_tree(folder)
            shutil.copy2(ROOT / 'packaging/schroedinger.desktop', folder / 'schroedinger.desktop')
            (folder / 'AppRun').symlink_to('usr/bin/schroedinger')
            subprocess.run(['appimagetool', folder, output / f'{NAME}.AppImage'], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=['zip', 'deb', 'exe', 'dmg', 'appimage', 'clean'])
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    build(args.kind, args.output)
