#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# REL: scripts/deploy.py, scripts/deploy_diag.py, scripts/deploy_niri.py
from __future__ import annotations

from dataclasses import dataclass, field
import errno
import json
import os
from pathlib import Path
import re
import select
import shlex
import shutil
import signal
import subprocess
import sys
import termios
import unicodedata

ROOT = Path(__file__).resolve().parents[1]

_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


@dataclass(frozen=True)
class MenuItem:
    id: str
    label: str
    description: str
    confirm: bool = False


@dataclass(frozen=True)
class TabSpec:
    id: str
    title: str
    items: tuple[MenuItem, ...]


@dataclass(frozen=True)
class HelperAction:
    id: str
    helper: str
    label: str
    description: str
    confirm: bool = False


TABS: tuple[TabSpec, ...] = (
    TabSpec(
        id="setup",
        title="Setup & Deploy",
        items=(
            MenuItem(
                "dry_run",
                "Preview deploy plan (dry-run)",
                "Show planned links, niri config patches, and package preview (zero writes)",
            ),
            MenuItem(
                "apply_deploy",
                "Apply deployment (journalled)",
                "Validate runtime and niri config, journal changes, and apply deployment",
                confirm=True,
            ),
            MenuItem(
                "configure_options",
                "Configure deploy options",
                "Toggle --skip-packages, --copr, --start, helpers, --replace, and --jobs",
            ),
            MenuItem(
                "update_shell",
                "Update shell (git pull + redeploy)",
                "Require clean worktree, run git pull --ff-only, then journalled redeploy",
                confirm=True,
            ),
            MenuItem(
                "sync_blur",
                "Sync Glass blur & validate niri",
                "Regenerate managed glass-blur.kdl from settings and validate niri config",
            ),
            MenuItem(
                "manage_helpers",
                "Manage privileged helpers (Charge / VPN)",
                "Inspect sync drift and install, refresh, or remove root-owned helpers",
            ),
            MenuItem(
                "rollback_journal",
                "Rollback deployment journal",
                "Inspect recorded changes.diff and restore a previous deployment journal",
            ),
        ),
    ),
    TabSpec(
        id="shell",
        title="Shell Control",
        items=(
            MenuItem(
                "restart_shell",
                "Start / Restart live shell (with IPC check)",
                "Restart lme-shell cleanly and verify IPC responsiveness",
            ),
            MenuItem(
                "preview_shell",
                "Launch isolated preview window (--preview)",
                "Run demo preview window with sample data and zero desktop mutations",
            ),
            MenuItem(
                "open_settings",
                "Open Settings app (scripts/settings.sh)",
                "Focus existing Settings window or launch standalone Settings app",
            ),
            MenuItem(
                "stop_shell",
                "Stop running shell",
                "Gracefully stop the active lme-shell Quickshell instance",
            ),
            MenuItem(
                "build_shaders",
                "Rebuild Qt6 shaders (scripts/build-shaders.sh)",
                "Recompile .frag and .vert shaders into .qsb files using qsb",
            ),
        ),
    ),
    TabSpec(
        id="debug",
        title="Debug & Logs",
        items=(
            MenuItem(
                "run_doctor",
                "Run full runtime doctor (scripts/doctor.sh)",
                "Read-only check of required tools, niri 26.04+, session D-Bus, and helpers",
            ),
            MenuItem(
                "view_logs_all",
                "View recent shell logs (all)",
                "Show recent lines from lme-shell.log or user journal",
            ),
            MenuItem(
                "view_logs_errors",
                "View shell warnings & errors only",
                "Filter recent shell logs for errors, warnings, and QML binding loops",
            ),
            MenuItem(
                "follow_logs",
                "Follow live shell logs (Ctrl+C to return)",
                "Stream live shell logs in the terminal; press Ctrl+C to return",
            ),
            MenuItem(
                "inspect_ipc",
                "Inspect live IPC endpoints",
                "Query active shell IPC endpoints and summarize live replies",
            ),
            MenuItem(
                "validate_niri",
                "Validate niri config & inspect blur files",
                "Run niri validate and inspect glass-blur.kdl and stale includes",
            ),
            MenuItem(
                "memory_report",
                "Memory & process inventory (scripts/memory_report.py)",
                "Measure PSS and RSS across Quickshell and helper processes",
            ),
            MenuItem(
                "inspect_prefs",
                "Inspect preferences & active theme state",
                "Read validated settings.json summary without modifying disk",
            ),
            MenuItem(
                "export_bundle",
                "Export redacted diagnostic bundle",
                "Write a mode-0600 secret-redacted diagnostic report bundle",
            ),
        ),
    ),
    TabSpec(
        id="dev",
        title="Dev & CI",
        items=(
            MenuItem(
                "run_check",
                "Run full check suite (scripts/check.sh)",
                "Run architecture, feature catalog, ruff, unit tests, and mutation gate",
            ),
            MenuItem(
                "run_qmllint",
                "Run QML lint ratchet (ci/fedora_qmllint.sh)",
                "Run Qt6 qmllint --max-warnings 0 against the tracked baseline",
            ),
            MenuItem(
                "run_mutations",
                "Run mutation gate (ci/check_mutations.py)",
                "Run parallel mutation test suite requiring a 100% kill rate",
            ),
            MenuItem(
                "run_dryrun_contract",
                "Run deploy dry-run contract (ci/test_deploy_dryrun.sh)",
                "Verify byte-identical zero-write deploy.sh contract in a temp HOME",
            ),
        ),
    ),
)

OPTION_FIELDS: tuple[tuple[str, str, str], ...] = (
    ("skip_packages", "Skip Fedora package install", "--skip-packages"),
    ("copr", "Allow Quickshell COPR repository", "--copr"),
    ("build_quickshell", "Allow private Quickshell source build", "--build-quickshell"),
    ("start", "Start shell after deployment", "--start"),
    ("charge_helper", "Install privileged charge helper", "--charge-helper"),
    ("vpn_helper", "Install privileged VPN helper", "--vpn-helper"),
    ("replace", "Back up & replace existing targets", "--replace"),
    ("jobs", "Source build parallelism (1..16)", "--jobs"),
)

HELPER_ACTIONS: tuple[HelperAction, ...] = (
    HelperAction(
        "charge_preview",
        "charge",
        "Preview charge helper install (--dry-run)",
        "Show exact source and target path for /usr/local/libexec/lme-shell-charge",
    ),
    HelperAction(
        "charge_install",
        "charge",
        "Install / refresh charge helper (sudo)",
        "Run sudo scripts/install-charge-helper.sh --install",
        confirm=True,
    ),
    HelperAction(
        "charge_uninstall",
        "charge",
        "Remove charge helper (sudo)",
        "Remove /usr/local/libexec/lme-shell-charge (backups kept)",
        confirm=True,
    ),
    HelperAction(
        "vpn_preview",
        "vpn",
        "Preview VPN helper install (--dry-run)",
        "Show exact helper, NM dispatcher hook, and Polkit rule targets",
    ),
    HelperAction(
        "vpn_install",
        "vpn",
        "Install / refresh VPN helper (sudo)",
        "Run sudo scripts/install-vpn-helper.sh --install",
        confirm=True,
    ),
    HelperAction(
        "vpn_uninstall",
        "vpn",
        "Remove VPN helper, NM hook & Polkit rule (sudo)",
        "Remove installed lme-shell-vpn helper, dispatcher hook, and Polkit rule",
        confirm=True,
    ),
)

CHARGE_HELPER_PATHS: tuple[str, ...] = ("/usr/local/libexec/lme-shell-charge",)
VPN_HELPER_PATHS: tuple[str, ...] = (
    "/usr/local/libexec/lme-shell-vpn",
    "/etc/NetworkManager/dispatcher.d/90-lme-vpn-cleanup",
    "/etc/polkit-1/rules.d/90-lme-shell-vpn.rules",
)


