import sys, pathlib, tempfile, time, tkinter as tk, os, json, zipfile, struct
from tkinter import ttk
root=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(root))
import studio, shorts_engine as engine, channel_presets as cp, preview_player, updater
studio.Studio.check_updates=lambda *a,**kw:None
studio.desktop_integration.startup=lambda *a:None
errors=[];studio.Studio.report_callback_exception=lambda self,*a:errors.append(str(a[1]))
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td);studio.SETTINGS=p/'settings.json'
    try:engine.executable('ffmpeg');engine.executable('ffprobe');ffmpeg=True
    except RuntimeError:ffmpeg=False;studio.executable=lambda _:True
    a=studio.Studio();a.update();a.theme_choice.set('Studio+');a.apply_theme();a.update()
    assert len(a.toolbar_buttons)==5 and all(b.cget('image') for _,b in a.toolbar_buttons)
    assert a.toolbar_buttons[-1][1].cget('text')==''
    assert a.channel_names==[];assert isinstance(a.channel_input,ttk.Entry)
    a.channel_draft.set('Example Channel');cp.add(a);assert a.channel_input.cget('style')=='Preset.TCombobox'
    a.update();a.geometry('1220x960');a.update();time.sleep(.25);a.update();assert a.channel_field.caps is not None
    start=time.perf_counter()
    for i in range(60):a.geometry(f'{980+i*11}x{660+i*8}');a.update()
    elapsed=time.perf_counter()-start
    for theme in ('Dark','Light','Studio+'):
        a.theme_choice.set(theme);a.apply_theme();a.update()
    a.set_text_size(20);a.update();a.set_text_size(14);a.update()
    assert a.export_button.winfo_ismapped()
    source=p/'input.mp4'
    if ffmpeg:
        engine.run([engine.executable('ffmpeg'),'-hide_banner','-loglevel','error','-y','-f','lavfi','-i','testsrc2=size=640x360:rate=30','-f','lavfi','-i','sine=frequency=440','-t','2','-c:v','libx264','-threads','2','-c:a','aac',str(source)])
    else:studio.probe=lambda _:{'duration':2.,'width':640,'height':360,'audio':True}
    if os.name=='nt':
        # Deliver an actual WM_DROPFILES with a UTF-16 DROPFILES structure.
        import ctypes as C
        from ctypes import wintypes as W
        assert getattr(a,'_drop_callback',None), 'Native Explorer drop hook failed'
        user=C.WinDLL('user32');kernel=C.WinDLL('kernel32')
        user.GetAncestor.argtypes=[W.HWND,W.UINT];user.GetAncestor.restype=W.HWND
        hwnd=user.GetAncestor(a.winfo_id(),2) or a.winfo_id()
        kernel.GlobalAlloc.argtypes=[W.UINT,C.c_size_t];kernel.GlobalAlloc.restype=W.HGLOBAL
        kernel.GlobalLock.argtypes=[W.HGLOBAL];kernel.GlobalLock.restype=C.c_void_p
        kernel.GlobalUnlock.argtypes=[W.HGLOBAL];kernel.GlobalUnlock.restype=W.BOOL
        user.SendMessageW.argtypes=[W.HWND,W.UINT,C.c_size_t,C.c_ssize_t];user.SendMessageW.restype=C.c_ssize_t
        data=struct.pack('<IiiII',20,0,0,0,1)+(str(source)+'\0\0').encode('utf-16le')
        handle=kernel.GlobalAlloc(0x42,len(data));assert handle
        ptr=kernel.GlobalLock(handle);assert ptr;C.memmove(ptr,data,len(data));kernel.GlobalUnlock(handle)
        user.SendMessageW(hwnd,0x233,handle,0)
        until=time.monotonic()+3
        while not a.vars['source'].get() and time.monotonic()<until:a.update();time.sleep(.02)
        assert a.vars['source'].get()==str(source),'File drop did not load source'
        print('Native Windows file drop passed.')
    else:a.load_source(str(source))
    a.vars['hook'].set('Test caption');a.vars['caption_color'].set('Pink');a.vars['caption_position'].set('Bottom');a.vars['caption_size'].set('84');a.vars['builtin'].set('Retro blip');a.vars['sfx_at'].set('.3');a.gpu.set(False);a.update_length();a.update();a.recovery.flush();assert a.recovery.path.is_file()
    cfg=a.config_data();engine.subtitle_file(p,[(0,1,'test')],cfg['channel'],cfg);assert 'Arial,84,&H00B04CFF' in (p/'hook.ass').read_text();assert ',1,2,90,120,240,1' in (p/'hook.ass').read_text()
    ids=a.timeline.find_all()
    for i in range(100):a.set_preview_time(i/60)
    assert a.timeline.find_all()==ids
    if ffmpeg:
        draft=p/'draft.mp4';engine.render(cfg,draft,draft=True);a.player=preview_player.Player(a,str(draft));until=time.monotonic()+10
        while not hasattr(a.player,'image') and time.monotonic()<until:a.update();time.sleep(.02)
        assert hasattr(a.player,'image'),getattr(a.player,'error',None)
        a.player.toggle();a.player.close();a.player.thread.join(3);assert not a.player.thread.is_alive()
        output=p/'short.mp4';engine.render(cfg,output);m=engine.probe(output);assert (m['width'],m['height'],m['audio'])==(1080,1920,True)
        print('Real draft playback and full render passed.')
    else:print('FFmpeg unavailable on runner; actual render/playback tested locally.')
    a.recovery.safe_flush();assert not errors,errors
    a.on_close()
    baseline=pathlib.Path(sys.argv[2]).resolve();new=pathlib.Path(sys.argv[3]).resolve()
    old=p/'old';stage=p/'stage';backup=p/'backup'
    with zipfile.ZipFile(baseline) as z:z.extractall(old)
    # Exercise the actual old updater to prove compatibility with the three-part version.
    import importlib.util
    spec=importlib.util.spec_from_file_location('previous_updater',old/'updater.py');previous=importlib.util.module_from_spec(spec);spec.loader.exec_module(previous)
    previous.extract_verified(new,stage,'1.2.7')
    applied=previous.install_files(old,stage,'1.2.7',backup)
    assert json.loads((old/'package_manifest.json').read_text())['version']=='1.2.7'
    previous.rollback(old,backup,applied)
    assert json.loads((old/'package_manifest.json').read_text())['version']=='1.2.6.6'
    assert not (old/'visual_controls.py').exists()
print(f'Icons, rounded field, theme switching, {elapsed:.3f}s for 60 resizes, presets, timeline, recovery, caption customization and prior updater rollback passed.')
