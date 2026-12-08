Experimental preview — not a stable release.

- Shorten HUD-supported streaks around the setup and final payoff; retain the continuous action and remap caption/audio timing. Explicit full replay editing keeps the original duration.
- Add a guarded automatic full-height crop for supported top-down HUD layouts using repeated personal health/resource-bar observations and bounded camera interpolation. No automatic crop when evidence is ambiguous.
- Compose around nearby opponent health-bar cues where possible; bounded zoom and player-first fit checks. These are geometric estimates, not verified character identity or attack targets.
- Fit source HUD overlays after successful camera preparation and preserve announcements through the existing renderer.
- Explain automatic-camera failures before opening an untracked draft; block unattended rendering when tracking was requested but failed. Save local camera diagnostics.
- Reduce the large brainrot caption size slightly while preserving the previous event-aware audio and caption plan.

Actual recognition and tracking quality vary by recording. This is a conservative layout-specific camera path, not a general subject detector. Automatic removal of internal downtime/scoreboard cuts and improved identity recovery in arbitrary games remain unfinished.