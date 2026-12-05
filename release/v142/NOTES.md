## HUD & Studio+ Polish

- Fixed full-width scoreboard at the top of the vertical output, with no positioning step.
- Added combined and individual HUD presets, rendered vertical preview, drag/resize controls for movable overlays, and collapsible advanced settings.
- Replaced the permanent announcement crop with experimental event-gated transparent extraction and duplicate suppression. Detection is layout-dependent and may miss or imperfectly extract events.
- Unified tracking profile labels: Third-person, First-person, and MOBA / Top-down. Existing settings and projects migrate automatically.
- Improved Studio+ themed dialogs and simplified export confirmation.
- Improved tidy-folder behavior and added a repair action in Settings > Updates. Only verified application files are eligible for hiding; user files remain untouched.
- Updated in-app changelog; existing tracking algorithms and proprietary freeware licensing preserved.

## Verification

Local GUI, HUD render, legacy updater validation, update and rollback, startup handshake, and selected tracking regression tests passed. Windows-specific hiding and CUDA operation still require live verification. HUD presets are layout-dependent.

Use the existing app's updater. The ZIP and SHA-256 asset are also available below.
