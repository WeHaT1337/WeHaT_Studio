"""Beta 2 launch streams and installation lock helpers."""
import contextlib, ctypes, json, os, sys
from pathlib import Path

def ensure_streams(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    for name in ('stdout','stderr'):
        if getattr(sys,name,None) is None:
            f=(root/'AI_console.log').open('a',encoding='utf-8',errors='replace',buffering=1)
            setattr(sys,name,f)
            if getattr(sys,'__'+name+'__',None) is None:setattr(sys,'__'+name+'__',f)

def alive(pid):
    if not isinstance(pid,int) or pid<=0:return True
    if os.name=='nt':
        from ctypes import wintypes
        k=ctypes.WinDLL('kernel32',use_last_error=True)
        k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];k.OpenProcess.restype=wintypes.HANDLE
        k.GetExitCodeProcess.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)];k.GetExitCodeProcess.restype=wintypes.BOOL
        k.CloseHandle.argtypes=[wintypes.HANDLE]
        h=k.OpenProcess(0x1000,False,pid)
        if not h:return ctypes.get_last_error()!=87
        try:
            code=wintypes.DWORD()
            return not k.GetExitCodeProcess(h,ctypes.byref(code)) or code.value==259
        finally:k.CloseHandle(h)
    try:os.kill(pid,0);return True
    except ProcessLookupError:return False
    except PermissionError:return True

@contextlib.contextmanager
def guard(directory):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    with (directory/'setup.guard').open('a+b') as f:
        f.seek(0,2)
        if f.tell()==0:f.write(b'\0');f.flush()
        f.seek(0)
        if os.name=='nt':
            import msvcrt
            try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:raise RuntimeError('Another Beta 2 setup is currently running.')
        else:
            import fcntl
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError:raise RuntimeError('Another Beta 2 setup is currently running.')
        try:yield
        finally:
            f.seek(0)
            if os.name=='nt':msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(f,fcntl.LOCK_UN)

@contextlib.contextmanager
def install_lock(directory,emit=lambda *_:None):
    directory=Path(directory);p=directory/'install.lock'
    with guard(directory):
        if p.exists():
            try:owner=json.loads(p.read_text(encoding='utf-8'))['pid']
            except (OSError,ValueError,TypeError,KeyError):raise RuntimeError('An older installation lock exists. Close other beta windows and use Recover interrupted setup.')
            if alive(owner):raise RuntimeError('Another setup process is still active.')
            p.unlink();emit('log','Recovered an interrupted Beta 2 installation lock.')
        fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump({'pid':os.getpid()},f);f.flush();os.fsync(f.fileno())
            yield
        finally:p.unlink(missing_ok=True)

def recover_legacy(directory):
    """Call only after user confirms other Beta 1 installers have stopped."""
    directory=Path(directory);p=directory/'install.lock'
    with guard(directory):
        if not p.exists():return False
        try:owner=json.loads(p.read_text(encoding='utf-8'))['pid']
        except (OSError,ValueError,TypeError,KeyError):owner=None
        if owner is not None and alive(owner):raise RuntimeError('Setup process still active. Nothing removed.')
        p.unlink();return True
