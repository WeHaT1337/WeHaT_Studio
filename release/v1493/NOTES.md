## Unified Smart Tracking & Intelligent HUD

- Smart Tracking prepares enabled intelligent HUD analysis from the original horizontal recording; preview and export reuse cached results across camera changes.
- Restore the 70% manual confirmation threshold. Identity warnings remain available; unusable paths are rejected and unattended batch safeguards remain.
- Show the full original numerical health strip during critical damage and recovery. Suppress only when the natural strip is fully visible and readable. Improved sampling and recovery hold.
- Replace clipped native kill announcements with a complete banner. A narrow dark backing masks the partial original when necessary.
- Improved scoreboard panel detection and exclusion of obstructed samples from combat/recovery cues. Skip fully obstructed nonmanual SAM windows where possible.
- Updated in-app changelog, version metadata and tracking cache compatibility.

### Validation
- Reference health event: 11.42–14.47 s, complete original numerical strip without mana.
- Scoreboard: 17 expected samples at both 1920 and 960 analysis widths, zero detections in 240 negative reference samples.
- Real 1080x1920 60fps slow-motion render with AAC audio passed.
- Original-source HUD analysis took 12.93–14.88 s locally; warm result reuse under 1 ms.
- Python compilation, GUI tabs, package manifests, legacy/current updater validation, simulated install, preservation of unmanaged files and exact rollback passed.
- 35-resize Linux comparison: 2.929 s / one timeline redraw before, 3.456 s / two redraws after. This run did not demonstrate a resize improvement.

### Limitations
Detection remains layout-dependent. Health numbers are original pixels, not independently recognized by OCR. Announcement backing can cover a narrow gameplay strip. Source HUD and tracking still need separate decoding passes; caching avoids repeated HUD analysis, not all initial decoding. Native Windows and fresh SAM/CUDA inference were not available for verification; broader SAM initialization optimization and end-to-end tracking speed improvements remain unverified.

Update normally through WEHAT Studio.