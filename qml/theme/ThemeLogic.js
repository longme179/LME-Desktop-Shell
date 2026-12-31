// SPDX-License-Identifier: AGPL-3.0-or-later
.pragma library

const DEFAULT_GLASS_CONTROLS = {
    polarity: {title: "Appearance", type: "enum", default: "dark", enum: ["dark", "light"]},
    tintSource: {title: "Tint source", type: "enum", default: "neutral", enum: ["neutral", "wallpaper", "custom"]},
    tint: {title: "Custom tint", type: "color", default: "#121418"},
    preset: {title: "Material preset", type: "enum", default: "crystal", enum: ["crystal", "frosted", "airy", "custom"]},
    opacity: {title: "Frost opacity", type: "number", default: 0.58, min: 0.1, max: 0.95, step: 0.01},
    rim: {title: "Edge specular", type: "number", default: 1.0, min: 0.0, max: 2.0, step: 0.05},
    bevel: {title: "Bevel thickness", type: "number", default: 1.0, min: 0.3, max: 2.5, step: 0.05},
    sheen: {title: "Surface sheen", type: "number", default: 0.35, min: 0.0, max: 1.0, step: 0.05},
    grain: {title: "Frost grain", type: "number", default: 0.008, min: 0.0, max: 0.05, step: 0.001},
    pointerGlint: {title: "Pointer hover glint", type: "boolean", default: true},
    passes: {title: "Blur passes", type: "integer", default: 3, min: 1, max: 4, step: 1, compositor: true},
    offset: {title: "Blur spread", type: "number", default: 3.5, min: 0.5, max: 8.0, step: 0.5, compositor: true},
    saturation: {title: "Backdrop vibrancy", type: "number", default: 1.45, min: 0.5, max: 2.0, step: 0.05, compositor: true},
    noise: {title: "Backdrop noise", type: "number", default: 0.015, min: 0.0, max: 0.08, step: 0.005, compositor: true},
    xray: {title: "Wallpaper-only blur (X-ray)", type: "boolean", default: false, compositor: true}
};

const DEFAULT_GLASS_PRESETS = {
    crystal: {
        label: "Crystal",
        description: "Balanced optical frost with crisp dual-lobe specular bevel and lively backdrop vibrancy.",
        values: {
            opacity: 0.58,
            rim: 1.0,
            bevel: 1.0,
            sheen: 0.35,
            grain: 0.008,
            passes: 3,
            offset: 3.5,
            saturation: 1.45,
            noise: 0.015
        }
    },
    frosted: {
        label: "Frosted",
        description: "Heavier satin diffusion and softer edges for maximum legibility over busy windows.",
        values: {
            opacity: 0.78,
            rim: 0.75,
            bevel: 0.75,
            sheen: 0.2,
            grain: 0.014,
            passes: 3,
            offset: 5.0,
            saturation: 1.25,
            noise: 0.025
        }
    },
    airy: {
        label: "Airy",
        description: "Translucent spatial glass with higher vibrancy and sculpted rim highlights.",
        values: {
            opacity: 0.42,
            rim: 1.35,
            bevel: 1.25,
            sheen: 0.48,
            grain: 0.005,
            passes: 2,
            offset: 3.0,
            saturation: 1.6,
            noise: 0.01
        }
    }
};

const GLASS_NEUTRAL_DARK = "#121418";
const GLASS_NEUTRAL_LIGHT = "#f2f5fa";

