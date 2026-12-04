"""Apply final 1.2.7 integration to the earlier development baseline."""
from pathlib import Path
import sys, math, wave, struct
root=Path(sys.argv[1])
def change(name,changes):
    p=root/name;s=p.read_text(encoding='utf-8')
    for a,b in changes:
        if s.count(a)!=1:raise ValueError((name,a[:100],s.count(a)))
        s=s.replace(a,b,1)
    p.write_bytes(s.encode('utf-8'))
change('ui_polish.py',[
    ('    for label,cb in [(\'Open project\',app.load_project),(\'Save project\',app.save_project),(\'Undo\',app.undo),(\'Redo\',app.redo)]:ttk.Button(tools,text=label,command=cb).pack(side=\'left\',padx=(0,4))', '''    app.toolbar_buttons=[]
    for name,label,cb in [('open','Open project',app.load_project),('save','Save project',app.save_project),('undo','Undo',app.undo),('redo','Redo',app.redo)]:
        button=ttk.Button(tools,text=label,command=cb);button.pack(side='left',padx=(0,4));app.toolbar_buttons.append((name,button))'''),
    ("settings=ttk.Button(header,text='Settings',command=app.open_settings);settings.grid(row=0,column=3,sticky='e')", "settings=ttk.Button(header,text='',command=app.open_settings,takefocus=True);settings.grid(row=0,column=3,sticky='e');app.toolbar_buttons.append(('settings',settings));settings.bind('<Enter>',lambda e:app.status.set('Settings — appearance, behaviour, updates and more.'));settings.bind('<FocusIn>',lambda e:app.status.set('Settings'))")])
change('channel_presets.py',[
    ('import ui_polish\n','import ui_polish\nfrom visual_controls import PresetField\n'),
    ('    app.channel_host=host;app.channel_input=None;',"    app.channel_field=PresetField(app,host);app.channel_field.grid(row=0,column=0,sticky='ew');app.channel_host=host;app.channel_input=None;"),
    ('ttk.Combobox(app.channel_host,textvariable=var','ttk.Combobox(app.channel_field,textvariable=var'),
    ('ttk.Entry(app.channel_host,textvariable=app.channel_draft','ttk.Entry(app.channel_field,textvariable=app.channel_draft'),
    ("    w.grid(row=0,column=0,sticky='ew');app.channel_input=w","    app.channel_input=w;app.channel_field.install(w)")])
change('studio.py',[
    ('import editing_workflow\n','import editing_workflow\nimport visual_controls, preview_player, drag_drop\n'),
    ("preview_time='0')","preview_time='0',caption_font='Channel default',caption_size='Default',caption_color='Channel default',caption_position='Top')"),
    ("self.hint(f,5,'One caption per line: start | end | text\\nExample: 5 | 8 | Bro sent me to another server\\nTimes use the final edited timeline (after slow motion). Captions must not overlap.');", "self.hint(f,5,'One caption per line: start | end | text\\nExample: 5 | 8 | Bro sent me to another server\\nTimes use the final edited timeline (after slow motion). Captions must not overlap.');self.combo(f,6,'Caption font','caption_font',['Channel default','Arial','Impact','Segoe UI']);self.combo(f,7,'Caption size','caption_size',['Default','54','64','70','76','84','92']);self.combo(f,8,'Caption colour','caption_color',['Channel default','White','Yellow','Pink','Mint']);self.combo(f,9,'Caption position','caption_position',['Top','Middle','Bottom'])"),
    ("self.hint(f,14,'All effect start/end times are relative to the trimmed source, before slow motion.');ttk.Button(f,text='Visual focus / keyframes',command=self.open_focus).grid(row=15,column=0,columnspan=3,sticky='ew',pady=4);", "self.hint(f,14,'All effect start/end times are relative to the trimmed source, before slow motion.');ttk.Button(f,text='Visual focus / keyframes',command=self.open_focus).grid(row=15,column=0,columnspan=3,sticky='ew',pady=4);ttk.Button(f,text='Slow start at playhead',command=lambda:self.set_boundary('slow_start')).grid(row=16,column=0,columnspan=3,sticky='ew',pady=4);ttk.Button(f,text='Slow end at playhead',command=lambda:self.set_boundary('slow_end')).grid(row=17,column=0,columnspan=3,sticky='ew',pady=4);"),
    ('        self.after(1100,lambda:desktop_integration.startup(self))','        self.player=None\n        self.after(1100,lambda:desktop_integration.startup(self))\n        if os.name==\'nt\':self.after(250,self.enable_drop)'),
    ('        studio_theme.apply(self)','        studio_theme.apply(self)\n        visual_controls.toolbar_icons(self)'),
    ('self.text_size.set(size);self.apply_fonts();self.save_settings();self.draw_timeline();self.redraw_preview()','self.text_size.set(size);self.apply_fonts();visual_controls.toolbar_icons(self);self.save_settings();self.draw_timeline();self.redraw_preview()'),
    ("        if not p:return\n        try:\n            self.meta=probe(p);", "        if p:self.load_source(p)\n    def enable_drop(self):\n        try:\n            if drag_drop.install(self,self.load_source):self.status.set('Choose a clip or drop one video file onto Studio.')\n        except Exception as e:self.status.set('File drop unavailable: '+str(e))\n    def load_source(self,p):\n        if self.busy or not p:return\n        try:\n            meta=probe(p);self.recovery.safe_flush();self.recovery.new_session();self.meta=meta;"),
    ("self.last_draft=p;self.status.set('Draft ready. Opening your video player…');self.play_draft(p)","self.last_draft=p;self.status.set('Draft ready. Playing inside Studio (silent preview).');\n                if self.player:self.player.close()\n                self.player=preview_player.Player(self,p)"),
    ("t=round(self.source_at_playhead(),3);other=float(self.vars['zoom_end' if key=='zoom_start' else 'zoom_start'].get());\n            if (key=='zoom_start' and t>=other) or (key=='zoom_end' and t<=other):raise ValueError('Zoom start must be before zoom end. Set the other boundary first.')\n            self.vars[key].set(str(t));self.focus_points=[p for p in self.focus_points if float(self.vars['zoom_start'].get())<p[0]<float(self.vars['zoom_end'].get())];self.update_length();self.queue_history()\n        except Exception as e:messagebox.showerror('Zoom boundary',str(e))", "t=round(self.source_at_playhead(),3);kind,side=key.split('_');other=float(self.vars[kind+('_end' if side=='start' else '_start')].get())\n            if (side=='start' and t>=other) or (side=='end' and t<=other):raise ValueError('Start must be before end. Set the other boundary first.')\n            self.vars[key].set(str(t))\n            if kind=='zoom':self.focus_points=[p for p in self.focus_points if float(self.vars['zoom_start'].get())<p[0]<float(self.vars['zoom_end'].get())]\n            self.update_length();self.queue_history()\n        except Exception as e:messagebox.showerror('Effect boundary',str(e))"),
    ("c=json.loads(Path(path).read_text(encoding='utf-8'))['settings'];self.restore(c);self.record_history();self.status.set('Project loaded: '+path)","c=json.loads(Path(path).read_text(encoding='utf-8'))['settings'];self.recovery.safe_flush();self.recovery.new_session();self.restore(c);self.record_history();self.status.set('Project loaded: '+path)"),
    ('        self.save_settings();\n        if hasattr(self,"recovery")','        if self.player:self.player.close()\n        self.save_settings();\n        if hasattr(self,"recovery")')])
