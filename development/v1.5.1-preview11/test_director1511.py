"""Director model choice: registry, switching, safety and the picker window."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import director1511
import model_runtime150


def fake_env(root, name, vision="vision"):
    env = root / name
    (env / "models" / vision).mkdir(parents=True)
    (env / "models" / "speech").mkdir(parents=True, exist_ok=True)
    (env / "pyvenv.cfg").write_text("home = x\n", encoding="utf-8")
    py = model_runtime150.python_for(env)
    py.parent.mkdir(parents=True, exist_ok=True)
    py.write_text("", encoding="utf-8")
    (env / "models" / vision / "config.json").write_text("{}", encoding="utf-8")
    (env / "models" / vision / "model.safetensors").write_bytes(b"0")
    (env / "models" / "speech" / "model.bin").write_bytes(b"0")
    return env


class DirectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "creator-ai"
        self.root.mkdir()
        patches = [patch.object(model_runtime150, "ROOT", self.root),
                   patch.object(model_runtime150, "MARKER", self.root / "runtime.json")]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.base = fake_env(self.root, "creator-base")
        (self.root / "runtime.json").write_text(json.dumps({"environment": "creator-base", "device": "cuda"}), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_default_is_current_model(self):
        cfg = model_runtime150.configured()
        self.assertEqual(cfg["director"], "qwen3-vl-2b")
        self.assertTrue(cfg["vision"].endswith(str(Path("models") / "vision")))

    def test_switch_to_installed_models(self):
        four = self.base / "models" / "vision-qwen3-vl-4b"
        four.mkdir()
        (four / "config.json").write_text("{}", encoding="utf-8")
        (four / "model.safetensors").write_bytes(b"0")
        q35 = fake_env(self.root, "creator-q35-abc")
        director1511._save({"installed": {
            "qwen3-vl-4b": {"python": str(model_runtime150.python_for(self.base)), "vision": str(four)},
            "qwen3.5-4b": {"python": str(model_runtime150.python_for(q35)), "vision": str(q35 / "models" / "vision")}}})
        self.assertEqual(set(director1511.installed()), {"qwen3-vl-2b", "qwen3-vl-4b", "qwen3.5-4b"})
        director1511.set_active("qwen3.5-4b")
        cfg = model_runtime150.configured()
        self.assertEqual(cfg["director"], "qwen3.5-4b")
        self.assertEqual(Path(cfg["python"]).resolve(), model_runtime150.python_for(q35).resolve())
        # Speech stays installed where it was (compare resolved paths: Windows short names).
        self.assertTrue(Path(cfg["speech"]).resolve().is_relative_to(self.base.resolve()))
        # Installed model: setup only activates, no download or runtime change.
        with patch.object(director1511, "_save", wraps=director1511._save):
            out = director1511.setup("qwen3-vl-4b", "cuda", lambda: False)
        self.assertEqual(out["director"], "qwen3-vl-4b")
        self.assertEqual(Path(out["vision"]).resolve(), four.resolve())

    def test_rejects_paths_outside_studio_and_unknown_models(self):
        outside = fake_env(Path(self.tmp.name), "elsewhere")
        director1511._save({"installed": {"qwen3-vl-4b": {"python": str(model_runtime150.python_for(outside)),
                                                          "vision": str(outside / "models" / "vision")}},
                            "active": "qwen3-vl-4b"})
        self.assertNotIn("qwen3-vl-4b", director1511.installed())
        self.assertEqual(model_runtime150.configured()["director"], "qwen3-vl-2b")
        with self.assertRaises(ValueError):
            director1511.set_active("qwen4-35b")
        with self.assertRaises(ValueError):
            director1511.set_active("qwen3.5-4b")  # not installed

    def test_every_model_is_pinned(self):
        for key, spec in director1511.MODELS.items():
            self.assertRegex(spec["revision"], r"^[0-9a-f]{40}$", key)
            self.assertIn(spec["family"], ("qwen3vl", "qwen35"))

    @unittest.skipIf(sys.platform != "win32" and not __import__("os").environ.get("DISPLAY"), "needs a display")
    def test_picker_window(self):
        import tkinter as tk
        from tkinter import ttk
        root = tk.Tk()
        root.withdraw()

        def press():
            top = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)][0]
            radios, buttons = [], []

            def walk(w):
                for c in w.winfo_children():
                    (radios if isinstance(c, ttk.Radiobutton) else buttons if isinstance(c, ttk.Button) else []).append(c)
                    walk(c)
            walk(top)
            self.assertEqual(len(radios), 3)
            radios[1].invoke()
            next(b for b in buttons if b.cget("text") == "Continue").invoke()
        root.after(300, press)
        self.assertEqual(director1511.choose(root, "cuda"), "qwen3-vl-4b")
        root.destroy()


if __name__ == "__main__":
    unittest.main()
