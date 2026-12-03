-- Ambxst Liquid Glass 0.5.1; Hyprland 0.57.2 / HyprGlass-telegram.
-- Keep the existing dofile for this file in your personal hyprland.lua.
hl.on("hyprland.start", function()
    hl.exec_cmd("hyprpm reload && hyprctl reload")
end)

local hg = hl.plugin.hyprglass
if hg then
    hg.config({
        enabled = false,
        default_preset = "default",
        default_theme = "dark", -- The mod reapplies the current Ambxst theme.
        blur_strength = 1.25,
        blur_iterations = 2,
        edge_height = 22,
        edge_thickness_px = 10,
        refraction_strength = 0.75,
        fresnel_reflection = 0.0,
        chromatic_aberration = 0.0,
        fresnel_strength = 0.02,
        specular_strength = 0.06,
        specular_angle = 330,
        lens_distortion = 0.0,
        bevel_strength = 0.0,
        tint_color = 0x00000000,
        brightness = 1.0,
        contrast = 1.0,
        saturation = 1.0,
        adaptive_dim = 0.22,
        adaptive_boost = 0.0,
        layers = {
            -- The mod enables glass only after reading the active preset.
            enabled = false,
            manage_blur = true,
            live_resample_fps = 60,
        },
    })

    -- Stock HyprGlass remains a working fallback during installation/rollback.
    if hg.telegram_api_version then
        hg.config({ telegram_lens = true })
    end

    -- Rules must be declared during config loading, not through hyprctl eval.
    -- The mod reapplies saved numeric material settings after every reload.
    hg.layer("ambxst", {
        mask_mode = "contour",
        mask_threshold = 0.1,
        popups = { enabled = true },
    })
    hg.layer("ambxst:liquidglass:notch", {
        mask_mode = "contour",
        mask_threshold = 0.1,
        popups = { enabled = true },
    })
end
