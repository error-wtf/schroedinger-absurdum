"""Shared, data-only snapshot catalog contract; no network or publication side effects."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import stat

import snapshot_updates as updates
import snapshot_verify

OFFICIAL_MCP = 'https://persona.piduncu.com/mcp'
OFFICIAL_NAME = 'ERROR.WTF'
CONTRACT = 1
MAX_ARCHIVE = 512_000_000
MAX_METADATA = 4_000_000
MAX_SNAPSHOTS = 12
VERSION_FILES = {'archive': 'persona-snapshot.zip', 'manifest': 'manifest.json',
                 'signature': 'manifest.sig', 'key': 'publisher.pem', 'license': 'LICENSE'}
DOCUMENTS = ('bio.md', 'stories.md', 'queries.md')
ID = re.compile(r'[A-Za-z0-9_-]{1,48}\Z')
RESERVED = {'CON', 'PRN', 'AUX', 'NUL', *(f'{p}{i}' for p in ('COM','LPT') for i in range(10))}


def persona_id(name):
    if not isinstance(name, str) or not ID.fullmatch(name) or name.upper() in RESERVED:
        raise ValueError('Invalid persona ID.')
    return name


def unique_json(data):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError('Duplicate JSON member.')
        return result
    def invalid(_value):
        raise ValueError('Non-finite JSON value.')
    return json.loads(data, object_pairs_hook=unique, parse_constant=invalid)


def regular(path, limit):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or not 1 <= info.st_size <= limit:
        raise ValueError('Unexpected file type, empty file or size limit exceeded.')
    return info


def read(path, limit=MAX_METADATA):
    info = regular(path, limit)
    with path.open('rb') as file:
        data = file.read(limit + 1)
    if len(data) != info.st_size:
        raise ValueError('File changed while reading.')
    return data


def digest_file(path, limit):
    info = regular(path, limit)
    digest = hashlib.sha256()
    seen = 0
    with path.open('rb') as file:
        while block := file.read(65536):
            seen += len(block)
            if seen > info.st_size:
                raise ValueError('File changed while hashing.')
            digest.update(block)
    if seen != info.st_size:
        raise ValueError('File changed while hashing.')
    return digest.hexdigest(), seen


def complete_inventory(files):
    updates.inventory(files)
    groups = {}
    for path in files:
        _, name, document = path.split('/')
        groups.setdefault(persona_id(name), set()).add(document)
    if not groups or any(documents != set(DOCUMENTS) for documents in groups.values()):
        raise ValueError('Each persona needs all three Markdown documents.')
    return sorted(groups)


def snapshot_manifest(data):
    raw = unique_json(data)
    if not isinstance(raw, dict) or type(raw.get('schema')) is not int:
        raise ValueError('Invalid snapshot schema.')
    if raw['schema'] == 1 and set(raw) != {'schema', 'version', 'files', 'bytes'}:
        raise ValueError('Unrecognized unsigned manifest fields.')
    manifest = updates.decode(data)
    if manifest.get('base') is not None:
        raise ValueError('The snapshot catalog requires a complete snapshot.')
    complete_inventory(manifest['files'])
    if not 0 < manifest['bytes'] <= updates.QUOTA:
        raise ValueError('Uncompressed snapshot quota exceeded.')
    return manifest


def part_path(version, part):
    updates.version_key(version)
    return f'/snapshots/{version}/{VERSION_FILES[part]}'


def descriptor(value):
    fields = {'version', 'kind', 'signed', 'persona_count', 'story_count', 'files', 'payload_bytes'}
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError('Invalid download descriptor.')
    version = value['version']
    updates.version_key(version)
    signed = value['signed']
    if type(signed) is not bool or value['kind'] not in ('starter', 'full', 'community'):
        raise ValueError('Invalid snapshot kind or signature information.')
    for field in ('persona_count', 'story_count', 'payload_bytes'):
        if type(value[field]) is not int or not 0 <= value[field] <= updates.QUOTA:
            raise ValueError('Invalid snapshot count.')
    if not 1 <= value['persona_count'] <= 3333 or not 1 <= value['payload_bytes'] <= updates.QUOTA:
        raise ValueError('Snapshot catalog is empty or over quota.')
    files = value['files']
    required = {'archive', 'manifest', 'license'} | ({'signature', 'key'} if signed else set())
    if not isinstance(files, dict) or set(files) != required:
        raise ValueError('Download parts missing or unrecognized.')
    sizes = {'archive': MAX_ARCHIVE, 'manifest': MAX_METADATA, 'signature': 64, 'key': 4096, 'license': 32_000}
    for part, entry in files.items():
        if (not isinstance(entry, dict) or set(entry) != {'path', 'bytes', 'sha256'}
                or entry['path'] != part_path(version, part) or type(entry['bytes']) is not int
                or not 1 <= entry['bytes'] <= sizes[part] or not isinstance(entry['sha256'], str)
                or not updates.HEX.fullmatch(entry['sha256']) or part == 'signature' and entry['bytes'] != 64):
            raise ValueError('Invalid path, size or digest in download descriptor.')
    return value


def count_stories(corpus, names):
    count = 0
    for name in names:
        with (corpus / name / 'stories.md').open(encoding='utf-8') as file:
            headings = numbered = 0
            for line in file:
                headings += line.startswith('# ')
                numbered += bool(re.match(r'^#{1,3}\s+.+\bStory\s+[0-9]+\b', line, re.I))
            count += numbered or headings or 1  # An unheaded document is one story collection.
    return count


@dataclass(frozen=True)
class Snapshot:
    directory: Path
    manifest: dict
    descriptor: dict


class ReleaseCatalog:
    """Load immutable, approved versions before listening; published mode requires an offline key pin."""
    def __init__(self, path, trusted_key=None):
        self.path = Path(path).resolve(strict=True)
        spec = unique_json(read(self.path / 'catalog.json', 16000))
        if (not isinstance(spec, dict) or set(spec) != {'schema', 'latest', 'versions'}
                or type(spec['schema']) is not int or spec['schema'] != CONTRACT or not isinstance(spec['versions'], dict)
                or not 1 <= len(spec['versions']) <= MAX_SNAPSHOTS or spec['latest'] not in spec['versions']):
            raise ValueError('Invalid published catalog index.')
        if spec['versions'][spec['latest']] not in ('full', 'community'):
            raise ValueError('Latest snapshot must be a complete catalog, not the starter subset.')
        pinned = updates.key('public', trusted_key) if trusted_key is not None else None
        self.latest = spec['latest']
        self.versions = {}
        self.downloads = {}
        for version in sorted(spec['versions'], key=updates.version_key, reverse=True):
            folder = self.path / version
            if folder.is_symlink() or not folder.is_dir():
                raise ValueError('Unsafe version directory.')
            has_signature = (folder / VERSION_FILES['signature']).exists() or (folder / VERSION_FILES['key']).exists()
            if pinned is not None and not has_signature:
                raise ValueError('Published version lacks its required signature.')
            parts = {'archive', 'manifest', 'license'} | ({'signature', 'key'} if has_signature else set())
            file_entries = {}
            for part in sorted(parts):
                path = folder / VERSION_FILES[part]
                limit = {'archive': MAX_ARCHIVE, 'manifest': MAX_METADATA, 'signature': 64,
                         'key': 4096, 'license': 32_000}[part]
                digest, size = digest_file(path, limit)
                route = part_path(version, part)
                self.downloads[route] = (path, digest)
                file_entries[part] = {'path': route, 'bytes': size, 'sha256': digest}
            data = read(folder / VERSION_FILES['manifest'])
            manifest = snapshot_manifest(data)
            if manifest['version'] != version or has_signature != (manifest['schema'] == updates.SCHEMA):
                raise ValueError('Published version or signature status does not match manifest.')
            if has_signature:
                public = updates.key('public', folder / VERSION_FILES['key'])
                if pinned is not None and updates.publisher(public) != updates.publisher(pinned):
                    raise ValueError('Published version uses a different signing key.')
                _, signed_data = updates.verify_signature(folder / VERSION_FILES['manifest'],
                                                         folder / VERSION_FILES['signature'], pinned or public)
                if signed_data != data:
                    raise ValueError('Manifest changed after signature verification.')
            names = complete_inventory(manifest['files'])
            updates.check_files(folder, manifest['files'])
            payload = snapshot_verify.verify(folder / VERSION_FILES['archive'], manifest['bytes'])
            if payload['files'] != manifest['files']:
                raise ValueError('Download ZIP differs from verified persona directory.')
            entry = descriptor({'version': version, 'kind': spec['versions'][version], 'signed': has_signature,
                                'persona_count': len(names), 'story_count': count_stories(folder / 'personas', names),
                                'files': file_entries, 'payload_bytes': manifest['bytes']})
            self.versions[version] = Snapshot(folder, manifest, entry)
        if not self.versions:
            raise ValueError('No verified snapshot.')

    def select(self, version=''):
        if not version:
            version = self.latest
        try:
            return self.versions[version]
        except KeyError:
            raise ValueError('Unknown snapshot version.') from None
