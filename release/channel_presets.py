"""Local channel names, migration and safe export folder names."""
import re
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
from pathlib import Path


def valid_name(value):
    if not isinstance(value,str):return False
    if not value or value!=value.strip() or len(value)>80 or value.endswith('.') or value in ('.','..'):return False
    if re.search(r'[<>:"/\\|?*\x00-\x1f]',value):return False
    return value.split('.')[0].rstrip(' ').upper() not in {'CON','PRN','AUX','NUL','CONIN$','CONOUT$',*(f'COM{i}' for i in '123456789¹²³'),*(f'LPT{i}' for i in '123456789¹²³')}


def load(prefs,legacy):
    # Old versions always saved theme/appearance; a new install has no saved prefs.
    raw=prefs.get('channel_presets') if 'channel_presets' in prefs else list(legacy) if prefs else []
    names=[];seen=set()
    if isinstance(raw,list):
        for n in raw:
            if valid_name(n) and n.casefold() not in seen:
                names.append(n);seen.add(n.casefold())
    selected=prefs.get('selected_channel',names[0] if names and 'channel_presets' not in prefs else '')
    return names,selected if selected in names else ''


def row(app,parent,r):
    ttk.Label(parent,text='Channel preset').grid(row=r,column=0,sticky='w',padx=(0,10),pady=4)
    host=ttk.Frame(parent);host.grid(row=r,column=1,columnspan=2,sticky='ew',pady=4);host.columnconfigure(0,weight=1)
    app.channel_host=host;app.channel_input=None
    ttk.Button(host,text='Add preset',command=lambda:add(app)).grid(row=0,column=1,padx=(5,0))
    ttk.Button(host,text='Remove',command=lambda:remove(app)).grid(row=0,column=2,padx=(5,0));app.channel_remove=host.grid_slaves(row=0,column=2)[0]
    refresh(app)


def refresh(app):
    if app.channel_input is not None:app.channel_input.destroy()
    var=app.vars['channel']
    if app.channel_names:
        w=ttk.Combobox(app.channel_host,textvariable=var,values=['']+app.channel_names,state='readonly',width=8)
        w.bind('<<ComboboxSelected>>',lambda e:app.save_settings());app.channel_remove.grid()
    else:
        w=ttk.Entry(app.channel_host,textvariable=var,width=8)
        w.bind('<Return>',lambda e:add(app));app.channel_remove.grid_remove()
    w.grid(row=0,column=0,sticky='ew');app.channel_input=w


def register(app,name):
    if not valid_name(name):raise ValueError('Enter a channel name (1–80 characters) without slashes, reserved Windows names or other filename-invalid characters.')
    name=next((x for x in app.channel_names if x.casefold()==name.casefold()),name)
    if name not in app.channel_names:app.channel_names.append(name)
    app.vars['channel'].set(name);refresh(app);app.save_settings()


def add(app):
    if app.busy:return
    name=app.vars['channel'].get().strip() if not app.channel_names else simpledialog.askstring('New channel preset','Channel name:',parent=app)
    if name is None:return
    try:register(app,name.strip())
    except ValueError as exc:messagebox.showerror('Channel preset',str(exc),parent=app)


def remove(app):
    if app.busy:return
    name=app.vars['channel'].get()
    if name not in app.channel_names:return
    if not messagebox.askyesno('Remove preset',f'Remove {name} from the preset list? No videos or project files will be deleted.',parent=app):return
    app.channel_names.remove(name);app.vars['channel'].set('');refresh(app);app.save_settings()


def restore(app,name):
    # Projects can refer to a preset from another PC. Retain the name locally.
    if not name:return
    if not valid_name(name):app.vars['channel'].set('');return
    register(app,name)


def export_folder(base,name):
    root=Path(base).expanduser()
    if not name:return root
    if not valid_name(name):raise ValueError('Invalid channel preset name. Choose or create a valid preset.')
    return root/name
