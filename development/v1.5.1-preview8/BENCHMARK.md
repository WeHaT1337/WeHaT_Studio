# Preview 8 development benchmark

Package: `WEHAT_Studio_v1.5.1-preview.8.zip`, built by `release/preview158/build.py` from the published Preview 7 asset (SHA256 `2e5bce10a3b607535b3eb59c19e6dc2dc2b68cd5d460ac093267b67cb7d9b3f1`). The build is byte-reproducible; CI and a separate local build produced the same SHA256. The Preview 6 artifact (run 48040211855, SHA256 `c39dcd44…857554`) rebuilds into a Preview 7 that is byte-identical to the published asset.

## Finding carried over from Preview 7

`editor157.story_frames` asked `semantic150.sample_frames` for 3 bookend frames; the sampler only accepted 4/6/8/12 and raised. Every real story review therefore failed with "Story review unavailable: Invalid sampling range". The Preview 7 tests and synthetic render used a fake sampler and missed it. Preview 8 accepts the count and adds a contract test that runs the director with the real sampler.

## Measured in this environment (synthetic media only)

These prove that code paths and checks react to rendered output. They do not measure editing taste, model accuracy or real-footage tracking.

- Unit tests: all historical development tests that apply to this line, plus 16 Preview 8 tests (semantic retrieval, device gating by style, pacing, death hold, real-sampler contract, reviewer geometry and revision). Linux and Windows CI.
- `benchmark_render158.py`, Linux and Windows CI: an ordinary replay yields zero Shorts. A freeze adds exactly its length, holds the frame, cuts game audio and plays the sting. Comedic silence mutes the beds and keeps the effect. Music change switches tracks at the payoff. A green-screen overlay is keyed (no green left; animated content changes between frames). An opaque meme becomes a full-screen cutaway. A competitive speed ramp keeps audio and video aligned. The reviewer detects a duplicated HUD panel (match 0.81, versus 0.66 when the HUD is outside the crop), removes it on revision, flags an over-loud effect and rebalances it, rejects still footage as downtime, and the batch path completes with review and asset history.
- `benchmark_audio158.py --synthetic`: harness self-test only.

## Not measured here

No raw recordings, GPU, local vision model or asset library were available. Real-footage selection quality, tracking on real fights, the reviewer's thresholds on real HUDs and mixes, director model comparisons and known-sound recognition all still need runs on the target machine.

## Runs on the target machine

Extract the Preview 8 ZIP to its own folder (do not overwrite the installed Preview 7). Put that folder first on `PYTHONPATH`.

1. Real gameplay (gate 2/3). Label outcomes before looking at edits. Include outplay, multi_kill, failed_ability, death, close_escape, funny, boring (must yield zero), long_multi. Run once with Preview 7 and once with Preview 8 for comparison:

       python development/v1.5.1-preview8/benchmark_gameplay158.py cases.json out-p8 --media-folder D:\path\to\media

   Review `summary.md` and every `case-XX/NN-sheet.png`, watch each render with sound, and fill the judgment columns.
2. Director models (default stays 2B unless results justify a change):

       python development/v1.5.1-preview8/benchmark_director.py cases.json out-director --model 2B=PATH_2B --model 4B=PATH_4B --model 4B-nf4=PATH_4B:4bit --tracking

3. Known-sound recognition (stays opt-in unless `meets_default_on_bar` is true for a method with at least 40 insertions):

       python development/v1.5.1-preview8/benchmark_audio158.py --targets FAAAH-variants\ --negatives other-memes\ --backings raw1.mp4 raw2.mp4 --out audio.json

Keep recordings, media libraries, reports with private paths and rendered comparisons out of Git.
