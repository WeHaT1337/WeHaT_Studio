"""Build the updater compatibility test package from the known 1.2.3 release."""
import hashlib
import json
from pathlib import Path
import zipfile
import sys

BASE = '1.2.3'
VERSION = '1.2.4'
BASE_SHA = '97b3b9a546588ba069f8f0ded6f5e446d7d9695422972f1181a71d0c199f3e80'
NOTES = '1.2.4 — Live updater verification\n- Clarify the error when GitHub has no accessible stable release.\n- Establish automated GitHub release packaging.\n- Editing engine, projects and appearance settings unchanged.\n\n'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def build(source, out):
    source, out = Path(source), Path(out)
    raw = source.read_bytes()
    if sha(raw) != BASE_SHA:
        raise ValueError('Base ZIP does not match the reviewed 1.2.3 package')
    checksum = source.with_name(source.name + '.sha256').read_text(encoding='ascii').split()[0]
    if checksum.lower() != BASE_SHA:
        raise ValueError('Base release checksum does not match')
    with zipfile.ZipFile(source) as z:
        manifest = json.loads(z.read('package_manifest.json'))
        files = manifest['files']
        assert manifest['version'] == BASE
        assert set(z.namelist()) == set(files) | {'package_manifest.json'}
        data = {n: z.read(n) for n in files}
        assert all(sha(data[n]) == h for n,h in files.items())
    old = data['updater.py'].decode('utf-8')
    assert old.count("VERSION = '1.2.3'") == 1
    old = old.replace("VERSION = '1.2.3'", "VERSION = '1.2.4'")
    before = 'return None  # No published stable release (or repository unavailable).'
    assert old.count(before) == 1
    old = old.replace(before, "raise RuntimeError('No accessible stable GitHub release found. Check the repository Releases page and your internet connection.') from exc")
    data['updater.py'] = old.encode('utf-8')
    data['START_HERE.txt'] = data['START_HERE.txt'].decode('utf-8').replace('WEHAT STUDIO 1.2.3', 'WEHAT STUDIO 1.2.4', 1).encode('utf-8')
    data['CHANGELOG.txt'] = NOTES.encode('utf-8') + data['CHANGELOG.txt']
    for name, content in data.items():
        if name.endswith(('.py','.pyw')):
            compile(content, name, 'exec')
    manifest = {'version': VERSION, 'files': {n:sha(content) for n,content in sorted(data.items())}}
    data['package_manifest.json'] = json.dumps(manifest, indent=2).encode('utf-8')
    out.mkdir(parents=True, exist_ok=True)
    package = out / f'WEHAT_Studio_v{VERSION}.zip'
    with zipfile.ZipFile(package, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, content in sorted(data.items()):
            info = zipfile.ZipInfo(name, (2026, 12, 4, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, content, compresslevel=9)
    checksum = sha(package.read_bytes())
    package.with_name(package.name + '.sha256').write_text(f'{checksum}  {package.name}\n', encoding='ascii')
    print(package, checksum)

if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2])
