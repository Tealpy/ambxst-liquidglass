# Tests and validation

The automated checks exercise installation, recovery and QML behavior. They do
not replace testing the compiled plugin in a running Hyprland session.

## Installer tests

The suite contains 20 tests:

- **Nine fresh-install tests** use real temporary files, local Git source creation
  and TOML plugin state. They cover installation without an existing mod,
  rollback, repeated rollback, preservation of later configuration and preset
  changes, refusal to replace unrelated plugin/configuration files, and version
  and ABI checks. One test exercises six failure stages: headers, build, native
  mod installation, plugin load, Lua configuration and QML patch application.
- **Eleven update tests** cover supported existing installations, settings,
  preset snapshots, name conflicts, transaction failures and rollback. They also
  check that an existing preset binding is retained without creating a duplicate.

External CLI behavior is simulated. These tests do not invoke real pacman,
Hyprland or the GPU driver.

## Run the checks

From the repository root with Python 3.11+ and Git:

```bash
python3 -m unittest discover -s tests -p test_fresh_install.py -v
python3 -m unittest discover -s tests -p test_upgrade.py -v
bash -n install.sh
python3 scripts/package.py
```

GitHub Actions runs these checks. Release archives are reproducible and include
file checksums.

## QML and rendering

The material and preset integration have been checked on Qt 6.12 for preset
selection, saved settings, geometry, masks, focus and two-monitor bindings.
Native-style comparisons cover 180 combinations: nine themes and twenty
`StyledRect` variants. With glass disabled, those match the original Ambxst
appearance.

Qt Quick rendering through Mesa llvmpipe checks the base material and foreground,
including the missing-shader fallback. Additional QML tests require
PySide6/Qt 6.12 and a checkout of the supported Ambxst revision with the mod's
manifest operations applied. Point `AMBXST_SOURCE` at that checkout:

```bash
python3 tests/test_material.py
python3 tests/test_settings.py
python3 tests/test_presets.py "$AMBXST_SOURCE"
python3 tests/test_bindings.py "$AMBXST_SOURCE"
python3 tests/test_native_style.py "$AMBXST_SOURCE"
QT_QPA_PLATFORM=xcb python3 tests/test_shader.py "$AMBXST_SOURCE"
QT_QPA_PLATFORM=xcb python3 tests/test_shader.py "$AMBXST_SOURCE" --missing
```

The final command intentionally omits the `.qsb` file. Its expected error must
not make the base material or text disappear.

## Live-session coverage

The material, compositor lens and preset switching have been confirmed in an
Arch Linux session with Ambxst 1.4.1, Hyprland 0.57.2 and an RTX 4070 Laptop GPU.
The complete fresh-install path has automated coverage but still needs validation
on a separate clean desktop setup. GPU benchmarks and support for other
compositor versions are outside the current checks.
