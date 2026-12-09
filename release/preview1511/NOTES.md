Experimental preview, not stable.

Highlights
- Automatic camera on ultrawide and low-health footage: when the health-bar camera loses the player, Studio follows the player's own health bar by its outline and colour, ignoring other players' bars and the HUD, and holds position through short gaps. The 70% tracking threshold still applies.
- Brainrot edits add a hit on the biggest action peaks when fewer than three moments are confirmed, up to four sound effects per Short, each a different file.
- Creator Shorts are loudness-normalized by default.
- Choose the director model in Creator AI setup: Qwen3-VL 2B (current), Qwen3-VL 4B, or Qwen3.5 4B. Each is downloaded from a pinned version; Qwen3.5 installs in its own runtime and your current one is not changed. Installed models switch instantly.

Fixes
- With loudness normalization on, audio could drop out briefly when a Short was played from a point other than the start. Audio frames and timestamps are now regular.
- Random words from in-game voice lines no longer appear as captions on gameplay highlights.
