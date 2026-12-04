"""Merge compatible camera segments only in the renderer; timeline semantics stay unchanged."""
import math

def merge_segments(segments):
    result=[]
    for src in segments:
        s=dict(src)
        if result:
            prev=result[-1]
            compatible=all(prev[k]==s[k] for k in ('speed','zoom','fill'))
            continuous=all(abs(prev[k+'1']-s[k+'0'])<1e-7 for k in ('x','y'))
            adjacent=abs(prev['start']+prev['length']-s['start'])<1e-6 and abs(prev['out']+prev['duration']-s['out'])<1e-6
            if compatible and continuous and adjacent:
                points=prev.setdefault('camera_points',[(0,prev['x0'],prev['y0']),(prev['length'],prev['x1'],prev['y1'])])
                prev['length']+=s['length'];prev['duration']+=s['duration']
                prev['x1']=s['x1'];prev['y1']=s['y1'];points.append((prev['length'],s['x1'],s['y1']))
                continue
        result.append(s)
    return result

def expression(s,axis):
    """Piecewise-linear crop position in source-relative time. Values are validated by plan()."""
    index=1 if axis=='x' else 2
    pts=s.get('camera_points') or [(0,s[axis+'0'] if axis=='x' else s['x0'],s['y0']),(s['length'],s['x1'],s['y1'])]
    def f(t):return f'{float(t):.9f}'
    expr=f(pts[-1][index])
    for a,b in reversed(list(zip(pts,pts[1:]))):
        dt=max(.000001,b[0]-a[0]);v=a[index];delta=b[index]-v
        linear=f'({f(v)}+({f(delta)})*max(0,min(1,(t-{f(a[0])})/{f(dt)})))'
        expr=f'if(lt(t,{f(b[0])}),{linear},{expr})'
    return '('+expr+')'
