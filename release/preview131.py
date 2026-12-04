"""Draft playback using the Windows audio clock, with bounded video decode."""
import ctypes, os, queue, subprocess, threading, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from shorts_engine import executable

FPS=24
WIDTH,HEIGHT=270,480
FRAME=WIDTH*HEIGHT*3

class WindowsAudio:
    """MCI waveaudio plays the already-mixed draft soundtrack. Position is in ms."""
    def __init__(self,path):
        self.alias='wehat_'+str(id(self));self.opened=False
        lib=ctypes.WinDLL('winmm')
        self.send=lib.mciSendStringW
        self.send.argtypes=[ctypes.c_wchar_p,ctypes.c_wchar_p,ctypes.c_uint,ctypes.c_void_p]
        self.send.restype=ctypes.c_uint
        self.error=lib.mciGetErrorStringW
        self.error.argtypes=[ctypes.c_uint,ctypes.c_wchar_p,ctypes.c_uint]
        self.error.restype=ctypes.c_int
        self.command(f'open "{path}" type waveaudio alias {self.alias}')
        self.opened=True
        try:self.command(f'set {self.alias} time format milliseconds')
        except Exception:self.close();raise
    def command(self,s):
        buf=ctypes.create_unicode_buffer(256)
        code=self.send(s,buf,len(buf),None)
        if code:
            msg=ctypes.create_unicode_buffer(256);self.error(code,msg,len(msg))
            raise OSError(msg.value or f'Audio error {code}')
        return buf.value
    def play(self):self.command(f'play {self.alias}')
    def pause(self):self.command(f'pause {self.alias}')
    def position(self):return int(self.command(f'status {self.alias} position'))/1000
    def mode(self):return self.command(f'status {self.alias} mode').lower()
    def close(self):
        if self.opened:
            try:self.command(f'close {self.alias}')
            finally:self.opened=False

class Clock:
    def __init__(self,audio=None,now=time.monotonic):
        self.audio=audio;self.now=now;self.origin=None;self.elapsed=0.;self.paused=False
    def start(self):
        if self.audio:self.audio.play()
        self.origin=self.now()
    def position(self):
        if self.origin is None:return 0.
        if self.paused:return self.elapsed
        if self.audio:return self.audio.position()
        return self.elapsed+self.now()-self.origin
    def pause(self):
        if self.paused:return
        if self.audio:self.audio.pause();self.elapsed=self.audio.position()
        else:self.elapsed=self.position()
        self.paused=True
    def resume(self):
        if not self.paused:return
        if self.audio:self.audio.play()
        self.origin=self.now();self.paused=False

