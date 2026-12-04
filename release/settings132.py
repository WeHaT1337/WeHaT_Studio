"""Scrollable, categorized Settings navigation, retaining existing settings controls."""
import tkinter as tk
from tkinter import ttk
import studio_theme

class Navigation:
    def __init__(self,frame,app):
        self.app=app;self.top=frame.winfo_toplevel();self.pages={};self.buttons={};self.active=None
        body=ttk.Frame(frame);body.pack(fill='both',expand=True);body.columnconfigure(1,weight=1);body.rowconfigure(0,weight=1)
        self.nav=ttk.Frame(body);self.nav.grid(row=0,column=0,sticky='nsw',padx=(0,12))
        self.content=ttk.Frame(body);self.content.grid(row=0,column=1,sticky='nsew');self.content.columnconfigure(0,weight=1);self.content.rowconfigure(0,weight=1)
        self.top.bind('<MouseWheel>',self.wheel,add='+');self.top.bind('<Button-4>',self.wheel,add='+');self.top.bind('<Button-5>',self.wheel,add='+')
    def page(self,name,scroll=True):
        host=ttk.Frame(self.content);host.grid(row=0,column=0,sticky='nsew');host.columnconfigure(0,weight=1);host.rowconfigure(0,weight=1);host.grid_remove()
        canvas=None
        if scroll:
            canvas=tk.Canvas(host,highlightthickness=0,bg=studio_theme.palette(self.app)['bg'],width=1,height=1);canvas.grid(row=0,column=0,sticky='nsew')
            sb=ttk.Scrollbar(host,command=canvas.yview);sb.grid(row=0,column=1,sticky='ns');canvas.configure(yscrollcommand=sb.set)
            page=ttk.Frame(canvas,padding=10);item=canvas.create_window(0,0,anchor='nw',window=page)
            page.bind('<Configure>',lambda e,c=canvas:c.configure(scrollregion=c.bbox('all')))
            canvas.bind('<Configure>',lambda e,c=canvas,i=item:c.itemconfigure(i,width=e.width))
        else:
            page=ttk.Frame(host,padding=10);page.grid(row=0,column=0,sticky='nsew')
        button=ttk.Button(self.nav,text=name,command=lambda:self.select(name));button.pack(fill='x',pady=(0,4))
        self.pages[name]=(host,canvas);self.buttons[name]=button
        return page
    def select(self,name):
        if self.active:self.pages[self.active][0].grid_remove();self.buttons[self.active].configure(style='TButton')
        self.active=name;self.pages[name][0].grid();self.buttons[name].configure(style='Primary.TButton')
        self.recolor()
    def recolor(self):
        for host,c in self.pages.values():
            if c:c.configure(bg=studio_theme.palette(self.app)['bg'])
    def wheel(self,e):
        if not self.active:return
        host,c=self.pages[self.active]
        if not c:return
        if e.widget.winfo_class() in ('TCombobox','Text','TScale'):return
        if e.num==4:n=-3
        elif e.num==5:n=3
        else:n=-max(1,abs(e.delta)//120)*3*(1 if e.delta>0 else -1)
        c.yview_scroll(n,'units');return 'break'
