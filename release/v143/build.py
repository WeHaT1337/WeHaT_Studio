"""Reconstruct the exact locally tested 1.4.3 release from the public 1.4.2 archive."""
from pathlib import Path
import hashlib, json, zipfile, zlib, io

BASE_SHA = '8a1dc6b11df0f0866dfe4dd8e151431e6534fb9e6fd308c34000af71848743b8'
DELTA_SHA = '6aeea8a5effc4da9f0aad41381225ddd1d64612acc4b08a0cd180a8458c265a6'
TARGET_SHA = '0ca66e8e3f7c0c000e1bc2fd65c332e14a7ba5e3d6d58acd043aff084a0b2497'
NAME = 'WEHAT_Studio_v1.4.3.zip'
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
    if manifest['version'] != '1.4.3' or len(files) != 72 or set(files) != set(expected) | {MANIFEST}:
        raise ValueError('Manifest or version mismatch')
    for name, digest in expected.items():
        if sha(files[name]) != digest:
            raise ValueError('File mismatch: ' + name)
        if name.endswith(('.py', '.pyw')):
            compile(files[name], name, 'exec')
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, (2026, 12, 5, 21, 0, 0))
            info.create_system = 3
            info.external_attr = 0o600 << 16
            z.writestr(info, files[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    result = out.getvalue()
    if sha(result) != TARGET_SHA:
        raise ValueError(f'Exact archive hash mismatch: {sha(result)} (zlib {zlib.ZLIB_RUNTIME_VERSION}); refusing publication')
    return result

def main():
    root = Path(__file__).resolve().parent
    base = Path('baseline/WEHAT_Studio_v1.4.2.zip').read_bytes()
    patch = (root / 'delta.bin').read_bytes()
    result = build(base, patch)
    dist = Path('dist')
    dist.mkdir(exist_ok=True)
    (dist / NAME).write_bytes(result)
    (dist / (NAME + '.sha256')).write_text(f'{TARGET_SHA}  {NAME}\n', encoding='ascii')
    print(f'Exact tested release verified: {TARGET_SHA}; {len(result)} bytes')

if __name__ == '__main__':
    main()
