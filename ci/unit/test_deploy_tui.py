# SPDX-License-Identifier: AGPL-3.0-or-later
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pty
import select
import stat
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import deploy_diag
import deploy_niri
import deploy_tui


def _sample_status(**overrides) -> dict:
    base = {
        "git": {"branch": "feat/deploy-aio-tui", "sha": "a1b2c3d4", "dirty": False},
        "shell": {
            "running": True,
            "pid": 4812,
            "ipc_ok": True,
            "pss_mb": 184.2,
            "surface_style": "glass",
            "surface_detail": "crystal (dark)",
            "prefs_corrupt": False,
        },
        "niri": {
            "version": "26.04",
            "config_path": "/tmp/niri/config.kdl",
            "config_valid": True,
            "config_error": "",
            "blur_status": "synced",
            "stale_liquid_blur": False,
        },
        "quickshell": {"binary": "/usr/bin/quickshell", "version": "0.3.2"},
        "session": {"wayland": True, "niri_socket": True, "dbus": True},
        "helpers": {"charge": "synced", "vpn": "drifted"},
        "journals": [
            {
                "name": "20261231T120000.000000Z-200",
                "path": Path("/tmp/journals/20261231T120000.000000Z-200"),
                "status": "complete",
                "has_diff": True,
                "summary": "4 file changes",
            },
            {
                "name": "20261230T090000.000000Z-100",
                "path": Path("/tmp/journals/20261230T090000.000000Z-100"),
                "status": "rolled-back",
                "has_diff": False,
                "summary": "rolled-back (2 file changes)",
            },
        ],
    }
    base.update(overrides)
    return base


def _snapshot_tree(root: Path) -> list[tuple[str, str]]:
    records: list[tuple[str, str]] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        filenames.sort()
        base = Path(dirpath)
        for name in dirnames:
            path = base / name
            rel = path.relative_to(root).as_posix()
            kind = "symlink:" + os.readlink(path) if path.is_symlink() else "dir"
            records.append((rel, kind))
        for name in filenames:
            path = base / name
            rel = path.relative_to(root).as_posix()
            if path.is_symlink():
                records.append((rel, "symlink:" + os.readlink(path)))
            else:
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                records.append((rel, "file:" + digest))
    return sorted(records)


def _throwaway_env(root: Path) -> dict[str, str]:
    home = root / "home"
    cfg = home / ".config"
    data = home / ".local/share"
    state = home / ".local/state"
    for directory in (cfg, data, state):
        directory.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.pop("CI", None)
    env.pop("LME_NO_TUI", None)
    env.pop("NO_COLOR", None)
    env.pop("NIRI_CONFIG", None)
    env.pop("WAYLAND_DISPLAY", None)
    env.pop("NIRI_SOCKET", None)
    env["HOME"] = str(home)
    env["XDG_CONFIG_HOME"] = str(cfg)
    env["XDG_DATA_HOME"] = str(data)
    env["XDG_STATE_HOME"] = str(state)
    env["TERM"] = "xterm-256color"
    env["COLORTERM"] = "truecolor"
    return env


def _set_pty_winsize(fd: int, rows: int, cols: int) -> None:
    winsize = struct.pack("HHHH", rows, cols, 0, 0)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, winsize)


def _read_pty_until(master_fd: int, needle: bytes, timeout: float = 10.0) -> bytes:
    buf = bytearray()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        remaining = max(0.01, deadline - time.monotonic())
        ready, _, _ = select.select([master_fd], [], [], min(0.1, remaining))
        if not ready:
            continue
        try:
            chunk = os.read(master_fd, 4096)
        except OSError:
            break
        if not chunk:
            break
        buf.extend(chunk)
        if needle in buf:
            break
    return bytes(buf)


def _close_fd(fd: int) -> None:
    try:
        os.close(fd)
    except OSError:
        return


