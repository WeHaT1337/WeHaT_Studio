Experimental preview, not stable.

- Brainrot and Funny always edit the short replay you pick. Wins, multi-kills and outplays are treated as joke material (ironic hype, aura), not only fails. If the vision model still declines, a rule-based edit is made from the confirmed moments, or from the busiest moments when none are confirmed. Competitive, Cinematic and Clean keep rejecting ordinary replays.
- Each confirmed beat in a Brainrot edit (for example every kill of a streak) gets its own sound effect, never the same file twice in one clip, and the whole streak stays in the cut.
- Your animated GIFs and videos can now appear beside the action in Brainrot even without transparency or a green screen. They are placed away from the player when the camera is tracked.
- The render review rebalances each sound effect individually against the game audio.
- Fix: when the vision model accepted a moment but pointed at the wrong frame, the whole clip was rejected ("Payoff frame does not corroborate the event"). The timing now snaps to the confirmed moment instead.
- A streak is no longer cut mid-way: confirmed beats that follow within a few seconds stay in the Short.
- Fix: short top-down replays could be misclassified by the vision model and skip the scoreboard and multi-kill checks, so real multi-kills were rejected. A detected top-down scoreboard now decides the route.
