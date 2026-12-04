"""Theme-aware confirmation windows and compact toolbar."""
import tkinter as tk
from tkinter import ttk
import studio_theme


def confirm(app,title,message,action='Confirm',details=None):
    top=tk.Toplevel(app);top.withdraw();top.title(title);top.transient(app);top.configure(bg=studio_theme.palette(app)['bg'])
    try:top.iconbitmap(str(__import__('pathlib').Path(__file__).with_name('studio.ico')))
    except tk.TclError:pass
    answer=False
    frame=ttk.Frame(top,padding=18);frame.pack(fill='both',expand=True)
    width=min(640,app.winfo_screenwidth()-100)
    ttk.Label(frame,text=title,font=app.heading_font,wraplength=width).pack(anchor='w',pady=(0,12))
    ttk.Label(frame,text=message,wraplength=width,justify='left').pack(anchor='w',fill='x')
    if details:
        p=studio_theme.palette(app);body=ttk.Frame(frame);body.pack(fill='both',expand=True,pady=10)
        text=tk.Text(body,height=7,width=38,wrap='word',font=app.ui_font,bg=p['field'],fg=p['fg'],relief='flat',padx=8,pady=8)
        sb=ttk.Scrollbar(body,command=text.yview);text.configure(yscrollcommand=sb.set);sb.pack(side='right',fill='y');text.pack(side='left',fill='both',expand=True);text.insert('1.0',details);text.configure(state='disabled')
    buttons=ttk.Frame(frame);buttons.pack(fill='x',pady=(16,0))
    def finish(ok=False):
        nonlocal answer
        answer=ok;top.destroy()
    ttk.Button(buttons,text=action,style='Primary.TButton',command=lambda:finish(True)).pack(side='right',padx=(8,0))
    cancel=ttk.Button(buttons,text='Cancel',command=finish);cancel.pack(side='right')
    top.protocol('WM_DELETE_WINDOW',finish);top.bind('<Escape>',lambda e:finish());top.update_idletasks()
    w=max(420,top.winfo_reqwidth());h=top.winfo_reqheight();x=max(0,app.winfo_rootx()+(app.winfo_width()-w)//2);y=max(0,app.winfo_rooty()+(app.winfo_height()-h)//2)
    top.geometry(f'{w}x{h}+{x}+{y}');top.deiconify();top.wait_visibility();top.grab_set();cancel.focus_set();app.wait_window(top)
    return answer


def toolbar(app):
    header=ttk.Frame(app,padding=(15,10,15,5));header.grid(row=0,column=0,sticky='ew');header.columnconfigure(1,weight=1)
    tools=ttk.Frame(header);tools.grid(row=0,column=0,sticky='w')
    for label,cb in [('Open project',app.load_project),('Save project',app.save_project),('Undo',app.undo),('Redo',app.redo)]:ttk.Button(tools,text=label,command=cb).pack(side='left',padx=(0,4))
    brand=ttk.Label(header,text='WEHAT Studio',font=app.bold_font);brand.grid(row=0,column=2,sticky='e',padx=(8,12))
    settings=ttk.Button(header,text='Settings',command=app.open_settings);settings.grid(row=0,column=3,sticky='e')
    def fit():
        available=header.winfo_width()-30
        needed=tools.winfo_reqwidth()+settings.winfo_reqwidth()+brand.winfo_reqwidth()+24
        if available>=needed:
            if not brand.winfo_manager():brand.grid()
        elif brand.winfo_manager():brand.grid_remove()
    from resize_patch import later
    header.bind('<Configure>',lambda e:later(app,'header',100,fit))
    app.header=header
    app.brand_label=brand