const DEFAULT_CLAUDE_THEMES = {
    light: {
        background: "#faf9f5", panel: "#faf9f5", surface: "#f3f2eb", text: "#141413", muted: "#6e6c66", border: "#e5e2d9",
        purple: "#c6613f", pink: "#ae5132", cyan: "#2c7a6e", green: "#3f825f", yellow: "#b87d28", red: "#c4433d", accent: "#c6613f",
        primaryContainer: "#efe7de", secondaryContainer: "#f3f2eb", tertiaryContainer: "#f0eee6", surfaceContainer: "#f3f2eb",
        surfaceContainerHigh: "#ffffff", onPrimary: "#ffffff", buttonFill: "#ffffff", buttonHover: "#f3f2eb", buttonPressed: "#e9e6dc",
        buttonSelected: "#c6613f", buttonText: "#141413", iconColor: "#292826", iconHover: "#edeae0", fieldFill: "#ffffff",
        fieldText: "#141413", switchTrack: "#c6613f", switchThumb: "#ffffff", sliderTrack: "#e5e2d9", sliderFill: "#c6613f",
        barFill: "#faf9f5", barBorder: "#e5e2d9", barText: "#141413", barMuted: "#6e6c66", barHover: "#edeae0",
        workspaceActive: "#141413", workspaceText: "#faf9f5", panelFill: "#faf9f5", cardFill: "#ffffff", controlFill: "#faf9f5",
        launcherFill: "#faf9f5", islandFill: "#faf9f5", settingsFill: "#faf9f5", notificationFill: "#ffffff",
        notificationTitle: "#141413", notificationBody: "#3d3d3a", notificationAccent: "#c6613f", notificationBorder: "#e5e2d9"
    },
    dark: {
        background: "#141413", panel: "#1d1c1b", surface: "#1d1c1b", text: "#f5f4ef", muted: "#9c9a92", border: "#32312e",
        purple: "#d97757", pink: "#b55434", cyan: "#66b2a6", green: "#6cb889", yellow: "#e0a458", red: "#e06d66", accent: "#d97757",
        primaryContainer: "#352c27", secondaryContainer: "#1d1c1b", tertiaryContainer: "#262523", surfaceContainer: "#141413",
        surfaceContainerHigh: "#262523", onPrimary: "#ffffff", buttonFill: "#30302e", buttonHover: "#383734", buttonPressed: "#42413d",
        buttonSelected: "#c96442", buttonText: "#f5f4ef", iconColor: "#f5f4ef", iconHover: "#2c2b29", fieldFill: "#30302e",
        fieldText: "#f5f4ef", switchTrack: "#d97757", switchThumb: "#faf9f5", sliderTrack: "#363532", sliderFill: "#d97757",
        barFill: "#1d1c1b", barBorder: "#32312e", barText: "#f5f4ef", barMuted: "#9c9a92", barHover: "#2c2b29",
        workspaceActive: "#f5f4ef", workspaceText: "#141413", panelFill: "#1d1c1b", cardFill: "#262523", controlFill: "#1d1c1b",
        launcherFill: "#1d1c1b", islandFill: "#1d1c1b", settingsFill: "#1d1c1b", notificationFill: "#262523",
        notificationTitle: "#f5f4ef", notificationBody: "#c8c5bc", notificationAccent: "#d97757", notificationBorder: "#32312e"
    }
};

const DEFAULT_FONT_SIZES = [
    {key: "fontSize", title: "Body text size", default: 14, min: 10, max: 28, step: 1, unit: " px"},
    {key: "headingFontSize", title: "Headings and titles", default: 18, min: 14, max: 36, step: 1, unit: " px"},
    {key: "labelFontSize", title: "Captions and metadata", default: 12, min: 9, max: 22, step: 1, unit: " px"},
    {key: "buttonFontSize", title: "Buttons, tabs and inputs", default: 13, min: 10, max: 24, step: 1, unit: " px"},
    {key: "barFontSize", title: "Top bar text size", default: 13, min: 10, max: 26, step: 1, unit: " px"},
    {key: "monoFontSize", title: "Monospace and counters", default: 13, min: 10, max: 28, step: 1, unit: " px"},
    {key: "clockFontScale", title: "Lock and desktop clocks", default: 100, min: 70, max: 160, step: 5, unit: "%"},
    {key: "notificationTitleSize", title: "Notification title size", default: 14, min: 10, max: 32, step: 1, unit: " px"},
    {key: "notificationBodySize", title: "Notification body size", default: 13, min: 10, max: 28, step: 1, unit: " px"}
];

const DEFAULT_FONT_WEIGHT_CHOICES = [
    {value: 0, label: "Auto"},
    {value: 300, label: "Light (300)"},
    {value: 400, label: "Regular (400)"},
    {value: 500, label: "Medium (500)"},
    {value: 600, label: "SemiBold (600)"},
    {value: 700, label: "Bold (700)"},
    {value: 800, label: "ExtraBold (800)"}
];

const DEFAULT_FONT_WEIGHTS = [
    {key: "bodyFontWeight", role: "body", title: "Body text weight", default: 0, autoLabel: "Auto (Regular 400)"},
    {key: "headingFontWeight", role: "heading", title: "Headings weight", default: 0, autoLabel: "Auto (style default)"},
    {key: "barFontWeight", role: "bar", title: "Top bar weight", default: 0, autoLabel: "Auto (Medium 500)"},
    {key: "buttonFontWeight", role: "button", title: "Buttons and tabs weight", default: 0, autoLabel: "Auto (Medium 500)"},
    {key: "emphasisFontWeight", role: "emphasis", title: "Labels and emphasis", default: 0, autoLabel: "Auto (style default)"}
];

