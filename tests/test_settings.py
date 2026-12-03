"""Run actual settings QML with fake IPC/process objects; no hyprctl execution."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path
import re
import tempfile
import time
from PySide6.QtCore import QEventLoop, QMetaObject, QTimer, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine

app = QGuiApplication([])
temporary = tempfile.TemporaryDirectory()
root = Path(temporary.name)
package = Path(__file__).parents[1]
modules = {}


def define(module, name, text, singleton=False):
    path = root.joinpath(*module.split("."))
    path.mkdir(parents=True, exist_ok=True)
    (path / (name + ".qml")).write_text(text)
    modules.setdefault(module, []).append(("singleton " if singleton else "") + name + " 1.0 " + name + ".qml")


define("Quickshell", "Singleton", 'import QtQml\nQtObject { default property list<QtObject> data }')
define("Quickshell.Hyprland", "Hyprland", 'pragma Singleton\nimport QtQml\nQtObject { signal rawEvent(var event) }', True)
define("Quickshell.Io", "StdioCollector", 'import QtQml\nQtObject { property string text:"" }')
define("Quickshell.Io", "ProcessDriver", 'pragma Singleton\nimport QtQml\nQtObject { property var commands:[]; property bool fail:false }', True)
define("Quickshell.Io", "Process", '''import QtQml
QtObject {
    id: process
    property var command:[]
    property bool running:false
    property StdioCollector stdout
    property StdioCollector stderr
    signal exited(int exitCode, int exitStatus)
    onRunningChanged: {
        if (!running) return;
        ProcessDriver.commands = ProcessDriver.commands.concat([command]);
        Qt.callLater(function() {
            process.stdout.text = ProcessDriver.fail ? "synthetic Lua error" : "ok\\n";
            process.running=false;
            process.exited(0,0);
        });
    }
}''')
define("qs.modules.services", "PresetsService", 'pragma Singleton\nimport QtQml\nQtObject { property bool liquidGlassActive:true }', True)
define("qs.modules.services", "ModsService", '''pragma Singleton
import QtQml
QtObject {
    signal settingChanged(string modId, string key, var value)
    function getSettings(id, callback) { callback({values:{blurStrength:1.25,edgeWidth:18}}, ""); }
}''', True)
define("qs.config", "Config", 'pragma Singleton\nimport QtQml\nQtObject { property var theme:({lightMode:false,shadowOpacity:0.6}) }', True)
define("qs.modules.theme", "Colors", 'pragma Singleton\nimport QtQuick\nQtObject { property color surface:"#202124"; property color background:"#000000"; property color overBackground:"#ffffff"; property color primary:"#85a7ff"; property color secondary:"#c3a7df"; property color tertiary:"#a7d5c7" }', True)
code = (package / "mod/payload/modules/liquidglass/LiquidGlass.qml").read_text()
define("UnderTest", "LiquidGlass", code, True)
(root / "UnderTest/Material.js").write_bytes((package / "mod/payload/modules/liquidglass/Material.js").read_bytes())
for module, definitions in modules.items():
    (root.joinpath(*module.split(".")) / "qmldir").write_text("module " + module + "\n" + "\n".join(definitions) + "\n")
engine = QQmlEngine()
engine.addImportPath(str(root))
component = QQmlComponent(engine)
component.setData(b'''import QtQml
import UnderTest
import Quickshell.Io
import Quickshell.Hyprland
import qs.modules.services
import qs.config
QtObject {
    property var material:LiquidGlass
    property var driver:ProcessDriver
    property real newStrength:0
    onNewStrengthChanged: ModsService.settingChanged("local.tealpy.liquidglass", "blurStrength", newStrength)
    function reloaded() { Hyprland.rawEvent({name:"configreloaded"}); }
    function lightTheme() { Config.theme = Object.assign({}, Config.theme, {lightMode:true}); }
    function ordinaryPreset() { PresetsService.liquidGlassActive = false; }
    function glassPreset() { PresetsService.liquidGlassActive = true; }
    function oldLens() { ModsService.settingChanged("local.tealpy.liquidglass", "telegramLens", false); }
    Component.onCompleted: LiquidGlass.initialize()
}''', QUrl.fromLocalFile(str(root / "test.qml")))
subject = component.create()
assert subject, "\n".join(error.toString() for error in component.errors())
driver = subject.property("driver")
material = subject.property("material")


def commands():
    return driver.property("commands").toVariant()


def wait_for(predicate):
    deadline = time.monotonic() + 3
    while not predicate() and time.monotonic() < deadline:
        loop = QEventLoop()
        QTimer.singleShot(20, loop.quit)
        loop.exec()
    assert predicate(), "condition timed out"


wait_for(lambda: len(commands()) == 1)
assert 'blur_strength=1.25' in commands()[-1][2]
assert 'edge_thickness_px=18' in commands()[-1][2]
for i in range(10):
    subject.setProperty("newStrength", 1.5 + i / 10)
wait_for(lambda: len(commands()) == 2)
assert 'blur_strength=2.4' in commands()[-1][2]
QMetaObject.invokeMethod(subject, "reloaded")
wait_for(lambda: len(commands()) == 3)
assert 'blur_strength=2.4' in commands()[-1][2]
assert material.property("attempts") == 1
QMetaObject.invokeMethod(subject, "lightTheme")
wait_for(lambda: len(commands()) == 4)
assert "default_theme='light'" in commands()[-1][2]
assert "adaptive_dim=0" in commands()[-1][2]
assert 'blur_strength=2.4' in commands()[-1][2]
print("PASS: settings load, signal updates, debounce, reload and light theme keep saved values")
QMetaObject.invokeMethod(subject, "oldLens")
wait_for(lambda: len(commands()) == 5)
assert "telegram_lens=false" in commands()[-1][2]
assert "blur_strength=2.4" in commands()[-1][2]
print("PASS: optics switch applies live without changing other settings")

QMetaObject.invokeMethod(subject, "ordinaryPreset")
wait_for(lambda: len(commands()) == 6)
assert "layers={enabled=false}" in commands()[-1][2]
assert "blur_strength=" not in commands()[-1][2]
assert not material.property("active")
assert material.property("panelOpacity") == -1
assert material.property("shadowOpacity") == .6
subject.setProperty("newStrength", 2.8)
wait_for(lambda: len(commands()) == 7)
assert "layers={enabled=false}" in commands()[-1][2]
QMetaObject.invokeMethod(subject, "reloaded")
wait_for(lambda: len(commands()) == 8)
assert "layers={enabled=false}" in commands()[-1][2]
QMetaObject.invokeMethod(subject, "glassPreset")
wait_for(lambda: len(commands()) == 9)
assert "layers={enabled=true" in commands()[-1][2]
assert "blur_strength=2.8" in commands()[-1][2]
assert "telegram_lens=false" in commands()[-1][2]
assert material.property("active")
for _ in range(5):
    QMetaObject.invokeMethod(subject, "ordinaryPreset")
    QMetaObject.invokeMethod(subject, "glassPreset")
QMetaObject.invokeMethod(subject, "ordinaryPreset")
wait_for(lambda: len(commands()) == 10)
assert "layers={enabled=false}" in commands()[-1][2]
print("PASS: preset switch, reload while off, saved optics and rapid toggles")
