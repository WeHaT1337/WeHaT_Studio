# WEHAT Studio — third-party notices

Release reviewed: v1.4.0 (December 5, 2026).

WEHAT Studio is proprietary freeware under the separate `LICENSE` file. That license applies only to material the maintainer has the right to license. All third-party components remain subject to their own terms, and all respective copyright and trademark rights remain with their holders.

## Distribution scope

The v1.4.0 release ZIP contains WEHAT Studio application source, documentation, a project icon and 11 WAV sound effects. It contains no Python runtime, FFmpeg or FFprobe executables, PyTorch or OpenCV binaries, NVIDIA runtime binaries, SAM 2 source archive or model checkpoints. Users obtain dependencies separately, including via the optional AI Engine setup, which downloads from upstream sources on request. The licenses and notices included with those installations remain applicable; do not remove them.

## Runtime and optional dependencies

| Component | Role / release configuration | Upstream license information |
| --- | --- | --- |
| Python and Tcl/Tk | Python 3.10–3.12 for AI setup; 3.12 recommended; Tk GUI | [PSF and incorporated software licenses](https://docs.python.org/3.12/license.html); [Tcl/Tk license](https://www.tcl.tk/software/tcltk/license.html) |
| FFmpeg / FFprobe | External command-line processes for media inspection, preview and encoding | [LGPL 2.1 or later, or GPL 2 or later depending on build and enabled components](https://ffmpeg.org/legal.html). Check the actual binary and its build options. |
| NumPy | Image and numerical processing; installer requests `numpy<3` | [BSD 3-Clause](https://numpy.org/doc/stable/license.html), plus any bundled dependency notices |
| OpenCV | Computer vision and motion analysis | [Apache 2.0 for OpenCV 4.5+](https://github.com/opencv/opencv/blob/4.x/LICENSE) |
| opencv-python | Python wheel; installer requests `opencv-python<5` | [MIT for packaging code](https://github.com/opencv/opencv-python/blob/4.x/LICENSE.txt); [third-party notices](https://github.com/opencv/opencv-python/blob/4.x/LICENSE-3RD-PARTY.txt), including LGPL FFmpeg libraries in upstream wheels |
| PyTorch | Optional SAM runtime; installer pins `torch==2.7.1` | [Version-specific license](https://github.com/pytorch/pytorch/blob/v2.7.1/LICENSE); [upstream BSD-style license and included notices](https://github.com/pytorch/pytorch/blob/main/LICENSE) |
| torchvision | Optional SAM runtime; installer pins `torchvision==0.22.1` | [Version-specific license](https://github.com/pytorch/vision/blob/v0.22.1/LICENSE); [upstream BSD 3-Clause](https://github.com/pytorch/vision/blob/main/LICENSE). Separate pretrained model terms may differ. |
| Meta Segment Anything Model 2 (SAM 2.1) | Optional local inference; pinned commit `2b90b9f5ceec907a1c18123530e92e794ad901a4`; Tiny and Small official checkpoints | [Pinned source license](https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/LICENSE); [upstream project](https://github.com/facebookresearch/sam2) identifies Apache 2.0 for model checkpoints and main code, with separate terms for certain components. [Connected-components code notice](https://github.com/facebookresearch/sam2/blob/main/LICENSE_cctorch). |
| ONNX Runtime | Optional detector integration; no detector model is bundled | [MIT](https://github.com/microsoft/onnxruntime/blob/main/LICENSE); [third-party notices](https://github.com/microsoft/onnxruntime/blob/main/ThirdPartyNotices.txt). Independently obtained detector models may have separate terms. |
| NVIDIA CUDA and hardware encoding | Optional GPU runtime; PyTorch CUDA 12.8 wheel channel (`cu128`); NVENC uses the available FFmpeg build and driver | [NVIDIA CUDA terms](https://docs.nvidia.com/cuda/eula/index.html); consult the actual driver, runtime, wheel and relevant NVIDIA component terms. |
| pip, setuptools, wheel and transitive dependencies | Python environment and installation tools; versions resolved at setup | [pip](https://github.com/pypa/pip/blob/main/LICENSE.txt), [setuptools](https://github.com/pypa/setuptools/blob/main/LICENSE), [wheel](https://github.com/pypa/wheel/blob/main/LICENSE.txt); consult the installed versions and accompanying notices. |

SAM checkpoints are obtained from Meta's official download host: https://dl.fbaipublicfiles.com/segment_anything_2/092824/ . The installer checks their SHA-256 digests. The upstream SAM project also lists separate licenses for demo fonts and other materials; these are not bundled in the WEHAT Studio release.

## Independent software and game content

WEHAT Studio is independently developed. References to League of Legends, Riot Games, Roblox, Minecraft, Mojang, Microsoft, Meta, NVIDIA and other products identify compatibility or dependencies and do not imply sponsorship or endorsement. All names and marks belong to their respective owners. Users must have the necessary rights to game footage, music, artwork and other imported media. Codec patent or other rights may apply depending on jurisdiction and use; open-source software licenses are not a blanket patent clearance for video production.

## Scope and future releases

This inventory reflects the application archive and its installer, not a fully resolved Windows dependency tree. Upstream project license descriptions were reviewed, but the exact SAM commit and pinned PyTorch/torchvision license pages could not be retrieved during this review. Their exact terms must be confirmed before redistributing any of those artifacts. Installed dependency versions and their transitive notices should be recorded from a clean CPU and CUDA installation; upstream licensing can differ between packages and versions. Do not bundle third-party binaries, checkpoints or other assets in future releases until their specific distribution obligations are satisfied. The project icon and built-in WAV files must be confirmed as original or otherwise cleared by the maintainer.
