.pragma library

// Lua values come from this numeric allowlist and one fixed light/dark enum.
var specification = {
    panelOpacity:     [0.48, 0.12, 0.85],
    popupOpacity:     [0.48, 0.12, 0.85],
    barOpacity:       [0.44, 0.12, 0.85],
    cardOpacity:      [0.12, 0.0, 0.55],
    controlOpacity:   [0.22, 0.12, 0.70],
    materialLuma:     [0.14, 0.02, 0.25],
    adaptiveDim:      [0.22, 0.0, 0.6],
    rimStrength:      [0.28, 0.0, 0.5],
    rimWidth:         [1.0, 0.4, 2.5],
    lightAngle:       [30, 0, 360],
    accentStrength:   [0.16, 0.0, 0.4],
    shadowOpacity:    [0.045, 0.0, 0.09],
    blurStrength:     [1.25, 0.0, 3.0],
    blurIterations:   [2, 1, 5],
    edgeHeight:       [22, 0, 60],
    edgeWidth:        [10, 2, 32],
    refraction:       [0.75, 0.0, 1.5],
    reflection:       [0.0, 0.0, 0.5],
    edgeGlow:         [0.02, 0.0, 0.7],
    highlight:        [0.06, 0.0, 0.8],
    dispersion:       [0.0, 0.0, 0.12],
    resampleFps:      [60, 15, 180]
};

// Paint only backgrounds. Transparent masks, foreground knobs and semantic
// error surfaces keep the original theme and their opacity contracts.
function supports(variant) {
    return ["bg", "barbg", "popup", "pane", "internalbg", "common", "focus",
        "primary", "primaryfocus", "secondary", "secondaryfocus",
        "tertiary", "tertiaryfocus"].indexOf(variant) >= 0;
}

function accentRole(variant) {
    if (variant.indexOf("primary") === 0) return "primary";
    if (variant.indexOf("secondary") === 0) return "secondary";
    if (variant.indexOf("tertiary") === 0) return "tertiary";
    return "";
}

function opacityFor(variant, values) {
    if (variant === "bg" || variant === "barbg") return values.barOpacity;
    if (variant === "popup") return values.popupOpacity;
    if (variant === "pane") return values.cardOpacity;
    if (variant === "internalbg") return values.cardOpacity * 0.5;
    if (accentRole(variant)) return values.controlOpacity + 0.08;
    return values.controlOpacity + (variant === "focus" ? 0.08 : 0);
}

// Nested cards need a quieter edge than the outer glass shell. This keeps
// the dashboard from turning into a stack of equally bright outlines.
function rimScaleFor(variant) {
    if (variant === "pane") return 0.48;
    if (variant === "internalbg") return 0.35;
    if (variant === "common") return 0.72;
    return 1;
}

function neutralColor(surface, light, luma) {
    var c = Qt.color(surface);
    var average = (c.r + c.g + c.b) / 3;
    var base = light ? 1 - luma : luma;
    function channel(v) { return Math.max(0, Math.min(1, base + (v - average) * 0.12)); }
    return Qt.rgba(channel(c.r), channel(c.g), channel(c.b), 1);
}

function normalize(input) {
    var result = {};
    input = input || {};
    Object.keys(specification).forEach(function(key) {
        var spec = specification[key];
        var value = input[key];
        if (typeof value !== "number" || !isFinite(value))
            value = spec[0];
        value = Math.max(spec[1], Math.min(spec[2], value));
        if (key === "blurIterations" || key === "resampleFps")
            value = Math.round(value);
        result[key] = value;
    });
    result.telegramLens = typeof input.telegramLens === "boolean" ? input.telegramLens : true;
    return result;
}

function luaConfig(input, lightMode, active) {
    // Do not include preset names or paths in Lua. The global layer switch also
    // gates popup injection in HyprGlass; native Hyprland blur remains available.
    if (active === false)
        return "local hg = assert(hl.plugin.hyprglass, 'HyprGlass is not loaded'); hg.config({layers={enabled=false}})";
    var v = normalize(input);
    var light = lightMode === true;
    return "local hg = assert(hl.plugin.hyprglass, 'HyprGlass is not loaded'); "
        + "hg.config({default_theme='" + (light ? "light" : "dark") + "',blur_strength=" + v.blurStrength
        + ",blur_iterations=" + v.blurIterations
        + ",edge_height=" + v.edgeHeight
        + ",edge_thickness_px=" + v.edgeWidth
        + ",refraction_strength=" + v.refraction
        + ",fresnel_reflection=" + v.reflection
        + ",fresnel_strength=" + v.edgeGlow
        + ",specular_strength=" + v.highlight
        + ",specular_angle=" + ((360 - v.lightAngle) % 360)
        + ",chromatic_aberration=" + v.dispersion
        + ",lens_distortion=0,bevel_strength=0"
        + ",adaptive_dim=" + (light ? 0 : v.adaptiveDim)
        + ",adaptive_boost=" + (light ? 0.12 : 0)
        + ",layers={enabled=true,live_resample_fps=" + v.resampleFps + "}}); "
        + "if hg.telegram_api_version then hg.config({telegram_lens="
        + (v.telegramLens ? "true" : "false") + "}) end";
}
