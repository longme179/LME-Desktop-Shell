# Glass

How the shell's 2-tier Glass surface style works, how to tune it, and how to fix common issues.

## Two-tier optical architecture

Glass uses a two-tier hierarchy modeled on visionOS and macOS Tahoe. The shell never reads, samples, caches, or paints the desktop background or wallpaper image. Blur comes only from the niri compositor.

### Tier 0: outer shells, popups, and selection lens

Outer shells, floating panels, bar islands, dialogs, and the tab selection lens render `qml/components/GlassSurface.qml` backed by `qml/components/shaders/glass.frag` (compiled to `glass.frag.qsb`). `GlassPanel.qml` wraps `GlassSurface.qml` for standard panels and bar surfaces.

Each Tier-0 shader draws:
- A translucent tinted frost base controlled by `frostOpacity` and the active polarity.
- A rounded-box signed distance field with an outer dark halo and a recessed inner bevel groove.
- Dual-lobe anisotropic edge specular lighting (key and bounce lobes) scaled by `rim` and `bevel`.
- A top vertical surface sheen controlled by `sheen`.
- An optional pointer-tracking specular glint on edges and faces when `pointerGlint` is enabled.
- Procedural interleaved gradient noise (IGN) frost grain controlled by `grain`.
- An optional dual-layer drop shadow when `shadow > 0`, used by bar islands.

`GlassSurface.qml` locates enclosing `PageHost` and `SlideLoader` containers directly and unloads the `ShaderEffect` while hidden or parked. On Qt's software renderer (`GraphicsInfo.api === GraphicsInfo.Software`), it falls back to a tinted bordered `Rectangle`.

### Tier 1: interior platters and controls

Cards, quick tiles, buttons, sliders, and segmented controls inside panels do not run nested fragment shaders. They render as plain QML tonal platters (`Theme.cardFill`, `Theme.buttonFill`, `Theme.surfaceContainer`) with a 1 px hairline border (`Theme.outlineVariant`) and a 1 px inset top sheen line (`Theme.glassTopSheen`). `LiquidButton.qml` slides a soft pointer highlight along that top sheen when `pointerGlint` is enabled.

Removing interior shader stacks eliminates glass-on-glass nesting walks and keeps GPU work confined to outer shells.

### Compositor blur

Blur comes only from niri (`>= 26.04`). The shell attaches local Wayland `BackgroundEffect` regions to bar, popup, settings, notification, OSD, authentication, and desktop surfaces. Popup blur stays scoped to each panel plate rather than the whole output. The authentication modal keeps full-surface coverage by design.

## Polarity and tint sources

Open **Settings -> Appearance -> Surface style** and select **Glass**. The **Glass material** card (`qml/settings/GlassSettings.qml`) exposes polarity and tint choices at the top:

- **Dark Glass** (`polarity: "dark"`, default). Uses a `#121418` neutral base, `#f5f7fa` primary ink, `#c5cedb` muted ink, `#13ffffff` interior platters, and a `#26ffffff` 1 px top sheen.
- **Light Glass** (`polarity: "light"`). Uses a `#f2f5fa` neutral base, `#101722` primary ink, `#475569` muted ink, `#90ffffff` interior platters, and a `#c0ffffff` 1 px top sheen.

Three tint sources (`tintSource`) control the base fill color:

- **Neutral** (`neutral`, default). Uses the active polarity's neutral glass base (`#121418` dark or `#f2f5fa` light).
- **Wallpaper** (`wallpaper`). Blends 12% of the extracted wallpaper palette accent (or panel color fallback) into the neutral base.
- **Custom** (`custom`). Uses your chosen `tint` hex color (`#RRGGBB` or `#AARRGGBB`).

## Material presets

![Appearance settings with the Glass material section](previews/liquid-glass.png)

Presets live in `config/glass-material.json`. Selecting a preset writes its optical and compositor values, and every slider stays editable. Changing any tuned value switches the preset badge to **Custom**.

| Preset | opacity | rim | bevel | sheen | grain | passes | offset | saturation | noise |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Crystal (default) | 0.58 | 1.00 | 1.00 | 0.35 | 0.008 | 3 | 3.5 | 1.45 | 0.015 |
| Frosted | 0.85 | 0.70 | 0.75 | 0.18 | 0.016 | 3 | 5.0 | 1.25 | 0.025 |
| Airy | 0.38 | 1.40 | 1.25 | 0.48 | 0.005 | 2 | 3.0 | 1.60 | 0.010 |

## Advanced tuning

Click **Advanced tuning** in the **Glass material** card to expand optical and compositor controls. All control bounds and defaults come from `config/glass-material.json` and are validated by `scripts/glass_material.py`.

### Optical surface controls

- `opacity` (**Frost opacity**, default `0.58`, range `0.10` to `0.95`, step `0.01`). Sets the translucency of the Tier-0 glass frost fill.
- `rim` (**Edge specular**, default `1.00`, range `0.00` to `2.00`, step `0.05`). Scales the dual-lobe beveled edge highlight.
- `bevel` (**Bevel thickness**, default `1.00`, range `0.30` to `2.50`, step `0.05`). Controls the width of the specular rim and inner groove.
- `sheen` (**Surface sheen**, default `0.35`, range `0.00` to `1.00`, step `0.05`). Controls the subtle top-down light wash across the glass face.
- `grain` (**Frost grain**, default `0.008`, range `0.000` to `0.050`, step `0.001`). Adds procedural IGN micro-texture to prevent banding.
- `pointerGlint` (**Pointer hover glint**, boolean, default `true`). Tracks the pointer with a soft specular highlight on glass edges and button top sheens.
- `glassSelection` (**Glass selection lens**, top-level boolean preference, default `true`). Renders a translucent `GlassSurface.qml` lens behind the moving tab and Settings indicator.