@dataclass
class DeployOptions:
    skip_packages: bool = False
    copr: bool = False
    build_quickshell: bool = False
    start: bool = False
    charge_helper: bool = False
    vpn_helper: bool = False
    replace: bool = False
    jobs: int = 2
    quickshell: str | None = None
    niri_config: str | None = None

    def __post_init__(self) -> None:
        self.jobs = max(1, min(16, int(self.jobs)))

    @classmethod
    def from_environment(
        cls,
        status: dict | None = None,
        args: object | None = None,
        env: dict[str, str] | None = None,
    ) -> DeployOptions:
        env_map = os.environ if env is None else env
        qs_info = (status or {}).get("quickshell") or {}
        qs_present = bool(
            (isinstance(qs_info, dict) and (qs_info.get("binary") or qs_info.get("path")))
            or shutil.which("quickshell")
            or shutil.which("qs")
        )
        in_niri_wayland = bool(env_map.get("WAYLAND_DISPLAY") and env_map.get("NIRI_SOCKET"))

        def flag(name: str, default: bool) -> bool:
            if args is not None and getattr(args, name, None):
                return True
            return default

        jobs_raw = getattr(args, "jobs", 2) if args is not None else 2
        jobs = max(1, min(16, int(jobs_raw or 2)))
        quickshell = getattr(args, "quickshell", None) if args is not None else None
        niri_cfg = getattr(args, "niri_config", None) if args is not None else None
        return cls(
            skip_packages=flag("skip_packages", qs_present),
            copr=flag("copr", False),
            build_quickshell=flag("build_quickshell", False),
            start=flag("start", in_niri_wayland),
            charge_helper=flag("charge_helper", False),
            vpn_helper=flag("vpn_helper", False),
            replace=flag("replace", False),
            jobs=jobs,
            quickshell=str(quickshell) if quickshell else None,
            niri_config=str(niri_cfg) if niri_cfg else None,
        )


@dataclass(frozen=True)
class Effect:
    kind: str
    action_id: str = ""
    payload: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class ConfirmPrompt:
    title: str
    command_preview: str
    detail: str
    effect: Effect
    return_mode: str = "menu"


@dataclass
class TuiState:
    repo: Path = field(default_factory=lambda: ROOT)
    status: dict = field(default_factory=dict)
    options: DeployOptions = field(default_factory=DeployOptions)
    tab_index: int = 0
    item_indices: list[int] = field(default_factory=lambda: [0 for _ in TABS])
    mode: str = "menu"
    sub_index: int = 0
    confirm: ConfirmPrompt | None = None
    text_title: str = ""
    text_lines: list[str] = field(default_factory=list)
    text_scroll: int = 0
    text_return_mode: str = "menu"
    notice: str = ""
    notice_level: str = "info"

    @property
    def current_tab(self) -> TabSpec:
        return TABS[self.tab_index % len(TABS)]

    @property
    def selected_item_index(self) -> int:
        idx = self.item_indices[self.tab_index]
        return max(0, min(len(self.current_tab.items) - 1, idx))

    @selected_item_index.setter
    def selected_item_index(self, value: int) -> None:
        count = len(self.current_tab.items)
        self.item_indices[self.tab_index] = value % count if count else 0

    @property
    def selected_item(self) -> MenuItem:
        return self.current_tab.items[self.selected_item_index]

    def set_notice(self, message: str, level: str = "info") -> None:
        self.notice = message
        self.notice_level = level

    def open_text(self, title: str, content: str, return_mode: str = "menu") -> None:
        lines = content.splitlines() if content else ["(no output)"]
        self.text_title = title
        self.text_lines = lines
        self.text_scroll = 0
        self.text_return_mode = return_mode
        self.mode = "text"


def build_deploy_argv(
    repo: Path,
    options: DeployOptions,
    *,
    install: bool = False,
) -> list[str]:
    argv = [str(Path(repo) / "deploy.sh"), "--install" if install else "--dry-run"]
    if options.skip_packages:
        argv.append("--skip-packages")
    if options.copr:
        argv.append("--copr")
    if options.build_quickshell:
        argv.append("--build-quickshell")
    if install and options.start:
        argv.append("--start")
    if options.charge_helper:
        argv.append("--charge-helper")
    if options.vpn_helper:
        argv.append("--vpn-helper")
    if options.replace:
        argv.append("--replace")
    if options.jobs != 2:
        argv.extend(["--jobs", str(max(1, min(16, int(options.jobs))))])
    if options.quickshell:
        argv.extend(["--quickshell", str(options.quickshell)])
    if options.niri_config:
        argv.extend(["--niri-config", str(options.niri_config)])
    return argv


def _build_helper_argv(repo: Path, action_id: str) -> list[str]:
    if action_id == "charge_preview":
        return [str(Path(repo) / "scripts/install-charge-helper.sh"), "--dry-run"]
    if action_id == "charge_install":
        return ["sudo", str(Path(repo) / "scripts/install-charge-helper.sh"), "--install"]
    if action_id == "charge_uninstall":
        return ["sudo", "rm", "-f", "--", *CHARGE_HELPER_PATHS]
    if action_id == "vpn_preview":
        return [str(Path(repo) / "scripts/install-vpn-helper.sh"), "--dry-run"]
    if action_id == "vpn_install":
        return ["sudo", str(Path(repo) / "scripts/install-vpn-helper.sh"), "--install"]
    if action_id == "vpn_uninstall":
        return ["sudo", "rm", "-f", "--", *VPN_HELPER_PATHS]
    raise ValueError(f"Unknown helper action: {action_id}")


def parse_key(raw: bytes | str) -> str:
    data = raw.encode("utf-8", errors="ignore") if isinstance(raw, str) else bytes(raw)
    if not data:
        return ""
    exact = {
        b"\x1b[A": "up",
        b"\x1bOA": "up",
        b"\x1b[B": "down",
        b"\x1bOB": "down",
        b"\x1b[C": "right",
        b"\x1bOC": "right",
        b"\x1b[D": "left",
        b"\x1bOD": "left",
        b"\x1b[Z": "shift_tab",
        b"\x1b[5~": "page_up",
        b"\x1b[6~": "page_down",
        b"\x1b[H": "home",
        b"\x1bOH": "home",
        b"\x1b[1~": "home",
        b"\x1b[F": "end",
        b"\x1bOF": "end",
        b"\x1b[4~": "end",
        b"\x1b": "esc",
        b"\t": "tab",
        b"\r": "enter",
        b"\n": "enter",
        b" ": "space",
        b"\x03": "ctrl_c",
        b"\x04": "ctrl_d",
        b"\x7f": "backspace",
        b"\x08": "backspace",
    }
    if data in exact:
        return exact[data]
    if data.startswith(b"\x1b"):
        return ""
    text = data.decode("utf-8", errors="ignore")
    if len(text) == 1 and text.isprintable():
        return text
    return ""


def _journals_from_status(status: dict) -> list[dict]:
    raw = status.get("journals")
    return [entry for entry in raw if isinstance(entry, dict)] if isinstance(raw, list) else []


def _extract_helper_status(status: dict, key: str) -> str:
    raw = status.get("helpers")
    aliases = (key, f"lme-shell-{key}")
    if isinstance(raw, dict):
        for name in aliases:
            if name in raw:
                val = raw[name]
                if isinstance(val, dict):
                    return str(val.get("status") or ("synced" if val.get("synced") else "drifted" if val.get("installed") else "not-installed"))
                return str(val)
    elif isinstance(raw, list):
        for entry in raw:
            if isinstance(entry, dict) and str(entry.get("name") or "") in aliases:
                return str(entry.get("status") or "unknown")
    return "unknown"


def _normalize_helper_label(raw: str) -> tuple[str, str]:
    low = raw.strip().lower().replace("_", "-").replace(" ", "-")
    if low in ("synced", "ok", "in-sync"):
        return "synced", "ok"
    if low in ("drifted", "out-of-sync", "stale", "differs"):
        return "drifted", "warn"
    if low in ("not-installed", "missing", "absent", "none"):
        return "not installed", "muted"
    return (raw or "unknown"), "muted"


def handle_key(state: TuiState, key: str) -> Effect | None:
    if not key or key == "resize":
        return None
    if state.mode == "confirm":
        return _handle_confirm_key(state, key)
    if state.mode == "text":
        return _handle_text_key(state, key)
    if state.mode == "options":
        return _handle_options_key(state, key)
    if state.mode == "helpers":
        return _handle_helpers_key(state, key)
    if state.mode == "journals":
        return _handle_journals_key(state, key)
    return _handle_menu_key(state, key)


def _handle_confirm_key(state: TuiState, key: str) -> Effect | None:
    prompt = state.confirm
    if prompt is None:
        state.mode = "menu"
        return None
    if key in ("y", "Y"):
        state.mode = prompt.return_mode
        state.confirm = None
        state.set_notice("", "info")
        return prompt.effect
    state.mode = prompt.return_mode
    state.confirm = None
    state.set_notice("Cancelled.", "muted")
    return None


def _handle_text_key(state: TuiState, key: str) -> Effect | None:
    max_scroll = max(0, len(state.text_lines) - 1)
    if key in ("esc", "q", "enter", "ctrl_c"):
        state.mode = state.text_return_mode
        return None
    if key in ("up", "k"):
        state.text_scroll = max(0, state.text_scroll - 1)
    elif key in ("down", "j"):
        state.text_scroll = min(max_scroll, state.text_scroll + 1)
    elif key in ("page_up", "u"):
        state.text_scroll = max(0, state.text_scroll - 10)
    elif key in ("page_down", "space"):
        state.text_scroll = min(max_scroll, state.text_scroll + 10)
    elif key in ("home", "g"):
        state.text_scroll = 0
    elif key in ("end", "G"):
        state.text_scroll = max_scroll
    return None


