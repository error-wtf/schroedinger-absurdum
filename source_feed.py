"""Bounded MCP client for the project's stateless JSON catalog only."""
import http.client
import json
import re
import time

import engine
from runtime_control import require_network_allowed
from snapshot_catalog import unique_json


class CatalogConnection:
    def __init__(self, url, *, data_root=None):
        self.url = url
        self.data_root = data_root
        self.deadline = time.monotonic() + 45
        self.seq = 0
        self.session = None
        self.version = '2025-06-18'
        self.remaining = 12_000_000

    def send(self, method, params, *, notification=False):
        timeout = min(8, self.deadline - time.monotonic())
        if timeout <= 0 or self.seq >= 2048:
            raise TimeoutError('Catalog refresh exceeded time or request budget.')
        transport = http.client.HTTPSConnection if self.url.scheme == 'https' else http.client.HTTPConnection
        conn = transport(self.url.hostname, self.url.port, timeout=timeout)
        headers = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream',
                   'MCP-Protocol-Version': self.version}
        if self.session:
            headers['Mcp-Session-Id'] = self.session
        self.seq += 1
        request = {'jsonrpc': '2.0', 'method': method, 'params': params}
        if not notification:
            request['id'] = self.seq
        try:
            require_network_allowed(self.data_root)
            conn.request('POST', self.url.path, body=json.dumps(request).encode(), headers=headers)
            with conn.getresponse() as response:
                if notification and response.status == 202:
                    return None
                if response.status != 200 or response.headers.get_content_type() != 'application/json':
                    raise ValueError('Source did not return a stateless JSON MCP reply.')
                size = min(self.remaining, 96_000)
                data = response.read(size + 1)
                if len(data) > size:
                    raise ValueError('Source exceeded response budget.')
                self.remaining -= len(data)
                session = response.getheader('Mcp-Session-Id')
                if method == 'initialize' and session:
                    raise ValueError('Source requires a stateful session; only stateless catalogs are supported.')
            envelope = unique_json(data)
            if (not isinstance(envelope, dict) or envelope.get('jsonrpc') != '2.0'
                    or envelope.get('id') != self.seq or 'error' in envelope or not isinstance(envelope.get('result'), dict)):
                raise ValueError('MCP catalog request failed or returned an invalid envelope.')
            return envelope['result']
        finally:
            conn.close()

    def initialize(self):
        hello = self.send('initialize', {'protocolVersion': self.version, 'capabilities': {},
                                         'clientInfo': {'name': 'schroedinger-catalog', 'version': '1'}})
        version = hello.get('protocolVersion') if isinstance(hello, dict) else None
        if version not in ('2025-03-26', '2025-06-18', '2025-11-25', '2026-07-28'):
            raise ValueError('Unsupported catalog protocol version.')
        self.version = version
        self.send('notifications/initialized', {}, notification=True)
        return hello

    def tool(self, name, **args):
        result = self.send('tools/call', {'name': name, 'arguments': args})
        if not isinstance(result, dict) or result.get('isError'):
            raise ValueError(f'Catalog tool {name} failed.')
        value = result.get('structuredContent')
        if value is None:
            parts = result.get('content')
            if not isinstance(parts, list) or len(parts) != 1 or parts[0].get('type') != 'text':
                raise ValueError(f'Catalog tool {name} did not return JSON data.')
            value = unique_json(parts[0]['text'])
        if not isinstance(value, dict):
            raise ValueError(f'Catalog tool {name} returned a non-object.')
        return value


def paginate(read, next_key, size_cap, initial=0):
    cursor = initial
    seen = 0
    while True:
        page = read(cursor)
        items, following = page.get('items'), page.get(next_key)
        if not isinstance(items, list) or not 0 <= len(items) <= 30 or (seen := seen + len(items)) > size_cap:
            raise ValueError('Invalid or overlarge catalog page.')
        yield from items
        if following is None:
            return
        if type(following) is not int or following <= cursor or not items:
            raise ValueError('Invalid catalog pagination cursor.')
        cursor = following


def read_document(call, persona, name):
    chunks = []
    offset = 0
    for _ in range(12):
        page = call(name, persona=persona, offset=offset)
        text, after = page.get('content'), page.get('next_offset')
        if not isinstance(text, str) or len(text) > 6000 or page.get('persona') != persona:
            raise ValueError('Invalid catalog document.')
        chunks.append(text)
        if after is None:
            return ''.join(chunks)
        if type(after) is not int or after != offset + len(text) or not text:
            raise ValueError('Invalid catalog document cursor.')
        offset = after
    raise ValueError('Catalog document exceeds quota.')


def fetch(url, words, *, data_root=None):
    mcp = CatalogConnection(url, data_root=data_root)
    mcp.initialize()
    label = mcp.tool('get_manifest')
    revision = label.get('catalog_sha256')
    count = label.get('persona_count')
    if not isinstance(revision, str) or not re.fullmatch(r'[0-9a-f]{64}', revision) or type(count) is not int or not 1 <= count <= 128:
        raise ValueError('Missing revision or oversized catalog.')
    seen = set()
    docs = {}
    for persona in paginate(lambda cur: mcp.tool('list_personas', offset=cur, limit=30), 'next_offset', count):
        if not isinstance(persona, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,48}', persona) or persona.casefold() in seen:
            raise ValueError('Invalid or duplicate catalog persona.')
        seen.add(persona.casefold())
        bio = read_document(mcp.tool, persona, 'get_persona')
        story = read_document(mcp.tool, persona, 'get_story')
        queries = ['|section|kind|value|\n|---|---|---|\n']
        has_topic = False
        for row in paginate(lambda cur: mcp.tool('get_fragments', persona=persona, after=cur, limit=30), 'next_cursor', 1200, -1):
            if not isinstance(row, dict):
                raise ValueError('Invalid catalog fragment.')
            section, kind, value = (row.get(k) for k in ('section', 'kind', 'value'))
            if (not isinstance(section, str) or not 1 <= len(section) <= 80 or section.startswith('-')
                    or kind not in ('topic', 'modifier') or not isinstance(value, str) or not 1 <= len(value) <= 240
                    or any(c in section + value for c in '|\r\n\0') or engine.blocked(value, words)):
                raise ValueError('Invalid catalog fragment.')
            has_topic |= kind == 'topic'
            queries.append(f'|{section}|{kind}|{value}|\n')
        if not has_topic:
            raise ValueError('Source persona has no usable topics.')
        docs[persona] = {'bio.md': bio, 'stories.md': story, 'queries.md': ''.join(queries)}
    if len(docs) != count or label != mcp.tool('get_manifest'):
        raise ValueError('Catalog revision or coverage changed during refresh.')
    return revision, docs
