"""Build a separate Beta 5 from the pinned published Beta 4 archive."""
import hashlib,sys,zipfile,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE='1439bfa7c4154561073bca948412a0d106c11a21f7bacfdb17f48af24524b305'
OLD='WEHAT_Studio_1.4.0_Beta_4';NEW='WEHAT_Studio_1.4.0_Beta_5'
def replace(s,a,b):
    if s.count(a)!=1:raise ValueError(('Unexpected Beta 4 source',a[:120],s.count(a)))
    return s.replace(a,b,1)
def build(source,stage,out):
    source,stage,out=map(Path,(source,stage,out))
    if hashlib.sha256(source.read_bytes()).hexdigest()!=BASE:raise ValueError('Beta 4 checksum mismatch')
    root=stage/NEW;root.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(source) as z:
        for entry in z.infolist():
            if entry.is_dir():continue
            p=Path(entry.filename)
            if p.is_absolute() or len(p.parts)<2 or p.parts[0]!=OLD or '..' in p.parts:raise ValueError('Unsafe archive entry')
            dest=root.joinpath(*p.parts[1:]);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(entry))
    shutil.copyfile(HERE/'recovery_beta5.py',root/'recovery_beta5.py')
    def patch(name,fn):
        p=root/name;p.write_text(fn(p.read_text(encoding='utf-8')),encoding='utf-8')
    patch('tracking140.py',lambda s:replace(s,'VERSION=7','VERSION=8'))
    def sam(s):
        s=replace(s,'import recovery_beta4','import recovery_beta4\nimport recovery_beta5 as r5')
        s=replace(s,'search=recovery_beta4.Search();','search=r5.Search();')
        s=replace(s,'    enabled=opts.get("auto_recovery",True)','    enabled=opts.get("auto_recovery",True)\n    unknown=[];recovery_diagnostics=[];bridge_calls=0;automatic_bridges=[];scene_cuts=[]')
        s=replace(s,'        immediate=guard.misses==0','        immediate=guard.misses==0\n        if cut:scene_cuts.append(len(boxes))')
        s=replace(s,'            last_mask=None\n            if trusted_mask is not None','            last_mask=None\n            if enabled and trusted_mask is not None:\n                d=describe(image,mask);unknown.append((len(boxes),image,d[0] if d else None));del unknown[:-36]\n            if trusted_mask is not None')
        s=replace(s,'            if manual and enabled:search.learn(image,mask)','''            unknown.clear()
            if manual and enabled:search.learn(image,mask)
            elif enabled and confirmed is None and immediate and sample not in motion_seconds and len(boxes)%max(1,rate//2)==0:
                search.observe(image,mask)''')
        s=s.replace('search_probes<48 and search_inferences<8','search_probes<r5.MAX_PROBES and search_inferences<r5.MAX_CALLS')
        a=s.index('    def recover_tail(items,base):');b=s.index('    try:\n        # Use a one-frame overlap',a)
        s=s[:a]+'''    def recover_tail(items,base):
        nonlocal search_probes,search_inferences,bridge_calls,last_image,last_mask,last_box,gap
        # Revisit a bounded contiguous unresolved interval before searching the rest of the window.
        # Original accepted samples are never overwritten; failed hypotheses leave them unchanged.
        if not items:return
        rewind=bool(unknown and unknown[0][0]==last_good_index+1 and unknown[-1][0]==base-1 and trusted_image is not None)
        history=list(unknown) if rewind else []
        first=history[0][0] if history else base
        combined=[x[1] for x in history]+list(items);hints={x[0]:x[2] for x in history}
        previous=trusted_image if rewind else last_image
        initial_previous=previous;old_mask=trusted_mask;old_image=trusted_image
        # Spread probes over the remaining interval rather than spending every model call at its start.
        slots=max(1,(r5.MAX_CALLS-search_inferences)//r5.MAX_CANDIDATES)
        stride=max(1,round(rate*.20),math.ceil(max(1,len(combined)-r5.SPAN)/max(1,slots)))
        # A failed search must not alter the original unresolved flags or last trusted mask.
        for offset,image in enumerate(combined):
            check()
            if scene_change(previous,image):break
            if (offset%stride and offset+r5.SPAN!=len(combined)) or offset+r5.SPAN>len(combined) or search_probes>=r5.MAX_PROBES or search_inferences>=r5.MAX_CALLS:
                previous=image;continue
            age=first+offset-last_good_index;search_probes+=1
            candidates,counts=search.proposals(image,previous,guard.last,age,rate,hints.get(first+offset))
            log={'time':round((first+offset)/rate,3),'proposals':counts,'hypotheses':[],'decision':'no eligible proposals'};recovery_diagnostics.append(log)
            if candidates:
                # Compare all retained candidates; do not make a decision from a partial comparison.
                if search_inferences+len(candidates)>r5.MAX_CALLS:log['decision']='model-call budget';break
                frames=combined[offset:offset+r5.SPAN];scored=[]
                with r5.frame_folder(frames,cancel) as folder:
                    for proposal_score,box,kind in candidates:
                        search_inferences+=1
                        masks=r5.propagate(predictor,torch,device,frames,folder,cancel,box=box)
                        hypothesis,reason=r5.evaluate(frames,masks,box,search,guard.last,age,rate,previous)
                        log['hypotheses'].append({'box':list(box),'source':kind,'proposal_score':round(proposal_score,3),'score':round(hypothesis[0],3) if hypothesis else None,'rejection':reason})
                        if hypothesis:scored.append(hypothesis)
                best,reason=r5.choose(scored)
                if best is not None and counts.get('unexamined',0):best=None;reason='additional plausible hypotheses not evaluated'
                if best is not None and any(h['rejection'] in ('invalid mask','incomplete masks') and h['proposal_score']>=candidates[0][0]-.07 and overlap(tuple(h['box']),best[2][0])<.24 for h in log['hypotheses']):
                    best=None;reason='strong rival could not be segmented'
                log['decision']=reason or 'accepted segmented tracklet'
                if best is not None:
                    _,masks,verified_boxes=best
                    # Rewind only samples known to be unresolved. Keep all earlier flags intact.
                    if rewind:
                        removed={round(i/rate,3) for i in range(first,len(boxes))}
                        if any(confidence[i]>0 for i in range(first,len(boxes))):raise RuntimeError('Recovery cannot overwrite trusted frames.')
                        del boxes[first:];del confidence[first:];uncertain[:]=[t for t in uncertain if t not in removed]
                        for t in removed:reasons.pop(str(t),None);mask_diagnostics.pop(str(t),None)
                        guard.index=first-1;guard.misses=0;guard.pending=None
                        last_image=initial_previous;last_mask=old_mask;last_box=guard.last;gap=[];unknown.clear()
                    # Fill earlier unknowns only when an independently reversed mask reaches the exact old endpoint.
                    repaired=None
                    if opts.get('backfill',True) and old_mask is not None and first==last_good_index+1 and 0<offset<=36 and bridge_calls<r5.MAX_BRIDGES:
                        bridge_calls+=1
                        repaired,reason=r5.reverse_bridge(predictor,torch,device,[old_image]+combined[:offset]+[frames[0]],old_mask,masks[0],search,cancel)
                        log['bridge']=reason or 'verified endpoints'
                    for skipped in combined[:offset]:append(skipped,None,False,scene_change(last_image,skipped),unverified=True)
                    if repaired is not None and len(repaired)==offset:
                        for i,box in zip(range(first,first+offset),repaired):
                            t=round(i/rate,3)
                            if t in uncertain:uncertain.remove(t);reasons.pop(str(t),None);mask_diagnostics.pop(str(t),None)
                            boxes[i]=box;confidence[i]=1.;bridged.append(t);automatic_bridges.append(t)
                    auto_events.append(round((first+offset)/rate,3))
                    for frame,mask,box in zip(frames,masks,verified_boxes):append(frame,mask,False,scene_change(last_image,frame),confirmed=box)
                    process(combined[offset+r5.SPAN:],first+offset+r5.SPAN,allow_recovery=False)
                    return
            previous=image
        for image in items:append(image,None,False,scene_change(last_image,image),unverified=True)
'''+s[b:]
        # Keep uncertainty visible even when the preview path interpolates between verified endpoints.
        s=replace(s,'        points,zoom,framing=tr.camera_path(boxes,w,h,opts,duration)','        camera_boxes,interpolated=r5.preview_boxes(boxes,confidence,rate,scene_cuts)\n        points,zoom,framing=tr.camera_path(camera_boxes,w,h,opts,duration)')
        s=replace(s,"'recovery_model_calls':search_inferences}","'recovery_model_calls':search_inferences,'recovery_diagnostics':recovery_diagnostics,'automatic_bridged_seconds':automatic_bridges,'recovery_bridge_calls':bridge_calls,'preview_interpolated_seconds':interpolated,'scene_cut_seconds':[round(i/rate,3) for i in sorted(set(scene_cuts))]}")
        return s
    patch('sam140.py',sam)
    def report(s):
        s=replace(s,"beta='1.4.0-beta.4'","beta='1.4.0-beta.5'")
        s=replace(s,"recovery_model_calls=result.get('recovery_model_calls',0),note=","recovery_model_calls=result.get('recovery_model_calls',0),recovery_diagnostics=result.get('recovery_diagnostics',[]),automatic_bridged_seconds=result.get('automatic_bridged_seconds',[]),recovery_bridge_calls=result.get('recovery_bridge_calls',0),preview_interpolated_seconds=result.get('preview_interpolated_seconds',[]),scene_cut_seconds=result.get('scene_cut_seconds',[]),note=")
        return s.replace('WEHAT AI Engine — Beta 4','WEHAT AI Engine — Beta 5')
    patch('ai_beta1.py',report)
    for n in ('studio.py','updater.py','desktop_integration.py','changelog_ui.py','START_BETA.pyw','tracking_ui140.py'):
        patch(n,lambda s:s.replace('WEHAT Studio Beta 4','WEHAT Studio Beta 5').replace('1.4.0 Beta 4','1.4.0 Beta 5').replace('Smart Tracking (Beta 4)','Smart Tracking (Beta 5)').replace('Smart Tracking — Beta 4','Smart Tracking — Beta 5').replace('1.4.0-beta.4','1.4.0-beta.5').replace('WeHaT.Studio.Beta4','WeHaT.Studio.Beta5').replace('WEHAT_Beta4_startup_error','WEHAT_Beta5_startup_error').replace('Beta 4 ZIP','Beta 5 ZIP'))
    patch('tracking_ui140.py',lambda s:replace(s,"for name in ('WEHAT Studio Beta 3','WEHAT Studio Beta 2'","for name in ('WEHAT Studio Beta 4','WEHAT Studio Beta 3','WEHAT Studio Beta 2'").replace('Experimental automatic subject recovery','Experimental multi-candidate recovery'))
    (root/'START_HERE.txt').write_text('''WEHAT STUDIO 1.4.0 BETA 5 — MULTI-CANDIDATE RECOVERY
Extract the entire ZIP into a new folder. Close other beta windows and run START_BETA.cmd.
Keep the existing shared Beta 1 AI runtime/models. Select SAM Small, 20 FPS, same clip and initial subject.
Experimental recovery compares up to three segmented five-frame hypotheses per probe, checks independent
foreground/flow and appearance evidence, and requires a distinct winner. Unresolved intervals stay flagged.
Bounded lookback and exact-mask reverse bridging can repair short gaps if both trusted endpoints agree.
Camera preview interpolates short unresolved gaps only for review; Apply remains blocked by warnings.
The report includes proposal counts, candidate scores, rejection reasons, and automatic bridge diagnostics.
No trained character-specific recognition model is bundled. Real gameplay performance still needs verification.
Stable Studio and the source video are untouched.
''',encoding='utf-8')
    (root/'CHANGELOG.txt').write_text('1.4.0-beta.5 — Multi-candidate experimental recovery\nForeground and prior-SAM proposals, bounded five-frame SAM hypotheses, post-segmentation identity comparison, gap lookback, exact-mask reverse bridging, preview-only gap interpolation, and rejection diagnostics.\n\n'+(root/'CHANGELOG.txt').read_text(encoding='utf-8'),encoding='utf-8')
    for p in root.rglob('*'):
        if p.suffix in ('.py','.pyw'):compile(p.read_bytes(),str(p),'exec')
    out.mkdir(parents=True,exist_ok=True);target=out/(NEW+'.zip')
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for p in sorted(root.rglob('*')):
            if p.is_file():z.write(p,Path(NEW)/p.relative_to(root))
    target.with_name(target.name+'.sha256').write_text(hashlib.sha256(target.read_bytes()).hexdigest()+'  '+target.name+'\n',encoding='ascii')
    print(target)
if __name__=='__main__':build(sys.argv[1],sys.argv[2],sys.argv[3])
