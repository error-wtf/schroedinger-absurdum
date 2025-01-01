"""Probe a real SCHRÖDINGER catalog with the official Python SDK (no mutations)."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from urllib.parse import urlsplit

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from pydantic import AnyUrl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import snapshot_catalog as contract
import snapshot_updates as updates
import snapshot_verify

from typing import Any

TOOLS = {'get_manifest', 'list_snapshots', 'get_latest_snapshot', 'get_snapshot_manifest', 'list_personas',
         'get_persona', 'list_categories', 'list_stories', 'get_story', 'get_fragments', 'get_checksums',
         'get_changelog', 'get_persona_schema', 'get_custom_persona_template', 'get_license', 'healthcheck',
         'get_snapshot_delta'}


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def unpack(result):
    value = result.model_dump(by_alias=True)
    need(not value.get('isError'), 'MCP tool reported an error.')
    if value.get('structuredContent') is not None:
        return value['structuredContent']
    text = value['content'][0]['text']
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        return text


async def probe(url, pin, socket_path=None, *, controls=True):
    endpoint = urlsplit(url)
    origin = f'{endpoint.scheme}://{endpoint.netloc}'
    transport = httpx.AsyncHTTPTransport(uds=str(socket_path), trust_env=False) if socket_path else None
    async with httpx.AsyncClient(transport=transport, trust_env=False, timeout=20) as http:
        connect: Any = streamable_http_client  # This probe uses the exact locked SDK v1 contract.
        async with connect(url, http_client=http, terminate_on_close=False) as (read, write, session_id):
            async with ClientSession(read, write) as mcp:
                hello = await mcp.initialize()
                listing = (await mcp.list_tools()).model_dump(by_alias=True)
                need({t['name'] for t in listing['tools']} == TOOLS and not listing.get('nextCursor'), 'Unexpected MCP tool discovery.')
                need(all((t.get('annotations') or {}).get('readOnlyHint') is True for t in listing['tools']),
                     'Read-only annotation missing.')
                need(session_id() is None, 'Published catalog must remain stateless.')
                async def call(name, **kwargs) -> Any:
                    return unpack(await mcp.call_tool(name, kwargs))
                summary = await call('get_manifest')
                snapshots = []
                offset = 0
                page = await call('list_snapshots', offset=offset, limit=1)
                while True:
                    snapshots.extend(page['items'])
                    next_offset = page.get('next_offset')
                    if next_offset is None:
                        break
                    need(next_offset == offset + 1 and len(snapshots) < contract.MAX_SNAPSHOTS, 'Invalid catalog cursor.')
                    offset = next_offset
                    page = await call('list_snapshots', offset=offset, limit=1)
                latest = contract.descriptor((await call('get_latest_snapshot'))['snapshot'])
                version = latest['version']
                need(summary['version'] == version == snapshots[0]['version'], 'Latest snapshot inconsistency.')
                need(contract.descriptor((await call('get_snapshot_manifest', version=version))['snapshot']) == latest,
                     'Snapshot descriptors disagree.')
                persona_list = []
                offset = 0
                page = await call('list_personas', offset=offset, limit=13, version=version)
                while True:
                    persona_list.extend(page['items'])
                    if page['next_offset'] is None:
                        break
                    need(page['next_offset'] == offset + len(page['items']) and len(persona_list) < 3340,
                         'Invalid persona cursor.')
                    offset = page['next_offset']
                    page = await call('list_personas', offset=offset, limit=13, version=version)
                need(len(set(persona_list)) == len(persona_list) == latest['persona_count'], 'Persona list count differs.')
                persona = persona_list[0]
                need(bool((await call('get_persona', persona=persona))['content']), 'Missing biography.')
                need(bool((await call('get_story', persona=persona))['content']), 'Missing story.')
                need(bool((await call('list_stories', limit=1))['items']), 'Missing stories list.')
                need(bool((await call('list_categories', persona=persona))['items']), 'Missing categories.')
                need(bool((await call('get_fragments', persona=persona, limit=1))['items']), 'Missing fragments.')
                check = (await call('get_checksums', version=version, limit=1))['items'][0]
                need(bool((await call('get_persona_schema'))['schema']), 'Missing persona schema.')
                need(len((await call('get_custom_persona_template'))['documents']) == 3, 'Missing custom template.')
                need(bool(await call('get_changelog')) and bool(await call('get_license')), 'Missing release docs.')
                need((await call('healthcheck'))['mode'] == 'read-only', 'Invalid service health result.')
                need((await call('get_snapshot_delta', from_version=snapshots[-1]['version']))['available'], 'Missing known delta data.')
                resources = await mcp.list_resources()
                resource = await mcp.read_resource(AnyUrl('schroedinger://catalog/manifest'))
                need(len(resources.resources) >= 5 and json.loads(resource.model_dump(by_alias=True)['contents'][0]['text'])['version'] == version, 'Resource mismatch.')
                if controls:
                    rejected = await mcp.call_tool('get_persona', {'persona': 'not-a-published-persona'})
                    need(rejected.model_dump(by_alias=True).get('isError') is True, 'Unknown persona was not rejected.')
        rows = []
        for item in snapshots:
            # Independently validate the bytes of every published descriptor, not just its MCP response.
            async with connect(url, http_client=http, terminate_on_close=False) as (read, write, _):
                async with ClientSession(read, write) as mcp:
                    await mcp.initialize()
                    result = unpack(await mcp.call_tool('get_snapshot_manifest', {'version': item['version']}))
                    row = contract.descriptor(result['snapshot'])
            with tempfile.TemporaryDirectory(prefix='persona-probe-') as name:
                folder = Path(name)
                for part, entry in row['files'].items():
                    data = bytearray()
                    async with http.stream('GET', origin + entry['path']) as response:
                        response.raise_for_status()
                        async for block in response.aiter_bytes(65536):
                            data.extend(block)
                            need(len(data) <= entry['bytes'], 'Download exceeded its declared length.')
                    need(len(data) == entry['bytes'] and hashlib.sha256(data).hexdigest() == entry['sha256'],
                         'Downloaded object failed SHA-256 or length check.')
                    (folder / part).write_bytes(data)
                manifest, _ = updates.check_signature(folder / 'manifest', folder / 'signature', pin)
                need(updates.publisher(updates.key('public', folder / 'key')) == manifest['publisher'], 'Key differs from publisher pin.')
                readback = snapshot_verify.verify(folder / 'archive')
                need(readback['files'] == manifest['files'], 'Archive member bytes differ from signed inventory.')
                if row['version'] == version:
                    need(persona_list == contract.complete_inventory(manifest['files']), 'MCP and downloaded persona IDs differ.')
                    need(manifest['files'][check['path']]['sha256'] == check['sha256'], 'MCP checksum differs from signed manifest.')
                rows.append({'version': row['version'], 'kind': row['kind'], 'personas': row['persona_count'],
                             'stories': row['story_count'], 'zip_bytes': row['files']['archive']['bytes'],
                             'zip_sha256': row['files']['archive']['sha256'], 'signature': 'verified-ed25519'})
        if controls:
            zip_url = origin + latest['files']['archive']['path']
            one = await http.get(zip_url, headers={'Range': 'bytes=0-15'})
            need(one.status_code == 206 and len(one.content) == 16 and one.content.startswith(b'PK'), 'ZIP range failed.')
            wrong_origin = await http.get(zip_url, headers={'Origin': 'https://not-allowed.invalid'})
            need(wrong_origin.status_code == 403, 'Origin was not rejected.')
            wrong_host = await http.get(zip_url, headers={'Host': 'not-allowed.invalid'}) if socket_path or endpoint.scheme == 'http' else None
            need(wrong_host is None or wrong_host.status_code == 421, 'Wrong Host was not rejected.')
            hidden = await http.get(origin + f'/snapshots/{version}/arbitrary-file.txt')
            huge = await http.post(url, content=b' ' * 65537, headers={'Content-Type': 'application/json'})
            need(hidden.status_code == 404 and huge.status_code == 413, 'File allowlist or request-size gate failed.')
        return {'protocol': hello.protocolVersion, 'server': hello.serverInfo.name, 'tools': len(TOOLS),
                'resources': len(resources.resources), 'latest': version, 'snapshots': rows,
                'controls': 'passed' if controls else 'not-run', 'checked_host': bool(socket_path or endpoint.scheme == 'http')}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('url')
    parser.add_argument('--pin', type=Path, default=ROOT / 'PERSONA_PUBLISHER.pem')
    parser.add_argument('--uds', type=Path)
    args = parser.parse_args()
    print(json.dumps(asyncio.run(probe(args.url, args.pin, args.uds)), ensure_ascii=False))
