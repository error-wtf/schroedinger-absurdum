"""Install a local self-hosting tree without starting listeners or services."""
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
    parser.add_argument('--install-sdk', action='store_true', help='Install MCP SDK dependencies in the new virtualenv.')
    args = parser.parse_args()
    destination = args.destination.resolve()
    destination.mkdir(parents=True, exist_ok=False)
    stage = runpy.run_path(str(ROOT / 'packaging/build.py'))['stage']
    stage(destination)
    venv.EnvBuilder(with_pip=args.install_sdk).create(destination / '.venv')
    if args.install_sdk:
        executable = destination / ('.venv/Scripts/python.exe' if sys.platform == 'win32' else '.venv/bin/python')
        subprocess.run([executable, '-m', 'pip', 'install', '-r', destination / 'requirements-mcp.txt'], check=True)
    (destination / '.schroedinger-install').write_text('0.8\n', encoding='utf-8')
    print(destination)


if __name__ == '__main__':
    main()
