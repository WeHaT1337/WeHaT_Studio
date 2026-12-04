"""Windows Explorer file drops without an additional runtime package."""
import os, ctypes as C, queue
from ctypes import wintypes as W

def install(app,load):
    if os.name!='nt':return False
    app.update_idletasks();user=C.WinDLL('user32');shell=C.WinDLL('shell32');com=C.WinDLL('comctl32');events=queue.SimpleQueue()
    user.GetAncestor.argtypes=[W.HWND,W.UINT];user.GetAncestor.restype=W.HWND
    hwnd=user.GetAncestor(app.winfo_id(),2) or app.winfo_id()
    L=C.c_ssize_t;U=C.c_size_t;callback=C.WINFUNCTYPE(L,W.HWND,W.UINT,U,L,U,U)
    com.SetWindowSubclass.argtypes=[W.HWND,callback,U,U];com.SetWindowSubclass.restype=W.BOOL
    com.RemoveWindowSubclass.argtypes=[W.HWND,callback,U];com.RemoveWindowSubclass.restype=W.BOOL
    com.DefSubclassProc.argtypes=[W.HWND,W.UINT,U,L];com.DefSubclassProc.restype=L
    shell.DragAcceptFiles.argtypes=[W.HWND,W.BOOL];shell.DragQueryFileW.argtypes=[W.HANDLE,W.UINT,W.LPWSTR,W.UINT];shell.DragQueryFileW.restype=W.UINT;shell.DragFinish.argtypes=[W.HANDLE]
    @callback
    def handler(window,msg,wp,lp,ident,ref):
        if msg==0x233:
            try:
                count=shell.DragQueryFileW(wp,0xffffffff,None,0)
                if count==1:
                    size=shell.DragQueryFileW(wp,0,None,0);buf=C.create_unicode_buffer(size+1);shell.DragQueryFileW(wp,0,buf,size+1);events.put(buf.value)
                elif count:events.put(None)
            except Exception:pass
            finally:shell.DragFinish(wp)
            return 0
        if msg==0x82:com.RemoveWindowSubclass(window,handler,ident)
        return com.DefSubclassProc(window,msg,wp,lp)
    if not com.SetWindowSubclass(hwnd,handler,1,0):return False
    app._drop_callback=handler;shell.DragAcceptFiles(hwnd,True)
    def poll():
        try:
            path=events.get_nowait()
            if app.busy:app.status.set('Finish the current operation before dropping a clip.')
            elif path is None:app.status.set('Drop one video file at a time.')
            else:load(path)
        except queue.Empty:pass
        app.after(100,poll)
    app.after(100,poll);return True
