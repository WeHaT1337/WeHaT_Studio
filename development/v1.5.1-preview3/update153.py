"""Compact Studio+ release dialog with a shared stable/preview/rollback layout."""
import tkinter as tk
from tkinter import ttk
import re
import studio_theme
def version(s):
    m=re.fullmatch(r"(.+)-preview\.(\d+)",str(s))
    return (m.group(1)+" Preview "+m.group(2)) if m else str(s)+" Stable"
def features(notes):
    lines=[]
    for line in str(notes).splitlines():
        if line.strip().startswith(("- ","* ")):
            s=line.strip()[2:].replace("**","").replace("\x60","")
            if s:lines.append(s[:115]+("…" if len(s)>115 else ""))
    return lines[:3] or ["Release notes are available below."]
def shell(app,title):
    p=studio_theme.palette(app);top=tk.Toplevel(app);top.withdraw();top.title("WEHAT Studio");top.transient(app);top.configure(bg=p["bg"]);top.resizable(False,False)
    w=min(int(620*max(1,app.winfo_fpixels("1i")/96)),app.winfo_screenwidth()-36)
    f=tk.Frame(top,bg=p["bg"],padx=24,pady=20);f.pack(fill="both",expand=True)
    top.geometry(f"{w}x1")
    return top,f,p,w
def label(parent,p,text,size=10,bold=False,muted=False,**kw):
    return tk.Label(parent,text=text,font=("Segoe UI",size,"bold" if bold else "normal"),fg=p["muted"] if muted else p["fg"],bg=p["bg"],anchor="w",justify="left",**kw)
def place(top,app,w):
    top.update_idletasks();h=min(top.winfo_reqheight(),app.winfo_screenheight()-70)
    top.geometry(f"{w}x{h}+{max(0,app.winfo_rootx()+(app.winfo_width()-w)//2)}+{max(0,app.winfo_rooty()+(app.winfo_height()-h)//2)}")
def rounded(c,x,y,w,h,r,fill):
    c.create_polygon(x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,x+w,y+h,x+w-r,y+h,x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y,smooth=True,splinesteps=18,fill=fill,outline="")
