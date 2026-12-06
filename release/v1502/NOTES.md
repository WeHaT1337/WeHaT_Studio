## Rounded Studio+ rendering

- Restore rounded buttons, entry fields, notebook tabs and toolbar controls.
- Pre-composite antialiased corners onto the Studio+ background before creating stretchable tiles. This avoids repeating alpha blending during window resizing.
- Retain the 1.5.0.1 deferred layout, preview and progress-queue optimizations.
- Keep the original colour palette, switches, slider handles and existing creator AI setup.

Local Linux GUI prototype: median of three repeated 60-step resize runs was 7.294 ms, compared with 34.16 ms in the original 1.5.0 test and 5.87 ms for the flat-control prototype. These are event-processing times, not display FPS or measurements of a user's PC. Linux and native Windows comparative tests gate publication. Rounded rendering is restricted to Studio+ surfaces with its known background colour.

Finish ongoing model installation or exports before updating. Existing models and project files are preserved. No new AI features in this targeted appearance/performance update.
