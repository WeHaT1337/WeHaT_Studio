## Advanced AI Camera & Recovery

- Guarded secondary combat context: nearby independently supported damaged cues influence framing only when previously fitted primary cues and trusted subjects remain fitted, movement stays bounded and secondary visibility improves.
- Repair trusted subject crop misses within the existing keyframe limit, preserving identities and confidence.
- Enable adaptive cinematic framing for third-person SAM.
- Smooth short uncertain gaps in the camera path when endpoints are sufficiently close and similar; no fabricated identity confidence.
- Tolerate short corroborated first-person motion gaps and reset attention on suspected scene changes.
- Reuse generic visual proposal evidence during a single recovery hypothesis comparison.
- Preserve the Studio+ workspace, timeline, HUD, storage settings, installation cleanup, licensing and updater compatibility. In-app changelog updated. Old tracking cache keys invalidated; existing projects are retained.

Local tests included synthetic crop repair, uncertainty-gap and proposal-cache checks, offline combat-camera planning with cached SAM observations and freshly scanned reference footage (175/175 primary cues fitted, 12 secondary cue samples fitted, 1x minimum zoom), a 12-second first-person comparison, all six GUI tabs, a 35-step loaded-timeline resize test (two redraws in both versions), legacy/current updater validation, file installation and exact rollback with user-file preservation. No new pretrained SAM inference or native Windows/CUDA tests were performed; motion and health-bar cues remain heuristic. Automatic profile classification and further model-level recovery improvements are deferred.

Update normally through WEHAT Studio.
