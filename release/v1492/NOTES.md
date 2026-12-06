## Intelligent HUD & Occlusion

- Conservative MOBA scoreboard-obstruction recognition: leave subjects unverified, avoid automatic recovery hypotheses and bridging through detected scoreboard samples, suppress enemy scans on the panel, and report obstruction timestamps.
- Wider critical-health strip fitting with partial resource-bar corroboration, revised percentage-based event thresholds, and original health pixels only.
- Additional larger/lower kill announcement layout detection and expanded contrast-supported glyph extraction.
- More efficient integer color comparisons in enemy-bar scanning; avoid duplicate same-size preview resize events.
- Preserve Studio+ appearance, existing camera profile settings, creator tools, updater, cleanup and in-app changelog. Old tracking cache keys invalidated.

Local reference tests used the original 2580 x 1080 top-down gameplay recording. Health fitting isolated a 414 x 16 pixel strip without mana; detected a critical event from 11.42 to 13.17 s, including the original 162 / 1087 HP reading in a deliberately offset preview. The scoreboard heuristic detected the visible panel between 18.70 and 19.50 s. The lower kill banner was detected and extracted. Older ultrawide health fitting, synthetic health events and slow-motion previews also passed. A real four-second segment with slow motion exported to five seconds of H.264 1080 x 1920 60 FPS video with audio. All six workspace tabs, simulated upgrade from 1.4.9.1 and exact rollback with user-file preservation passed.

On 24 identical 1920 x 804 CPU frames, enemy scanning took 1.595 s before and 0.537 s after, with identical outputs on that sample. One local 35-step loaded-timeline resize test took 4.009 s before and 2.197 s after. These are isolated local measurements, not guaranteed Windows or overall CUDA speedups.

Scoreboard recognition and health fitting remain heuristic and layout-dependent. Wider health fitting may underestimate full width if no sufficiently filled bar is visible. No exact HP OCR, fresh SAM/CUDA verification, complete end-to-end tracking improvement or native Windows responsiveness is claimed. Repeated SAM initialization optimization is still outstanding.

Update normally through WEHAT Studio and reanalyze old clips.
