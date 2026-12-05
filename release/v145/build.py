"""Rebuild the exact locally tested 1.4.5 archive from the public 1.4.4.1 release."""
from pathlib import Path
import hashlib,json,zipfile,zlib,io
BASE='3686c46071058b8c8392a8db0528376b0f85a028cfc08140475b9ec26d4ce76f'
DELTA='4dd8801cf7fb312145d8879b30b1c7d6afc255d6d13a42a6814f88cee0a59d3f'
TARGET='fbd1c97b69bb5dbf703d2f091f687da610475d9d221bbbfe25e126a71adabbd5'
NAME='WEHAT_Studio_v1.4.5.zip';MANIFEST='package_manifest.json'
def sha(data):return hashlib.sha256(data).hexdigest()
def build(base,patch):
    if sha(base)!=BASE or sha(patch)!=DELTA:raise ValueError('Baseline or patch hash mismatch')
    with zipfile.ZipFile(io.BytesIO(base)) as z:files={n:z.read(n) for n in z.namelist()}
    old=json.loads(files.pop(MANIFEST));assert old['version']=='1.4.4.1' and set(old['files'])==set(files)
    assert all(sha(files[n])==h for n,h in old['files'].items())
    for name,ops in json.loads(zlib.decompress(patch)).items():
        previous=files.get(name,b'');files[name]=b''.join(previous[x[0]:x[1]] if isinstance(x,list) else x.encode('utf-8') for x in ops)
    assert len(files)==75 and set(files)==set(old['files'])|{'storage145.py','preview_cache145.py','timeline145.py'}
    for n,b in files.items():
        if n.endswith(('.py','.pyw')):compile(b,n,'exec')
    hashes={n:sha(files[n]) for n in sorted(files)}
    files[MANIFEST]=json.dumps({'version':'1.4.5','files':hashes},indent=2).encode()
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as z:
        for name in sorted(hashes)+[MANIFEST]:
            info=zipfile.ZipInfo(name,(2026,12,5,23,10,0));info.create_system=3;info.external_attr=0o600<<16;z.writestr(info,files[name],compress_type=zipfile.ZIP_STORED)
    result=out.getvalue()
    if sha(result)!=TARGET:raise ValueError('Exact tested archive hash mismatch: '+sha(result))
    return result
if __name__=='__main__':
    root=Path(__file__).resolve().parent
    base=Path('baseline/WEHAT_Studio_v1.4.4.1.zip').read_bytes()
    patch=b''.join((root/'delta'/f'{i:02d}.bin').read_bytes() for i in range(19))
    result=build(base,patch);dist=Path('dist');dist.mkdir(exist_ok=True)
    (dist/NAME).write_bytes(result);(dist/(NAME+'.sha256')).write_text(f'{TARGET}  {NAME}\n',encoding='ascii')
    print('Exact tested archive:',TARGET,len(result))
