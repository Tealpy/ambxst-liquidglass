# Troubleshooting

Start with the [compatibility table](../README.md#compatibility) and keep the
installation directory available for diagnostics and rollback.

## Unsupported version

The installer requires the exact Ambxst and Hyprland revisions listed in the
README. Other revisions need source adaptation; bypassing the check does not
make the plugin compatible.

After a system update, the installed compositor and the running session can
have different versions or library ABIs. Finish your work and start a new
Hyprland session before checking again:

```bash
ambxst --version
hyprctl version
```

## Outdated headers or plugin not loaded

HyprGlass depends on the Hyprland ABI and its libraries. To refresh headers and
reload the configured plugins:

```bash
hyprpm update
hyprpm reload
hyprctl reload
hyprctl hyprglass status
```

For an interrupted fresh installation, first run `python3 manage.py rollback`
from its directory. Once the underlying problem is resolved, retry
`bash install.sh`. Keep HyprGlass's compatibility checks enabled.

## HyprGlass is already installed

The fresh installer expects no existing stock or Telegram-profile HyprGlass
installation. It does not automatically replace a separately configured plugin.
Save that configuration and resolve the existing installation before proceeding.
The installer detects supported existing installations of this mod and uses its
update path instead.

## Glass disappears after changing the theme

The effect belongs to the personal **Liquid Glass Telegram** preset. Select it
to enable the material. If you renamed it, select the new name.

`layers: off` in HyprGlass status is normal for ordinary presets. Optical
settings remain available under **Ambxst → Mods → Liquid Glass**.

## A configuration file was edited manually

The error identifies the changed file or backup path. Compare the files and
preserve your intended changes before retrying recovery.

For a fresh installation, rollback can remove its unchanged include block while
keeping unrelated additions to the main configuration. Changes to the owned
block or generated glass configuration require manual reconciliation.

## Nonstandard Hyprland configuration

The installer supports a regular
`$XDG_CONFIG_HOME/hypr/hyprland.lua` file, defaulting to
`~/.config/hypr/hyprland.lua`.

Legacy `hyprland.conf`, symlinks, generated configuration and custom `--config`
paths need separate integration. The installer does not convert those setups.

## Reporting a problem

Include the relevant error and the output of:

```bash
ambxst --version
hyprctl version
hyprctl configerrors
hyprctl hyprglass status
ambxst mods diagnostics
```

State which installation step or interface action triggered the problem. Review
logs for personal information before sharing them.
