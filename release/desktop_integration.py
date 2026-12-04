"""Windows app identity, branded shortcuts and reversible folder housekeeping."""
import ctypes as C
from ctypes import wintypes as W
import json, os, re, shutil, subprocess, sys, uuid
from pathlib import Path

APP_ID='WeHaT.Studio.Editor'
ROOT=Path(__file__).resolve().parent
DATA=Path(os.environ.get('LOCALAPPDATA', str(Path.home()/'.config')))/'WEHAT Studio'
LINK='WEHAT Studio.lnk'
LEGACY=('manifest_pre_four_part_version.bak','updater_pre_four_part_version.bak')
HIDDEN=2

class GUID(C.Structure):
    _fields_=[('raw',C.c_ubyte*16)]
    def __init__(self,value):super().__init__((C.c_ubyte*16).from_buffer_copy(uuid.UUID(value).bytes_le))
class PROPERTYKEY(C.Structure):
    _fields_=[('fmtid',GUID),('pid',W.DWORD)]
class PROPVARIANT(C.Structure):
    _fields_=[('vt',C.c_ushort),('r1',C.c_ushort),('r2',C.c_ushort),('r3',C.c_ushort),('data',C.c_void_p*2)]

def check(hr):
    if hr<0:raise OSError(f'Windows shell error 0x{hr & 0xffffffff:08x}')

def shell_identity():
    if os.name!='nt':return
    f=C.WinDLL('shell32').SetCurrentProcessExplicitAppUserModelID
    f.argtypes=[W.LPCWSTR];f.restype=C.c_long
    check(f(APP_ID))

def _method(obj,index,result,*args):
    table=C.cast(obj,C.POINTER(C.POINTER(C.c_void_p))).contents
    return C.WINFUNCTYPE(result,C.c_void_p,*args)(table[index])

def _call(obj,index,types,*args):
    check(_method(obj,index,C.c_long,*types)(obj,*args))

def _query(obj,iid):
    p=C.c_void_p();g=GUID(iid)
    _call(obj,0,(C.POINTER(GUID),C.POINTER(C.c_void_p)),C.byref(g),C.byref(p));return p

def _release(obj):
    if obj:_method(obj,2,W.ULONG)(obj)

def known_folder(guid):
    shell=C.WinDLL('shell32');ole=C.WinDLL('ole32');p=C.c_void_p();g=GUID(guid)
    f=shell.SHGetKnownFolderPath;f.argtypes=[C.POINTER(GUID),W.DWORD,W.HANDLE,C.POINTER(C.c_void_p)];f.restype=C.c_long
    free=ole.CoTaskMemFree;free.argtypes=[C.c_void_p];free.restype=None
    check(f(C.byref(g),0,None,C.byref(p)))
    try:return Path(C.wstring_at(p))
    finally:free(p)

def create_shortcut(path,root=ROOT):
    """Use IShellLinkW and IPropertyStore; no PowerShell or console required."""
    if os.name!='nt':raise OSError('Windows only')
    path=Path(path);root=Path(root).resolve()
    if path.is_symlink():raise OSError('Shortcut path is a link; refusing to overwrite.')
    existing=path.exists()
    path.parent.mkdir(parents=True,exist_ok=True)
    exe=Path(sys.executable)
    if exe.name.lower()!='pythonw.exe':exe=exe.with_name('pythonw.exe')
    if not exe.is_file():raise OSError('Windowed Python launcher not found.')
    args=subprocess.list2cmdline([str(root/'START_STUDIO.pyw')]);icon=str(root/'studio.ico')
    ole=C.WinDLL('ole32')
    init=ole.CoInitializeEx;init.argtypes=[C.c_void_p,W.DWORD];init.restype=C.c_long
    hr=init(None,2);initialized=hr>=0
    if not initialized and hr & 0xffffffff!=0x80010106:check(hr)
    link=persist=store=None;pv=PROPVARIANT()
    try:
        cls=GUID('00021401-0000-0000-C000-000000000046');iid=GUID('000214F9-0000-0000-C000-000000000046');link=C.c_void_p()
        create=ole.CoCreateInstance;create.argtypes=[C.POINTER(GUID),C.c_void_p,W.DWORD,C.POINTER(GUID),C.POINTER(C.c_void_p)];create.restype=C.c_long
        check(create(C.byref(cls),None,1,C.byref(iid),C.byref(link)))
        persist=_query(link,'0000010B-0000-0000-C000-000000000046')
        if existing:
            if not regular(path):raise OSError('Shortcut path is not a regular file.')
            _call(persist,5,(W.LPCWSTR,W.DWORD),str(path),0)
            oldargs=C.create_unicode_buffer(32768);oldpath=C.create_unicode_buffer(32768)
            _call(link,10,(W.LPWSTR,C.c_int),oldargs,len(oldargs))
            _call(link,3,(W.LPWSTR,C.c_int,C.c_void_p,W.DWORD),oldpath,len(oldpath),None,4)
            if oldargs.value==args and os.path.normcase(oldpath.value)==os.path.normcase(str(exe)):return False
            raise OSError('A different shortcut named WEHAT Studio already exists: '+str(path))
        for idx,value in ((20,str(exe)),(11,args),(9,str(root)),(7,'WEHAT Studio — Play. Capture. Create.')):_call(link,idx,(W.LPCWSTR,),value)
        _call(link,17,(W.LPCWSTR,C.c_int),icon,0)
        store=_query(link,'886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99')
        key=PROPERTYKEY(GUID('9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3'),5)
        # Borrow the UTF-16 buffer for SetValue; the property store copies it.
        appid=C.create_unicode_buffer(APP_ID);pv.vt=31;pv.data[0]=C.cast(appid,C.c_void_p).value
        _call(store,6,(C.POINTER(PROPERTYKEY),C.POINTER(PROPVARIANT)),C.byref(key),C.byref(pv));_call(store,7,())
        # Save to a unique path, then atomically move without replacing a preexisting link.
        temp=path.with_name(f'WEHAT-{uuid.uuid4().hex}.lnk')
        try:
            _call(persist,6,(W.LPCWSTR,W.BOOL),str(temp),True)
            if path.exists():return False
            os.rename(temp,path)
        finally:temp.unlink(missing_ok=True)
        return True
    finally:
        for obj in (persist,store,link):_release(obj)
        if initialized:ole.CoUninitialize()

