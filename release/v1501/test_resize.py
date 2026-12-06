import os,sys,time,json,tempfile,statistics,threading
from pathlib import Path
os.environ["WEHAT_UPDATE_TEST"]="1"
with tempfile.TemporaryDirectory() as home:
    os.environ["LOCALAPPDATA"]=home
    if os.name!="nt":os.environ["HOME"]=home
    sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
    import studio,workspace144,workspace143,resize_patch,creator150
    counts={"sash_apply":0,"preview_redraw":0,"preview_rescale":0,"timeline":0,"panel_configure":0}
    def wrap(cls,key,label):
        orig=getattr(cls,key)
        def run(*a,**kw):
            counts[label]+=1;return orig(*a,**kw)
        setattr(cls,key,run)
    wrap(workspace144.WorkspaceLayout,"apply","sash_apply")
    wrap(studio.Studio,"redraw_preview","preview_redraw")
    wrap(studio.Studio,"draw_timeline","timeline")
    wrap(workspace143,"rgb_photo","preview_rescale")
    app=studio.Studio();app.auto_updates.set(False);app.theme_choice.set("Studio+");app.apply_theme();app.geometry("1080x760");app.update()
    app.preview_rgb=(540,960,bytes([90,120,160])*540*960);app.redraw_preview()
    for c in app.tab_canvases:c.bind("<Configure>",lambda e:counts.__setitem__("panel_configure",counts["panel_configure"]+1),add="+")
    def settle(seconds):
        end=time.perf_counter()+seconds
        while time.perf_counter()<end:app.update();time.sleep(.005)
    try:
        settle(.6);counts.update(dict.fromkeys(counts,0));samples=[]
        for i in range(60):
            w=900+(i%30)*14;h=650+(i%30)*7
            t=time.perf_counter();app.geometry(f"{w}x{h}");app.update();samples.append((time.perf_counter()-t)*1000);time.sleep(.012)
        settle(.7)
        data={"theme":app.theme_choice.get(),"counts":counts,"median_ms":round(statistics.median(samples),3),"p95_ms":round(sorted(samples)[56],3),"max_ms":round(max(samples),3),"size":[app.winfo_width(),app.winfo_height()],"sash":app.workspace_panes.sashpos(0),"ratio":app.workspace_layout.ratio}
        print(json.dumps(data),flush=True)
        if len(sys.argv)>2:Path(sys.argv[2]).write_text(json.dumps(data))
        if hasattr(resize_patch,"LatestProgress"):
            assert counts["sash_apply"]<=6,counts
            slot=resize_patch.LatestProgress()
            def emit():
                for i in range(100000):slot.put(i)
            t=threading.Thread(target=emit);t.start();t.join()
            assert slot.take()==99999 and slot.take() is None
            for i in range(6):
                app.nb.select(i);settle(.4)
                assert app.tab_canvases[i].winfo_ismapped()
            app.nb.select(0);settle(.4)
            top=creator150.open_workspace(app);settle(.3)
            assert top.winfo_exists()
            top.grab_release();top.destroy()
            for theme in ("Dark","Light","Studio+"):
                app.theme_choice.set(theme);app.apply_theme();settle(.3)
            print("Progress flood, all six tabs, Creator workspace and theme switching passed")
    finally:app.destroy()
