from pathlib import Path
import hashlib,json,zipfile,zlib,io
BASE='1931dbd9bf8553627de74c9755ef145a28cec7b635077772a73ca10bf872ac61'
DELTA='cb98871f9660bb514b2bd784ca61a2929c761710bea2aad8d348b6c89754e2ae'
TARGET='204f08ccc89414e8a8d8e94e53d0a80594a59d5c1e065c54373a79e832e481a0'
VERSION='1.4.9.3';NAME='WEHAT_Studio_v'+VERSION+'.zip';MANIFEST='package_manifest.json'
def sha(b):return hashlib.sha256(b).hexdigest()
def build(base,patch):
    if sha(base)!=BASE or sha(patch)!=DELTA:raise ValueError('Baseline or patch hash mismatch')
    with zipfile.ZipFile(io.BytesIO(base)) as z:f={n:z.read(n) for n in z.namelist()}
    old=json.loads(f.pop(MANIFEST));assert old['version']=='1.4.9.2' and set(old['files'])==set(f)
    assert all(sha(f[n])==h for n,h in old['files'].items())
    for name,ops in json.loads(zlib.decompress(patch)).items():
        previous=f[name]
        f[name]=b''.join(previous[x[0]:x[1]] if isinstance(x,list) else x.encode('utf-8') for x in ops)
    assert set(f)==set(old['files'])
    for n,b in f.items():
        if n.endswith(('.py','.pyw')):compile(b,n,'exec')
    hashes={n:sha(f[n]) for n in sorted(f)}
    f[MANIFEST]=json.dumps({'version':VERSION,'files':hashes},indent=2).encode()
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as z:
        for n in sorted(hashes)+[MANIFEST]:
            info=zipfile.ZipInfo(n,(2026,12,6,14,30,0));info.create_system=3;info.external_attr=0o600<<16;z.writestr(info,f[n],compress_type=zipfile.ZIP_STORED)
    result=out.getvalue()
    if sha(result)!=TARGET:raise ValueError('Exact tested archive hash mismatch: '+sha(result))
    return result
if __name__=='__main__':
    root=Path(__file__).resolve().parent
    patch=b''.join((root/'delta'/f'{i:02d}.bin').read_bytes() for i in range(12))
    result=build(Path('baseline/WEHAT_Studio_v1.4.9.2.zip').read_bytes(),patch)
    dist=Path('dist');dist.mkdir(exist_ok=True)
    (dist/NAME).write_bytes(result);(dist/(NAME+'.sha256')).write_text(f'{TARGET}  {NAME}\n',encoding='ascii')
    print(TARGET,len(result))
