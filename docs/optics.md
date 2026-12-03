# Optical model

This document describes the lens used by Ambxst Liquid Glass. Installation and
material controls are covered in the [README](../README.md).

## Source references

The optical model was studied in Telegram Android at revision
`378037ad3c81fe838d8e16fbf3af0b4b58e9f0df`:

- [liquid_glass_shader.agsl](https://github.com/DrKLO/Telegram/blob/378037ad3c81fe838d8e16fbf3af0b4b58e9f0df/TMessagesProj/src/main/res/raw/liquid_glass_shader.agsl)
- [LiquidGlassEffect.java](https://github.com/DrKLO/Telegram/blob/378037ad3c81fe838d8e16fbf3af0b4b58e9f0df/TMessagesProj/src/main/java/org/telegram/ui/Components/blur3/LiquidGlassEffect.java)
- [GlassRim.java](https://github.com/DrKLO/Telegram/blob/378037ad3c81fe838d8e16fbf3af0b4b58e9f0df/TMessagesProj/src/main/java/org/telegram/ui/Components/blur3/drawable/GlassRim.java)
- [GlassRimRenderer.java](https://github.com/DrKLO/Telegram/blob/378037ad3c81fe838d8e16fbf3af0b4b58e9f0df/TMessagesProj/src/main/java/org/telegram/ui/Components/blur3/drawable/GlassRimRenderer.java)

The compositor plugin is based on HyprGlass at revision
[`56714382e7ee6a46826bc8586f6d68b662c60c8a`](https://github.com/hyprnux/hyprglass/tree/56714382e7ee6a46826bc8586f6d68b662c60c8a).
Comparisons below refer to these specific implementations.

## Edge shape

Stock HyprGlass uses an elliptical edge. Its height reaches zero at the
silhouette, leaving no optical depth for the ray there. Displacement peaks
slightly inside the rim, and a `tanh` limit bounds it to roughly the rim width.
Increasing edge height changes the slope without removing that zero-depth edge.

The studied Telegram shader uses a circular profile over a flat optical base.
The base preserves ray depth at the silhouette, allowing stronger displacement
near the outer boundary for the same visible rim width.

## Refraction

Let `d` be the inward distance from the contour and `w` the rim width.
For `0 ≤ d < w`, the two-dimensional cross-section is:

```text
u = 1 - d / w
rise = sqrt(1 - u²)
normal = (-u, rise)
ray = refract((0, -1), normal, 1 / 1.5)
depth = w × (8 + rise)
offset = strength × depth × ray.x / (-ray.y)
```

Displacement follows the inward contour normal. It becomes zero when `d ≥ w`,
leaving a flat center. The shader guards divisions and square roots at boundary
values. The elliptical profile's `tanh` displacement limit is not applied in
this mode, and center lens distortion is disabled.

The formula is implemented in GLSL inside HyprGlass. Android's AGSL runtime and
Telegram source files are not bundled. Background color, blur preparation,
compositing order and masks still depend on HyprGlass and Ambxst.

## Wayland surface geometry

For rectangular surfaces, the rim width is limited to one fifth of the smaller
dimension. Sampling is clamped inside the rectangle with a half-pixel inset.

An Ambxst surface can cover the screen while only a few separate capsules are
visible. In `contour` mode, the shader therefore traverses the distance field
along the ray, reducing its step near the opposing boundary. The traversal is
bounded to 32 steps. Red, green and blue samples share the same check for the
available distance.

This accounts for the current capsule and reduces sampling across a gap into
its neighbor. HyprGlass's distance field is smoothed and may be downsampled, so
it is an approximation of the visible contour rather than an exact distance
field for every QML item. Small details can differ from Telegram's geometry.

Cards inside a shared menu surface remain part of one composited image. Giving
each card an independent refraction lens would require its own geometry and
background data.

## Material and foreground

HyprGlass captures and blurs the background. The lens changes where that
background is sampled; the client's original text and icons are composited over
it, without being refracted.

Qt draws the translucent material base. A separate QML shader adds a thin
directional rim, with a weaker highlight on nested cards. The rim does not fill
the center. `Qt.resolvedUrl` resolves the `.qsb` file; if it cannot be loaded,
the base and foreground remain visible.

## Plugin integration

`plugin:hyprglass:telegram_lens` is disabled by default in the standalone plugin.
The Ambxst mod enables it through `hg.config` after checking the
`hg.telegram_api_version` capability. The shader uses a separate compile-time
variant; disabling the setting selects the stock profile.

The plugin entry is named `hyprglass-telegram`, while its Lua namespace and IPC
commands remain `hyprglass`. Both plugin variants must not be enabled together.

Install through the root `install.sh`. The installer builds the included source
through hyprpm and checks that the plugin loads with matching Hyprland headers
and ABI. Compatibility checks remain enabled.
