"""Drive the real Creator window: Analyze recordings in Brainrot when the model
declines everything. The fallback Short must appear in the results list with
no "Interface error". Usage: python test_gui1510.py APP_DIR"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

os.environ["WEHAT_UPDATE_TEST"] = "1"
with tempfile.TemporaryDirectory() as home:
    os.environ["LOCALAPPDATA"] = home
    if os.name != "nt":
        os.environ["HOME"] = home
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    import creator150
    import editor157
    import editor158
    import semantic150
    import shorts_engine as engine
    import studio
    from tkinter import ttk

    video = Path(home) / "replay.mp4"
    subprocess.run([engine.executable("ffmpeg"), "-nostdin", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=15",
                    "-f", "lavfi", "-i", "sine=f=230:r=48000", "-t", "16", "-c:v", "libx264", "-c:a", "aac", str(video)],
                   check=True)

    class Stubborn:
        def infer(self, times, frames, prompt):
            return '{"accepted":false}'

    kills = [{"kind": "kill", "t": t, "interval": [t - .4, t], "precise": True, "evidence": "counter"} for t in (8., 9.6, 12.)]

    def discover_many(paths, profile, *_args, **_kw):
        analysis = {"source": str(video), "duration": 16., "profile": profile,
                    "candidates": [{"start": 0., "end": 16., "score": 40, "verified_events": kills}],
                    "signature": creator150.signature(video)}
        with patch.object(editor157.context156, "review", return_value=dict(analysis, rejected=[])), \
                patch.object(editor158.brainrot156, "refine_events", side_effect=lambda c, *_: (list(c["verified_events"]), [])):
            out = editor158.rank(analysis, Stubborn(), semantic150.sample_frames, "ffmpeg", 1)
        assert out.get("forced_brainrot"), out
        return [out]

    errors = []
    app = studio.Studio()
    app.auto_updates.set(False)
    app.update()
    with patch.object(creator150, "discover_many", discover_many), \
            patch.object(studio.messagebox, "showerror", lambda title, message, **_: errors.append((title, message))):
        win = creator150.open_workspace(app)
        app.update()

        def descend(w):
            for c in w.winfo_children():
                yield c
                yield from descend(c)
        widgets = list(descend(win))
        entry = next(w for w in widgets if isinstance(w, ttk.Entry) and w.winfo_ismapped())
        entry.delete(0, "end")
        entry.insert(0, str(video))
        combo = next(w for w in widgets if isinstance(w, ttk.Combobox) and w.get() in creator150.STYLES)
        combo.set("brainrot")
        button = next(w for w in widgets if isinstance(w, ttk.Button) and str(w.cget("text")) == "Analyze recordings")
        button.invoke()
        tree = next(w for w in widgets if isinstance(w, ttk.Treeview))
        deadline = time.time() + 120
        while time.time() < deadline and not tree.get_children() and not errors:
            app.update()
            time.sleep(.05)
        for _ in range(20):
            app.update()
            time.sleep(.02)
        rows = [tree.item(i, "values") for i in tree.get_children()]
        assert not errors, errors
        assert rows and rows[0][3] != "Rejected", rows
        assert "Brainrot" in rows[0][5] or "edited" in rows[0][5].lower(), rows
        win.grab_release()
        win.destroy()
    app.destroy()
    print("Creator results list shows the Brainrot fallback Short without an interface error:", rows[0][5])
