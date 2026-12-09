"""Assemble the Preview 11 ZIP from the exact published Preview 10 release asset."""
import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE_SHA256 = "b4b87d862a77cc54f854c863b7f4e4cc29ad0039a5c9fc20ae367dd1711c9645"
BASE_VERSION = "1.5.1-preview.10"
VERSION = "1.5.1-preview.11"
MANIFEST = "package_manifest.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build(baseline, stage, dist):
    if digest(baseline.read_bytes()) != BASE_SHA256:
        raise ValueError("Expected the verified published Preview 10 ZIP")
    if stage.exists() and any(stage.iterdir()):
        raise ValueError("Use an empty staging directory")
    with zipfile.ZipFile(baseline) as archive:
        manifest = json.loads(archive.read(MANIFEST))
        files = manifest["files"]
        if manifest["version"] != BASE_VERSION or sorted(archive.namelist()) != sorted([*files, MANIFEST]):
            raise ValueError("Baseline package manifest and archive disagree")
        for name, expected in files.items():
            data = archive.read(name)
            if digest(data) != expected:
                raise ValueError(f"Baseline integrity check failed for {name}")
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    sys.path.insert(0, str(ROOT / "development" / "v1.5.1-preview11"))
    import integrate
    integrate.apply(stage)
    changelog = stage / "CHANGELOG.txt"
    notes = Path(__file__).with_name("NOTES.md").read_text(encoding="utf-8")
    changelog.write_text(f"{VERSION} — Locked On\n\n{notes}\n\n"
                         + changelog.read_text(encoding="utf-8"), encoding="utf-8")
    payload = {name: (stage / name).read_bytes() for name in sorted(set(files) | set(integrate.MODULES))}
    payload[MANIFEST] = json.dumps(
        {"version": VERSION, "files": {name: digest(data) for name, data in payload.items()}},
        indent=2,
    ).encode()
    (stage / MANIFEST).write_bytes(payload[MANIFEST])
    dist.mkdir(parents=True, exist_ok=True)
    name = f"WEHAT_Studio_v{VERSION}.zip"
    target = dist / name
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_STORED) as archive:
        for member, data in sorted(payload.items()):
            info = zipfile.ZipInfo(member, (2026, 12, 13, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o600 << 16
            archive.writestr(info, data)
    sha = digest(target.read_bytes())
    (dist / (name + ".sha256")).write_text(f"{sha}  {name}\n", encoding="ascii")
    print(VERSION, sha)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "stage", "dist"):
        parser.add_argument(name, type=Path)
    build(**vars(parser.parse_args()))
