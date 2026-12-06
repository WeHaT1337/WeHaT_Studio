## Creator Tools & Critical Health

- Import SRT subtitles on edited-output time. Optional offline CPU Whisper transcription, requiring the user-installed OpenAI Whisper package and a trusted local model. No automatic downloads; cancellation supported.
- Fade and Pop captions, optional final audio normalization, eight additional built-in sound effects and save/load editing styles (no media paths).
- Experimental critical-health HUD: display the real health-bar crop during sustained damage and near-death events, with short look-ahead and hold. Scan up to 60 FPS; cache intervals for repeated previews. Percentage-based by default, optional maximum-HP estimate; no exact HP OCR. Correct crop alignment is required.
- The combined MOBA HUD uses critical health instead of abilities/items; existing explicit overlays are preserved.
- Nonbinding MOBA profile suggestion based on first-frame health-bar evidence.
- Bounded 16 MiB analysis-local reuse of identical normal-pass SAM JPEGs, retaining existing SAM windows and identity verification.
- Compact Studio+ workspace, update compatibility, installation cleanup and in-app changelog preserved.

Local tests passed for all six tabs at 1180 x 920, SRT import/undo/redo, editing-style round trip, cancellation of a local subprocess, synthetic health-event timing through slow motion, preview and full rendering, a 1080 x 1920 60 FPS real gameplay export with audio, byte-identical JPEG reuse, legacy/current updater validation, file installation and exact rollback. A local microbenchmark of 20 repeated JPEG writes improved from 0.301 s to 0.037 s. The first critical-health scan on a 24-second 3440 x 1440 60 FPS reference clip took about 14.4 s; subsequent same-input scans reused results. No critical event was detected in that clip.

Actual Whisper inference, fresh CUDA tracking and native Windows behavior still require verification. Exact HP recognition, new aspect ratios, transitions, image overlays and additional batch enhancements are deferred. No end-to-end tracking speedup or universal health recognition is claimed.

Update normally through WEHAT Studio.
