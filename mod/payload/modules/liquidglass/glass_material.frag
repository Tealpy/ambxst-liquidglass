#version 440

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec4 corners;
    vec2 dimensions;
    vec4 reflectionColor;
    vec4 shadeColor;
    float rimStrength;
    float rimWidth;
    float activeAmount;
    vec2 lightDirection;
};

float shapeDistance(vec2 p) {
    vec2 halfSize = dimensions * 0.5;
    float radius = p.y < 0.0 ? (p.x < 0.0 ? corners.x : corners.y)
                               : (p.x < 0.0 ? corners.z : corners.w);
    radius = clamp(radius, 0.0, min(halfSize.x, halfSize.y));
    vec2 q = abs(p) - halfSize + radius;
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - radius;
}

float coverageAt(float distance, float aa) {
    return 1.0 - smoothstep(-aa, aa, distance);
}

void main() {
    vec2 p = (qt_TexCoord0 - 0.5) * dimensions;
    float d = shapeDistance(p);
    float aa = max(0.5 * fwidth(d), 0.2);
    float width = max(rimWidth, 0.4);
    // Nothing is painted over the centre or the foreground. Qt owns the fill;
    // HyprGlass owns backdrop blur/refraction. No texture capture or timer.
    if (d < -width * 4.0 - aa || d > aa || rimStrength <= 0.0) {
        fragColor = vec4(0.0);
        return;
    }

    float coverage = coverageAt(d, aa);
    // Two crescents instead of a uniform ring: intersect the shape with the
    // exposed edge of a displaced copy. The light is coherent on flat sides
    // and round corners, including capsules and circles.
    float lit = max(coverage - coverageAt(shapeDistance(p + lightDirection * width), aa), 0.0);
    float counter = max(coverage - coverageAt(shapeDistance(p - lightDirection * width * 0.66), aa), 0.0);
    float shoulder = max(coverage - coverageAt(shapeDistance(p + lightDirection * width * 2.2), aa), 0.0);
    float shine = clamp(rimStrength * (lit + counter * 0.30 + shoulder * 0.07)
        * (1.0 + 0.20 * activeAmount), 0.0, 0.85);

    // The opposite edge receives a very small inner shade, not a dark border
    // around the entire shape. All output is premultiplied alpha.
    float shadow = counter * rimStrength * 0.12;
    vec3 color = reflectionColor.rgb * shine + shadeColor.rgb * shadow * (1.0 - shine);
    float alpha = shine + shadow * (1.0 - shine);
    fragColor = vec4(color, alpha) * qt_Opacity;
}