def _handle_options_key(state: TuiState, key: str) -> Effect | None:
    count = len(OPTION_FIELDS)
    if key in ("esc", "q", "ctrl_c"):
        state.mode = "menu"
        state.sub_index = 0
        return None
    if key in ("up", "k"):
        state.sub_index = (state.sub_index - 1) % count
        return None
    if key in ("down", "j"):
        state.sub_index = (state.sub_index + 1) % count
        return None
    field_name = OPTION_FIELDS[state.sub_index][0]
    if field_name == "jobs":
        if key in ("left", "h", "-"):
            state.options.jobs = max(1, state.options.jobs - 1)
        elif key in ("right", "l", "+"):
            state.options.jobs = min(16, state.options.jobs + 1)
        elif key in ("space", "enter"):
            state.options.jobs = 1 if state.options.jobs >= 16 else state.options.jobs + 1
        return None
    if key in ("space", "enter", "left", "right"):
        current = bool(getattr(state.options, field_name))
        setattr(state.options, field_name, not current)
    return None


def _handle_helpers_key(state: TuiState, key: str) -> Effect | None:
    count = len(HELPER_ACTIONS)
    if key in ("esc", "q", "ctrl_c"):
        state.mode = "menu"
        state.sub_index = 0
        return None
    if key == "r":
        return Effect(kind="refresh")
    if key in ("up", "k"):
        state.sub_index = (state.sub_index - 1) % count
        return None
    if key in ("down", "j"):
        state.sub_index = (state.sub_index + 1) % count
        return None
    if key == "enter":
        action = HELPER_ACTIONS[state.sub_index]
        argv = _build_helper_argv(state.repo, action.id)
        effect = Effect(kind="run_action", action_id=f"helper:{action.id}", payload={"argv": argv})
        if action.confirm:
            state.confirm = ConfirmPrompt(
                title=action.label,
                command_preview=shlex.join(argv),
                detail="Privileged operation: sudo will prompt on your terminal.",
                effect=effect,
                return_mode="helpers",
            )
            state.mode = "confirm"
            return None
        return effect
    return None


def _handle_journals_key(state: TuiState, key: str) -> Effect | None:
    journals = _journals_from_status(state.status)
    if key in ("esc", "q", "ctrl_c"):
        state.mode = "menu"
        state.sub_index = 0
        return None
    if key == "r":
        return Effect(kind="refresh")
    if not journals:
        return None
    state.sub_index = max(0, min(len(journals) - 1, state.sub_index))
    if key in ("up", "k"):
        state.sub_index = (state.sub_index - 1) % len(journals)
        return None
    if key in ("down", "j"):
        state.sub_index = (state.sub_index + 1) % len(journals)
        return None
    selected = journals[state.sub_index]
    journal_path = str(selected.get("path") or "")
    journal_name = str(selected.get("name") or Path(journal_path).name)
    if key in ("d", "D"):
        return Effect(
            kind="view_diff",
            action_id="journal_diff",
            payload={"path": journal_path, "name": journal_name},
        )
    if key == "enter":
        argv = [str(state.repo / "deploy.sh"), "--rollback", journal_path]
        state.confirm = ConfirmPrompt(
            title=f"Rollback journal {journal_name}",
            command_preview=shlex.join(argv),
            detail="Restores journalled user files; refuses later user edits. Packages/helpers retained.",
            effect=Effect(
                kind="run_action",
                action_id="rollback_journal",
                payload={"argv": argv, "path": journal_path},
            ),
            return_mode="journals",
        )
        state.mode = "confirm"
        return None
    return None


def _handle_menu_key(state: TuiState, key: str) -> Effect | None:
    if key in ("q", "esc", "ctrl_c", "ctrl_d"):
        return Effect(kind="quit")
    if key == "r":
        return Effect(kind="refresh")
    if key in ("right", "tab"):
        state.tab_index = (state.tab_index + 1) % len(TABS)
        return None
    if key in ("left", "shift_tab"):
        state.tab_index = (state.tab_index - 1) % len(TABS)
        return None
    if key in ("1", "2", "3", "4"):
        state.tab_index = int(key) - 1
        return None
    if key in ("up", "k"):
        state.selected_item_index = state.selected_item_index - 1
        return None
    if key in ("down", "j"):
        state.selected_item_index = state.selected_item_index + 1
        return None
    if key == "enter":
        return _activate_menu_item(state, state.selected_item)
    return None


def _activate_menu_item(state: TuiState, item: MenuItem) -> Effect | None:
    if item.id == "configure_options":
        state.mode = "options"
        state.sub_index = 0
        return None
    if item.id == "manage_helpers":
        state.mode = "helpers"
        state.sub_index = 0
        return None
    if item.id == "rollback_journal":
        state.mode = "journals"
        state.sub_index = 0
        return None
    if item.id == "apply_deploy":
        argv = build_deploy_argv(state.repo, state.options, install=True)
        state.confirm = ConfirmPrompt(
            title="Apply journalled deployment",
            command_preview=shlex.join(argv),
            detail="Validates runtime + niri config before publication; creates rollback journal.",
            effect=Effect(kind="run_action", action_id="apply_deploy", payload={"argv": argv}),
            return_mode="menu",
        )
        state.mode = "confirm"
        return None
    if item.id == "update_shell":
        redeploy_argv = [
            str(state.repo / "deploy.sh"),
            "--install",
            "--skip-packages",
            *(["--start"] if state.options.start else []),
        ]
        preview = f"git pull --ff-only && {shlex.join(redeploy_argv)}"
        state.confirm = ConfirmPrompt(
            title="Update shell (git pull + redeploy)",
            command_preview=preview,
            detail="Checks clean git worktree first, fast-forwards branch, then applies journalled deploy.",
            effect=Effect(
                kind="run_action",
                action_id="update_shell",
                payload={"redeploy_argv": redeploy_argv},
            ),
            return_mode="menu",
        )
        state.mode = "confirm"
        return None
    if item.id == "dry_run":
        argv = build_deploy_argv(state.repo, state.options, install=False)
        return Effect(kind="run_action", action_id="dry_run", payload={"argv": argv})
    return Effect(kind="run_action", action_id=item.id)


def detect_color_mode(env: dict[str, str] | None = None) -> str:
    env_map = os.environ if env is None else env
    if env_map.get("NO_COLOR", "") != "" or env_map.get("TERM", "").lower() == "dumb":
        return "none"
    colorterm = env_map.get("COLORTERM", "").lower()
    if "truecolor" in colorterm or "24bit" in colorterm:
        return "truecolor"
    return "ansi16"


@dataclass(frozen=True)
class Palette:
    reset: str
    bold: str
    border: str
    accent: str
    accent_bold: str
    accent_badge: str
    ok: str
    warn: str
    info: str
    err: str
    ink: str
    ink_bold: str
    muted: str
    header_bg: str
    row_bg: str
    tab_active: str
    tab_inactive: str


def _palette(mode: str) -> Palette:
    if mode == "none":
        return Palette(
            reset="",
            bold="",
            border="",
            accent="",
            accent_bold="",
            accent_badge="",
            ok="",
            warn="",
            info="",
            err="",
            ink="",
            ink_bold="",
            muted="",
            header_bg="",
            row_bg="",
            tab_active="",
            tab_inactive="",
        )
    if mode == "ansi16":
        return Palette(
            reset="\x1b[0m",
            bold="\x1b[1m",
            border="\x1b[90m",
            accent="\x1b[33m",
            accent_bold="\x1b[1;33m",
            accent_badge="\x1b[1;7;33m",
            ok="\x1b[32m",
            warn="\x1b[1;33m",
            info="\x1b[36m",
            err="\x1b[31m",
            ink="\x1b[37m",
            ink_bold="\x1b[1;37m",
            muted="\x1b[90m",
            header_bg="",
            row_bg="\x1b[7m",
            tab_active="\x1b[1;7;33m",
            tab_inactive="\x1b[90m",
        )
    return Palette(
        reset="\x1b[0m",
        bold="\x1b[1m",
        border="\x1b[38;2;74;71;65m",
        accent="\x1b[38;2;217;119;87m",
        accent_bold="\x1b[1;38;2;217;119;87m",
        accent_badge="\x1b[1;38;2;245;244;239;48;2;58;37;30m",
        ok="\x1b[38;2;108;184;137m",
        warn="\x1b[38;2;224;164;88m",
        info="\x1b[38;2;102;178;166m",
        err="\x1b[38;2;224;109;102m",
        ink="\x1b[38;2;245;244;239m",
        ink_bold="\x1b[1;38;2;245;244;239m",
        muted="\x1b[38;2;156;154;146m",
        header_bg="\x1b[48;2;25;24;23m",
        row_bg="\x1b[48;2;38;36;33m",
        tab_active="\x1b[1;38;2;245;244;239;48;2;58;37;30m",
        tab_inactive="\x1b[38;2;156;154;146m",
    )


def strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text)


def _char_width(ch: str) -> int:
    if unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def visible_len(text: str) -> int:
    return sum(_char_width(ch) for ch in strip_ansi(text))


def clip_plain(text: str, width: int) -> str:
    if width <= 0:
        return ""
    if visible_len(text) <= width:
        return text
    if width == 1:
        return "…"
    out: list[str] = []
    used = 0
    limit = width - 1
    for ch in text:
        cw = _char_width(ch)
        if used + cw > limit:
            break
        out.append(ch)
        used += cw
    return "".join(out) + "…"


def clip_ansi(text: str, width: int, reset: str = "") -> str:
    if width <= 0:
        return ""
    if visible_len(text) <= width:
        return text
    if width == 1:
        return "…" + reset
    out: list[str] = []
    used = 0
    limit = width - 1
    pos = 0
    has_ansi = False
    for match in _ANSI_RE.finditer(text):
        chunk = text[pos : match.start()]
        for ch in chunk:
            cw = _char_width(ch)
            if used + cw > limit:
                out.append("…")
                if has_ansi and reset:
                    out.append(reset)
                return "".join(out)
            out.append(ch)
            used += cw
        out.append(match.group(0))
        has_ansi = True
        pos = match.end()
    for ch in text[pos:]:
        cw = _char_width(ch)
        if used + cw > limit:
            out.append("…")
            if has_ansi and reset:
                out.append(reset)
            return "".join(out)
        out.append(ch)
        used += cw
    return "".join(out)


def _pad_ansi(text: str, width: int, pal: Palette, bg: str = "") -> str:
    clipped = clip_ansi(text, width, reset=pal.reset)
    pad = max(0, width - visible_len(clipped))
    if bg:
        patched = clipped.replace(pal.reset, pal.reset + bg) if pal.reset else clipped
        return f"{bg}{patched}{' ' * pad}{pal.reset}"
    return clipped + (" " * pad)


def _box_top(title: str, width: int, pal: Palette, title_style: str = "") -> str:
    inner = max(0, width - 2)
    if not title:
        return f"{pal.border}╭{'─' * inner}╮{pal.reset}"
    label = clip_plain(title, max(0, inner - 3))
    used = visible_len(label) + 3
    rem = max(0, inner - used)
    style = title_style or pal.accent_bold
    return f"{pal.border}╭─ {style}{label}{pal.reset}{pal.border} {'─' * rem}╮{pal.reset}"


def _box_bottom(width: int, pal: Palette) -> str:
    inner = max(0, width - 2)
    return f"{pal.border}╰{'─' * inner}╯{pal.reset}"


def _box_row(content: str, width: int, pal: Palette, bg: str = "") -> str:
    inner = max(0, width - 2)
    clipped = clip_ansi(content, max(0, inner - 1), reset=pal.reset) if inner > 2 else content
    body = _pad_ansi(clipped, inner, pal, bg=bg)
    return f"{pal.border}│{pal.reset}{body}{pal.border}│{pal.reset}"


def _split_row(left: str, right: str, inner: int, pal: Palette, bg: str = "") -> str:
    r_vis = visible_len(right)
    if r_vis == 0:
        return _pad_ansi(left, inner, pal, bg=bg)
    if r_vis + 2 >= inner:
        return _pad_ansi(right, inner, pal, bg=bg)
    left_max = inner - r_vis - 1
    l_clipped = clip_ansi(left, left_max, reset=pal.reset)
    gap = max(1, inner - visible_len(l_clipped) - r_vis)
    combined = f"{l_clipped}{' ' * gap}{right}"
    return _pad_ansi(combined, inner, pal, bg=bg)


def _status_parts(status: dict) -> dict[str, object]:
    git = status.get("git") if isinstance(status.get("git"), dict) else {}
    shell = status.get("shell") if isinstance(status.get("shell"), dict) else {}
    niri = status.get("niri") if isinstance(status.get("niri"), dict) else {}
    session = status.get("session") if isinstance(status.get("session"), dict) else {}
    journals = _journals_from_status(status)

    branch = str(git.get("branch") or "detached")
    sha = str(git.get("sha") or git.get("commit") or "")[:8]
    dirty = bool(git.get("dirty"))

    pid = shell.get("pid")
    running = bool(shell.get("running", pid is not None))
    ipc_raw = shell.get("ipc_ok", shell.get("ipc_ready", shell.get("ipc")))
    ipc_ok = bool(ipc_raw) if isinstance(ipc_raw, bool) else str(ipc_raw or "").lower() in ("ok", "ready", "true")
    pss_mb = shell.get("pss_mb")
    surface = str(shell.get("surface_style") or shell.get("surfaceStyle") or "glass")

    niri_ver_raw = niri.get("version")
    if isinstance(niri_ver_raw, (list, tuple)):
        niri_ver = ".".join(str(x) for x in niri_ver_raw[:2])
    else:
        niri_ver = str(niri_ver_raw) if niri_ver_raw else "not found"
    niri_valid = niri.get("valid", niri.get("config_valid"))
    stale_liquid = bool(niri.get("stale_liquid_blur"))
    blur_raw = niri.get("blur_synced", niri.get("glass_blur_synced", niri.get("blur_status")))
    if isinstance(blur_raw, bool):
        blur_synced = blur_raw
        blur_label = "blur synced" if blur_raw else "blur unsynced"
    elif isinstance(blur_raw, str) and blur_raw:
        low_blur = blur_raw.strip().lower()
        blur_synced = low_blur in ("synced", "ok", "true")
        blur_label = blur_raw if low_blur.startswith("blur") else f"blur {blur_raw}"
    else:
        blur_synced = False
        blur_label = "blur unknown"

    charge_raw = _extract_helper_status(status, "charge")
    vpn_raw = _extract_helper_status(status, "vpn")
    charge_label, charge_lvl = _normalize_helper_label(charge_raw)
    vpn_label, vpn_lvl = _normalize_helper_label(vpn_raw)

    wayland = bool(session.get("wayland") or session.get("wayland_display"))
    niri_sock = bool(session.get("niri_socket"))

    return {
        "branch": branch,
        "sha": sha,
        "dirty": dirty,
        "pid": pid,
        "running": running,
        "ipc_ok": ipc_ok,
        "pss_mb": pss_mb,
        "surface": surface,
        "niri_ver": niri_ver,
        "niri_valid": niri_valid,
        "stale_liquid": stale_liquid,
        "blur_synced": blur_synced,
        "blur_label": blur_label,
        "charge_label": charge_label,
        "charge_lvl": charge_lvl,
        "vpn_label": vpn_label,
        "vpn_lvl": vpn_lvl,
        "wayland": wayland,
        "niri_sock": niri_sock,
        "journal_count": len(journals),
    }


def _level_color(pal: Palette, level: str) -> str:
    return {
        "ok": pal.ok,
        "warn": pal.warn,
        "err": pal.err,
        "info": pal.info,
        "accent": pal.accent,
    }.get(level, pal.muted)


