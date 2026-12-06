import os,sys,tempfile
from pathlib import Path
os.environ["WEHAT_UPDATE_TEST"]="1"
with tempfile.TemporaryDirectory() as home:
    os.environ["LOCALAPPDATA"]=home
    if os.name!="nt":os.environ["HOME"]=home
    sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
    import studio,updater,changelog_ui
    from tkinter import ttk
    app=studio.Studio();app.auto_updates.set(False);app.update()
    top=changelog_ui.settings(app);app.update()
    def descend(w):
        for c in w.winfo_children():
            yield c
            yield from descend(c)
    buttons=[str(w.cget("text")) for w in descend(top) if isinstance(w,ttk.Button)]
    assert ("Return to stable" in buttons)==updater.is_preview(updater.VERSION)
    top.destroy()
    import creator150
    win=creator150.open_workspace(app);app.update()
    assert win.winfo_exists();win.grab_release();win.destroy();app.destroy()
    print("Settings release-channel controls and Creator startup passed",updater.VERSION,flush=True)
