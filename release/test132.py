"""Test tracking paths, uncertainty, cache, cancellation, UI and settings."""
import sys, pathlib, tempfile, time, threading, json, zipfile, importlib.util
import tkinter as tk
root=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(root))
import tracker132 as t, studio, shorts_engine as engine, ui_polish
studio.Studio.check_updates=lambda *a,**k:None
studio.desktop_integration.startup=lambda *a:None
studio.Studio.enable_drop=lambda *a:None
studio.messagebox.showwarning=lambda *a,**k:None
errors=[];studio.Studio.report_callback_exception=lambda self,*a:errors.append(str(a[1]))
def wait(a,condition,timeout=30):
    end=time.monotonic()+timeout
    while not condition():
        if time.monotonic()>end:raise AssertionError(('timeout',errors))
        a.update();time.sleep(.02)
    a.update()
def frame(w,h,cx,cy,visible=True):
    b=bytearray(bytes((34,49,65))*w*h)
    if visible:
        for dy in range(-13,14):
            for dx in range(-13,14):
                i=((cy+dy)*w+cx+dx)*3
                b[i:i+3]=bytes(((dx*29+dy*7)%206+49,(dx*11-dy*19)%200+55,(dy*23+dx*3)%210+45))
    return bytes(b)
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td).resolve();clip=p/'test.mp4';clip.write_bytes(b'fixture')
    opts=dict(smoothing=0,sensitivity=60,zoom=1.2,cache=True)
    s=t.spec(clip,0,2,320,180,opts,[47/360,67/202,73/360,93/202])
    w,h=s['w'],s['h']
    # Select a 26px square with a distinctive texture in a horizontally moving fixture.
    s['roi']=[47/w,67/h,73/w,93/h]
    imgs=[frame(w,h,60+4*i,80) for i in range(10)]
    original=t.frames
    t.frames=lambda spec,cancel,first=False:(b for b in (imgs[:1] if first else imgs))
    progress=[];event=threading.Event()
    result,raw=t.analyze(s,event,progress.append)
    assert not result['uncertain'],result
    assert result['points'][-1][1]>result['points'][0][1]+5
    assert len(raw)==10*t.PW*t.PH*3 and progress[-1]==100
    cache=p/'cache';t.save_cache(cache,s,result,raw);assert t.load_cache(cache,s)==(result,raw)
    assert t.load_cache(cache,dict(s,end=1.5)) is None
    t.frames=lambda spec,cancel,first=False:iter(imgs[:2]+[frame(w,h,60,80,False)]*8)
    failed,_=t.analyze(s,event,lambda _:None)
    assert failed['lost'] and len(failed['uncertain'])>=3
    event.set()
    try:t.analyze(s,event,lambda _:None)
    except t.Cancelled:pass
    else:raise AssertionError('Cancellation ignored')
    t.frames=original
    try:engine.executable('ffmpeg');engine.executable('ffprobe');real=True
    except RuntimeError:real=False;studio.executable=lambda _:True
    if real:
        rawfile=p/'source.rgb';rawfile.write_bytes(b''.join(imgs))
        engine.run([engine.executable('ffmpeg'),'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r','5','-i',str(rawfile),'-c:v','libx264','-preset','ultrafast','-crf','0','-pix_fmt','yuv444p','-threads','1',str(clip)])
        s=t.spec(clip,0,2,w,h,opts,s['roi'])
        rr,rgb=t.analyze(s,threading.Event(),lambda _:None)
        assert not rr['uncertain'],rr
        print('Actual FFmpeg decoding and moving-subject preview passed.')
    else:
        studio.probe=engine.probe=lambda _:{'duration':2.,'width':w,'height':h,'audio':False}
        t.frames=lambda spec,cancel,first=False:(b for b in (imgs[:1] if first else imgs))
    studio.SETTINGS=p/'settings.json';a=studio.Studio();a.update();a.load_source(str(clip));a.update()
    a.vars['start'].set('0');a.vars['end'].set('2')
    tr=a.tracking;tr.remember('Channel A',opts);tr.remember('Channel B',dict(opts,zoom=2));assert tr.options('Channel A')['zoom']==1.2 and tr.options('Channel B')['zoom']==2
    tr.remember(tr.channel(),opts)
    tr.open();wait(a,lambda:not tr.running);assert tr.seed_ready,tr.status.get()
    tr.roi=s['roi'];tr.start();wait(a,lambda:not tr.running)
    assert tr.result and not tr.result['uncertain'],tr.status.get()
    assert a.zoom.get() is False and tr.photo
    tr.start();wait(a,lambda:not tr.running);assert '(cached)' in tr.status.get()
    original_confirm=ui_polish.confirm;ui_polish.confirm=lambda *a,**kw:True
    tr.apply();assert a.zoom.get() and not tr.window
    c=a.config_data();segments,duration=engine.plan(c,a.meta);assert len(segments)>=1
    if real:
        c['gpu']=False;c['cpu_threads']=2;c['filter_threads']=1;out=p/'tracked.mp4';engine.render(c,out)
        m=engine.probe(out);assert (m['width'],m['height'])==(1080,1920)
        print('Actual tracked vertical export passed.')
    a.undo();assert not a.zoom.get()
    tr.clear_cache();assert not t.cache_files(tr.cache)
    ui_polish.confirm=original_confirm
    top=a.open_settings();a.update();nav=top.navigation
    assert list(nav.pages)==['Appearance','Behaviour','Performance & storage','Shortcuts','Tracking','Updates','Changelog','About']
    for theme in ('Dark','Light','Studio+'):
        a.theme_choice.set(theme);a.apply_theme()
        for name in nav.pages:nav.select(name);a.update()
    top.destroy()
    assert not errors,errors;a.on_close()
    a=studio.Studio();a.update();assert a.tracking.options('Channel B')['zoom']==2;a.on_close()
    baseline=pathlib.Path(sys.argv[2]).resolve();new=pathlib.Path(sys.argv[3]).resolve()
    old=p/'old';stage=p/'stage';backup=p/'backup'
    with zipfile.ZipFile(baseline) as z:z.extractall(old)
    spec=importlib.util.spec_from_file_location('previous_updater',old/'updater.py');previous=importlib.util.module_from_spec(spec);spec.loader.exec_module(previous)
    previous.extract_verified(new,stage,'1.3.2');applied=previous.install_files(old,stage,'1.3.2',backup)
    assert (old/'tracker132.py').exists();previous.rollback(old,backup,applied);assert not (old/'tracker132.py').exists()
print('Tracking movement, failure detection, cancellation, cache, preview, undo, channel preferences, settings navigation and updater rollback passed.')
