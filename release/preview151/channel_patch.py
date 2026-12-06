"""Add an explicit, optional prerelease channel and safe stable return."""
from pathlib import Path
def patch(root,version):
    root=Path(root)
    def edit(n,a,b):
        p=root/n;s=p.read_text(encoding="utf-8")
        assert s.count(a)==1,(n,a[:100],s.count(a))
        p.write_text(s.replace(a,b,1),encoding="utf-8")
    def section(n,a,b,new):
        p=root/n;s=p.read_text(encoding="utf-8");i=s.index(a);j=s.index(b,i)
        p.write_text(s[:i]+new+s[j:],encoding="utf-8")
    section("updater.py","def version_tuple(value):","def trusted_url",'''def version_tuple(value):
    if not isinstance(value,str):raise ValueError("Invalid version")
    m=re.fullmatch(r'v?(\\d{1,4}\\.\\d{1,4}\\.\\d{1,4}(?:\\.\\d{1,4})?)(?:-preview\\.(\\d{1,4}))?',value)
    if not m:raise ValueError("Unsupported release version")
    parts=tuple(map(int,m.group(1).split(".")))
    return parts+(0,)*(4-len(parts))+(0 if m.group(2) else 1,int(m.group(2) or 0))


def is_preview(value):
    version_tuple(value)
    return "-preview." in value


''')
    section("updater.py","def check_release():","def digest(",'''def release_data(raw):
    if raw.get("draft"):return None
    tag=raw.get("tag_name","")
    try:
        version_tuple(tag)
        pre=is_preview(tag)
    except ValueError:return None
    if pre!=bool(raw.get("prerelease")):return None
    version=tag.lstrip("v")
    name=f"WEHAT_Studio_v{version}.zip"
    base=f"https://github.com/{REPO}/releases/download/{tag}/"
    assets={x.get("name"):x.get("browser_download_url") for x in raw.get("assets",[])}
    if any(assets.get(key)!=base+key for key in (name,name+".sha256")):
        return None
    return {"version":version,"name":name,"url":base+name,"checksum":base+name+".sha256",
            "notes":str(raw.get("body") or "No release notes.")[:1600],"prerelease":pre,"return_to_stable":False}


def check_release(stable_only=False):
    # Prioritize newer stable releases. Older stable releases are offered only
    # from an installed preview through the explicit return action.
    stable=release_data(json.loads(fetch(f"https://api.github.com/repos/{REPO}/releases/latest",1024*1024)))
    if not stable or stable["prerelease"]:raise ValueError("No complete stable release available")
    if stable_only:
        if not is_preview(VERSION):return None
        return {**stable,"return_to_stable":True}
    if version_tuple(stable["version"])>version_tuple(VERSION):return stable
    releases=json.loads(fetch(f"https://api.github.com/repos/{REPO}/releases?per_page=30",2*1024*1024))
    previews=[r for raw in releases if (r:=release_data(raw)) and r["prerelease"]
              and version_tuple(r["version"])>version_tuple(VERSION)]
    return max(previews,key=lambda r:version_tuple(r["version"])) if previews else None


''')
    edit("updater.py","def install_files(root, stage, expected, backup):","def install_files(root, stage, expected, backup, allow_stable_return=False):")
    edit("updater.py","    if version_tuple(expected)<=version_tuple(current['version']): raise ValueError('Update must be newer than installed version.')",
         '''    returning=allow_stable_return and is_preview(current["version"]) and not is_preview(expected)
    if allow_stable_return and not returning:raise ValueError("Stable return is only permitted from a preview")
    if not returning and version_tuple(expected)<=version_tuple(current["version"]):raise ValueError("Update must be newer than installed version.")''')
    edit("updater.py","    names=list(incoming)+[MANIFEST]","""    remove=sorted(set(old)-set(incoming)) if returning else []
    # Remove only verified preview-owned files, never user-created files.
    for name in remove:
        path=target_path(root,name)
        if path.exists() and (not path.is_file() or digest(path)!=old[name]):
            raise ValueError("Modified preview file; stable return stopped: "+name)
    names=list(incoming)+[MANIFEST]+remove""")
    edit("updater.py","            atomic_copy(stage/name,target_path(root,name));applied.append(name)","""            dest=target_path(root,name)
            if name in remove:dest.unlink(missing_ok=True)
            else:atomic_copy(stage/name,dest)
            applied.append(name)""")
    edit("updater.py","def launch_helper(work, expected):","def launch_helper(work, expected, allow_stable_return=False):")
    edit("updater.py","str(os.getpid())],cwd=str(work)","str(os.getpid()),'stable-return' if allow_stable_return else 'update'],cwd=str(work)")
    edit("updater.py","def apply_update(root,work,expected,pid):","def apply_update(root,work,expected,pid,allow_stable_return=False):")
    edit("updater.py","applied=install_files(root,work/'stage',expected,backup)","applied=install_files(root,work/'stage',expected,backup,allow_stable_return)")
    edit("updater.py","if __name__=='__main__' and len(sys.argv)==6 and sys.argv[1]=='--apply':\n    apply_update(Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve(),sys.argv[4],int(sys.argv[5]))",
         """if __name__=='__main__' and len(sys.argv) in (6,7) and sys.argv[1]=='--apply':
    apply_update(Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve(),sys.argv[4],int(sys.argv[5]),len(sys.argv)==7 and sys.argv[6]=='stable-return')""")
    edit("studio.py","    def check_updates(self,manual=False):","    def check_updates(self,manual=False,stable_only=False):")
    edit("studio.py","        if self.update_checking:\n            if manual:self.update_manual=True\n            return","""        if self.update_checking or self.busy or (getattr(self,"creator150_window",None) is not None and self.creator150_window.winfo_exists()):
            if manual:messagebox.showinfo("Updates","Close the Creator workspace and finish active work or downloads before checking updates.")
            return""")
    edit("studio.py","updater.check_release()))","updater.check_release(stable_only)))")
    edit("studio.py","                if self.busy:\n                    self.update_results.put((kind,data))","""                if self.busy or (getattr(self,"creator150_window",None) is not None and self.creator150_window.winfo_exists()):
                    self.update_results.put((kind,data))""")
    edit("studio.py","No newer stable release found.","No newer release found.")
    edit("studio.py","No newer published stable release found.","No newer compatible release found.")
    edit("studio.py",'''                        self.update_status.set('Version '+data['version']+' available')
                        notes=data['notes']
                        if ui_polish.confirm(self,'Update available',f'WEHAT Studio {data["version"]} is available (installed: {updater.VERSION}). Download, install and restart automatically? Your current editing session will be saved locally before restart. Close any other Studio windows.',action='Update and restart',details=notes):
                            self.download_update(data)''','''                        pre=data.get("prerelease",False);back=data.get("return_to_stable",False)
                        title="Return to stable" if back else "Pre-release available — experimental" if pre else "Update available"
                        warning=("This is an experimental pre-release. It may contain bugs or unfinished features. "
                                 "You can decline and stay on stable, or later use Settings → Updates → Return to stable. "
                                 if pre else "Return to the latest published stable version. Preview-only features may be unavailable. " if back else "")
                        self.update_status.set(title+": "+data["version"])
                        if ui_polish.confirm(self,title,warning+f'WEHAT Studio {data["version"]} (installed: {updater.VERSION}). Download, install and restart? Your editing session will be saved locally. Save important projects separately and close other Studio windows.',
                            action="Return to stable" if back else "Install pre-release" if pre else "Update and restart",details=data["notes"]):
                            self.download_update(data)''')
    edit("studio.py","                    work,version=data","                    work,version,stable_return=data")
    edit("studio.py","updater.launch_helper(work,version);","updater.launch_helper(work,version,stable_return);")
    edit("studio.py","(updater.download_release(release),release['version'])","(updater.download_release(release),release['version'],release.get('return_to_stable',False))")
    edit("changelog_ui.py","(?:beta|rc)","(?:beta|rc|preview)")
    edit("changelog_ui.py","Check for stable releases. Downloads are verified and installation is confirmed before restarting. Save important projects first.","Stable releases are prioritized. Optional pre-releases show a warning before installation. Downloads are verified. Save important projects before switching versions.")
    edit("changelog_ui.py","    ttk.Button(updates,text='Check for updates',command=lambda:app.check_updates(True)).pack(anchor='w',pady=4)",
         """    ttk.Button(updates,text='Check for updates',command=lambda:app.check_updates(True)).pack(anchor='w',pady=4)
    if updater.is_preview(updater.VERSION):
        ttk.Label(updates,text='PRE-RELEASE — Experimental build',style='Hint.TLabel').pack(anchor='w',pady=4)
        ttk.Button(updates,text='Return to stable',command=lambda:app.check_updates(True,stable_only=True)).pack(anchor='w',pady=4)""")
    for n in ("studio.py","updater.py","release_preflight.py","changelog_ui.py","START_HERE.txt","tracking_ui140.py","ai_beta1.py"):
        p=root/n;s=p.read_text(encoding="utf-8");p.write_text(s.replace("1.5.0.3",version),encoding="utf-8")
