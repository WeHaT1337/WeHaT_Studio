"""Exercise the published preview -> development -> stable updater path."""
import hashlib
import importlib.util
import json
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import patch


def load(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify(root, version):
    manifest = json.loads((root / "package_manifest.json").read_text(encoding="utf-8"))
    assert manifest["version"] == version
    assert all(hashlib.sha256((root / name).read_bytes()).hexdigest() == sha
               for name, sha in manifest["files"].items())


def entry(version, preview):
    name = f"WEHAT_Studio_v{version}.zip"
    prefix = f"https://github.com/WeHaT1337/WeHaT_Studio/releases/download/v{version}/"
    return {"tag_name": "v" + version, "prerelease": preview, "draft": False,
            "assets": [{"name": file, "browser_download_url": prefix + file}
                       for file in (name, name + ".sha256")]}


def run(published, stable, development):
    preview_version = "1.5.1-preview.7"
    stable_version = "1.5.0.4"
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        app = work / "app"
        with zipfile.ZipFile(published) as archive:
            archive.extractall(app)
        verify(app, "1.5.1-preview.3")
        project, settings = app / "user-project.json", work / "user-settings.json"
        project.write_text('{"keep":"project"}', encoding="utf-8")
        settings.write_text('{"keep":"settings"}', encoding="utf-8")
        before = load(app / "updater.py", "published_updater")

        def fetch(url, *args):
            fake = entry(stable_version, False) if url.endswith("/latest") else [entry(preview_version, True)]
            return json.dumps(fake).encode()

        with patch.object(before, "fetch", fetch):
            assert before.check_release()["version"] == preview_version
        staged = before.extract_verified(development, work / "preview", preview_version)
        before.install_files(app, staged, preview_version, work / "backup")
        verify(app, preview_version)
        # Some files retain the same source length and the test updates within
        # one second. Remove only the test import's Python cache before reload.
        Path(importlib.util.cache_from_source(str(app / "updater.py"))).unlink(missing_ok=True)
        after = load(app / "updater.py", "development_updater")
        assert after.VERSION == preview_version
        with patch.object(after, "fetch", fetch):
            assert after.check_release() is None
            assert after.check_release(True)["version"] == stable_version
        staged = after.extract_verified(stable, work / "stable", stable_version)
        applied = after.install_files(app, staged, stable_version, work / "return", True)
        verify(app, stable_version)
        assert not (app / "editor157.py").exists()
        assert project.read_text(encoding="utf-8") == '{"keep":"project"}'
        assert settings.read_text(encoding="utf-8") == '{"keep":"settings"}'
        after.rollback(app, work / "return", applied)
        verify(app, preview_version)
        print("Published Preview 3 update, stable return, and rollback passed")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
