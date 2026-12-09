"""Apply the Preview 10 hotfix to the verified published Preview 9 package.

Fix: a Short created by the Brainrot fallback had no "reason" field, and the
Creator results list crashed with an "Interface error: 'reason'" while
showing it.
"""
from pathlib import Path

MODULES = ()
OLD, NEW = "1.5.1-preview.9", "1.5.1-preview.10"


def apply(root):
    root = Path(root)

    def replace(name, old, new):
        path = root / name
        source = path.read_text(encoding="utf-8")
        if source.count(old) != 1:
            raise ValueError(f"{name}: expected one integration point for {old[:80]!r}")
        path.write_text(source.replace(old, new), encoding="utf-8")

    # The fallback Short carries the fields every other candidate has.
    replace("brainrot159.py", '''           "forced_brainrot": True, "verified_events":''',
            '''           "forced_brainrot": True, "reason": "Brainrot edit of your selected replay",
           "editorial_score": 70, "verified_events":''')
    # The results list never requires optional candidate fields.
    replace("creator150.py", '''c.get("editorial_score",c["score"]),sem.get("perspective","unverified"),
                                sem.get("summary",c["reason"])))''',
            '''c.get("editorial_score",c.get("score","—")),sem.get("perspective","unverified"),
                                sem.get("summary") or c.get("reason","")))''')
    replace("creator150.py", '''f"{r['start']:.2f}",f"{r['end']:.2f}","Rejected","—",r["reason"]))''',
            '''f"{r['start']:.2f}",f"{r['end']:.2f}","Rejected","—",r.get("reason","")))''')
    for name in ("studio.py", "updater.py", "release_preflight.py", "changelog_ui.py",
                 "START_HERE.txt", "tracking_ui140.py", "ai_beta1.py"):
        path = root / name
        text = path.read_text(encoding="utf-8")
        if OLD not in text:
            raise ValueError(f"{name}: version string not found")
        path.write_text(text.replace(OLD, NEW), encoding="utf-8")
    for path in root.glob("*.py"):
        compile(path.read_bytes(), str(path), "exec")
