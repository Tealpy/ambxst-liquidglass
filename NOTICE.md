# Credits and licenses

**Ambxst Liquid Glass — Tealpy.**

The mod, its integration patches, installers and documentation are distributed
under **AGPL-3.0-only**; see [LICENSE](LICENSE). The Ambxst components patched by
this project come from [Axenide/Ambxst](https://github.com/Axenide/Ambxst), base
`730f0f7bce1cc11740ac98ff3141f14bbc968fb2`, under the same license.

The vendored **HyprGlass** source in `plugin/` comes from
[hyprnux/hyprglass](https://github.com/hyprnux/hyprglass), revision
`56714382e7ee6a46826bc8586f6d68b662c60c8a`. It includes the Tealpy lens extension.
This directory retains its original
**BSD-3-Clause** license and copyright notices; see [plugin/LICENSE](plugin/LICENSE).

The lens geometry was studied against the open Telegram Android implementation,
revision `378037ad3c81fe838d8e16fbf3af0b4b58e9f0df`. This is a HyprGlass adaptation
of the optical model, not an official Telegram or Ambxst release. Telegram source
files are not bundled. See [optics notes](docs/optics.md) for the reference paths
and derivation.

`docs/assets/desktop.webp` is Tealpy's real screenshot of the Ambxst glass
material. The comparison PNG/video are rendered optical test scenes, not
recordings of Telegram or a full compositor session.
