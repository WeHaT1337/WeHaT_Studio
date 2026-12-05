# WEHAT Studio

**Play. Capture. Create.**

A free, local-first Windows editor for gameplay highlights and vertical videos. Works with recordings from Streamlabs and other recorders. Includes configurable camera keyframes, captions, speed effects, sound effects, previews, project files and H.264 export with NVIDIA hardware encoding and CPU fallback.

## Installation

Download the Windows ZIP from [Releases](https://github.com/WeHaT1337/WeHaT_Studio/releases) once a release is published. Extract it to a writable folder and open `START_STUDIO.pyw`. Python 3 with Tk and FFmpeg/FFprobe are required. No account or API key is needed to edit.

## Updates

The editor checks this repository's latest stable release on startup (optional) or in Settings. It downloads only with confirmation. Release packages include SHA-256 checksums and a manifest of managed files. Save editing projects before restarting. Settings and media remain local.

## Release checklist

- Use a stable tag `vX.Y.Z` matching the app version and package manifest.
- Attach `WEHAT_Studio_vX.Y.Z.zip` and `WEHAT_Studio_vX.Y.Z.zip.sha256` to the release. Both are required by the updater.
- Include release notes and test a local upgrade before publishing.
- Do not upload personal clips, projects, credentials, local settings, or third-party assets without permission.

The first release is being prepared; this README is not a claim that a release has already been published.

License

WEHAT Studio is proprietary freeware: free for personal and commercial use, including creating and monetizing videos. The application itself is not open-source software.

Redistribution, resale and distribution of modified versions require permission except as allowed by applicable law or separate licenses.

See the WEHAT Studio License and Third-Party Notices.

External libraries, runtimes and model checkpoints are governed by their own terms.
