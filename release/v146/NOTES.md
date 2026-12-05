## Performance & Editing

- Directly drag camera keyframes and manual zoom/slow-motion boundary handles on the timeline. Changes are validated and undoable; AI camera boundaries remain protected.
- Experimental optional NVIDIA decoding for main-editor previews and exports, with CPU retry. Off by default; tracking decoding is unchanged.
- Clip-length-aware tracking preset recommendations and suggested CPU thread limits.
- Five Studio+ accent colors.
- Route temporary SAM and recovery frames to the chosen workspace drive.
- Additional cache controls and deferred optional image-library import.
- Existing HUD, tracking logic, project data, clean installation, licensing and updater compatibility preserved.
- In-app changelog updated.

Local Linux GUI, timeline drag/undo/redo, theme, cache, storage and preview regressions passed. CPU-only decoding fallback produced an identical still preview and a valid H.264 1080 x 1920 60 FPS export with audio. Legacy/current updater validation, exact rollback, unmanaged-file preservation and GUI restart confirmation passed.

Native Windows playback/resizing and NVIDIA decode/CUDA performance require real-hardware testing. No measured GPU speedup is claimed. Further adaptive tracking and VRAM optimization are deferred.

Update normally through WEHAT Studio.
