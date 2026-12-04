"""Tracking dialog: background work only; editor changes require explicit review."""
import json, math, queue, threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk
import tracker132 as tracker
import studio_theme
import ui_polish

class Tracking:
    def __init__(self,app,root):
        self.app=app;self.root=Path(root);self.cache=self.root/'tracking-cache';self.prefs=self.root/'tracking-preferences.json';self.window=None;self.thread=None;self.cancel=threading.Event()
        try:self.preferences=json.loads(self.prefs.read_text(encoding='utf-8'))
        except (OSError,ValueError):self.preferences={}
        if not isinstance(self.preferences,dict):self.preferences={}
    def channel(self):return self.app.vars['channel'].get().strip()
    def options(self,channel=None):return tracker.settings(self.preferences.get(self.channel() if channel is None else channel))
    def remember(self,channel,options):
        self.preferences[channel]=tracker.settings(options);tracker.atomic_json(self.prefs,self.preferences)
    def live_spec(self,options,roi=None):
        a=self.app
        if not a.meta:raise ValueError('Load a clip first.')
        c=a.config_data()
        if Path(c['source']).resolve()!=Path(a.loaded_source).resolve():raise ValueError('Load the recording with Browse first.')
        end=min(float(c['end']),a.meta['duration']) if float(c['end'])<=a.meta['duration']+.05 else float(c['end'])
        if end>a.meta['duration']:raise ValueError('Trim end exceeds the source duration.')
        return tracker.spec(c['source'],c['start'],end,a.meta['width'],a.meta['height'],options,roi)
    def open(self):
        if self.window and self.window.winfo_exists():self.window.lift();return
        if self.app.busy:return
        if self.thread and self.thread.is_alive():self.app.status.set('Previous analysis is still stopping.');return
        a=self.app;self.channel_name=self.channel();opts=self.options(self.channel_name)
        try:self.seed=self.live_spec(opts)
        except (OSError,ValueError) as e:a.status.set(str(e));return
        self.seed_ready=False;self.roi=None;self.result=None;self.raw=None;self.result_spec=None;self.index=0;self.preview_job=None;self.events=queue.Queue();self.running=False
        top=self.window=tk.Toplevel(a);top.title('Smart Tracking — experimental');top.transient(a);top.protocol('WM_DELETE_WINDOW',self.close)
        top.geometry(f'{min(820,a.winfo_screenwidth()-60)}x{min(740,a.winfo_screenheight()-90)}');top.minsize(480,380)
        body=ttk.Frame(top,padding=12);body.pack(fill='both',expand=True)
        footer=ttk.Frame(body);footer.pack(side='bottom',fill='x',pady=(8,0))
        scroll=tk.Canvas(body,highlightthickness=0,bg=studio_theme.palette(a)['bg']);scroll.pack(side='left',fill='both',expand=True)
        sb=ttk.Scrollbar(body,command=scroll.yview);sb.pack(side='right',fill='y');scroll.configure(yscrollcommand=sb.set)
        panel=ttk.Frame(scroll,padding=5);item=scroll.create_window(0,0,anchor='nw',window=panel)
        panel.bind('<Configure>',lambda e:scroll.configure(scrollregion=scroll.bbox('all')))
        scroll.bind('<Configure>',lambda e:scroll.itemconfigure(item,width=e.width))
        top.bind('<MouseWheel>',lambda e:scroll.yview_scroll(-max(1,abs(e.delta)//120)*(1 if e.delta>0 else -1),'units'))
        ttk.Label(panel,text='Select a subject in the first trimmed frame',font=a.heading_font,wraplength=460).pack(anchor='w')
        ttk.Label(panel,text='Drag a tight rectangle around a distinctive, textured part of your character. Analysis is local, with no recognition model or cloud service.',wraplength=460).pack(anchor='w',pady=6)
        self.canvas=tk.Canvas(panel,width=self.seed['w'],height=self.seed['h'],highlightthickness=0,bg='#181818');self.canvas.pack(pady=5)
        self.canvas.bind('<ButtonPress-1>',self.press);self.canvas.bind('<B1-Motion>',self.drag);self.canvas.bind('<ButtonRelease-1>',self.release)
        self.variables={};self.option_widgets=[]
        for label,key,vals in [('Camera smoothing','smoothing',[0,25,50,65,80,95]),('Tracking sensitivity','sensitivity',[0,25,50,60,75,100]),('Tracking zoom','zoom',[1,1.1,1.2,1.5,2,2.5])]:
            row=ttk.Frame(panel);row.pack(fill='x',pady=3);ttk.Label(row,text=label).pack(side='left')
            v=tk.StringVar(master=top,value=str(opts[key]));self.variables[key]=v
            box=ttk.Combobox(row,textvariable=v,values=vals,width=6,state='readonly');box.pack(side='right');self.option_widgets.append(box);box.bind('<<ComboboxSelected>>',lambda e:self.invalidate())
        self.use_cache=tk.BooleanVar(master=top,value=opts['cache'])
        check=ttk.Checkbutton(panel,text='Reuse matching local analysis cache',variable=self.use_cache,command=self.invalidate);check.pack(anchor='w',pady=4);self.option_widgets.append(check)
        remember=ttk.Button(panel,text='Remember settings for '+(self.channel_name or 'no channel'),command=self.save_options);remember.pack(anchor='w',pady=4);self.option_widgets.append(remember)
        self.progress=ttk.Progressbar(panel,maximum=100);self.progress.pack(fill='x',pady=5)
        self.status=tk.StringVar(master=top,value='Loading first frame…');ttk.Label(panel,textvariable=self.status,wraplength=460).pack(anchor='w',pady=5)
        self.preview=tk.Label(panel,bg=studio_theme.palette(a)['bg'],text='Tracking preview appears after analysis.',fg=studio_theme.palette(a)['fg'],font=a.ui_font);self.preview.pack(pady=6)
        self.preview_status=tk.StringVar(master=top);ttk.Label(panel,textvariable=self.preview_status,wraplength=460).pack(anchor='w')
        self.analyze_btn=ttk.Button(footer,text='Analyze clip',style='Primary.TButton',command=self.start,state='disabled');self.analyze_btn.pack(side='left')
        self.cancel_btn=ttk.Button(footer,text='Cancel analysis',command=self.stop,state='disabled');self.cancel_btn.pack(side='left',padx=4)
        self.apply_btn=ttk.Button(footer,text='Apply camera path',command=self.apply,state='disabled');self.apply_btn.pack(side='right')
        ttk.Button(footer,text='Close',command=self.close).pack(side='right',padx=4)
        top.bind('<Escape>',lambda e:self.close());self.run('seed',lambda cancel:tracker.initial_frame(self.seed,cancel))
    def current_options(self):
        return tracker.settings(dict({k:v.get() for k,v in self.variables.items()},cache=self.use_cache.get()))
    def save_options(self):
        try:self.remember(self.channel_name,self.current_options());self.status.set('Tracking preferences saved for '+(self.channel_name or 'no channel')+'.')
        except OSError as e:self.status.set(str(e))
    def invalidate(self):
        if self.preview_job:
            self.window.after_cancel(self.preview_job);self.preview_job=None
        self.result=None;self.raw=None;self.result_spec=None;self.apply_btn.configure(state='disabled');self.preview_status.set('')
        self.preview.configure(image='',text='Analyze to update the tracking preview.')
        if self.roi and not self.running:self.analyze_btn.configure(state='normal')
    def coords(self,e):
        return max(0,min(self.seed['w'],e.x)),max(0,min(self.seed['h'],e.y))
    def press(self,e):
        if self.running or not self.seed_ready:return
        self.anchor=self.coords(e);self.canvas.delete('selection');self.canvas.create_rectangle(*self.anchor,*self.anchor,outline='#ec4c89',width=2,tags='selection')
    def drag(self,e):
        if not self.running and hasattr(self,'anchor'):self.canvas.coords('selection',*self.anchor,*self.coords(e))
    def release(self,e):
        if self.running or not hasattr(self,'anchor'):return
        x,y=self.coords(e);a,b=self.anchor;del self.anchor
        if abs(x-a)<8 or abs(y-b)<8:self.status.set('Drag a box at least 8 × 8 pixels.');self.roi=None;self.analyze_btn.configure(state='disabled');self.invalidate();return
        w,h=self.seed['w'],self.seed['h'];self.roi=[min(x,a)/w,min(y,b)/h,max(x,a)/w,max(y,b)/h];self.invalidate();self.status.set('Subject selected. Analyze clip to generate the preview.')
    def run(self,kind,fn):
        self.cancel=threading.Event();cancel=self.cancel;events=self.events;self.running=True
        for w in self.option_widgets:w.state(['disabled'])
        self.cancel_btn.configure(state='normal');self.analyze_btn.configure(state='disabled');self.apply_btn.configure(state='disabled')
        def work():
            try:events.put(('done',kind,fn(cancel)))
            except tracker.Cancelled:events.put(('cancel',kind,None))
            except Exception as e:events.put(('error',kind,str(e)))
        self.thread=threading.Thread(target=work,daemon=True);self.thread.start();self.poll()
    def start(self):
        if self.running or not self.roi:return
        try:
            s=self.live_spec(self.current_options(),self.roi)
            if any(s[k]!=self.seed[k] for k in ('path','size','mtime','start','end','w','h')):raise ValueError('Clip or trim changed. Close tracking and open it again.')
        except (OSError,ValueError) as e:self.status.set(str(e));return
        self.invalidate();self.result_spec=s;self.progress.configure(value=0);self.status.set('Analyzing selected subject…')
        events=self.events;cache=self.cache
        def work(cancel):
            tracker.verify_source(s)
            hit=tracker.load_cache(cache,s) if s['options']['cache'] else None
            if cancel.is_set():raise tracker.Cancelled()
            if hit:return (*hit,True)
            result,raw=tracker.analyze(s,cancel,lambda p:events.put(('progress',None,p)))
            if cancel.is_set():raise tracker.Cancelled()
            if s['options']['cache']:
                try:tracker.save_cache(cache,s,result,raw)
                except OSError:pass
            return result,raw,False
        self.run('analysis',work)
    def stop(self):
        self.cancel.set();self.status.set('Cancelling analysis…')
    def poll(self):
        if not self.window or not self.window.winfo_exists():return
        try:
            while True:
                event,kind,data=self.events.get_nowait()
                if event=='progress':self.progress.configure(value=data);continue
                self.running=False
                for w in self.option_widgets:w.state(['!disabled'])
                self.cancel_btn.configure(state='disabled')
                if self.roi:self.analyze_btn.configure(state='normal')
                if event=='cancel':self.status.set('Cancelled. No changes applied.')
                elif event=='error':self.status.set(data)
                elif kind=='seed':
                    self.seed_ready=True;self.seed_image=tk.PhotoImage(master=self.window,data=f"P6\n{self.seed['w']} {self.seed['h']}\n255\n".encode()+data,format='PPM');self.canvas.create_image(0,0,image=self.seed_image,anchor='nw');self.status.set('Drag a subject box on the frame.')
                else:
                    self.result,self.raw,cached=data;self.progress.configure(value=100);self.index=0
                    uncertain=self.result['uncertain'];suffix=' (cached)' if cached else ''
                    if uncertain:self.status.set(f"Tracking uncertain at {uncertain[0]:.1f}s; {len(uncertain)} uncertain samples. Subject estimate held on uncertain frames. Select a different subject or use manual focus. Preview only."+suffix)
                    else:self.status.set('Tracking preview ready. Review before applying.'+suffix);self.apply_btn.configure(state='normal')
                    self.play()
        except queue.Empty:pass
        if self.running:self.window.after(80,self.poll)
    def play(self):
        if not self.raw or not self.result or not self.window:return
        n=self.result['frames'];i=self.index%n;size=tracker.PW*tracker.PH*3
        self.photo=tk.PhotoImage(master=self.window,data=f'P6\n{tracker.PW} {tracker.PH}\n255\n'.encode()+self.raw[i*size:(i+1)*size],format='PPM').zoom(2)
        self.preview.configure(image=self.photo,text='')
        self.preview_status.set(f"{i/tracker.RATE:.1f} / {self.result['duration']:.1f}s • "+('Uncertain — subject estimate held' if round(i/tracker.RATE,3) in self.result['uncertain'] else 'Tracking preview')+' • silent, before effects')
        self.index+=1;self.preview_job=self.window.after(1000//tracker.RATE,self.play)
    def apply(self):
        if not self.result or not self.result_spec or self.result['uncertain'] or self.running or self.app.busy:return
        a=self.app;s=self.result_spec
        try:
            if self.live_spec(s['options'],s['roi'])!=s:raise ValueError('Clip or trim changed. Analyze again.')
            if self.current_options()!=s['options'] or self.roi!=s['roi']:raise ValueError('Tracking settings changed. Analyze again.')
            points=self.result['points'];c=a.config_data()
            c.update(zoom_on=True,zoom_start='0',zoom_end=str(self.result['duration']),zoom_factor=str(self.result['zoom']),zoom_x=str(points[0][1]),zoom_y=str(points[0][2]),zoom_x_end=str(points[-1][1]),zoom_y_end=str(points[-1][2]),focus_points=points[1:-1])
            from shorts_engine import plan
            plan(c,a.meta)
            if not ui_polish.confirm(a,'Apply tracking path','Replace the current zoom region and focus keyframes with this full-trim camera path? Other edits are retained.',action='Apply'):return
            a.record_history();a.restore(c);a.record_history();a.status.set('Tracking path applied. Preview the actual edit before export.');self.close()
        except (OSError,ValueError) as e:self.status.set(str(e))
    def close(self):
        self.cancel.set()
        if self.window:
            if self.preview_job:
                try:self.window.after_cancel(self.preview_job)
                except tk.TclError:pass
            self.window.destroy();self.window=None;self.preview_job=None
        self.raw=None
    def clear_cache(self):
        if self.thread and self.thread.is_alive():self.app.status.set('Finish or cancel tracking analysis first.');return
        if not ui_polish.confirm(self.app,'Clear tracking cache','Remove only generated tracking analyses and previews? Original videos and saved projects are retained.',action='Clear'):return
        for p in tracker.cache_files(self.cache):
            try:p.unlink()
            except OSError:pass
        self.app.status.set('Tracking cache cleared.')
