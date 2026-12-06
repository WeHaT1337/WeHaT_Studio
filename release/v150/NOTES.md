## Highlight Discovery & Creator Engine

WEHAT Studio 1.5.0 introduces a local workflow for discovering candidate highlights in recordings and automatically rendering reviewable short-form videos.

- Creator workspace: scan one or multiple recordings, cache analysis, rank candidates, review or render selected clips, and resume persistent batches.
- One-button **Analyze and render automatically** workflow.
- Five creator styles: brainrot, funny, competitive, cinematic and clean; save channel-specific style preferences.
- Four built-in recreated meme sounds: FAHHH, Vine Boom-style, Bruh and Metal Pipe, with provider-stated CC0 provenance and contextual selection. Original viral recordings are not bundled.
- Optional isolated local vision and speech models, explicit setup, offline inference, word-active speech captions and contextual caption suggestions.
- Automatic event-based sound and visual effects, with confidence gating, cooldowns and conservative trimming.
- Timed shake, zoom punch, monochrome, arrows, focus boxes, fades and local image/GIF/video overlays.
- Advanced multi-segment editing: trim, split, merge, reorder, replay, freeze, stepped speed ramps, captions, music, sound effects, undo/redo and three aspect presets. This workspace has a separate full-frame/center-crop renderer; use the main editor to retain smart camera paths and HUDs.
- Existing camera tracking, rendering and updater integration retained.

### Verification
The application code is taken from the exact integration artifact of successful GitHub Actions run 47675456010. Linux: 25 development tests and 5 integration tests passed. Windows: native GUI construction, upgrade/rollback with user-file preservation and 5 renderer integration tests passed. Separate CPU model smoke test 47674751589 successfully generated valid vision JSON and speech word captions. These tests do not establish gameplay classification accuracy or GPU performance. Release packaging retains the tested application code, updates documentation and verifies the manifest and updater-compatible archive.

### Limitations
Without installed optional models, highlight discovery is activity-based. Model judgments, timing, captions and camera seeds are fallible; review every output. Real three-hour gameplay quality, broader gameplay recognition, exact OCR, automated narrative rearrangement, hook rewriting, seamless looping, and GPU-specific performance remain future work. There is no automatic upload or guarantee of views. Sound pack provenance is recorded in sounds/meme-license.json; subjective suitability requires review.

### Updating
Save your project and use Settings → Updates, or check for updates normally through Studio. Existing compatible installs can use the checksum-verified updater. For creator AI, open Clip → Discover highlights, then choose the optional NVIDIA or CPU setup once. Model setup needs internet, compatible Python and at least 15 GiB free disk space. Basic discovery and manual tools work without the optional models.
