"""Studio+ visuals, using Tk's own image elements (no dependencies)."""
import tkinter as tk
from tkinter import ttk, font as tkfont

THEMES=('Light','Dark','Studio+')
PLUS=dict(bg='#191a20',surface='#25262e',field='#202129',fg='#f2eff5',muted='#b5b1c0',accent='#ec4c89',hover='#3a2b3b',edge='#383944')

def palette(app):
    if app.theme_choice.get()=='Studio+':return PLUS
    if app.dark.get():return dict(bg='#181b22',surface='#232833',field='#303644',fg='#edf0f7',muted='#a9b5c8',accent='#365f9a',hover='#365f9a',edge='#303644')
    return dict(bg='#f1f3f6',surface='#ffffff',field='#ffffff',fg='#1c2330',muted='#536071',accent='#386cb5',hover='#c8defc',edge='#c7d0de')

def rounded(app,w,h,r,fill,border=None,thumb=None):
    im=tk.PhotoImage(master=app,width=w,height=h)
    def inside(x,y,inset):
        if not (inset<=x<w-inset and inset<=y<h-inset):return False
        rad=max(0,r-inset);cx=max(inset+rad,min(w-inset-rad-1,x));cy=max(inset+rad,min(h-inset-rad-1,y))
        return (x-cx)**2+(y-cy)**2<=rad*rad
    for y in range(h):
        for x in range(w):
            if inside(x,y,0):
                c=border if border and not inside(x,y,1) else fill
                if thumb is not None and (x-thumb)**2+(y-(h-1)/2)**2<=8**2:c='#ffffff'
                im.put(c,(x,y))
    app._theme_images.append(im);return im

def init_plus(app):
    s=ttk.Style(app)
    if 'StudioPlus' in s.theme_names():return
    s.theme_create('StudioPlus',parent='clam');s.theme_use('StudioPlus');app._theme_images=[];p=PLUS
    def box(fill,border=None):return rounded(app,28,28,8,fill,border)
    def elem(name,normal,*states,**kw):s.element_create(name,'image',normal,*states,**kw)
    elem('Plus.button',box(p['surface'],p['edge']),('disabled',box(p['bg'],p['edge'])),('pressed',box('#583248')),('active',box(p['hover'],p['accent'])),('focus',box(p['surface'],p['accent'])),border=9,sticky='nsew')
    elem('Plus.primary',box('#be3269'),('disabled',box(p['bg'],p['edge'])),('active',box('#cf407a')),('focus',box('#be3269','#ffffff')),border=9,sticky='nsew')
    elem('Plus.field',box(p['field'],p['edge']),('focus',box(p['field'],p['accent'])),border=9,sticky='nsew')
    elem('Plus.tab',box(p['surface']),('selected',box('#48283d')),('active',box(p['hover'])),border=9,sticky='nsew')
    elem('Plus.switch',rounded(app,44,24,12,'#51515c',thumb=12),('disabled','selected',rounded(app,44,24,12,'#74445b',thumb=31)),('disabled',rounded(app,44,24,12,'#35353d',thumb=12)),('selected',rounded(app,44,24,12,p['accent'],thumb=31)),sticky='')
    elem('Plus.trough',rounded(app,24,10,5,'#41414b'),border=5,sticky='ew')
    elem('Plus.thumb',rounded(app,22,22,11,p['accent']),('active',rounded(app,22,22,11,'#ff86b1')),sticky='')
    def swap(layout,old,new):
        return [(new if n==old else n,{**d,**({'children':swap(d['children'],old,new)} if 'children' in d else {})}) for n,d in layout]
    for style,old,new in [('TButton','Button.border','Plus.button'),('TEntry','Entry.field','Plus.field'),('TCombobox','Combobox.field','Plus.field'),('TNotebook.Tab','Notebook.tab','Plus.tab'),('TCheckbutton','Checkbutton.indicator','Plus.switch'),('Horizontal.TScale','Horizontal.Scale.trough','Plus.trough')]:s.layout(style,swap(s.layout(style),old,new))
    s.layout('Horizontal.TScale',swap(s.layout('Horizontal.TScale'),'Horizontal.Scale.slider','Plus.thumb'))
    # Clam's native focus element can hide labels inside custom image borders.
    s.layout('TButton',[('Plus.button',{'sticky':'nswe','children':[('Button.padding',{'sticky':'nswe','children':[('Button.label',{'sticky':'nswe'})]})]})])
    s.layout('Primary.TButton',swap(s.layout('TButton'),'Plus.button','Plus.primary'))

