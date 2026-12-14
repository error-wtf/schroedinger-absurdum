"""Build SCHRÖDINGER ABSURDUM distributions from an explicit source allowlist."""
import argparse
import os
from pathlib import Path
import platform
import runpy
import shutil
import subprocess
import tempfile
import time
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
versions = runpy.run_path(str(ROOT / 'version.py'))
VERSION, DEB_VERSION = versions['VERSION'], versions['DEB_VERSION']
NAME = f'SCHROEDINGER-ABSURDUM-{VERSION}'
ZIP_FLAVORS = {
    'source': ('Source', 'Quellcode mit öffentlicher Test-Suite und Persona-Korpus.'),
    'standalone': ('Standalone', 'Entpacken und starten; vorhandenes Python (GUI: Tk) erforderlich.'),
    'portable': ('Windows-x64-Portable', 'Windows-Launcher; vorhandenes Python mit Tk erforderlich.'),
    'linux-portable': ('Linux-x64-Portable', 'Linux-Launcher; vorhandenes Python mit Tk erforderlich.'),
    'macos-portable': ('macOS-Portable', 'macOS-Portabler Quell-Launcher; Python und Tk erforderlich, keine signierte App.'),
    'termux-zip': ('Android-Termux', 'Termux-CLI; vorhandenes Termux und Python erforderlich, keine APK.'),
    'mcp-selfhosting': ('MCP-SelfHosting', 'Optionaler Leseserver; Python/MCP-SDK oder Docker erforderlich.'),
    'persona-snapshot': ('Persona-Snapshot', 'Datenarchiv aus der mitgelieferten Vollbibliothek; kein Programm.'),
    'custom-persona-template': ('Custom-Persona-Template', 'Validierbare lokale Beispielbibliothek.'),
    'full-offline': ('Full-Offline', 'Offline-Client, vollständiger Korpus und lokale Dokumentation. Keine Python-Laufzeit enthalten.'),
}
EPOCH = max(315532800, int(os.environ.get('SOURCE_DATE_EPOCH', '1735689600')))
PERSONA_FILES = ('PERSONA_SCHEMA.json', 'PERSONA_PUBLISHER.pem', 'PERSONA_CHANGELOG.md',
                 'templates/personas/BEISPIEL/bio.md', 'templates/personas/BEISPIEL/stories.md',
                 'templates/personas/BEISPIEL/queries.md')
PERSONA_DOCS = ('README.de.md', 'README.it.md', 'DOWNLOADS.md', 'FAQ.md', 'RELEASE_NOTES.md',
                'PERSONA_SCHEMA.md', 'SNAPSHOT_FORMAT.md', 'ASSETS.md', 'assets/persona-snapshot-manager.png',
                'CONTRIBUTING.md', 'CODE_OF_CONDUCT.md', 'SUPPORT.md', 'THIRD_PARTY_LICENSES.md')
