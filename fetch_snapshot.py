"""Explicit, resumable HTTPS download of a snapshot file for later verification."""
import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


def validate(url):
    address = urlsplit(url)
    if address.scheme != 'https' or not address.hostname or address.username or address.password or address.fragment:
        raise ValueError('Use an HTTPS URL without embedded credentials or fragments.')
    return url


class HTTPSRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, validate(newurl))


def download(url, output, quota):
    url = validate(url)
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
        with partial.open(mode) as file:
            state.write_text(json.dumps({'etag': etag, 'url': url}), encoding='utf-8')
            while block := response.read(65536):
                stored += len(block)
                if stored > quota:
                    raise ValueError('Download exceeded quota.')
                file.write(block)
        if size is not None and stored != size:
            raise ValueError('Incomplete download.')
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