const DEFAULT_MOTION_PRESETS = [
    {
        id: "expressive",
        label: "Expressive",
        description: "Material-inspired spring slides with subtle, tunable overshoot.",
        supportsBounce: true,
        slideMs: 460,
        exitMs: 200,
        spatialCurve: [.38, 1, .22, 1, 1, 1],
        spatialOvershoot: .6,
        fastSpatialCurve: [.42, 1, .21, .9, 1, 1],
        fastSpatialOvershoot: .67,
        springStiffnessScale: 1,
        springDampingBase: .86,
        springDampingBounce: .22,
        exitStiffnessScale: 1,
        deformation: 0,
        elasticity: "none",
        travelMode: "edge",
        localTravelPx: 24,
        entryAxisScale: 1,
        entryCrossScale: 1,
        centeredScale: .94,
        fadeWindow: .35,
        panelSwapMode: "reenter",
        liquidBlend: false
    }
];

const SOLID_BATTERY_KEYS = {
    background: true,
    panel: true,
    surface: true,
    primaryContainer: true,
    secondaryContainer: true,
    tertiaryContainer: true,
    surfaceContainer: true,
    surfaceContainerHigh: true
};

const PALETTE_KEYS = [
    "background",
    "panel",
    "surface",
    "text",
    "muted",
    "purple",
    "pink",
    "cyan",
    "green",
    "yellow",
    "red",
    "border"
];

function tokenTitle(key) {
    return key.replace(/([A-Z])/g, " $1").replace(/^./, c => c.toUpperCase());
}

function settingsEqual(a, b) {
    if (a === b)
        return true;
    if (
        !a
        || !b
        || typeof a !== "object"
        || typeof b !== "object"
        || Array.isArray(a) !== Array.isArray(b)
    ) {
        return false;
    }
    const keys = Object.keys(a);
    return keys.length === Object.keys(b).length
        && keys.every(
            key => Object.prototype.hasOwnProperty.call(b, key) && settingsEqual(a[key], b[key])
        );
}

function parseHexRgb(value) {
    if (typeof value !== "string")
        return null;
    const match = /^#(?:[0-9a-fA-F]{2})?([0-9a-fA-F]{2})([0-9a-fA-F]{2})([0-9a-fA-F]{2})$/.exec(value.trim());
    if (!match)
        return null;
    return [parseInt(match[1], 16), parseInt(match[2], 16), parseInt(match[3], 16)];
}

function formatHexRgb(rgb) {
    const channel = value => Math.max(0, Math.min(255, Math.round(value))).toString(16).padStart(2, "0");
    return "#" + channel(rgb[0]) + channel(rgb[1]) + channel(rgb[2]);
}

function mergeGlassDefaults(controls, saved) {
    const unwrapped = controls && typeof controls === "object" && controls.controls && typeof controls.controls === "object" && !("default" in controls.controls)
        ? controls.controls
        : controls;
    const map = unwrapped && typeof unwrapped === "object" && Object.keys(unwrapped).length
        ? unwrapped
        : DEFAULT_GLASS_CONTROLS;
    const result = Object.keys(map).reduce((values, key) => {
        if (map[key] && typeof map[key] === "object" && "default" in map[key])
            values[key] = map[key].default;
        return values;
    }, {});
    if (!saved || typeof saved !== "object")
        return result;
    const savedKeys = Object.keys(saved);
    for (let i = 0; i < savedKeys.length; i++) {
        const key = savedKeys[i];
        const value = saved[key];
        if (value === undefined)
            continue;
        if (key === "edgeWidth" && !("edgeWidth" in map)) {
            if (saved.bevel === undefined && typeof value === "number" && Number.isFinite(value) && "bevel" in result) {
                const spec = map.bevel;
                const clamped = spec && typeof spec.min === "number" && typeof spec.max === "number"
                    ? Math.max(spec.min, Math.min(spec.max, value))
                    : value;
                result.bevel = clamped;
            }
            continue;
        }
        result[key] = value;
    }
    return result;
}

