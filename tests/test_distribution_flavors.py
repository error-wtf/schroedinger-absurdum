import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from snapshot_verify import verify
from version import VERSION

ROOT = Path(__file__).resolve().parents[1]
PREFIX = f'SCHROEDINGER-ABSURDUM-{VERSION}'


class Distributions(unittest.TestCase):
    def test_exact_flavors_rebuild_and_scope(self):
        flavors = dict(source='Source', standalone='Standalone', portable='Windows-x64-Portable',
                       **{'linux-portable': 'Linux-x64-Portable', 'macos-portable': 'macOS-Portable',
                          'termux-zip': 'Android-Termux', 'mcp-selfhosting': 'MCP-SelfHosting',
                          'persona-snapshot': 'Persona-Snapshot', 'full-offline': 'Full-Offline'})
        with tempfile.TemporaryDirectory() as work:
            dst = Path(work)
            for kind, suffix in flavors.items():
                with self.subTest(kind=kind):
                    result = subprocess.run([sys.executable, '-B', str(ROOT/'packaging/build.py'), kind, str(dst)],
                                            cwd=ROOT, capture_output=True, timeout=30)
                    self.assertEqual(0, result.returncode, result.stderr.decode(errors='replace'))
                    item = dst/f'{PREFIX}-{suffix}.zip'
                    with ZipFile(item) as bundle:
                        self.assertIsNone(bundle.testzip())
                        names = bundle.namelist()
                        self.assertFalse(any('.git/' in n or 'MASTERPROMPT' in n for n in names))
                        relative = [n if kind == 'persona-snapshot' else n.split('/', 1)[-1] for n in names]
                        self.assertEqual(48, sum(n.startswith('personas/') and n.endswith('/queries.md') for n in relative))
                        if kind != 'persona-snapshot':
                            self.assertIn('templates/personas/BEISPIEL/queries.md', relative)
                        if kind == 'mcp-selfhosting':
                            self.assertTrue(any(n.endswith('/self-hosting/Dockerfile') for n in names))
                            self.assertFalse(any(n.endswith('/desktop.py') for n in names))
                        elif kind == 'persona-snapshot':
                            self.assertEqual(144, len(verify(item)['files']))
                        else:
                            self.assertTrue(any(n.endswith('/runtime_control.py') for n in names))
                            self.assertTrue(any(n.endswith('/version.py') for n in names))
            self.assertEqual({f'{PREFIX}-{s}.zip' for s in flavors.values()}, {p.name for p in dst.iterdir()})