def _render_header(state: TuiState, width: int, pal: Palette) -> list[str]:
    info = _status_parts(state.status)
    inner = max(0, width - 2)
    bg = pal.header_bg

    git_tag = clip_plain(
        f"{info['branch']}@{info['sha']}" if info["sha"] else str(info["branch"]),
        max(12, min(28, width // 3)),
    )
    git_state = f"{pal.warn}dirty{pal.reset}" if info["dirty"] else f"{pal.ok}clean{pal.reset}"
    row1_left = f" {pal.accent_bold}LME SHELL CONSOLE{pal.reset} {pal.muted}· Fedora + Niri + Quickshell{pal.reset}"
    row1_right = f"{pal.info}{git_tag}{pal.reset} {pal.muted}·{pal.reset} {git_state} "

    if info["running"] and info["pid"]:
        ipc_txt = f"{pal.ok}IPC ok{pal.reset}" if info["ipc_ok"] else f"{pal.warn}IPC --{pal.reset}"
        pss_txt = f" · {info['pss_mb']:.1f} MB" if isinstance(info["pss_mb"], (int, float)) else ""
        shell_seg = (
            f" {pal.muted}Shell{pal.reset} {pal.ok}●{pal.reset} "
            f"{pal.ink}PID {info['pid']}{pal.reset} {pal.muted}·{pal.reset} {ipc_txt}"
            f"{pal.muted}{pss_txt} · {info['surface']}{pal.reset}"
        )
    else:
        shell_seg = (
            f" {pal.muted}Shell{pal.reset} {pal.muted}○ stopped · {info['surface']}{pal.reset}"
        )

    if info["niri_valid"] is True:
        val_txt = f"{pal.ok}valid{pal.reset}"
    elif info["niri_valid"] is False:
        val_txt = f"{pal.err}invalid{pal.reset}"
    else:
        val_txt = f"{pal.muted}unchecked{pal.reset}"

    if info["stale_liquid"]:
        blur_txt = f"{pal.warn}stale liquid-blur!{pal.reset}"
    elif info["blur_synced"]:
        blur_txt = f"{pal.ok}{info['blur_label']}{pal.reset}"
    else:
        blur_txt = f"{pal.muted}{info['blur_label']}{pal.reset}"

    niri_seg = f"{pal.muted}Niri{pal.reset} {pal.ink}{info['niri_ver']}{pal.reset} {pal.muted}·{pal.reset} {val_txt} {pal.muted}·{pal.reset} {blur_txt} "

    c_col = _level_color(pal, str(info["charge_lvl"]))
    v_col = _level_color(pal, str(info["vpn_lvl"]))
    helper_seg = (
        f" {pal.muted}Helpers{pal.reset} "
        f"{pal.muted}charge:{pal.reset}{c_col}{info['charge_label']}{pal.reset} "
        f"{pal.muted}vpn:{pal.reset}{v_col}{info['vpn_label']}{pal.reset}"
    )
    sess_txt = "Wayland + niri" if (info["wayland"] and info["niri_sock"]) else ("Wayland" if info["wayland"] else "headless/TTY")
    j_count = int(info["journal_count"])
    j_word = "journal" if j_count == 1 else "journals"
    sess_seg = f"{pal.muted}Session {sess_txt} · {j_count} {j_word}{pal.reset} "

    return [
        _box_top("", width, pal),
        f"{pal.border}│{pal.reset}{_split_row(row1_left, row1_right, inner, pal, bg=bg)}{pal.border}│{pal.reset}",
        f"{pal.border}│{pal.reset}{_split_row(shell_seg, niri_seg, inner, pal, bg=bg)}{pal.border}│{pal.reset}",
        f"{pal.border}│{pal.reset}{_split_row(helper_seg, sess_seg, inner, pal, bg=bg)}{pal.border}│{pal.reset}",
        _box_bottom(width, pal),
    ]


def _render_tabs(state: TuiState, width: int, pal: Palette) -> list[str]:
    pieces: list[str] = [" "]
    compact = width < 82
    short_names = ("Setup", "Shell", "Debug", "Dev/CI")
    for idx, tab in enumerate(TABS):
        title = short_names[idx] if compact else tab.title
        label = f"{idx + 1} {title}"
        if idx == state.tab_index and state.mode == "menu":
            if pal.tab_active:
                pieces.append(f"{pal.tab_active} {label} {pal.reset}")
            else:
                pieces.append(f"[{label}]")
        else:
            pieces.append(f"{pal.tab_inactive} {label} {pal.reset}")
        if idx < len(TABS) - 1:
            pieces.append(" ")
    tab_line = clip_ansi("".join(pieces), width, reset=pal.reset)
    return [tab_line]


def _item_badge(state: TuiState, item: MenuItem, pal: Palette) -> str:
    info = _status_parts(state.status)
    if item.id == "dry_run":
        return f"{pal.ok}zero writes{pal.reset} "
    if item.id == "apply_deploy":
        return f"{pal.accent}[y/N]{pal.reset} "
    if item.id == "configure_options":
        active = []
        if state.options.skip_packages:
            active.append("skip-pkg")
        if state.options.copr:
            active.append("copr")
        if state.options.start:
            active.append("start")
        if state.options.charge_helper:
            active.append("charge")
        if state.options.vpn_helper:
            active.append("vpn")
        summary = " · ".join(active[:3]) if active else "defaults"
        return f"{pal.info}{summary}{pal.reset} "
    if item.id == "update_shell":
        if info["dirty"]:
            return f"{pal.warn}dirty tree{pal.reset} "
        return f"{pal.accent}[y/N]{pal.reset} "
    if item.id == "sync_blur":
        if info["stale_liquid"]:
            return f"{pal.warn}stale liquid-blur{pal.reset} "
        if info["blur_synced"]:
            return f"{pal.ok}synced{pal.reset} "
        return f"{pal.muted}sync{pal.reset} "
    if item.id == "manage_helpers":
        drifted = sum(1 for lvl in (info["charge_lvl"], info["vpn_lvl"]) if lvl == "warn")
        if drifted:
            return f"{pal.warn}{drifted} drifted{pal.reset} "
        return f"{pal.muted}charge · vpn{pal.reset} "
    if item.id == "rollback_journal":
        count = int(info["journal_count"])
        return f"{pal.info}{count} saved{pal.reset} " if count else f"{pal.muted}none{pal.reset} "
    if item.id == "restart_shell":
        return f"{pal.ok}running{pal.reset} " if info["running"] else f"{pal.muted}stopped{pal.reset} "
    if item.id == "stop_shell":
        return f"{pal.warn}PID {info['pid']}{pal.reset} " if info["running"] and info["pid"] else f"{pal.muted}idle{pal.reset} "
    if item.id == "export_bundle":
        return f"{pal.info}0600 redacted{pal.reset} "
    return ""


def _slice_window(total: int, selected: int, capacity: int) -> tuple[int, int]:
    if total <= capacity or capacity <= 0:
        return 0, total
    half = capacity // 2
    start = max(0, min(selected - half, total - capacity))
    return start, start + capacity


def _display_cmd(repo: Path, argv: list[str]) -> str:
    if argv and argv[0] == str(Path(repo) / "deploy.sh"):
        return shlex.join(["./deploy.sh", *argv[1:]])
    return shlex.join(argv)


def _render_menu_body(state: TuiState, width: int, body_height: int, pal: Palette) -> list[str]:
    tab = state.current_tab
    inner = max(0, width - 2)
    inner_rows = max(3, body_height - 2)
    footer_lines: list[str] = []
    if tab.id == "setup":
        cmd = _display_cmd(state.repo, build_deploy_argv(state.repo, state.options, install=True))
        footer_lines.append(
            _box_row(f" {pal.muted}Deploy cmd:{pal.reset} {pal.info}{cmd}{pal.reset}", width, pal)
        )

    list_capacity = max(1, inner_rows - len(footer_lines))
    selected = state.selected_item_index
    item_slots = max(1, list_capacity - 1)
    start, end = _slice_window(len(tab.items), selected, item_slots)

    rows: list[str] = []
    for idx in range(start, end):
        item = tab.items[idx]
        is_sel = idx == selected
        badge = _item_badge(state, item, pal)
        if is_sel:
            left = f" {pal.accent_bold}▸ {idx + 1}. {item.label}{pal.reset}"
            rows.append(
                f"{pal.border}│{pal.reset}{_split_row(left, badge, inner, pal, bg=pal.row_bg)}{pal.border}│{pal.reset}"
            )
            if len(rows) < list_capacity:
                desc = f"      {pal.muted}{item.description}{pal.reset}"
                rows.append(_box_row(desc, width, pal))
        else:
            left = f"   {pal.muted}{idx + 1}.{pal.reset} {pal.ink}{item.label}{pal.reset}"
            rows.append(
                f"{pal.border}│{pal.reset}{_split_row(left, badge, inner, pal)}{pal.border}│{pal.reset}"
            )

    while len(rows) < list_capacity:
        rows.append(_box_row("", width, pal))
    rows = rows[:list_capacity]
    return [_box_top(tab.title, width, pal), *rows, *footer_lines, _box_bottom(width, pal)]


def _render_options_body(state: TuiState, width: int, body_height: int, pal: Palette) -> list[str]:
    inner = max(0, width - 2)
    inner_rows = max(4, body_height - 2)
    dry_cmd = _display_cmd(state.repo, build_deploy_argv(state.repo, state.options, install=False))
    ins_cmd = _display_cmd(state.repo, build_deploy_argv(state.repo, state.options, install=True))
    preview_rows = [
        _box_row(f" {pal.muted}Dry-run:{pal.reset} {pal.ok}{dry_cmd}{pal.reset}", width, pal),
        _box_row(f" {pal.muted}Install:{pal.reset} {pal.accent}{ins_cmd}{pal.reset}", width, pal),
    ]
    list_capacity = max(1, inner_rows - len(preview_rows))
    start, end = _slice_window(len(OPTION_FIELDS), state.sub_index, list_capacity)

    rows: list[str] = []
    for idx in range(start, end):
        field_name, label, flag_text = OPTION_FIELDS[idx]
        is_sel = idx == state.sub_index
        cursor = f"{pal.accent_bold}▸{pal.reset}" if is_sel else " "
        if field_name == "jobs":
            val_str = f"{pal.accent_bold}[← {state.options.jobs:2d} →]{pal.reset}"
        else:
            enabled = bool(getattr(state.options, field_name))
            val_str = f"{pal.ok}[x]{pal.reset}" if enabled else f"{pal.muted}[ ]{pal.reset}"
        left = f" {cursor} {val_str} {pal.ink_bold if is_sel else pal.ink}{label}{pal.reset}"
        right = f"{pal.muted}{flag_text}{pal.reset} "
        bg = pal.row_bg if is_sel else ""
        rows.append(
            f"{pal.border}│{pal.reset}{_split_row(left, right, inner, pal, bg=bg)}{pal.border}│{pal.reset}"
        )

    while len(rows) < list_capacity:
        rows.append(_box_row("", width, pal))
    return [
        _box_top("Deploy Options", width, pal),
        *rows[:list_capacity],
        *preview_rows,
        _box_bottom(width, pal),
    ]


def _render_helpers_body(state: TuiState, width: int, body_height: int, pal: Palette) -> list[str]:
    info = _status_parts(state.status)
    inner = max(0, width - 2)
    inner_rows = max(4, body_height - 2)
    c_col = _level_color(pal, str(info["charge_lvl"]))
    v_col = _level_color(pal, str(info["vpn_lvl"]))
    status_row = _box_row(
        f" {pal.ink}lme-shell-charge:{pal.reset} {c_col}{info['charge_label']}{pal.reset}   "
        f"{pal.ink}lme-shell-vpn:{pal.reset} {v_col}{info['vpn_label']}{pal.reset}",
        width,
        pal,
    )
    list_capacity = max(1, inner_rows - 1)
    start, end = _slice_window(len(HELPER_ACTIONS), state.sub_index, max(1, list_capacity - 1))

    rows: list[str] = [status_row]
    for idx in range(start, end):
        act = HELPER_ACTIONS[idx]
        is_sel = idx == state.sub_index
        badge = f"{pal.accent}[y/N]{pal.reset} " if act.confirm else f"{pal.ok}preview{pal.reset} "
        if is_sel:
            left = f" {pal.accent_bold}▸ {act.label}{pal.reset}"
            rows.append(
                f"{pal.border}│{pal.reset}{_split_row(left, badge, inner, pal, bg=pal.row_bg)}{pal.border}│{pal.reset}"
            )
            if len(rows) < inner_rows:
                rows.append(_box_row(f"     {pal.muted}{act.description}{pal.reset}", width, pal))
        else:
            left = f"   {pal.ink}{act.label}{pal.reset}"
            rows.append(
                f"{pal.border}│{pal.reset}{_split_row(left, badge, inner, pal)}{pal.border}│{pal.reset}"
            )

    while len(rows) < inner_rows:
        rows.append(_box_row("", width, pal))
    return [_box_top("Privileged Helpers (Charge / VPN)", width, pal), *rows[:inner_rows], _box_bottom(width, pal)]


def _render_journals_body(state: TuiState, width: int, body_height: int, pal: Palette) -> list[str]:
    inner = max(0, width - 2)
    inner_rows = max(3, body_height - 2)
    journals = _journals_from_status(state.status)
    rows: list[str] = []
    if not journals:
        rows.append(_box_row(f" {pal.muted}No deployment journals recorded yet.{pal.reset}", width, pal))
    else:
        sel = max(0, min(len(journals) - 1, state.sub_index))
        start, end = _slice_window(len(journals), sel, max(1, inner_rows - 1))
        for idx in range(start, end):
            entry = journals[idx]
            is_sel = idx == sel
            name = str(entry.get("name") or Path(str(entry.get("path") or "")).name)
            st = str(entry.get("status") or "unknown")
            st_col = pal.ok if st == "complete" else (pal.info if st == "rolled-back" else pal.warn)
            diff_tag = f"{pal.muted}[d diff]{pal.reset} " if entry.get("has_diff") else ""
            right = f"{diff_tag}{st_col}{st}{pal.reset} "
            prefix = f"{pal.accent_bold}▸{pal.reset}" if is_sel else " "
            left = f" {prefix} {pal.ink_bold if is_sel else pal.ink}{name}{pal.reset}"
            bg = pal.row_bg if is_sel else ""
            rows.append(
                f"{pal.border}│{pal.reset}{_split_row(left, right, inner, pal, bg=bg)}{pal.border}│{pal.reset}"
            )
            if is_sel and len(rows) < inner_rows:
                summary = str(entry.get("summary") or entry.get("path") or "")
                rows.append(_box_row(f"     {pal.muted}{summary}{pal.reset}", width, pal))

    while len(rows) < inner_rows:
        rows.append(_box_row("", width, pal))
    return [_box_top("Rollback Deployment Journal", width, pal), *rows[:inner_rows], _box_bottom(width, pal)]


def _render_confirm_body(state: TuiState, width: int, body_height: int, pal: Palette) -> list[str]:
    inner_rows = max(5, body_height - 2)
    prompt = state.confirm
    title = prompt.title if prompt else "Confirm action"
    cmd = prompt.command_preview if prompt else ""
    detail = prompt.detail if prompt else ""

    rows = [
        _box_row("", width, pal),
        _box_row(f" {pal.accent_bold}Action:{pal.reset}  {pal.ink_bold}{title}{pal.reset}", width, pal),
        _box_row(f" {pal.muted}Command:{pal.reset} {pal.info}{cmd}{pal.reset}", width, pal),
        _box_row(f" {pal.warn}{detail}{pal.reset}", width, pal),
        _box_row("", width, pal),
        _box_row(
            f" {pal.accent_badge} Proceed? [y/N] {pal.reset}  {pal.muted}Press y to execute, Enter/Esc/n to cancel{pal.reset}",
            width,
            pal,
        ),
    ]
    while len(rows) < inner_rows:
        rows.append(_box_row("", width, pal))
    return [_box_top("Confirmation Required", width, pal, title_style=pal.warn), *rows[:inner_rows], _box_bottom(width, pal)]


def _render_text_body(state: TuiState, width: int, body_height: int, pal: Palette) -> list[str]:
    inner_rows = max(3, body_height - 2)
    lines = state.text_lines or ["(empty)"]
    total = len(lines)
    scroll = max(0, min(state.text_scroll, max(0, total - 1)))
    end = min(total, scroll + inner_rows)
    title = f"{state.text_title} ({scroll + 1}-{end}/{total})"

    rows = [
        _box_row(f" {pal.ink}{line}{pal.reset}", width, pal)
        for line in lines[scroll:end]
    ]
    while len(rows) < inner_rows:
        rows.append(_box_row("", width, pal))
    return [_box_top(title, width, pal), *rows[:inner_rows], _box_bottom(width, pal)]


def _footer_hints(mode: str) -> str:
    if mode == "options":
        return "↑/↓ move · Space/Enter toggle · ←/→ jobs · Esc/q back"
    if mode == "helpers":
        return "↑/↓ move · Enter run · r refresh · Esc/q back"
    if mode == "journals":
        return "↑/↓ move · d diff · Enter rollback [y/N] · r refresh · Esc back"
    if mode == "confirm":
        return "y confirm · n / Enter / Esc cancel"
    if mode == "text":
        return "↑/↓ scroll · PgUp/PgDn page · g/G top/end · Esc/q/Enter back"
    return "↑/↓ move · ←/→ Tab · 1-4 jump · Enter run · r refresh · q quit"


def render_frame(
    state: TuiState,
    width: int,
    height: int,
    color: bool | str = True,
) -> str:
    cols = max(40, int(width))
    rows_total = max(14, int(height))
    if color is False or color == "none":
        mode = "none"
    elif color == "ansi16":
        mode = "ansi16"
    elif color == "truecolor":
        mode = "truecolor"
    else:
        mode = detect_color_mode()
        if mode == "none" and color is True:
            mode = "none"
        elif color is True and mode == "ansi16":
            mode = "truecolor"
    pal = _palette(mode)

    header = _render_header(state, cols, pal)
    tabs = _render_tabs(state, cols, pal)

    footer: list[str] = []
    if state.notice:
        n_col = _level_color(pal, state.notice_level)
        footer.append(clip_ansi(f" {n_col}{state.notice}{pal.reset}", cols, reset=pal.reset))
    footer.append(clip_ansi(f" {pal.muted}{_footer_hints(state.mode)}{pal.reset}", cols, reset=pal.reset))

    body_height = max(5, rows_total - len(header) - len(tabs) - len(footer))
    if state.mode == "options":
        body = _render_options_body(state, cols, body_height, pal)
    elif state.mode == "helpers":
        body = _render_helpers_body(state, cols, body_height, pal)
    elif state.mode == "journals":
        body = _render_journals_body(state, cols, body_height, pal)
    elif state.mode == "confirm":
        body = _render_confirm_body(state, cols, body_height, pal)
    elif state.mode == "text":
        body = _render_text_body(state, cols, body_height, pal)
    else:
        body = _render_menu_body(state, cols, body_height, pal)

    all_lines = [*header, *tabs, *body, *footer][:rows_total]
    return "\n".join(clip_ansi(line, cols, reset=pal.reset) for line in all_lines)


def _load_diag():
    import deploy_diag

    return deploy_diag


def _resolve_qs_binary(status: dict, data_dir: Path) -> str | None:
    qs_info = status.get("quickshell") if isinstance(status.get("quickshell"), dict) else {}
    for candidate in (
        qs_info.get("binary"),
        qs_info.get("path"),
        os.environ.get("LME_QS_BINARY"),
        str(data_dir / "lme-shell/deployment/bin/quickshell"),
        shutil.which("quickshell"),
        shutil.which("qs"),
    ):
        if candidate and Path(str(candidate)).is_file():
            return str(candidate)
    return None


def _resolve_shell_command(status: dict) -> Path:
    session = status.get("session") if isinstance(status.get("session"), dict) else {}
    for candidate in (session.get("command"), session.get("wrapper")):
        if candidate:
            return Path(str(candidate))
    return Path.home() / ".local/bin/lme-shell"


def _niri_config_path(config_dir: Path, options: DeployOptions) -> Path:
    if options.niri_config:
        return Path(options.niri_config).expanduser()
    env_cfg = os.environ.get("NIRI_CONFIG")
    if env_cfg:
        return Path(env_cfg).expanduser()
    return config_dir / "niri/config.kdl"


def _set_tui_termios(fd: int) -> None:
    attrs = termios.tcgetattr(fd)
    attrs[0] &= ~(termios.IXON | termios.ICRNL)
    attrs[3] &= ~(termios.ECHO | termios.ICANON | termios.ISIG | termios.IEXTEN)
    attrs[6][termios.VMIN] = 1
    attrs[6][termios.VTIME] = 0
    termios.tcsetattr(fd, termios.TCSADRAIN, attrs)


def _enter_alt_screen(out) -> None:
    out.write("\x1b[?1049h\x1b[?25l\x1b[2J\x1b[H")
    out.flush()


def _leave_alt_screen(out) -> None:
    out.write("\x1b[?25h\x1b[?1049l")
    out.flush()


def _read_key_from_fd(fd: int, resized_flag: list[bool]) -> str:
    while True:
        if resized_flag[0]:
            resized_flag[0] = False
            return "resize"
        try:
            ready, _, _ = select.select([fd], [], [], 0.25)
        except InterruptedError:
            continue
        except OSError as exc:
            if exc.errno == errno.EINTR:
                continue
            return "ctrl_d"
        if not ready:
            continue
        try:
            first = os.read(fd, 1)
        except InterruptedError:
            continue
        except OSError as exc:
            if exc.errno == errno.EINTR:
                continue
            return "ctrl_d"
        if not first:
            return "ctrl_d"
        buf = bytearray(first)
        if first == b"\x1b":
            for _ in range(7):
                try:
                    more, _, _ = select.select([fd], [], [], 0.03)
                except (InterruptedError, OSError):
                    break
                if not more:
                    break
                try:
                    nxt = os.read(fd, 1)
                except (InterruptedError, OSError):
                    break
                if not nxt:
                    break
                buf.extend(nxt)
                if len(buf) >= 3 and buf[1] == ord("[") and 0x40 <= nxt[0] <= 0x7E:
                    break
                if len(buf) >= 3 and buf[1] == ord("O"):
                    break
        return parse_key(bytes(buf))


def _run_handoff(
    fd: int,
    saved_termios: list,
    out,
    title: str,
    runner,
    pal: Palette,
) -> int:
    termios.tcsetattr(fd, termios.TCSADRAIN, saved_termios)
    _leave_alt_screen(out)
    rc = 0
    try:
        out.write(f"\n{pal.accent_bold}══ {title} ══{pal.reset}\n")
        out.flush()
        rc = int(runner())
        if rc == 0:
            out.write(f"\n{pal.ok}Completed (exit 0).{pal.reset}\n")
        else:
            out.write(f"\n{pal.warn}Exited with status {rc}.{pal.reset}\n")
    except KeyboardInterrupt:
        rc = 130
        out.write(f"\n{pal.warn}Interrupted — returning to LME Shell Console.{pal.reset}\n")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        rc = 1
        out.write(f"\n{pal.err}Error: {exc}{pal.reset}\n")
    out.flush()
    try:
        input("Press Enter to return to LME Shell Console...")
    except (EOFError, KeyboardInterrupt):
        pass
    _enter_alt_screen(out)
    _set_tui_termios(fd)
    return rc


def _run_subprocess_tty(argv: list[str], cwd: Path, pal: Palette) -> int:
    print(f"{pal.muted}$ {shlex.join(argv)}{pal.reset}", flush=True)
    result = subprocess.run(argv, cwd=str(cwd), check=False)
    return result.returncode


def _run_update_flow(repo: Path, redeploy_argv: list[str], pal: Palette) -> int:
    dirty = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain=v1", "--untracked-files=normal"],
        capture_output=True,
        text=True,
        check=False,
    )
    if dirty.returncode != 0:
        print(f"{pal.err}Unable to check git status: {dirty.stderr.strip()}{pal.reset}")
        return dirty.returncode or 1
    if dirty.stdout.strip():
        print(f"{pal.warn}Refusing update: working tree has uncommitted changes.{pal.reset}")
        print(dirty.stdout.rstrip())
        return 1
    pull_rc = _run_subprocess_tty(["git", "-C", str(repo), "pull", "--ff-only"], repo, pal)
    if pull_rc != 0:
        return pull_rc
    return _run_subprocess_tty(redeploy_argv, repo, pal)


def _format_niri_inspection(config_dir: Path, niri_cfg: Path) -> str:
    lines: list[str] = [f"Niri config: {niri_cfg}"]
    niri_bin = shutil.which("niri")
    if niri_bin:
        res = subprocess.run(
            [niri_bin, "validate", "--config", str(niri_cfg)],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        lines.append(f"niri validate exit: {res.returncode}")
        output = (res.stdout + res.stderr).strip()
        if output:
            lines.append(output)
    else:
        lines.append("niri binary not found in PATH.")

    glass_path = config_dir / "lme-shell/glass-blur.kdl"
    lines.append("")
    lines.append(f"Glass blur file: {glass_path}")
    if glass_path.is_file():
        lines.append(glass_path.read_text(encoding="utf-8", errors="replace").rstrip())
    else:
        lines.append("(absent)")

    stale_path = config_dir / "lme-shell/liquid-blur.kdl"
    lines.append("")
    lines.append(f"Legacy liquid-blur.kdl: {'PRESENT (stale)' if stale_path.exists() or stale_path.is_symlink() else 'absent (clean)'}")
    return "\n".join(lines)


def _format_prefs_summary(repo: Path) -> str:
    res = subprocess.run(
        [sys.executable, str(repo / "scripts/prefs_store.py"), "--read"],
        cwd=str(repo),
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if res.returncode != 0:
        return f"prefs_store.py failed (exit {res.returncode}):\n{(res.stderr or res.stdout).strip()}"
    try:
        doc = json.loads(res.stdout)
    except ValueError:
        return res.stdout.strip() or "(invalid JSON)"
    prefs = doc.get("preferences") if isinstance(doc, dict) else {}
    if not isinstance(prefs, dict):
        return json.dumps(doc, indent=2)
    keys = (
        "surfaceStyle",
        "themeMode",
        "palettePreset",
        "paletteScheme",
        "wallpaperPaletteAuto",
        "motionPreset",
        "language",
        "barPosition",
        "glass",
    )
    lines = [f"Settings path: {doc.get('path', 'default')}"]
    for key in keys:
        if key in prefs:
            val = prefs[key]
            formatted = json.dumps(val, indent=2) if isinstance(val, (dict, list)) else str(val)
            lines.append(f"{key}: {formatted}")
    return "\n".join(lines)


def _execute_effect(
    state: TuiState,
    effect: Effect,
    *,
    fd: int,
    saved_termios: list,
    out,
    config_dir: Path,
    data_dir: Path,
    state_dir: Path,
    pal: Palette,
) -> bool:
    diag = _load_diag()
    niri_cfg = _niri_config_path(config_dir, state.options)

    def refresh() -> None:
        state.status = diag.collect_status(
            state.repo,
            config_dir,
            data_dir,
            state_dir,
            niri_config=niri_cfg if state.options.niri_config else None,
        )

    if effect.kind == "quit":
        return False
    if effect.kind == "refresh":
        refresh()
        state.set_notice("Status refreshed.", "ok")
        return True
    if effect.kind == "view_diff":
        jpath = Path(str(effect.payload.get("path") or ""))
        diff_file = jpath / "changes.diff"
        name = str(effect.payload.get("name") or jpath.name)
        if diff_file.is_file():
            content = diff_file.read_text(encoding="utf-8", errors="replace").strip() or "(empty diff)"
        else:
            content = f"No changes.diff found in {jpath}"
        state.open_text(f"Diff: {name}", content, return_mode="journals")
        return True

    aid = effect.action_id
    if aid in ("dry_run", "apply_deploy", "rollback_journal") or aid.startswith("helper:"):
        argv = [str(x) for x in effect.payload.get("argv", [])]
        rc = _run_handoff(
            fd,
            saved_termios,
            out,
            aid.replace("_", " ").replace(":", " "),
            lambda: _run_subprocess_tty(argv, state.repo, pal),
            pal,
        )
        refresh()
        state.set_notice(f"Finished {aid} (exit {rc}).", "ok" if rc == 0 else "warn")
        return True

    if aid == "update_shell":
        redeploy_argv = [str(x) for x in effect.payload.get("redeploy_argv", [])]
        rc = _run_handoff(
            fd,
            saved_termios,
            out,
            "Update shell (git pull + redeploy)",
            lambda: _run_update_flow(state.repo, redeploy_argv, pal),
            pal,
        )
        refresh()
        state.set_notice(f"Update finished (exit {rc}).", "ok" if rc == 0 else "warn")
        return True

    if aid == "sync_blur":
        ok, msg = diag.sync_glass_blur(config_dir)
        report = f"Sync result: {'OK' if ok else 'FAILED'} — {msg}\n\n" + _format_niri_inspection(
            config_dir, niri_cfg
        )
        refresh()
        state.open_text("Glass Blur Sync & Niri Validate", report, return_mode="menu")
        state.set_notice("Glass blur synced." if ok else msg, "ok" if ok else "warn")
        return True

    if aid == "restart_shell":
        command = _resolve_shell_command(state.status)
        qs_bin = _resolve_qs_binary(state.status, data_dir)
        ok, msg = diag.restart_shell(command, qs_bin)
        refresh()
        state.open_text("Start / Restart Live Shell", f"{'OK' if ok else 'FAILED'}\n\n{msg}", return_mode="menu")
        state.set_notice("Shell restarted." if ok else msg, "ok" if ok else "err")
        return True

    if aid == "stop_shell":
        ok, msg = diag.stop_shell()
        refresh()
        state.set_notice(msg, "ok" if ok else "warn")
        return True

    if aid == "view_logs_all":
        pid = state.status.get("shell", {}).get("pid") if isinstance(state.status.get("shell"), dict) else None
        text = diag.read_shell_logs(state_dir, pid=pid, errors_only=False, lines=120)
        state.open_text("Recent Shell Logs", text, return_mode="menu")
        return True

    if aid == "view_logs_errors":
        pid = state.status.get("shell", {}).get("pid") if isinstance(state.status.get("shell"), dict) else None
        text = diag.read_shell_logs(state_dir, pid=pid, errors_only=True, lines=120)
        state.open_text("Shell Warnings & Errors", text, return_mode="menu")
        return True

    if aid == "follow_logs":
        log_file = state_dir / "lme-shell/log/lme-shell.log"
        if log_file.is_file():
            argv = ["tail", "-n", "40", "-f", str(log_file)]
        elif shutil.which("journalctl"):
            argv = ["journalctl", "--user", "-f", "-n", "40", "-g", "quickshell|lme-shell"]
        else:
            state.open_text("Follow Live Logs", f"Log file not found: {log_file}", return_mode="menu")
            return True
        _run_handoff(
            fd,
            saved_termios,
            out,
            "Follow Live Shell Logs (Ctrl+C to return)",
            lambda: _run_subprocess_tty(argv, state.repo, pal),
            pal,
        )
        refresh()
        return True

    if aid == "inspect_ipc":
        qs_bin = _resolve_qs_binary(state.status, data_dir)
        summary = diag.query_ipc_summary(qs_bin)
        state.open_text("Live IPC Endpoints", summary, return_mode="menu")
        return True

    if aid == "validate_niri":
        report = _format_niri_inspection(config_dir, niri_cfg)
        state.open_text("Niri Config & Blur Inspection", report, return_mode="menu")
        return True

    if aid == "inspect_prefs":
        state.open_text("Preferences & Theme State", _format_prefs_summary(state.repo), return_mode="menu")
        return True

    if aid == "export_bundle":
        dest = diag.export_diagnostic_bundle(state.repo, config_dir, data_dir, state_dir)
        size = dest.stat().st_size if dest.is_file() else 0
        mode_oct = oct(dest.stat().st_mode & 0o777) if dest.is_file() else "unknown"
        text = (
            f"Exported redacted diagnostic bundle:\n"
            f"  Path:        {dest}\n"
            f"  Permissions: {mode_oct}\n"
            f"  Size:        {size} bytes\n\n"
            f"Sensitive tokens, keys, and passwords were redacted before writing."
        )
        state.open_text("Diagnostic Bundle Exported", text, return_mode="menu")
        state.set_notice(f"Bundle saved: {dest}", "ok")
        return True

    direct_commands: dict[str, tuple[str, list[str]]] = {
        "preview_shell": ("Preview Window (--preview)", [str(state.repo / "scripts/start.sh"), "--preview"]),
        "open_settings": ("LME Shell Settings", [str(state.repo / "scripts/settings.sh")]),
        "build_shaders": ("Rebuild Qt6 Shaders", [str(state.repo / "scripts/build-shaders.sh")]),
        "run_doctor": ("Runtime Doctor", [str(state.repo / "scripts/doctor.sh")]),
        "memory_report": (
            "Memory & Process Inventory",
            [sys.executable, str(state.repo / "scripts/memory_report.py"), "--label", "tui-check"],
        ),
        "run_check": ("Full Check Suite", [str(state.repo / "scripts/check.sh")]),
        "run_qmllint": ("QML Lint Ratchet", [str(state.repo / "ci/fedora_qmllint.sh")]),
        "run_mutations": ("Mutation Gate", [sys.executable, str(state.repo / "ci/check_mutations.py")]),
        "run_dryrun_contract": (
            "Deploy Dry-Run Contract",
            [str(state.repo / "ci/test_deploy_dryrun.sh")],
        ),
    }
    if aid in direct_commands:
        title, argv = direct_commands[aid]
        rc = _run_handoff(
            fd,
            saved_termios,
            out,
            title,
            lambda: _run_subprocess_tty(argv, state.repo, pal),
            pal,
        )
        refresh()
        state.set_notice(f"{title}: exit {rc}.", "ok" if rc == 0 else "warn")
        return True

    state.set_notice(f"Unknown action: {aid}", "warn")
    return True


def run_tui(repo: Path, args: object | None = None) -> int:
    repo = Path(repo).resolve()
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("Interactive TUI requires a TTY. Use --status or --dry-run in non-interactive shells.", file=sys.stderr)
        return 1

    diag = _load_diag()
    config_dir, data_dir, state_dir = diag.default_dirs()
    niri_arg = getattr(args, "niri_config", None) if args is not None else None
    status = diag.collect_status(repo, config_dir, data_dir, state_dir, niri_config=niri_arg)
    options = DeployOptions.from_environment(status=status, args=args)
    state = TuiState(repo=repo, status=status, options=options)

    color_mode = detect_color_mode()
    pal = _palette(color_mode)
    fd = sys.stdin.fileno()
    out = sys.stdout
    saved_termios = termios.tcgetattr(fd)
    resized = [False]

    def _on_winch(_signum, _frame) -> None:
        resized[0] = True

    old_winch = signal.getsignal(signal.SIGWINCH)
    signal.signal(signal.SIGWINCH, _on_winch)
    try:
        _enter_alt_screen(out)
        _set_tui_termios(fd)
        while True:
            term_size = shutil.get_terminal_size((80, 24))
            frame = render_frame(state, term_size.columns, term_size.lines, color=color_mode)
            out.write("\x1b[H" + frame.replace("\n", "\r\n") + "\x1b[J")
            out.flush()
            key = _read_key_from_fd(fd, resized)
            effect = handle_key(state, key)
            if effect is None:
                continue
            keep_going = _execute_effect(
                state,
                effect,
                fd=fd,
                saved_termios=saved_termios,
                out=out,
                config_dir=config_dir,
                data_dir=data_dir,
                state_dir=state_dir,
                pal=pal,
            )
            if not keep_going:
                break
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        signal.signal(signal.SIGWINCH, old_winch)
        try:
            termios.tcsetattr(fd, termios.TCSADRAIN, saved_termios)
        except termios.error:
            pass
        _leave_alt_screen(out)


if __name__ == "__main__":
    raise SystemExit(run_tui(ROOT))
