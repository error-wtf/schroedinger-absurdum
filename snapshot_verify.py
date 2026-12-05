"""Validate a local data-only ZIP; never extract or execute it. Hashes are not signatures."""
import argparse, hashlib, json, re, stat, zipfile
from contextlib import nullcontext
from pathlib import PurePosixPath
CAP={'bio.md': 10_000_000,'queries.md':1_000_000_000,'stories.md':200_000_000}

def verify(path, quota=2_000_000_000, staging=None):
    seen=set(); result={}; total=0
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        if len(infos)>10000:raise ValueError('too many entries')
        for i in infos:
            name=i.filename; parts=PurePosixPath(name).parts
            if i.is_dir(): continue
            if name in seen or name.casefold() in seen or len(parts)!=3 or parts[0]!='personas' or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',parts[1]) or parts[2] not in CAP or name!='/'.join(parts): raise ValueError('invalid member: '+name)
            if stat.S_IFMT(i.external_attr >> 16) not in (0, stat.S_IFREG) or i.flag_bits&1:raise ValueError('unsupported member')
            seen.add(name);seen.add(name.casefold());total+=i.file_size
            if i.file_size>CAP[parts[2]] or total>quota:raise ValueError('quota exceeded')
            h=hashlib.sha256(); size=0
            target = staging.joinpath(*parts) if staging is not None else None
            if target:
                target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(i) as f, (target.open('xb') if target else nullcontext()) as output:
                for block in iter(lambda:f.read(65536),b''):
                    size+=len(block)
                    if size>i.file_size:raise ValueError('size mismatch')
                    h.update(block)
                    if output:
                        output.write(block)
            if size!=i.file_size:raise ValueError('size mismatch')
            result[name]={'bytes':size,'sha256':h.hexdigest()}
    if not result:raise ValueError('empty snapshot')
    return {'files':result,'bytes':total,'signature_verified':False,'activated':False}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('archive');a=p.parse_args();print(json.dumps(verify(a.archive),indent=2))
