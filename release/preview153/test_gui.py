import os,sys,tempfile
from pathlib import Path
from PIL import ImageGrab
os.environ["WEHAT_UPDATE_TEST"]="1"
with tempfile.TemporaryDirectory() as home:
    os.environ["LOCALAPPDATA"]=home
    if os.name!="nt":os.environ["HOME"]=home
    sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
    import studio,update153,updater,creator150
    from tkinter import ttk
    app=studio.Studio();app.auto_updates.set(False);app.theme_choice.set("Studio+");app.apply_theme();app.update()
    top,answer,action=update153.build(app,{"version":"1.5.1-preview.4","prerelease":True,"notes":"- Improved outcome review\n- Better payoff audio\n- Faster recording analysis"},updater.VERSION)
    app.update()
    assert action.winfo_ismapped() and top.winfo_width()>=500
    assert action.winfo_rooty()+action.winfo_height()<=top.winfo_rooty()+top.winfo_height()
    if len(sys.argv)>2:
        x,y=top.winfo_rootx(),top.winfo_rooty()
        ImageGrab.grab(bbox=(x,y,x+top.winfo_width(),y+top.winfo_height())).save(sys.argv[2])
    def descend(w):
        for c in w.winfo_children():
            yield c
            yield from descend(c)
    more=next(c for c in descend(top) if isinstance(c,ttk.Button) and c.cget("text")=="View full changelog")
    more.invoke();app.update()
    assert more.cget("text")=="Hide full changelog" and action.winfo_ismapped()
    more.invoke();app.update();top.destroy()
    win=creator150.open_workspace(app);app.update()
    buttons=[str(w.cget("text")) for w in descend(win) if isinstance(w,ttk.Button)]
    assert "Edit full replay clip" in buttons and "Save AI diagnostics" in buttons
    win.grab_release();win.destroy();app.destroy()
    print("Release UI and Creator workspace verified",updater.VERSION,flush=True)
