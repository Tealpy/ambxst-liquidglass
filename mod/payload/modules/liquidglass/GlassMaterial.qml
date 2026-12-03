import QtQuick
import qs.config

// A background only: desktop blur/refraction remains in HyprGlass. This shader
// adds a restrained bevel to each QML card without ever sampling its text.
ShaderEffect {
    id: material
    property vector4d corners: Qt.vector4d(0, 0, 0, 0)
    property string variant: "common"
    property bool showRim: true
    readonly property vector2d dimensions: Qt.vector2d(Math.max(width, 1), Math.max(height, 1))
    readonly property color reflectionColor: LiquidGlass.reflectionColor
    readonly property color shadeColor: LiquidGlass.shadeColor
    readonly property real rimStrength: showRim ? LiquidGlass.values.rimStrength * LiquidGlass.rimScaleFor(variant) : 0
    readonly property real rimWidth: LiquidGlass.values.rimWidth
    readonly property real lightRadians: LiquidGlass.values.lightAngle * Math.PI / 180
    readonly property vector2d lightDirection: Qt.vector2d(-Math.sin(lightRadians), -Math.cos(lightRadians))
    readonly property real activeAmount: LiquidGlass.isAccent(variant) || variant === "focus" ? 1 : 0
    // A bare relative URL may be resolved in the caller's component directory
    // when this type is instantiated inside a Loader. Resolve it here instead.
    fragmentShader: Qt.resolvedUrl("glass_material.frag.qsb")
}