PERSONA_CLIENT = ('snapshot_catalog.py', 'snapshot_manager.py', 'snapshot_cli.py', 'snapshot_ui.py', 'ed25519_verify.py')
FILES = (
    *PERSONA_FILES, *PERSONA_DOCS, *PERSONA_CLIENT,
    '.gitignore', 'LICENSE', 'README.md', 'README.en.md', 'BENCHMARK.md', 'CHANGELOG.md', 'DATA_RIGHTS.md', 'FEDERATION.md',
    'MAINTENANCE.md', 'MCP_API.md', 'PLATFORMS.md', 'PRIVACY_METRICS.md', 'RELEASE.md', 'SECURITY.md',
    'SELF_HOSTING.md', 'SENSITIVITY_POLICY.md', 'THREAT_MODEL.md',
    'MISSION.md', 'ARCHITECTURE.md', 'SHIELD_SOURCES.md', 'DNS_DIAGNOSTICS.md',
    'engine.py', 'desktop.py', 'ui_web.py', 'qt_app.py', 'system_apply.py', 'autopilot.py', 'real_obfuscation.py', 'weekly_worker.py', 'platform_support.py', 'install_check.py',
    'version.py', 'runtime_control.py', 'dns_probe.py', 'dns_encrypted.py', 'requirements-dns.lock',
    'shield.py', 'shield_hosts.py', 'shield_discovery.py', 'shield_setup.py', 'shield_ui.py', 'shield_worker.py',
    'benchmark.py', 'fetch_snapshot.py', 'persona_mcp.py', 'persona_sources.py', 'source_feed.py',
    'privacy_lab.py', 'privacy_audit.py', 'data_rights.py', 'data_rights_center.py', 'data_rights_mcp.py',
    'data_rights_ui.py', 'wizard_ui.py', 'data_rights_core/*.py', 'data_rights_core/LICENSE.MIT',
    'data_rights_core/data/*.json', 'snapshot_updates.py',
    'snapshot_verify.py', 'observable.py', 'observable_queries.json', 'sensitivity_policy.json',
    'persona_axes.json', 'benchmark_report.json', 'privacy_lab_report.json', 'denylist.txt',
    'requirements-benchmark.txt', 'requirements-maintenance.txt', 'requirements-mcp.txt', 'requirements-mcp.lock',
    'assets/who-are-you.png', 'assets/who-are-you-icon.png', 'assets/icon.ico',
    'personas/*/bio.md', 'personas/*/stories.md', 'personas/*/queries.md',
    'public-release/LICENSE', 'public-release/README.md',
    'launchers/run.sh', 'launchers/run.ps1', 'launchers/installed.cmd',
    'packaging/build.py', 'packaging/build_all.py', 'packaging/release_audit.py', 'packaging/install.nsi',
    'packaging/schroedinger.desktop', 'packaging/Info.plist', 'packaging/schroedinger',
    'packaging/AppRun', 'packaging/smoke.py', 'packaging/appimage_tools.py', 'packaging/android_smoke.py',
    'packaging/shield_smoke.py', 'packaging/persona_package.py', 'packaging/persona_probe.py', 'packaging/snapshot_e2e.py',
    'tests/test_*.py', 'compose.yaml', '.env.example', '.dockerignore',
    'self-hosting/Dockerfile', 'self-hosting/nginx.conf', 'self-hosting/stdio.json',
    'self-hosting/install.py', 'self-hosting/install.sh', 'self-hosting/install.ps1',
    'self-hosting/uninstall.py', 'self-hosting/backup.py',
    'self-hosting/schroedinger-mcp.service', 'self-hosting/schroedinger-weekly.service',
    'self-hosting/schroedinger-weekly.timer',
    'self-hosting/schroedinger-shield.service', 'self-hosting/schroedinger-shield.timer',
    'android/settings.gradle', 'android/app/build.gradle', 'android/app/src/main/AndroidManifest.xml',
    'android/app/src/main/res/drawable/ic_launcher.png',
    'android/app/src/main/java/wtf/error/schroedinger/MainActivity.java',
    'android/app/src/main/python/mobile.py', 'android/app/src/main/python/snapshot_mobile.py', '.github/workflows/ci.yml',
    '.github/ISSUE_TEMPLATE/bug.md', '.github/ISSUE_TEMPLATE/feature.md', '.github/ISSUE_TEMPLATE/persona.md',
    '.github/pull_request_template.md',
)
CORPUS = ('personas/*/bio.md', 'personas/*/stories.md', 'personas/*/queries.md')
MCP_FILES = (*CORPUS, *PERSONA_FILES, 'engine.py', 'version.py', 'persona_mcp.py', 'snapshot_verify.py',
             'snapshot_updates.py', 'snapshot_catalog.py', 'persona_sources.py', 'packaging/persona_package.py',
             'requirements-mcp.txt', 'requirements-mcp.lock', 'denylist.txt', 'CHANGELOG.md', 'SELF_HOSTING.md', 'MCP_API.md', 'SNAPSHOT_FORMAT.md',
             'public-release/LICENSE', 'packaging/build.py', 'compose.yaml', '.env.example', '.dockerignore',
             'self-hosting/Dockerfile', 'self-hosting/install.py', 'self-hosting/install.sh',
             'self-hosting/install.ps1', 'self-hosting/uninstall.py', 'self-hosting/backup.py',
             'self-hosting/nginx.conf', 'self-hosting/stdio.json', 'self-hosting/schroedinger-mcp.service')
