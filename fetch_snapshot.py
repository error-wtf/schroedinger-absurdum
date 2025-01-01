"""Explicit, resumable HTTPS download of a snapshot file for later verification."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from runtime_control import require_network_allowed


def validate(url):
    address = urlsplit(url)
    if address.scheme != 'https' or not address.hostname or address.username or address.password or address.fragment:
        raise ValueError('Use an HTTPS URL without embedded credentials or fragments.')
    return url


class HTTPSRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        require_network_allowed()
        return super().redirect_request(req, fp, code, msg, headers, validate(newurl))


def download(url, output, quota):
    url = validate(url)
    if type(quota) is not int or quota <= 0:
        raise ValueError('Positive download limit required.')
    if output.is_symlink():
        raise ValueError('Destination must not be a symbolic link.')
    require_network_allowed()
    lock_path = output.with_name(output.name + '.download.sqlite3')
    if lock_path.is_symlink():
        raise ValueError('Unsafe download lock path.')
    with closing(sqlite3.connect(lock_path, timeout=1)) as lock, lock:
        lock.execute('BEGIN IMMEDIATE')
        return locked_download(url, output, quota)


def locked_download(url, output, quota):
    if output.exists():
        raise FileExistsError(output.name)
    partial = output.with_name(output.name + '.part')
    state = output.with_name(output.name + '.part.json')
    if partial.is_symlink() or state.is_symlink():
        raise ValueError('Partial download paths must not be symbolic links.')
    previous = json.loads(state.read_text(encoding='utf-8')) if state.exists() else {}
    stored = partial.stat().st_size if partial.exists() else 0
    headers = {'Accept-Encoding': 'identity'}
    if stored and previous.get('url') == url and previous.get('etag', '').startswith('"'):
        headers.update({'Range': f'bytes={stored}-', 'If-Range': previous['etag']})
    require_network_allowed()
    with build_opener(HTTPSRedirect()).open(Request(url, headers=headers), timeout=30) as response:
        etag = response.headers.get('ETag', '')
        if response.status == 206:
            range_info = re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)', response.headers.get('Content-Range', ''))
            if not range_info or 'If-Range' not in headers or etag != previous['etag']:
                raise ValueError('Server returned an unverifiable partial response.')
            start, end, size = map(int, range_info.groups())
            if start != stored or end + 1 != size or size > quota:
                raise ValueError('Unexpected resumed range or file exceeds quota.')
            mode = 'ab'
        elif response.status == 200:
            stored = 0
            size = int(response.headers['Content-Length']) if response.headers.get('Content-Length') else None
            if size is not None and size > quota:
                raise ValueError('Download exceeds configured quota.')
            mode = 'wb'
        else:
            raise ValueError('Unexpected response status.')
        if response.headers.get('Content-Encoding', 'identity').lower() != 'identity':
            raise ValueError('Unexpected response content encoding.')
        with partial.open(mode) as file:
            atomic_state = state.with_suffix('.next')
            if atomic_state.is_symlink():
                raise ValueError('Unsafe state file.')
            atomic_state.write_text(json.dumps({'etag': etag, 'url': url}), encoding='utf-8')
            atomic_state.replace(state)
            while block := response.read(65536):
                stored += len(block)
                if stored > quota or (size is not None and stored > size):
                    raise ValueError('Download exceeded its announced size or quota.')
                file.write(block)
            file.flush()
            os.fsync(file.fileno())
        if size is not None and stored != size:
            raise ValueError('Incomplete download.')
    require_network_allowed()
    partial.replace(output)
    state.unlink()
    return stored


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('url')
    parser.add_argument('output', type=Path)
    parser.add_argument('--quota', type=int, default=2_000_000_000)
    args = parser.parse_args()
    print(json.dumps({'downloaded_bytes': download(args.url, args.output, args.quota), 'activated': False}))
