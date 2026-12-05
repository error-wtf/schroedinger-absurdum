"""Fetch only the pinned upstream AppImage build tool and x86_64 runtime."""
import hashlib
from pathlib import Path
import tempfile
from urllib.request import urlopen

MAX_TOOL_BYTES = 20_000_000
TOOLS = (
    ('appimagetool-x86_64.AppImage', 'https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage',
     'e8c1169c4af66c3184d7ee110713d4be04befe671fa358e2c1591ee840553b03'),
    ('runtime-x86_64', 'https://github.com/AppImage/type2-runtime/releases/download/continuous/runtime-x86_64',
     '617aa77314d57c8b8e4fae9c3f0b35af7b30d5529cb69e98f64f92510ed98a46'),
)


def ensure_tools(directory):
    directory.mkdir(parents=True, exist_ok=True)
    result = []
    for name, url, expected in TOOLS:
        dest = directory / name
        if dest.is_symlink():
            raise ValueError('Refusing linked AppImage toolchain file.')
        if not dest.exists():
            with tempfile.TemporaryDirectory(dir=directory) as tmp:
                staged = Path(tmp) / name
                with urlopen(url, timeout=30) as f, staged.open('xb') as out:
                    body = f.read(MAX_TOOL_BYTES + 1)
                    if len(body) > MAX_TOOL_BYTES or hashlib.sha256(body).hexdigest() != expected:
                        raise ValueError('AppImage toolchain download hash mismatch.')
                    out.write(body)
                staged.replace(dest)
        if dest.stat().st_size > MAX_TOOL_BYTES or hashlib.sha256(dest.read_bytes()).hexdigest() != expected:
            raise ValueError('Cached AppImage toolchain hash mismatch.')
        dest.chmod(0o755)
        result.append(dest)
    return result
