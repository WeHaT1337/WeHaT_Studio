"""Development foundation for 1.2.7: local recovery, shortcuts, timeline scrubbing."""
import json, os, tempfile, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk


class Recovery:
    """Keep recovery separate from saved projects. Never overwrite another session."""
    def __init__(self, app, directory, version, delay=1500):
        self.app=app;self.directory=Path(directory);self.version=version;self.delay=delay
        self.path=None;self.job=None;self.last=None
        self.new_session()
    def new_session(self):
        self.path=None;self.last=None
        self.stamp=time.strftime('%Y%m%d-%H%M%S')+f'-{os.getpid()}-{time.time_ns()}'
    def changed(self):
        if self.job is not None:self.app.after_cancel(self.job)
        self.job=self.app.after(self.delay,self.safe_flush)
    def flush(self,force=False):
        if self.job is not None:
            self.app.after_cancel(self.job);self.job=None
        if not force and not self.app.auto_recovery.get():return
        cfg=self.app.config_data()
        if not cfg.get('source') or cfg==self.last:return
        self.directory.mkdir(parents=True,exist_ok=True)
        if self.path is None:self.path=self.directory/f'{self.stamp}.rssproject'
        fd,name=tempfile.mkstemp(prefix='.autosave-',dir=self.directory)
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as f:
                json.dump({'version':self.version,'settings':cfg},f,ensure_ascii=False,indent=2)
                f.flush();os.fsync(f.fileno())
            os.replace(name,self.path);self.last=cfg
        finally:Path(name).unlink(missing_ok=True)
    def safe_flush(self):
        try:self.flush()
        except OSError as exc:self.app.status.set('Recovery save failed: '+str(exc))
    def candidates(self):
        if not self.directory.is_dir():return []
        return sorted((p for p in self.directory.glob('*.rssproject') if p.is_file()),key=lambda p:p.stat().st_mtime,reverse=True)
    def open(self):
        from tkinter import filedialog
        from ui_polish import confirm
        if self.app.busy:return
        try:
            if not self.candidates():self.app.status.set('No local recovery projects found.');return
            name=filedialog.askopenfilename(parent=self.app,initialdir=str(self.directory),filetypes=[('Recovery project','*.rssproject')])
            if not name:return
            cfg=json.loads(Path(name).read_text(encoding='utf-8'))['settings']
            if not confirm(self.app,'Recover project','Restore this editing session? The current session will be saved separately before restoring.',action='Restore'):return
            self.flush(force=True);self.new_session();self.app.restore(cfg);self.app.record_history();self.app.status.set('Recovered: '+name)
        except Exception as exc:self.app.status.set('Could not recover session: '+str(exc))


def bind_shortcuts(app):
    # Avoid stealing Ctrl+Z/Y from entry and text widgets. Do not affect other dialogs.
    editing={'Entry','TEntry','TCombobox','Text','Spinbox','TSpinbox'}
    def wrap(fn,protect_text=False):
        def invoke(event):
            if event.widget.winfo_toplevel()!=app or app.busy:return
            if protect_text and event.widget.winfo_class() in editing:return
            fn();return 'break'
        return invoke
    for seq,fn,protect in [('<Control-o>',app.load_project,False),('<Control-s>',app.save_project,False),('<Control-z>',app.undo,True),('<Control-y>',app.redo,True),('<Control-Shift-Z>',app.redo,True),('<F5>',lambda:app.start_job(True),False),('<Control-Shift-E>',lambda:app.start_job(False),False)]:
        app.bind(seq,wrap(fn,protect),add='+')
    for i in range(len(app.tabs)):app.bind(f'<Alt-Key-{i+1}>',wrap(lambda i=i:app.nb.select(i)),add='+')
    app.timeline.configure(takefocus=True)
    def step(event,seconds):
        if not app.meta or app.busy:return 'break'
        try:t=float(app.vars['preview_time'].get())
        except ValueError:t=0
        end=float(app.preview_slider.cget('to'));app.set_preview_time(max(0,min(end,t+seconds)));return 'break'
    for seq,delta in [('<Left>',-1/60),('<Right>',1/60),('<Shift-Left>',-1),('<Shift-Right>',1)]:app.timeline.bind(seq,lambda e,d=delta:step(e,d))
    app.timeline.bind('<Return>',wrap(lambda:app.start_job(True)))


def move_playhead(app):
    """Update only the existing playhead and time label; no rebuilding the lanes."""
    state=getattr(app,'_timeline_state',None)
    if state is None:return
    d,left,span,top,height,zoom,slow=state
    try:t=max(0,min(d,float(app.vars['preview_time'].get())))
    except ValueError:return
    x=left+(t/d)*span
    app.timeline.coords('playhead',x,top,x,height-2)
    app.timeline_label.set(f'{t:.2f} / {d:.2f}s  •  Zoom {"ON" if zoom else "OFF"}   •   Slow {"ON" if slow else "OFF"}')