CORE_FILES = (*PERSONA_FILES, *PERSONA_DOCS, *PERSONA_CLIENT, 'README.md', 'README.en.md', 'PLATFORMS.md', 'DATA_RIGHTS.md', 'SENSITIVITY_POLICY.md',
              'SECURITY.md', 'THREAT_MODEL.md', 'FEDERATION.md', 'ARCHITECTURE.md', 'SHIELD_SOURCES.md',
              'RELEASE.md', 'MISSION.md', 'CHANGELOG.md', 'PRIVACY_METRICS.md', 'BENCHMARK.md',
              'SELF_HOSTING.md', 'MCP_API.md', 'MAINTENANCE.md', 'public-release/LICENSE',
              'engine.py', 'version.py', 'runtime_control.py', 'desktop.py', 'ui_web.py', 'qt_app.py', 'system_apply.py', 'autopilot.py', 'real_obfuscation.py', 'shield.py', 'shield_ui.py',
              'shield_setup.py', 'shield_hosts.py', 'shield_discovery.py', 'shield_worker.py',
              'install_check.py', 'platform_support.py', 'dns_probe.py', 'dns_encrypted.py', 'requirements-dns.lock',
              'DNS_DIAGNOSTICS.md', 'benchmark.py', 'privacy_lab.py', 'privacy_audit.py',
              'observable.py', 'observable_queries.json', 'sensitivity_policy.json', 'persona_axes.json',
              'data_rights.py', 'data_rights_center.py', 'data_rights_mcp.py', 'data_rights_ui.py', 'wizard_ui.py',
              'data_rights_core/*.py', 'data_rights_core/LICENSE.MIT', 'data_rights_core/data/*.json',
              'denylist.txt', 'persona_sources.py', 'source_feed.py', 'snapshot_verify.py',
              'snapshot_updates.py', 'fetch_snapshot.py', 'weekly_worker.py', 'requirements-benchmark.txt',
              'requirements-maintenance.txt', 'requirements-mcp.txt', 'requirements-mcp.lock', *CORPUS)


def allowed_paths(root=ROOT, patterns=FILES, *, template=False):
    root = root.resolve()
    paths = set()
    for pattern in patterns:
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
    seen_parents = {}
    for path in paths:
        for parent in path.parents:
            folded = parent.as_posix().casefold()
            if seen_parents.setdefault(folded, parent) != parent:
                raise ValueError('Case-colliding release directories.')
    personas = {p.parent for p in paths if p.parts[0] == 'personas'}
    if len(personas) != (1 if template else 48) or any({p.name for p in paths if p.parent == folder} != {'bio.md', 'stories.md', 'queries.md'} for folder in personas):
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


def stage(destination, patterns=FILES, source=ROOT):
    if destination.is_symlink():
        raise ValueError('Unsafe staging destination.')
    destination.mkdir(parents=True, exist_ok=True)
    if any(destination.iterdir()):
        raise ValueError('Staging destination must be empty.')
    for relative in allowed_paths(source, patterns, template=source != ROOT):
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, target)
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
        docs = prefix / 'share/doc/schroedinger-absurdum'
        docs.mkdir(parents=True)
        shutil.copyfile(ROOT / 'public-release/LICENSE', docs / 'copyright')


