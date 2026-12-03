"""Load real StyledRect/GlassMaterial/Styling with lightweight shell stubs.

Checks Qt bindings, not desktop capture or compositor rendering.
Pass the patched Ambxst source directory. Requires PySide6.
"""
import json
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path
import shutil
import sys
import tempfile
from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine

source = Path(sys.argv[1])
package = Path(__file__).parents[1]
app = QGuiApplication([])
tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)
modules = {}


def define(module, name, code, singleton=False):
    path = root.joinpath(*module.split("."))
    path.mkdir(parents=True, exist_ok=True)
    (path / (name + ".qml")).write_text(code)
    modules.setdefault(module, []).append(("singleton " if singleton else "") + name + " 1.0 " + name + ".qml")


define("Quickshell.Widgets", "ClippingRectangle", "import QtQuick\nRectangle { property bool contentUnderBorder:true }")
define("Quickshell", "Singleton", 'import QtQml\nQtObject { default property list<QtObject> data }')
define("Quickshell.Hyprland", "Hyprland", 'pragma Singleton\nimport QtQml\nQtObject { signal rawEvent(var event) }', True)
define("Quickshell.Io", "StdioCollector", 'import QtQml\nQtObject { property string text:"" }')
define("Quickshell.Io", "Process", 'import QtQml\nQtObject { property var command; property bool running:false; property StdioCollector stdout; property StdioCollector stderr; signal exited(int exitCode, int exitStatus) }')
define("qs.modules.services", "PresetsService", 'pragma Singleton\nimport QtQml\nQtObject { property bool liquidGlassActive:true }', True)
define("qs.modules.services", "ModsService", 'pragma Singleton\nimport QtQml\nQtObject { signal settingChanged(string modId, string key, var value) }', True)
theme = json.loads((source / "assets/presets/Liquid Glass/theme.json").read_text())
define("qs.config", "Config", '''pragma Singleton
import QtQuick
QtObject {
    property var theme: (%s)
    property int roundness: 14
    property int animDuration: 0
    property string defaultFont:"Sans"
    function resolveColor(name) {
        var colors={background:"#08090b",surface:"#202124",overBackground:"#f2f3f5",surfaceBright:"#3f4044",
                    surfaceDim:"#111216",surfaceVariant:"#45464a",overSurfaceVariant:"#eeeeff",primary:"#6796ff",
                    secondary:"#b7b7df",tertiary:"#aacac8",primaryFixed:"#c0d0ff",error:"#ff5439",shadow:"#000000"};
        if (!name) return "transparent";
        return colors[name] || (name[0] === "#" ? name : "#e0e3ea");
    }
}''' % json.dumps(theme), True)
define("qs.modules.theme", "Colors", '''pragma Singleton
import QtQuick
QtObject { property color surface:"#202124"; property color background:"#08090b";
    property color overBackground:"#f2f3f5"; property color primary:"#6796ff";
    property color secondary:"#b7b7df"; property color tertiary:"#aacac8" }''', True)
for name in ("StyledRect", "Shadow"):
    define("qs.modules.components", name, (source / "modules/components" / (name+".qml")).read_text())
define("qs.modules.theme", "Styling", (source / "modules/theme/Styling.qml").read_text(), True)
for name in ("LiquidGlass", "GlassMaterial"):
    define("qs.modules.liquidglass", name, (source / "modules/liquidglass" / (name+".qml")).read_text(), name == "LiquidGlass")
for f in (source / "modules/liquidglass").iterdir():
    if f.suffix != ".qml": shutil.copy2(f, root / "qs/modules/liquidglass" / f.name)
for f in (source / "modules/components").glob("*.qsb"):
    shutil.copy2(f, root / "qs/modules/components" / f.name)
for module, types in modules.items():
    (root.joinpath(*module.split(".")) / "qmldir").write_text("module " + module + "\n" + "\n".join(types))

engine = QQmlEngine()
engine.addImportPath(str(root))
warnings = []
engine.warnings.connect(lambda errors: warnings.extend(e.toString() for e in errors))
component = QQmlComponent(engine)
component.setData(b'''import QtQuick
import qs.modules.components
import qs.modules.liquidglass
import qs.modules.services
import qs.config
StyledRect {
    id: root
    width: 300; height: 80; radius: 40; variant: "bg"
    property var material: LiquidGlass
    property var appConfig: Config
    property var presets: PresetsService
    property alias foregroundOpacity: foreground.opacity
    Text { id: foreground; text: "Sharp foreground"; anchors.centerIn: parent; color:"white"; font.pixelSize:18 }
}''', QUrl.fromLocalFile(str(root / "fixture.qml")))
obj = component.create()
assert obj, "\n".join(e.toString() for e in component.errors())
for _ in range(4): app.processEvents()
assert obj.property("glassMaterialEnabled")
assert obj.property("color").alphaF() > 0.1
assert abs(obj.property("glassOpacity") - 0.44) < 1e-8
assert obj.property("foregroundOpacity") == 1
obj.setProperty("backgroundOpacity", 0)
assert not obj.property("glassMaterialEnabled")
obj.setProperty("backgroundOpacity", -1)
obj.setProperty("variant", "transparent")
assert not obj.property("glassMaterialEnabled")
obj.setProperty("variant", "primary")
assert obj.property("glassMaterialEnabled")
assert obj.property("itemColor").name() == "#6796ff"
obj.setProperty("variant", "error")
assert not obj.property("glassMaterialEnabled")
assert not warnings, "\n".join(warnings)
print("PASS: actual material and StyledRect instantiate; transparency contracts, foreground opacity, accent color, semantic error styling")
