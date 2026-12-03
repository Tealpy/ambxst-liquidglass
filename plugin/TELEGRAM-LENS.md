# Local Telegram-profile lens extension

Base: Hyprnux/HyprGlass commit `56714382e7ee6a46826bc8586f6d68b662c60c8a` (1.2.0).
Target: Hyprland 0.57.2, `11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947`.

The included HyprGlass code remains under its original BSD-3-Clause license.
The lens extension is also provided under BSD-3-Clause. Original copyright
and author notices are preserved. This is a local modified build, not an
official HyprGlass or Telegram release.

The optical model was studied in Telegram Android:

https://github.com/DrKLO/Telegram/blob/378037ad3c81fe838d8e16fbf3af0b4b58e9f0df/TMessagesProj/src/main/res/raw/liquid_glass_shader.agsl

The circular normal, Snell refraction, and flat optical base eight rim widths
deep are expressed independently in GLSL. Telegram Android source files and
Android rendering infrastructure are not included. The Ambxst wrapper and
installer are separately covered by the license in `../mod/LICENSE`.

Changes from the pinned HyprGlass source:

- A `telegram_lens` global boolean, default false, and Lua API capability marker.
- A shader variant with circular edge refraction above a flat optical base.
- Shape-coordinate sample clamping; bounded contour-field traversal for
  multiple independent capsules inside one layer surface.
- A flat center, including when a legacy `lens_distortion` value is present.
- A textual status line identifying the selected lens model.
- Plugin identity `hyprglass-telegram` so hyprpm can retain the original plugin
  disabled. The `hyprglass` Lua namespace and IPC commands are unchanged.
- Duplicate-instance guard recognizes both plugin names.
- A local hyprpm manifest without upstream commit pins, with a fixed build
  version. Restoring upstream pins would discard these changes during build.

The existing capture, damage tracking, blur, ABI checks, unload handling, and
protocol helper remain in place. There is no NVIDIA-specific optimization.

Install through the parent package's `install.sh`, which builds this extension
through hyprpm with the matching Hyprland headers. A separately configured
HyprGlass installation needs to be handled before a fresh install; see the
parent project's [troubleshooting guide](../docs/troubleshooting.md).
Do not enable both plugin entries together or bypass ABI checks.
