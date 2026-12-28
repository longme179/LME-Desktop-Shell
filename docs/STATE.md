# Agent state (2026-12-28)

Read this file first; use [INDEX.md](INDEX.md) for docs, [ARCHITECTURE.md](ARCHITECTURE.md) for
contracts, and [WORKSPACE_MAP.md](WORKSPACE_MAP.md) for module relationships. Do not read
`docs/archive/` unless answering a historical question.

## Current baseline

- **Architecture & runtime mix:** QML-first (`shell.qml` + `qml/services/` singletons +
  `DemoSnapshot.js` for demo/preview modes) backed by standalone one-shot Python CLI helpers
  (`prefs_store.py`, `media_ops.py`, `platform_ops.py`, `local_ops.py`), recording-scoped
  `screen_recording.py`, and deliberate runtime helpers (`idle_control.py`, `charge_control.py`,
  `clipboard.py`, `clipboard_watch.py`, `file_search.py`, `vpn_{control,presets,app_sync}.py`).
  Current mix (`scripts/check_architecture.py`): `33,389 QML/JS vs 11,838 Python` (`73.8%`
  QML-side); `0` `legacyEdges`, `0` `cycleEdges`; `ci/qml_lint_baseline.json` at `8` findings.
- **PRs #216–#246 (Q6 + Motion/Fluid + Perf PRs 1–3):** Retired `desktop_backend.py`; added
  native lock (`qml/features/lock/`), `config/motion-presets.json` + Fluid SDF liquid blending
  (`LiquidBlobSurface.qml`), `MorphShape.qml` GPU SDF, `PageHost` `maxPages: 0` parked shaders,
  lazy Python CLI imports, single-call `vpn_control.py snapshot`, persistent-SQLite FIFO
  clipboard ingest, and parallel symlink-overlay `ci/check_mutations.py`.
- **PRs #247–#259 (Audits, v6.6.0 & Guardrail Modernization):** Closed full-codebase security,
  state-machine, perf, visual, and `s2idle`/`acpiphp` dGPU diagnostics; tightened `qmllint`
  debt (`211 -> 8` across `#255–#270`); consolidated single-process `clipboard_watch.py --kind both`;
  adopted `.agents/skills/pstack/SKILL.md` + `no-comments` guard; pruned legacy QML source-grep
  tests and made `ci/check_pr_integrity.py` + `ci/check_mutations.py` 100% behavioral.
- **PRs #262–#269 (Visuals, Claude Editorial & Typography):** Fixed Cava/`MediaAmbient` overlay
  gating (`#262`), added Claude Editorial surface style & serif default (`#263–#264`), fixed
  Fedora installer (`#265`), unified 9-role typography scale (`#266`), revamped README (`#267`),
  and added 5 registry-driven `fontWeights` with CI guards against raw pixel sizes/weights (`#268–#269`).
- **PR #270 (Structural debt Phases A–D):** Retired final `2` `legacyEdges` (`0` edges, `0`
  cycles), replaced `68` procedural branches in `prefs_store.py` with declarative
  `settings_schema.py` validation, extracted `ThemeLogic.js` & `CaptureOps.qml`, and split
  `VpnSettingsPage.qml` (`1,536L -> 76L`) into 5 focused sibling cards.
- **PRs #271–#273 (Daily-driver UX & live bench audit):** Prioritized 1-click saved Wi-Fi
  (`WifiModel.js`, password-modal fallback, SSID filter), added Bluetooth `Forget` + inline
  battery `%` + responsive `DeviceControls.qml` (`>= 760px`), Launcher `>` Command Palette
  (`LauncherCommands.js`), and `ScreenshotPreviewToast.qml` (`latestScreenshot` PNG `IEND` +
  `excludePath` + generation guard). Fixed 12 post-PR-#271 bench bugs (`#272`) and simplified
  redundant `"Connected"`/`"Saved"`/`"Paired"` pills (`#273`).
- **PRs #274–#275 (Power profiles & Flameshot):** Fixed Power Profile detection/switching
  (`PowerModel.js`, verified D-Bus read-back, `BatterySaver` fallback to `"balanced"`,
  `Long_Life` underscore `charge_types` in `charge_control.py`, `#274`) and switched Flameshot
  capture overlay in `config/niri/lme-shell.kdl` to `open-fullscreen true` without corner
  clipping while keeping auxiliary dialogs floating (`#275`).
