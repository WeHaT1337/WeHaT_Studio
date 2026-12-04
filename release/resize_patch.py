"""Coalesce resize events and reuse the existing preview image."""
def later(app,key,delay,callback):
    jobs=getattr(app,'_resize_jobs',None)
    if jobs is None:jobs=app._resize_jobs={}
    if key in jobs:app.after_cancel(jobs.pop(key))
    def run():
        jobs.pop(key,None)
        callback()
    jobs[key]=app.after(delay,run)


def preview_resize(app,event):
    # Keep the existing image centered while dragging. Rescale once the resize settles.
    c=app.canvas
    item=getattr(app,'_preview_item',None)
    if item is not None:c.coords(item,event.width/2,event.height/2)
    later(app,'preview',120,app.redraw_preview)


def timeline_resize(app,event):
    size=(event.width,event.height)
    if size==getattr(app,'_last_timeline_size',None):return
    app._last_timeline_size=size
    later(app,'timeline',120,app.draw_timeline)


def tab_resize(app,canvas,window,frame,width):
    width=max(1,int(width))
    if width==getattr(canvas,'_requested_width',None):return
    canvas._requested_width=width
    later(app,canvas,120,lambda:app.resize_tab(canvas,window,frame,canvas._requested_width))


def scroll_region(app,canvas):
    def apply():
        box=canvas.bbox('all')
        if box!=getattr(canvas,'_last_scroll_box',None):
            canvas._last_scroll_box=box
            if box is not None:canvas.configure(scrollregion=box)
    later(app,('scroll',canvas),45,apply)


def footer_resize(app,event):
    width=max(100,event.width-40)
    if width==getattr(app,'_footer_width',None):return
    app._footer_width=width
    later(app,'footer',120,lambda:app.status_label.configure(wraplength=app._footer_width))


def redraw_preview(app):
    import tkinter as tk
    c=app.canvas;w=max(1,c.winfo_width());h=max(1,c.winfo_height())
    item=getattr(app,'_preview_item',None)
    if app.photo is None:
        if getattr(app,'_preview_kind',None)!='text':
            c.delete('all');item=c.create_text(w/2,h/2,text=app.preview_message,fill='white',justify='center',font=app.ui_font,width=max(1,w-12))
            app._preview_item=item;app._preview_kind='text'
        else:
            c.coords(item,w/2,h/2);c.itemconfigure(item,text=app.preview_message,width=max(1,w-12))
        app._preview_source=None;app._preview_scale=None;app.display_photo=None
        return
    ratio=min(1,w/app.photo.width(),h/app.photo.height())
    n=max(1,int(ratio*16))
    if app.photo is not getattr(app,'_preview_source',None) or n!=getattr(app,'_preview_scale',None):
        im=tk.PhotoImage(master=app)
        im.tk.call(str(im),'copy',str(app.photo),'-zoom',n,n,'-subsample',16,16)
        app.display_photo=im;app._preview_source=app.photo;app._preview_scale=n
    if getattr(app,'_preview_kind',None)!='image':
        c.delete('all');item=c.create_image(w/2,h/2,image=app.display_photo)
        app._preview_item=item;app._preview_kind='image'
    else:
        c.coords(item,w/2,h/2);c.itemconfigure(item,image=app.display_photo)
