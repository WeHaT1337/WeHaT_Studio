"""Published Preview 9 -> Preview 10 -> explicit stable return -> rollback.

Uses each version's own updater.py, as the installed app would:
- Preview 7 finds Preview 8 as a newer prerelease and installs it.
- Preview 8 is never the latest (stable) release. Installed stable 1.5.0.4 sees
  it only as an opt-in "experimental pre-release" offer, as with Previews 1-7;
  stable's own updater has no separate preview channel.
- User projects and settings are untouched.
- From Preview 8 the explicit return to stable works and can be rolled back.
"""
import hashlib
import importlib.util
import json
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import patch

PREVIEW7, PREVIEW8, STABLE = "1.5.1-preview.9", "1.5.1-preview.10", "1.5.0.4"


def load(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify(root, version):
    manifest = json.loads((root / "package_manifest.json").read_text(encoding="utf-8"))
    assert manifest["version"] == version, (manifest["version"], version)
    for name, sha in manifest["files"].items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == sha, name


def entry(version, preview):
    name = f"WEHAT_Studio_v{version}.zip"
    prefix = f"https://github.com/WeHaT1337/WeHaT_Studio/releases/download/v{version}/"
    return {"tag_name": "v" + version, "prerelease": preview, "draft": False, "body": "notes",
            "assets": [{"name": file, "browser_download_url": prefix + file} for file in (name, name + ".sha256")]}


def fetch(url, *args):
    if url.endswith("/latest"):
        return json.dumps(entry(STABLE, False)).encode()
    return json.dumps([entry(PREVIEW8, True), entry(PREVIEW7, True), entry(STABLE, False)]).encode()


def fresh_cache(app):
    # Same-size files rewritten within one second can reuse stale bytecode.
    for p in app.glob("__pycache__/*.pyc"):
        p.unlink()


def run(published7, stable, preview8):
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        # Stable never treats the preview as a stable update.
        stable_app = work / "stable-app"
        with zipfile.ZipFile(stable) as archive:
            archive.extractall(stable_app)
        verify(stable_app, STABLE)
        stable_updater = load(stable_app / "updater.py", "stable_updater")
        with patch.object(stable_updater, "fetch", fetch):
            seen = stable_updater.check_release()
        assert seen is None or (seen["prerelease"] is True and seen["version"] == PREVIEW8), seen
        assert json.loads(fetch("https://api.github.com/repos/x/releases/latest"))["tag_name"] == "v" + STABLE

        app = work / "app"
        with zipfile.ZipFile(published7) as archive:
            archive.extractall(app)
        verify(app, PREVIEW7)
        project, settings = app / "user-project.json", work / "user-settings.json"
        project.write_text('{"keep":"project"}', encoding="utf-8")
        settings.write_text('{"keep":"settings"}', encoding="utf-8")
        before = load(app / "updater.py", "preview7_updater")
        with patch.object(before, "fetch", fetch):
            offered = before.check_release()
        assert offered["version"] == PREVIEW8 and offered["prerelease"], offered
        assert offered["url"].endswith(f"/v{PREVIEW8}/WEHAT_Studio_v{PREVIEW8}.zip")
        staged = before.extract_verified(preview8, work / "stage8", PREVIEW8)
        applied = before.install_files(app, staged, PREVIEW8, work / "backup7")
        verify(app, PREVIEW8)
        assert 'c.get("reason","")' in (app / "creator150.py").read_text(encoding="utf-8")
        assert project.read_text(encoding="utf-8") == '{"keep":"project"}'
        assert settings.read_text(encoding="utf-8") == '{"keep":"settings"}'

        # Rolling back the Preview 8 install restores Preview 7 exactly.
        before.rollback(app, work / "backup7", applied)
        verify(app, PREVIEW7)
        assert 'c.get("reason","")' not in (app / "creator150.py").read_text(encoding="utf-8")
        applied = before.install_files(app, before.extract_verified(preview8, work / "stage8b", PREVIEW8),
                                       PREVIEW8, work / "backup7b")
        verify(app, PREVIEW8)

        fresh_cache(app)
        after = load(app / "updater.py", "preview8_updater")
        assert after.VERSION == PREVIEW8
        with patch.object(after, "fetch", fetch):
            assert after.check_release() is None
            assert after.check_release(True)["version"] == STABLE
        # A tampered package is refused before anything is written.
        bad = work / "tampered.zip"
        with zipfile.ZipFile(preview8) as src, zipfile.ZipFile(bad, "w") as dst:
            for item in src.infolist():
                data = src.read(item.filename)
                dst.writestr(item, data + b"#" if item.filename == "creator150.py" else data)
        try:
            after.extract_verified(bad, work / "stage-bad", PREVIEW8)
            raise AssertionError("Tampered package accepted")
        except ValueError:
            pass

        staged = after.extract_verified(stable, work / "stable", STABLE)
        applied = after.install_files(app, staged, STABLE, work / "return", True)
        verify(app, STABLE)
        assert not (app / "editor158.py").exists() and not (app / "editor157.py").exists()
        assert project.read_text(encoding="utf-8") == '{"keep":"project"}'
        after.rollback(app, work / "return", applied)
        verify(app, PREVIEW8)
        print("Preview 9 -> 10 update, rollback, prerelease-only offer to stable, tamper refusal, stable return and rollback passed")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