def zipper(tree, prefix, output):
    with ZipFile(output, 'x', compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for f in sorted(tree.rglob('*')):
            if f.is_symlink():
                raise ValueError('Links are not accepted in ZIP staging.')
            if not f.is_file():
                continue
            relative = f.relative_to(tree)
            member = '/'.join(filter(None, (prefix, relative.as_posix())))
            info = ZipInfo(member, date_time=time.gmtime(EPOCH)[:6])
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
        timestamp = f'{EPOCH} +0000'
        clean_env = {**os.environ, 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull,
                     'GIT_AUTHOR_DATE': timestamp, 'GIT_COMMITTER_DATE': timestamp}
        subprocess.run(['git', 'init', '-q', '--template=', '-b', 'release', staged], check=True, env=clean_env)
        subprocess.run(['git', '-C', staged, '-c', 'core.hooksPath=' + os.devnull, 'add', '--all'],
                       check=True, env=clean_env)
        subprocess.run(['git', '-C', staged, '-c', 'core.hooksPath=' + os.devnull, '-c', 'user.name=ERROR.WTF',
                        '-c', 'user.email=release@localhost', 'commit', '-qm', 'Stage release allowlist'],
                       check=True, env=clean_env)
        return
    if kind == 'zip':
        kind = 'source'
    with tempfile.TemporaryDirectory() as working:
        folder = Path(working)
        if kind in ZIP_FLAVORS:
            suffix, description = ZIP_FLAVORS[kind]
            if kind == 'persona-snapshot':
                stage(folder, CORPUS)
                prefix = ''
            elif kind == 'custom-persona-template':
                stage(folder, tuple(x[len('templates/'):] for x in PERSONA_FILES if x.startswith('templates/')), ROOT / 'templates')
                prefix = ''
            else:
                launchers = {'portable': ('launchers/installed.cmd', 'launchers/run.ps1'),
                             'linux-portable': ('launchers/run.sh',), 'macos-portable': ('launchers/run.sh',),
                             'termux-zip': ('launchers/run.sh',),
                             'standalone': ('launchers/run.sh', 'launchers/run.ps1', 'launchers/installed.cmd')}
                patterns = MCP_FILES if kind == 'mcp-selfhosting' else (
                    (*CORE_FILES, *launchers[kind]) if kind in launchers else FILES)
                stage(folder, patterns)
                (folder / 'DISTRIBUTION.md').write_text(f'# {NAME} — {suffix}\n\n{description}\n', encoding='utf-8')
                prefix = NAME
            zipper(folder, prefix, output / f'{NAME}-{suffix}.zip')
        elif kind == 'persona-schema':
            import json
            data = (ROOT / 'PERSONA_SCHEMA.json').read_bytes()
            json.loads(data)
            with (output / 'PERSONA_SCHEMA.json').open('xb') as schema:
                schema.write(data)
        elif kind in ('deb', 'termux'):
            linux_tree(folder, termux=(kind == 'termux'))
            controls = folder / 'DEBIAN'
            controls.mkdir()
            deps = 'python, termux-tools' if kind == 'termux' else 'python3 (>= 3.9), python3-tk, python3-cryptography'
            (controls / 'control').write_text(
                f'Package: schroedinger-absurdum\nVersion: {DEB_VERSION}\nArchitecture: all\n'
                f'Maintainer: ERROR.WTF <release@localhost>\nSection: utils\nPriority: optional\nDepends: {deps}\n'
                'Description: Local privacy tools and fictional persona library\n'
                ' Offline generation and research; the package does not change DNS.\n', encoding='utf-8')
            normalize(folder)
            tag = '-termux' if kind == 'termux' else ''
            destination = output / f'schroedinger-absurdum{tag}_{DEB_VERSION}_all.deb'
            subprocess.run(['dpkg-deb', '--root-owner-group', '-Zxz', '--build', folder, destination],
                           check=True, env={**os.environ, 'SOURCE_DATE_EPOCH': str(EPOCH)})
        elif kind == 'exe':
            core = folder / 'core'
            stage(core)
            prefix = '/' if os.name == 'nt' else '-'
            subprocess.run(['makensis', f'{prefix}DCORE={core}', f'{prefix}DVERSION={VERSION}',
                            f'{prefix}DOUT={output / (NAME + "-Windows-x64-Setup.exe")}',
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
    parser.add_argument('kind', choices=[*ZIP_FLAVORS, 'zip', 'persona-schema', 'deb', 'termux', 'exe', 'dmg', 'appimage', 'clean'])
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    build(args.kind, args.output)
