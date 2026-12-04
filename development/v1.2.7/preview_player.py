"""Bounded, asynchronous FFmpeg draft playback inside Studio; audio via external player."""
import os, subprocess, threading, queue, time, tkinter as tk
from tkinter import ttk
from shorts_engine import executable

class Player:
    def __init__(self,app,path):
        self.app=app;self.path=path;self.closed=False;self.frames=queue.Queue(maxsize=3);self.stop=threading.Event();self.process=None;self.job=None;self.paused=False;self.finished=False
        self.top=tk.Toplevel(app);self.top.title('WEHAT Studio — Draft preview');self.top.transient(app);self.top.protocol('WM_DELETE_WINDOW',self.close)
        body=ttk.Frame(self.top,padding=10);body.pack(fill='both',expand=True)
        self.label=ttk.Label(body,text='Loading draft…',anchor='center');self.label.pack(fill='both',expand=True)
        self.info=ttk.Label(body,text='Silent preview • Use external player to hear audio',wraplength=390);self.info.pack(pady=5)
        bar=ttk.Frame(body);bar.pack(fill='x');self.pause_button=ttk.Button(bar,text='Pause',command=self.toggle);self.pause_button.pack(side='left');ttk.Button(bar,text='Play with audio',command=lambda:app.play_draft(path)).pack(side='left',padx=4);ttk.Button(bar,text='Close',command=self.close).pack(side='right')
        self.top.geometry('440x750');self.top.minsize(360,650)
        self.thread=threading.Thread(target=self.decode,daemon=True);self.thread.start();self.tick()
    def decode(self):
        proc=None
        try:
            kw={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}
            proc=subprocess.Popen([executable('ffmpeg'),'-hide_banner','-loglevel','error','-nostdin','-threads','2','-i',str(self.path),'-an','-vf','scale=270:480,fps=24','-pix_fmt','rgb24','-threads','1','-f','rawvideo','-'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,**kw);self.process=proc
            if self.stop.is_set():return
            while not self.stop.is_set():
                b=proc.stdout.read(270*480*3)
                if len(b)!=270*480*3:break
                while not self.stop.is_set():
                    try:self.frames.put(b,timeout=.05);break
                    except queue.Full:pass
            if not self.stop.is_set():
                code=proc.wait();self.error='Could not decode draft' if code else None;self.finished=True
        except Exception as e:self.error=str(e);self.finished=True
        finally:
            if proc:
                if proc.poll() is None:proc.kill()
                proc.wait();proc.stdout.close()
    def toggle(self):
        self.paused=not self.paused;self.pause_button.configure(text='Resume' if self.paused else 'Pause')
    def tick(self):
        if self.closed:return
        start=time.monotonic()
        if not self.paused:
            try:
                b=self.frames.get_nowait();self.image=tk.PhotoImage(master=self.top,data=b'P6\n270 480\n255\n'+b,format='PPM');self.label.configure(image=self.image,text='')
            except queue.Empty:
                if self.finished:
                    self.info.configure(text=self.error or 'Draft finished • Use external player to hear audio');self.pause_button.configure(state='disabled');return
        self.job=self.top.after(max(1,round(1000/24-(time.monotonic()-start)*1000)),self.tick)
    def close(self):
        if self.closed:return
        self.closed=True;self.stop.set()
        if self.job is not None:
            try:self.top.after_cancel(self.job)
            except tk.TclError:pass
        if self.process and self.process.poll() is None:
            try:self.process.terminate()
            except OSError:pass
        self.top.destroy()
