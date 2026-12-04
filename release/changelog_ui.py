"""Offline release notes and settings UI."""
import tkinter as tk
from tkinter import ttk
from pathlib import Path
import webbrowser
import updater


def history(latest=False):
    try:
        text=Path(__file__).with_name('CHANGELOG.txt').read_text(encoding='utf-8')
    except OSError:
        return 'Release notes are unavailable.'
    if latest:
        import re
        parts=re.split(r'\n(?=\d+\.\d+\.\d+\s+—)',text)
        return next((p.strip() for p in parts if p.startswith(updater.VERSION+' ')),text.strip())
    return text.strip()


def notes_widget(app,parent,latest=False):
    frame=ttk.Frame(parent);frame.pack(fill='both',expand=True,pady=8)
    bg,fg=('#252a34','#eef2f8') if app.dark.get() else ('#ffffff','#17212e')
    text=tk.Text(frame,wrap='word',font=app.ui_font,bg=bg,fg=fg,relief='flat',padx=12,pady=10,width=40,height=12)
    scroll=ttk.Scrollbar(frame,orient='vertical',command=text.yview)
    text.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');text.pack(side='left',fill='both',expand=True)
    text.insert('1.0',history(latest));text.configure(state='disabled')
    return text


def preference(app,parent):
    ttk.Checkbutton(parent,text="Show what's new after updates",variable=app.show_changelog,command=app.save_settings).pack(anchor='w',pady=6)


def show_latest(app):
    if not app.show_changelog.get():return
    top=tk.Toplevel(app);top.title("What's new — WEHAT Studio");top.transient(app)
    top.geometry(f'{min(780,app.winfo_screenwidth()-80)}x{min(620,app.winfo_screenheight()-100)}');top.minsize(420,320)
    body=ttk.Frame(top,padding=16);body.pack(fill='both',expand=True)
    ttk.Label(body,text='Updated to v'+updater.VERSION,font=app.heading_font).pack(anchor='w')
    footer=ttk.Frame(body);footer.pack(side='bottom',fill='x')
    preference(app,footer);ttk.Button(footer,text='Continue to Studio',command=top.destroy).pack(fill='x',pady=4)
    notes_widget(app,body,True);top.bind('<Escape>',lambda e:top.destroy())
    return top


def settings(app):
    if app.settings_window and app.settings_window.winfo_exists():app.settings_window.lift();return
    top=tk.Toplevel(app);app.settings_window=top;top.title('Studio settings');top.transient(app)
    top.geometry(f'{min(880,app.winfo_screenwidth()-80)}x{min(680,app.winfo_screenheight()-100)}');top.minsize(500,340)
    frame=ttk.Frame(top,padding=12);frame.pack(fill='both',expand=True)
    ttk.Button(frame,text='Close',command=top.destroy).pack(side='bottom',fill='x',pady=(8,0))
    tabs=ttk.Notebook(frame);tabs.pack(fill='both',expand=True)
    appearance,updates,log,about=[ttk.Frame(tabs,padding=12) for _ in range(4)]
    for panel,name in zip((appearance,updates,log,about),('Appearance','Updates','Changelog','About')):tabs.add(panel,text=name)
    ttk.Label(appearance,text='Appearance',font=app.heading_font).pack(anchor='w')
    ttk.Checkbutton(appearance,text='Dark mode',variable=app.dark,command=lambda:(app.apply_theme(),refresh())).pack(anchor='w',pady=8)
    ttk.Label(appearance,text='Interface text size',font=app.bold_font).pack(anchor='w')
    row=ttk.Frame(appearance);row.pack(anchor='w',pady=8)
    for i,size in enumerate(app.text_sizes):
        ttk.Radiobutton(row,text=f'{size} pt',variable=app.text_size,value=size,command=lambda n=size:app.set_text_size(n)).grid(row=i//3,column=i%3,sticky='w',padx=5,pady=4)
    ttk.Label(appearance,text='Interface changes are saved. Exported captions are unaffected.',wraplength=460).pack(anchor='w',pady=6)
    ttk.Label(updates,text='Updates — v'+updater.VERSION,font=app.heading_font).pack(anchor='w')
    ttk.Checkbutton(updates,text='Check for updates at startup',variable=app.auto_updates,command=app.save_settings).pack(anchor='w',pady=8)
    preference(app,updates)
    ttk.Label(updates,textvariable=app.update_status,wraplength=460).pack(anchor='w',pady=8)
    ttk.Button(updates,text='Check for updates',command=lambda:app.check_updates(True)).pack(fill='x',pady=6)
    ttk.Label(log,text='Version history',font=app.heading_font).pack(anchor='w')
    text=notes_widget(app,log)
    def refresh():
        bg,fg=('#252a34','#eef2f8') if app.dark.get() else ('#ffffff','#17212e')
        text.configure(bg=bg,fg=fg)
    ttk.Label(about,text='WEHAT Studio',font=app.heading_font).pack(anchor='w')
    ttk.Label(about,text='Version '+updater.VERSION+' — Play. Capture. Create.',wraplength=460).pack(anchor='w',pady=8)
    ttk.Button(about,text='Open GitHub repository',command=lambda:webbrowser.open('https://github.com/'+updater.REPO)).pack(anchor='w',pady=6)
    top.bind('<Escape>',lambda e:top.destroy())
    return top
