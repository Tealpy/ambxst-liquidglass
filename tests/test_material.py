"""Evaluate the shipped JS with Qt's real JS engine; requires PySide6."""
from pathlib import Path
from PySide6.QtCore import QCoreApplication
from PySide6.QtQml import QJSEngine
import json

app = QCoreApplication([])
engine = QJSEngine()
package = Path(__file__).parents[1]
code = (package / "mod/payload/modules/liquidglass/Material.js").read_text().replace(".pragma library", "")
result = engine.evaluate(code)
assert not result.isError(), result.toString()


def evaluate(code):
    value = engine.evaluate(code)
    assert not value.isError(), value.toString()
    return value.toVariant()


defaults = evaluate("normalize({})")
schema = json.loads((package / "mod/settings.json").read_text())
assert defaults == {field["key"]: field["default"] for field in schema["fields"]}
clamped = evaluate("normalize({panelOpacity:0,blurIterations:2.7,edgeHeight:Infinity,dispersion:99,resampleFps:-1,blurStrength:'os.execute(1)'})")
assert clamped["panelOpacity"] == 0.12
assert clamped["blurIterations"] == 3
assert clamped["edgeHeight"] == 22
assert clamped["dispersion"] == 0.12
assert clamped["resampleFps"] == 15
assert clamped["blurStrength"] == 1.25
code = evaluate("luaConfig({blurStrength:1.5,edgeWidth:16,unrecognized:'evil',reflection:'1);os.exit()'})")
assert 'blur_strength=1.5' in code and 'edge_thickness_px=16' in code
assert 'fresnel_reflection=0' in code
assert 'evil' not in code and 'os.exit' not in code
assert 'hg.preset' not in code and 'hg.layer(' not in code
print("PASS: material defaults match settings UI; clamping, nonfinite/type handling, Lua generation")

assert evaluate("supports('bg') && !supports('transparent') && !supports('overprimary') && !supports('error')")
assert evaluate("opacityFor('internalbg', normalize({})) < opacityFor('pane', normalize({}))")
assert evaluate("accentRole('primaryfocus')") == "primary"
assert evaluate("rimScaleFor('pane') < rimScaleFor('popup')")
assert evaluate("normalize({rimWidth:99, lightAngle:NaN}).rimWidth") == 2.5
assert evaluate("normalize({rimWidth:99, lightAngle:NaN}).lightAngle") == 30
assert "lens_distortion=0" in code and "bevel_strength=0" in code
assert "default_theme='dark'" in code and "adaptive_dim=0.22" in code
light = evaluate("luaConfig({lightAngle:90}, true)")
assert "default_theme='light'" in light and "adaptive_dim=0" in light
assert "specular_angle=270" in light and "adaptive_boost=0.12" in light
assert "default_theme='dark'" in evaluate("luaConfig({}, 'arbitrary string')")

assert evaluate("normalize({telegramLens:false}).telegramLens") is False
assert evaluate("normalize({telegramLens:'false;os.exit()'}).telegramLens") is True
assert "telegram_lens=false" in evaluate("luaConfig({telegramLens:false})")
assert "if hg.telegram_api_version then" in evaluate("luaConfig({})")
