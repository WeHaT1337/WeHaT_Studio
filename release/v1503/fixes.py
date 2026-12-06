"""Targeted Windows subprocess and Creator workspace layout fixes."""
def patch(files):
    def edit(n,a,b,count=1):
        s=files[n].decode("utf-8")
        assert s.count(a)==count,(n,a,s.count(a))
        files[n]=s.replace(a,b).encode("utf-8")
    edit("highlights.py","SCHEMA = 1",'''def hidden_process():
    """Platform-specific flags; never spawn a visible Windows console."""
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}

SCHEMA = 1''')
    edit("highlights.py","subprocess.check_output(cmd, timeout=30)","subprocess.check_output(cmd, timeout=30, **hidden_process())")
    edit("highlights.py","subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err)","subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err, **hidden_process())")
    edit("semantic150.py","from production import candidate_plan","from production import candidate_plan\nfrom highlights import hidden_process")
    edit("semantic150.py",'"pipe:1"],timeout=25)','"pipe:1"],timeout=25,**hidden_process())',2)
    edit("semantic150.py",'check=True,timeout=120)','check=True,timeout=120,**hidden_process())')
    edit("production.py","from highlights import PROFILES, atomic_json, probe","from highlights import PROFILES, atomic_json, probe, hidden_process")
    edit("production.py","subprocess.Popen(cmd,cwd=cwd,stdout=subprocess.DEVNULL,stderr=err)","subprocess.Popen(cmd,cwd=cwd,stdout=subprocess.DEVNULL,stderr=err,**hidden_process())")
    edit("model_runtime150.py",'kw={"creationflags":subprocess.CREATE_NO_WINDOW} if os.name=="nt" else {}','kw=highlights.hidden_process()')
    n="creator150.py"
    edit(n,'    top.minsize(min(760,app.winfo_screenwidth()-60),min(500,app.winfo_screenheight()-70))',
        '    top.minsize(min(760,app.winfo_screenwidth()-60),min(540,app.winfo_screenheight()-70))')
    edit(n,'    body=ttk.Frame(top,padding=14);body.pack(fill="both",expand=True)',
        '''    body=ttk.Frame(top,padding=12);body.pack(fill="both",expand=True)
    # Reserve action space before the expanding table is packed. Never
    # allow the result table to consume the button row at smaller sizes.
    footer=ttk.Frame(body);footer.pack(side="bottom",fill="x")''')
    edit(n,'    settings=ttk.Frame(body);settings.pack(fill="x",pady=5)\n    for label,var,values in (("Style",profile,list(STYLES)),("Target clips",count,["5","10","15","20","30"]),\n                            ("Scan FPS",rate,["1","2","4"])):\n        ttk.Label(settings,text=label).pack(side="left",padx=(0,4))\n        ttk.Combobox(settings,textvariable=var,values=values,state="readonly",width=12).pack(side="left",padx=(0,12))\n    ttk.Checkbutton(settings,text="Try smart tracking",variable=use_tracking).pack(side="left")\n    ttk.Button(settings,text="Save channel style",command=lambda:(save_profile(app.vars["channel"].get(),profile.get()),status.set("Creator style saved for this channel."))).pack(side="left",padx=4)',
        '''    settings=ttk.Frame(body);settings.pack(fill="x",pady=3)
    for i,(label,var,values) in enumerate((("Style",profile,list(STYLES)),("Target clips",count,["5","10","15","20","30"]),
                            ("Scan FPS",rate,["1","2","4"]))):
        settings.columnconfigure(i,weight=1)
        group=ttk.Frame(settings);group.grid(row=0,column=i,sticky="ew",padx=2)
        ttk.Label(group,text=label).pack(side="left",padx=(0,4))
        ttk.Combobox(group,textvariable=var,values=values,state="readonly",width=9).pack(side="left",fill="x",expand=True)
    ttk.Checkbutton(settings,text="Try smart tracking",variable=use_tracking).grid(row=1,column=0,columnspan=2,sticky="w",pady=2)
    ttk.Button(settings,text="Save channel style",command=lambda:(save_profile(app.vars["channel"].get(),profile.get()),status.set("Creator style saved for this channel."))).grid(row=1,column=2,sticky="e",pady=2)''')
    edit(n,'    ttk.Label(body,text="Optional installed models only. Without them, the scan uses motion/audio salience and does not invent semantic events.",wraplength=850,style="Hint.TLabel").pack(anchor="w",pady=(0,5))',
        '    ttk.Label(body,text="Without local models, discovery ranks motion and audio activity.",style="Hint.TLabel").pack(anchor="w",pady=(0,3))')
    edit(n,'    tree=ttk.Treeview(body,columns=','    results=ttk.Frame(body);results.pack(fill="both",expand=True,pady=3)\n    results.rowconfigure(0,weight=1);results.columnconfigure(0,weight=1)\n    tree=ttk.Treeview(results,columns=')
    edit(n,'show="headings",selectmode="extended",height=9)','show="headings",selectmode="extended",height=3)')
    edit(n,'    tree.pack(fill="both",expand=True,pady=4)\n    bar=ttk.Progressbar(body,maximum=100);bar.pack(fill="x",pady=4)',
        '''    tree.grid(row=0,column=0,sticky="nsew")
    vertical=ttk.Scrollbar(results,orient="vertical",command=tree.yview)
    horizontal=ttk.Scrollbar(results,orient="horizontal",command=tree.xview)
    vertical.grid(row=0,column=1,sticky="ns");horizontal.grid(row=1,column=0,sticky="ew")
    tree.configure(yscrollcommand=vertical.set,xscrollcommand=horizontal.set)
    bar=ttk.Progressbar(footer,maximum=100);bar.pack(fill="x",pady=2)''')
    edit(n,'    status_host=ttk.Frame(body,height=58);status_host.pack(fill="x");status_host.pack_propagate(False)\n    ttk.Label(status_host,textvariable=status,wraplength=900).pack(anchor="nw",fill="x")\n    buttons=ttk.Frame(body);buttons.pack(fill="x",pady=6)',
        '''    status_host=ttk.Frame(footer,height=44);status_host.pack(fill="x");status_host.pack_propagate(False)
    status_label=ttk.Label(status_host,textvariable=status,wraplength=700);status_label.pack(anchor="nw",fill="x")
    def wrap_status(event):
        w=max(100,event.width-6)
        if int(float(status_label.cget("wraplength")))!=w:status_label.configure(wraplength=w)
    status_host.bind("<Configure>",wrap_status)
    buttons=ttk.Frame(footer);buttons.pack(fill="x",pady=2)''')
    edit(n,'    quick=ttk.Frame(body);quick.pack(fill="x",pady=3)\n    go=ttk.Button(quick,text="Analyze and render automatically",style="Primary.TButton",command=lambda:scan(True));go.pack(side="left");controls.append(go)\n    ttk.Label(quick,text="  Local drafts only — inspect before upload.",style="Hint.TLabel").pack(side="left")',
        '''    quick=ttk.Frame(footer);quick.pack(fill="x",pady=2,before=buttons)
    go=ttk.Button(quick,text="Analyze and render automatically",style="Primary.TButton",command=lambda:scan(True));go.pack(fill="x");controls.append(go)''')
    edit(n,'    ttk.Button(buttons,text="Close",command=close).grid(row=2,column=3,sticky="ew",padx=3,pady=2)',
        '    ttk.Button(buttons,text="Close",command=close).grid(row=2,column=0,columnspan=4,sticky="ew",padx=3,pady=2)')
    # Three columns give the longer action labels room at minimum width.
    edit(n,'buttons.columnconfigure(i%4,weight=1);b=ttk.Button(buttons,text=label,command=cb);b.grid(row=i//4,column=i%4,sticky="ew",padx=3,pady=2);controls.append(b)',
        'buttons.columnconfigure(i%3,weight=1);b=ttk.Button(buttons,text=label,command=cb);b.grid(row=i//3,column=i%3,sticky="ew",padx=3,pady=2);controls.append(b)')
    edit(n,'stop.grid(row=1,column=3,sticky="ew",padx=3,pady=2)','stop.grid(row=2,column=1,sticky="ew",padx=3,pady=2)')
    edit(n,'grid(row=2,column=0,columnspan=4,sticky="ew",padx=3,pady=2)','grid(row=2,column=2,sticky="ew",padx=3,pady=2)')
    return files