def _terminate_proc(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        proc.kill()
        proc.wait(timeout=3)


class TestParseKeyAndColorMode(unittest.TestCase):
    def test_parse_key_handles_ansi_arrows_escape_tab_shift_tab_and_chars(self):
        cases = {
            b"\x1b[A": "up",
            b"\x1bOA": "up",
            b"\x1b[B": "down",
            b"\x1bOB": "down",
            b"\x1b[C": "right",
            b"\x1bOC": "right",
            b"\x1b[D": "left",
            b"\x1bOD": "left",
            b"\x1b": "esc",
            b"\t": "tab",
            b"\x1b[Z": "shift_tab",
            b"\x1b[5~": "page_up",
            b"\x1b[6~": "page_down",
            b"\x1b[H": "home",
            b"\x1b[F": "end",
            b"\r": "enter",
            b"\n": "enter",
            b" ": "space",
            b"\x03": "ctrl_c",
            b"q": "q",
            b"1": "1",
            b"d": "d",
            b"\x1b[99;99~": "",
            b"": "",
        }
        for raw, expected in cases.items():
            self.assertEqual(deploy_tui.parse_key(raw), expected, f"raw={raw!r}")
        self.assertEqual(deploy_tui.parse_key("\x1b[C"), "right")

    def test_detect_color_mode_honors_no_color_truecolor_and_fallback(self):
        self.assertEqual(deploy_tui.detect_color_mode({"NO_COLOR": "1", "COLORTERM": "truecolor"}), "none")
        self.assertEqual(deploy_tui.detect_color_mode({"TERM": "dumb", "COLORTERM": "24bit"}), "none")
        self.assertEqual(deploy_tui.detect_color_mode({"COLORTERM": "truecolor"}), "truecolor")
        self.assertEqual(deploy_tui.detect_color_mode({"COLORTERM": "24bit"}), "truecolor")
        self.assertEqual(deploy_tui.detect_color_mode({"TERM": "xterm-256color"}), "ansi16")


class TestDeployTuiStateAndRendering(unittest.TestCase):
    def test_build_deploy_argv_reflects_toggles_and_dry_run_vs_install(self):
        repo = Path("/opt/lme-shell")
        opts = deploy_tui.DeployOptions(
            skip_packages=True,
            copr=True,
            build_quickshell=True,
            start=True,
            charge_helper=True,
            vpn_helper=True,
            replace=True,
            jobs=8,
            quickshell="/usr/local/bin/qs",
            niri_config="/tmp/custom.kdl",
        )
        dry = deploy_tui.build_deploy_argv(repo, opts, install=False)
        self.assertEqual(dry[0], "/opt/lme-shell/deploy.sh")
        self.assertIn("--dry-run", dry)
        self.assertNotIn("--install", dry)
        self.assertNotIn("--start", dry)
        self.assertIn("--skip-packages", dry)
        self.assertIn("--copr", dry)
        self.assertIn("--build-quickshell", dry)
        self.assertIn("--charge-helper", dry)
        self.assertIn("--vpn-helper", dry)
        self.assertIn("--replace", dry)
        self.assertEqual(dry[dry.index("--jobs") + 1], "8")
        self.assertEqual(dry[dry.index("--quickshell") + 1], "/usr/local/bin/qs")
        self.assertEqual(dry[dry.index("--niri-config") + 1], "/tmp/custom.kdl")

        ins = deploy_tui.build_deploy_argv(repo, opts, install=True)
        self.assertIn("--install", ins)
        self.assertNotIn("--dry-run", ins)
        self.assertIn("--start", ins)

        clamped_lo = deploy_tui.DeployOptions(jobs=0)
        clamped_hi = deploy_tui.DeployOptions(jobs=99)
        self.assertEqual(clamped_lo.jobs, 1)
        self.assertEqual(clamped_hi.jobs, 16)

    def test_tab_navigation_and_item_selection_across_all_four_tabs(self):
        state = deploy_tui.TuiState(repo=REPO_ROOT, status=_sample_status())
        self.assertEqual(state.tab_index, 0)
        self.assertEqual(state.current_tab.title, "Setup & Deploy")

        deploy_tui.handle_key(state, "tab")
        self.assertEqual(state.tab_index, 1)
        self.assertEqual(state.current_tab.title, "Shell Control")

        deploy_tui.handle_key(state, "right")
        self.assertEqual(state.tab_index, 2)
        self.assertEqual(state.current_tab.title, "Debug & Logs")

        deploy_tui.handle_key(state, "4")
        self.assertEqual(state.tab_index, 3)
        self.assertEqual(state.current_tab.title, "Dev & CI")

        deploy_tui.handle_key(state, "shift_tab")
        self.assertEqual(state.tab_index, 2)

        deploy_tui.handle_key(state, "down")
        deploy_tui.handle_key(state, "j")
        self.assertEqual(state.selected_item_index, 2)
        deploy_tui.handle_key(state, "k")
        self.assertEqual(state.selected_item_index, 1)

        eff = deploy_tui.handle_key(state, "r")
        self.assertEqual(eff, deploy_tui.Effect(kind="refresh"))

        quit_eff = deploy_tui.handle_key(state, "q")
        self.assertEqual(quit_eff, deploy_tui.Effect(kind="quit"))

    def test_options_subview_toggles_all_flags_and_steps_jobs(self):
        state = deploy_tui.TuiState(
            repo=REPO_ROOT,
            status=_sample_status(),
            options=deploy_tui.DeployOptions(skip_packages=False, start=False, jobs=2),
        )
        state.selected_item_index = 2
        self.assertIsNone(deploy_tui.handle_key(state, "enter"))
        self.assertEqual(state.mode, "options")

        for expected_field in (
            "skip_packages",
            "copr",
            "build_quickshell",
            "start",
            "charge_helper",
            "vpn_helper",
            "replace",
        ):
            before = getattr(state.options, expected_field)
            deploy_tui.handle_key(state, "space")
            self.assertNotEqual(getattr(state.options, expected_field), before)
            deploy_tui.handle_key(state, "down")

        self.assertEqual(state.sub_index, 7)
        deploy_tui.handle_key(state, "right")
        self.assertEqual(state.options.jobs, 3)
        deploy_tui.handle_key(state, "left")
        deploy_tui.handle_key(state, "-")
        deploy_tui.handle_key(state, "-")
        self.assertEqual(state.options.jobs, 1)
        for _ in range(20):
            deploy_tui.handle_key(state, "+")
        self.assertEqual(state.options.jobs, 16)
        deploy_tui.handle_key(state, "space")
        self.assertEqual(state.options.jobs, 1)

        frame = deploy_tui.render_frame(state, 96, 28, color=False)
        self.assertIn("Deploy Options", frame)
        self.assertIn("--install", frame)
        self.assertIn("--dry-run", frame)
        self.assertIn("--copr", frame)

        deploy_tui.handle_key(state, "esc")
        self.assertEqual(state.mode, "menu")

    def test_apply_deploy_and_update_require_explicit_y_confirmation(self):
        state = deploy_tui.TuiState(
            repo=REPO_ROOT,
            status=_sample_status(),
            options=deploy_tui.DeployOptions(skip_packages=True, start=True),
        )
        state.selected_item_index = 1
        self.assertIsNone(deploy_tui.handle_key(state, "enter"))
        self.assertEqual(state.mode, "confirm")
        self.assertIsNotNone(state.confirm)
        self.assertIn("--install", state.confirm.command_preview)

        frame = deploy_tui.render_frame(state, 90, 26, color=False)
        self.assertIn("Proceed? [y/N]", frame)
        self.assertIn("--install", frame)

        self.assertIsNone(deploy_tui.handle_key(state, "enter"))
        self.assertEqual(state.mode, "menu")
        self.assertEqual(state.notice, "Cancelled.")

        self.assertIsNone(deploy_tui.handle_key(state, "enter"))
        confirmed = deploy_tui.handle_key(state, "y")
        self.assertIsNotNone(confirmed)
        self.assertEqual(confirmed.kind, "run_action")
        self.assertEqual(confirmed.action_id, "apply_deploy")
        self.assertIn("--install", confirmed.payload["argv"])
        self.assertIn("--skip-packages", confirmed.payload["argv"])
        self.assertIn("--start", confirmed.payload["argv"])

    def test_helpers_subview_supports_preview_and_confirmed_sudo_actions(self):
        state = deploy_tui.TuiState(repo=REPO_ROOT, status=_sample_status())
        state.selected_item_index = 5
        deploy_tui.handle_key(state, "enter")
        self.assertEqual(state.mode, "helpers")

        frame = deploy_tui.render_frame(state, 92, 26, color=False)
        self.assertIn("lme-shell-charge", frame)
        self.assertIn("synced", frame)
        self.assertIn("lme-shell-vpn", frame)
        self.assertIn("drifted", frame)

        preview_eff = deploy_tui.handle_key(state, "enter")
        self.assertEqual(preview_eff.action_id, "helper:charge_preview")
        self.assertEqual(preview_eff.payload["argv"][-1], "--dry-run")

        deploy_tui.handle_key(state, "down")
        self.assertIsNone(deploy_tui.handle_key(state, "enter"))
        self.assertEqual(state.mode, "confirm")
        install_eff = deploy_tui.handle_key(state, "y")
        self.assertEqual(install_eff.action_id, "helper:charge_install")
        self.assertEqual(install_eff.payload["argv"][0], "sudo")
        self.assertEqual(install_eff.payload["argv"][-1], "--install")
        self.assertEqual(state.mode, "helpers")

        deploy_tui.handle_key(state, "esc")
        self.assertEqual(state.mode, "menu")

    def test_journal_rollback_picker_views_diff_and_confirms_rollback(self):
        state = deploy_tui.TuiState(repo=REPO_ROOT, status=_sample_status())
        state.selected_item_index = 6
        deploy_tui.handle_key(state, "enter")
        self.assertEqual(state.mode, "journals")

        frame = deploy_tui.render_frame(state, 92, 26, color=False)
        self.assertIn("20261231T120000.000000Z-200", frame)
        self.assertIn("[d diff]", frame)

        diff_eff = deploy_tui.handle_key(state, "d")
        self.assertEqual(diff_eff.kind, "view_diff")
        self.assertEqual(diff_eff.payload["name"], "20261231T120000.000000Z-200")

        self.assertIsNone(deploy_tui.handle_key(state, "enter"))
        self.assertEqual(state.mode, "confirm")
        rb_eff = deploy_tui.handle_key(state, "y")
        self.assertEqual(rb_eff.action_id, "rollback_journal")
        self.assertIn("--rollback", rb_eff.payload["argv"])
        self.assertIn("/tmp/journals/20261231T120000.000000Z-200", rb_eff.payload["argv"])

        empty_state = deploy_tui.TuiState(
            repo=REPO_ROOT, status=_sample_status(journals=[])
        )
        empty_state.selected_item_index = 6
        deploy_tui.handle_key(empty_state, "enter")
        empty_frame = deploy_tui.render_frame(empty_state, 80, 24, color=False)
        self.assertIn("No deployment journals", empty_frame)
        self.assertIsNone(deploy_tui.handle_key(empty_state, "enter"))

    def test_render_frame_color_modes_no_color_and_narrow_72x24_bounds(self):
        stale_status = _sample_status()
        stale_status["niri"] = dict(stale_status["niri"], stale_liquid_blur=True)
        state = deploy_tui.TuiState(repo=REPO_ROOT, status=stale_status)

        plain = deploy_tui.render_frame(state, 90, 28, color=False)
        self.assertNotIn("\x1b[", plain)
        self.assertIn("LME SHELL CONSOLE", plain)
        self.assertIn("stale liquid-blur!", plain)
        self.assertIn("PID 4812", plain)
        self.assertIn("184.2 MB", plain)

        truecolor = deploy_tui.render_frame(state, 90, 28, color="truecolor")
        self.assertIn("38;2;217;119;87", truecolor)
        for forbidden_purple in ("139;92;246", "168;85;247", "189;147;249"):
            self.assertNotIn(forbidden_purple, truecolor)

        ansi16 = deploy_tui.render_frame(state, 90, 28, color="ansi16")
        self.assertIn("\x1b[", ansi16)
        self.assertNotIn("38;2;", ansi16)

        for tab_idx in range(len(deploy_tui.TABS)):
            state.mode = "menu"
            state.tab_index = tab_idx
            for color_mode in ("truecolor", "ansi16", "none"):
                frame = deploy_tui.render_frame(state, 72, 24, color=color_mode)
                lines = frame.splitlines()
                self.assertLessEqual(len(lines), 24)
                for line in lines:
                    self.assertLessEqual(
                        deploy_tui.visible_len(line),
                        72,
                        f"Overflow on tab {tab_idx} ({color_mode}): {deploy_tui.strip_ansi(line)!r}",
                    )

        for mode in ("options", "helpers", "journals"):
            state.mode = mode
            frame = deploy_tui.render_frame(state, 72, 24, color="truecolor")
            lines = frame.splitlines()
            self.assertLessEqual(len(lines), 24)
            for line in lines:
                self.assertLessEqual(deploy_tui.visible_len(line), 72)

        state.open_text("Sample Diff", "\n".join(f"line {i}: + sample content" for i in range(40)))
        deploy_tui.handle_key(state, "page_down")
        self.assertEqual(state.text_scroll, 10)
        text_frame = deploy_tui.render_frame(state, 72, 24, color="truecolor")
        for line in text_frame.splitlines():
            self.assertLessEqual(deploy_tui.visible_len(line), 72)
        deploy_tui.handle_key(state, "esc")
        self.assertEqual(state.mode, "menu")


class TestDeployDiagnostics(unittest.TestCase):
    def test_redact_text_strips_pats_bearer_wireguard_wifi_and_pem_keys(self):
        fake_pat = "github_" + "pat_" + "A1B2C3D4E5F6G7H8I9J0K1L2"
        fake_ghp = "ghp" + "_" + "Z9Y8X7W6V5U4T3S2R1Q0P9O8N7M6L5K4J3I2"
        pem_begin = "-----BEGIN " + "OPENSSH PRIVATE KEY-----"
        pem_end = "-----END " + "OPENSSH PRIVATE KEY-----"
        raw = "\n".join(
            [
                f"token={fake_pat}",
                f"classic={fake_ghp}",
                "Authorization: Bearer super_secret_jwt_token_999",
                "PrivateKey = ABCDEF1234567890abcdef1234567890abcdef12345=",
                "PresharedKey = ZYXWVU9876543210zyxwvutsrqponmlkjihgfedcba==",
                'psk="MyHomeWifiPassword42!"',
                pem_begin,
                "b3BlbnNzaC1rZXktdjEAAAAACm5vbmU=",
                pem_end,
                "safe_field = visible_value",
            ]
        )
        cleaned = deploy_diag.redact_text(raw)
        for secret in (
            fake_pat,
            fake_ghp,
            "super_secret_jwt_token_999",
            "ABCDEF1234567890abcdef1234567890abcdef12345=",
            "ZYXWVU9876543210zyxwvutsrqponmlkjihgfedcba==",
            "MyHomeWifiPassword42!",
            "b3BlbnNzaC1rZXktdjEAAAAACm5vbmU=",
        ):
            self.assertNotIn(secret, cleaned)
        self.assertIn("***REDACTED***", cleaned)
        self.assertIn("safe_field = visible_value", cleaned)

    def test_export_diagnostic_bundle_writes_0600_and_redacts_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = root / "config"
            data = root / "data"
            state = root / "state"
            log_dir = state / "lme-shell/log"
            log_dir.mkdir(parents=True)
            cfg.mkdir(parents=True)
            data.mkdir(parents=True)

            secret_wg = "SecretWireGuardKey1234567890ABCDEF=="
            fake_bearer = "Bearer_Leak_Token_XYZ789"
            (log_dir / "lme-shell.log").write_text(
                f"INFO booting\nAuthorization: Bearer {fake_bearer}\nPrivateKey = {secret_wg}\n",
                encoding="utf-8",
            )
            dest = root / "out/bundle.txt"
            written = deploy_diag.export_diagnostic_bundle(
                REPO_ROOT, cfg, data, state, dest=dest
            )
            self.assertEqual(written, dest.resolve())
            mode = stat.S_IMODE(written.stat().st_mode)
            self.assertEqual(mode, 0o600)
            body = written.read_text(encoding="utf-8")
            self.assertIn("LME Shell Diagnostic Bundle", body)
            self.assertNotIn(secret_wg, body)
            self.assertNotIn(fake_bearer, body)
            self.assertIn("***REDACTED***", body)

    def test_read_shell_logs_filters_warnings_errors_and_binding_loops(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            log_file = state / "lme-shell/log/lme-shell.log"
            log_file.parent.mkdir(parents=True)
            log_file.write_text(
                "\n".join(
                    [
                        "INFO startup ok",
                        "DEBUG frame rendered",
                        "WARN qml: QML Rectangle: Binding loop detected for property height",
                        "INFO heartbeat",
                        "ERROR TypeError: Cannot read property 'foo' of null",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            all_text = deploy_diag.read_shell_logs(state, errors_only=False, lines=20)
            self.assertIn("INFO startup ok", all_text)
            self.assertIn("Binding loop detected", all_text)

            err_text = deploy_diag.read_shell_logs(state, errors_only=True, lines=20)
            self.assertNotIn("INFO startup ok", err_text)
            self.assertNotIn("DEBUG frame rendered", err_text)
            self.assertIn("Binding loop detected", err_text)
            self.assertIn("TypeError", err_text)

    def test_list_journals_orders_newest_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            dep_root = state / "lme-shell/deployments"
            older = dep_root / "20260101T000000.000000Z-10"
            newer = dep_root / "20261231T235959.000000Z-99"
            for folder, status_val in ((older, "rolled-back"), (newer, "complete")):
                folder.mkdir(parents=True)
                (folder / "manifest.json").write_text(
                    json.dumps({"version": 1, "status": status_val, "entries": [{"path": "a"}]}),
                    encoding="utf-8",
                )
            (newer / "changes.diff").write_text("--- a\n+++ b\n", encoding="utf-8")

            journals = deploy_diag.list_journals(state)
            self.assertEqual([j["name"] for j in journals], [newer.name, older.name])
            self.assertTrue(journals[0]["has_diff"])
            self.assertFalse(journals[1]["has_diff"])
            self.assertEqual(journals[0]["status"], "complete")
            self.assertEqual(journals[1]["status"], "rolled-back")

    def test_collect_status_leaves_throwaway_home_completely_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            cfg = home / ".config"
            data = home / ".local/share"
            state = home / ".local/state"
            for directory in (cfg, data, state):
                directory.mkdir(parents=True)

            before = _snapshot_tree(home)
            status = deploy_diag.collect_status(REPO_ROOT, cfg, data, state)
            after = _snapshot_tree(home)

            self.assertEqual(before, after)
            self.assertEqual(
                set(status.keys()),
                {"git", "shell", "niri", "quickshell", "session", "helpers", "journals"},
            )
            rendered = deploy_diag.format_status_text(status)
            self.assertIn("LME Shell Status", rendered)


class TestDeployNiriStaleLiquidBlur(unittest.TestCase):
    def test_disables_missing_and_marker_owned_liquid_blur_but_preserves_user_owned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wrapper = root / "bin/lme-shell"
            lme_cfg = root / "config/lme-shell"
            lme_cfg.mkdir(parents=True)

            niri_missing = root / "case_missing/config.kdl"
            niri_missing.parent.mkdir(parents=True)
            missing_target = root / "case_missing/liquid-blur.kdl"
            niri_missing.write_text(
                f'layout {{ gaps 8; }}\ninclude "{missing_target}"\n',
                encoding="utf-8",
            )
            changes_m, notes_m = deploy_niri.plan(
                niri_missing, REPO_ROOT, lme_cfg, wrapper, (26, 4)
            )
            patched_m = changes_m[niri_missing.resolve()].decode("utf-8")
            self.assertIn(f'/- include "{missing_target}"', patched_m)
            self.assertTrue(any("liquid-blur.kdl" in n for n in notes_m))

            niri_marker = root / "case_marker/config.kdl"
            niri_marker.parent.mkdir(parents=True)
            marker_target = root / "case_marker/liquid-blur.kdl"
            marker_target.write_bytes(
                deploy_niri.LEGACY_LIQUID_BLUR_MARKER + b"blur { passes 3; }\n"
            )
            niri_marker.write_text(
                f'layout {{ gaps 8; }}\ninclude "{marker_target}"\n',
                encoding="utf-8",
            )
            changes_k, notes_k = deploy_niri.plan(
                niri_marker, REPO_ROOT, lme_cfg, wrapper, (26, 4)
            )
            patched_k = changes_k[niri_marker.resolve()].decode("utf-8")
            self.assertIn(f'/- include "{marker_target}"', patched_k)
            self.assertTrue(any("liquid-blur.kdl" in n for n in notes_k))

            niri_user = root / "case_user/config.kdl"
            niri_user.parent.mkdir(parents=True)
            user_target = root / "case_user/liquid-blur.kdl"
            user_target.write_text("// My custom user blur\nlayout { gaps 4; }\n", encoding="utf-8")
            niri_user.write_text(
                f'layout {{ gaps 8; }}\ninclude "{user_target}"\n',
                encoding="utf-8",
            )
            changes_u, notes_u = deploy_niri.plan(
                niri_user, REPO_ROOT, lme_cfg, wrapper, (26, 4)
            )
            patched_u = changes_u[niri_user.resolve()].decode("utf-8")
            self.assertNotIn(f'/- include "{user_target}"', patched_u)
            self.assertIn(f'include "{user_target}"', patched_u)
            self.assertFalse(any("liquid-blur.kdl" in n for n in notes_u))


class TestRealPtyAndCliContract(unittest.TestCase):
    def test_real_pty_launch_switches_tabs_quits_cleanly_and_writes_zero_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = _throwaway_env(root)
            home = root / "home"
            before = _snapshot_tree(home)

            master_fd, slave_fd = pty.openpty()
            _set_pty_winsize(slave_fd, 28, 92)
            proc = subprocess.Popen(
                [str(REPO_ROOT / "deploy.sh")],
                cwd=str(REPO_ROOT),
                stdin=slave_fd,
                stdout=slave_fd,
                stderr=slave_fd,
                env=env,
                close_fds=True,
            )
            _close_fd(slave_fd)
            try:
                initial = _read_pty_until(master_fd, b"LME SHELL CONSOLE", timeout=10.0)
                initial_plain = deploy_tui.strip_ansi(initial.decode("utf-8", errors="replace"))
                self.assertIn("LME SHELL CONSOLE", initial_plain)
                self.assertIn("Setup & Deploy", initial_plain)

                os.write(master_fd, b"\x1b[C")
                switched = _read_pty_until(
                    master_fd, b"Start / Restart live shell", timeout=6.0
                )
                switched_plain = deploy_tui.strip_ansi(switched.decode("utf-8", errors="replace"))
                self.assertIn("Start / Restart live shell", switched_plain)

                os.write(master_fd, b"q")
                rc = proc.wait(timeout=8.0)
                self.assertEqual(rc, 0)
            finally:
                _terminate_proc(proc)
                _close_fd(master_fd)

            after = _snapshot_tree(home)
            self.assertEqual(before, after)

    def test_non_tty_tui_fails_cleanly_and_status_exits_zero_readonly(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = _throwaway_env(root)
            home = root / "home"
            before = _snapshot_tree(home)

            tui_proc = subprocess.run(
                [str(REPO_ROOT / "deploy.sh"), "--tui"],
                cwd=str(REPO_ROOT),
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            self.assertEqual(tui_proc.returncode, 1)
            self.assertIn("TTY", tui_proc.stderr)

            status_proc = subprocess.run(
                [str(REPO_ROOT / "deploy.sh"), "--status"],
                cwd=str(REPO_ROOT),
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            self.assertEqual(status_proc.returncode, 0, status_proc.stderr)
            self.assertIn("LME Shell Status", status_proc.stdout)

            after = _snapshot_tree(home)
            self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
