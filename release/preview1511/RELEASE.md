> **Experimental preview — not a stable release.** Expect rough edges. You can return to the stable version at any time from **Settings → Updates → Return to stable**.

## Highlights

**Automatic camera on ultrawide and low-health footage.** When the player is hard to keep in frame, Studio now follows the player's own health bar by its outline and colour, ignoring other players' bars and the HUD, and holds position through short gaps. No manual tracking needed. The 70% tracking confidence threshold still applies; below it, Studio keeps the full frame rather than guess.

**Choose your director model.** Creator AI setup now offers three local models that fit a 12 GB graphics card:

| Model | Best for | Approx. weights |
|---|---|---|
| Qwen3-VL 2B | Fastest, lowest memory (previous default) | 4.3 GB |
| Qwen3-VL 4B | Better judgement on the same runtime | 8.9 GB |
| Qwen3.5 4B | Strongest video understanding | 9 GB |

Each model is downloaded from a pinned version and loaded without remote code. Qwen3.5 installs in its own runtime, so your existing setup is not changed. Installed models switch instantly.

**More punch in Brainrot.** When fewer than three moments are confirmed, Brainrot adds hits on the biggest action peaks, up to four sound effects per Short, each a different file.

**Consistent loudness.** Creator Shorts are loudness-normalized by default, including exports from the editor.

## Fixes

- Random words transcribed from in-game voice lines no longer appear as captions on gameplay highlights.
- Audio no longer drops out briefly when a normalized Short is played from a point other than the start.

## Known issues

- If the player stays off screen or hidden for several seconds, the camera falls back to the full frame for that Short.
- Qwen3.5 4B requires Python 3.11 or 3.12 and about 20 GB of free disk space for its runtime.

## Install

Open **Settings → Updates → Check for updates** and confirm the pre-release prompt. Projects and settings are preserved. To change models, open the Creator and choose **Set up AI (NVIDIA)**.
