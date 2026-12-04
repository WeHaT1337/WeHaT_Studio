import sys, tempfile, time, json, os, pathlib, tkinter as tk
from tkinter import ttk
root=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(root))
os.environ.pop('WEHAT_STARTUP_MARKER',None)
import studio, channel_presets as cp, shorts_engine as engine
# Keep the smoke test isolated from real user data, network, dialogs and FFmpeg.
studio.executable=lambda _:True
studio.Studio.check_updates=lambda *a,**kw:None
studio.desktop_integration.startup=lambda *a:None
def close(app):
    for id in app.tk.splitlist(app.tk.call('after','info')):app.after_cancel(id)
    app.tmp.cleanup();app.destroy()
errors=[]
studio.Studio.report_callback_exception=lambda self,*a:errors.append(str(a[1]))
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td);studio.SETTINGS=p/'settings.json';a=studio.Studio();a.update()
    assert a.channel_names==[] and a.vars['channel'].get()==''
    assert type(a.channel_input) is ttk.Entry and not a.channel_remove.winfo_ismapped()
    cp.register(a,'My Gaming Channel');a.update();assert isinstance(a.channel_input,ttk.Combobox)
    assert a.vars['channel'].get()=='My Gaming Channel'
    cp.register(a,'League Highlights');cp.register(a,'league highlights');assert a.channel_names==['My Gaming Channel','League Highlights']
    assert json.loads(studio.SETTINGS.read_text())['selected_channel']=='League Highlights'
    close(a);a=studio.Studio();a.update();assert a.vars['channel'].get()=='League Highlights'
    assert a.channel_names==['My Gaming Channel','League Highlights'];close(a)
    studio.SETTINGS.write_text(json.dumps({'auto_updates':False,'theme':'Studio+','text_size':16}))
    a=studio.Studio();a.update();assert a.channel_names==list(engine.PRESETS)
    assert 'Noob Behaviour' in a.channel_names and 'The Oofice' in a.channel_names and 'Roblox Goblin Hours' in a.channel_names
    a.vars['channel'].set('Noob Behaviour');a.save_settings();assert json.loads(studio.SETTINGS.read_text())['selected_channel']=='Noob Behaviour'
    a.theme_choice.set('Studio+');a.apply_theme();a.update()
    style=ttk.Style(a);assert 'Plus.button' not in style.element_names() and 'Plus.field' not in style.element_names()
    assert 'Plus.switch' in style.element_names() and 'Plus.thumb' in style.element_names()
    a.meta={'duration':45.,'width':3440,'height':1440,'audio':True};a.vars['start'].set('37');a.vars['end'].set('44.1');a.update_length();a.photo=tk.PhotoImage(master=a,width=270,height=480);a.photo.put('#2871bc',to=(0,0,270,480));a.redraw_preview();a.update()
    start=time.perf_counter()
    for i in range(60):a.geometry(f'{980+i*11}x{660+i*8}');a.update()
    elapsed=time.perf_counter()-start
    until=time.monotonic()+.4
    while time.monotonic()<until:a.update();time.sleep(.005)
    assert a.display_photo.width()<=a.canvas.winfo_width() and a.display_photo.height()<=a.canvas.winfo_height()
    assert all(b.winfo_ismapped() for b in (a.preview_button,a.draft_button,a.export_button))
    for theme in ('Dark','Light','Studio+'):
        a.theme_choice.set(theme);a.apply_theme();a.update()
    a.set_text_size(20);a.update();a.set_text_size(14);a.update()
    assert not errors,errors
    close(a)
    assert cp.export_folder(p,'')==p and cp.export_folder(p,'League')==p/'League'
    for name in ('../outside','C:\\bad','CON','name.','name/other','LPT1.txt'):
        assert not cp.valid_name(name)
        try:cp.export_folder(p,name)
        except ValueError:pass
        else:raise AssertionError(name)
    engine.subtitle_file(p,[(0,1,'test')],'Custom Channel');assert 'Style: Hook,Arial,70' in (p/'hook.ass').read_text()
    engine.subtitle_file(p,[(0,1,'test')],'Noob Behaviour');assert 'Style: Hook,Impact,76' in (p/'hook.ass').read_text()
    engine.subtitle_file(p,[(0,1,'test')],'');assert 'Style: Hook,Arial,70' in (p/'hook.ass').read_text()
print(f'Fresh and migrated presets, persistence, caption styles, safe paths, themes, resize and export buttons passed. 60 resize steps: {elapsed:.3f}s')
