"""Assemble Beta 3 from verified Beta 2. Keep stable updater and shared AI runtime untouched."""
import hashlib,sys,zipfile,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE='d89de4e79f4cad4ec9bf5e45dc1dbbafcb06230bdf7b8960c5bc79d94531fead'
OLD='WEHAT_Studio_1.4.0_Beta_2';NEW='WEHAT_Studio_1.4.0_Beta_3'
def replace(s,a,b):
    if s.count(a)!=1:raise ValueError(('Unexpected Beta 2 source',a[:140],s.count(a)))
    return s.replace(a,b,1)
def build(source,stage,out):
    source,stage,out=map(Path,(source,stage,out))
    assert hashlib.sha256(source.read_bytes()).hexdigest()==BASE
    root=stage/NEW;root.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(source) as z:
        for i in z.infolist():
            if i.is_dir():continue
            p=Path(i.filename)
            if p.is_absolute() or p.parts[0]!=OLD or '..' in p.parts or len(p.parts)<2:raise ValueError('Unsafe archive entry')
            dest=root.joinpath(*p.parts[1:]);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(i))
    shutil.copyfile(HERE/'bridge_beta3.py',root/'bridge_beta3.py')
    def patch(name,fn):
        p=root/name;p.write_text(fn(p.read_text(encoding='utf-8')),encoding='utf-8')
    def tracker(s):
        s=replace(s,'VERSION=5','VERSION=6')
        s=replace(s,'RATE=10','RATE=10\nRATES=(10,20,30)\nMAX_SAMPLES=600')
        s=replace(s,'deadzone=12)','deadzone=12,rate=10,backfill=True)')
        s=replace(s,"    return out\n\ndef validate_box","    try:out['rate']=int(value.get('rate',10))\n    except (ValueError,TypeError):out['rate']=10\n    if out['rate'] not in RATES:out['rate']=10\n    out['backfill']=bool(value.get('backfill',True))\n    return out\n\ndef sample_rate(s):return s['options'].get('rate',RATE)\n\ndef validate_box")
        s=replace(s,"    count=max(1,math.ceil((s['end']-s['start'])*RATE))","    count=max(1,math.ceil((s['end']-s['start'])*opt['rate']-1e-8))\n    if count>MAX_SAMPLES:raise ValueError(f\"At {opt['rate']} FPS, select at most {MAX_SAMPLES/opt['rate']:.0f} seconds to keep memory bounded.\")")
        s=replace(s,"z.getinfo('result.json').file_size>512000","z.getinfo('result.json').file_size>32*1024*1024")
        s=replace(s,"        os.utime(p,None);return result,raw","        if result.get('sample_rate')!=sample_rate(s):return None\n        thumbs=result.get('review_sources',[])\n        if len(thumbs)!=n or any(not isinstance(x,str) or len(x)>45000 for x in thumbs):return None\n        os.utime(p,None);return result,raw")
        s=replace(s,"fps={RATE}","fps={sample_rate(s)}")
        a=s.index('def camera_path(');b=s.index('def apply_config(',a)
        part=s[a:b]
        part=part.replace("    maxwidth=max", "    rate=options.get('rate',RATE)\n    maxwidth=max",1)
        part=part.replace("alpha=max(.12,1-options['smoothing']*.009)","alpha=1-(1-max(.12,1-options['smoothing']*.009))**(10/rate)")
        part=part.replace("i/RATE","i/rate")
        part=part.replace("count=max(1,math.ceil(duration*RATE));matcher","rate=sample_rate(s);count=max(1,math.ceil(duration*rate-1e-8));matcher")
        part=part.replace("math.floor(duration*RATE)","math.floor(duration*rate+1e-8)")
        part=part.replace("'selection':opt['mode']}","'selection':opt['mode'],'sample_rate':rate,'analysis_resolution':[w,h]}")
        part=part.replace("make_preview(s,points,zoom,len(boxes),cancel,progress)","make_preview(s,points,zoom,len(boxes),cancel,progress,result)")
        part=part.replace("def make_preview(s,points,zoom,count,cancel,progress):","def make_preview(s,points,zoom,count,cancel,progress,result=None):\n    import base64\n    rate=sample_rate(s);thumbs=[]")
        part=part.replace("        mx=grid_x*", """        if result is not None:
            sw=min(480,w);sh=max(1,round(h*sw/w))
            thumb=cv.resize(image,(sw,sh),interpolation=cv.INTER_AREA)
            ok,jpeg=cv.imencode('.jpg',cv.cvtColor(thumb,cv.COLOR_RGB2BGR),[cv.IMWRITE_JPEG_QUALITY,65])
            if ok and len(jpeg)>33000:ok,jpeg=cv.imencode('.jpg',cv.cvtColor(thumb,cv.COLOR_RGB2BGR),[cv.IMWRITE_JPEG_QUALITY,40])
            if ok and len(jpeg)>33000:
                tiny=cv.resize(thumb,(max(1,sw//2),max(1,sh//2)),interpolation=cv.INTER_AREA);ok,jpeg=cv.imencode('.jpg',cv.cvtColor(tiny,cv.COLOR_RGB2BGR),[cv.IMWRITE_JPEG_QUALITY,40])
            if not ok or len(jpeg)>33000:raise ValueError('Source preview exceeds safe thumbnail size.')
            thumbs.append(base64.b64encode(jpeg).decode('ascii'))
        mx=grid_x*""")
        part=part.replace("    return bytes(raw)","    if result is not None:result['review_sources']=thumbs\n    return bytes(raw)")
        return s[:a]+part+s[b:]
    patch('tracking140.py',tracker)
    def identity(s):
        s=replace(s,'def __init__(self,w,h,sensitivity):','def __init__(self,w,h,sensitivity,rate=10):')
        s=replace(s,'self.sensitivity=sensitivity','self.sensitivity=sensitivity;self.max_gap=min(24,round(MAX_GAP*rate/10));self.rate=rate')
        s=replace(s,"        if not .25<=ratio<=4:return self.reject('mask area changed abruptly')","")
        s=replace(s,"        continuous=iou>=.22 or predicted<=max(5,size*.30)","""        continuous=iou>=.22 or predicted<=max(5,size*.30)
        edge=lambda b:b[0]<=2 or b[1]<=2 or b[0]+b[2]>=self.w-2 or b[1]+b[3]>=self.h-2
        partial=edge(box) or edge(self.last)
        # Allow clipped masks to shrink only with strong appearance and motion continuity.
        if not .25<=ratio<=4:
            if not (partial and continuous and anchor<=.40 and gallery<=.35 and .10<=ratio<=10):
                return self.reject('partial subject area changed' if partial else 'mask area changed abruptly')""")
        s=replace(s,"if self.misses>MAX_GAP:","if self.misses>self.max_gap:")
        s=replace(s,"if continuous and anchor<=.48 and recent<=.32:","if not partial and continuous and anchor<=.48 and recent<=.32:")
        s=replace(s,"elif anchor<=.32:self.recent=hist.copy()","elif not partial and anchor<=.32:self.recent=hist.copy()")
        return s
    patch('identity_beta2.py',identity)
    def sam(s):
        s=replace(s,'from identity_beta2 import Guard as AdaptiveGuard, MAX_GAP','from identity_beta2 import Guard as AdaptiveGuard, MAX_GAP\nimport bridge_beta3')
        s=replace(s,"    count=max(1,math.ceil(duration*tr.RATE));opts=s['options'];","    rate=tr.sample_rate(s);count=max(1,math.ceil(duration*rate-1e-8));opts=s['options'];")
        s=replace(s,"guard=AdaptiveGuard(w,h,opts['sensitivity']);","guard=AdaptiveGuard(w,h,opts['sensitivity'],rate);")
        s=replace(s,'last_box=roi;batch=[];index=0','last_box=roi;batch=[];index=0;bridged=[];partial=[];mask_diagnostics={}')
        s=replace(s,"        box,reason=guard.accept(image,mask,manual,cut)","""        box,reason=guard.accept(image,mask,manual,cut)
        sample=round(len(boxes)/rate,3)
        if box is None and reason=='empty or implausible mask':
            pixels=int(np.count_nonzero(mask)) if mask is not None else 0
            reason=('missing or empty mask' if pixels==0 else 'implausible mask geometry')
            mask_diagnostics[str(sample)]=pixels
        if box is not None and (box[0]<=2 or box[1]<=2 or box[0]+box[2]>=w-2 or box[1]+box[3]>=h-2):partial.append(sample)""")
        s=s.replace(s,'len(gap)<=MAX_GAP','len(gap)<=guard.max_gap')
        s=replace(s,'len(gap)>MAX_GAP','len(gap)>guard.max_gap')
        s=replace(s,"        manual=base in anchors\n","""        manual=base in anchors
        # A later explicit correction provides the second trusted endpoint.
        # Only bounded gaps are eligible, and never cross a detected scene cut.
        if manual and base>0 and opts.get('backfill',True) and trusted_mask is not None and 0<len(gap)<=min(15,round(rate*.5)) and not guard.blocked:
            reverse=[items[0]]+list(reversed(gap))+[trusted_image]
            repaired=bridge_beta3.recover(predictor,torch,device,reverse,trusted_mask,anchors[base],opts['sensitivity'],cancel)
            if repaired is not None and len(repaired)==len(gap):
                for i,box in zip(range(base-len(gap),base),repaired):
                    t=round(i/rate,3)
                    if t in uncertain:uncertain.remove(t);reasons.pop(str(t),None);mask_diagnostics.pop(str(t),None)
                    boxes[i]=box;confidence[i]=1.;bridged.append(t)
""")
        # Replace temporal references only in analyze; standalone legacy guard remains reference.
        a=s.index('def analyze(')
        s=s[:a]+s[a:].replace('/tr.RATE','/rate').replace('math.floor(duration*tr.RATE)','math.floor(duration*rate+1e-8)')
        s=replace(s,"'memory_window':WINDOW}","'memory_window':WINDOW,'sample_rate':rate,'bridged_seconds':bridged,'partial_seconds':partial,'mask_diagnostics':mask_diagnostics}")
        s=replace(s,"tr.make_preview(s,points,zoom,len(boxes),cancel,progress)","tr.make_preview(s,points,zoom,len(boxes),cancel,progress,result)")
        return s
    patch('sam140.py',sam)
    def ui(s):
        s=replace(s,'import json, math, queue, threading','import base64, json, math, queue, threading')
        s=replace(s,"try:self.preferences=json.loads((self.root.parent/'WEHAT Studio Beta 1'/'tracking-v140-preferences.json').read_text(encoding='utf-8'))","try:self.preferences=json.loads((self.root.parent/'WEHAT Studio Beta 2'/'tracking-v140-preferences.json').read_text(encoding='utf-8'))")
        # Seed setup is independent of sample budget until analysis is requested.
        s=replace(s,"self.seed=self.live_spec(dict(opts,mode='Click to track'))","self.seed=self.live_spec(dict(opts,mode='Click to track',rate=10))")
        s=replace(s,'self.frame_index=0;self.anchors={};','self.rate=opts[\'rate\'];self.edit_frame=True;self.frame_index=0;self.anchors={};')
        s=replace(s,"'Smart Tracking — Beta 2'","'Smart Tracking — Beta 3'")
        s=replace(s,"        self.variables={};self.option_widgets=[]","""        self.variables={};self.option_widgets=[]
        row=ttk.Frame(panel);row.pack(fill='x',pady=4)
        ttk.Label(row,text='Analysis FPS (10 / 20 / 30)').pack(side='left')
        v=tk.StringVar(master=top,value=str(self.rate));self.variables['rate']=v
        rate_box=ttk.Combobox(row,textvariable=v,values=tracker.RATES,state='readonly',width=6);rate_box.pack(side='right');self.option_widgets.append(rate_box);rate_box.bind('<<ComboboxSelected>>',lambda e:self.change_rate())
        ttk.Label(panel,text='Higher FPS for fast motion: 10 FPS up to 60s, 20 up to 30s, 30 up to 20s.',wraplength=560).pack(anchor='w')
        self.backfill=tk.BooleanVar(master=top,value=opts['backfill'])
        check=ttk.Checkbutton(panel,text='Backward recovery between trusted correction frames',variable=self.backfill,command=self.invalidate);check.pack(anchor='w',pady=3);self.option_widgets.append(check)""")
        s=replace(s,'cache=self.use_cache.get(),gpu=self.gpu.get()))','cache=self.use_cache.get(),gpu=self.gpu.get(),backfill=self.backfill.get()))')
        s=replace(s,'    def save_options(self):',"""    def change_rate(self):
        new=int(self.variables['rate'].get())
        if self.anchors or self.frame_index!=0:
            self.variables['rate'].set(str(self.rate));self.status.set('Clear correction frames and load time 0 before changing FPS.');return
        self.rate=new;self.invalidate();self.status.set(f'Analysis set to {new} FPS.')
    def save_options(self):""")
        s=replace(s,"self.preview.configure(image='',text='Analyze to update the tracking preview.',width=24,height=0)","""self.preview.configure(image='',text='Analyze to update the tracking preview.',width=24,height=0)
        if self.seed_ready and hasattr(self,'seed_image'):
            self.canvas.delete('all');self.canvas.create_image(0,0,image=self.seed_image,anchor='nw')
            box=self.roi if self.frame_index==0 else self.anchors.get(self.frame_index)
            if box:self.canvas.create_rectangle(box[0]*self.dw,box[1]*self.dh,box[2]*self.dw,box[3]*self.dh,outline='#ec4c89',width=2,tags='selection')
            self.edit_frame=True""")
        s=replace(s,"i=round(t*tracker.RATE)","i=round(t*self.rate)")
        s=replace(s,"if not 0<=i<tracker.RATE*","if not 0<=i<self.rate*")
        s=replace(s,"self.seek_var.set(f'{i/tracker.RATE:.1f}')","self.seek_var.set(f'{i/self.rate:.3f}')")
        s=replace(s,"        self.run('seed',lambda cancel:tracker.initial_frame(self.seed,cancel,i/tracker.RATE))","""        self.paused=True
        if self.result:self.show_frame(min(i,self.result['frames']-1))
        seed=dict(self.seed,options=dict(self.seed['options'],rate=self.rate))
        self.run('seed',lambda cancel:tracker.initial_frame(seed,cancel,i/self.rate))""")
        s=replace(s,"        if self.running or not self.seed_ready:return\n        self.anchor=self.coords(e);","        if self.running or not self.seed_ready:return\n        if not self.edit_frame:self.status.set('Use Review first warning or Load frame before drawing a correction.');return\n        self.anchor=self.coords(e);")
        s=replace(s,"self.seed_ready=True;cv,np=tracker.libraries();","self.seed_ready=True;self.edit_frame=True;cv,np=tracker.libraries();")
        s=replace(s,"self.seek_var.set(f'{uncertain[0]:.1f}')","self.seek_var.set(f'{uncertain[0]:.3f}')")
        s=replace(s,"{uncertain[0]:.1f}s","{uncertain[0]:.3f}s")
        a=s.index('    def play(self):');b=s.index('    def toggle_preview',a)
        s=s[:a]+"""    def show_frame(self,i):
        if not self.raw or not self.result:return
        r=self.result;n=r['frames'];i=max(0,min(i,n-1));rate=r.get('sample_rate',10)
        size=tracker.PW*tracker.PH*3;cv,np=tracker.libraries()
        frame=np.frombuffer(self.raw[i*size:(i+1)*size],np.uint8).reshape(tracker.PH,tracker.PW,3)
        frame=cv.resize(frame,(270,480),interpolation=cv.INTER_LINEAR)
        self.photo=tk.PhotoImage(master=self.window,data=b'P6\\\\n270 480\\\\n255\\\\n'+frame.tobytes(),format='PPM')
        self.preview.configure(image=self.photo,text='',width=270,height=480)
        t=round(i/rate,3);warning=t in r['uncertain']
        self.preview_status.set(f"{t:.3f} / {r['duration']:.1f}s • "+('Uncertain — review' if warning else 'Tracking preview')+' • silent, before effects')
        thumbs=r.get('review_sources',[])
        if len(thumbs)==n:
            decoded=cv.imdecode(np.frombuffer(base64.b64decode(thumbs[i],validate=True),np.uint8),cv.IMREAD_COLOR)
            if decoded is not None:
                rgb=cv.cvtColor(cv.resize(decoded,(self.dw,self.dh)),cv.COLOR_BGR2RGB)
                self.review_photo=tk.PhotoImage(master=self.window,data=f'P6\\\\n{self.dw} {self.dh}\\\\n255\\\\n'.encode()+rgb.tobytes(),format='PPM')
                self.canvas.delete('all');self.canvas.create_image(0,0,image=self.review_photo,anchor='nw')
                w,h=r['analysis_resolution'];x,y,bw,bh=r['boxes'][i]
                cw=min(w,h*9/16)/r['zoom'];ch=min(h,w*16/9)/r['zoom']
                px,py=tracker.legacy.position(r['points'],i/rate);l=(w-cw)*px/100;top=(h-ch)*py/100
                self.canvas.create_rectangle(l/w*self.dw,top/h*self.dh,(l+cw)/w*self.dw,(top+ch)/h*self.dh,outline='#f4dd6a',width=2)
                self.canvas.create_rectangle(x/w*self.dw,y/h*self.dh,(x+bw)/w*self.dw,(y+bh)/h*self.dh,outline='#e5a13b' if warning else '#58c98a',width=2)
                self.edit_frame=False
        self.shown_index=i
    def play(self):
        if not self.raw or not self.result or not self.window or self.paused:return
        rate=self.result.get('sample_rate',10);i=self.index%self.result['frames']
        try:self.show_frame(i)
        except Exception as e:
            self.paused=True;self.status.set('Preview could not be decoded. Disable cache and analyze again.');return
        self.index=i+max(1,rate//10)
        self.preview_job=self.window.after(100,self.play)
"""+s[b:]
        # Ensure preview pause/resume doesn't overwrite a manual correction being edited.
        s=replace(s,"        if not self.paused:self.play()","        if not self.paused:self.play()\n        elif hasattr(self,'shown_index'):self.seek_var.set(f'{self.shown_index/self.rate:.3f}')")
        return s
    patch('tracking_ui140.py',ui)
    def report(s):
        s=replace(s,"beta='1.4.0-beta.2'","beta='1.4.0-beta.3'")
        s=replace(s,'sample_rate=10','sample_rate=result.get(\'sample_rate\',10)')
        s=replace(s,"memory_window=result.get('memory_window'),note=","memory_window=result.get('memory_window'),bridged_seconds=result.get('bridged_seconds',[]),partial_seconds=result.get('partial_seconds',[]),mask_diagnostics=result.get('mask_diagnostics',{}),note=")
        s=s.replace('WEHAT AI Engine — Beta 2','WEHAT AI Engine — Beta 3')
        return s
    patch('ai_beta1.py',report)
    for n in ('studio.py','updater.py','desktop_integration.py','changelog_ui.py','START_BETA.pyw'):
        patch(n,lambda s:s.replace('WEHAT Studio Beta 2','WEHAT Studio Beta 3').replace('1.4.0 Beta 2','1.4.0 Beta 3').replace('Smart Tracking (Beta 2)','Smart Tracking (Beta 3)').replace('Beta 2: automatic','Beta 3: automatic').replace('1.4.0-beta.2','1.4.0-beta.3').replace('WeHaT.Studio.Beta2','WeHaT.Studio.Beta3').replace('WEHAT_Beta2_startup_error','WEHAT_Beta3_startup_error').replace('Beta 2 ZIP','Beta 3 ZIP'))
    def bench(s):
        s=s.replace('at 10 FPS.','at the selected analysis FPS.')
        s=replace(s,"    flags=set(round(t*tr.RATE)","    rate=tr.sample_rate(spec)\n    flags=set(round(t*rate)")
        s=s.replace('i/tr.RATE','i/rate')
        s=replace(s,"    args=parser.parse_args();","    parser.add_argument('--rate',type=int,choices=tr.RATES,default=10)\n    args=parser.parse_args();")
        s=replace(s,"gpu=not args.cpu)","gpu=not args.cpu,rate=args.rate)")
        return s
    patch('benchmark140.py',bench)
    def audio(s):
        s=replace(s,"self.info.set(f'{d:.2f} sec • {self.meta[\"width\"]} × {self.meta[\"height\"]}')","self.info.set(f'{d:.2f} sec • {self.meta[\"width\"]} × {self.meta[\"height\"]}'+(' • No source audio stream' if not self.meta.get('audio') else ''))")
        return s
    patch('studio.py',audio)
    (root/'START_HERE.txt').write_text('''WEHAT STUDIO 1.4.0 BETA 3 — DEVELOPMENT TEST BUILD

Extract the entire ZIP into a new folder. Close other beta windows and run START_BETA.cmd.
Uses the existing Beta 1 AI runtime and models, with separate Beta 3 editor data.
Choose 20 FPS for the same ten-second replay before selecting your subject. Try 30 FPS if needed.
Analysis supports 10/20/30 FPS and a 600-sample limit (60/30/20 seconds).
Preview shows synchronized source and vertical crop with tracked box and framing outline.
Pause playback and use Load frame / Review first warning to draw corrections.
Backward recovery can fill short gaps only between a trusted earlier mask and a later
explicit correction when the reverse pass agrees with both endpoints. Review all paths.
Partially clipped subjects still require reliable identity evidence. No trained game-specific
detector is bundled. Automatic full-frame recognition/reacquisition remains experimental.
No source audio stream indicator is added; silent-stream detection is not yet implemented.
This build does not replace stable Studio or alter previously recorded videos.
''',encoding='utf-8')
    (root/'CHANGELOG.txt').write_text('1.4.0-beta.3 — High-motion tracking development\nSelectable 10/20/30 FPS, bounded samples, motion-consistent partial-subject guards, two-endpoint backward correction recovery, synchronized review, richer mask diagnostics and missing-stream indicator.\n\n'+(root/'CHANGELOG.txt').read_text(encoding='utf-8'),encoding='utf-8')
    for p in root.rglob('*'):
        if p.suffix in ('.py','.pyw'):compile(p.read_bytes(),str(p),'exec')
    out.mkdir(parents=True,exist_ok=True);target=out/(NEW+'.zip')
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for p in sorted(root.rglob('*')):
            if p.is_file():z.write(p,Path(NEW)/p.relative_to(root))
    target.with_name(target.name+'.sha256').write_text(hashlib.sha256(target.read_bytes()).hexdigest()+'  '+target.name+'\n',encoding='ascii')
    print(target)
if __name__=='__main__':build(sys.argv[1],sys.argv[2],sys.argv[3])
