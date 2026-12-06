## AI & HUD Refinement

- Exclude likely stationary MOBA HUD regions from health-bar cues, automatic recovery and normal SAM mask acceptance. Uncertain identities remain flagged; previous tracking cache keys invalidated.
- Experimental resource-less enemy health-bar recognition with dark frame and level-badge evidence.
- Fit the critical health strip using multiple original frames near the selected source region; omit unverifiable layouts rather than cropping through mana.
- Hold through brief missing health reads, reduce default overlay width and suppress partial natural HUD duplicates.
- Fix overlapping Max HP field in Advanced.
- Debounce complete timeline redraws until 280 ms after a resize event.
- Preserve Studio+ workspace, creator tools, cleanup, updater compatibility and in-app changelog.

Local tests passed for synthetic right-side HUD rejection, no-mana enemy detection, retained cues on a reference gameplay frame, shifted health-bar fitting and event gating, slow-motion previews and a 1080 x 1920 60 FPS export with audio. Multiple-frame fitting isolated the green strip on an older horizontal reference clip. Simulated installation from 1.4.9 and exact rollback preserved unmanaged files. The loaded timeline resize test reduced complete redraws from 30 to 2 across 35 operations; total measured resize processing time did not improve (5.58 s versus 6.66 s in separate local runs).

The exact horizontal failed top-down gameplay recording was not available. Fresh SAM/CUDA inference, native Windows performance and actual low-health gameplay still require verification. The conservative HUD exclusions may reject subjects behind HUD regions. Health fitting requires corroborating green and resource bars; exact HP OCR is not implemented. No end-to-end SAM speedup is claimed.

Update normally through WEHAT Studio and reanalyze old clips to use the new tracking safeguards.
