"""Development-only regression tests. No real gameplay files leave the user's PC."""
import sys, pathlib, tempfile, time, threading, copy, json
root=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(root))
import numpy as np, cv2 as cv
import tracking140 as tr, camera140, shorts_engine as engine
from tkinter import ttk
import studio, ui_polish
def wait(a,condition,timeout=60):
    deadline=time.monotonic()+timeout
    while not condition():
        if time.monotonic()>deadline:raise AssertionError(('timeout',a.status.get(),errors))
        a.update();time.sleep(.02)
    a.update()
def model_fixture(path):
    # This deterministic ONNX graph tests actual inference wiring, not semantic recognition.
    import onnx
    from onnx import helper, TensorProto, numpy_helper
    inputs=[helper.make_tensor_value_info('image',TensorProto.FLOAT,[1,3,640,640])]
    outputs=[helper.make_tensor_value_info('detections',TensorProto.FLOAT,[1,5,1])]
    weights=np.zeros((5,3),np.float32);bias=np.array([300,320,56,64,.99],np.float32)
    init=[numpy_helper.from_array(weights,'W'),numpy_helper.from_array(bias,'B'),numpy_helper.from_array(np.array([1,5,1],np.int64),'shape')]
    nodes=[helper.make_node('GlobalAveragePool',['image'],['pooled']),helper.make_node('Flatten',['pooled'],['flat'],axis=1),helper.make_node('Gemm',['flat','W','B'],['linear'],transB=1),helper.make_node('Reshape',['linear','shape'],['detections'])]
    graph=helper.make_graph(nodes,'test_detector',inputs,outputs,init);m=helper.make_model(graph,opset_imports=[helper.make_opsetid('',13)],ir_version=8);onnx.checker.check_model(m);onnx.save(m,str(path))
rng=np.random.default_rng(42);texture=rng.integers(30,250,(32,28,3),dtype=np.uint8)
w,h=320,180
def fixture(i,occluded=False,jump=False):
    a=np.full((h,w,3),(33,49,60),np.uint8)
    x=136+i*2+(65 if jump and i>=8 else 0);y=74
    if not occluded:a[y:y+32,x:x+28]=texture
    return a.tobytes()