def desktop_path():return known_folder('B4BFCC3A-DB2C-424C-B029-7FE99A87C641')/LINK

def programs_path():return known_folder('A77F5D77-2E2B-44C3-A6A2-ABA601054A51')/LINK

def attributes(path):
    f=C.WinDLL('kernel32',use_last_error=True).GetFileAttributesW;f.argtypes=[W.LPCWSTR];f.restype=W.DWORD
    v=f(str(path))
    if v==0xffffffff:raise C.WinError(C.get_last_error())
    return v

def set_hidden(path,hidden):
    if os.name!='nt':return
    old=attributes(path);new=(old|HIDDEN) if hidden else (old&~HIDDEN)
    if new!=old:
        f=C.WinDLL('kernel32',use_last_error=True).SetFileAttributesW;f.argtypes=[W.LPCWSTR,W.DWORD];f.restype=W.BOOL
        if not f(str(path),new or 128):raise C.WinError(C.get_last_error())

def plain(path):
    return not path.is_symlink() and not (hasattr(path,'is_junction') and path.is_junction()) and (os.name!='nt' or not (attributes(path)&0x400))

def regular(path):
    return path.is_file() and plain(path)

def managed_names(root=ROOT):
    data=json.loads((root/'package_manifest.json').read_text(encoding='utf-8'))
    return set(data['files'])|{'package_manifest.json'}

def compact(root=ROOT,enabled=True):
    """Hide only managed internal files, never user content; reversible."""
    if os.name!='nt':return
    if enabled:create_shortcut(root/LINK,root)
    from updater import target_path
    for name in sorted(managed_names(root)):
        if name in ('START_HERE.txt','CHANGELOG.txt'):continue
        p=target_path(root,name)
        if regular(p):set_hidden(p,enabled)
    # The sounds folder is hidden only when every entry belongs to the package.
    sound=root/'sounds'
    if sound.is_dir() and plain(sound):
        owned={root/name for name in managed_names(root)}
        if not enabled or all(x in owned and regular(x) for x in sound.iterdir()):set_hidden(sound,enabled)

def clean(root=ROOT,data=DATA):
    """Archive known obsolete compatibility backups and remove known bytecode only."""
    names=managed_names(root)
    cache=root/'__pycache__'
    if cache.is_dir() and plain(cache):
        stems={Path(n).stem for n in names if '/' not in n and n.endswith(('.py','.pyw'))}
        for p in cache.iterdir():
            if regular(p) and any(re.fullmatch(re.escape(stem)+r'\.cpython-\d+[a-z]*(?:\.opt-[12])?\.pyc',p.name) for stem in stems):p.unlink()
        try:cache.rmdir()
        except OSError:pass
    for name in LEGACY:
        p=root/name
        if not regular(p):continue
        dest=data/'legacy-backups'/name;dest.parent.mkdir(parents=True,exist_ok=True)
        if dest.exists():
            if not regular(dest) or dest.read_bytes()!=p.read_bytes():continue
        else:
            with dest.open('xb') as f:f.write(p.read_bytes())
        if dest.read_bytes()==p.read_bytes():p.unlink()

def startup(app):
    if os.name!='nt':return
    try:
        create_shortcut(ROOT/LINK)
        try:create_shortcut(programs_path())
        except OSError:pass
        # No overwrite; a deliberate click in Settings creates the Desktop shortcut.
        clean()
        compact(enabled=app.compact_files.get())
    except Exception as exc:
        app.status.set('Windows integration: '+str(exc))
        try:DATA.mkdir(parents=True,exist_ok=True);(DATA/'desktop_integration_error.txt').write_text(str(exc),encoding='utf-8')
        except OSError:pass

def make_desktop(app):
    from tkinter import messagebox
    try:
        p=desktop_path();created=create_shortcut(p)
        messagebox.showinfo('WEHAT Studio',('Created desktop shortcut: ' if created else 'A shortcut with this name already exists: ')+str(p),parent=app.settings_window)
    except Exception as e:messagebox.showerror('Desktop shortcut',str(e),parent=app.settings_window)

def change_compact(app):
    from tkinter import messagebox
    try:
        create_shortcut(ROOT/LINK);compact(enabled=app.compact_files.get());app.save_settings()
    except Exception as e:
        app.compact_files.set(False)
        try:compact(enabled=False)
        except Exception:pass
        app.save_settings();messagebox.showerror('Installation folder',str(e),parent=app.settings_window)
