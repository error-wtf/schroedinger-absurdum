"""Disable a local installation entrypoint while retaining its corpus and databases."""
import argparse
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('destination', type=Path)
args = parser.parse_args()
root = args.destination.resolve()
marker = root / '.schroedinger-install'
if marker.is_symlink() or not marker.is_file():
    parser.error('No SCHRÖDINGER installation marker.')
marker.rename(root / '.schroedinger-retired')
print('Retired. Stop any user service separately; local data and source files were kept.')
