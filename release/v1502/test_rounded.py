"""Check rounded layout, opaque corner tiles and accent-switch persistence."""
import os,sys,tempfile
from pathlib import Path
os.environ["WEHAT_UPDATE_TEST"]="1"
with tempfile.TemporaryDirectory() as home:
    os.environ["LOCALAPPDATA"]=home
    if os.name!="nt":os.environ["HOME"]=home
    sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
    import studio,studio_theme,visual_controls
    from tkinter import ttk
    app=studio.Studio();app.auto_updates.set(False)
    try:
        app.theme_choice.set("Studio+")
        for accent in list(studio_theme.ACCENTS)+["Rose"]:
            app.accent_choice.set(accent);app.apply_theme();app.update()
            s=ttk.Style(app)
            for style,expected in [("TButton","Plus.Button"),("Primary.TButton","Plus.Primary"),("TEntry","Plus.field"),("TCombobox","Plus.field"),("Toolbar.TButton","Toolbar.round")]:
                assert s.layout(style)[0][0]==expected,(accent,style,s.layout(style))
            p=studio_theme.palette(app)
            im=studio_theme.wide_round(app,p["surface"],p["edge"])
            assert im.get(0,0)==tuple(bytes.fromhex(p["bg"][1:]))
            assert im.get(128,32)==tuple(bytes.fromhex(p["surface"][1:]))
            assert not any(im.transparency_get(x,y) for x,y in [(0,0),(255,0),(128,32),(0,63),(255,63)])
        print("Rounded layout, opaque corner/background colours and accent switching passed")
    finally:app.destroy()
