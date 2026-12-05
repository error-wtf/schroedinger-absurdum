"""Copy an inactive self-hosted library; use the same command to restore it."""
import argparse
from pathlib import Path
import shutil

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('source', type=Path)
parser.add_argument('destination', type=Path)
args = parser.parse_args()
src, dst = args.source.resolve(), args.destination.resolve()
if not src.is_dir() or dst == src or src in dst.parents or dst.exists():
    parser.error('Use an existing source and a new destination outside it.')
if any(path.is_symlink() for path in src.rglob('*')):
    parser.error('Symbolic links must be removed from the backup source.')
shutil.copytree(src, dst, ignore=shutil.ignore_patterns('.venv', '__pycache__', '.git'))
print(dst)
