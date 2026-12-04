"""Resource preferences, safe local cache management and configurable editor shortcuts."""
import os, re, shutil, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk
import studio_theme
import ui_polish

DEFAULT_KEYS={'Open project':'Ctrl+O','Save project':'Ctrl+S','Undo':'Ctrl+Z','Redo':'Ctrl+Y','Preview frame':'F5','Play draft':'F6','Generate Short':'Ctrl+Shift+E','Timeline start':'Ctrl+Home','Timeline end':'Ctrl+End'}
RESERVED={'Ctrl+A','Ctrl+C','Ctrl+V','Ctrl+X','Ctrl+F','Alt+F4','Alt+Tab','Ctrl+Shift+Z'}
def canonical(text):
    text=text.strip()
    if not text:return ''
    parts=[s.strip().lower() for s in text.split('+')]
    mods=parts[:-1];k=parts[-1]
    if len(set(mods))!=len(mods) or any(m not in ('ctrl','alt','shift') for m in mods):raise ValueError('Use Ctrl, Alt or Shift with a key.')
    if not re.fullmatch(r'[a-z0-9]|f(?:[1-9]|1[0-2])|home|end|left|right|up|down|space',k):raise ValueError('Use letters, numbers, F1–F12, arrows, Home, End or Space.')
    if not mods and not re.fullmatch(r'f(?:[1-9]|1[0-2])',k):raise ValueError('Unmodified shortcuts must be function keys.')
    if mods==['shift']:raise ValueError('Use Ctrl or Alt to avoid interfering with typing.')
    key='+'.join([m.title() for m in ('ctrl','alt','shift') if m in mods]+[k.upper() if len(k)==1 or k.startswith('f') else k.title()])
    if key in RESERVED or re.fullmatch(r'Alt\+[1-6]',key):raise ValueError('That combination is reserved for standard editing or tab navigation.')
    return key

def validate(mapping):
    result={name:canonical(str(mapping.get(name,default))) for name,default in DEFAULT_KEYS.items()}
    active=[v for v in result.values() if v]
    if len(set(active))!=len(active):raise ValueError('Assign each shortcut a different key combination.')
    return result

def sequence(value):
    mods=value.split('+');k=mods.pop();shift='Shift' in mods
    k=k if len(k)>1 or shift else k.lower()
    if k=='Space':k='space'
    return '<'+'-'.join(['Control' if x=='Ctrl' else x for x in mods]+[k])+'>'

def thread_count(value,default,maximum):
    try:return max(1,min(maximum,int(value)))
    except (ValueError,TypeError):return default

def init(app,prefs):
    cores=os.cpu_count() or 4
    app.cpu_threads=tk.IntVar(master=app,value=thread_count(prefs.get('cpu_threads'),min(4,cores),cores))
    app.filter_threads=tk.IntVar(master=app,value=thread_count(prefs.get('filter_threads'),min(2,cores),cores))
    try:app.shortcut_keys=validate(prefs.get('shortcuts',{}))
    except (TypeError,AttributeError,ValueError):app.shortcut_keys=DEFAULT_KEYS.copy()
    app._shortcut_bindings=[]

def bind_shortcuts(app):
    for seq,ident in app._shortcut_bindings:app.unbind(seq,ident)
    app._shortcut_bindings=[]
    editing={'Entry','TEntry','TCombobox','Text','Spinbox','TSpinbox'}
    def seek(end=False):
        if app.meta:app.set_preview_time(float(app.preview_slider.cget('to')) if end else 0)
    actions={'Open project':app.load_project,'Save project':app.save_project,'Undo':app.undo,'Redo':app.redo,'Preview frame':lambda:app.start_job(True),'Play draft':lambda:app.start_job('draft'),'Generate Short':lambda:app.start_job(False),'Timeline start':seek,'Timeline end':lambda:seek(True)}
    def bind(seq,fn,protect=False):
        def invoke(e):
            if e.widget.winfo_toplevel()!=app or app.busy:return
            if protect and e.widget.winfo_class() in editing:return
            fn();return 'break'
        ident=app.bind(seq,invoke,add='+');app._shortcut_bindings.append((seq,ident))
    for name,val in app.shortcut_keys.items():
        if val:bind(sequence(val),actions[name],name in ('Undo','Redo','Timeline start','Timeline end'))
    for i in range(len(app.tabs)):bind(f'<Alt-Key-{i+1}>',lambda i=i:app.nb.select(i))
    app.timeline.configure(takefocus=True)
    def step(e,seconds):
        if not app.meta or app.busy:return 'break'
        try:t=float(app.vars['preview_time'].get())
        except ValueError:t=0
        app.set_preview_time(max(0,min(float(app.preview_slider.cget('to')),t+seconds)));return 'break'
    for seq,delta in [('<Left>',-1/60),('<Right>',1/60),('<Shift-Left>',-1),('<Shift-Right>',1)]:app.timeline.bind(seq,lambda e,d=delta:step(e,d))
    app.timeline.bind('<Return>',lambda e:app.start_job(True) if not app.busy else None)

