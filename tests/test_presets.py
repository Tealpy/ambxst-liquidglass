"""Real PresetsService QML and filesystem operations, with a test Process adapter.

Only temporary config/preset directories are used. No Hyprland or user files.
Pass the Ambxst source with this mod applied. Requires PySide6.
"""
import json
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from PySide6.QtCore import QObject, Slot, Q_ARG, QEventLoop, QMetaObject, QTimer, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine

source = Path(sys.argv[1])
app = QGuiApplication([])
temporary = tempfile.TemporaryDirectory()
root = Path(temporary.name)
config = root / "config/ambxst"
presets = config / "presets"
(config / "config").mkdir(parents=True)
(config / "config/theme.json").write_text('{"theme":"before"}')
modules = {}


def define(module, name, code, singleton=False):
    folder = root.joinpath(*module.split("."))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / (name + ".qml")).write_text(code)
    modules.setdefault(module, []).append(("singleton " if singleton else "") + name + " 1.0 " + name + ".qml")


class Runner(QObject):
    @Slot("QVariantList", result="QVariantMap")
    def execute(self, command):
        result = subprocess.run(command, capture_output=True, text=True, timeout=10)
        return {"stdout": result.stdout, "stderr": result.stderr, "code": result.returncode}


define("Quickshell", "Singleton", 'import QtQml\nQtObject { default property list<QtObject> data }')
define("Quickshell", "Quickshell", 'pragma Singleton\nimport QtQml\nQtObject { function env(name) { return name === "XDG_CONFIG_HOME" ? '
       + json.dumps(str(root / "config")) + ' : ""; } }', True)
define("Quickshell.Io", "StdioCollector", 'import QtQml\nQtObject { property string text:""; signal streamFinished() }')
define("Quickshell.Io", "FileView", 'import QtQml\nQtObject { property string path; property bool watchChanges; property bool printErrors; signal fileChanged() }')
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
        Qt.callLater(function() {
            const result = testRunner.execute(process.command);
            if (process.stdout) { process.stdout.text = result.stdout; process.stdout.streamFinished(); }
            if (process.stderr) { process.stderr.text = result.stderr; process.stderr.streamFinished(); }
            process.running = false;
            process.exited(result.code, 0);
        });
    }
}''')
define("qs.modules.services", "Notifications", 'pragma Singleton\nimport QtQml\nQtObject { function notifyInternal(message) {} }', True)
define("qs.modules.services", "PresetsService", (source / "modules/services/PresetsService.qml").read_text(), True)
for module, definitions in modules.items():
    (root.joinpath(*module.split(".")) / "qmldir").write_text("module " + module + "\n" + "\n".join(definitions))


def preset(parent, name, mark):
    folder = parent / name
    folder.mkdir(parents=True)
    (folder / "theme.json").write_text(json.dumps({"theme": name}))
    (folder / "info.json").write_text(json.dumps({"author": "User", "liquidGlass": mark}))


preset(presets, "Glass", True)
preset(presets, "Plain", False)
preset(presets, "StringTrue", "true")
preset(root / "qs/assets/presets", "Official", True)
(presets / "active_preset").write_text("Glass\n")
warnings = []
retained = []


def create_service():
    engine = QQmlEngine()
    runner = Runner()
    engine.rootContext().setContextProperty("testRunner", runner)
    engine.addImportPath(str(root))
    engine.warnings.connect(lambda errors: warnings.extend(e.toString() for e in errors))
    component = QQmlComponent(engine)
    component.setData(b'''import QtQml
import qs.modules.services
QtObject { property var service: PresetsService; Component.onCompleted: PresetsService.initialize() }
''', QUrl.fromLocalFile(str(root / "fixture.qml")))
    obj = component.create()
    assert obj, "\n".join(e.toString() for e in component.errors())
    retained.extend([engine, runner, component, obj])
    return obj.property("service")


def wait_for(predicate):
    deadline = time.monotonic() + 5
    while not predicate() and time.monotonic() < deadline:
        loop = QEventLoop()
        QTimer.singleShot(10, loop.quit)
        loop.exec()
    assert predicate(), ("condition timed out", warnings)


def call(service, method, *args):
    assert QMetaObject.invokeMethod(service, method, *(Q_ARG(str, arg) for arg in args))


service = create_service()
wait_for(lambda: service.property("liquidGlassActive"))
assert service.property("activePreset") == "Glass"
for name in ["Plain", "StringTrue", "Official"]:
    call(service, "loadPreset", name)
    wait_for(lambda: service.property("activePreset") == name)
    assert not service.property("liquidGlassActive")
    assert json.loads((config / "config/theme.json").read_text())["theme"] == name
call(service, "loadPreset", "Glass")
wait_for(lambda: service.property("liquidGlassActive"))
call(service, "renamePreset", "Glass", "Моё стекло")
wait_for(lambda: service.property("activePreset") == "Моё стекло" and service.property("liquidGlassActive"))
assert json.loads((presets / "Моё стекло/info.json").read_text())["liquidGlass"] is True
wait_for(lambda: (presets / "active_preset").read_text().strip() == "Моё стекло")
(config / "config/theme.json").write_text('{"theme":"custom edited"}')
assert QMetaObject.invokeMethod(service, "updatePreset", Q_ARG(str, "Моё стекло"),
                               Q_ARG("QVariant", ["theme.js"]))
wait_for(lambda: json.loads((presets / "Моё стекло/theme.json").read_text())["theme"] == "custom edited")
assert json.loads((presets / "Моё стекло/info.json").read_text())["liquidGlass"] is True
assert service.property("liquidGlassActive")
restarted = create_service()
wait_for(lambda: restarted.property("liquidGlassActive"))
assert restarted.property("activePreset") == "Моё стекло"
call(service, "deletePreset", "Моё стекло")
wait_for(lambda: service.property("activePreset") == "")
assert not service.property("liquidGlassActive")
missing = create_service()
wait_for(lambda: len(missing.property("presets").toVariant()) == 3)
assert not missing.property("liquidGlassActive")
assert QMetaObject.invokeMethod(service, "savePreset", Q_ARG(str, "New ordinary preset"),
                               Q_ARG("QVariant", ["theme.js"]))
wait_for(lambda: (presets / "New ordinary preset/info.json").is_file())
assert "liquidGlass" not in json.loads((presets / "New ordinary preset/info.json").read_text())
assert not warnings, "\n".join(warnings)
print("PASS: real preset scan/load/rename/update/delete/save and startup from disk; strict metadata and official/missing fallback")
