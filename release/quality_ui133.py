"""Lightweight preview-only overlays and scroll routing."""
import tkinter as tk
from tkinter import ttk
def install(app,right):
    ttk.Checkbutton(right,text='Shorts safe-area guide',variable=app.show_safe_area,command=lambda:(guide(app),app.save_settings())).grid(row=4,column=0,sticky='w',pady=(3,0))
    def wheel(e):
        if e.widget.winfo_toplevel()!=app:return
        if e.widget.winfo_class() in ('Text','TCombobox','TScale','Treeview','TScrollbar'):return
        idx=app.nb.index(app.nb.select());canvas=app.tab_canvases[idx]
        w=e.widget
        while w!=app:
            if w==canvas:break
            w=w.master
        else:return
        n=-3 if e.num==4 else 3 if e.num==5 else -3*max(1,abs(e.delta)//120)*(1 if e.delta>0 else -1)
        canvas.yview_scroll(n,'units');return 'break'
    for event in ('<MouseWheel>','<Button-4>','<Button-5>'):app.bind(event,wheel,add='+')
def guide(app):
    c=app.canvas;c.delete('safe_area')
    im=getattr(app,'display_photo',None)
    if not app.show_safe_area.get() or im is None:return
    # Approximate viewing UI safe area, not an official pixel-accurate YouTube template.
    w,h=im.width(),im.height();x=(c.winfo_width()-w)/2;y=(c.winfo_height()-h)/2
    if w<25 or h<25:return
    left=x+w*.08;top=y+h*.10;right=x+w*.82;bottom=y+h*.78
    c.create_rectangle(left,top,right,bottom,outline='#f4dd6a',dash=(4,3),width=1,tags='safe_area')
    c.create_text(left+3,top+3,text='Approx. safe area',anchor='nw',font=('Segoe UI',9),fill='#f4dd6a',tags='safe_area')
