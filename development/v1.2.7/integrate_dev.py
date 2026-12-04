from pathlib import Path
import sys
# Run only against an extracted development copy of v1.2.6.6; never on a live installation.
root=Path(sys.argv[1]).resolve()
import json, shutil
assert json.loads((root/'package_manifest.json').read_text())['version']=='1.2.6.6'
shutil.copyfile(Path(__file__).with_name('editing_workflow.py'),root/'editing_workflow.py')
p=root/'studio.py';s=p.read_text(encoding='utf-8')
def replace(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b,1)
replace('import ui_polish\n','import ui_polish\nimport editing_workflow\n')
replace('        self.confirm_remove=tk.BooleanVar','        self.auto_recovery=tk.BooleanVar(value=prefs.get("auto_recovery",True))\n        self.confirm_remove=tk.BooleanVar')
replace('        self.apply_theme();self.init_history()','        self.apply_theme();self.init_history()\n        self.recovery=editing_workflow.Recovery(self,SETTINGS.parent/"recovery",updater.VERSION);editing_workflow.bind_shortcuts(self)')
replace('confirm_remove=self.confirm_remove.get()','confirm_remove=self.confirm_remove.get(),auto_recovery=self.auto_recovery.get()')
replace('        finally:self._syncing_preview=False\n        self.draw_timeline()\n    def sync_preview_slider','        finally:self._syncing_preview=False\n        self.sync_preview_slider()\n    def sync_preview_slider')
replace('        finally:self._syncing_preview=False\n        self.draw_timeline()\n    def update_length','        finally:self._syncing_preview=False\n        editing_workflow.move_playhead(self)\n    def update_length')
replace("        c=self.timeline;c.delete('all');dark=", "        self._timeline_state=None\n        c=self.timeline;c.delete('all');dark=")
replace("        c.create_line(X(t),top,X(t),height-2,fill='#ffdc76' if dark else '#a63e00',width=2)", "        self._timeline_state=(d,left,span,top,height,self.zoom.get(),self.slow.get())\n        c.create_line(X(t),top,X(t),height-2,fill='#ffdc76' if dark else '#a63e00',width=2,tags='playhead')")
replace('        if not self.meta or self.busy:return\n        try:_,d=plan(self.config_data(),self.meta)\n        except ValueError:return\n        left,_,_,_=self.timeline_geometry();self.set_preview_time(max(0,min(d-.002,(event.x-left)/max(1,self.timeline.winfo_width()-left-12)*d)))','        if not self.meta or self.busy:return\n        state=getattr(self,"_timeline_state",None)\n        if state is None:return\n        self.timeline.focus_set();d,left,span,*_=state\n        self.set_preview_time(max(0,min(d-.002,(event.x-left)/span*d)))')
replace('        if self.restoring:return\n        if self.history_job:self.after_cancel(self.history_job)','        if self.restoring:return\n        if hasattr(self,"recovery"):self.recovery.changed()\n        if self.history_job:self.after_cancel(self.history_job)')
replace('        finally:self.restoring=False\n    def undo','        finally:self.restoring=False\n        if hasattr(self,"recovery"):self.recovery.changed()\n    def undo')
replace('        self.save_settings();\n        try:self.tmp.cleanup()','        self.save_settings();\n        if hasattr(self,"recovery"):self.recovery.safe_flush()\n        try:self.tmp.cleanup()')
compile(s,str(p),'exec');p.write_text(s,encoding='utf-8')
p=root/'changelog_ui.py';s=p.read_text(encoding='utf-8');replace("    ttk.Label(behaviour,text='Removing a preset never deletes your videos or projects.',wraplength=460).pack(anchor='w',pady=4)","    ttk.Label(behaviour,text='Removing a preset never deletes your videos or projects.',wraplength=460).pack(anchor='w',pady=4)\n    ttk.Checkbutton(behaviour,text='Automatically save local recovery projects',variable=app.auto_recovery,command=app.save_settings).pack(anchor='w',pady=10)\n    ttk.Button(behaviour,text='Open recovery project',command=app.recovery.open).pack(anchor='w',pady=6)");compile(s,str(p),'exec');p.write_text(s,encoding='utf-8')
print('Development integration applied; not a release package.')
