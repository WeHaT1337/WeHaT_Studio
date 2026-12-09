"""Apply the Preview 9 delta to the verified published Preview 8 package.

Fix: on short replays the vision model's perspective guess decided the route.
A top-down recording labelled "third-person" skipped the scoreboard counter
and multi-kill banner review entirely, so a real triple kill was rejected.
The deterministic scoreboard detector now overrides that guess.
"""
from pathlib import Path

MODULES = ()
OLD, NEW = "1.5.1-preview.8", "1.5.1-preview.9"


def apply(root):
    root = Path(root)

    def replace(name, old, new):
        path = root / name
        source = path.read_text(encoding="utf-8")
        if source.count(old) != 1:
            raise ValueError(f"{name}: expected one integration point for {old[:80]!r}")
        path.write_text(source.replace(old, new), encoding="utf-8")

    replace("context156.py", """        except (ValueError,TypeError,KeyError,RuntimeError,OSError) as exc:persp_raw=str(exc)
    if p in ("third-person","first-person"):""", """        except (ValueError,TypeError,KeyError,RuntimeError,OSError) as exc:persp_raw=str(exc)
    scoreboard=scoreboard_override(analysis["source"],d,ffmpeg) if short and p!="top-down" else None
    if scoreboard:p="top-down"
    if p in ("third-person","first-person"):""")
    replace("context156.py", """    out["perspective_review"]={"perspective":p,"raw":str(persp_raw)[:2000] if persp_raw else None}""",
            """    out["perspective_review"]={"perspective":p,"raw":str(persp_raw)[:2000] if persp_raw else None,
        "scoreboard_override":scoreboard}""")
    replace("context156.py", "def review(analysis,backend,sample,ffmpeg,limit,progress,cancel):", '''def scoreboard_override(source,duration,ffmpeg):
    """A detected top-down scoreboard strip is deterministic evidence of the
    perspective; a single small-model guess from four frames is not."""
    try:
        import hud147,shorts_engine
        meta=shorts_engine.probe(source)
        region=hud147.detect_score(source,0,duration,meta["width"],meta["height"],ffmpeg)
        return {"method":"detected top-down scoreboard strip","left":round(region["left"],2)} if region else None
    except (ValueError,TypeError,KeyError,RuntimeError,OSError,ImportError,subprocess.SubprocessError):
        return None
def review(analysis,backend,sample,ffmpeg,limit,progress,cancel):''')
    for name in ("studio.py", "updater.py", "release_preflight.py", "changelog_ui.py",
                 "START_HERE.txt", "tracking_ui140.py", "ai_beta1.py"):
        path = root / name
        text = path.read_text(encoding="utf-8")
        if OLD not in text:
            raise ValueError(f"{name}: version string not found")
        path.write_text(text.replace(OLD, NEW), encoding="utf-8")
    for path in root.glob("*.py"):
        compile(path.read_bytes(), str(path), "exec")