roi=[136/w,74/h,164/w,106/h]
errors=[]
studio.Studio.report_callback_exception=lambda self,*a:errors.append(str(a[1]))
studio.Studio.enable_drop=lambda *a:None
studio.messagebox.showwarning=lambda *a,**k:None
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td).resolve();clip=p/'fixture.mp4';clip.write_bytes(b'placeholder')
    options=dict(tr.DEFAULT,mode='Click to track',gpu=False,smoothing=50,zoom=1.5)
    s=tr.spec(clip,0,2,w,h,options,roi)
    imgs=[fixture(i) for i in range(20)]
    orig=tr.frames
    tr.frames=lambda s,cancel,first=False,offset=0:(b for b in (imgs[round(offset*tr.RATE):round(offset*tr.RATE)+1] if first else imgs))
    progress=[];clock=time.perf_counter();r,raw=tr.analyze(s,threading.Event(),progress.append)
    assert not r['uncertain'],r
    assert r['boxes'][-1][0]>r['boxes'][0][0]+30
    assert len(raw)==20*tr.PW*tr.PH*3 and progress[-1]==100
    print(f'Multiscale tracking and preview: {time.perf_counter()-clock:.3f}s for 20 fixture frames.')
    tr.save_cache(p/'cache',s,r,raw);assert tr.load_cache(p/'cache',s)==(r,raw)
    assert tr.load_cache(p/'cache',dict(s,anchors=[[8,roi]])) is None
    tr.frames=lambda s,cancel,first=False,offset=0:(b for b in [fixture(i,occluded=6<=i<=9) for i in range(20)])
    bad,_=tr.analyze(s,threading.Event(),preview=False)
    assert bad['lost'] and len(bad['uncertain'])>=4
    try:tr.apply_config({},bad)
    except ValueError:pass
    else:raise AssertionError('Uncertain tracking was accepted')
    event=threading.Event();event.set()
    try:tr.analyze(s,event)
    except tr.Cancelled:pass
    else:raise AssertionError('Cancellation ignored')
    jump=[fixture(i,jump=True) for i in range(20)]
    tr.frames=lambda s,cancel,first=False,offset=0:(b for b in jump)
    correction=[(136+16+65)/w,74/h,(164+16+65)/w,106/h]
    corrected,_=tr.analyze(tr.spec(clip,0,2,w,h,options,roi,[[8,correction]]),threading.Event(),preview=False)
    assert corrected['corrected']==[.8] and corrected['boxes'][8][0]==217
    # A model-free suggestion is explicitly heuristic.
    assert len(tr.visual_suggestion(np.frombuffer(imgs[0],np.uint8).reshape(h,w,3)))==4
    model=p/'fixture.onnx';model_fixture(model)
    ai=dict(options,mode='AI model',model=str(model),class_id=0)
    s_ai=tr.spec(clip,0,2,w,h,ai)
    tr.frames=lambda s,cancel,first=False,offset=0:(b for b in imgs)
    result,_=tr.analyze(s_ai,threading.Event(),preview=False)
    assert not result['uncertain'],result
    assert result['backend'].endswith('OpenCV DNN CPU')
    cfg=tr.prepare_batch(dict(source=str(clip),start='0',end='2'),{'width':w,'height':h},ai,threading.Event())
    assert cfg['zoom_on'] and len(cfg['focus_points'])<=20
    print('Actual local ONNX fixture inference, automatic subject initialization and batch configuration passed.')
    tr.frames=orig
    try:engine.executable('ffmpeg');engine.executable('ffprobe');real=True
    except RuntimeError:real=False;studio.executable=lambda _:True
    if real:
        rawfile=p/'source.rgb';rawfile.write_bytes(b''.join(imgs))
        engine.run([engine.executable('ffmpeg'),'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r','10','-i',str(rawfile),'-c:v','libx264','-preset','ultrafast','-crf','0','-pix_fmt','yuv444p','-threads','1',str(clip)])
    else:
        studio.probe=engine.probe=lambda _:{'duration':2.,'width':w,'height':h,'audio':False}
        tr.frames=lambda s,cancel,first=False,offset=0:(b for b in (imgs[round(offset*tr.RATE):round(offset*tr.RATE)+1] if first else imgs))
    studio.SETTINGS=p/'settings.json';a=studio.Studio();a.update();a.load_source(str(clip));a.update()
    a.vars['start'].set('0');a.vars['end'].set('2');a.vars['folder'].set(str(p/'exports'));a.gpu.set(False)
    a.tracking.remember(a.tracking.channel(),options);a.tracking.open()
    t=a.tracking;wait(a,lambda:not t.running);assert t.seed_ready,t.status.get()
    t.roi=roi;t.ready();t.start();wait(a,lambda:not t.running)
    assert t.result and not t.result['uncertain'],t.status.get()
    assert t.photo
    ui_polish.confirm=lambda *a,**kw:True
    t.apply();assert a.zoom.get() and not t.window
    c=a.config_data();segs,d=engine.plan(c,a.meta)
    # Force many compatible keyframes to validate renderer input consolidation.
    c.update(zoom_on=True,zoom_start='0',zoom_end='2',zoom_factor='1',zoom_x='10',zoom_y='50',zoom_x_end='70',zoom_y_end='50',focus_points=[[i*.1,10+i*3,50] for i in range(1,20)])
    segs,d=engine.plan(c,a.meta);merged=camera140.merge_segments(segs)
    assert len(segs)==20 and len(merged)==1 and len(merged[0]['camera_points'])==21
    if real:
        c['gpu']=False;c['cpu_threads']=2;c['filter_threads']=1;out=p/'tracked.mp4'
        engine.render(c,out);m=engine.probe(out);assert (m['width'],m['height'],m['r_frame_rate'])==(1080,1920,'60/1'),m
        print('Actual 20-segment camera path merged into one decoder and exported 1080x1920 60fps.')
    a.undo();assert not a.zoom.get()
    a.tracking.remember(a.tracking.channel(),ai);a.automation.batch_tracking.set(True)
    a.automation.enqueue(a.config_data(),'batch',2)
    assert a.automation.jobs[0]['tracking_options']['model']==str(model)
    assert a.automation.jobs[0]['model_signature'][0]==str(model)
    # Actual queue integration: use a short real encode on Linux, fixture renderer on Windows.
    import automation130
    render=engine.render if real else (lambda c,p:p.write_bytes(b'video'))
    out=automation130.execute(a.automation.jobs[0],renderer=render)
    assert pathlib.Path(out).is_file()
    assert not errors,errors;a.on_close()
print('Development checks passed: tracking, corrections, confidence, cache, ONNX inference, UI, merged render and batch integration.')
