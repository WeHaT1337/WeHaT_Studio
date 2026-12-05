"""Reconstruct the exact tested 1.4.6 package from 1.4.5.1."""
from pathlib import Path
import hashlib,json,zipfile,zlib,io
BASE='564c2524689df6a5db6e0a57a948668fbd7c3c6b3ddbf415ed1be6ba6ded327c'
DELTA='559cce29ad59752436bc6e82232586b7e822d4d5fefebf46688e91b26d61ca11'
TARGET='0c54e2ed0116a1eda4f80d0e699d5a9c7796486cf0ff07857ac60b8458302264'
VERSION='1.4.6';NAME='WEHAT_Studio_v'+VERSION+'.zip';MANIFEST='package_manifest.json'
def sha(b):return hashlib.sha256(b).hexdigest()
def build(base,patch):
    if sha(base)!=BASE or sha(patch)!=DELTA:raise ValueError('Baseline or patch hash mismatch')
    with zipfile.ZipFile(io.BytesIO(base)) as z:f={n:z.read(n) for n in z.namelist()}
    old=json.loads(f.pop(MANIFEST));assert old['version']=='1.4.5.1' and set(old['files'])==set(f)
    assert all(sha(f[n])==h for n,h in old['files'].items())
    for name,ops in json.loads(zlib.decompress(patch)).items():
        previous=f.get(name,b'')
        f[name]=b''.join(previous[x[0]:x[1]] if isinstance(x,list) else x.encode('utf-8') for x in ops)
    assert set(f)==set(old['files'])|{'editing146.py'}
    for n,b in f.items():
        if n.endswith(('.py','.pyw')):compile(b,n,'exec')
    hashes={n:sha(f[n]) for n in sorted(f)}
    f[MANIFEST]=json.dumps({'version':VERSION,'files':hashes},indent=2).encode()
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as z:
        for n in sorted(hashes)+[MANIFEST]:
            info=zipfile.ZipInfo(n,(2026,12,6,0,20,0));info.create_system=3;info.external_attr=0o600<<16
            z.writestr(info,f[n],compress_type=zipfile.ZIP_STORED)
    result=out.getvalue()
    if sha(result)!=TARGET:raise ValueError('Exact tested archive hash mismatch: '+sha(result))
    return result
if __name__=='__main__':
    root=Path(__file__).resolve().parent
    patch=b''.join((root/'delta'/f'{i:02d}.bin').read_bytes() for i in range(8))
    result=build(Path('baseline/WEHAT_Studio_v1.4.5.1.zip').read_bytes(),patch)
    dist=Path('dist');dist.mkdir(exist_ok=True)
    (dist/NAME).write_bytes(result);(dist/(NAME+'.sha256')).write_text(f'{TARGET}  {NAME}\n',encoding='ascii')
    print(TARGET,len(result))
