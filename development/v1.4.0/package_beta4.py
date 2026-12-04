"""Build a separate Beta 4 from the exact published Beta 3."""
import hashlib,sys,zipfile,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE='2f53fd56d9616684aaa68faf07f3850a880f92797ff556ed35a69ca112a6a7fe'
OLD='WEHAT_Studio_1.4.0_Beta_3';NEW='WEHAT_Studio_1.4.0_Beta_4'
def replace(s,a,b):
    if s.count(a)!=1:raise ValueError(('Unexpected Beta 3 source',a[:140],s.count(a)))
    return s.replace(a,b,1)
def build(source,stage,out):
    source,stage,out=map(Path,(source,stage,out))
    if hashlib.sha256(source.read_bytes()).hexdigest()!=BASE:raise ValueError('Beta 3 checksum mismatch')
    root=stage/NEW;root.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(source) as z:
        for i in z.infolist():
            if i.is_dir():continue
            p=Path(i.filename)
            if p.is_absolute() or p.parts[0]!=OLD or '..' in p.parts or len(p.parts)<2:raise ValueError('Unsafe archive entry')
            dest=root.joinpath(*p.parts[1:]);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(i))
    shutil.copyfile(HERE/'recovery_beta4.py',root/'recovery_beta4.py')
    def patch(name,fn):
        p=root/name;p.write_text(fn(p.read_text(encoding='utf-8')),encoding='utf-8')
    def tracker(s):
        s=replace(s,'VERSION=6','VERSION=7')
        s=replace(s,'rate=10,backfill=True)','rate=10,backfill=True,auto_recovery=True)')
        s=replace(s,"    out['backfill']=bool(value.get('backfill',True))","    out['backfill']=bool(value.get('backfill',True))\n    out['auto_recovery']=bool(value.get('auto_recovery',True))")
        return s
    patch('tracking140.py',tracker)
    def sam(s):
        s=replace(s,'import bridge_beta3','import bridge_beta3\nimport recovery_beta4')
        s=replace(s,'last_box=roi;batch=[];index=0;bridged=[];partial=[];mask_diagnostics={}','last_box=roi;batch=[];index=0;bridged=[];partial=[];mask_diagnostics={}\n    search=recovery_beta4.Search();auto_events=[];motion_seconds=[];search_probes=0;search_inferences=0;motion_run=0;last_good_index=-1\n    enabled=opts.get("auto_recovery",True)')
        s=replace(s,'    def append(image,mask,manual,cut):','    def append(image,mask,manual,cut,confirmed=None,unverified=False):')
        s=replace(s,'        nonlocal last_box,last_mask,last_image,trusted_mask,trusted_image,gap\n        box,reason=guard.accept(image,mask,manual,cut)',"""        nonlocal last_box,last_mask,last_image,trusted_mask,trusted_image,gap,motion_run,last_good_index
        immediate=guard.misses==0
        if confirmed is not None:
            # Only called with a mask independently confirmed by the three-frame search.
            d=describe(image,mask)
            if d is None or cut or guard.blocked:raise RuntimeError('Invalid confirmed recovery')
            box,area,hist=d
            guard.index+=1;guard.last=box;guard.area=area;guard.recent=guard.smooth(hist)
            guard.pending=None;guard.misses=0;guard.velocity=(0.,0.);reason=''
            motion_run=0
        elif unverified:
            guard.index+=1
            if cut:guard.blocked=True
            box,reason=guard.reject('scene change: select subject again' if guard.blocked else 'automatic recovery not confirmed')
            motion_run=0
        else:
            box,reason=guard.accept(image,mask,manual,cut)
            if (enabled and box is None and not manual and not cut and not guard.blocked and immediate
                    and reason in ('appearance changed','partial subject area changed','mask area changed abruptly')
                    and motion_run<max(2,round(rate*.25)) and guard.anchor is not None):
                d=describe(image,mask)
                if d is not None and guard.dist(guard.anchor,guard.smooth(d[2]))<=.76 and recovery_beta4.optical_support(trusted_image,image,trusted_mask,mask):
                    box,area,hist=d;old=guard.center(guard.last);new=guard.center(box)
                    guard.last=box;guard.area=area;guard.velocity=(new[0]-old[0],new[1]-old[1])
                    guard.misses=0;guard.pending=None;reason=''
                    motion_run+=1;motion_seconds.append(round(len(boxes)/rate,3))
            if box is None or not motion_seconds or motion_seconds[-1]!=round(len(boxes)/rate,3):motion_run=0""")
        s=replace(s,"            trusted_mask=last_mask;trusted_image=image;gap=[]","            trusted_mask=last_mask;trusted_image=image;gap=[]\n            last_good_index=len(boxes)\n            if manual and enabled:search.learn(image,mask)")
        s=replace(s,'    def process(items,base):','    def process(items,base,allow_recovery=True):')
        s=replace(s,'        if not manual and (trusted_mask is None or len(gap)>guard.max_gap or guard.blocked):\n            for image in items:append(image,None,False,scene_change(last_image,image))\n            return',"""        if not manual and (trusted_mask is None or len(gap)>guard.max_gap or guard.blocked):
            if enabled and allow_recovery and search.hist is not None and not guard.blocked:
                recover_tail(items,base);return
            for image in items:append(image,None,False,scene_change(last_image,image))
            return""")
        s=replace(s,'            state=None\n            try:\n                with torch.inference_mode(),autocast:',"            state=None;interrupted=False;seen=0\n            try:\n                with torch.inference_mode(),autocast:")
        s=replace(s,"                        seen+=1\n                    if seen!=len(inference_items):raise RuntimeError('SAM did not return every requested frame.')","""                        seen+=1
                        if (enabled and allow_recovery and search.hist is not None and not guard.blocked
                                and guard.misses>guard.max_gap and len(inference_items)-seen>=3
                                and search_probes<48 and search_inferences<8):
                            interrupted=True;break
                    if not interrupted and seen!=len(inference_items):raise RuntimeError('SAM did not return every requested frame.')""")
        s=replace(s,'                if state is not None:predictor.reset_state(state)\n    try:',"""                if state is not None:predictor.reset_state(state)
        if interrupted:
            offset=seen-prefix
            recover_tail(items[offset:],base+offset)
    def recover_tail(items,base):
        nonlocal search_probes,search_inferences
        # Probe up to 48 short sequences per clip and make at most 8 extra model calls.
        # Earlier unresolved frames stay flagged. Never reidentify across a detected cut.
        previous=last_image
        for offset,image in enumerate(items):
            check()
            if scene_change(previous,image):break
            if offset%max(1,round(rate*.15))==0 and offset+3<=len(items) and search_probes<48 and search_inferences<8:
                search_probes+=1
                proposals=search.sequence(items[offset:offset+3],previous)
                if proposals is not None and guard.last is not None and last_good_index>=0:
                    age=base+offset-last_good_index
                    gx,gy=guard.center(guard.last);px,py=guard.center(proposals[0])
                    size=max(guard.last[2:]);extent=max(w,h)
                    radius=min(extent*.55,max(size*2.5,extent*.15)+age*max(3,size*.25))
                    # The full image is searched, but a distant same-colour object is
                    # not a verified identity. Require temporal and positional plausibility.
                    if age>rate*3 or math.hypot(px-gx,py-gy)>radius:proposals=None
                if proposals is not None:
                    search_inferences+=1
                    masks=recovery_beta4.verify_sequence(predictor,torch,device,items[offset:offset+3],proposals,search,cancel)
                    if masks is not None:
                        for skipped in items[:offset]:append(skipped,None,False,scene_change(last_image,skipped),unverified=True)
                        auto_events.append(round((base+offset)/rate,3))
                        for frame,mask,proposal in zip(items[offset:offset+3],masks,proposals):
                            append(frame,mask,False,scene_change(last_image,frame),confirmed=proposal)
                        process(items[offset+3:],base+offset+3,allow_recovery=False)
                        return
            previous=image
        for image in items:append(image,None,False,scene_change(last_image,image),unverified=True)
    try:""")
        s=replace(s,"'mask_diagnostics':mask_diagnostics}","'mask_diagnostics':mask_diagnostics,'automatic_recovery_seconds':auto_events,'motion_supported_seconds':motion_seconds,'recovery_probes':search_probes,'recovery_model_calls':search_inferences}")
        return s
    patch('sam140.py',sam)
    def ui(s):
        s=replace(s,"            try:self.preferences=json.loads((self.root.parent/'WEHAT Studio Beta 2'/'tracking-v140-preferences.json').read_text(encoding='utf-8'))\n            except (OSError,ValueError):self.preferences={}","""            self.preferences={}
            for name in ('WEHAT Studio Beta 3','WEHAT Studio Beta 2','WEHAT Studio Beta 1'):
                try:
                    candidate=json.loads((self.root.parent/name/'tracking-v140-preferences.json').read_text(encoding='utf-8'))
                    if isinstance(candidate,dict):self.preferences=candidate;break
                except (OSError,ValueError):pass""")
        s=replace(s,'    def options(self,channel=None):return tracker.settings(self.preferences.get(self.channel() if channel is None else channel))',"""    def options(self,channel=None):
        opts=tracker.settings(self.preferences.get(self.channel() if channel is None else channel))
        if opts['mode'] in ('SAM 2.1 (box)','SAM 2.1 + detector') and (not opts['model'] or not Path(opts['model']).is_file() or Path(opts['model']).suffix.lower()!='.pt'):
            opts['model']=self.available_sam()
        return opts
    @staticmethod
    def available_sam():
        # This is only selection; runtime still verifies the official checkpoint hash.
        for name in ('Small','Tiny'):
            p=ai_beta1.model_path(name)
            if p.is_file():return str(p)
        return ''""")
        s=replace(s,"        self.preview=tk.Label(review,bg=studio_theme.palette(a)['bg'],text='Analyze to preview',fg=studio_theme.palette(a)['fg'],font=a.ui_font,width=24);","        self.preview=tk.Label(review,bg=studio_theme.palette(a)['bg'],text='Analyze to preview',fg=studio_theme.palette(a)['fg'],font=a.ui_font,width=24,wraplength=245);")
        s=replace(s,"        self.backfill=tk.BooleanVar(master=top,value=opts['backfill'])","""        self.auto_recovery=tk.BooleanVar(master=top,value=opts['auto_recovery'])
        check=ttk.Checkbutton(panel,text='Experimental automatic subject recovery',variable=self.auto_recovery,command=self.invalidate);check.pack(anchor='w',pady=3);self.option_widgets.append(check)
        self.backfill=tk.BooleanVar(master=top,value=opts['backfill'])""")
        s=replace(s,"box.bind('<<ComboboxSelected>>',lambda e:self.invalidate())\n        row=ttk.Frame(panel);row.pack(fill='x',pady=4)\n        self.variables['model']", """box.bind('<<ComboboxSelected>>',lambda e:mode_changed())
        row=ttk.Frame(panel);row.pack(fill='x',pady=4)
        self.variables['model']""")
        s=replace(s,"        def model():\n","""        def mode_changed():
            if mode.get() in ('SAM 2.1 (box)','SAM 2.1 + detector') and (not Path(self.variables['model'].get()).is_file() or Path(self.variables['model'].get()).suffix.lower()!='.pt'):
                p=self.available_sam();self.variables['model'].set(p);model_name.set(Path(p).name or 'None selected')
            self.invalidate()
        def model():
""")
        s=replace(s,'gpu=self.gpu.get(),backfill=self.backfill.get()))','gpu=self.gpu.get(),backfill=self.backfill.get(),auto_recovery=self.auto_recovery.get()))')
        s=replace(s,"text='Analyze to update the tracking preview.'","text='Analyze to preview'")
        return s
    patch('tracking_ui140.py',ui)
    def report(s):
        s=replace(s,"beta='1.4.0-beta.3'","beta='1.4.0-beta.4'")
        s=replace(s,"mask_diagnostics=result.get('mask_diagnostics',{}),note=","mask_diagnostics=result.get('mask_diagnostics',{}),automatic_recovery_seconds=result.get('automatic_recovery_seconds',[]),motion_supported_seconds=result.get('motion_supported_seconds',[]),recovery_probes=result.get('recovery_probes',0),recovery_model_calls=result.get('recovery_model_calls',0),note=")
        s=s.replace('WEHAT AI Engine — Beta 3','WEHAT AI Engine — Beta 4')
        return s
    patch('ai_beta1.py',report)
    for n in ('studio.py','updater.py','desktop_integration.py','changelog_ui.py','START_BETA.pyw','tracking_ui140.py'):
        patch(n,lambda s:s.replace('WEHAT Studio Beta 3','WEHAT Studio Beta 4').replace('1.4.0 Beta 3','1.4.0 Beta 4').replace('Smart Tracking (Beta 3)','Smart Tracking (Beta 4)').replace('Smart Tracking — Beta 3','Smart Tracking — Beta 4').replace('1.4.0-beta.3','1.4.0-beta.4').replace('WeHaT.Studio.Beta3','WeHaT.Studio.Beta4').replace('WEHAT_Beta3_startup_error','WEHAT_Beta4_startup_error').replace('Beta 3 ZIP','Beta 4 ZIP'))
    # Restore migration from the preceding version, not Beta 4 itself.
    patch('tracking_ui140.py',lambda s:replace(s,"for name in ('WEHAT Studio Beta 4','WEHAT Studio Beta 2'","for name in ('WEHAT Studio Beta 3','WEHAT Studio Beta 2'"))
    (root/'START_HERE.txt').write_text('''WEHAT STUDIO 1.4.0 BETA 4 — EXPERIMENTAL RECOVERY
Extract into a new folder and run START_BETA.cmd. Keep the existing shared Beta 1 AI runtime/models.
Select the same clip and SAM Small, 20 FPS, no corrections initially.
Experimental recovery uses optical-flow support and bounded full-frame foreground proposals.
Three consecutive proposals must agree with SAM masks before restarting tracking.
This is not a trained character recognizer. Similar characters, severe occlusion or a cut may still require manual corrections.
Unverified intervals stay flagged. Review the synchronized source and crop before applying.
No change to the stable updater. Missing audio stream indicator remains; silent-stream detection is not implemented.
''',encoding='utf-8')
    (root/'CHANGELOG.txt').write_text('1.4.0-beta.4 — Experimental subject recovery\nBounded full-frame candidate search, three-frame SAM verification, optical-flow identity support, detailed recovery diagnostics, automatic local checkpoint selection and compact preview placeholder.\n\n'+(root/'CHANGELOG.txt').read_text(encoding='utf-8'),encoding='utf-8')
    for p in root.rglob('*'):
        if p.suffix in ('.py','.pyw'):compile(p.read_bytes(),str(p),'exec')
    out.mkdir(parents=True,exist_ok=True);target=out/(NEW+'.zip')
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for p in sorted(root.rglob('*')):
            if p.is_file():z.write(p,Path(NEW)/p.relative_to(root))
    target.with_name(target.name+'.sha256').write_text(hashlib.sha256(target.read_bytes()).hexdigest()+'  '+target.name+'\n',encoding='ascii')
    print(target)
if __name__=='__main__':build(sys.argv[1],sys.argv[2],sys.argv[3])