class Player:
    def __init__(self,app,path):
        self.app=app;self.path=Path(path);self.wav=self.path.with_suffix('.playback.wav')
        self.closed=False;self.frames=queue.Queue(maxsize=6);self.stop=threading.Event()
        self.process=None;self.job=None;self.paused=False;self.finished=False;self.error=None;self.audio_ready=False;self.audio=None;self.clock=None;self.pending=None;self.audio_error=None;self.last_time=0.
        self.top=tk.Toplevel(app);self.top.title('WEHAT Studio — Draft preview');self.top.transient(app);self.top.protocol('WM_DELETE_WINDOW',self.close)
        body=ttk.Frame(self.top,padding=10);body.pack(fill='both',expand=True)
        self.label=ttk.Label(body,text='Preparing playback…',anchor='center');self.label.pack(fill='both',expand=True)
        self.info=ttk.Label(body,text='Preparing mixed audio and video…',wraplength=390);self.info.pack(pady=5)
        self.time_label=ttk.Label(body,text='0.00 s');self.time_label.pack()
        bar=ttk.Frame(body);bar.pack(fill='x')
        self.pause_button=ttk.Button(bar,text='Pause',command=self.toggle,state='disabled');self.pause_button.pack(side='left')
        ttk.Button(bar,text='External player',command=self.external).pack(side='left',padx=4)
        ttk.Button(bar,text='Close',command=self.close).pack(side='right')
        self.top.geometry('470x750');self.top.minsize(360,650)
        self.thread=threading.Thread(target=self.decode,daemon=True);self.thread.start();self.tick()
    def spawn(self,args,**kw):
        flags={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}
        p=subprocess.Popen([executable('ffmpeg'),'-hide_banner','-loglevel','error','-nostdin']+args,stderr=subprocess.DEVNULL,**flags,**kw)
        self.process=p
        if self.stop.is_set():p.terminate()
        return p
    def decode(self):
        proc=None
        try:
            if os.name=='nt':
                proc=self.spawn(['-y','-threads','2','-i',str(self.path),'-vn','-ac','2','-ar','48000','-c:a','pcm_s16le',str(self.wav)])
                if proc.wait()==0:self.audio_ready=True
                else:self.audio_error='Could not prepare audio.'
                if self.stop.is_set():return
            proc=self.spawn(['-threads','2','-i',str(self.path),'-an','-vf',f'scale={WIDTH}:{HEIGHT},fps={FPS}','-pix_fmt','rgb24','-threads','1','-f','rawvideo','-'],stdout=subprocess.PIPE)
            index=0
            while not self.stop.is_set():
                b=proc.stdout.read(FRAME)
                if len(b)!=FRAME:break
                while not self.stop.is_set():
                    try:self.frames.put((index/FPS,b),timeout=.05);break
                    except queue.Full:pass
                index+=1
            if not self.stop.is_set() and proc.wait():self.error='Could not decode draft.'
        except Exception as e:self.error=str(e)
        finally:
            if proc:
                if proc.poll() is None:proc.kill()
                proc.wait()
                if proc.stdout:proc.stdout.close()
            self.finished=True
            if self.stop.is_set():
                try:self.wav.unlink(missing_ok=True)
                except OSError:pass
    def start_clock(self):
        if self.audio_ready:
            try:self.audio=WindowsAudio(self.wav);self.clock=Clock(self.audio);self.clock.start()
            except Exception as exc:
                self.audio_error=str(exc)
                if self.audio:
                    try:self.audio.close()
                    except OSError:pass
                self.audio=None;self.clock=None
        if self.clock is None:self.clock=Clock();self.clock.start()
        self.info.configure(text='Synchronized draft audio' if self.audio else 'Audio unavailable here — external player for sound')
        self.pause_button.configure(state='normal')
    def toggle(self):
        if not self.clock:return
        try:
            if self.paused:self.clock.resume()
            else:self.clock.pause()
            self.paused=not self.paused;self.pause_button.configure(text='Resume' if self.paused else 'Pause')
        except Exception as exc:self.fallback(exc)
    def fallback(self,exc):
        if self.audio:
            try:self.audio.close()
            except OSError:pass
        self.audio=None;self.clock=Clock();self.clock.elapsed=self.last_time;self.clock.start()
        if self.paused:self.clock.pause()
        self.info.configure(text=f'Audio device unavailable — external player for sound ({exc})')
    def external(self):
        path=str(self.path);self.close();self.app.play_draft(path)
    def tick(self):
        if self.closed:return
        if self.pending is None:
            try:self.pending=self.frames.get_nowait()
            except queue.Empty:pass
        if self.pending is not None and self.clock is None:self.start_clock()
        if self.clock and not self.paused:
            try:
                now=self.clock.position()
                # On audio completion continue the remaining video tail if any.
                if self.audio and self.audio.mode()=='stopped' and now>0:
                    self.audio.close();self.audio=None;self.clock=Clock();self.clock.elapsed=now;self.clock.start()
            except Exception as exc:self.fallback(exc);now=self.clock.position()
            self.last_time=now;newest=None
            while self.pending is not None and self.pending[0]<=now+0.012:
                newest=self.pending
                try:self.pending=self.frames.get_nowait()
                except queue.Empty:self.pending=None
            if newest:
                self.image=tk.PhotoImage(master=self.top,data=f'P6\n{WIDTH} {HEIGHT}\n255\n'.encode()+newest[1],format='PPM')
                self.label.configure(image=self.image,text='')
            self.time_label.configure(text=f'{now:.2f} s')
        if self.finished and self.pending is None and self.frames.empty() and not self.paused:
            if self.audio:
                try:
                    if self.audio.mode()=='playing':
                        self.job=self.top.after(25,self.tick);return
                    self.audio.close()
                except OSError:pass
                self.audio=None
            self.info.configure(text=self.error or 'Draft finished');self.pause_button.configure(state='disabled');return
        self.job=self.top.after(15,self.tick)
    def close(self):
        if self.closed:return
        self.closed=True;self.stop.set()
        if self.job is not None:
            try:self.top.after_cancel(self.job)
            except tk.TclError:pass
        if self.audio:
            try:self.audio.close()
            except OSError:pass
        if self.process and self.process.poll() is None:
            try:self.process.terminate()
            except OSError:pass
        if self.finished:
            try:self.wav.unlink(missing_ok=True)
            except OSError:pass
        self.top.destroy()
