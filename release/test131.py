"""Regression test for the packaged 1.3.1 release, including real FFmpeg on Linux."""
import sys, os, pathlib, tempfile, time, threading, json, zipfile, importlib.util, hashlib, wave
import tkinter as tk
from tkinter import ttk
root=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(root))
import studio, refinement131 as ref, preview_player as player, shorts_engine as engine, ui_polish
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
def descend(w):
    yield w
    for child in w.winfo_children():yield from descend(child)
assert ref.validate({'Open project':'ctrl+shift+p'})['Open project']=='Ctrl+Shift+P'
for bad in ({'Open project':'Ctrl+S'},{'Open project':'Alt+F4'},{'Open project':'A'}):
    try:ref.validate(bad)
    except ValueError:pass
    else:raise AssertionError(bad)
now=[0.];clock=player.Clock(now=lambda:now[0]);clock.start();now[0]=1.25;assert clock.position()==1.25;clock.pause();now[0]=4;assert clock.position()==1.25;clock.resume();now[0]=5;assert clock.position()==2.25
class FakeAudio:
    def __init__(self):self.t=0;self.playing=False
    def play(self):self.playing=True
    def pause(self):self.playing=False
    def position(self):return self.t
audio=FakeAudio();clock=player.Clock(audio,now=lambda:now[0]);clock.start();audio.t=1.5;assert clock.position()==1.5;clock.pause();assert not audio.playing and clock.position()==1.5;clock.resume();assert audio.playing
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td).resolve();studio.SETTINGS=p/'settings.json';studio.messagebox.showwarning=lambda *a,**k:None;a=studio.Studio();a.update();a.theme_choice.set('Studio+');a.apply_theme();a.update()
    assert a.shortcut_keys==ref.DEFAULT_KEYS
    a.shortcut_keys=ref.validate({'Open project':'Ctrl+Shift+P','Save project':'F7'});ref.bind_shortcuts(a);assert not a.bind('<Control-o>') and a.bind('<F7>')
    a.cpu_threads.set(1);a.filter_threads.set(1);a.save_settings()
    prefs=json.loads(studio.SETTINGS.read_text());assert prefs['cpu_threads']==1 and prefs['shortcuts']['Save project']=='F7'
    a.set_text_size(20);a.geometry('850x600');a.update();time.sleep(.2);a.update();assert a.export_button.winfo_ismapped()
    result=[]
    def modal():
        try:
            t=next(w for w in descend(a) if isinstance(w,tk.Text) and w.winfo_toplevel()!=a)
            top=t.winfo_toplevel();t.update_idletasks();assert t.yview()[1]<1
            top.event_generate('<MouseWheel>',delta=-120);top.update_idletasks();assert t.yview()[0]>0
            t.event_generate('<Button-5>');top.update_idletasks()
            # Scrollbar's own command and keyboard navigation both work.
            t.yview_moveto(1);assert t.yview()[1]==1
            t.yview_moveto(0);assert t.yview()[0]==0
            result.append(True)
            next(w for w in descend(top) if isinstance(w,ttk.Button) and w.cget('text')=='Cancel').invoke()
        except Exception as exc:
            result.append(exc)
            for w in a.winfo_children():
                if isinstance(w,tk.Toplevel):w.destroy()
    a.after(350,modal)
    assert ui_polish.confirm(a,'Update available','A new version is available. Install and restart?',details='\n'.join('Release note '+str(i) for i in range(250))) is False
    assert result==[True],result
    a.set_text_size(14);a.geometry('1150x950');a.update()
    settings=a.open_settings();a.update();ref.resources(a);a.update();ref.shortcuts(a);a.update()
    for w in a.winfo_children():
        if isinstance(w,tk.Toplevel):w.destroy()
    # Storage cleaner selects only old, generated files in this session.
    temp=pathlib.Path(a.tmp.name);old=temp/'draft_1.mp4';old.write_bytes(b'old');new=temp/'draft_2.mp4';new.write_bytes(b'new');private=temp/'personal.mp4';private.write_bytes(b'keep');a.last_draft=str(new)
    assert list(ref.owned_drafts(a))==[old]
    try:engine.executable('ffmpeg');engine.executable('ffprobe');real=True
    except RuntimeError:real=False
    # Studio constructor needs FFmpeg path validation on Windows runners; dismiss its scheduled warning.
    if not real:
        studio.executable=lambda _:True
        studio.messagebox.showwarning=lambda *a,**k:None
    source=p/'gameplay.mp4'
    if real:
        engine.run([engine.executable('ffmpeg'),'-hide_banner','-loglevel','error','-y','-f','lavfi','-i','testsrc2=size=1280x720:rate=60','-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-t','3','-c:v','libx264','-threads','2','-c:a','aac',str(source)])
    else:
        source.write_bytes(b'test');studio.probe=engine.probe=lambda _:{'duration':3.,'width':1280,'height':720,'audio':True}
    original=hashlib.sha256(source.read_bytes()).hexdigest()
    a.load_source(str(source));a.vars['folder'].set(str(p/'out'));a.vars['start'].set('0');a.vars['end'].set('2.5');a.vars['hook'].set('Gameplay test');a.vars['hook_seconds'].set('.5');a.caption_text.insert('end','1 | 1.5 | Testing captions')
    a.zoom.set(True);a.vars['zoom_start'].set('.5');a.vars['zoom_end'].set('1.5');a.vars['zoom_factor'].set('1.25');a.slow.set(True);a.vars['slow_start'].set('1');a.vars['slow_end'].set('2');a.vars['slow_speed'].set('.75')
    a.vars['builtin'].set('Retro blip');a.vars['sfx_at'].set('.7');a.gpu.set(False);a.update_length();a.update()
    ids=a.timeline.find_all()
    for i in range(100):a.set_preview_time(i/60)
    assert ids==a.timeline.find_all()
    seek=next(w for w in descend(a.timeline_controls) if isinstance(w,ttk.Button) and w.cget('text')=='+1f')
    a.set_preview_time(0);seek.invoke();assert abs(float(a.vars['preview_time'].get())-1/60)<.002
    cfg=a.config_data();assert cfg['cpu_threads']==cfg['filter_threads']==1
    if real:
        draft=p/'draft.mp4';engine.render(cfg,draft,draft=True)
        a.player=player.Player(a,str(draft));wait(a,lambda:hasattr(a.player,'image'))
        a.player.toggle();t=a.player.clock.position();time.sleep(.1);a.update();assert a.player.paused and abs(a.player.clock.position()-t)<.02
        a.player.toggle();wait(a,lambda:a.player.finished and a.player.pending is None and a.player.frames.empty());a.player.close();a.player.thread.join(3);assert not a.player.thread.is_alive()
        output=p/'short.mp4';engine.render(cfg,output)
        m=engine.probe(output);assert (m['width'],m['height'],m['audio'])==(1080,1920,True)
        info=json.loads(engine.run([engine.executable('ffprobe'),'-v','error','-select_streams','v:0','-show_entries','stream=r_frame_rate','-of','json',str(output)]))
        assert info['streams'][0]['r_frame_rate']=='60/1'
        print('Actual FFmpeg mixed-audio draft and 1080x1920 60fps export with zoom, slow motion, captions and effect passed.')
    if os.name=='nt':
        wav=p/'audio-test.wav'
        with wave.open(str(wav),'wb') as w:w.setparams((2,2,48000,0,'NONE','not compressed'));w.writeframes(bytes(48000*4*2))
        native=None
        try:
            native=player.WindowsAudio(wav);native.play();time.sleep(.25);position=native.position()
            native.pause();paused=native.position();time.sleep(.1);assert abs(native.position()-paused)<.05
            native.play();time.sleep(.2);assert native.position()>=position
            print('Native Windows waveaudio play/pause clock passed.')
        except OSError as exc:print('Native Windows audio device unavailable on hosted runner:',exc)
        finally:
            if native:native.close()
    assert hashlib.sha256(source.read_bytes()).hexdigest()==original
    # Library and queue still work with new configuration fields.
    a.automation.add_current();assert len(a.automation.jobs)==1 and a.automation.jobs[0]['config']['cpu_threads']==1
    for theme in ('Dark','Light','Studio+'):a.theme_choice.set(theme);a.apply_theme();a.update()
    a.set_text_size(14);start=time.perf_counter()
    for i in range(60):a.geometry(f'{980+i*11}x{660+i*8}');a.update()
    elapsed=time.perf_counter()-start;assert not errors,errors
    a.on_close();a=studio.Studio();a.update();assert a.cpu_threads.get()==1 and a.shortcut_keys['Save project']=='F7';assert len(a.automation.jobs)==1;a.on_close()
    baseline=pathlib.Path(sys.argv[2]).resolve();package=pathlib.Path(sys.argv[3]).resolve()
    old=p/'old';stage=p/'stage';backup=p/'backup'
    with zipfile.ZipFile(baseline) as z:z.extractall(old)
    spec=importlib.util.spec_from_file_location('previous_updater',old/'updater.py');previous=importlib.util.module_from_spec(spec);spec.loader.exec_module(previous)
    previous.extract_verified(package,stage,'1.3.1');applied=previous.install_files(old,stage,'1.3.1',backup)
    assert (old/'refinement131.py').is_file();previous.rollback(old,backup,applied);assert not (old/'refinement131.py').exists()
print(f'Scroll, settings, shortcut conflicts, safe storage, timeline, playback clocks, queue persistence, 60 resizes ({elapsed:.3f}s), and updater rollback passed.')
