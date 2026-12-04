# WEHAT Studio 1.4.0 development

The current stable release is v1.3.3. This directory is a development foundation, not a published update.

## Implemented prototype
- Local OpenCV multiscale template matching, motion prediction, cautious reacquisition, confidence checks and correction anchors.
- Automatic visual suggestion (heuristic, not character recognition).
- Optional trusted local ONNX detector using raw YOLO-style `[1, 4+classes, N]` output and RGB float `[1,3,640,640]` input. A compatible trained model must be supplied separately; none is bundled.
- Optional ONNX Runtime CUDA provider and OpenCV CUDA template-matching backend when available; CPU fallback. A provider being present does not establish that every operation runs on GPU.
- Ten-frame-per-second analysis, crop containment, dead-zone smoothing, keyframe reduction, silent preview and bounded cache.
- Opt-in batch tracking with a remembered local model. Uncertain paths fail safely rather than export an unreviewed crop.
- Compatible camera segments are merged only in the renderer, leaving existing timeline/edit semantics intact.
- Isolated development settings directory and disabled production update checks. The existing basic tracker remains available.

## Build and verification
The development verification workflow builds from the exact published v1.3.3 package. It runs Windows interface and tracking tests and Linux real FFmpeg tests. It installs OpenCV, NumPy and ONNX only in the test environment. ONNX is used to construct a deterministic test detector; an actual model is not trained by that fixture.

To assemble locally, supply the official v1.3.3 ZIP and its checksum sidecar:
```
python development/v1.4.0/assemble.py path/to/WEHAT_Studio_v1.3.3.zip path/to/isolated-devbuild
```
Advanced tracking requires OpenCV and NumPy in the Python environment. CUDA inference is optional and requires a compatible ONNX Runtime GPU installation, driver/runtime libraries and suitable model. Never automatically download or execute arbitrary model files.

## Verification status
Initial Windows and Linux automated checks passed (workflow run 47401991953), including actual local deterministic ONNX inference, correction anchors, cache, failure guards, batch configuration, UI, and a real 1080x1920 60fps FFmpeg export of a 20-segment path consolidated to one decoder. These are controlled synthetic fixtures, not a benchmark of accuracy on real games.

A separate local gameplay check exposed severe loss of subject identity during changes of pose, overlapping characters and camera movement. Uncertain paths were blocked as designed. This is a release blocker, not a reason to lower the confidence guard. No real gameplay files are included in this repository or development workflow.

## Before publishing 1.4.0
1. Select and verify a suitably licensed, locally usable recognition/re-identification model for game footage, and provide transparent model setup.
2. Validate target identity and crop coverage against representative Roblox and League of Legends scenes, including occlusion, rapid rotation, camera cuts and respawn.
3. Improve robust reacquisition and manual correction UX, without silently switching identity.
4. Test actual GPU inference and all NVENC export choices on supported NVIDIA hardware, plus CPU fallback.
5. Verify batch tracking, persistence, performance, existing project compatibility and updater rollback before creating a stable release.
