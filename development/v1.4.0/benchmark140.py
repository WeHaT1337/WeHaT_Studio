"""Local annotated-video evaluation. Never sends recordings, models or labels anywhere.

Labels JSON:
{"frames":[{"frame":0,"box":[left,top,right,bottom]},
           {"frame":10,"box":null}]}  # null means target not visible
Boxes are normalized to the original source frame, indices relative to trimmed start at 10 FPS.
"""
import argparse,json,math,threading,time
from pathlib import Path
import tracking140 as tr
import shorts_engine as engine
import tracker132 as basic

def area(box):return max(0,box[2]-box[0])*max(0,box[3]-box[1])
def intersection(a,b):return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
def iou(a,b):return intersection(a,b)/max(1e-12,area(a)+area(b)-intersection(a,b))
def measure(spec,result,labels):
    w,h=spec['w'],spec['h'];zoom=result['zoom'];cw=min(w,h*9/16)/zoom;ch=min(h,w*16/9)/zoom
    checked=set();visible=0;hidden=0;matches=0;covered=0;wrong=0;flagged_visible=0;flagged_hidden=0;errors=[];overlaps=[];coverage=[]
    flags=set(round(t*tr.RATE) for t in result['uncertain'])
    for item in labels:
        i=int(item['frame'])
        if i in checked or not 0<=i<result['frames']:raise ValueError('Label frame is duplicate or outside the analyzed range.')
        checked.add(i);truth=item['box'];flagged=i in flags
        if truth is None:
            hidden+=1;flagged_hidden+=flagged;continue
        truth=tr.validate_box(truth);visible+=1
        box=tr.normalized(result['boxes'][i],w,h)
        j=iou(truth,box);overlaps.append(j)
        px,py=basic.position(result['points'],i/tr.RATE);x=(w-cw)*px/100;y=(h-ch)*py/100
        crop=[x/w,y/h,(x+cw)/w,(y+ch)/h]
        c=intersection(truth,crop)/max(1e-12,area(truth));coverage.append(c)
        good=j>=.5;in_frame=c>=.9
        matches+=good;covered+=in_frame;flagged_visible+=flagged
        if not good and not flagged:wrong+=1
        if not good or not in_frame or flagged:
            errors.append(dict(frame=i,time=i/tr.RATE,iou=round(j,3),crop_coverage=round(c,3),flagged=flagged))
    def ratio(a,b):return round(a/b,4) if b else None
    return dict(labeled_visible=visible,labeled_hidden=hidden,identity_iou_ge_0_5=ratio(matches,visible),
        mean_box_iou=ratio(sum(overlaps),visible),crop_coverage_ge_0_9=ratio(covered,visible),
        mean_crop_coverage=ratio(sum(coverage),visible),unflagged_identity_errors=wrong,
        flagged_visible=flagged_visible,hidden_frames_flagged=ratio(flagged_hidden,hidden),review=errors)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path);parser.add_argument('labels',type=Path)
    parser.add_argument('--start',type=float,required=True);parser.add_argument('--end',type=float,required=True)
    parser.add_argument('--mode',choices=tr.MODES,default='Click to track');parser.add_argument('--model',default='')
    parser.add_argument('--roi',nargs=4,type=float);parser.add_argument('--cpu',action='store_true');parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();meta=engine.probe(args.source)
    data=json.loads(args.labels.read_text(encoding='utf-8'));labels=data['frames'];anchors=data.get('corrections',[])
    opts=dict(tr.DEFAULT,mode=args.mode,model=args.model,gpu=not args.cpu)
    s=tr.spec(args.source,args.start,args.end,meta['width'],meta['height'],opts,args.roi,anchors)
    began=time.perf_counter();cancel=threading.Event()
    try:result,_=tr.analyze(s,cancel,preview=False)
    except KeyboardInterrupt:cancel.set();raise
    metrics=measure(s,result,labels);metrics.update(backend=result['backend'],seconds=round(time.perf_counter()-began,3),frames=result['frames'],mode=args.mode)
    if args.output.exists():raise FileExistsError('Refusing to overwrite an existing report.')
    with args.output.open('x',encoding='utf-8') as f:json.dump(metrics,f,indent=2)
    print(json.dumps(metrics,indent=2))
if __name__=='__main__':main()
