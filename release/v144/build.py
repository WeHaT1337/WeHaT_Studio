"""Reconstruct the exact tested 1.4.4 package from the published 1.4.3 archive."""
from pathlib import Path
import hashlib, json, zipfile, zlib, io

BASE_SHA = '0ca66e8e3f7c0c000e1bc2fd65c332e14a7ba5e3d6d58acd043aff084a0b2497'
DELTA_SHA = '81e70b4b8a9114059ebe853f36eaca05550d3e9c2fb452caf49cc5d9138389cf'
TARGET_SHA = 'aef60c92790f4f9ea24a40884cf3e32c8cc3aab369ac089a96a4d3ee8712a91b'
NAME = 'WEHAT_Studio_v1.4.4.zip'
MANIFEST = 'package_manifest.json'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def build(base, patch):
    if sha(base) != BASE_SHA or sha(patch) != DELTA_SHA:
        raise ValueError('Baseline or patch hash mismatch')
    with zipfile.ZipFile(io.BytesIO(base)) as z:
        files = {name: z.read(name) for name in z.namelist()}
    for name, ops in json.loads(zlib.decompress(patch)).items():
        previous = files.get(name, b'')
        files[name] = b''.join(previous[part[0]:part[1]] if isinstance(part, list) else part.encode('utf-8') for part in ops)
    manifest = json.loads(files[MANIFEST])
    expected = manifest['files']
    if manifest['version'] != '1.4.4' or len(files) != 73 or set(files) != set(expected) | {MANIFEST}:
        raise ValueError('Manifest or version mismatch')
    for name, digest in expected.items():
        if sha(files[name]) != digest:
            raise ValueError('File mismatch: ' + name)
        if name.endswith(('.py', '.pyw')):
            compile(files[name], name, 'exec')
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in sorted(expected) + [MANIFEST]:
            info = zipfile.ZipInfo(name, (2026, 12, 5, 21, 45, 0))
            info.create_system = 3
            info.external_attr = 0o600 << 16
            z.writestr(info, files[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    result = out.getvalue()
    if sha(result) != TARGET_SHA:
        raise ValueError(f'Exact archive hash mismatch: {sha(result)} (zlib {zlib.ZLIB_RUNTIME_VERSION})')
    return result

def main():
    root = Path(__file__).resolve().parent
    base = Path('baseline/WEHAT_Studio_v1.4.3.zip').read_bytes()
    patch = b''.join((root / 'delta' / f'{i:02d}.bin').read_bytes() for i in range(12))
    result = build(base, patch)
    dist = Path('dist')
    dist.mkdir(exist_ok=True)
    (dist / NAME).write_bytes(result)
    (dist / (NAME + '.sha256')).write_text(f'{TARGET_SHA}  {NAME}\n', encoding='ascii')
    print(f'Exact tested release verified: {TARGET_SHA}; {len(result)} bytes')

if __name__ == '__main__':
    main()
