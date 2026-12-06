## Studio+ responsiveness hotfix

- Replace costly stretchable image backgrounds with native solid-colour controls, retaining the Studio+ palette, switches and slider handles. Corners are flatter.
- Defer pane-ratio enforcement and editing-panel reflow until resizing settles; preserve existing preview.
- Coalesce intermediate progress, including creator-model installation, without losing terminal messages.
- Stabilize creator status area and compact workspace controls.

Three local Linux Studio+ synthetic 60-step resize runs: median of run medians 34.16 ms before vs 5.87 ms after (~83% lower); median of run p95 values 55.21 ms vs 8.77 ms (~84% lower). Forced sash applications 60 to 1. This measures event-processing time, not display FPS or actual Windows hardware latency. Linux and Windows smoke checks gate publication. Finish any active setup or export before updating; no model reinstall is needed. This is a targeted fix, not a full codebase rewrite.
