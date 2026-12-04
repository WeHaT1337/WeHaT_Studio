from pathlib import Path

def replace(s,a,b):
    if s.count(a)!=1:raise ValueError('Unexpected baseline: '+a[:120])
    return s.replace(a,b,1)

def patch(d):
    d['ui_polish.py']=Path(__file__).with_name('ui_polish.py').read_text(encoding='utf-8').encode()
    s=d['studio.py'].decode();s=replace(s,'import channel_presets\n','import channel_presets\nimport ui_polish\n')
    s=replace(s,'        self.compact_files=tk.BooleanVar','        self.confirm_remove=tk.BooleanVar(value=prefs.get("confirm_remove",True))\n        self.compact_files=tk.BooleanVar')
    a=s.index('        header=ttk.Frame(self,');b=s.index('        main=ttk.Frame(self,',a);s=s[:a]+'        ui_polish.toolbar(self)\n'+s[b:]
    a=s.index('                        if messagebox.askyesno(\'Update available\'');b=s.index("            elif kind=='check_error':",a)
    s=s[:a]+'''                        if ui_polish.confirm(self,'Update available',f'WEHAT Studio {data["version"]} is available (installed: {updater.VERSION}). Download, install and restart automatically? Your current editing session will be saved locally before restart. Close any other Studio windows.',action='Update and restart',details=notes):
                            self.download_update(data)
'''+s[b:]
    a=s.index("                    if not messagebox.askyesno('Update & Restart'");b=s.index('                    except Exception as e:',a)
    s=s[:a]+'''                    try:
                        self.save_settings();self.save_update_recovery();updater.launch_helper(work,version);self.on_close();return
'''+s[b:]
    s=replace(s,"    def download_update(self,release):","""    def save_update_recovery(self):
        # Save even edits made while downloading. If this fails, do not restart.
        recovery=SETTINGS.parent/'update_recovery.rssproject'
        recovery.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=recovery.parent,delete=False) as f:
            path=Path(f.name)
            try:json.dump({'version':updater.VERSION,'settings':self.config_data()},f,indent=2);f.flush();os.fsync(f.fileno())
            except Exception:path.unlink(missing_ok=True);raise
        try:os.replace(path,recovery)
        finally:path.unlink(missing_ok=True)
    def recover_after_update(self):
        path=SETTINGS.parent/'update_recovery.rssproject'
        if not path.is_file():return
        try:
            data=json.loads(path.read_text(encoding='utf-8'))['settings'];self.restore(data);self.history=[self.snapshot()];self.future=[]
            self.status.set('Editing session restored after update.')
        except Exception as e:self.status.set(f'Previous session saved at {path}. Restore manually: {e}')
    def download_update(self,release):""")
    s=replace(s,"            self.after(500,lambda:changelog_ui.show_latest(self))","            self.after(350,self.recover_after_update)\n            self.after(500,lambda:changelog_ui.show_latest(self))")
    s=replace(s,'compact_files=self.compact_files.get()','compact_files=self.compact_files.get(),confirm_remove=self.confirm_remove.get()')
    d['studio.py']=s.encode()
    s=d['channel_presets.py'].decode();s=replace(s,'from tkinter import ttk, simpledialog, messagebox','from tkinter import ttk, messagebox\nimport ui_polish')
    s=replace(s,"return names,selected if selected in names else ''","return names,selected if selected in names else (names[0] if names else '')")
    a=s.index('def row(');b=s.index('def export_folder(',a)
    s=s[:a]+'''def row(app,parent,r):
    ttk.Label(parent,text='Channel preset').grid(row=r,column=0,sticky='w',padx=(0,10),pady=4)
    host=ttk.Frame(parent);host.grid(row=r,column=1,columnspan=2,sticky='ew',pady=4);host.columnconfigure(0,weight=1)
    app.channel_host=host;app.channel_input=None;app.channel_adding=False;app.channel_draft=tk.StringVar(master=app)
    app.channel_add=ttk.Button(host,text='Add preset',command=lambda:add(app));app.channel_add.grid(row=0,column=1,padx=(5,0))
    app.channel_remove=ttk.Button(host,text='Remove',command=lambda:remove(app));app.channel_remove.grid(row=0,column=2,padx=(5,0))
    refresh(app)


def refresh(app):
    if app.channel_input is not None:app.channel_input.destroy()
    var=app.vars['channel']
    if app.channel_names and not app.channel_adding:
        if var.get() not in app.channel_names:var.set(app.channel_names[0])
        w=ttk.Combobox(app.channel_host,textvariable=var,values=app.channel_names,state='readonly',width=8)
        w.bind('<<ComboboxSelected>>',lambda e:app.save_settings());app.channel_add.configure(text='Add preset');app.channel_remove.configure(text='Remove',command=lambda:remove(app));app.channel_remove.grid()
    else:
        w=ttk.Entry(app.channel_host,textvariable=app.channel_draft,width=8)
        w.bind('<Return>',lambda e:add(app));app.channel_add.configure(text='Save preset')
        if app.channel_adding and app.channel_names:
            app.channel_remove.configure(text='Cancel',command=lambda:cancel(app));app.channel_remove.grid();w.bind('<Escape>',lambda e:cancel(app))
        else:app.channel_remove.grid_remove()
    w.grid(row=0,column=0,sticky='ew');app.channel_input=w


def cancel(app):
    app.channel_adding=False;app.channel_draft.set('');refresh(app)


def register(app,name):
    if not valid_name(name):raise ValueError('Enter a channel name (1–80 characters) without slashes, reserved Windows names or other filename-invalid characters.')
    name=next((x for x in app.channel_names if x.casefold()==name.casefold()),name)
    if name not in app.channel_names:app.channel_names.append(name)
    app.vars['channel'].set(name);cancel(app);app.save_settings()


def add(app):
    if app.busy:return
    if app.channel_names and not app.channel_adding:
        app.channel_adding=True;app.channel_draft.set('');refresh(app);app.channel_input.focus_set();return
    try:register(app,app.channel_draft.get().strip())
    except ValueError as exc:app.status.set(str(exc));app.channel_input.focus_set()


def remove(app):
    if app.busy:return
    name=app.vars['channel'].get()
    if name not in app.channel_names:return
    if app.confirm_remove.get() and not ui_polish.confirm(app,'Remove preset',f'Remove {name} from the preset list? No videos or project files will be deleted.',action='Remove'):return
    app.channel_names.remove(name);app.vars['channel'].set(app.channel_names[0] if app.channel_names else '');cancel(app);app.save_settings()


def restore(app,name):
    if not valid_name(name):
        app.vars['channel'].set(app.channel_names[0] if app.channel_names else '');cancel(app);return
    register(app,name)


'''+s[b:];d['channel_presets.py']=s.encode()
    s=d['changelog_ui.py'].decode();s=replace(s,'appearance,updates,log,about=[ttk.Frame(tabs,padding=12) for _ in range(4)]','appearance,behaviour,updates,log,about=[ttk.Frame(tabs,padding=12) for _ in range(5)]');s=replace(s,"zip((appearance,updates,log,about),('Appearance','Updates','Changelog','About'))","zip((appearance,behaviour,updates,log,about),('Appearance','Behaviour','Updates','Changelog','About'))")
    s=replace(s,"    ttk.Label(updates,text='Updates — v'","    ttk.Label(behaviour,text='Confirmations',font=app.heading_font).pack(anchor='w')\n    ttk.Checkbutton(behaviour,text='Confirm channel preset removal',variable=app.confirm_remove,command=app.save_settings).pack(anchor='w',pady=10)\n    ttk.Label(behaviour,text='Removing a preset never deletes your videos or projects.',wraplength=460).pack(anchor='w',pady=4)\n    ttk.Label(updates,text='Updates — v'")
    d['changelog_ui.py']=s.encode()
    s=d['studio_theme.py'].decode();s=replace(s,"app.option_add('*TCombobox*Listbox.foreground',fg)","app.option_add('*TCombobox*Listbox.foreground',fg);app.option_add('*TCombobox*Listbox.selectBackground',accent);app.option_add('*TCombobox*Listbox.selectForeground','#ffffff')");d['studio_theme.py']=s.encode()
    d['updater.py']=replace(d['updater.py'].decode(),"VERSION = '1.2.6.5'","VERSION = '1.2.6.6'").encode()
    d['START_HERE.txt']=replace(d['START_HERE.txt'].decode(),'WEHAT STUDIO 1.2.6.5','WEHAT STUDIO 1.2.6.6').encode()
    d['CHANGELOG.txt']=('1.2.6.6 — Workflow polish\n- One update confirmation, automatic verified restart, and local editing-session recovery.\n- Add channel names directly in the existing field; no empty dropdown choice.\n- Theme-aware confirmation dialogs and optional preset removal confirmation in Behaviour settings.\n- Compact single-row toolbar, no duplicate version label.\n- Preserve Studio+ fast native drawing.\n\n').encode()+d['CHANGELOG.txt']
    return d
