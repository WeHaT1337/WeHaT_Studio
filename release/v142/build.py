"""Reconstruct the exact locally tested 1.4.2 release from the public 1.4.1 archive."""
from pathlib import Path
import hashlib, json, zipfile, zlib, io

BASE_SHA = '9737250b64e41bebb0061c34f5d70492fd1f839c032d9d586620f98ecee5ddcf'
DELTA_SHA = '1105a019ad8fbb3bf458b63f13c97e0a3d8fc3216bdc9a32f136cd763fdd16a8'
TARGET_SHA = '8a1dc6b11df0f0866dfe4dd8e151431e6534fb9e6fd308c34000af71848743b8'
NAME = 'WEHAT_Studio_v1.4.2.zip'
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
    if manifest['version'] != '1.4.2' or len(files) != 71 or set(files) != set(expected) | {MANIFEST}:
        raise ValueError('Manifest or version mismatch')
    for name, digest in expected.items():
        if sha(files[name]) != digest:
            raise ValueError('File mismatch: ' + name)
        if name.endswith(('.py', '.pyw')):
            compile(files[name], name, 'exec')
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in sorted(expected) + [MANIFEST]:
            info = zipfile.ZipInfo(name, (2026, 12, 5, 17, 50, 0))
            info.create_system = 3
            info.external_attr = 0o600 << 16
            z.writestr(info, files[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    result = out.getvalue()
    if sha(result) != TARGET_SHA:
        raise ValueError(f'Exact archive hash mismatch: {sha(result)} (zlib {zlib.ZLIB_RUNTIME_VERSION}); refusing publication')
    return result

def main():
    root = Path(__file__).resolve().parent
    base = Path('baseline/WEHAT_Studio_v1.4.1.zip').read_bytes()
    patch = b''.join((root / 'delta' / f'{i:02d}.bin').read_bytes() for i in range(24))
    result = build(base, patch)
    dist = Path('dist')
    dist.mkdir(exist_ok=True)
    (dist / NAME).write_bytes(result)
    (dist / (NAME + '.sha256')).write_text(f'{TARGET_SHA}  {NAME}\n', encoding='ascii')
    print(f'Exact tested release verified: {TARGET_SHA}; {len(result)} bytes')

if __name__ == '__main__':
    main()