change('shorts_engine.py',[
    ("'Bonk':'bonk.wav'}","'Bonk':'bonk.wav','Retro blip':'blip.wav','Power up':'power.wav','Soft click':'click.wav'}"),
    ("def subtitle_file(folder,rows,channel):\n    font,size,color,outline=PRESETS.get(channel,PRESETS['General Gaming'])", """def subtitle_file(folder,rows,channel,cfg=None):
    cfg=cfg or {};font,size,color,outline=PRESETS.get(channel,PRESETS['General Gaming'])
    if cfg.get('caption_font') in ('Arial','Impact','Segoe UI'):font=cfg['caption_font']
    if str(cfg.get('caption_size')) in ('54','64','70','76','84','92'):size=int(cfg['caption_size'])
    color={'White':'&H00FFFFFF','Yellow':'&H0000FFFF','Pink':'&H00B04CFF','Mint':'&H00B8FF5B'}.get(cfg.get('caption_color'),color)
    align={'Top':8,'Middle':5,'Bottom':2}.get(cfg.get('caption_position'),8)"""),
    ('{outline},1,8,90,120,240,1','{outline},1,{align},90,120,240,1'),
    ("subtitle_file(tmp,rows,cfg['channel'])","subtitle_file(tmp,rows,cfg['channel'],cfg)")])
for name,duration,f0,f1 in [('blip',.18,880,440),('power',.45,220,1100),('click',.09,1400,600)]:
    n=int(44100*duration);phase=0;data=bytearray()
    for i in range(n):
        x=i/n;phase+=math.tau*(f0+(f1-f0)*x)/44100;envelope=min(1,i/220,(n-i)/1100);data.extend(struct.pack('<h',int(15000*envelope*math.sin(phase))))
    with wave.open(str(root/'sounds'/f'{name}.wav'),'wb') as w:w.setparams((1,2,44100,0,'NONE','not compressed'));w.writeframes(data)
# Tk scale layout must use an element named slider for proper position and drag hit testing.
change('studio_theme.py',[("elem('Plus.thumb',","elem('Plus.slider',"),("'Horizontal.Scale.slider','Plus.thumb'","'Horizontal.Scale.slider','Plus.slider'")])
change('updater.py',[("VERSION = '1.2.6.6'","VERSION = '1.2.7'")])
change('START_HERE.txt',[('WEHAT STUDIO 1.2.6.6','WEHAT STUDIO 1.2.7')])
p=root/'CHANGELOG.txt';p.write_bytes(('1.2.7 — Editing workflow and visual polish\n- Toolbar icons, settings cog and rounded Studio+ toolbar and preset field.\n- Local project recovery, keyboard shortcuts and efficient timeline scrubbing.\n- Built-in silent draft playback; external player for audio.\n- Windows Explorer single-video drag and drop.\n- Caption font, size, colour and position controls.\n- Additional synthesized sounds and slow-motion boundary buttons.\n- Full export remains 1080 x 1920 at 60 FPS.\n\n'+p.read_text(encoding='utf-8')).encode('utf-8'))
