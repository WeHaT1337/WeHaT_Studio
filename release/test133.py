"""Verify codec availability, actual colour metadata, export settings and regression behavior."""
import sys, pathlib, tempfile, time, os, json, zipfile, importlib.util, hashlib
import tkinter as tk
root=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(root))
import studio, shorts_engine as engine, quality133 as q, quality_ui133 as ui, ui_polish
studio.Studio.check_updates=lambda *a,**k:None
studio.desktop_integration.startup=lambda *a:None
studio.Studio.enable_drop=lambda *a:None
studio.messagebox.showwarning=lambda *a,**k:None
errors=[];studio.Studio.report_callback_exception=lambda self,*a:errors.append(str(a[1]))
listed='\n'.join(' V..... '+n for n in ('h264_nvenc','hevc_nvenc','av1_nvenc','libx264','libx265','libsvtav1'))
for choice,hw,sw in zip(q.CODECS,('h264_nvenc','hevc_nvenc','av1_nvenc'),('libx264','libx265','libsvtav1')):
    cfg=dict(q.DEFAULTS,export_codec=choice,gpu=True)
    gpu,cpu=q.encode_args(cfg,2,listed)
    assert gpu[1]==hw and cpu[1]==sw
    gpu,cpu=q.encode_args(cfg,2,' V..... libx264')
    if choice!=q.CODECS[0]:assert gpu is None and cpu is None
