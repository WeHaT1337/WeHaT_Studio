import sys, tempfile, time, json, os, pathlib, tkinter as tk
from tkinter import ttk
root=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(root))
os.environ.pop('WEHAT_STARTUP_MARKER',None)
import studio,channel_presets as cp,ui_polish,updater
studio.executable=lambda _:True
studio.Studio.check_updates=lambda *a,**kw:None
studio.desktop_integration.startup=lambda *a:None
errors=[]
studio.Studio.report_callback_exception=lambda self,*a:errors.append(str(a[1]))
def close(a):
    for id in a.tk.splitlist(a.tk.call('after','info')):a.after_cancel(id)
    a.tmp.cleanup();a.destroy()
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td);studio.SETTINGS=p/'settings.json';a=studio.Studio();a.update()
    assert a.channel_names==[] and type(a.channel_input) is ttk.Entry
    a.channel_draft.set('My Channel');cp.add(a);assert a.channel_names==['My Channel']
    assert tuple(a.channel_input['values'])==('My Channel',)
    cp.add(a);assert type(a.channel_input) is ttk.Entry and a.vars['channel'].get()=='My Channel'
    a.channel_draft.set('Other Channel');cp.add(a);assert a.channel_names==['My Channel','Other Channel']
    cp.add(a);a.channel_draft.set('Not saved');cp.cancel(a);assert a.vars['channel'].get()=='Other Channel'
    real=ui_polish.confirm; calls=[]
    ui_polish.confirm=lambda *args,**kw:(calls.append(args[1]),False)[1]
    cp.remove(a);assert len(a.channel_names)==2 and calls==['Remove preset']
    ui_polish.confirm=lambda *args,**kw:True
    cp.remove(a);assert a.vars['channel'].get()=='My Channel'
    a.confirm_remove.set(False);cp.remove(a);assert a.channel_names==[] and type(a.channel_input) is ttk.Entry
    ui_polish.confirm=real
    a.channel_draft.set('Saved Channel');cp.add(a)
    a.vars['hook'].set('Recovery test');a.save_update_recovery();assert json.loads((p/'update_recovery.rssproject').read_text())['settings']['hook']=='Recovery test'
    a.vars['hook'].set('different');a.recover_after_update();assert a.vars['hook'].get()=='Recovery test'
    def cancel_dialog():
        def visit(w):
            if isinstance(w,ttk.Button) and w.cget('text')=='Cancel':w.invoke();return True
            return any(visit(c) for c in w.winfo_children())
        if not visit(a):a.after(50,cancel_dialog)
    a.after(300,cancel_dialog);assert real(a,'Test dialog','Confirm?') is False
    a.theme_choice.set('Studio+');a.apply_theme();a.set_text_size(20);a.geometry('850x600');a.update();time.sleep(.15);a.update()
    assert a.header.winfo_ismapped() and a.export_button.winfo_ismapped();top=a.open_settings();a.update();assert top.winfo_exists();top.destroy()
    a.vars['hook'].set('Newest edit');a.busy=True;a.update_results.put(('downloaded',(p/'stage','1.2.7')))
    def helper(work,version):
        assert json.loads((p/'update_recovery.rssproject').read_text())['settings']['hook']=='Newest edit';calls.append('helper')
    updater.launch_helper=helper;a.on_close=lambda:calls.append('close');ui_polish.confirm=lambda *args,**kw:(_ for _ in ()).throw(AssertionError('second prompt'))
    a.poll_updates();assert calls[-2:]==['helper','close']
    assert not errors,errors
    close(a);a=studio.Studio();a.update();assert not a.confirm_remove.get() and a.channel_names==['Saved Channel'];close(a)
print('Inline preset create/cancel/remove, confirmation preference, themed modal, compact toolbar, recovery and single-confirmation restart passed.')
