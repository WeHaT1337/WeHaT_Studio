## Intelligent HUD Placement & Sound Library

- Stable automatic critical-health placement above native HUD: score a bounded sample of original frames using the camera viewport, visual activity and existing overlay exclusions.
- Search, preview, favorite and import local sound effects. Six original synthesized sounds; third-party meme recordings are not bundled. Imported files are referenced at their original paths.
- Optional MOBA event sound suggestions and opt-in auto-add, with manual editing by default. Review before applying.
- Dedicated Sound FX lane, editable start times and volumes, draggable markers, duplication and undo/redo.
- Preserve the eight-additional-effect limit, export audio mix and imported-file cache invalidation; new clips and unattended batch jobs reset timed effects.
- Updated in-app changelog and installation compatibility.

### Validation
Original top-down gameplay reference clip: complete HP bar moved to the centered lower-middle area at 56% of available vertical travel, clear of native bottom HUD, enabled minimap and announcement in the tested frame. Placement took about 0.97 s cold and 0.36 ms warm. Health event 11.42–14.47 s; heartbeat suggestion at 11.417 s. All six synthesized audio files generated successfully. Real five-second 1080 x 1920 60 FPS H.264/AAC slow-motion export with synthesized and imported WAV sounds passed. Linux GUI library add, timeline drag/undo/redo, imported-file cache invalidation, package validation, simulated upgrade and exact rollback with unmanaged file preservation passed. Both loaded 35-step resize smoke tests completed in roughly 1.61 s including programmed waits, with two timeline redraws.

### Limitations
Placement is a heuristic sampled at a bounded number of frames, not semantic character avoidance or guaranteed collision-free placement. It remains fixed throughout a clip. Suggestions cover detected MOBA health events and announcements, not general comedy or game-independent semantic recognition. Auto-add requires user initiation and application. Native Windows playback, individual audio-device preview, import formats beyond WAV, Windows resizing, and fresh CUDA inference still require verification. No overall tracking speedup is claimed.

Update normally through WEHAT Studio.