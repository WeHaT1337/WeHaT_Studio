"""Windows-only release smoke test: no personal folders are changed."""
import ctypes, importlib.util, json, os, shutil, sys, tempfile, zipfile
from pathlib import Path
sys.dont_write_bytecode=True
baseline=Path(sys.argv[1]).resolve();package=Path(sys.argv[2]).resolve()
with tempfile.TemporaryDirectory(prefix='wehat test ') as folder:
    tmp=Path(folder);app=tmp/'Studio with spaces';old=tmp/'baseline'
    with zipfile.ZipFile(package) as z:z.extractall(app)
    with zipfile.ZipFile(baseline) as z:z.extractall(old)
    sys.path.insert(0,str(app))
    import desktop_integration as d,updater
    assert updater.VERSION=='1.2.6.3'
    d.shell_identity()
    shell=ctypes.WinDLL('shell32');ole=ctypes.WinDLL('ole32')
    p=ctypes.c_void_p();get=shell.GetCurrentProcessExplicitAppUserModelID
    get.argtypes=[ctypes.POINTER(ctypes.c_void_p)];get.restype=ctypes.c_long
    d.check(get(ctypes.byref(p)))
    try:assert ctypes.wstring_at(p)==d.APP_ID
    finally:
        ole.CoTaskMemFree.argtypes=[ctypes.c_void_p];ole.CoTaskMemFree(p)
    link=app/d.LINK;assert d.create_shortcut(link,app)
    raw=link.read_bytes();assert raw[:4]==b'\x4c\x00\x00\x00'
    assert d.APP_ID.encode('utf-16le') in raw, 'Shortcut lacks app identity'
    assert 'studio.ico'.encode('utf-16le') in raw, 'Shortcut lacks icon path'
    assert d.create_shortcut(link,app) is False
    second=tmp/'Mock Desktop'/d.LINK;assert d.create_shortcut(second,app)
    (app/'my_project.json').write_text('keep')
    (app/'my_video.mp4').write_bytes(b'keep')
    (app/'__pycache__').mkdir()
    (app/'__pycache__'/'studio.cpython-312.pyc').write_bytes(b'cache')
    (app/'__pycache__'/'user.txt').write_text('keep')
    for name in d.LEGACY:(app/name).write_bytes(b'legacy')
    d.clean(app,tmp/'appdata')
    assert all(not (app/n).exists() and (tmp/'appdata'/'legacy-backups'/n).read_bytes()==b'legacy' for n in d.LEGACY)
    assert not (app/'__pycache__'/'studio.cpython-312.pyc').exists()
    assert (app/'__pycache__'/'user.txt').is_file()
    d.compact(app,True)
    assert d.attributes(app/'studio.py')&2
    assert d.attributes(app/'sounds')&2
    for name in (d.LINK,'my_project.json','my_video.mp4','START_HERE.txt','CHANGELOG.txt'):assert not d.attributes(app/name)&2
    replacement=tmp/'replacement.txt';replacement.write_text('replacement')
    updater.atomic_copy(replacement,app/'studio.py')
    assert (app/'studio.py').read_text()=='replacement'
    d.compact(app,True);assert d.attributes(app/'studio.py')&2
    d.compact(app,False);assert not d.attributes(app/'studio.py')&2 and not d.attributes(app/'sounds')&2
    # The running v1.2.6.2 updater must accept the new package, then be able to roll it back.
    spec=importlib.util.spec_from_file_location('old_updater',old/'updater.py');previous=importlib.util.module_from_spec(spec);spec.loader.exec_module(previous)
    stage=tmp/'stage';previous.extract_verified(package,stage,'1.2.6.3')
    applied=previous.install_files(old,stage,'1.2.6.3',tmp/'backup')
    assert (old/'desktop_integration.py').is_file()
    previous.rollback(old,tmp/'backup',applied)
    assert not (old/'desktop_integration.py').exists()
    # No user content was removed or rewritten.
    assert (app/'my_project.json').read_text()=='keep'
    assert (app/'my_video.mp4').read_bytes()==b'keep'
print('Windows shortcuts, application ID, folder cleanup, hidden-file replacement and baseline updater rollback passed.')
