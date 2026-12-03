"""Qt binding checks with Quickshell/services mocked; NOT a Wayland render test.

Run with PySide6 installed and pass the patched Ambxst source directory.
The real UnifiedShellPanel QML is used; attached Wayland enums are instrumented
as ordinary properties so keyboard routing can be inspected without Hyprland.
"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import re
import sys
import tempfile
from pathlib import Path
from PySide6.QtCore import QObject, QMetaObject, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtQuick import QQuickItem


source = Path(sys.argv[1])
app = QGuiApplication([])
temporary = tempfile.TemporaryDirectory()
fixture = Path(temporary.name)
modules = {}


def define(module, name, body, singleton=False):
    directory = fixture.joinpath(*module.split("."))
    directory.mkdir(parents=True, exist_ok=True)
    (directory / (name + ".qml")).write_text(body)
    modules.setdefault(module, []).append(("singleton " if singleton else "") + name + " 1.0 " + name + ".qml")


define("Quickshell", "Singleton", 'import QtQml\nQtObject { default property list<QtObject> data }')
define("Quickshell", "ShellScreen", 'import QtQml\nQtObject { property string name: "eDP-2"; property int width: 1280; property int height: 800 }')
define("Quickshell", "Region", 'import QtQuick\nQtObject { property Item item: null; property list<QtObject> regions }')
define("Quickshell", "WindowAnchors", 'import QtQml\nQtObject { property bool top; property bool bottom; property bool left; property bool right }')
define("Quickshell", "PanelWindow", '''import QtQuick
QtObject {
    id: window
    default property alias data: stage.data
    property Item contentItem: Item { id: stage; width: window.width; height: window.height }
    property ShellScreen screen
    property int width: screen ? screen.width : 0
    property int height: screen ? screen.height : 0
    property bool visible: true
    property bool backingWindowVisible: false
    property string color
    property int exclusionMode
    property QtObject mask
    property WindowAnchors anchors: WindowAnchors {}
}''')
define("Quickshell.Wayland", "StubWayland", 'import QtQml\nQtObject {}')
define("qs.config", "Config", '''pragma Singleton
import QtQml
QtObject {
    property bool barReady: true
    property bool dockReady: true
    property var bar: ({screenList:[],frameEnabled:false,keepBarShadow:false,keepBarBorder:false,containBar:false})
    property var dock: ({screenList:[],enabled:true,theme:"floating"})
}''', True)
define("qs.modules.globals", "GlobalStates", '''pragma Singleton
import QtQml
QtObject { property bool assistantPinned:false; property string assistantPosition:"left" }''', True)
define("qs.modules.services", "AxctlService", '''pragma Singleton
import QtQml
QtObject { function monitorFor(screen) { return screen; } }''', True)
define("qs.modules.bar.workspaces", "CompositorData", '''pragma Singleton
import QtQml
QtObject { function monitorHasFullscreen(monitor) { return false; } }''', True)
define("qs.modules.services", "Visibilities", '''pragma Singleton
import QtQuick
QtObject {
    id: root
    property var screens: ({})
    property var barPanels: ({})
    property var notchPanels: ({})
    property Component stateComponent: Component { QtObject { property bool dashboard:false } }
    function getForScreen(name) {
        if (!screens[name]) { var copy=Object.assign({},screens); copy[name]=stateComponent.createObject(root); screens=copy; }
        return screens[name];
    }
    function setActiveModule(name) { Object.keys(screens).forEach(function(key) { screens[key].dashboard=false; }); }
    function registerBarPanel(name,item) { var copy=Object.assign({},barPanels);copy[name]=item;barPanels=copy; }
    function registerNotchPanel(name,item) { var copy=Object.assign({},notchPanels);copy[name]=item;notchPanels=copy; }
    function unregisterBarPanel(name) { var copy=Object.assign({},barPanels);delete copy[name];barPanels=copy; }
    function unregisterNotchPanel(name) { var copy=Object.assign({},notchPanels);delete copy[name];notchPanels=copy; }
    function registerDockPanel(name,item) {}
    function registerBar(name,item) {}
    function registerNotch(name,item) {}
    function registerDock(name,item) {}
    function unregisterDockPanel(name) {}
    function unregisterBar(name) {}
    function unregisterNotch(name) {}
    function unregisterDock(name) {}
}''', True)
for name in ["FocusGrab", "FocusGrabManager"]:
    define("qs.modules.services", name, (source / "modules/services" / (name + ".qml")).read_text(), name.endswith("Manager"))
define("qs.modules.components", "Shadow", 'import QtQuick\nItem { property real shadowOpacity:0.5 }')
define("qs.modules.liquidglass", "LiquidGlass", '''pragma Singleton
import QtQml
QtObject { property real shadowOpacity:0.08; property bool active:true }''', True)
define("qs.modules.frame", "ScreenFrameContent", 'import QtQuick\nItem { property var targetScreen; property bool hasFullscreenWindow }')
define("qs.modules.bar", "BarContent", '''import QtQuick
Item {
    property var screen
    property string barPosition:"top"
    property bool pinned:true
    property bool hoverActive:false
    property bool activeWindowFullscreen:false
    property bool reveal:true
    property int barTargetWidth:width
    property int barTargetHeight:40
    property int baseOuterMargin:0
    property alias barHitbox:hitbox
    Item { id:hitbox; width:parent.width; height:40 }
}''')
define("qs.modules.dock", "DockContent", '''import QtQuick
Item {
    property var screen
    property bool unifiedEffectActive:false
    property string position:"bottom"
    property bool pinned:true
    property bool reveal:true
    property bool activeWindowFullscreen:false
    property int dockSize:60
    property int totalMargin:8
    property alias dockHitbox:hitbox
    Item { id:hitbox; width:300; height:60; y:parent.height-height }
}''')
define("qs.modules.notch", "NotchContent", '''import QtQuick
import qs.modules.services
Item {
    property var screen
    property bool unifiedEffectActive:false
    property bool hoverActive:false
    property bool screenNotchOpen:screen ? Visibilities.getForScreen(screen.name).dashboard : false
    property bool reveal:true
    property string notchPosition:"top"
    property alias notchHitbox:hitbox
    property alias notchContainerRef:hitbox
    Item { id:hitbox; x:(parent.width-width)/2; width:600; height:parent.screenNotchOpen ? 450 : 40 }
}''')
define("qs.modules.sidebar", "AssistantSidebar", '''import QtQuick
Item { property var targetScreen; property bool active:false; property bool wantsFocus:false; property alias hitbox:box
    Item { id:box; width:300; height:parent.height; visible:false }
}''')
subject = (source / "modules/shell/UnifiedShellPanel.qml").read_text()
subject = subject.replace("import QtQuick.Effects\n", "")
for attached, declaration in [("keyboardFocus", "property int testKeyboardFocus"), ("namespace", "property string testNamespace"), ("layer", "property int testLayer")]:
    subject = subject.replace("WlrLayershell." + attached + ":", declaration + ":")
for enum, value in {"WlrKeyboardFocus.None":"0","WlrKeyboardFocus.Exclusive":"1","WlrLayer.Overlay":"3","ExclusionMode.Ignore":"0"}.items():
    subject = subject.replace(enum, value)
subject = re.sub(r"(?m)^(\s*)id: (\w+)\s*$", lambda m: m[0] + '\n' + m[1] + 'objectName: "' + m[2] + '"', subject)
define("UnderTest", "UnifiedShellPanel", subject)
for module, lines in modules.items():
    directory = fixture.joinpath(*module.split("."))
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "qmldir").write_text("module " + module + "\n" + "\n".join(lines) + "\n")
engine = QQmlEngine()
engine.addImportPath(str(fixture))
retained = []


def make(qml, properties=None):
    component = QQmlComponent(engine)
    component.setData(qml.encode(), QUrl.fromLocalFile(str(fixture / "test.qml")))
    obj = component.createWithInitialProperties(properties or {})
    if obj is None:
        raise AssertionError("\n".join(error.toString() for error in component.errors()))
    retained.extend([component, obj])
    return obj


def settle():
    for _ in range(8):
        app.processEvents()


def child(root, name):
    result = root.findChild(QObject, name)
    assert result is not None, name
    return result


services = make('import QtQml\nimport qs.modules.liquidglass\nimport qs.modules.services\nQtObject { property var vis:Visibilities; property var grabs:FocusGrabManager; property var glass:LiquidGlass }')
vis = services.property("vis")
grabs = services.property("grabs")
panels = []
for name in ["eDP-2", "HDMI-A-1"]:
    screen = make('import Quickshell\nShellScreen {}', {"name": name})
    make('import QtQml\nimport qs.modules.services\nQtObject { Component.onCompleted: Visibilities.getForScreen("' + name + '") }')
    panel = make('import UnderTest\nUnifiedShellPanel {}', {"targetScreen": screen})
    panels.append(panel)
settle()
a, b = panels
notch = child(a, "notchContent")
glass = child(a, "glassNotchPanel")
assert not glass.property("visible")
a.setProperty("backingWindowVisible", True)
settle()
assert glass.property("visible")
assert not child(b, "glassNotchPanel").property("visible")
assert glass.property("width") == 1280 and glass.property("height") == 800
assert notch.width() == 1280 and notch.height() == 800
assert notch.parentItem().parentItem() == glass.property("contentItem")
assert glass.property("mask").property("item") == notch.property("notchHitbox")
assert not a.property("needsFullScreenInput")
assert a.property("testKeyboardFocus") == 0 and glass.property("testKeyboardFocus") == 0
state = vis.property("screens").toVariant()["eDP-2"]
state.setProperty("dashboard", True)
settle()
assert notch.property("screenNotchOpen")
assert a.property("needsFullScreenInput")
assert a.property("testKeyboardFocus") == 0 and glass.property("testKeyboardFocus") == 1
assert a.property("mask").property("item") == child(a, "fullScreenMask")
assert glass.property("mask").property("item") == notch.property("notchHitbox")
assert child(b, "glassNotchPanel").property("testKeyboardFocus") == 0
assert grabs.property("hasActiveGrab")
QMetaObject.invokeMethod(grabs, "clearTopGrab")
settle()
assert not notch.property("screenNotchOpen")
assert not grabs.property("hasActiveGrab")
assert not a.property("needsFullScreenInput")
notch.setProperty("hoverActive", True)
settle()
assert glass.property("notchHoverActive") and a.property("notchHoverActive")
assistant = child(a, "assistantSidebar")
assistant.setProperty("active", True)
assistant.setProperty("wantsFocus", True)
settle()
assert a.property("testKeyboardFocus") == 1
state.setProperty("dashboard", True)
settle()
assert a.property("testKeyboardFocus") == 0 and glass.property("testKeyboardFocus") == 1
a.setProperty("backingWindowVisible", False)
settle()
assert not glass.property("visible")
print("PASS: detached geometry, mapping order, input masks, keyboard routing, outside-close callback, hover aliases, second monitor isolation")
engine.clearComponentCache()

material = services.property("glass")
a.setProperty("backingWindowVisible", True)
state.setProperty("dashboard", True)
material.setProperty("active", False)
settle()
assert not glass.property("visible")
assert notch.parentItem() == child(a, "visualContent")
assert a.property("testKeyboardFocus") == 1
assert glass.property("testKeyboardFocus") == 0
assert glass.property("mask").property("item") is None
assert vis.property("notchPanels").toVariant()["eDP-2"] == a
# Expose the typed list through a QML expression for PySide's QVariant adapter.
from PySide6.QtQml import QQmlExpression
expr = QQmlExpression(QQmlEngine.contextForObject(a), a, "mask.regions[1].item")
assert expr.evaluate()[0] == notch.property("notchHitbox"), expr.error().toString()
assert not expr.hasError()
assert child(a, "focusGrab").property("windows").toVariant() == [a]
material.setProperty("active", True)
settle()
assert glass.property("visible")
assert notch.parentItem() == child(a, "glassNotchContent")
assert a.property("testKeyboardFocus") == 0 and glass.property("testKeyboardFocus") == 1
assert vis.property("notchPanels").toVariant()["eDP-2"] == glass
assert child(b, "notchContent").property("screenNotchOpen") is False
print("PASS: switching presets restores native parent, input mask and focus; same notch object reused")