def panel(app,title,height=660):
    top=tk.Toplevel(app);top.title(title);top.transient(app.settings_window or app)
    top.geometry(f'{min(760,app.winfo_screenwidth()-60)}x{min(height,app.winfo_screenheight()-100)}')
    top.minsize(420,300)
    body=ttk.Frame(top,padding=14);body.pack(fill='both',expand=True)
    footer=ttk.Frame(body);footer.pack(side='bottom',fill='x',pady=(8,0))
    content=ttk.Frame(body);content.pack(fill='both',expand=True)
    canvas=tk.Canvas(content,highlightthickness=0,bg=studio_theme.palette(app)['bg']);canvas.pack(side='left',fill='both',expand=True)
    sb=ttk.Scrollbar(content,command=canvas.yview);sb.pack(side='right',fill='y');canvas.configure(yscrollcommand=sb.set)
    page=ttk.Frame(canvas,padding=8);window=canvas.create_window(0,0,anchor='nw',window=page)
    page.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
    canvas.bind('<Configure>',lambda e:canvas.itemconfigure(window,width=e.width))
    def wheel(e):
        canvas.yview_scroll(-max(1,abs(e.delta)//120)*(1 if e.delta>0 else -1),'units');return 'break'
    top.bind('<MouseWheel>',wheel);top.bind('<Button-4>',lambda e:canvas.yview_scroll(-3,'units'));top.bind('<Button-5>',lambda e:canvas.yview_scroll(3,'units'))
    top.bind('<Escape>',lambda e:top.destroy())
    return top,page,footer

def shortcuts(app):
    top,page,footer=panel(app,'Keyboard shortcuts',710);page.columnconfigure(1,weight=1)
    ttk.Label(page,text='Customize editor shortcuts',font=app.heading_font).grid(row=0,column=0,columnspan=2,sticky='w')
    ttk.Label(page,text='Enter combinations such as Ctrl+Shift+P or F8. Leave blank to disable. Alt+1–6 switches tabs.',wraplength=460).grid(row=1,column=0,columnspan=2,sticky='w',pady=8)
    values={}
    for i,(name,default) in enumerate(DEFAULT_KEYS.items(),2):
        ttk.Label(page,text=name).grid(row=i,column=0,sticky='w',padx=(0,12),pady=5)
        v=tk.StringVar(master=top,value=app.shortcut_keys[name]);values[name]=v
        ttk.Entry(page,textvariable=v,width=18).grid(row=i,column=1,sticky='ew',pady=5)
    status=tk.StringVar(master=top)
    ttk.Label(page,textvariable=status,wraplength=460).grid(row=12,column=0,columnspan=2,sticky='w')
    def save():
        try:app.shortcut_keys=validate({n:v.get() for n,v in values.items()});bind_shortcuts(app);app.save_settings();top.destroy()
        except ValueError as exc:status.set(str(exc))
    def reset():
        for name,v in values.items():v.set(DEFAULT_KEYS[name])
    ttk.Button(footer,text='Reset defaults',command=reset).pack(side='left')
    ttk.Button(footer,text='Cancel',command=top.destroy).pack(side='right')
    ttk.Button(footer,text='Save shortcuts',style='Primary.TButton',command=save).pack(side='right',padx=5)

def owned_drafts(app):
    root=Path(app.tmp.name)
    keep=Path(app.last_draft).resolve() if app.last_draft else None
    if getattr(app,'player',None) and not app.player.closed:keep=Path(app.player.path).resolve()
    for p in root.iterdir():
        if p.is_file() and not p.is_symlink() and re.fullmatch(r'draft_\d+\.(?:mp4|playback\.wav)',p.name):
            if keep and (p.resolve()==keep or p.resolve()==keep.with_suffix('.playback.wav')):continue
            yield p

def resources(app):
    top,page,footer=panel(app,'Performance and storage')
    ttk.Label(page,text='Performance',font=app.heading_font).pack(anchor='w')
    cores=os.cpu_count() or 4
    ttk.Label(page,text=f'{cores} logical processors available. CPU and filter limits apply to new renders; NVIDIA uses its hardware encoder.',wraplength=480).pack(anchor='w',pady=8)
    for name,var in [('CPU encoding threads',app.cpu_threads),('FFmpeg filter threads',app.filter_threads)]:
        row=ttk.Frame(page);row.pack(fill='x',pady=5);ttk.Label(row,text=name).pack(side='left')
        box=ttk.Combobox(row,textvariable=var,values=list(range(1,cores+1)),state='readonly',width=5);box.pack(side='right');box.bind('<<ComboboxSelected>>',lambda e:app.save_settings())
    ttk.Checkbutton(page,text='Use NVIDIA encoder (CPU fallback)',variable=app.gpu,command=app.save_settings).pack(anchor='w',pady=6)
    ttk.Separator(page).pack(fill='x',pady=10)
    ttk.Label(page,text='Storage',font=app.heading_font).pack(anchor='w')
    status=tk.StringVar(master=top);ttk.Label(page,textvariable=status,wraplength=480).pack(anchor='w',pady=8)
    def refresh():
        try:
            root=Path(app.vars['folder'].get()).expanduser()
            while not root.exists() and root!=root.parent:root=root.parent
            free=shutil.disk_usage(root).free/2**30
            size=sum(p.stat().st_size for p in owned_drafts(app))/2**20
            status.set(f'Output disk free: {free:.1f} GiB\nUnused drafts from this session: {size:.1f} MiB\nRecovery projects: {len(app.recovery.candidates())}')
        except OSError as e:status.set(str(e))
    def clear():
        if app.busy:status.set('Finish the current operation before cleaning drafts.');return
        files=list(owned_drafts(app))
        if not files:status.set('No unused draft files to remove.');return
        if not ui_polish.confirm(app,'Clear unused drafts','Remove old temporary previews from this session? The latest draft, original recordings, exports and recovery projects are retained.',action='Clear'):return
        for p in files:
            try:p.unlink()
            except OSError:pass
        refresh()
    ttk.Button(page,text='Refresh storage information',command=refresh).pack(fill='x',pady=4)
    ttk.Button(page,text='Clear unused temporary drafts',command=clear).pack(fill='x',pady=4)
    ttk.Button(page,text='Open output folder',command=app.open_folder).pack(fill='x',pady=4)
    ttk.Button(page,text='Open recovery project',command=app.recovery.open).pack(fill='x',pady=4)
    ttk.Label(page,text='Cleanup is limited to Studio-generated temporary drafts in this session. No recordings, exports, projects or update backups are deleted.',wraplength=480).pack(anchor='w',pady=8)
    ttk.Button(footer,text='Close',command=top.destroy).pack(side='right');refresh()

def timeline_controls(app):
    row=ttk.Frame(app.timeline_controls);row.grid(row=1,column=0,columnspan=4,sticky='ew',pady=(4,0));row.columnconfigure(5,weight=1)
    def seek(delta=None,end=False):
        if not app.meta or app.busy:return
        limit=float(app.preview_slider.cget('to'))
        try:t=float(app.vars['preview_time'].get())
        except ValueError:t=0
        app.set_preview_time(limit if end else 0 if delta is None else max(0,min(limit,t+delta)))
    for i,(text,fn) in enumerate([('|‹',lambda:seek()),('−1s',lambda:seek(-1)),('−1f',lambda:seek(-1/60)),('+1f',lambda:seek(1/60)),('+1s',lambda:seek(1)),('›|',lambda:seek(end=True))]):
        ttk.Button(row,text=text,width=4,command=fn).grid(row=0,column=i,sticky='w',padx=2)
    ttk.Button(row,text='Preview at playhead',command=lambda:app.start_job(True)).grid(row=0,column=6,sticky='e',padx=2)

def scroll_text(top,text,sb):
    """Route modal wheel input even when the pointer is over the scrollbar."""
    def wheel(e):
        if e.num==4:amount=-3
        elif e.num==5:amount=3
        else:amount=-max(1,abs(e.delta)//120)*3*(1 if e.delta>0 else -1)
        text.yview_scroll(amount,'units');return 'break'
    for w in (text,sb,top):
        for event in ('<MouseWheel>','<Button-4>','<Button-5>'):w.bind(event,wheel)
    for event,amount in [('<Prior>',-1),('<Next>',1)]:
        def page(e,n=amount):text.yview_scroll(n,'pages');return 'break'
        top.bind(event,page);text.bind(event,page)
    for event,fraction in [('<Control-Home>',0),('<Control-End>',1)]:
        def go(e,f=fraction):text.yview_moveto(f);return 'break'
        top.bind(event,go);text.bind(event,go)
