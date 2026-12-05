## Intelligent HUD & Responsive Workspace

- Added optional multi-frame scoreboard auto-fit using stable layout cues. Review the suggested crop before applying; manual adjustment remains available.
- Save and reuse named local HUD layouts.
- Experimental announcement detection supports additional HUD scales, includes context just outside the trim boundaries, and suppresses duplicate overlays in full-game framing.
- Decode HUD source preview frames in a background worker; reuse source pixels and defer image resampling until the window settles.
- Reduce timeline redraws during resizing, reuse thumbnail sizes and draw the audio waveform as a single canvas shape.
- Preserve the fixed top scoreboard, existing camera tracking, timeline editing, user settings, cleanup and proprietary freeware licensing.
- Updated in-app changelog.

## Verification

Local Linux tests passed for all six tabs, thumbnails, waveform, timeline editing, undo/redo, themes, cached and expanded previews, scoreboard fitting and saved layouts, plus a real 1080 x 1920 slow-motion HUD export with audio. The announcement detector retained three confirmed intervals on the reference clip; a synthetic smaller HUD also produced a detection. Legacy/current updater validation, file installation, exact rollback, user-file preservation and GUI restart confirmation passed.

The loaded-timeline resize test reduced complete redraws from 34 to 1 across 35 size changes; total measured event-processing time was 0.81 s vs 0.77 s on Linux. Native Windows resizing and CUDA require real-hardware verification. HUD detection remains layout-dependent; auto-fit and announcement extraction may miss elements or include unwanted pixels. Universal HUD recognition and removal of partial duplicate banners are not claimed.

Update normally through WEHAT Studio.
