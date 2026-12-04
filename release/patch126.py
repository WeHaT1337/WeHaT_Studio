from pathlib import Path

def replace(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b,1)

def patch(d):
    s=d['studio.py'].decode();s=replace(s,'import changelog_ui\n','import changelog_ui\nimport studio_theme\n')
    s=replace(s,'self.text_sizes=(10,12,14,16,18,20)',"choice=prefs.get('theme','Dark' if prefs.get('dark',True) else 'Light')\n        self.theme_choice=tk.StringVar(value=choice if choice in studio_theme.THEMES else 'Dark')\n        self.text_sizes=(10,12,14,16,18,20)")
    s=replace(s,"self.dark=tk.BooleanVar(value=prefs.get('dark',True))","self.dark=tk.BooleanVar(value=self.theme_choice.get()!='Light')")
    s=replace(s,"ttk.Checkbutton(header,text='Dark mode',variable=self.dark,command=self.apply_theme).grid(row=0,column=1,padx=(5,8));",'')
    a=s.index('    def apply_theme(self):');b=s.index('    def resize_tab(',a)
    s=s[:a]+"    def apply_theme(self):\n        self.dark.set(self.theme_choice.get()!='Light')\n        studio_theme.apply(self)\n"+s[b:]
    s=replace(s,'dict(dark=self.dark.get(),folder=', 'dict(theme=self.theme_choice.get(),dark=self.dark.get(),folder=')
    d['studio.py']=s.encode()
    s=d['changelog_ui.py'].decode();s=replace(s,'import updater\n','import updater\nimport studio_theme\n')
    s=replace(s,"bg,fg=('#252a34','#eef2f8') if app.dark.get() else ('#ffffff','#17212e')","p=studio_theme.palette(app);bg,fg=p['field'],p['fg']") if s.count("bg,fg=('#252a34','#eef2f8') if app.dark.get() else ('#ffffff','#17212e')")==1 else s.replace("bg,fg=('#252a34','#eef2f8') if app.dark.get() else ('#ffffff','#17212e')","p=studio_theme.palette(app);bg,fg=p['field'],p['fg']")
    a=s.index("    ttk.Checkbutton(appearance,text='Dark mode'");b=s.index("    ttk.Label(appearance,text='Interface changes",a)
    s=s[:a]+"    ttk.Label(appearance,text='Theme',font=app.bold_font).pack(anchor='w',pady=(12,4))\n    theme=ttk.Combobox(appearance,textvariable=app.theme_choice,values=studio_theme.THEMES,state='readonly');theme.pack(fill='x',pady=(0,12))\n    theme.bind('<<ComboboxSelected>>',lambda e:(app.apply_theme(),refresh()))\n    ttk.Label(appearance,text='Interface text size',font=app.bold_font).pack(anchor='w',pady=(12,0))\n    studio_theme.size_slider(app,appearance)\n"+s[b:]
    s=replace(s,"    top.bind('<Escape>',lambda e:top.destroy())\n    return top\n","    top.bind('<Escape>',lambda e:top.destroy())\n    def recolor(*_):\n        if top.winfo_exists():top.configure(bg=studio_theme.palette(app)['bg'])\n    recolor();theme.bind('<<ComboboxSelected>>',recolor,add='+')\n    return top\n")
    d['changelog_ui.py']=s.encode();d['studio_theme.py']=Path(__file__).with_name('studio_theme.py').read_bytes()
    d['updater.py']=replace(d['updater.py'].decode(),"VERSION = '1.2.5'","VERSION = '1.2.6'").encode()
    d['START_HERE.txt']=replace(d['START_HERE.txt'].decode(),'WEHAT STUDIO 1.2.5','WEHAT STUDIO 1.2.6').encode()
    d['CHANGELOG.txt']=b'1.2.6 \xe2\x80\x94 Studio+ appearance\n- Add Studio+ alongside Light and Dark with rounded controls and berry accents.\n- Replace text size radio buttons with a slider (10 to 20 pt).\n- Persist selected theme and preserve existing preferences.\n- Rendering engine unchanged.\n\n'+d['CHANGELOG.txt']
    return d