function resolveGlassTint(glass, wallpaperPalette) {
    const g = glass || {};
    const isLight = g.polarity === "light";
    const neutral = isLight ? GLASS_NEUTRAL_LIGHT : GLASS_NEUTRAL_DARK;
    const source = g.tintSource || "neutral";
    if (source === "custom") {
        const rgb = parseHexRgb(g.tint);
        return rgb ? formatHexRgb(rgb) : neutral;
    }
    if (source === "wallpaper") {
        const pal = wallpaperPalette && typeof wallpaperPalette === "object" ? wallpaperPalette : {};
        const accentRgb = parseHexRgb(pal.accent) || parseHexRgb(pal.panel);
        if (!accentRgb)
            return neutral;
        const baseRgb = parseHexRgb(neutral);
        const weight = 0.12;
        return formatHexRgb([
            baseRgb[0] * (1 - weight) + accentRgb[0] * weight,
            baseRgb[1] * (1 - weight) + accentRgb[1] * weight,
            baseRgb[2] * (1 - weight) + accentRgb[2] * weight
        ]);
    }
    return neutral;
}

function detectGlassPreset(glass, presets) {
    const g = glass || {};
    const map = presets && typeof presets === "object" && Object.keys(presets).length
        ? presets
        : DEFAULT_GLASS_PRESETS;
    const ids = Object.keys(map);
    for (let i = 0; i < ids.length; i++) {
        const id = ids[i];
        const entry = map[id];
        const vals = entry && entry.values;
        if (!vals || typeof vals !== "object")
            continue;
        const keys = Object.keys(vals);
        let match = keys.length > 0;
        for (let k = 0; k < keys.length; k++) {
            const key = keys[k];
            const expected = vals[key];
            const actual = g[key];
            if (typeof expected === "number") {
                if (typeof actual !== "number" || Math.abs(actual - expected) > 1e-4) {
                    match = false;
                    break;
                }
            } else if (actual !== expected) {
                match = false;
                break;
            }
        }
        if (match)
            return id;
    }
    return "custom";
}

function fontSizeSpec(catalog, key) {
    const list = (catalog && Array.isArray(catalog.fontSizes) && catalog.fontSizes.length)
        ? catalog.fontSizes
        : DEFAULT_FONT_SIZES;
    return list.find(item => item && item.key === key)
        || DEFAULT_FONT_SIZES.find(item => item && item.key === key)
        || {key: key, title: key, default: 14, min: 10, max: 28, step: 1, unit: " px"};
}

function fontSizeValue(catalog, prefs, key) {
    const spec = fontSizeSpec(catalog, key);
    const raw = (prefs || {})[key];
    return typeof raw === "number" && Number.isFinite(raw) ? raw : spec.default;
}

function fontWeightPref(catalog, prefs, key) {
    const raw = (prefs || {})[key];
    const choices = (catalog && Array.isArray(catalog.fontWeightChoices) && catalog.fontWeightChoices.length)
        ? catalog.fontWeightChoices
        : DEFAULT_FONT_WEIGHT_CHOICES;
    if (typeof raw === "number" && Number.isInteger(raw) && choices.some(item => item && item.value === raw))
        return raw;
    return 0;
}

function fontWeightValue(catalog, prefs, key, autoWeight) {
    const pref = fontWeightPref(catalog, prefs, key);
    return pref > 0 ? pref : autoWeight;
}

function barCornerRadius(corners, corner, height, claudeStyle) {
    const value = (corners || {})[corner];
    const fallback = claudeStyle ? Math.min(10, height / 2) : height / 2;
    return Math.max(0, value === undefined || value < 0 ? fallback : Math.min(value, height / 2));
}

function motionCurve(base, overshoot, effectiveBounce) {
    const c = Array.isArray(base) && base.length === 6 ? base : [.38, 1, .22, 1, 1, 1];
    return [c[0], c[1] + (overshoot || 0) * effectiveBounce, c[2], c[3], c[4], c[5]];
}

function springStiffness(preset, motionSpeed, large) {
    return (large ? 560 : 880) * ((preset && preset.springStiffnessScale) || 1) * motionSpeed * motionSpeed;
}

function springDamping(preset, motionSpeed, effectiveBounce, large) {
    const p = preset || {};
    const ratio = Math.max(
        .2,
        (p.springDampingBase ?? 1) - (p.springDampingBounce || 0) * effectiveBounce
    );
    return 2 * Math.sqrt(springStiffness(p, motionSpeed, large)) * ratio;
}

function filterPaletteOverrides(value) {
    const valid = {};
    if (!value || typeof value !== "object")
        return valid;
    for (let i = 0; i < PALETTE_KEYS.length; i++) {
        const key = PALETTE_KEYS[i];
        if (typeof value[key] === "string" && /^#[0-9a-fA-F]{6}$/.test(value[key]))
            valid[key] = value[key];
    }
    return valid;
}
