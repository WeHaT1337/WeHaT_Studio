Experimental preview, not stable. Development build for the AI Editor Overhaul.

- Fix: story review now runs on real recordings. Preview 7 asked the frame sampler for a frame count it refused, so every real candidate was rejected.
- The Creator media folder is indexed by meaning, emotion, intensity and context, using your catalog tags, file names and measured audio and visual properties. Animated, transparent and green-screen media are detected. Recently used media is avoided. Suggested tags are written to catalog.suggested.json for you to review. Optional local CLAP audio similarity.
- New editing devices: freeze frame, comedic silence, music change, stepped slow-motion ramp, chroma-keyed animated overlays and full-screen cutaways. Each style allows its own set of devices; Brainrot, Competitive and Cinematic stay distinct.
- Shorts aim for 6–25 seconds. Still footage at the start and end is trimmed. When the player is eliminated, the clip ends shortly after and the camera stays on the player.
- Finished Creator renders are reviewed for a duplicated HUD panel, overlays over the action, sudden camera jumps, effect timing and repetition, loudness and dead air. One automatic revision is attempted; otherwise the render is held for your review.
