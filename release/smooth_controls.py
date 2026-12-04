"""Antialiased controls and continuous slider motion using only the standard library."""
import base64
import math
import struct
import zlib
import tkinter as tk
from tkinter import ttk


def shape_image(root,w,h,r,fill,border=None,thumb=None):
    """Generate RGBA PNG with 4x4 pixel coverage sampling, including alpha."""
    def rgb(c):
        return tuple(bytes.fromhex(c.lstrip('#'))) if c else None
    body,edge=rgb(fill),rgb(border)
    def inside(x,y,inset):
        if not (inset<=x<w-inset and inset<=y<h-inset):return False
        rad=max(0,r-inset)
        cx=max(inset+rad,min(w-inset-rad,x))
        cy=max(inset+rad,min(h-inset-rad,y))
        return (x-cx)**2+(y-cy)**2<=rad*rad
    rows=bytearray()
    for y in range(h):
        rows.append(0)
        for x in range(w):
            rr=gg=bb=count=0
            for sy in range(4):
                for sx in range(4):
                    px=x+(sx+.5)/4;py=y+(sy+.5)/4
                    if not inside(px,py,0):continue
                    color=edge if edge and not inside(px,py,1) else body
                    if thumb is not None and (px-thumb)**2+(py-h/2)**2<=8**2:color=(255,255,255)
                    if color is not None:
                        rr+=color[0];gg+=color[1];bb+=color[2];count+=1
            rows.extend((round(rr/count),round(gg/count),round(bb/count),round(255*count/16)) if count else (0,0,0,0))
    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data)&0xffffffff)
    png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b'')
    return tk.PhotoImage(master=root,data=base64.b64encode(png).decode('ascii'),format='png')


def size_slider(app,parent):
    from studio_theme import palette
    row=ttk.Frame(parent);row.pack(fill='x',pady=(8,4));value=ttk.Label(row,font=app.bold_font,width=6,anchor='e');value.pack(side='right',padx=(12,0))
    scale=tk.Canvas(row,height=40,width=180,highlightthickness=0,takefocus=True,cursor='hand2');scale.pack(side='left',fill='x',expand=True)
    pending=float(app.text_size.get());dragging=False;colors=None;images={};displayed=None
    # Create once; move the existing items instead of rebuilding on every event.
    track=scale.create_rectangle(0,0,0,0,width=0);left=scale.create_image(0,0);right=scale.create_image(0,0)
    fill=scale.create_rectangle(0,0,0,0,width=0);fleft=scale.create_image(0,0);fright=scale.create_image(0,0)
    ring=scale.create_image(0,0,state='hidden');handle=scale.create_image(0,0,tags=('size_thumb',))
    def draw(*_):
        nonlocal colors,images,displayed
        p=palette(app);key=(p['bg'],p['edge'],p['accent'],p['fg'])
        if key!=colors:
            colors=key
            images={k:shape_image(scale,*args) for k,args in {
                'track':(8,8,4,p['edge']), 'fill':(8,8,4,p['accent']),
                'thumb':(22,22,11,p['accent'],p['fg']), 'focus':(30,30,15,None,p['accent'])}.items()}
            scale.configure(bg=p['bg']);scale.itemconfigure(track,fill=p['edge']);scale.itemconfigure(fill,fill=p['accent'])
            for i,k in ((left,'track'),(right,'track'),(fleft,'fill'),(fright,'fill'),(ring,'focus'),(handle,'thumb')):scale.itemconfigure(i,image=images[k])
        w=max(34,scale.winfo_width());y=scale.winfo_height()/2;x=16+(w-32)*(pending-10)/10
        scale.coords(track,16,y-4,w-16,y+4);scale.coords(left,16,y);scale.coords(right,w-16,y)
        scale.coords(fill,16,y-4,x,y+4);scale.coords(fleft,16,y);scale.coords(fright,x,y)
        for i in (fill,fleft,fright):scale.itemconfigure(i,state='normal' if pending>10 else 'hidden')
        scale.coords(ring,x,y);scale.coords(handle,x,y);scale.itemconfigure(ring,state='normal' if scale.focus_get()==scale else 'hidden')
        n=round(pending)
        if displayed!=n:displayed=n;value.configure(text=f'{n} pt')
    def change(n):
        nonlocal pending
        pending=max(10.,min(20.,float(n)));draw()
    def commit():
        nonlocal pending
        pending=float(round(pending));draw()
        if int(pending)!=app.text_size.get():app.set_text_size(int(pending))
    def pointer(e):change(10+10*max(0,min(1,(e.x-16)/max(1,scale.winfo_width()-32))))
    def press(e):
        nonlocal dragging
        dragging=True;scale.focus_set();pointer(e)
    def motion(e):
        if dragging:pointer(e)
    def release(e):
        nonlocal dragging
        if dragging:pointer(e);dragging=False;commit()
    def lose_focus(e):
        nonlocal dragging
        if dragging:dragging=False;commit()
        draw()
    for event in ('<Configure>','<FocusIn>','<<ThemeChanged>>'):scale.bind(event,draw)
    scale.bind('<FocusOut>',lose_focus);scale.bind('<Button-1>',press);scale.bind('<B1-Motion>',motion);scale.bind('<ButtonRelease-1>',release)
    for key,delta in [('Left',-1),('Down',-1),('Right',1),('Up',1)]:
        def step(e,d=delta):change(round(pending)+d);commit();return 'break'
        scale.bind('<'+key+'>',step)
    def edge(e,n):change(n);commit();return 'break'
    scale.bind('<Home>',lambda e:edge(e,10));scale.bind('<End>',lambda e:edge(e,20))
    labels=ttk.Frame(parent);labels.pack(fill='x');ttk.Label(labels,text='10 pt · Small',style='Hint.TLabel').pack(side='left');ttk.Label(labels,text='20 pt · Extra large',style='Hint.TLabel').pack(side='right')
    draw();return scale


def percent_slider(parent,entry_var):
    """Keep the visual slider continuous while the numeric entry stays integer."""
    position=tk.DoubleVar(master=parent,value=float(entry_var.get()));guard=False
    def moved(v):
        nonlocal guard
        if guard:return
        guard=True
        try:
            text=str(round(float(v)))
            if entry_var.get()!=text:entry_var.set(text)
        finally:guard=False
    slider=ttk.Scale(parent,from_=0,to=100,variable=position,command=moved)
    def sync(*_):
        if guard:return
        try:
            v=float(entry_var.get())
            if math.isfinite(v):position.set(max(0,min(100,v)))
        except ValueError:pass
    entry_var.trace_add('write',sync)
    slider._position=position
    return slider
