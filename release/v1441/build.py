"""Build the resize hotfix from the exact published 1.4.4 package."""
from pathlib import Path
import hashlib, json, zipfile, io
BASE='aef60c92790f4f9ea24a40884cf3e32c8cc3aab369ac089a96a4d3ee8712a91b'
VERSION='1.4.4.1'
NAME=f'WEHAT_Studio_v{VERSION}.zip'
MANIFEST='package_manifest.json'
def sha(data):return hashlib.sha256(data).hexdigest()
def replace(s,old,new):
    if old not in s:raise ValueError('Missing patch anchor: '+old[:100])
    return s.replace(old,new)
def build(base):
    if sha(base)!=BASE:raise ValueError('Unexpected baseline ZIP')
    with zipfile.ZipFile(io.BytesIO(base)) as z:files={n:z.read(n) for n in z.namelist()}
    original=json.loads(files[MANIFEST]);assert original['version']=='1.4.4' and set(files)==set(original['files'])|{MANIFEST}
    assert all(sha(files[n])==v for n,v in original['files'].items())
    s=files['studio_theme.py'].decode('utf-8')
    helper='''
def wide_round(app,fill,border):
    """Nine-slice source with large centre tiles; keep the exact original corners."""
    small=shape_image(app,24,24,8,fill,border)
    big=tk.PhotoImage(master=app,width=256,height=64)
    for x0,x1,u0,u1 in ((0,9,0,9),(9,15,9,247),(15,24,247,256)):
        for y0,y1,v0,v1 in ((0,9,0,9),(9,15,9,55),(15,24,55,64)):
            big.tk.call(str(big),'copy',str(small),'-from',x0,y0,x1,y1,'-to',u0,v0,u1,v1)
    app._theme_images.append(big)
    return big

'''
    s=replace(s,'\ndef init_plus',helper+'\ndef init_plus')
    for old,new in [('rounded(app,24,24,radius,fill,edge)','wide_round(app,fill,edge)'),('rounded(app,24,24,radius,hover,edge)','wide_round(app,hover,edge)'),("rounded(app,24,24,radius,focus or fill,p['accent'])","wide_round(app,focus or fill,p['accent'])"),("rounded(app,24,24,radius,disabled or p['bg'],edge)","wide_round(app,disabled or p['bg'],edge)"),('border=9,padding=2,sticky=','border=9,padding=2,width=24,height=24,sticky='),("rounded(app,24,24,8,p['surface'],p['edge'])","wide_round(app,p['surface'],p['edge'])"),("rounded(app,24,24,8,'#48283d',p['accent'])","wide_round(app,'#48283d',p['accent'])"),("rounded(app,24,24,8,p['hover'],p['edge'])","wide_round(app,p['hover'],p['edge'])")]:s=replace(s,old,new)
    files['studio_theme.py']=s.encode()
    s=files['resize_patch.py'].decode()
    helper='''
def coalesce(app,key,delay,callback):
    """Throttle a burst without postponing layout until the last event."""
    jobs=getattr(app,'_resize_jobs',None)
    if jobs is None:jobs=app._resize_jobs={}
    if key in jobs:return
    def run():
        jobs.pop(key,None)
        callback()
    jobs[key]=app.after(delay,run)

'''
    s=replace(s,'\ndef preview_resize',helper+'\ndef preview_resize')
    for old,new in [('app._preview_resizing=True','app._preview_resizing=True;c._resizing=True'),('app._preview_resizing=False;app.redraw_preview()','app._preview_resizing=False;c._resizing=False;app.redraw_preview()'),("later(app,'preview',170,settled)","later(app,'preview',100,settled)"),("later(app,'timeline',120,app.draw_timeline)","coalesce(app,'timeline',33,app.draw_timeline)")]:s=replace(s,old,new)
    files['resize_patch.py']=s.encode()
    files['workspace144.py']=replace(files['workspace144.py'].decode(),"resize_patch.later(app,('panel',canvas),100,sync)","resize_patch.coalesce(app,('panel',canvas),16,sync)").encode()
    for name in ('updater.py','studio.py','tracking_ui140.py','ai_beta1.py','changelog_ui.py','release_preflight.py','START_HERE.txt'):
        files[name]=replace(files[name].decode(),'1.4.4',VERSION).encode()
    files['README.md']=replace(files['README.md'].decode(),'# WEHAT Studio — 1.4.4','# WEHAT Studio — '+VERSION).encode()
    notes='''1.4.4.1 — Studio+ resize hotfix
- Larger rounded-control image tiles reduce repeated draw operations without changing the Studio+ design.
- Throttle panel and timeline geometry updates during resizing rather than waiting until resizing stops.
- Hold the preview frame during resize bursts; rescale after a short settling interval.
- Preserve editing features, HUD, AI tracking, cleanup, settings and automatic updater compatibility.

'''
    files['CHANGELOG.txt']=notes.encode()+files['CHANGELOG.txt']
    for name,content in files.items():
        if name.endswith(('.py','.pyw')):compile(content,name,'exec')
    hashes={n:sha(b) for n,b in sorted(files.items()) if n!=MANIFEST}
    files[MANIFEST]=json.dumps({'version':VERSION,'files':hashes},indent=2).encode()
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as z:
        for name in sorted(hashes)+[MANIFEST]:
            info=zipfile.ZipInfo(name,(2026,12,5,22,55,0));info.create_system=3;info.external_attr=0o600<<16
            z.writestr(info,files[name],compress_type=zipfile.ZIP_STORED)
    return out.getvalue()
def main():
    import sys
    base=Path(sys.argv[1] if len(sys.argv)>1 else 'baseline/WEHAT_Studio_v1.4.4.zip')
    dist=Path(sys.argv[2] if len(sys.argv)>2 else 'dist');dist.mkdir(parents=True,exist_ok=True)
    result=build(base.read_bytes());(dist/NAME).write_bytes(result);(dist/(NAME+'.sha256')).write_text(f'{sha(result)}  {NAME}\n',encoding='ascii')
    print(sha(result),len(result))
if __name__=='__main__':main()
