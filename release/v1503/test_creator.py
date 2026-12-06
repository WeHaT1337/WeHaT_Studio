"""Native and virtual-display regression checks for Creator actions and subprocess flags."""
import os,sys,tempfile,subprocess,ast,time
from pathlib import Path
os.environ["WEHAT_UPDATE_TEST"]="1"
with tempfile.TemporaryDirectory() as home:
    os.environ["LOCALAPPDATA"]=home
    if os.name!="nt":os.environ["HOME"]=home
    root=Path(sys.argv[1]).resolve();sys.path.insert(0,str(root))
    import studio,creator150,highlights,shorts_engine as engine
    from tkinter import ttk
    opts=highlights.hidden_process()
    if os.name=="nt":
        assert opts["creationflags"] & subprocess.CREATE_NO_WINDOW
        assert subprocess.check_output([sys.executable,"-c","import ctypes; print(ctypes.windll.kernel32.GetConsoleWindow())"],**opts).strip()==b"0"
    else:assert opts=={}
    for name in ("highlights.py","semantic150.py","production.py"):
        tree=ast.parse((root/name).read_text(encoding="utf-8"))
        calls=[node for node in ast.walk(tree) if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute)
            and isinstance(node.func.value,ast.Name) and node.func.value.id=="subprocess" and node.func.attr in ("Popen","check_output","run")]
        assert calls and all(any(k.arg is None and isinstance(k.value,ast.Call) and isinstance(k.value.func,ast.Name) and k.value.func.id=="hidden_process" for k in node.keywords) for node in calls),name
    src=Path(home)/"sample.mp4"
    ffmpeg=engine.executable("ffmpeg");ffprobe=engine.executable("ffprobe")
    subprocess.run([ffmpeg,"-nostdin","-v","error","-f","lavfi","-i","testsrc2=s=320x180:r=15:d=4","-c:v","libx264","-y",str(src)],check=True,**opts)
    result=highlights.analyze(src,Path(home)/"cache","brainrot",5,2,ffmpeg,ffprobe)
    assert 3.9<=result["duration"]<=4.2
    print("Actual recording scan and subprocess flags passed")
    app=studio.Studio();app.auto_updates.set(False);app.theme_choice.set("Studio+");app.apply_theme();app.update()
    top=creator150.open_workspace(app)
    assert top is not None
    def descendants(w):
        for c in w.winfo_children():
            yield c
            yield from descendants(c)
    def check(label):
        for _ in range(8):app.update();time.sleep(.02)
        controls=[w for w in descendants(top) if isinstance(w,(ttk.Button,ttk.Checkbutton,ttk.Combobox))]
        required={"Analyze recordings","Analyze and render automatically","Open in editor","Render selected","Set up AI (NVIDIA)","Set up AI (CPU)","Stop","Close","Save channel style"}
        assert required<={str(w.cget("text")) for w in controls if isinstance(w,ttk.Button)}
        for w in controls:
            x=w.winfo_rootx()-top.winfo_rootx();y=w.winfo_rooty()-top.winfo_rooty()
            assert w.winfo_ismapped() and x>=0 and y>=0 and x+w.winfo_width()<=top.winfo_width()+1 and y+w.winfo_height()<=top.winfo_height()+1,(label,str(w),x,y,w.winfo_width(),w.winfo_height(),top.winfo_width(),top.winfo_height())
            if isinstance(w,ttk.Button):
                assert w.winfo_width()>=min(w.winfo_reqwidth(),top.winfo_width()-24),(label,w.cget("text"),w.winfo_width(),w.winfo_reqwidth())
        print(label,"all action and settings controls visible",top.winfo_width(),top.winfo_height())
    try:
        check("initial")
        top.geometry("900x620");check("compact")
        top.geometry("760x540");check("minimum")
        top.grab_release();top.destroy()
    finally:app.destroy()
