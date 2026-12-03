"""Real files, Git source preparation and TOML state; simulated desktop CLI.

No package manager, system configuration or running compositor is modified.
"""
import contextlib
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import manage as m
import fresh_install as fresh
import plugin_build as plugin
import preset_install as presets
import upgrade


class FreshInstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.cfg = self.root / "config"
        self.state = self.root / "state"
        self.state.mkdir()
        self.pkg = self.root / "package"
        shutil.copytree(m.PACKAGE / "mod", self.pkg / "mod")
        shutil.copytree(m.PACKAGE / "hyprland", self.pkg / "hyprland")
        (self.pkg / "plugin").mkdir()
        (self.pkg / "plugin/source.txt").write_text("test source; no executable code")
        self.store = self.root / "hyprpm"
        self.main = self.cfg / "hypr/hyprland.lua"
        self.main.parent.mkdir(parents=True)
        self.before = b"-- friend config\nhl.exec_cmd('true')\n"
        self.main.write_bytes(self.before)
        self.settings = self.cfg / "ambxst/mods" / (m.MOD_ID + ".json")
        self.native = self.cfg / "ambxst/mods.json"
        appearance = self.cfg / "ambxst/config"
        appearance.mkdir(parents=True)
        for key in presets.CONFIG_FILES:
            (appearance / (key + ".json")).write_text(json.dumps({"key":key,"current":"friend"}))
        self.appearance_before = upgrade.tree_hash(appearance)
        self.active = self.cfg / "ambxst/presets/active_preset"
        self.active.parent.mkdir()
        self.active.write_text("Previous preset\n")
        self.mod = None
        self.pending = False
        self.plugin_loaded = False
        self.plugin_url = ""
        self.failure = None
        self.calls = []
        self.stack = contextlib.ExitStack()
        self.stack.enter_context(patch.object(m, "PACKAGE", self.pkg))
        self.stack.enter_context(patch.object(m, "command", self.command))
        self.stack.enter_context(patch.object(plugin, "store_root", lambda:self.store))
        self.stack.enter_context(patch.object(upgrade, "pending_activation", lambda:self.pending))
        self.stack.enter_context(patch.dict("os.environ", {"XDG_DATA_HOME":str(self.root / "data")}))
        self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))

    def tearDown(self):
        self.assertFalse(any(call[0] in {"sudo", "pacman"} for call in self.calls))
        self.assertEqual(upgrade.tree_hash(self.cfg / "ambxst/config"), self.appearance_before)
        self.stack.close()
        self.temp.cleanup()

    def write_plugin(self, enabled=False, failed=False):
        folder = self.store / "testrepo"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "state.toml").write_text(
            '[repository]\nname="hyprglass-tealpy"\nurl=' + json.dumps(self.plugin_url) + '\n'
            '[hyprglass-telegram]\nfilename="hyprglass.so"\nenabled=' + str(enabled).lower()
            + '\nfailed=' + str(failed).lower() + '\n')
        if not failed:
            (folder / "hyprglass.so").write_bytes(b"simulated binary")

    def write_mod(self):
        self.native.write_text(json.dumps({"mods":[dict(self.mod, source=str(self.pkg / "mod"), sourceType="local")] if self.mod else []}))

    def command(self, *args, capture=False):
        self.calls.append(args)
        if args in {("hyprctl","-j","version"),("Hyprland","--version-json")}:
            return json.dumps({"commit":plugin.HYPRLAND_COMMIT,"abiHash":plugin.HYPRLAND_COMMIT+"_hg_0.7"})
        if args == ("ambxst","mods","diagnostics"):
            report = {"ambxstVersion":"1.4.1", "ambxstRevision":m.BASE_REVISION,
                      "restartRequired":self.pending, "updatePhase":"", "mods":[self.mod] if self.mod else []}
            return json.dumps({"text":json.dumps(report)})
        if args == ("hyprctl","-j","plugin","list"):
            return json.dumps([{"name":plugin.PLUGIN,"version":plugin.PLUGIN_VERSION}] if self.plugin_loaded else [])
        if args == ("hyprctl","hyprglass","status"):
            return "hyprglass " + plugin.PLUGIN_VERSION + ": active\nversion check: match\nshaders: ready\n"
        if args == ("hyprctl","configerrors"):
            return "synthetic Lua error" if self.failure == "lua" and b"BEGIN AMBXST LIQUID GLASS" in self.main.read_bytes() else ""
        if args == ("hyprpm","update") and self.failure == "headers":
            raise RuntimeError("headers failed")
        if args[:2] == ("hyprpm","add"):
            self.plugin_url = args[2]
            self.write_plugin(failed=self.failure == "build")
            if self.failure == "build":
                raise RuntimeError("build failed")
        if args[:2] == ("hyprpm","enable"):
            if self.failure == "load":
                raise RuntimeError("load failed")
            self.write_plugin(enabled=True)
            self.plugin_loaded = True
        if args[:2] == ("hyprpm","disable"):
            self.write_plugin(enabled=False)
            self.plugin_loaded = False
        if args[:2] == ("hyprpm","remove"):
            shutil.rmtree(self.store / "testrepo")
        if args[:3] == ("ambxst","mods","install"):
            if self.failure == "install":
                raise RuntimeError("mod install failed")
            self.mod = {"id":m.MOD_ID,"version":m.VERSION,"enabled":False}
            self.write_mod()
        if args[:3] == ("ambxst","mods","enable"):
            if self.failure == "patch":
                raise RuntimeError("patch conflict")
            self.mod["enabled"] = True
            self.pending = True
            self.write_mod()
        if args[:3] == ("ambxst","mods","disable"):
            self.mod["enabled"] = False
            self.pending = True
            self.write_mod()
        if args[:3] == ("ambxst","mods","remove"):
            self.mod = None
            self.write_mod()
            self.settings.unlink(missing_ok=True)
        if args == ("ambxst","reload"):
            self.pending = False
        return "ok\n"

    def assert_restored(self):
        self.assertEqual(self.main.read_bytes(), self.before)
        self.assertFalse((self.cfg / "hypr/ambxst-glass.lua").exists())
        self.assertEqual(self.active.read_text(), "Previous preset\n")
        self.assertIsNone(self.mod)
        self.assertFalse(self.plugin_loaded)
        self.assertIsNone(plugin.plugin_record(plugin.PLUGIN))
        self.assertEqual(fresh.load(self.state / fresh.JOURNAL)["phase"], "restored")

    def test_install_and_restore_without_old_mod_or_plugin(self):
        fresh.install(self.cfg, self.state)
        self.assertTrue(self.mod["enabled"])
        self.assertTrue(self.plugin_loaded)
        self.assertEqual(self.active.read_text().strip(), presets.BASE_NAME)
        self.assertEqual(self.main.read_bytes().count(b"BEGIN AMBXST LIQUID GLASS"), 1)
        installed = fresh.load(self.state / "install.json")
        self.assertEqual(installed["phase"], "installed")
        self.assertEqual(installed["version"], "0.5.1")
        self.settings.parent.mkdir(parents=True)
        self.settings.write_text('{"blurStrength":2.1}')
        fresh.restore(self.state)
        self.assert_restored()
        cp = Path(installed["checkpoint"])
        self.assertEqual((cp / "settings-before-restore.json").read_text(), '{"blurStrength":2.1}')
        self.assertTrue((self.active.parent / presets.BASE_NAME).is_dir())
        before = len(self.calls)
        fresh.restore(self.state)
        self.assertEqual(len(self.calls), before)

    def test_failures_restore_files_selection_and_plugin(self):
        for stage in ("headers","build","install","load","lua","patch"):
            with self.subTest(stage=stage):
                self.failure = stage
                with self.assertRaises(RuntimeError):
                    fresh.install(self.cfg, self.state)
                self.assert_restored()

    def test_unrelated_main_edits_survive_restore(self):
        fresh.install(self.cfg, self.state)
        self.main.write_bytes(self.main.read_bytes() + b"-- later user change\n")
        fresh.restore(self.state)
        self.assertEqual(self.main.read_bytes(), self.before + b"-- later user change\n")

    def test_changed_glass_config_stops_restore_before_unloading(self):
        fresh.install(self.cfg, self.state)
        (self.cfg / "hypr/ambxst-glass.lua").write_text("-- manual change\n")
        before = len(self.calls)
        with self.assertRaisesRegex(RuntimeError,"изменён вручную"):
            fresh.restore(self.state)
        self.assertTrue(self.plugin_loaded)
        self.assertTrue(self.mod["enabled"])
        self.assertEqual(len(self.calls), before)

    def test_existing_glass_file_is_never_replaced(self):
        target = self.cfg / "hypr/ambxst-glass.lua"
        target.write_text("existing")
        with self.assertRaisesRegex(RuntimeError,"Уже существует"):
            fresh.install(self.cfg, self.state)
        self.assertEqual(target.read_text(), "existing")
        self.assertFalse(any(call[0] == "hyprpm" for call in self.calls))

    def test_existing_plugin_is_not_replaced(self):
        self.plugin_url = "file:///someone-elses-plugin"
        self.write_plugin()
        with self.assertRaisesRegex(RuntimeError,"HyprGlass уже установлен"):
            fresh.install(self.cfg, self.state)
        self.assertEqual(plugin.plugin_record(plugin.PLUGIN)["repository"]["url"], self.plugin_url)

    def test_user_selection_after_install_is_kept(self):
        fresh.install(self.cfg, self.state)
        self.active.write_text("User selected another preset\n")
        fresh.restore(self.state)
        self.assertEqual(self.active.read_text(), "User selected another preset\n")

    def test_preflight_rejects_wrong_hyprland_without_mutating(self):
        real = self.command
        def wrong(*args, **kwargs):
            if args == ("Hyprland","--version-json"):
                return json.dumps({"commit":"another-version"})
            return real(*args, **kwargs)
        with patch.object(m,"command",wrong), patch.object(m.shutil,"which",lambda name:"/usr/bin/"+name):
            with self.assertRaisesRegex(RuntimeError,"Hyprland 0.57.2"):
                m.preflight(self.cfg)
        self.assertEqual(self.main.read_bytes(), self.before)
        self.assertFalse((self.state / fresh.JOURNAL).exists())

    def test_preflight_rejects_changed_library_abi_at_same_commit(self):
        real = self.command
        def updated(*args, **kwargs):
            value = real(*args, **kwargs)
            if args == ("Hyprland","--version-json"):
                return json.dumps(dict(json.loads(value), abiHash=plugin.HYPRLAND_COMMIT+"_hg_0.8"))
            return value
        with patch.object(m,"command",updated), patch.object(m.shutil,"which",lambda name:"/usr/bin/"+name):
            with self.assertRaisesRegex(RuntimeError,"Перезайди"):
                m.preflight(self.cfg)
        self.assertFalse((self.state / fresh.JOURNAL).exists())


if __name__ == "__main__":
    unittest.main()
