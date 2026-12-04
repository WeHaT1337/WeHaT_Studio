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

## SAM 2.1 development milestone

The optional SAM backend now supports the official SAM 2.1 tiny and small checkpoints and uses a local video predictor. Inference is offline: no downloads or installation occur when a clip is analyzed. The first actual pretrained tiny checkpoint CPU smoke test passed on six synthetic moving-object frames (workflow run 47403934142), with no flagged frames. This is not a Roblox/LoL accuracy benchmark.

New modes:
- SAM 2.1 (box): select the target manually on the first frame; the model propagates masks using video memory.
- SAM 2.1 + detector: a compatible user-supplied ONNX detector selects the initial target, then SAM propagates the mask. Optional batch use is explicitly enabled and requires remembered model preferences. No trained game-specific detector is bundled.
- The previous template modes and basic tracker remain available.

SAM inference is divided into bounded windows (48 samples plus one exact overlap frame), with CPU state offload, verified-mask handoff, correction prompts, conservative scene-change/appearance/geometry guards and cancellation checks between model operations. Guards are not trained re-identification and are not calibrated probabilities. A missing mask or flagged identity change must be reviewed. Confidence gating does not prove a path is correct.

The official runtime source used in CPU verification is https://github.com/facebookresearch/sam2/commit/2b90b9f5ceec907a1c18123530e92e794ad901a4. Official checkpoint source: https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_tiny.pt . Code/checkpoint licensing is Apache 2.0; retain the upstream license and notices when redistributing. See https://github.com/facebookresearch/sam2/blob/main/INSTALL.md and https://pytorch.org/get-started/locally/ for platform setup. CPU test environment: Python 3.12, PyTorch 2.7.1 CPU, torchvision 0.22.1, optional SAM CUDA extension disabled. CUDA and native Windows SAM execution remain unverified. A separate development environment is required; do not install this over the stable editor.

`benchmark140.py` measures identity box IoU, crop coverage, unflagged identity errors and hidden-target warnings against manually annotated frames at 10 fps. Use locally with the source, trim range, ROI and label JSON. Reports stay on disk; user gameplay is not uploaded to CI. A genuine game-specific recognition/re-identification model and a real gameplay benchmark remain release gates. v1.3.3 stays stable.
