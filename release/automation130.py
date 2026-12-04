"""Local replay discovery and sequential batch rendering. No external dependencies."""
import copy, json, os, queue, re, threading, time, uuid, tempfile
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog
import shorts_engine as engine
import channel_presets
import studio_theme

VIDEO={'.mp4','.mkv','.mov','.webm','.avi','.flv','.m4v'}
LIMIT=1000
QUEUE_LIMIT=300

def key(path):
    return os.path.normcase(str(Path(path).resolve()))

def signature(path):
    s=Path(path).stat()
    return [s.st_size,s.st_mtime_ns]

def inside(path,root):
    try:Path(path).resolve().relative_to(Path(root).resolve());return True
    except ValueError:return False

def entry(path):
    p=Path(path).resolve()
    if not p.is_file() or p.suffix.lower() not in VIDEO:raise ValueError('Choose a supported video file.')
    return {'path':str(p),'signature':signature(p)}

class Detector:
    def __init__(self,settle=4):
        self.settle=settle;self.folder=None;self.observed={}
    def scan(self,folder,excluded,now=None):
        now=time.monotonic() if now is None else now
        folder=Path(folder).resolve()
        if self.folder!=folder:self.folder=folder;self.observed={}
        if not folder.is_dir():raise ValueError('Watched replay folder is unavailable.')
        if any(inside(folder,x) for x in excluded):raise ValueError('Choose a replay folder separate from the export folder.')
        found={};ready=[]
        with os.scandir(folder) as files:
            for f in files:
                try:
                    if not f.is_file(follow_symlinks=False) or Path(f.name).suffix.lower() not in VIDEO or f.name.startswith('.'):continue
                    p=Path(f.path)
                    if any(inside(p,x) for x in excluded):continue
                    st=f.stat(follow_symlinks=False);sig=[st.st_size,st.st_mtime_ns]
                    if not sig[0]:continue
                    resolved=str(p.resolve());k=os.path.normcase(resolved);old=self.observed.get(k)
                    first=old[1] if old and old[0]==sig else now
                    found[k]=(sig,first)
                    if now-first>=self.settle and time.time_ns()-sig[1]>=int(self.settle*1e9):
                        ready.append({'path':resolved,'signature':sig})
                except (OSError,ValueError):continue
        self.observed=found
        return sorted(ready,key=lambda v:v['signature'][1],reverse=True)[:LIMIT]

def batch_config(template,path,seconds,meta):
    c=copy.deepcopy(template);duration=meta['duration']
    c.update(source=str(path),start=f'{max(0,duration-seconds):.6f}',end=f'{duration:.6f}',preview_time='0',
             zoom_on=False,slow_on=False,focus_points=[],captions='',builtin='None',sfx='')
    return c

def atomic_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.automation-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:Path(tmp).unlink(missing_ok=True)

def execute(job,renderer=None):
    renderer=renderer or engine.render
    c=copy.deepcopy(job['config']);p=Path(c['source'])
    if signature(p)!=job['signature']:raise ValueError('Recording changed since it was queued. Add it again.')
    if job['mode']=='batch':c=batch_config(c,p,job['seconds'],engine.probe(p))
    folder=channel_presets.export_folder(c['folder'],c['channel']).resolve()
    folder.mkdir(parents=True,exist_ok=True)
    stem=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',p.stem).strip(' .')[:70] or 'clip'
    token=uuid.uuid4().hex;out=folder/f'WEHAT_{stem}_{token[:12]}.mp4';partial=folder/f'.wehat-{token}.partial.mp4'
    if out.exists() or partial.exists():raise FileExistsError('Output collision; retry the job.')
    try:
        renderer(c,partial)
        if not partial.is_file() or partial.stat().st_size==0:raise ValueError('Renderer did not produce a video.')
        if signature(p)!=job['signature']:raise ValueError('Recording changed during export; retry once it is finished.')
        if out.exists():raise FileExistsError('Output collision; retry the job.')
        os.replace(partial,out)
        return str(out)
    finally:partial.unlink(missing_ok=True)