- **PRs #276–#280 (CI, CLI perf & native Network/Bluetooth Settings):** Rebaselined `qmllint`
  6.11.3 (`#276`), restored `charging.canSet` + helper drift checks + `WORKSPACE_MAP.md`
  stale-filename CI guard (`#277`), optimized CLI hotpaths (`#278`), added native Network
  Settings (`qml/features/wifi/`, `scripts/network_profile.py`, `WifiQr.js`, `#279`), and added
  native Bluetooth Settings + OBEX (`qml/features/bluetooth/`, `scripts/bluetooth_obex.py`, `#280`).
- **Current branch (`feat/native-audio-settings`):** Completed Phase 3 native Audio Settings
  (`qml/features/audio/`, extended `AudioDeviceModel.js` & `AudioDeviceState.qml` with volume,
  balance, mute, default device, recording streams, and port latency offset) and removed
  `pavucontrol`, `network-manager-applet`, and `blueman` from `--optional` Fedora installs,
  `requirements-fedora.txt`, and `scripts/doctor.sh` (zero required external GUI applets).

## Completed Q6 architecture

Owner-approved decisions (2026-12-08; see [Q6_RETIREMENT_PROPOSAL.md](Q6_RETIREMENT_PROPOSAL.md)):
- **D1(b) — standalone preferences writer:** `scripts/prefs_store.py` (`settings.lock` + atomic
  fsync). Both `shell.qml` and `settings.qml` read via `FileView(watchChanges: true)` and write
  via `StorageState.qml -> scripts/prefs_store.py`.
- **D2 split — one-shots vs. recording supervisor:** One-shot Python helpers for `--restore-session`,
  wallpaper scan, gowall, Material palette, Kitty palette sink (`scripts/palette_sinks.py`), and
  hardware probes (`scripts/platform_ops.py`); **recording-scoped supervisor** for
  `scripts/screen_recording.py` (spawned via QML `Process` only while recording, exits after remux).
- **Standalone stall watchdog:** `qml/services/Heartbeat.qml` stays opt-in (`LME_SHELL_WATCHDOG=1`).

## Active compatibility & exceptions

- Public facades (`ActionPending.js` `pendingActions`/`emit`/`handle`/`snapshot`,
  `DEFAULT_PREFERENCES`/`validate_preference`, `PORTABLE`/`APPEARANCE_KEYS`, integer `controlTab`/
  named env mapping, `PageNavigation` `navigateRequested`, `ClipboardFeature`, `Notifications.start`)
  stay compatible until zero consumers + owner approval.
- Descriptor-provider domains (light, controller batches, audio W1, wifi W2) keep explicit fallback
  factories and withdrawal diagnostics until owner-approved retirement.
- Legacy 68-key schema fragment, validator/default bindings, and bar-layout resolver retire only
  with their last consumer/fault contract.
- `config/architecture.json` keeps `0` `legacyEdges` and `0` `cycleEdges` (never widen exceptions).
- Runtime Python helpers (`file_search`, `clipboard`, `clipboard_watch.py`, `json_store`,
  `charge_control`, `idle_control.py`, `shell_update`) stay Python by design.
- Hard numeric memory/RAM caps were lifted on 2026-11-24; monitor aggregate PSS with
  `scripts/memory_report.py`.

## Maintenance rules for future AI agents

- **STATE budget (CI-enforced):** Keep `docs/STATE.md` at `<=150` lines, `<=12 KB`, and
  `<=400` chars/line.
- **Migration log:** Record milestone details in [MIGRATION_LOG.md](MIGRATION_LOG.md) in
  reverse-chronological order directly under `# Migration summaries` (`<=30` lines/entry).
- **Archiving:** Move completed plans and superseded reviews/audits to `docs/archive/plans/`
  and `docs/archive/reviews/`.
- **Integrity:** Keep `REL:`/`INVARIANT:`/`GOTCHA:` paths and `docs/WORKSPACE_MAP.md` code
  filenames valid; never leave personal home-directory paths or scratch summaries.
- **Pre-PR checks:** Run `./scripts/check.sh`, `./ci/check_repo.sh`, and `./ci/check_qml_assets.sh`
  (plus `./ci/fedora_qmllint.sh` on Fedora) before opening a PR.
