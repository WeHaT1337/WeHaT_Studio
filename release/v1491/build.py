"""Reconstruct the exact tested 1.4.9.1 package from 1.4.9."""
from pathlib import Path
import hashlib,json,zipfile,zlib,io
BASE='bbfe36e295363057ee953b2effdaff7a81e42ff8f8bfe5a5e56e9e96dab2f18f'
DELTA='0f1ace0b2f8020f92499834d915b3ba233f4cbd90513f0b87a393814dd094839'
TARGET='4bbfd575dadca56635bb3f78e6a8f5d93b63b9f420ada574503ca3499e4f9dc2'
VERSION='1.4.9.1';NAME='WEHAT_Studio_v'+VERSION+'.zip';MANIFEST='package_manifest.json'
def sha(b):return hashlib.sha256(b).hexdigest()
def build(base,patch):
    if sha(base)!=BASE or sha(patch)!=DELTA:raise ValueError('Baseline or patch hash mismatch')
    with zipfile.ZipFile(io.BytesIO(base)) as z:f={n:z.read(n) for n in z.namelist()}
    old=json.loads(f.pop(MANIFEST));assert old['version']=='1.4.9' and set(old['files'])==set(f)
    assert all(sha(f[n])==h for n,h in old['files'].items())
    for name,ops in json.loads(zlib.decompress(patch)).items():
        previous=f.get(name,b'')
        f[name]=b''.join(previous[x[0]:x[1]] if isinstance(x,list) else x.encode('utf-8') for x in ops)
    assert set(f)==set(old['files'])|{'hud_exclusion.py'}
    for n,b in f.items():
        if n.endswith(('.py','.pyw')):compile(b,n,'exec')
    hashes={n:sha(f[n]) for n in sorted(f)}
    f[MANIFEST]=json.dumps({'version':VERSION,'files':hashes},indent=2).encode()
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as z:
        for n in sorted(hashes)+[MANIFEST]:
            info=zipfile.ZipInfo(n,(2026,12,6,13,0,0));info.create_system=3;info.external_attr=0o600<<16;z.writestr(info,f[n],compress_type=zipfile.ZIP_STORED)
    result=out.getvalue()
    if sha(result)!=TARGET:raise ValueError('Exact tested archive hash mismatch: '+sha(result))
    return result
if __name__=='__main__':
    root=Path(__file__).resolve().parent
    patch=b''.join((root/'delta'/f'{i:02d}.bin').read_bytes() for i in range(8))
    result=build(Path('baseline/WEHAT_Studio_v1.4.9.zip').read_bytes(),patch)
    dist=Path('dist');dist.mkdir(exist_ok=True)
    (dist/NAME).write_bytes(result);(dist/(NAME+'.sha256')).write_text(f'{TARGET}  {NAME}\n',encoding='ascii')
    print(TARGET,len(result))
