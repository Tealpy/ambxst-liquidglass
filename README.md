<div align="center">

# Ambxst Liquid Glass

**Live blur, edge refraction and translucent materials for Ambxst.**

By **[Tealpy](https://github.com/Tealpy)**

[![Version](https://img.shields.io/badge/version-0.5.1-91baff?style=flat-square)](https://github.com/Tealpy/ambxst-liquidglass/releases/tag/v0.5.1)
[![Hyprland](https://img.shields.io/badge/Hyprland-0.57.2-00a6a6?style=flat-square)](#compatibility)
[![Ambxst](https://img.shields.io/badge/Ambxst-1.4.1-b8a2ff?style=flat-square)](#compatibility)
[![License](https://img.shields.io/badge/license-AGPL--3.0-555?style=flat-square)](LICENSE)

[**Download**](https://github.com/Tealpy/ambxst-liquidglass/releases/latest) · [**Install**](#installation) · [**Customize**](#customization) · [**Troubleshooting**](docs/troubleshooting.md)

![Ambxst panel and volume menu with the Liquid Glass material](docs/assets/desktop.webp)

*The glass material in a running Ambxst desktop.*

</div>

A glass theme for Ambxst, inspired by Telegram's liquid glass. The background
bends along rounded edges, soft blur keeps content readable, and a thin
directional highlight defines the surface. Text and icons stay sharp.

The effect belongs to a personal **Liquid Glass Telegram** preset. Select it
to enable glass; switch to another preset to restore that theme's appearance.

## Features

- **Edge refraction** — strong near the outer contour, with a smooth transition to a flat center.
- **Live background blur** — the bundled HyprGlass extension samples the compositor's background behind the panel.
- **A consistent material** — coordinated transparency, highlights and shadows across the bar, menus and cards.
- **Preset switching** — turn the effect on and off through Ambxst without restarting the shell. Renaming the personal preset preserves its binding.
- **Built-in settings** — adjust opacity, blur, lens width, refraction, lighting and background update rate from the Mods page.
- **Installation with rollback** — dependency setup, local plugin compilation, mod installation and a personal preset in one installer.

## Refraction in motion

[![Comparison of the stock HyprGlass lens and the Telegram-inspired lens](docs/assets/lens-comparison.png)](docs/assets/lens-comparison.mp4)

**[Watch the lens comparison →](docs/assets/lens-comparison.mp4)**

Stock HyprGlass's elliptical profile is on the left; this mod's Telegram-inspired
profile is on the right. The moving background reveals how the two shapes bend
the image near the edge. This is a rendered optical test scene.

## Compatibility

| Component | Supported configuration |
| --- | --- |
| Operating system | Arch Linux with pacman |
| Ambxst | **1.4.1**, revision `730f0f7bce1cc11740ac98ff3141f14bbc968fb2` |
| Hyprland | **0.57.2**, revision `11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947` |
| Hyprland configuration | A regular `~/.config/hypr/hyprland.lua` file; `XDG_CONFIG_HOME` is respected |
| Tested Quickshell / Qt | **0.3.2 / 6.12.0** |

Start from a working Ambxst session on Hyprland. The installer checks the supported
revisions and the running compositor's ABI before making changes. Other
compositors, distributions and revisions are not currently supported.

For a fresh installation, HyprGlass does not need to be installed separately:
its source is included and built locally for your system. If you already use
a separately configured HyprGlass installation, see
[the existing-plugin note](docs/troubleshooting.md#hyprglass-is-already-installed).

## Installation

Run this block in a terminal **inside your Hyprland session**:

```bash
sudo pacman -S --needed git &&
mkdir -p "$HOME/.local/share" &&
git clone --depth 1 --branch v0.5.1 \
  https://github.com/Tealpy/ambxst-liquidglass.git \
  "$HOME/.local/share/ambxst-liquidglass-0.5.1" &&
bash "$HOME/.local/share/ambxst-liquidglass-0.5.1/install.sh"
```

Run the installer as your desktop user. It requests administrator access for
missing packages and hyprpm operations. Confirm those prompts when they appear;
compilation can take a few minutes. Installer messages and mod settings are
currently in Russian.

The installer creates and selects the personal **Liquid Glass Telegram** preset,
then restarts Ambxst. The preset starts from your current appearance. Existing
personal presets are preserved; a number is added if the name is already taken.

### Install from a ZIP

Download `ambxst-liquidglass-0.5.1.zip` from
[Releases](https://github.com/Tealpy/ambxst-liquidglass/releases/latest), extract
it to a permanent directory, open a terminal in that directory and run:

```bash
bash install.sh
```

Keep the extracted or cloned directory: Ambxst uses it as the mod's local source.

## Customization

Open **Ambxst → Mods → Liquid Glass → Settings**.

| Setting | Controls |
| --- | --- |
| Panel, popup and bar opacity | How much background shows through each surface |
| Blur strength and passes | Background softness |
| Lens width | The width and optical depth of the refracting edge |
| Refraction strength | Background displacement near the contour |
| Highlight and light direction | The rim's brightness and lighting |
| Background update rate | How often moving background content is sampled |
| Telegram lens model | The Telegram-inspired profile or the stock HyprGlass profile |

Choose another Ambxst preset to disable the effect. Select your personal
**Liquid Glass Telegram** preset to turn it back on. Ambxst's built-in
**Liquid Glass** theme is a separate preset.

You can rename the personal preset and update it with Ambxst's normal controls.
Optical settings belong to the mod and survive theme changes.

## Rollback

From the installation directory:

```bash
python3 manage.py rollback
```

Or, for the path used by the main installation command:

```bash
python3 "$HOME/.local/share/ambxst-liquidglass-0.5.1/manage.py" rollback
```

A fresh-install rollback removes the mod and plugin added by the installer and
restores the configuration include. When replacing an existing supported mod
installation, rollback restores its saved state. Personal presets, backups and
system build dependencies are retained.

If a file was edited manually after installation, the installer checks ownership
and contents before restoring it. A conflict is reported with the backup path.

## Troubleshooting

Collect the current status with:

```bash
hyprctl configerrors
hyprctl hyprglass status
ambxst mods diagnostics
```

With the personal glass preset selected, HyprGlass should report `layers: on`.
With an ordinary preset, `layers: off` is expected.

For outdated headers, existing plugin installations and configuration conflicts,
see the [troubleshooting guide](docs/troubleshooting.md).

## How it works

The Ambxst mod draws the material and handles preset selection. The bundled
HyprGlass extension captures, blurs and refracts the background behind the
Wayland surface. Foreground text and icons are composited over that result.

Nested cards within one surface have their own highlight, but do not each have
an independent refraction lens. The result also depends on Ambxst's surface
geometry and HyprGlass's background capture, so it can differ from Telegram.

Developer references: [optical model](docs/optics.md) ·
[preset integration](docs/preset-integration.md) ·
[tests and validation](docs/validation.md).

## Credits and license

Created by **[Tealpy](https://github.com/Tealpy)** for
[Ambxst](https://github.com/Axenide/Ambxst), using
[HyprGlass](https://github.com/hyprnux/hyprglass) for compositor effects.

The mod is distributed under [AGPL-3.0](LICENSE). The bundled HyprGlass code and
lens extension retain their [BSD-3-Clause license](plugin/LICENSE).
See [NOTICE.md](NOTICE.md) for credits and source references.
