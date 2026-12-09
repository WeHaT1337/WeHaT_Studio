**⚠️ Experimental preview, not stable.** It may contain bugs or unfinished features. Stay on stable if you need a dependable release. You can switch back at any time with **Settings → Updates → Return to stable**.

Preview 9 continues the AI Editor Overhaul 2.0 for the Creator workspace.

- **Brainrot and Funny always edit the short replay you pick.** Wins, multi-kills and outplays count as joke material (ironic hype, aura), not only fails. If the vision model still declines, a rule-based edit is built from the confirmed moments, or from the busiest moments when none are confirmed. Competitive, Cinematic and Clean still reject ordinary replays.
- **One sound per beat:** each confirmed beat in a Brainrot edit (for example every elimination of a streak) gets its own sound effect, never the same file twice in one clip.
- **Your GIFs and videos appear beside the action** in Brainrot even without transparency or a green screen.
- **Whole streaks stay in the cut:** confirmed beats that follow within a few seconds are kept.
- **Fix:** when the model accepted a moment but pointed at the wrong frame, the whole clip was rejected ("Payoff frame does not corroborate the event"). Timing now snaps to the confirmed moment.
- **Fix:** short top-down replays could be misclassified by the model and skip the scoreboard checks. A detected top-down scoreboard now decides the route.
- The render review rebalances each sound effect individually against the game audio.

Windows and Linux checks covered startup, unit tests, synthetic renders, upgrade from Preview 8, rollback and return to stable. Editing quality across many raw recordings and NVIDIA performance are still being evaluated. Automatic camera tracking can fall back to a full-frame layout on ultrawide recordings or at very low health.

To install, open **Settings → Updates → Check for updates** and confirm the prerelease prompt.
