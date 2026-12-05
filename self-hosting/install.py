"""Install the audited self-hosting tree into a new directory without starting a service."""
import argparse
from pathlib import Path
import runpy
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--install-sdk', action='store_true', help='Install only locked, hash-verified binary dependencies.')
    parser.add_argument('--wheelhouse', type=Path, help='Use only wheels in this directory (no index/network).')
    parser.add_argument('--init-catalog', action='store_true', help='Build the bundled unsigned example data catalog.')
    args = parser.parse_args()
    if args.wheelhouse is not None and not (args.install_sdk and args.wheelhouse.is_dir()):
        parser.error('--wheelhouse requires --install-sdk and an existing directory')
    if args.destination.is_symlink():
        parser.error('Destination must be a new directory, not a link.')
    destination = args.destination.resolve()
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    builder = runpy.run_path(str(ROOT / 'packaging/build.py'))
    builder['stage'](destination, builder['MCP_FILES'])
    venv.EnvBuilder(with_pip=args.install_sdk).create(destination / '.venv')
    executable = destination / ('.venv/Scripts/python.exe' if sys.platform == 'win32' else '.venv/bin/python')
    if args.install_sdk:
        command = [executable, '-m', 'pip', '--isolated', '--disable-pip-version-check', '--no-input', 'install',
                   '--require-hashes', '--only-binary=:all:', '-r', destination / 'requirements-mcp.lock']
        if args.wheelhouse is not None:
            command.extend(('--no-index', '--find-links', args.wheelhouse.resolve()))
        subprocess.run(command, check=True)
    if args.init_catalog:
        subprocess.run([executable, '-B', destination / 'packaging/persona_package.py', destination / 'catalog'], check=True)
    (destination / '.schroedinger-install').write_text(builder['VERSION'] + '\n', encoding='utf-8')
    print(destination)


if __name__ == '__main__':
    main()
