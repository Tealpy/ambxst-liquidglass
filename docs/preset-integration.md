# Personal preset integration

The material is enabled by preset metadata. Users switch it through Ambxst's
normal preset selector; optical settings remain in the mod's settings page.

## State source

The personal preset's `info.json` contains the boolean `"liquidGlass": true`.
`PresetsService` reads it with the other metadata. `liquidGlassActive` is true
only when the selected preset exists, is personal and contains boolean `true`.
A string such as `"true"`, an official preset or an empty selection does not
activate the effect. Preset names are never interpolated into Lua commands.

The marker lives in the preset directory, so renaming the preset or updating its
configuration preserves it. Ordinary personal presets are created without the
marker. The integration also fixes references to `scanProcess` in the preset
service: it is a QML id, not a property on `root`.

## Switching behavior

`LiquidGlass.active` follows `PresetsService.liquidGlassActive`. Reactive QML
bindings update materials, colors, selection radii, shadows and opacity.
Disabling the material passes `backgroundOpacity: -1` to restore the selected
theme's own opacity and reactivate the native `StyledRect` gradient shaders.

In glass mode, the main dashboard uses a separate Wayland surface so the
compositor can sample the bar below it. For ordinary themes, the same
`NotchContent` object returns to the original `UnifiedShellPanel` hierarchy.
Content state is retained. Panel registration, keyboard focus, `FocusGrab` and
input masks change together; the hidden glass surface must not intercept input.

HyprGlass configuration is applied after a 120 ms debounce and reapplied after
`configreloaded`. For an ordinary preset, the mod sends
`hg.config({layers={enabled=false}})`. In the bundled plugin, that flag disables
layer and layer-popup processing. Namespace rules remain registered and the
plugin stays loaded. Selecting the glass preset reapplies its optical settings
and enables layer processing.

`hyprland/ambxst-glass.lua` starts with `layers.enabled=false`. QML activates the
effect only after reading the selected preset and saved mod settings. Startup
uses a bounded retry mechanism for a plugin that is not ready yet.

## Installation and recovery

The installer uses Ambxst's native mod installation and update transactions.
The included patch is cumulative against the supported clean Ambxst revision;
it is not applied on top of an already patched source tree.

A new personal preset snapshots the ten allowed appearance configuration files,
matching Ambxst's own editor. `theme.json` is required; absent optional files are
skipped. Existing preset directories are never overwritten. The installer checks
that the user did not change the active preset while the snapshot was prepared.

When updating an already supported installation, the installer preserves the
existing preset binding when present. A new preset is created only when needed.

Recovery checkpoints record the relevant configuration, selection, mod state
and content hashes. Selection is restored only if it still matches the
installer's selected value. The personal preset directory is retained after
rollback. See the [rollback instructions](../README.md#rollback) for the public
command and the distinction between a fresh installation and an update.

## Scope

- Optical values are shared mod settings, not duplicated into each personal preset.
- Preset activation controls the Ambxst material and its compositor effect together.
- QML tests cover bindings, panel geometry, masks and focus using Quickshell stand-ins.
- Real compositor input, stacking and rendering still require a live Wayland session.
