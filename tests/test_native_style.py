"""Compare inactive styling with Ambxst's original component in Qt.

Use a git checkout at the supported base with this mod applied. The original
component is read from that immutable base, not reconstructed in this test.
"""
from pathlib import Path
import json
import runpy
import subprocess
import sys
from PySide6.QtCore import QUrl
from PySide6.QtQml import QQmlComponent, QQmlEngine, QQmlExpression

fixture = runpy.run_path(str(Path(__file__).with_name("test_paint.py")))
app, obj, engine, root, warnings = (fixture[k] for k in ("app", "obj", "engine", "root", "warnings"))
source = Path(sys.argv[1])
base = "730f0f7bce1cc11740ac98ff3141f14bbc968fb2"
original = subprocess.check_output(["git", "-C", str(source), "show", base + ":modules/components/StyledRect.qml"])
component = QQmlComponent(engine)
component.setData(original, QUrl.fromLocalFile(str(root / "qs/modules/components/NativeRect.qml")))
native = component.createWithInitialProperties({"variant": "bg", "width": 300, "height": 80})
assert native, "\n".join(e.toString() for e in component.errors())
obj.property("presets").setProperty("liquidGlassActive", False)
assert not obj.property("material").property("active")
# The fixture specified radius explicitly; restore the production binding.
expression = QQmlExpression(QQmlEngine.contextForObject(obj), obj,
                           "radius = Qt.binding(function() { return variantConfig.radius !== undefined ? variantConfig.radius : 14; })")
expression.evaluate()
assert not expression.hasError(), expression.error().toString()


def evaluate(item, code):
    expr = QQmlExpression(QQmlEngine.contextForObject(item), item, code)
    value = expr.evaluate()[0]
    assert not expr.hasError(), expr.error().toString()
    return value


properties = ("color", "itemColor", "radius", "rectOpacity", "solidColor",
              "gradientType", "gradientAngle", "gradientCenterX", "gradientCenterY",
              "needsGradientShader", "numGradientStops", "stopPositionsPack0", "stopPositionsPack1")
variants = ["bg", "popup", "internalbg", "pane", "common", "focus", "primary", "primaryfocus",
            "overprimary", "secondary", "secondaryfocus", "oversecondary", "tertiary", "tertiaryfocus",
            "overtertiary", "error", "errorfocus", "overerror", "barbg", "transparent"]
cases = 0
for path in sorted((source / "assets/presets").glob("*/theme.json")):
    theme = json.loads(path.read_text())
    obj.property("appConfig").setProperty("theme", theme)
    for variant in variants:
        for item in (obj, native):
            item.setProperty("variant", variant)
            item.setProperty("enableShadow", True)
        for _ in range(2):
            app.processEvents()
        assert not obj.property("glassMaterialEnabled")
        for prop in properties:
            assert obj.property(prop) == native.property(prop), (path.parent.name, variant, prop)
        assert evaluate(obj, "layer.enabled") == evaluate(native, "layer.enabled")
        # Three native gradient Loaders, plus the disabled glass Loader only in
        # the mod. Borders and shaders must follow the original component.
        states = evaluate(obj, "JSON.stringify(children.filter(c => c.active !== undefined).map(c => c.active))")
        expected = evaluate(native, "JSON.stringify(children.filter(c => c.active !== undefined).map(c => c.active))")
        assert json.loads(states) == json.loads(expected) + [False], (path.parent.name, variant, states, expected)
        cases += 1
assert not warnings, "\n".join(warnings)
print(f"PASS: inactive styling matches original Ambxst for {cases} theme/variant combinations; colors, radius, gradients and shadows")