assert q.color_filter(q.DEFAULTS)==''
assert 'saturation=1.1000' in q.color_filter(dict(color_look='Vibrant'))
assert 'colorspace=' in q.source_filter({'color_space':'smpte170m','color_primaries':'smpte170m','color_transfer':'smpte170m'})
assert 'irange=pc' in q.source_filter({'color_space':'bt709','color_range':'pc'})
for cfg,meta in [(dict(color_look='Custom',color_saturation='nan'),{}),({}, {'color_transfer':'smpte2084'}),({}, {'color_transfer':'arib-std-b67'}),(dict(export_codec='invalid'),{})]:
    try:q.validate(cfg,meta)
    except ValueError:pass
    else:raise AssertionError((cfg,meta))
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td).resolve();studio.SETTINGS=p/'settings.json';a=studio.Studio();a.update()
    assert a.vars['export_codec'].get()==q.CODECS[0] and a.vars['export_quality'].get()=='High quality'
    a.theme_choice.set('Studio+');a.apply_theme();a.nb.select(4);a.geometry('1180x920');a.update();time.sleep(.2);a.update()
    assert a.tab_canvases[4].yview()[1]<1
    a.tab_canvases[4].event_generate('<MouseWheel>',delta=-120);a.update();assert a.tab_canvases[4].yview()[0]>0
    a.photo=tk.PhotoImage(master=a,width=270,height=480);a.photo.put('#3c5971',to=(0,0,270,480));a.show_safe_area.set(True);a.redraw_preview()
    assert len(a.canvas.find_withtag('safe_area'))==2
    a.show_safe_area.set(False);a.redraw_preview();assert not a.canvas.find_withtag('safe_area')
    a.vars['export_codec'].set(q.CODECS[2]);a.vars['export_resolution'].set(q.RESOLUTIONS[1]);a.vars['color_look'].set('Vibrant');a.save_settings()
    assert json.loads(studio.SETTINGS.read_text())['export_defaults']['export_codec']=='AV1'
    a.reset_quality();assert all(a.vars[k].get()==v for k,v in q.DEFAULTS.items())
    try:engine.executable('ffmpeg');engine.executable('ffprobe');real=True
    except RuntimeError:real=False;studio.executable=lambda _:True
    source=p/'input.mp4'
    if real:
        engine.run([engine.executable('ffmpeg'),'-hide_banner','-loglevel','error','-y','-f','lavfi','-i','testsrc2=size=1280x720:rate=60','-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-t','2','-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv','-c:a','aac',str(source)])
    else:
        source.write_bytes(b'fixture');studio.probe=engine.probe=lambda _:{'duration':2.,'width':1280,'height':720,'audio':True}
    original=hashlib.sha256(source.read_bytes()).hexdigest()
    a.load_source(str(source));a.vars['start'].set('0');a.vars['end'].set('1.5');a.vars['folder'].set(str(p/'out'));a.vars['hook'].set('Quality check');a.vars['hook_seconds'].set('.5');a.caption_text.insert('end','.6 | 1 | Nice play')
    a.zoom.set(True);a.vars['zoom_start'].set('.3');a.vars['zoom_end'].set('1');a.vars['zoom_factor'].set('1.25')
    a.slow.set(True);a.vars['slow_start'].set('.8');a.vars['slow_end'].set('1.4');a.vars['slow_speed'].set('.75')
    a.vars['builtin'].set('Retro blip');a.vars['sfx_at'].set('.4');a.vars['audio_fade'].set('.1');a.vars['color_look'].set('Vibrant');a.cpu_threads.set(2);a.filter_threads.set(1);a.gpu.set(False);a.update_length();a.update()
    cfg=a.config_data()
    a.automation.add_current();assert a.automation.jobs[0]['config']['color_look']=='Vibrant'
    def inspect(path,codec,w,h,fps):
        info=json.loads(engine.run([engine.executable('ffprobe'),'-v','error','-show_streams','-of','json',str(path)]))
        v=next(x for x in info['streams'] if x['codec_type']=='video');audio=next(x for x in info['streams'] if x['codec_type']=='audio')
        assert (v['codec_name'],v['width'],v['height'],v['r_frame_rate'])==(codec,w,h,fps),v
        assert (v.get('color_space'),v.get('color_primaries'),v.get('color_transfer'),v.get('color_range'))==('bt709','bt709','bt709','tv'),v
        assert audio['codec_name']=='aac' and audio['sample_rate']=='48000'
        print(f'{codec} {w}x{h} {fps}, BT.709 limited-range, AAC 48kHz; {path.stat().st_size} bytes')
    if real:
        t=time.perf_counter();out=p/'edited.mp4';engine.render(cfg,out);inspect(out,'h264',1080,1920,'60/1');print(f'Edited render: {time.perf_counter()-t:.2f}s')
        draft=p/'draft.mp4';engine.render(cfg,draft,draft=True);inspect(draft,'h264',360,640,'30/1')
        preview=p/'preview.png';engine.render(cfg,preview,preview=True);assert preview.is_file()
        # A short clip exercises the optional codecs without relying on NVENC hardware.
        simple=dict(cfg,start='0',end='.5',zoom_on=False,slow_on=False,hook='',captions='',builtin='None',color_look='Original',export_quality='Balanced')
        enc=engine.encoder_list(engine.executable('ffmpeg'),pathlib.Path(engine.executable('ffmpeg')).stat().st_mtime_ns)
        for choice,codec in ((q.CODECS[1],'hevc'),(q.CODECS[2],'av1')):
            c=dict(simple,export_codec=choice)
            assert q.encode_args(c,2,enc)[1],f'Missing test software encoder for {codec}'
            out=p/(codec+'.mp4');engine.render(c,out);inspect(out,codec,1080,1920,'60/1')
        out=p/'upscaled.mp4';engine.render(dict(simple,export_resolution=q.RESOLUTIONS[1]),out);inspect(out,'h264',1440,2560,'60/1')
        try:engine.render(simple,source)
        except ValueError:pass
        else:raise AssertionError('Source overwrite allowed')
        assert hashlib.sha256(source.read_bytes()).hexdigest()==original
        print('Actual H.264, HEVC, AV1, 1440p upscale, draft and preview verified.')
    else:print('Windows runner has no FFmpeg; actual codecs verified on Linux runner.')
    a.vars['export_codec'].set(q.CODECS[1]);a.vars['export_quality'].set('Maximum quality');a.show_safe_area.set(True);a.save_settings()
    top=a.open_settings();a.update()
    for theme in ('Dark','Light','Studio+'):
        a.theme_choice.set(theme);a.apply_theme()
        for name in top.navigation.pages:top.navigation.select(name);a.update()
    top.destroy()
    start=time.perf_counter()
    for i in range(60):a.geometry(f'{980+i*11}x{660+i*8}');a.update()
    elapsed=time.perf_counter()-start;assert a.export_button.winfo_ismapped() and not errors,errors
    a.on_close();a=studio.Studio();a.update();assert a.vars['export_codec'].get()==q.CODECS[1] and a.show_safe_area.get() and a.vars['export_quality'].get()=='Maximum quality';a.on_close()
    baseline=pathlib.Path(sys.argv[2]).resolve();new=pathlib.Path(sys.argv[3]).resolve()
    old=p/'old';stage=p/'stage';backup=p/'backup'
    with zipfile.ZipFile(baseline) as z:z.extractall(old)
    spec=importlib.util.spec_from_file_location('previous_updater',old/'updater.py');previous=importlib.util.module_from_spec(spec);spec.loader.exec_module(previous)
    previous.extract_verified(new,stage,'1.3.3');applied=previous.install_files(old,stage,'1.3.3',backup)
    assert (old/'quality133.py').exists();previous.rollback(old,backup,applied);assert not (old/'quality133.py').exists()
print(f'Quality controls, source preservation, codec selection, safe-area overlay, scroll, settings, queue snapshots, 60 resizes ({elapsed:.3f}s), updater rollback passed.')
