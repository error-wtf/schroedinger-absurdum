import importlib.util
from pathlib import Path
import tempfile
import unittest

import engine
import persona_sources


class StudioTests(unittest.TestCase):
    def test_isolated_persona_and_ordered_sources(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            persona = persona_sources.studio(root, 'TEST_STUDIO', 'Fiktive Figur.', 'Sie faltet einen Drachen.',
                                             'Drachen aus Papier falten')
            self.assertTrue(persona.joinpath('queries.md').is_file())
            with self.assertRaises((ValueError, FileExistsError)):
                persona_sources.studio(root, 'TEST_STUDIO', 'Fiktive Figur.', 'Story.', 'Neuer Drachen')
            persona_sources.registry(root, 'first', 'https://example.org/mcp', 1)
            rows = persona_sources.registry(root, 'second', 'https://another.example/mcp', 90, False)
            self.assertEqual(rows[0]['name'], 'second')
            self.assertFalse(rows[0]['enabled'])


@unittest.skipUnless(importlib.util.find_spec('mcp'), 'optional MCP dependency')
class CatalogTests(unittest.IsolatedAsyncioTestCase):
    async def test_read_only_surface_and_pagination(self):
        from persona_mcp import Library, make_server
        library = Library(engine.ROOT / 'personas')
        self.addCleanup(library.db.close)
        app = make_server(library)
        manifest = await app.list_resources()
        self.assertIn('schroedinger://catalog/manifest', {str(resource.uri) for resource in manifest})
        tools = {tool.name for tool in await app.list_tools()}
        self.assertEqual(tools, {
            'get_manifest', 'list_personas', 'get_persona', 'list_categories',
            'list_stories', 'get_story', 'get_fragments', 'get_snapshot_manifest',
            'get_snapshot_delta', 'get_checksums', 'get_changelog', 'get_license', 'healthcheck',
            'list_snapshots', 'get_latest_snapshot', 'get_persona_schema', 'get_custom_persona_template',
        })
        response = await app.call_tool('list_personas', {'offset': 0, 'limit': 5})
        self.assertIn('next_offset', str(response))
        with self.assertRaises(Exception):
            await app.call_tool('get_story', {'persona': '../private'})