### Compositor blur controls (niri 26.04+)

These settings apply compositor-wide in niri through `~/.config/lme-shell/glass-blur.kdl`:

- `passes` (**Blur passes**, integer, default `3`, range `1` to `4`, step `1`). Sets the compositor blur pass count.
- `offset` (**Blur spread**, default `3.5`, range `0.5` to `8.0`, step `0.5`). Sets the blur kernel spread radius.
- `saturation` (**Backdrop vibrancy**, default `1.45`, range `0.50` to `2.00`, step `0.05`). Boosts color vibrancy behind blurred surfaces.
- `noise` (**Backdrop noise**, default `0.015`, range `0.000` to `0.080`, step `0.005`). Adds compositor backdrop grain.
- `xray` (**Wallpaper-only blur (X-ray)**, boolean, default `false`). Blurs only the wallpaper behind floating surfaces instead of underlying application windows.

### Related preferences

- **Pill shadows** (**Top bar** settings, `barPillShadow`, default `true`). Adds a soft drop shadow around bar islands and reserves padding for it; turning it off removes both shadow and padding.
- **Accent color** (**Appearance -> Accent color**, `accent`). Flows into selected controls, switch tracks, slider fills, and notification accents in Glass mode with luminance-derived readable text contrast.
- **Reduced transparency** (**Accessibility**, `reducedTransparency`). Swaps Glass immediately to opaque Smoked surfaces without reloading.
- **Reset glass**. Restores default `glass` material values in `settings.json` and syncs `~/.config/lme-shell/glass-blur.kdl` when managed.

## Automatic blur sync and deployment migration

Whenever `scripts/prefs_store.py` saves a change to `glass`, it calls `scripts/glass_material.py::sync_blur_if_managed`. On niri 26.04+, if `~/.config/lme-shell/glass-blur.kdl` is absent or starts with the LME marker (`// Generated by LME Shell: glass backdrop blur.`), the shell writes the updated `layer-rule`, `window-rule`, and `blur` block atomically. It refuses to overwrite symlinks or user-owned files without that marker.

Click **Sync niri blur** to trigger the same write explicitly and surface an error if niri is older than 26.04 or if `glass-blur.kdl` is unmanaged. The status line reports:
- `Unsupported (niri < 26.04, detected <version>)`
- `Synced (~/.config/lme-shell/glass-blur.kdl)`
- `Pending (sync snippet or adjust a blur control)`

### Deployment include migration

- **Journalled deploy (`./deploy.sh --install`).** `scripts/deploy_niri.py` renders `~/.config/niri/lme-shell-deploy.kdl` with `include "<config>/glass-blur.kdl" optional=true` on niri 26.04+. Re-running `./deploy.sh --install` automatically migrates an existing deployment include from the legacy `liquid-blur.kdl` path to `glass-blur.kdl`.
- **Manual niri configuration.** Replace any legacy `liquid-blur.kdl` include with `include "~/.config/lme-shell/glass-blur.kdl"` after the `lme-shell.kdl` blur section (adjusting for a custom `XDG_CONFIG_HOME`), then run `niri validate`. Included files reload automatically when updated.
- **Legacy preferences.** Existing `settings.json` entries using `"surfaceStyle": "liquid"` or `"liquidGlass"` migrate automatically on load. `edgeWidth` maps to `bevel`, surviving numeric controls clamp to the current ranges, and retired keys (`blur`, `blurPreset`, `appliedBlur`) are dropped.

## Troubleshooting

- **No compositor blur.** Compositor blur requires niri 26.04+ and an active `glass-blur.kdl` include. Re-run `./deploy.sh --install`, or include `~/.config/lme-shell/glass-blur.kdl` manually after `lme-shell.kdl` and run `niri validate`. Click **Sync niri blur** to verify that `glass-blur.kdl` is not blocked by a symlink or user-owned file, then check `./scripts/doctor.sh`.
- **Background too visible or busy.** Select the **Frosted** preset, raise **Frost opacity**, increase **Blur passes** or **Blur spread**, or enable **Wallpaper-only blur (X-ray)** under **Advanced tuning**.
- **Glass is off or surfaces are opaque.** Battery saver, **Reduced transparency**, Qt software rendering, or selecting `smoked` or `claude` disables optical glass by design. Turn off Battery saver and **Reduced transparency**, then select **Glass** in **Settings -> Appearance**.

## Attribution

`qml/components/GlassSurface.qml`, `qml/components/shaders/glass.frag`, `qml/settings/GlassSettings.qml`, and `scripts/glass_material.py` are original LME Shell implementations under AGPL-3.0-or-later. Selection-lens timing in `qml/components/StretchIndicator.qml`, the segmented switch pill in `qml/components/SegmentSwitch.qml`, and the optical shading inside `qml/components/shaders/liquid-blob.frag` retain their documented attribution to [Serpantinum](https://github.com/ilyamiro/serpantinum) by Illia Miroshnichenko. See [THIRD_PARTY.md](../THIRD_PARTY.md) and [third_party/Serpantinum-NOTICE](../third_party/Serpantinum-NOTICE) for file mappings, revisions, and license terms.
