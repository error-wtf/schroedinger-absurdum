import asyncio
import contextlib
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client

import engine
import persona_mcp
import persona_sources

ROOT = Path(__file__).resolve().parents[1]
PORTAL = 'wtf.error.schroedinger'


class McpLifecycle(unittest.TestCase):
    async def verify_session(self, session, count):
        await session.initialize()
        tools = {t.name for t in (await session.list_tools()).tools}
        self.assertIn('get_manifest', tools)
        self.assertTrue(all(name.startswith(('get_', 'list_')) or name == 'healthcheck' for name in tools))
        self.assertNotIn('write', tools)
        uri = (await session.list_resources()).resources[0].uri
        manifest = await session.read_resource(uri)
        self.assertEqual(count, json.loads(manifest.contents[0].text)['persona_count'])
        templates = (await session.list_resource_templates()).resourceTemplates
        self.assertTrue(any('/bio' in t.uriTemplate for t in templates))
        async def call(name, args):
            result = await session.call_tool(name, args)
            self.assertFalse(result.isError, result)
            return result.structuredContent or json.loads(result.content[0].text)
        first = await call('list_personas', {'offset': 0, 'limit': 1})
        self.assertEqual(1, len(first['items']))
        self.assertIn('content', await call('get_persona', {'persona': first['items'][0]}))
        bio = await session.read_resource(f'schroedinger://personas/{first["items"][0]}/bio')
        self.assertTrue(json.loads(bio.contents[0].text)['content'])
        if count > 1:
            second = await call('list_personas', {'offset': first['next_offset'], 'limit': 1})
            self.assertNotEqual(first['items'], second['items'])
        self.assertTrue((await session.call_tool('list_personas', {'limit': 31})).isError)

    def test_stdio_client(self):
        async def run():
            args = StdioServerParameters(command=sys.executable, args=[str(ROOT / 'persona_mcp.py')], cwd=ROOT)
            async with stdio_client(args) as (read, write), ClientSession(read, write) as session:
                await self.verify_session(session, 48)
        asyncio.run(run())

    @contextlib.contextmanager
    def server(self, corpus):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        code = ('import sys, uvicorn, persona_mcp as m; '
                'from pathlib import Path; p=int(sys.argv[1]); '
                's=m.make_server(m.Library(Path(sys.argv[2])),port=p); '
                'uvicorn.run(m.http_app(s),host="127.0.0.1",port=p,log_level="error",access_log=False)')
        with subprocess.Popen([sys.executable, '-c', code, str(port), str(corpus)], cwd=ROOT) as p:
            try:
                deadline = time.monotonic() + 8
                while time.monotonic() < deadline and p.poll() is None:
                    try:
                        with socket.create_connection(('127.0.0.1', port), 0.1):
                            break
                    except OSError:
                        threading.Event().wait(0.03)
                else:
                    self.fail('MCP listener did not start.')
                yield f'http://127.0.0.1:{port}/mcp'
            finally:
                p.terminate()
                p.wait(timeout=10)

    def test_real_http_client_and_offline_source(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            for k, topic in [(1, 'Rotes Papierfalten'), (2, 'Blaues Papierfalten')]:
                persona_sources.studio(root / f'feed{k}', 'PAPIERFUCHS', 'Fiktive Bio', 'Eine kleine Geschichte', topic)
            catalog = root / 'catalog'
            with self.server(root / 'feed1/custom_personas') as first, self.server(root / 'feed2/custom_personas') as second:
                async def run():
                    async with streamablehttp_client(first) as (r, w, _), ClientSession(r, w) as session:
                        await self.verify_session(session, 1)
                asyncio.run(run())
                with httpx.Client(trust_env=False) as c:
                    self.assertIn(c.post(first, headers={'Host': 'blocked.invalid'}, json={}).status_code, (400, 421))
                    self.assertIn(c.post(first, headers={'Origin': 'https://blocked.invalid'}, json={}).status_code, (400, 403))
                    self.assertEqual(413, c.post(first, content=b' ' * 65537).status_code)
                persona_sources.registry(catalog, 'low', first, 20)
                persona_sources.registry(catalog, 'high', second, 90)
                self.assertEqual(1, persona_sources.refresh(catalog, 'low')['cached_personas'])
                persona_sources.refresh(catalog, 'high')
                self.assertIn('PAPIERFUCHS', engine.catalog_ids(ROOT, catalog))
                with engine.open_catalog(ROOT, catalog) as db:
                    self.assertEqual('Blaues Papierfalten', engine.pick(db, 'PAPIERFUCHS', 'topic')[1])
            with self.assertRaises((OSError, ValueError)):
                persona_sources.refresh(catalog, 'high')
            with engine.open_catalog(ROOT, catalog) as db:
                self.assertEqual('Blaues Papierfalten', engine.pick(db, 'PAPIERFUCHS', 'topic')[1])
            persona_sources.registry(catalog, 'high', second, 90, False)
            with engine.open_catalog(ROOT, catalog) as db:
                self.assertEqual('Rotes Papierfalten', engine.pick(db, 'PAPIERFUCHS', 'topic')[1])
            persona_sources.studio(catalog, 'PAPIERFUCHS', 'Eigene Bio', 'Eigene Story', 'Violettes Papierfalten')
            with engine.open_catalog(ROOT, catalog) as db:
                self.assertEqual('Violettes Papierfalten', engine.pick(db, 'PAPIERFUCHS', 'topic')[1])
