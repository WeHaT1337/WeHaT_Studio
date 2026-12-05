## Performance, Timeline & Workspace

- Session-local preview and draft reuse with bounded cache and input-sensitive invalidation.
- Cached video metadata to avoid repeated FFprobe calls.
- New timeline with asynchronously generated source thumbnails, source-audio waveform, zoom and inward trim handles when timed effects are not active. Double-click camera keyframes to open visual focus editing.
- Draft playback updates the main playhead; seeking on the timeline stops playback and previews the selected frame.
- Measured FFmpeg encoding progress where available.
- Resizable editing and preview panels; remember normal window size and panel split.
- Recent recordings and projects in Clip > More; Library recording search.
- Settings > Performance & storage: detect Windows-reported HDD/SSD types, available space, choose temporary/cache drive, and optionally copy and switch the installation to another drive.
- Relocation verifies managed application files, refuses existing destination folders, repairs matching shortcuts, and retains the original installation as a fallback. Personal files and shared AI/Python environments are not automatically moved. New temporary and tracking-cache location takes effect after restart.
- Existing HUD and AI algorithms, automatic updates, cleanup, proprietary freeware licensing and in-app changelog preserved.

## Verification and limitations

Local Linux GUI, timeline thumbnail and waveform, preview-cache, embedded playback, real 1080x1920 audio/video render, legacy archive validation, update and rollback, verified relocation copy and simulated shortcut failure tests passed. Exact ZIP hash is enforced in the publishing workflow. Native Windows drive detection, shortcut relocation and CUDA behavior still need live testing. HDD/SSD detection may report Unknown for storage controllers that do not expose physical-media information.

GPU video decoding, persistent AI model-memory changes, adaptive analysis redesign, mixed-audio waveform editing, direct effect-block editing, and further appearance options are not part of this release. Existing NVIDIA encoding remains unchanged.

Update through the installed app; no separate installation required.
