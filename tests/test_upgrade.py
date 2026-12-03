"""Actual files/checkpoints/preset snapshots; only external Ambxst/Hyprland CLI is simulated."""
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
import upgrade as u
import preset_install as p


class PresetUpgradeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.cfg = self.root / "config"
        self.state = self.root / "install.json"
        self.source = self.root / "original/mod"
        fixture = Path(__file__).parent / "fixtures/pre-preset"
        shutil.copytree(fixture, self.source)
        self.lua = self.cfg / "hypr/ambxst-glass.lua"
        self.lua.parent.mkdir(parents=True)
        self.lua.write_bytes((fixture / "previous.lua").read_bytes())
        self.settings = self.cfg / "ambxst/mods" / (m.MOD_ID + ".json")
        self.settings.parent.mkdir(parents=True)
        values = {f["key"]: f["default"] for f in json.loads((fixture / "settings.json").read_text())["fields"]}
        values.update(blurStrength=1.8, popupOpacity=.56, edgeWidth=14, telegramLens=False)
        self.settings.write_text(json.dumps(values))
        (self.cfg / "ambxst/mods.json").write_text(json.dumps({"mods":[
            {"id":m.MOD_ID, "source":str(self.source), "sourceType":"local"}]}))
        self.appearance = self.cfg / "ambxst/config"
        self.appearance.mkdir()
        for key in p.CONFIG_FILES:
            (self.appearance / (key + ".json")).write_text(json.dumps({"name":key, "custom":"current"}))
        (self.appearance / "ai.json").write_text('{"not_for_preset":"secret"}')
        self.presets = self.cfg / "ambxst/presets"
        self.presets.mkdir()
        self.active = self.presets / "active_preset"
        self.active.write_text("Previous\n")
        self.previous_state = {"phase":"installed", "version":"0.4.0", "config":str(self.lua),
            "mode":0o640, "installedSha256":m.digest(self.lua.read_bytes()), "upgradeCheckpoint":"older-checkpoint"}
        m.save_state(self.state, self.previous_state)
        self.original = (self.lua.read_bytes(), self.settings.read_bytes(), u.tree_hash(self.source), self.active.read_bytes())
        self.appearance_hash = u.tree_hash(self.appearance)
        self.plugin_state = self.root / "lens-plugin.json"
        self.plugin_state.write_text('{"phase":"installed","version":"1.2.0-tealpy.0.4.0"}')
        self.plugin_before = self.plugin_state.read_bytes()
        self.calls = []
        self.version = "0.4.0"
        self.pending = False
        self.fail_apply = self.fail_lua = self.change_selection = False
        self.stack = contextlib.ExitStack()
        self.stack.enter_context(patch.object(m, "command", self.command))
        self.stack.enter_context(patch.object(u, "pending_activation", lambda:self.pending))
        self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))

    def tearDown(self):
        self.assertEqual(self.plugin_state.read_bytes(), self.plugin_before)
        self.assertFalse(any(c[0] == "hyprpm" for c in self.calls))
        self.stack.close()
        self.tmp.cleanup()

    def command(self, *args, capture=False):
        self.calls.append(args)
        if args == ("ambxst", "mods", "diagnostics"):
            return json.dumps({"text":json.dumps({"ambxstVersion":"1.4.1", "ambxstRevision":m.BASE_REVISION,
                "updatePhase":"applied", "restartRequired":self.pending,
                "mods":[{"id":m.MOD_ID,"version":self.version,"enabled":True}]})})
        if args == ("hyprctl", "hyprglass", "status"):
            return "hyprglass 1.2.0-tealpy.0.4.0: active\nshaders: ready\nversion check: match\n"
        if args == ("hyprctl", "configerrors"):
            return "synthetic Lua error" if self.fail_lua and self.version == u.VERSION else ""
        if args[:3] == ("ambxst", "mods", "check-updates"):
            target = json.loads((self.source / "ambxst.mod.json").read_text())["version"]
            return json.dumps({"updates":{"canApply":True,"planId":"fixture","items":[
                {"id":m.MOD_ID,"state":"available","toVersion":target}]}})
        if args[:3] == ("ambxst", "mods", "apply-updates"):
            if self.fail_apply:
                raise RuntimeError("synthetic patch conflict")
            self.version = json.loads((self.source / "ambxst.mod.json").read_text())["version"]
            self.pending = True
            if self.change_selection:
                self.active.write_text("User selected another preset\n")
        if args == ("ambxst", "mods", "rollback"):
            self.version = "0.4.0"
            self.pending = False
        if args == ("ambxst", "reload"):
            self.pending = False
        return "ok\n"

    def assert_restored(self, selection=True):
        self.assertEqual(self.version, "0.4.0")
        self.assertEqual((self.lua.read_bytes(), self.settings.read_bytes(), u.tree_hash(self.source)), self.original[:3])
        if selection:
            self.assertEqual(self.active.read_bytes(), self.original[3])
        self.assertEqual(json.loads(self.state.read_text()), self.previous_state)
        self.assertEqual(u.tree_hash(self.appearance), self.appearance_hash)

    def test_update_snapshots_current_theme_and_rolls_back_once(self):
        u.run("upgrade", self.cfg, self.state)
        self.assertEqual(self.version, "0.5.1")
        self.assertEqual(self.active.read_text().strip(), p.BASE_NAME)
        target = self.presets / p.BASE_NAME
        self.assertTrue(json.loads((target / "info.json").read_text())["liquidGlass"])
        self.assertEqual({f.stem for f in target.glob("*.json")}, set(p.CONFIG_FILES) | {"info"})
        for key in p.CONFIG_FILES:
            self.assertEqual((target / (key + ".json")).read_bytes(), (self.appearance / (key + ".json")).read_bytes())
        self.assertEqual(json.loads(self.settings.read_text()), json.loads(self.original[1]))
        self.assertEqual(u.tree_hash(self.appearance), self.appearance_hash)
        u.run("rollback", self.cfg, self.state)
        self.assert_restored()
        self.assertTrue(target.is_dir())
        calls = len(self.calls)
        u.run("rollback", self.cfg, self.state)
        self.assertEqual(len(self.calls), calls)

    def test_existing_personal_preset_is_never_overwritten(self):
        occupied = self.presets / p.BASE_NAME
        occupied.mkdir()
        (occupied / "theme.json").write_text('{"my":"existing preset"}')
        before = u.tree_hash(occupied)
        u.run("upgrade", self.cfg, self.state)
        self.assertEqual(self.active.read_text().strip(), p.BASE_NAME + " (2)")
        self.assertEqual(u.tree_hash(occupied), before)

    def test_update_preserves_selected_preset_without_creating_another(self):
        self.version = "0.5.0"
        manifest = json.loads((self.source / "ambxst.mod.json").read_text())
        manifest["version"] = self.version
        (self.source / "ambxst.mod.json").write_text(json.dumps(manifest))
        self.previous_state["version"] = self.version
        m.save_state(self.state, self.previous_state)
        self.original = (self.lua.read_bytes(), self.settings.read_bytes(), u.tree_hash(self.source), self.active.read_bytes())
        u.run("upgrade", self.cfg, self.state)
        self.assertEqual(self.version, "0.5.1")
        self.assertEqual(self.active.read_bytes(), self.original[3])
        self.assertFalse((self.presets / p.BASE_NAME).exists())
        u.run("rollback", self.cfg, self.state)
        self.assertEqual(self.version, "0.5.0")
        self.assertEqual(self.active.read_bytes(), self.original[3])
        self.assertEqual(json.loads(self.state.read_text()), self.previous_state)

    def test_patch_failure_preserves_original(self):
        self.fail_apply = True
        with self.assertRaisesRegex(RuntimeError, "patch conflict"):
            u.run("upgrade", self.cfg, self.state)
        self.assert_restored()
        self.assertFalse((self.presets / p.BASE_NAME).exists())

    def test_new_lua_failure_restores_mod_and_selection(self):
        self.fail_lua = True
        with self.assertRaisesRegex(RuntimeError, "ошибках нового конфига"):
            u.run("upgrade", self.cfg, self.state)
        self.assert_restored()

    def test_missing_theme_stops_before_applying_mod(self):
        (self.appearance / "theme.json").unlink()
        self.appearance_hash = u.tree_hash(self.appearance)
        with self.assertRaisesRegex(RuntimeError, "theme.json"):
            u.run("upgrade", self.cfg, self.state)
        self.assert_restored()
        self.assertFalse(any(c[:3] == ("ambxst","mods","apply-updates") for c in self.calls))

    def test_manual_lua_is_not_overwritten(self):
        self.lua.write_text("manual edit\n")
        with self.assertRaisesRegex(RuntimeError, "Lua-конфиг изменён"):
            u.run("upgrade", self.cfg, self.state)
        self.assertEqual(self.lua.read_text(), "manual edit\n")
        self.assertEqual(self.version, "0.4.0")

    def test_user_switch_during_upgrade_is_preserved(self):
        self.change_selection = True
        with self.assertRaisesRegex(RuntimeError, "Выбранный пресет изменился"):
            u.run("upgrade", self.cfg, self.state)
        self.assert_restored(selection=False)
        self.assertEqual(self.active.read_text(), "User selected another preset\n")

    def test_later_rename_and_preset_edits_survive_rollback(self):
        u.run("upgrade", self.cfg, self.state)
        renamed = self.presets / "Моё стекло"
        (self.presets / p.BASE_NAME).rename(renamed)
        (renamed / "theme.json").write_text('{"later":"edit"}')
        self.active.write_text(renamed.name + "\n")
        u.run("rollback", self.cfg, self.state)
        self.assert_restored(selection=False)
        self.assertEqual(self.active.read_text(), renamed.name + "\n")
        self.assertEqual((renamed / "theme.json").read_text(), '{"later":"edit"}')

    def test_symlink_config_is_rejected(self):
        target = self.appearance / "theme.json"
        data = target.read_bytes()
        target.unlink()
        outside = self.root / "other.json"
        outside.write_bytes(data)
        target.symlink_to(outside)
        with self.assertRaisesRegex(RuntimeError, "обычный файл"):
            u.run("upgrade", self.cfg, self.state)
        self.assertEqual(outside.read_bytes(), data)
        self.assertEqual(self.version, "0.4.0")

    def test_rollback_after_manual_source_edit_stops_safely(self):
        u.run("upgrade", self.cfg, self.state)
        custom = self.source / "manual.txt"
        custom.write_text("user change")
        with self.assertRaisesRegex(RuntimeError, "исходники мода изменены"):
            u.run("rollback", self.cfg, self.state)
        self.assertEqual(self.version, "0.5.1")
        self.assertEqual(custom.read_text(), "user change")


if __name__ == "__main__":
    unittest.main()
