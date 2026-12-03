pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import qs.modules.services
import qs.config
import qs.modules.theme
import "Material.js" as Material

Singleton {
    id: root

    readonly property string modId: "local.tealpy.liquidglass"
    property var values: Material.normalize({})
    readonly property bool active: PresetsService.liquidGlassActive
    onActiveChanged: root.scheduleApply()
    readonly property bool lightMode: Config.theme.lightMode
    onLightModeChanged: root.scheduleApply()
    readonly property real panelOpacity: active ? values.panelOpacity : -1
    readonly property real popupOpacity: active ? values.popupOpacity : -1
    readonly property real shadowOpacity: active ? values.shadowOpacity : Config.theme.shadowOpacity
    readonly property color bodyColor: Material.neutralColor(Colors.surface, Config.theme.lightMode, values.materialLuma)
    readonly property color reflectionColor: Config.theme.lightMode ? Colors.background : Colors.overBackground
    readonly property color shadeColor: Config.theme.lightMode ? Colors.overBackground : Colors.background

    function supports(variant) { return active && Material.supports(variant); }
    function opacityFor(variant) { return Material.opacityFor(variant, values); }
    function rimScaleFor(variant) { return Material.rimScaleFor(variant); }
    function accentFor(variant) {
        var role = Material.accentRole(variant);
        if (role === "secondary") return Colors.secondary;
        if (role === "tertiary") return Colors.tertiary;
        return Colors.primary;
    }
    function isAccent(variant) { return Material.accentRole(variant) !== ""; }
    function itemFor(variant, fallback) {
        return active && isAccent(variant) ? accentFor(variant) : fallback;
    }
    function fillFor(variant, opacity) {
        var base = bodyColor;
        var accent = accentFor(variant);
        var amount = isAccent(variant) ? values.accentStrength : 0;
        return Qt.rgba(base.r + (accent.r - base.r) * amount,
            base.g + (accent.g - base.g) * amount,
            base.b + (accent.b - base.b) * amount, opacity);
    }

    property bool initialized: false
    property bool dirty: false
    property int attempts: 0

    function initialize() {
        if (initialized)
            return;
        initialized = true;
        // BackendService queues this request until its socket is ready.
        ModsService.getSettings(modId, function(settings, error) {
            if (error) {
                console.warn("Liquid Glass: could not load mod settings:", error);
            } else {
                root.values = Material.normalize(settings ? settings.values : {});
            }
            root.scheduleApply();
        });
    }

    function scheduleApply() {
        if (!initialized)
            return;
        dirty = true;
        attempts = 0;
        applyTimer.interval = 120;
        applyTimer.restart();
    }

    Connections {
        target: ModsService
        function onSettingChanged(modId, key, value) {
            if (modId !== root.modId || (key !== "telegramLens" && !Object.prototype.hasOwnProperty.call(Material.specification, key)))
                return;
            var updated = Object.assign({}, root.values);
            updated[key] = value;
            root.values = Material.normalize(updated);
            root.scheduleApply();
        }
    }

    Connections {
        target: Hyprland
        function onRawEvent(event) {
            // Lua reload restores file defaults; reapply saved mod settings.
            if (event.name === "configreloaded")
                root.scheduleApply();
        }
    }

    Timer {
        id: applyTimer
        interval: 120
        onTriggered: {
            if (configProcess.running)
                return; // onExited handles the pending update.
            root.dirty = false;
            root.attempts++;
            configProcess.command = ["hyprctl", "eval", Material.luaConfig(root.values, root.lightMode, root.active)];
            configProcess.running = true;
        }
    }

    Process {
        id: configProcess
        stdout: StdioCollector {}
        stderr: StdioCollector {}
        onExited: (exitCode, exitStatus) => {
            // hyprctl can return exit code 0 for a Lua error, so check its reply.
            var applied = exitCode === 0 && configProcess.stdout.text.trim() === "ok";
            if (root.dirty) {
                applyTimer.interval = 120;
                applyTimer.restart();
            } else if (!applied && root.attempts < 12) {
                // Bounded startup grace while hyprpm loads the plugin.
                applyTimer.interval = 750;
                applyTimer.restart();
            } else if (!applied) {
                console.warn("Liquid Glass: HyprGlass settings were not applied. Check hyprctl hyprglass status.");
            }
        }
    }
}
