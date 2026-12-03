"""Real Qt Quick scenegraph test for nested ShaderEffect URLs and body fallback.

Requires PySide6 and an X11 display (e.g. Xvfb). Unlike the old raw-GL test this
loads the actual QML type inside StyledRect's Loader and reads the rendered frame.
Run: QT_QPA_PLATFORM=xcb python3 tests/test_shader.py PATCHED_SOURCE [--missing]
For the non-shader backend: QT_QUICK_BACKEND=software ...
"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
from pathlib import Path
import runpy
import sys
from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QColor
from PySide6.QtQml import QQmlEngine, QQmlExpression
from PySide6.QtQuick import QQuickItem, QQuickWindow

fixture = runpy.run_path(str(Path(__file__).with_name("test_paint.py")))
app, obj, engine, root = (fixture[k] for k in ("app", "obj", "engine", "root"))
missing = "--missing" in sys.argv
software = os.environ.get("QT_QUICK_BACKEND") == "software"
asset = root / "qs/modules/liquidglass/glass_material.frag.qsb"
if missing:
    asset.unlink()
obj.setProperty("variant", "bg")
window = QQuickWindow()
window.setWidth(360)
window.setHeight(140)
window.setColor(QColor("#a8b4c0"))
obj.setParentItem(window.contentItem())
obj.setX(30)
obj.setY(30)
window.show()
failures = []


def check_frame():
    try:
        image = window.grabWindow()
        assert not image.isNull(), "Qt did not produce a frame"
        if os.environ.get("GLASS_TEST_IMAGE"):
            image.save(os.environ["GLASS_TEST_IMAGE"])
        scale = image.width() / window.width()
        def pixel(x, y):
            return image.pixelColor(round(x * scale), round(y * scale))
        background = pixel(0, 0)
        inside = pixel(180, 100)
        assert 50 < inside.red() < 125 and inside.red() < background.red() - 40, (
            "panel body disappeared", inside.name(), background.name())
        assert pixel(30, 30).name() == background.name(), "rounded corner must stay transparent"
        white = sum(pixel(x, y).red() > 225 and pixel(x, y).green() > 225
                    for y in range(55, 85) for x in range(80, 280))
        assert white > 50, ("foreground text is missing or tinted", white)
        effects = [c for c in obj.findChildren(QObject) if c.property("fragmentShader") is not None]
        assert len(effects) == 1, "expected only the active glass rim shader"
        shader = effects[0]
        url = shader.property("fragmentShader").toLocalFile()
        assert Path(url) == asset, "shader URL resolved relative to the calling component"
        if not software:
            expression = QQmlExpression(QQmlEngine.contextForObject(shader), shader,
                                       "status === ShaderEffect.Compiled")
            compiled = expression.evaluate()[0]
            assert not expression.hasError(), expression.error().toString()
            assert bool(compiled) == (not missing), shader.property("log")
        print("PASS: Qt scenegraph rendered the panel and sharp text;",
              "missing shader fallback" if missing else "software fallback" if software else "nested shader URL and compilation")
    except BaseException as error:
        failures.append(error)
    finally:
        window.close()
        app.quit()


QTimer.singleShot(900, check_frame)
app.exec()
if failures:
    raise failures[0]
