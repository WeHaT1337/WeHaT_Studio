"""Export quality profiles and codec selection. All SDR; no fake HDR or silent codec changes."""
import math, os, re
CODECS=('H.264 (recommended)','H.265 / HEVC','AV1')
QUALITY=('Balanced','High quality','Maximum quality')
LOOKS=('Original','Vibrant','Soft contrast','Custom')
RESOLUTIONS=('1080 x 1920','1440 x 2560')
DEFAULTS=dict(export_codec=CODECS[0],export_quality=QUALITY[1],export_resolution=RESOLUTIONS[0],color_look=LOOKS[0],color_saturation='100',color_contrast='100',color_brightness='0',audio_bitrate='320',audio_fade='0')
PROFILES={'Balanced':(23,23,'p4','veryfast','fast','10'),'High quality':(19,19,'p5','fast','fast','8'),'Maximum quality':(16,16,'p6','medium','medium','6')}
def choice(cfg,key,values):
    value=cfg.get(key,DEFAULTS[key])
    if value not in values:raise ValueError('Invalid '+key.replace('_',' ')+'.')
    return value
def numeric(cfg,key,lo,hi):
    try:v=float(cfg.get(key,DEFAULTS[key]))
    except (ValueError,TypeError):raise ValueError('Invalid '+key.replace('_',' ')+'.')
    if not math.isfinite(v) or not lo<=v<=hi:raise ValueError(f"{key.replace('_',' ')} must be between {lo} and {hi}.")
    return v
def color_filter(cfg):
    look=choice(cfg,'color_look',LOOKS)
    if look=='Original':return ''
    if look=='Vibrant':sat,contrast,brightness=1.10,1.035,0.
    elif look=='Soft contrast':sat,contrast,brightness=.96,.96,.01
    else:sat,contrast,brightness=numeric(cfg,'color_saturation',50,150)/100,numeric(cfg,'color_contrast',80,120)/100,numeric(cfg,'color_brightness',-10,10)/100
    return f'eq=saturation={sat:.4f}:contrast={contrast:.4f}:brightness={brightness:.4f}'
def source_filter(meta):
    # Reject known HDR rather than relabel it as SDR. Unknown SDR metadata assumes Rec.709.
    transfer=meta.get('color_transfer')
    if transfer in ('smpte2084','arib-std-b67'):raise ValueError('HDR source detected. This release exports SDR only; use an SDR recording or convert HDR to SDR first.')
    matrix=meta.get('color_space');primaries=meta.get('color_primaries');rng=meta.get('color_range')
    unknown=(None,'unknown','unspecified')
    matrices=('bt709','smpte170m','bt470bg','bt2020nc','fcc','smpte240m')
    prim=('bt709','bt470bg','smpte170m','bt2020','bt470m','smpte240m','smpte431','smpte432','film')
    trc=('bt709','smpte170m','bt2020-10','bt2020-12','iec61966-2-1','smpte240m','gamma22','gamma28','linear')
    if matrix not in unknown+matrices+('gbr','rgb'):raise ValueError('Unsupported source colour matrix: '+str(matrix))
    if primaries not in unknown+prim:raise ValueError('Unsupported source colour primaries: '+str(primaries))
    if transfer not in unknown+trc:raise ValueError('Unsupported source transfer: '+str(transfer))
    rgb=matrix in ('gbr','rgb') or str(meta.get('pix_fmt','')).startswith(('rgb','bgr','gbr'))
    # Convert RGB through a BT.709 matrix before transfer/primary conversion.
    prefix=',scale=iw:ih:in_range=auto:out_range=tv:out_color_matrix=bt709,format=yuv420p' if rgb else ''
    space=matrix if matrix in matrices else 'bt709'
    ip=primaries if primaries in prim else 'bt709'
    it=transfer if transfer in trc else ('iec61966-2-1' if rgb else 'bt709')
    if (space,ip,it)!=('bt709','bt709','bt709') or rng=='pc' and not rgb:
        return prefix+f',colorspace=ispace={space}:iprimaries={ip}:itrc={it}:irange={"pc" if rng=="pc" and not rgb else "tv"}:all=bt709:range=tv:format=yuv420p'
    return prefix
def output_size(cfg):return (1440,2560) if choice(cfg,'export_resolution',RESOLUTIONS)==RESOLUTIONS[1] else (1080,1920)
def audio_fade(cfg,duration):
    n=min(numeric(cfg,'audio_fade',0,2),duration/2)
    return f',afade=t=in:st=0:d={n:.6f},afade=t=out:st={duration-n:.6f}:d={n:.6f}' if n else ''
def encode_args(cfg,threads,listed,draft=False):
    if draft:return None,['-c:v','libx264','-preset','ultrafast','-crf','25','-threads',str(threads)]
    codec=choice(cfg,'export_codec',CODECS);q=choice(cfg,'export_quality',QUALITY)
    cq,crf,preset,x264,x265,svt=PROFILES[q]
    hw={'H.264 (recommended)':'h264_nvenc','H.265 / HEVC':'hevc_nvenc','AV1':'av1_nvenc'}[codec]
    cpu={'H.264 (recommended)':'libx264','H.265 / HEVC':'libx265','AV1':'libsvtav1'}[codec]
    # Keep GOP reasonably short for editing and playback. Fixed 60fps full output.
    gpu=['-c:v',hw,'-preset',preset,'-rc','vbr','-cq',str(cq),'-b:v','0','-g','120']
    if hw=='h264_nvenc':gpu+=['-profile:v','high','-bf','2']
    if hw=='hevc_nvenc':gpu+=['-tag:v','hvc1']
    if cpu=='libx264':sw=['-c:v',cpu,'-preset',x264,'-crf',str(crf),'-threads',str(threads),'-profile:v','high','-g','120','-bf','2']
    elif cpu=='libx265':sw=['-c:v',cpu,'-preset',x265,'-crf',str(crf+3),'-threads',str(threads),'-x265-params',f'pools={threads}:frame-threads=1','-g','120','-tag:v','hvc1']
    else:sw=['-c:v',cpu,'-preset',svt,'-crf',str(crf+7),'-threads',str(threads),'-g','120']
    available=set(re.findall(r'^\s*V\S{5}\s+(\S+)',listed,re.M))
    return (gpu if cfg.get('gpu') and hw in available else None),(sw if cpu in available else None)
def validate(cfg,meta):
    choice(cfg,'export_codec',CODECS);choice(cfg,'export_quality',QUALITY);output_size(cfg)
    color_filter(cfg);source_filter(meta)
    choice(cfg,'audio_bitrate',('192','256','320'));numeric(cfg,'audio_fade',0,2)
