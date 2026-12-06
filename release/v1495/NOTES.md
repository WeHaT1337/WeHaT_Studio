## Intelligent Audio & Automation

- Apply now commits pending AI sound suggestions; undo restores previous mode and edits.
- Automatic audio mode is the default for new editing sessions. Draft and final export plan effects from original-source gameplay without opening the library. Existing projects with manual sound edits retain manual mode on migration.
- Eight additional original synthesized effects (25 total built-in effects). More audible heartbeat with harmonics and increased suggested gain, peak-normalized synthesized effects.
- Sparse health/announcement-driven selection with cooldowns, repeat limits and manual-sound collision checks; conservative audio-transient fallback for unsupported footage.
- Automatic backing-track ducking for timed additional effects. Preserve edited-output timing through slow motion.
- Updated in-app changelog, existing file cleanup and updater compatibility.

### Validation
Real top-down gameplay source: automatic heartbeat selected at 11.417 s, 78% gain, with zero manual effects. Cold event analysis 9.44 s and warm lookup 0.0004 s. All 14 synthesized effects generated with nonzero normalized peaks. Manual/automatic 17-second draft render comparison verified measurable soundtrack differences at the expected event, with mono decoded automatic peak 0.638. Full H.264 1080 x 1920 60 FPS export with audio and slow motion passed. Linux GUI all six tabs, pending Apply and undo, package manifest, legacy 1.3.3 validation, simulated upgrade from 1.4.9.4 and byte-exact rollback with user-file preservation passed. One loaded 35-step resize smoke test: 1.637 s before vs 2.046 s after, including programmed waits, one timeline redraw each. No resize speedup claimed.

### Limitations
Automatic sounds are planned at render time and not materialized as editable timeline markers unless accepted in the library. Event selection remains heuristic; audio peaks are not semantic comedy recognition. Actual third-party meme recordings are not bundled because redistribution rights are unverified. Fresh CUDA, native Windows resizing and playback, subjective sound quality and broader automatic event recognition still need verification. No overall tracking speedup claimed.

Update normally through WEHAT Studio.