def build(app,data,installed):
    pre=bool(data.get("prerelease"));back=bool(data.get("return_to_stable"));top,f,p,w=shell(app,"Software update")
    header=tk.Frame(f,bg=p["bg"]);header.pack(fill="x",pady=(0,16))
    icon=tk.Canvas(header,width=58,height=58,bg=p["bg"],highlightthickness=0);icon.pack(side="left",padx=(0,13))
    rounded(icon,1,1,56,56,12,studio_theme.tint(p["accent"],p["bg"],.22))
    icon.create_rectangle(18,19,40,43,outline=p["accent"],width=2);icon.create_line(16,19,29,12,42,19,29,26,16,19,fill=p["accent"],width=2);icon.create_line(29,26,29,43,fill=p["accent"],width=2)
    right=tk.Frame(header,bg=p["bg"]);right.pack(side="left",fill="x",expand=True)
    label(right,p,"SOFTWARE UPDATE",9,True,True).pack(anchor="w")
    label(right,p,"Return to stable" if back else "A new version is available",16,True,wraplength=w-160).pack(anchor="w",pady=(2,2))
    label(right,p,"v"+version(data["version"]),11,True).pack(anchor="w")
    cv=tk.Canvas(f,height=90,bg=p["bg"],highlightthickness=0);cv.pack(fill="x",pady=(0,15))
    def card(e):
        cv.delete("all");cw=e.width
        rounded(cv,0,0,cw,90,10,p["surface"])
        for y,left,right in ((24,"Installed version",version(installed)),(65,"Available version",version(data["version"]))):
            cv.create_text(16,y,text=left,anchor="w",font=("Segoe UI",10),fill=p["muted"])
            cv.create_text(cw-16,y,text=right,anchor="e",font=("Segoe UI",10,"bold"),fill=p["fg"])
    cv.bind("<Configure>",card)
    label(f,p,"What's new" if not back else "Stable release",12,True).pack(anchor="w",pady=(0,6))
    for text in features(data.get("notes","")):
        row=tk.Frame(f,bg=p["bg"]);row.pack(fill="x",pady=3)
        label(row,{**p,"fg":"#6bc8a7"},"✓",11,True).pack(side="left",anchor="n",padx=(0,8))
        label(row,p,text,10,wraplength=w-104).pack(side="left",fill="x")
    if pre or back:
        row=tk.Frame(f,bg=p["bg"]);row.pack(fill="x",pady=(14,8))
        label(row,{**p,"fg":"#e8b65c"},"⚠",16,True).pack(side="left",anchor="n",padx=(0,10))
        panel=tk.Frame(row,bg=p["bg"]);panel.pack(side="left",fill="x",expand=True)
        label(panel,{**p,"fg":"#e8b65c"},"Experimental build · Pre-release" if pre else "Return to stable",11,True).pack(anchor="w")
        label(panel,p,"Some features may be unstable. Return to stable anytime in Settings → Updates." if pre else "Preview-only features may be unavailable in the stable version.",10,muted=True,wraplength=w-100).pack(anchor="w")
    label(f,p,"Save important projects first. Studio will restart after installation.",9,muted=True,wraplength=w-68).pack(anchor="w",pady=(5,10))
    ttk.Separator(f).pack(fill="x",pady=(0,8))
    details=tk.Frame(f,bg=p["bg"]);txt=tk.Text(details,height=6,wrap="word",font=("Segoe UI",10),bg=p["field"],fg=p["fg"],relief="flat",padx=8,pady=8)
    sb=ttk.Scrollbar(details,command=txt.yview);txt.configure(yscrollcommand=sb.set);sb.pack(side="right",fill="y");txt.pack(side="left",fill="both",expand=True);txt.insert("1.0",str(data.get("notes","")));txt.config(state="disabled")
    expanded=[False]
    def toggle():
        expanded[0]=not expanded[0]
        if expanded[0]:details.pack(fill="x",pady=5,before=buttons)
        else:details.pack_forget()
        more.config(text="Hide full changelog" if expanded[0] else "View full changelog")
        place(top,app,w)
    more=ttk.Button(f,text="View full changelog",command=toggle);more.pack(fill="x")
    buttons=ttk.Frame(f);buttons.pack(fill="x",pady=(14,0));answer=[False]
    def finish(ok=False):answer[0]=ok;top.destroy()
    style=ttk.Style(app);style.configure("Release.TButton",font=("Segoe UI",11),padding=(12,9))
    style.configure("Release.Primary.TButton",font=("Segoe UI",11,"bold"),padding=(12,9))
    stay="Keep current version" if back or "-preview." in installed else "Stay on stable" if pre else "Not now"
    ttk.Button(buttons,text=stay,style="Release.TButton",command=finish).pack(side="left",fill="x",expand=True,padx=(0,5))
    action=ttk.Button(buttons,text="Return to stable" if back else "Install preview" if pre else "Update and restart",style="Release.Primary.TButton",command=lambda:finish(True))
    action.pack(side="left",fill="x",expand=True,padx=(5,0))
    top.protocol("WM_DELETE_WINDOW",finish);top.bind("<Escape>",lambda e:finish());place(top,app,w);top.deiconify()
    return top,answer,action
def confirm(app,data,installed):
    previous=app.grab_current();top,answer,action=build(app,data,installed)
    top.wait_visibility();top.grab_set();action.focus_set();app.wait_window(top)
    if previous is not None and previous.winfo_exists():previous.grab_set()
    return answer[0]
def progress(app,data):
    top,f,p,w=shell(app,"Installing update")
    label(f,p,"SOFTWARE UPDATE",9,True,True).pack(anchor="w")
    label(f,p,"Downloading and verifying",16,True).pack(anchor="w",pady=(6,8))
    label(f,p,"v"+version(data["version"]),11,True).pack(anchor="w")
    label(f,p,"Studio checks the package before replacing any files. It will restart after verification.",10,muted=True,wraplength=w-68).pack(anchor="w",pady=12)
    bar=ttk.Progressbar(f,mode="indeterminate");bar.pack(fill="x",pady=8);bar.start(12)
    top.protocol("WM_DELETE_WINDOW",lambda:None);place(top,app,w);top.deiconify();return top
