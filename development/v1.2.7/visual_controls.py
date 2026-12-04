"""Small cached antialiased icons and a rounded preset field, no stretched alpha tiles."""
import math, struct, zlib, base64, tkinter as tk
from tkinter import ttk
from smooth_controls import shape_image
from studio_theme import palette

PATHS={
 'open': [[(2,7),(2,4),(8,4),(10,7),(21,7),(21,20),(2,20),(2,7)],[(2,11),(22,11),(19,20)]],
 'save': [[(3,3),(18,3),(21,6),(21,21),(3,21),(3,3)],[(7,3),(7,10),(17,10),(17,3)],[(7,21),(7,14),(17,14),(17,21)]],
 'undo': [[(8,5),(3,10),(8,15)],[(3,10),(14,10),(18,11),(21,15),(20,19)]],
 'redo': [[(16,5),(21,10),(16,15)],[(21,10),(10,10),(6,11),(3,15),(4,19)]],
 'plus': [[(12,5),(12,19)],[(5,12),(19,12)]],
 'trash': [[(4,6),(20,6)],[(9,6),(9,3),(15,3),(15,6)],[(6,6),(7,21),(17,21),(18,6)],[(10,10),(10,17)],[(14,10),(14,17)]]}
gear=[]
for i in range(32):
    a=2*math.pi*i/32;r=10 if i%4 in (1,2) else 7.7;gear.append((12+r*math.cos(a),12+r*math.sin(a)))
PATHS['settings']=[gear+[gear[0]],[(12+3.4*math.cos(i*math.tau/24),12+3.4*math.sin(i*math.tau/24)) for i in range(25)]]

def icon(app,name,color,size=22):
    cache=getattr(app,'_visual_icons',None)
    if cache is None:cache=app._visual_icons={}
    key=(name,color,size)
    if key in cache:return cache[key]
    seg=[(a,b) for line in PATHS[name] for a,b in zip(line,line[1:])];rgb=bytes.fromhex(color[1:]);raw=bytearray()
    def dist(x,y,a,b):
        dx=b[0]-a[0];dy=b[1]-a[1];t=max(0,min(1,((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy or 1)))
        return (x-a[0]-t*dx)**2+(y-a[1]-t*dy)**2
    for y in range(size):
        raw.append(0)
        for x in range(size):
            n=sum(any(dist((x+(i+.5)/3)*24/size,(y+(j+.5)/3)*24/size,a,b)<.95**2 for a,b in seg) for i in range(3) for j in range(3));raw.extend(rgb);raw.append(round(n*255/9))
    def chunk(t,d):return struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d)&0xffffffff)
    data=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',size,size,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b'')
    cache[key]=tk.PhotoImage(master=app,data=base64.b64encode(data).decode(),format='png');return cache[key]

def toolbar_icons(app):
    p=palette(app);size=max(18,min(28,app.text_size.get()+7));s=ttk.Style(app)
    for name,b in app.toolbar_buttons:
        b.configure(image=icon(app,name,p['fg'],size),compound='left',style='Toolbar.TButton' if app.theme_choice.get()=='Studio+' else 'TButton')
    if app.theme_choice.get()=='Studio+':
        if 'Toolbar.round' not in s.element_names():
            # Only five fixed-width toolbar buttons use this image style; no expanding surfaces.
            im=shape_image(app,220,48,9,p['surface'],p['edge']);hover=shape_image(app,220,48,9,p['hover'],p['accent']);app._toolbar_images=(im,hover)
            s.element_create('Toolbar.round','image',im,('active',hover),('focus',hover),border=10,width=24,height=24,sticky='nsew')
            s.layout('Toolbar.TButton',[('Toolbar.round',{'sticky':'nswe','children':[('Button.padding',{'sticky':'nswe','children':[('Button.label',{'sticky':'nswe'})]})]})])
        s.configure('Toolbar.TButton',font=app.ui_font,foreground=p['fg'],padding=(9,7),background=p['bg'])
    if hasattr(app,'channel_field'):app.channel_field.refresh()

def field_styles(app):
    p=palette(app);s=ttk.Style(app)
    if app.theme_choice.get()=='Studio+':
        s.layout('Preset.TEntry',[('Entry.padding',{'sticky':'nswe','children':[('Entry.textarea',{'sticky':'nswe'})]})])
        s.layout('Preset.TCombobox',[('Combobox.downarrow',{'side':'right','sticky':'ns'}),('Combobox.padding',{'sticky':'nswe','children':[('Combobox.textarea',{'sticky':'nswe'})]})])
        for n in ('Preset.TEntry','Preset.TCombobox'):
            s.configure(n,fieldbackground=p['field'],background=p['field'],foreground=p['fg'],arrowcolor=p['fg'],insertcolor=p['fg'],padding=0,borderwidth=0,relief='flat')
            s.map(n,fieldbackground=[('readonly',p['field'])],background=[('readonly',p['field']),('active',p['field'])],foreground=[('readonly',p['fg'])],selectbackground=[('readonly',p['field'])],selectforeground=[('readonly',p['fg'])])

class PresetField(tk.Canvas):
    def __init__(self,app,parent):
        super().__init__(parent,height=40,width=70,highlightthickness=0,bd=0);self.app=app;self.child=None;self.key=None;self.caps=None
        self.left=self.create_image(0,0,anchor='nw');self.right=self.create_image(0,0,anchor='nw');self.middle=self.create_rectangle(0,0,0,0,width=0);self.inner=self.create_rectangle(0,0,0,0,width=0)
        self.bind('<Configure>',self.draw)
    def install(self,w):
        self.child=w;self.refresh();w.bind('<FocusIn>',self.draw,add='+');w.bind('<FocusOut>',self.draw,add='+')
    def refresh(self):
        if self.child is None:return
        field_styles(self.app);plus=self.app.theme_choice.get()=='Studio+';kind='TCombobox' if isinstance(self.child,ttk.Combobox) else 'TEntry'
        self.child.configure(style='Preset.'+kind if plus else kind);h=self.child.winfo_reqheight()+ (14 if plus else 0)
        self.configure(height=h);pad=11 if plus else 0;vpad=6 if plus else 0
        self.child.place(x=pad,y=vpad,relwidth=1,width=-2*pad,relheight=1,height=-2*vpad);self.draw()
    def draw(self,*_):
        if self.child is None:return
        p=palette(self.app);plus=self.app.theme_choice.get()=='Studio+';self.configure(bg=p['bg']);w=self.winfo_width();h=self.winfo_height();r=min(12,max(3,h//2));edge=p['accent'] if self.child.focus_get()==self.child else p['edge'];key=(h,r,p['field'],edge)
        if not plus:
            for i in (self.left,self.right,self.middle,self.inner):self.itemconfigure(i,state='hidden')
            return
        if h<6 or w<2*r:return
        if key!=self.key:
            self.caps=shape_image(self,2*r,h,r,p['field'],edge);self.key=key
            self.itemconfigure(self.left,image=self.caps);self.itemconfigure(self.right,image=self.caps)
        for i in (self.left,self.right,self.middle,self.inner):self.itemconfigure(i,state='normal')
        self.coords(self.left,0,0);self.coords(self.right,w-2*r,0);self.coords(self.middle,r,0,w-r,h);self.itemconfigure(self.middle,fill=edge);self.coords(self.inner,r,1,w-r,h-1);self.itemconfigure(self.inner,fill=p['field'])