class Automation:
    def __init__(self,app,parent,state_path):
        self.app=app;self.parent=parent;self.path=Path(state_path);self.detector=Detector();self.events=queue.Queue();self.scanning=False;self.next_scan=0;self.running=False;self.stop_requested=False;self.current=None;self.closed=False;self.poll_id=None
        try:data=json.loads(self.path.read_text(encoding='utf-8'))
        except (OSError,ValueError):data={}
        if not isinstance(data,dict):data={}
        self.clips={};self.jobs=[];self.ignored=data.get('ignored',{}) if isinstance(data.get('ignored',{}),dict) else {}
        for item in data.get('clips',[])[:LIMIT]:
            if isinstance(item,dict) and isinstance(item.get('path'),str) and isinstance(item.get('signature'),list):
                self.clips[key(item['path'])]=item
        for item in data.get('jobs',[])[:QUEUE_LIMIT]:
            if isinstance(item,dict) and isinstance(item.get('config'),dict) and isinstance(item.get('id'),str):
                if item.get('status')=='Rendering':item['status']='Interrupted';item['error']='Studio closed during export. Retry manually.'
                self.jobs.append(item)
        self.folder=tk.StringVar(master=app,value=data.get('watch_folder',''))
        self.enabled=tk.BooleanVar(master=app,value=bool(data.get('watch_enabled',False)))
        self.seconds=tk.StringVar(master=app,value=str(data.get('batch_seconds','25')))
        self.watch_status=tk.StringVar(master=app,value='Automatic import is off.')
        self.queue_status=tk.StringVar(master=app,value='No queue running.')
        self.build();self.refresh_library();self.refresh_queue();self.poll()
    def build(self):
        p=self.parent
        ttk.Label(p,text='Replay library',font=self.app.heading_font).grid(row=0,column=0,columnspan=3,sticky='w')
        ttk.Label(p,text='Replay folder').grid(row=1,column=0,sticky='w',pady=4)
        ttk.Entry(p,textvariable=self.folder,width=8).grid(row=1,column=1,sticky='ew',pady=4)
        ttk.Button(p,text='Browse',command=self.browse).grid(row=1,column=2,padx=4)
        ttk.Checkbutton(p,text='Automatically import finished recordings',variable=self.enabled,command=self.watch_changed).grid(row=2,column=0,columnspan=3,sticky='w',pady=4)
        ttk.Label(p,textvariable=self.watch_status,style='Hint.TLabel',wraplength=460).grid(row=3,column=0,columnspan=3,sticky='w',pady=4)
        self.library=self.tree(p,4,('clip','size'),('Recording','Size'),(210,85),7)
        b=ttk.Frame(p);b.grid(row=5,column=0,columnspan=3,sticky='ew',pady=5)
        for label,cb in [('Add files',self.add_files),('Open clip',self.open_clip),('Remove',self.remove_clips)]:
            ttk.Button(b,text=label,command=cb).pack(side='left',padx=(0,4))
        self.library.bind('<Double-1>',lambda e:self.open_clip())
        b=ttk.Frame(p);b.grid(row=6,column=0,columnspan=3,sticky='ew',pady=4)
        ttk.Label(b,text='Batch: last').pack(side='left');ttk.Entry(b,textvariable=self.seconds,width=5).pack(side='left',padx=4);ttk.Label(b,text='seconds').pack(side='left')
        ttk.Button(b,text='Queue selected',command=self.add_batch).pack(side='right')
        self.app.hint(p,7,'Batch uses the current channel, crop, caption style, hook and music. Timed captions, sound effects, zoom and slow motion are reset for each replay. Original files stay untouched. Select Queue edit to preserve every current edit.')
        ttk.Separator(p).grid(row=8,column=0,columnspan=3,sticky='ew',pady=8)
        ttk.Label(p,text='Export queue',font=self.app.heading_font).grid(row=9,column=0,columnspan=3,sticky='w')
        self.table=self.tree(p,10,('clip','status'),('Recording','Status'),(210,110),6)
        b=ttk.Frame(p);b.grid(row=11,column=0,columnspan=3,sticky='ew',pady=5)
        ttk.Button(b,text='Queue edit',command=self.add_current).pack(side='left',padx=(0,4))
        ttk.Button(b,text='Start',style='Primary.TButton',command=self.start).pack(side='left',padx=4)
        ttk.Button(b,text='Stop after clip',command=self.stop).pack(side='left',padx=4)
        b=ttk.Frame(p);b.grid(row=12,column=0,columnspan=3,sticky='ew',pady=5)
        for label,cb in [('Retry',self.retry),('Remove',self.remove_jobs),('Clear finished',self.clear_finished)]:
            ttk.Button(b,text=label,command=cb).pack(side='left',padx=(0,4))
        self.progress=ttk.Progressbar(p,mode='determinate');self.progress.grid(row=13,column=0,columnspan=3,sticky='ew',pady=5)
        ttk.Label(p,textvariable=self.queue_status,wraplength=460).grid(row=14,column=0,columnspan=3,sticky='w')
        self.detail=tk.StringVar(master=self.app,value='Select a queue item for its output path or error.')
        ttk.Label(p,textvariable=self.detail,style='Hint.TLabel',wraplength=460).grid(row=15,column=0,columnspan=3,sticky='w',pady=5)
        self.table.bind('<<TreeviewSelect>>',self.show_detail)
    def tree(self,parent,row,cols,labels,widths,height):
        host=ttk.Frame(parent);host.grid(row=row,column=0,columnspan=3,sticky='ew',pady=4);host.columnconfigure(0,weight=1);host.rowconfigure(0,weight=1)
        t=ttk.Treeview(host,columns=cols,show='headings',selectmode='extended',height=height)
        for col,label,w in zip(cols,labels,widths):t.heading(col,text=label);t.column(col,width=w,minwidth=60,stretch=col==cols[0])
        t.grid(row=0,column=0,sticky='nsew');sb=ttk.Scrollbar(host,command=t.yview);sb.grid(row=0,column=1,sticky='ns');t.configure(yscrollcommand=sb.set)
        return t
    def theme(self):
        p=studio_theme.palette(self.app);s=ttk.Style(self.app);s.configure('Treeview',background=p['field'],fieldbackground=p['field'],foreground=p['fg'],font=self.app.ui_font,rowheight=max(26,self.app.ui_font.metrics('linespace')+9))
        s.configure('Treeview.Heading',background=p['surface'],foreground=p['fg'],font=self.app.bold_font);s.map('Treeview',background=[('selected',p['hover'])],foreground=[('selected',p['fg'])])
    def save(self):
        try:atomic_json(self.path,{'watch_folder':self.folder.get(),'watch_enabled':self.enabled.get(),'batch_seconds':self.seconds.get(),'clips':list(self.clips.values()),'jobs':self.jobs,'ignored':self.ignored})
        except (OSError,ValueError) as e:self.app.status.set('Automation settings not saved: '+str(e))
    def browse(self):
        p=filedialog.askdirectory(parent=self.app,initialdir=self.folder.get() or str(Path.home()))
        if p:self.folder.set(p);self.watch_changed()
    def watch_changed(self):
        self.next_scan=0;self.save()
        self.watch_status.set('Watching for finished files…' if self.enabled.get() else 'Automatic import is off.')
    def add_entries(self,items):
        changed=False
        for item in items:
            k=os.path.normcase(item['path'])
            if self.ignored.get(k)==item['signature']:continue
            self.ignored.pop(k,None)
            if self.clips.get(k)!=item:self.clips[k]=item;changed=True
        if changed:
            if len(self.clips)>LIMIT:self.clips=dict(sorted(self.clips.items(),key=lambda x:x[1]['signature'][1],reverse=True)[:LIMIT])
            self.refresh_library();self.save()
    def refresh_library(self):
        selected=self.library.selection();self.library.delete(*self.library.get_children());self.library_ids={}
        for i,(k,item) in enumerate(sorted(self.clips.items(),key=lambda x:x[1]['signature'][1],reverse=True)):
            # Use path keys as stable IDs to preserve multi-selection after scans.
            self.library.insert('', 'end',iid=k,values=(Path(item['path']).name,f"{item['signature'][0]/1048576:.1f} MB"));self.library_ids[k]=item
        self.library.selection_set([x for x in selected if self.library.exists(x)])
    def add_files(self):
        paths=filedialog.askopenfilenames(parent=self.app,filetypes=[('Video files',' '.join('*'+x for x in sorted(VIDEO)))])
        items=[]
        for path in paths:
            try:
                item=entry(path);self.ignored.pop(key(item['path']),None);items.append(item)
            except (OSError,ValueError) as e:self.watch_status.set(str(e))
        self.add_entries(items)
    def open_clip(self):
        selected=self.library.selection()
        if not selected or self.app.busy:return
        item=self.clips[selected[0]];self.app.load_source(item['path']);self.app.nb.select(0)
    def remove_clips(self):
        for k in self.library.selection():
            item=self.clips.pop(k,None)
            if item:self.ignored[k]=item['signature']
        if len(self.ignored)>LIMIT:self.ignored=dict(list(self.ignored.items())[-LIMIT:])
        self.refresh_library();self.save()
        self.watch_status.set('Removed from library only. Add files to restore a removed recording.')
    def enqueue(self,cfg,mode='edit',seconds=25):
        if self.folder.get().strip() and inside(channel_presets.export_folder(cfg['folder'],cfg['channel']),self.folder.get().strip()):raise ValueError('Choose an output folder outside the watched replay folder.')
        if len(self.jobs)>=QUEUE_LIMIT:raise ValueError('Queue limit reached. Clear completed jobs first.')
        item=entry(cfg['source']);cfg=dict(cfg,source=item['path']);job={'id':uuid.uuid4().hex,'config':copy.deepcopy(cfg),'signature':item['signature'],'mode':mode,'seconds':seconds,'status':'Queued','error':'','output':''}
        self.jobs.append(job)
    def add_current(self):
        if self.app.busy:return
        try:
            cfg=self.app.config_data()
            if not cfg.get('source'):raise ValueError('Load a clip before queuing the current edit.')
            self.enqueue(cfg);self.refresh_queue();self.save()
        except (OSError,ValueError) as e:self.queue_status.set(str(e))
    def add_batch(self):
        if self.app.busy:return
        try:
            seconds=float(self.seconds.get())
            if not 0.25<=seconds<=180:raise ValueError('Batch duration must be between 0.25 and 180 seconds.')
            selected=self.library.selection()
            if not selected:raise ValueError('Select one or more recordings first.')
            cfg=self.app.config_data()
            for k in selected:
                c=dict(cfg,source=self.clips[k]['path']);self.enqueue(c,'batch',seconds)
            self.queue_status.set(f'Added {len(selected)} replay(s). Start the queue when ready.')
        except (OSError,ValueError) as e:self.queue_status.set(str(e))
        finally:self.refresh_queue();self.save()
    def refresh_queue(self):
        selected=self.table.selection();self.table.delete(*self.table.get_children())
        for j in self.jobs:self.table.insert('', 'end',iid=j['id'],values=(Path(j['config'].get('source','')).name,j['status']))
        self.table.selection_set([x for x in selected if self.table.exists(x)])
        finished=sum(j['status'] in ('Completed','Failed','Interrupted') for j in self.jobs)
        self.progress.configure(maximum=max(1,len(self.jobs)),value=finished);self.show_detail()
    def show_detail(self,*_):
        ids=self.table.selection();j=next((x for x in self.jobs if x['id'] in ids),None)
        self.detail.set((j.get('error') or j.get('output') or j['config']['source']) if j else 'Select a queue item for its output path or error.')
    def retry(self):
        if self.running:return
        ids=self.table.selection()
        for j in self.jobs:
            if j['id'] in ids and j['status'] in ('Failed','Interrupted'):
                j.update(status='Queued',error='',output='')
        self.refresh_queue();self.save()
    def remove_jobs(self):
        if self.running:return
        ids=self.table.selection();self.jobs=[j for j in self.jobs if j['id'] not in ids];self.refresh_queue();self.save()
    def clear_finished(self):
        if self.running:return
        self.jobs=[j for j in self.jobs if j['status']=='Queued'];self.refresh_queue();self.save()
    def start(self):
        if self.app.busy or self.running:return
        if not any(j['status']=='Queued' for j in self.jobs):self.queue_status.set('No queued exports.');return
        self.running=True;self.stop_requested=False;self.app.busy=True;self.app.bar.start(12)
        for b in (self.app.preview_button,self.app.draft_button,self.app.export_button):b.configure(state='disabled')
        self.next_job()
    def stop(self):
        if self.running:self.stop_requested=True;self.queue_status.set('Stopping after the current export finishes.')
    def next_job(self):
        j=next((x for x in self.jobs if x['status']=='Queued'),None)
        if self.stop_requested or j is None:
            self.running=False;self.current=None;self.app.busy=False;self.app.bar.stop()
            for b in (self.app.preview_button,self.app.draft_button,self.app.export_button):b.configure(state='normal')
            self.queue_status.set('Queue paused.' if self.stop_requested else 'Queue finished. Review each export before uploading.');self.app.status.set(self.queue_status.get());self.save();return
        self.current=j['id'];j['status']='Rendering';self.queue_status.set('Rendering '+Path(j['config']['source']).name+' …');self.app.status.set(self.queue_status.get());self.refresh_queue();self.save()
        work=copy.deepcopy(j)
        def worker():
            try:self.events.put(('done',work['id'],True,execute(work)))
            except Exception as e:self.events.put(('done',work['id'],False,str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def scan_now(self):
        folder=self.folder.get().strip()
        if not folder:self.watch_status.set('Choose a replay folder first.');return
        self.scanning=True;excluded=[self.app.vars['folder'].get()] if self.app.vars['folder'].get() else []
        def worker():
            try:self.events.put(('scan',folder,True,self.detector.scan(folder,excluded)))
            except Exception as e:self.events.put(('scan',folder,False,str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        if self.closed:return
        try:
            while True:
                kind,ident,ok,result=self.events.get_nowait()
                if kind=='scan':
                    self.scanning=False
                    if self.enabled.get() and ident==self.folder.get().strip():
                        if ok:self.add_entries(result);self.watch_status.set(f'Watching • {len(self.clips)} recording(s) in library.')
                        else:self.watch_status.set(result)
                else:
                    j=next(x for x in self.jobs if x['id']==ident);j['status']='Completed' if ok else 'Failed';j['output']=result if ok else '';j['error']='' if ok else result
                    self.refresh_queue();self.save();self.next_job()
        except queue.Empty:pass
        if self.enabled.get() and not self.scanning and time.monotonic()>=self.next_scan:
            self.next_scan=time.monotonic()+2;self.scan_now()
        self.poll_id=self.app.after(200,self.poll)
    def close(self):
        self.closed=True
        if self.poll_id is not None:self.app.after_cancel(self.poll_id)
        self.save()
