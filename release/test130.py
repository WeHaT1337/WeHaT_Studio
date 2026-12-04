"""Verify detection, UI, persistence, queue behavior, render and updater compatibility."""
import sys, os, pathlib, tempfile, time, threading, json, zipfile, hashlib, importlib.util
root=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(root))
import studio, automation130 as auto, shorts_engine as engine
from tkinter import ttk
studio.Studio.check_updates=lambda *a,**kw:None
studio.desktop_integration.startup=lambda *a:None
studio.Studio.enable_drop=lambda *a:None
errors=[];studio.Studio.report_callback_exception=lambda self,*a:errors.append(str(a[1]))
def wait(a,condition,timeout=25):
    until=time.monotonic()+timeout
    while not condition():
        if time.monotonic()>until:raise AssertionError(('timed out',errors))
        a.update();time.sleep(.02)
    a.update()
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td).resolve();watch=p/'replays';watch.mkdir();out=p/'exports';out.mkdir()
    first=watch/'Replay 1.mp4';second=watch/'Replay 2.mkv'
    try:engine.executable('ffmpeg');engine.executable('ffprobe');real=True
    except RuntimeError:real=False;studio.executable=lambda _:True
    if real:
        for path in (first,second):
            engine.run([engine.executable('ffmpeg'),'-hide_banner','-loglevel','error','-y','-f','lavfi','-i','testsrc2=size=640x360:rate=30','-f','lavfi','-i','sine=frequency=440','-t','1.2','-c:v','libx264','-threads','2','-c:a','aac',str(path)])
    else:
        first.write_bytes(b'first');second.write_bytes(b'second')
        engine.probe=studio.probe=lambda _:{'duration':1.2,'width':640,'height':360,'audio':True}
    oldtime=time.time()-60
    for path in (first,second):os.utime(path,(oldtime,oldtime))
    hashes={x:digest(x) for x in (first,second)}
    (watch/'not a video.txt').write_text('ignore')
    (watch/'.unfinished.partial.mp4').write_bytes(b'temp')
    unfinished=watch/'Recording.mp4';unfinished.write_bytes(b'')
    d=auto.Detector(4)
    assert d.scan(watch,[out],now=10)==[]
    assert len(d.scan(watch,[out],now=14))==2
    unfinished.write_bytes(b'partial')
    os.utime(unfinished,(oldtime,oldtime))
    assert len(d.scan(watch,[out],now=15))==2
    unfinished.write_bytes(b'more bytes')
    os.utime(unfinished,(oldtime,oldtime))
    assert len(d.scan(watch,[out],now=19))==2
    assert len(d.scan(watch,[out],now=23))==3
    unfinished.unlink()
    try:d.scan(watch,[watch],now=24)
    except ValueError:pass
    else:raise AssertionError('Watching export folder was not refused')
    studio.SETTINGS=p/'settings.json';a=studio.Studio();a.update();m=a.automation
    assert not m.enabled.get() and not m.clips and not m.jobs
    a.vars['folder'].set(str(out));a.gpu.set(False);a.theme_choice.set('Studio+');a.apply_theme();a.nb.select(5);a.update()
    assert a.nb.tab(5,'text')=='Library'
    m.folder.set(str(watch));m.detector.settle=.1;m.enabled.set(True);m.watch_changed()
    wait(a,lambda:len(m.clips)==2)
    assert not a.vars['source'].get(), 'Auto import overwrote editor'
    m.library.selection_set(auto.key(first));m.remove_clips();assert len(m.clips)==1
    m.add_entries([auto.entry(first)]);assert len(m.clips)==1
    m.ignored.pop(auto.key(first));m.add_entries([auto.entry(first)]);assert len(m.clips)==2
    m.enabled.set(False);m.watch_changed()
    m.library.selection_set(auto.key(first));m.open_clip();assert a.vars['source'].get()==str(first)
    a.vars['start'].set('0');a.vars['end'].set('.5');a.vars['hook'].set('Current edit')
    m.add_current();assert len(m.jobs)==1 and m.jobs[0]['config']['hook']=='Current edit'
    a.vars['hook'].set('Batch caption');m.seconds.set('.5');m.library.selection_set(auto.key(second));m.add_batch()
    assert len(m.jobs)==2 and m.jobs[1]['mode']=='batch'
    assert m.jobs[0]['config']['hook']=='Current edit'
    b=auto.batch_config(dict(a.config_data(),zoom_on=True,slow_on=True,captions='1|2|test',builtin='Boing'),second,.5,{'duration':1.2})
    assert b['start']=='0.700000' and not b['zoom_on'] and not b['slow_on'] and not b['captions'] and b['builtin']=='None'
    a.vars['folder'].set(str(watch));m.add_current();assert len(m.jobs)==2
    a.vars['folder'].set(str(out))
    actual=engine.render;gate=threading.Event();started=threading.Event();count=[0];fail=[True]
    def controlled(c,dest,*args,**kw):
        count[0]+=1
        if count[0]==1:
            started.set();assert gate.wait(10)
        if c['source']==str(second) and fail[0]:
            pathlib.Path(dest).write_bytes(b'partial');raise RuntimeError('Test failure')
        if real:return actual(c,dest,*args,**kw)
        pathlib.Path(dest).write_bytes(b'fake result');return str(dest)
    engine.render=controlled
    m.start();wait(a,started.is_set);assert a.busy and m.jobs[0]['status']=='Rendering'
    m.stop();gate.set();wait(a,lambda:not m.running)
    assert m.jobs[0]['status']=='Completed' and m.jobs[1]['status']=='Queued'
    assert pathlib.Path(m.jobs[0]['output']).is_file()
    m.start();wait(a,lambda:not m.running);assert m.jobs[1]['status']=='Failed'
    assert not list(out.glob('.*.partial.mp4'))
    fail[0]=False;m.table.selection_set(m.jobs[1]['id']);m.retry();m.start();wait(a,lambda:not m.running)
    assert all(j['status']=='Completed' for j in m.jobs) and len({j['output'] for j in m.jobs})==2
    assert all(digest(x)==hashes[x] for x in (first,second))
    if real:
        for j in m.jobs:
            meta=engine.probe(j['output']);assert (meta['width'],meta['height'],meta['audio'])==(1080,1920,True)
            info=json.loads(engine.run([engine.executable('ffprobe'),'-v','error','-select_streams','v:0','-show_entries','stream=r_frame_rate','-of','json',j['output']]))
            assert info['streams'][0]['r_frame_rate']=='60/1'
        print('Two real FFmpeg batch/edited 1080x1920 60fps exports verified.')
    else:print('Windows queue exercised with controlled renderer; real FFmpeg exports tested in Linux job.')
    engine.render=actual
    # Saved pending job survives restart; interrupted jobs require manual retry.
    m.add_current();m.jobs[-1]['status']='Rendering';m.save()
    for theme in ('Dark','Light','Studio+'):
        a.theme_choice.set(theme);a.apply_theme();a.update()
    a.set_text_size(20);a.geometry('850x600');a.update();time.sleep(.2);a.update()
    assert a.export_button.winfo_ismapped()
    a.set_text_size(14)
    start=time.perf_counter()
    for i in range(60):a.geometry(f'{980+i*11}x{660+i*8}');a.update()
    elapsed=time.perf_counter()-start
    assert not errors,errors
    a.on_close();a=studio.Studio();a.update();m=a.automation
    assert len(m.clips)==2 and len(m.jobs)==3 and m.jobs[-1]['status']=='Interrupted'
    assert not m.running and not a.busy
    assert a.vars['folder'].get()==str(out)
    assert not errors,errors;a.on_close()
    baseline=pathlib.Path(sys.argv[2]).resolve();package=pathlib.Path(sys.argv[3]).resolve()
    old=p/'old';stage=p/'stage';backup=p/'backup'
    with zipfile.ZipFile(baseline) as z:z.extractall(old)
    spec=importlib.util.spec_from_file_location('previous_updater',old/'updater.py');previous=importlib.util.module_from_spec(spec);spec.loader.exec_module(previous)
    previous.extract_verified(package,stage,'1.3.0');applied=previous.install_files(old,stage,'1.3.0',backup)
    assert (old/'automation130.py').is_file()
    previous.rollback(old,backup,applied);assert not (old/'automation130.py').exists()
print(f'Watcher stability and deduplication, queue snapshots, pause/retry, originals preserved, persistence, resize ({elapsed:.3f}s for 60 operations), and updater rollback passed.')
