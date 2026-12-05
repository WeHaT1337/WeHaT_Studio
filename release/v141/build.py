"""Reconstruct the exact locally tested 1.4.1 release from the public 1.4.0.1 archive."""
from pathlib import Path
import hashlib, json, zipfile, zlib, io

BASE_SHA = '0e5eb15b64e26de691c969d8a219423a31f870aeee537c45918b0286cdb72947'
DELTA_SHA = 'dd9b9bd44b16565412d578142ec5348eab853bea6e54cf271b9c1641dee91a5b'
TARGET_SHA = '9737250b64e41bebb0061c34f5d70492fd1f839c032d9d586620f98ecee5ddcf'
NAME = 'WEHAT_Studio_v1.4.1.zip'
MANIFEST = 'package_manifest.json'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def build(base, patch):
    if sha(base) != BASE_SHA or sha(patch) != DELTA_SHA:
        raise ValueError('Baseline or release delta does not match the reviewed bytes')
    with zipfile.ZipFile(io.BytesIO(base)) as z:
        files = {name: z.read(name) for name in z.namelist()}
    for name, ops in json.loads(zlib.decompress(patch)).items():
        previous = files.get(name, b'')
        files[name] = b''.join(previous[part[0]:part[1]] if isinstance(part, list) else part.encode('utf-8') for part in ops)
    manifest = json.loads(files[MANIFEST])
    expected = manifest['files']
    if manifest['version'] != '1.4.1' or len(files) != 69 or set(files) != set(expected) | {MANIFEST}:
        raise ValueError('Manifest or version mismatch')
    for name, digest in expected.items():
        if sha(files[name]) != digest:
            raise ValueError('File mismatch: ' + name)
        if name.endswith(('.py', '.pyw')):
            compile(files[name], name, 'exec')
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in sorted(expected) + [MANIFEST]:
            info = zipfile.ZipInfo(name, (2026, 12, 5, 16, 42, 12))
            info.create_system = 3
            info.external_attr = 0o600 << 16
            z.writestr(info, files[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    result = out.getvalue()
    if sha(result) != TARGET_SHA:
        raise ValueError(f'Exact archive hash mismatch: {sha(result)} (zlib {zlib.ZLIB_RUNTIME_VERSION}); refusing publication')
    return result

def main():
    root = Path(__file__).resolve().parent
    base = Path('baseline/WEHAT_Studio_v1.4.0.1.zip').read_bytes()
    patch = b''.join((root / 'delta' / f'{i:02d}.bin').read_bytes() for i in range(14))
    result = build(base, patch)
    dist = Path('dist')
    dist.mkdir(exist_ok=True)
    (dist / NAME).write_bytes(result)
    (dist / (NAME + '.sha256')).write_text(f'{TARGET_SHA}  {NAME}\n', encoding='ascii')
    print(f'Exact tested release verified: {TARGET_SHA}; {len(result)} bytes')

if __name__ == '__main__':
    main()
