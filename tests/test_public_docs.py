import re
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

from version import VERSION

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"!?\[[^]\n]+\]\(([^()\s]+)\)")
LANGUAGES = ('README.md', 'README.de.md', 'README.it.md')


class PublicDocs(unittest.TestCase):
    def test_entry_points_have_current_version_and_connect(self):
        for name in LANGUAGES:
            with self.subTest(name=name):
                content = (ROOT / name).read_text(encoding='utf-8')
                self.assertIn(VERSION, content.splitlines()[0])
                names = {path for path in LINK.findall(content) if path in LANGUAGES}
                self.assertEqual(set(LANGUAGES) - {name}, names)
                self.assertIn('DOWNLOADS.md', LINK.findall(content))

    def test_relative_paths_exist_in_a_clean_distribution(self):
        for name in (*LANGUAGES, 'README.en.md', 'DOWNLOADS.md', 'RELEASE_NOTES.md',
                     'CONTRIBUTING.md', 'CODE_OF_CONDUCT.md', 'SUPPORT.md', 'DATA_RIGHTS.md'):
            doc = ROOT / name
            for link in LINK.findall(doc.read_text(encoding='utf-8')):
                url = urlsplit(link)
                if url.scheme or url.netloc or not url.path:
                    continue
                with self.subTest(document=name, link=link):
                    resolved = (doc.parent / unquote(url.path)).resolve()
                    self.assertTrue(resolved.is_relative_to(ROOT))
                    self.assertTrue(resolved.exists(), f'Broken local documentation link: {link}')