def apply(app):
    plus=app.theme_choice.get()=='Studio+';p=palette(app);s=ttk.Style(app)
    if plus:init_plus(app)
    s.theme_use('StudioPlus' if plus else 'clam')
    bg,surface,field,fg,muted,accent,edge=(p[k] for k in ('bg','surface','field','fg','muted','accent','edge'))
    app.configure(bg=bg)
    families=set(tkfont.families(app));family='Segoe UI Variable Text' if plus and 'Segoe UI Variable Text' in families else 'Segoe UI'
    for f in (app.ui_font,app.bold_font,app.heading_font,app.dropdown_font):f.configure(family=family)
    app.apply_fonts()
    s.configure('.',background=bg,foreground=fg,font=app.ui_font,bordercolor=edge,lightcolor=edge,darkcolor=edge,focuscolor=accent)
    s.configure('TFrame',background=bg);s.configure('TLabel',background=bg,foreground=fg);s.configure('Hint.TLabel',foreground=muted)
    s.configure('TEntry',fieldbackground=field,foreground=fg,insertcolor=fg,padding=6 if plus else 2)
    s.configure('TCombobox',fieldbackground=field,background=surface,foreground=fg,arrowcolor=fg,padding=5 if plus else 2)
    s.map('TCombobox',fieldbackground=[('readonly',field)],foreground=[('readonly',fg)],selectbackground=[('readonly',field)],selectforeground=[('readonly',fg)])
    s.configure('TButton',background=surface,foreground=fg,anchor='center',padding=(10,8) if plus else 6);s.map('TButton',background=[('disabled',bg),('active',p['hover'])],foreground=[('disabled',muted)])
    s.configure('Primary.TButton',anchor='center',background=bg if plus else surface,foreground='#ffffff' if plus else fg);s.map('Primary.TButton',foreground=[('disabled',muted)],background=[('active',p['hover'])])
    s.configure('TCheckbutton',background=bg,foreground=fg,indicatorcolor=field,padding=(3,4) if plus else 0);s.map('TCheckbutton',background=[('active',bg)],indicatorcolor=[('selected',accent)])
    s.configure('TNotebook',background=bg,borderwidth=0 if plus else 1);s.configure('TNotebook.Tab',background=surface,foreground=fg,padding=(12,9) if plus else (9,7));s.map('TNotebook.Tab',background=[('selected',p['hover']),('active',field)])
    s.configure('Horizontal.TScale',background=bg,troughcolor=field);s.configure('Horizontal.TProgressbar',background=accent,troughcolor=field);s.configure('Vertical.TScrollbar',background=surface,troughcolor=bg,arrowcolor=fg)
    app.caption_text.configure(bg=field,fg=fg,insertbackground=fg,selectbackground=accent);app.option_add('*TCombobox*Listbox.background',field);app.option_add('*TCombobox*Listbox.foreground',fg)
    for c in app.tab_canvases:c.configure(bg=bg)
    app.export_button.configure(style='Primary.TButton' if plus else 'TButton')
    app.save_settings();app.draw_timeline();app.redraw_preview()

def size_slider(app,parent):
    """Color-filled slider with mouse and keyboard interaction."""
    row=ttk.Frame(parent);row.pack(fill='x',pady=(8,4));value=ttk.Label(row,font=app.bold_font);value.pack(side='right',padx=(12,0))
    scale=tk.Canvas(row,height=38,width=180,highlightthickness=0,takefocus=True,cursor='hand2');scale.pack(side='left',fill='x',expand=True)
    def draw(*_):
        p=palette(app);w=max(36,scale.winfo_width());h=scale.winfo_height();x=12+(w-24)*(app.text_size.get()-10)/10;y=h/2
        scale.configure(bg=p['bg']);scale.delete('all')
        scale.create_line(12,y,w-12,y,fill=p['edge'],width=9,capstyle='round');scale.create_line(12,y,max(12.1,x),y,fill=p['accent'],width=9,capstyle='round')
        scale.create_oval(x-10,y-10,x+10,y+10,fill=p['accent'],outline=p['fg'],width=2)
        if scale.focus_get()==scale:scale.create_oval(x-15,y-15,x+15,y+15,outline=p['accent'],width=1)
        value.configure(text=f'{app.text_size.get()} pt')
    def change(n):
        n=min(app.text_sizes,key=lambda x:abs(x-n))
        if n!=app.text_size.get():app.set_text_size(n)
        draw()
    def pointer(e):
        scale.focus_set();change(10+10*max(0,min(1,(e.x-12)/max(1,scale.winfo_width()-24))))
    for event in ('<Configure>','<FocusIn>','<FocusOut>','<<ThemeChanged>>'):scale.bind(event,draw)
    scale.bind('<Button-1>',pointer);scale.bind('<B1-Motion>',pointer)
    for key,delta in [('Left',-2),('Down',-2),('Right',2),('Up',2)]:
        def step(e,d=delta):change(max(10,min(20,app.text_size.get()+d)));return 'break'
        scale.bind('<'+key+'>',step)
    scale.bind('<Home>',lambda e:change(10));scale.bind('<End>',lambda e:change(20))
    labels=ttk.Frame(parent);labels.pack(fill='x');ttk.Label(labels,text='10 pt · Small',style='Hint.TLabel').pack(side='left');ttk.Label(labels,text='20 pt · Extra large',style='Hint.TLabel').pack(side='right')
    draw();return scale
