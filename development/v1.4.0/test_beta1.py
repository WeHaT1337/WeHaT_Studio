"""Verify isolated beta setup and GUI; optional actual runtime install on Windows CI."""
import os,sys,pathlib,tempfile,threading,hashlib,json,zipfile,contextlib,time
root=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(root))
import ai_beta1 as ai,studio,updater,desktop_integration
from tkinter import ttk
assert studio.SETTINGS.parent.name=='WEHAT Studio Beta 1'
assert ai.ROOT==studio.SETTINGS.parent and updater.DATA==ai.ROOT and desktop_integration.DATA==ai.ROOT
assert desktop_integration.APP_ID=='WeHaT.Studio.Beta1'
assert updater.VERSION=='1.4.0-beta.1'
assert (root/'START_BETA.cmd').exists() and not (root/'START_STUDIO.pyw').exists() and not (root/'package_manifest.json').exists()
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td).resolve();ai.ROOT=p/'beta';ai.MODELS=ai.ROOT/'models';ai.ENV=ai.ROOT/'ai-environments';ai.MARKER=ai.ROOT/'ai-runtime.json'
    studio.SETTINGS=ai.ROOT/'settings.json';studio.Studio.enable_drop=lambda *a:None;studio.messagebox.showwarning=lambda *a,**k:None
    errors=[];studio.Studio.report_callback_exception=lambda self,*a:errors.append(str(a[1]))
    a=studio.Studio();a.update();a.check_updates(True);assert 'disabled' in a.update_status.get()
    top=a.open_settings();a.update();assert 'AI Engine' in top.navigation.pages;top.navigation.select('AI Engine');a.update()
    manager=a.ai_manager;manager.open();a.update();assert manager.window.winfo_exists()
    manager.check()
    end=time.monotonic()+15
    while manager.diagnostics is None:
        if time.monotonic()>end:raise AssertionError(('diagnostic timeout',errors))
        a.update();time.sleep(.02)
    assert not manager.diagnostics['sam_ready']
    manager.close();top.destroy()
    assert not errors,errors
    a.on_close();assert studio.SETTINGS.exists()
    # Test model checksum handling without trusting a file merely because of its name.
    ai.MODELS.mkdir(parents=True,exist_ok=True)
    file=ai.model_path('Tiny');file.write_bytes(b'wrong')
    try:ai.verify_model(file)
    except ValueError:pass
    else:raise AssertionError('Invalid checkpoint accepted')
    fake=ai.ENV/'cpu-fixture';fake.mkdir(parents=True);(fake/'pyvenv.cfg').write_text('fixture')
    ai.atomic_json(ai.MARKER,{'environment':'cpu-fixture'});assert ai.active_env()==fake
    ai.atomic_json(ai.MARKER,{'environment':'../stable'});assert ai.active_env() is None
    report=ai.report_data({'backend':'SAM 2.1 CUDA','frames':20,'uncertain':[.1]},1.234,False,'C:/private/folder/sam2.1_hiera_tiny.pt')
    assert report['model']=='sam2.1_hiera_tiny.pt' and 'private' not in json.dumps(report)
    print('Beta UI, independent settings and updater storage, model validation, report privacy and runtime selection passed.')
    if '--install-cpu' in sys.argv:
        ai.MARKER.unlink(missing_ok=True)
        data=ai.install('cpu',threading.Event(),lambda k,v:print(k,v,flush=True))
        assert data['sam_ready'] and not data['cuda_kernel'],data
        model=ai.download('Tiny',threading.Event(),lambda k,v:print(k,v,flush=True))
        ai.download('Small',threading.Event(),lambda k,v:print(k,v,flush=True))
        py=ai.python_for(ai.active_env())
        import subprocess
        test=pathlib.Path(__file__).with_name('test_sam140.py')
        subprocess.run([str(py),str(test),str(root),str(model)],check=True)
        print('Actual isolated Windows CPU installation, both official model downloads and native pretrained SAM inference passed.')
