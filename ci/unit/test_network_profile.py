"""Unit tests for scripts/network_profile.py."""
from __future__ import annotations

import io
import json
import pathlib
import subprocess
import sys
import unittest
from unittest import mock

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import network_profile  # noqa: E402

UUID_WIFI = "11111111-1111-4111-8111-111111111111"
UUID_ETH = "22222222-2222-4222-8222-222222222222"
UUID_HOTSPOT = "33333333-3333-4333-8333-333333333333"
UUID_VPN = "44444444-4444-4444-8444-444444444444"
UUID_WG = "55555555-5555-4555-8555-555555555555"
UUID_SLAVE = "66666666-6666-4666-8666-666666666666"
UUID_LO = "77777777-7777-4777-8777-777777777777"
UUID_TUN = "88888888-8888-4888-8888-888888888888"
UUID_BR = "99999999-9999-4999-8999-999999999999"


class NetworkProfileLazyImportTests(unittest.TestCase):
    def test_import_does_not_leak_heavy_modules(self):
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys, network_profile; "
                "leaked = [m for m in ('ipaddress', 'subprocess', 'shutil', 'gi', 'argparse') if m in sys.modules]; "
                "assert not leaked, f'eager imports leaked: {leaked}'",
            ],
            cwd=str(SCRIPTS_DIR),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr or proc.stdout)


class NetworkProfileValidationTests(unittest.TestCase):
    def test_validate_profile_update_valid_manual_ipv4_and_ipv6(self):
        res = network_profile.validate_profile_update(
            {
                "uuid": UUID_WIFI.upper(),
                "name": "Home 5G",
                "autoconnect": True,
                "priority": 42,
                "metered": "no",
                "reactivate": True,
                "ipv4": {
                    "method": "manual",
                    "addresses": ["192.168.1.10/24"],
                    "gateway": "192.168.1.1",
                    "dns": ["1.1.1.1", "8.8.8.8"],
                    "ignoreAutoDns": True,
                    "routes": ["10.0.0.0/8 192.168.1.1", "172.16.0.0/12 192.168.1.1 100"],
                },
                "ipv6": {
                    "method": "manual",
                    "addresses": ["2001:db8::10/64"],
                    "gateway": "2001:db8::1",
                    "dns": ["2606:4700:4700::1111"],
                    "ignoreAutoDns": False,
                    "routes": ["2001:db8:1::/48 2001:db8::1 50"],
                },
            }
        )
        self.assertEqual(res["uuid"], UUID_WIFI)
        self.assertEqual(res["priority"], 42)
        self.assertEqual(res["ipv4"]["addresses"], ["192.168.1.10/24"])
        self.assertEqual(res["ipv4"]["routes"], ["10.0.0.0/8 192.168.1.1", "172.16.0.0/12 192.168.1.1 100"])
        self.assertEqual(res["ipv6"]["routes"], ["2001:db8:1::/48 2001:db8::1 50"])

    def test_validate_profile_update_rejects_bad_cidr_gateway_routes_and_bounds(self):
        bad_cases = [
            {"uuid": "not-a-uuid"},
            {"uuid": UUID_WIFI, "name": ""},
            {"uuid": UUID_WIFI, "name": "   "},
            {"uuid": UUID_WIFI, "name": "x" * 129},
            {"uuid": UUID_WIFI, "name": "bad\nname"},
            {"uuid": UUID_WIFI, "autoconnect": "yes"},
            {"uuid": UUID_WIFI, "priority": True},
            {"uuid": UUID_WIFI, "priority": 1000},
            {"uuid": UUID_WIFI, "priority": -1000},
            {"uuid": UUID_WIFI, "metered": "always"},
            {"uuid": UUID_WIFI, "ipv4": {"method": "bogus"}},
            {"uuid": UUID_WIFI, "ipv4": {"method": "manual", "addresses": []}},
            {"uuid": UUID_WIFI, "ipv4": {"method": "manual", "addresses": ["192.168.1.10"]}},
            {"uuid": UUID_WIFI, "ipv4": {"method": "manual", "addresses": ["999.1.1.1/24"]}},
            {"uuid": UUID_WIFI, "ipv4": {"method": "auto", "addresses": [], "gateway": "192.168.1.1"}},
            {"uuid": UUID_WIFI, "ipv4": {"method": "manual", "addresses": ["192.168.1.10/24"], "gateway": "not-ip"}},
            {"uuid": UUID_WIFI, "ipv4": {"method": "auto", "dns": ["bad-dns"]}},
            {"uuid": UUID_WIFI, "ipv4": {"method": "auto", "routes": ["10.0.0.0 192.168.1.1"]}},
            {"uuid": UUID_WIFI, "ipv4": {"method": "auto", "routes": ["10.0.0.0/8 192.168.1.1 -5"]}},
            {"uuid": UUID_WIFI, "ipv6": {"method": "shared"}},
            {"uuid": UUID_WIFI, "ipv6": {"method": "manual", "addresses": ["2001:db8::1"]}},
            {"uuid": UUID_WIFI, "ipv6": {"method": "auto", "addresses": [], "gateway": "2001:db8::1"}},
            {"uuid": UUID_WIFI, "ipv6": {"method": "auto", "routes": ["2001:db8::/32 not-v6"]}},
        ]
        for case in bad_cases:
            with self.subTest(case=case):
                with self.assertRaises(ValueError):
                    network_profile.validate_profile_update(case)

    def test_build_modify_args_reset_auto_clears_static_ipv4_and_ipv6(self):
        validated = network_profile.validate_profile_update({"uuid": UUID_WIFI, "resetAuto": True})
        args = network_profile.build_modify_args(validated)
        pairs = dict(zip(args[0::2], args[1::2]))
        self.assertEqual(pairs["ipv4.method"], "auto")
        self.assertEqual(pairs["ipv4.addresses"], "")
        self.assertEqual(pairs["ipv4.gateway"], "")
        self.assertEqual(pairs["ipv4.dns"], "")
        self.assertEqual(pairs["ipv4.ignore-auto-dns"], "no")
        self.assertEqual(pairs["ipv4.routes"], "")
        self.assertEqual(pairs["ipv6.method"], "auto")
        self.assertEqual(pairs["ipv6.addresses"], "")
        self.assertEqual(pairs["ipv6.gateway"], "")
        self.assertEqual(pairs["ipv6.dns"], "")
        self.assertEqual(pairs["ipv6.ignore-auto-dns"], "no")
        self.assertEqual(pairs["ipv6.routes"], "")

    def test_validate_join_hidden_boundaries(self):
        ok_open = network_profile.validate_join_hidden({"ssid": "Cafe", "security": "none"})
        self.assertEqual(ok_open, {"ssid": "Cafe", "security": "none", "password": "", "ifname": ""})

        ok_hex = network_profile.validate_join_hidden(
            {"ssid": "Lab", "security": "wpa-psk", "password": "a" * 64, "ifname": "wlo1"}
        )
        self.assertEqual(ok_hex["ifname"], "wlo1")

        ok_sae = network_profile.validate_join_hidden(
            {"ssid": "Nokia 3310 của Long", "security": "sae", "password": "correct horse battery"}
        )
        self.assertEqual(ok_sae["security"], "sae")

        bad_cases = [
            {"ssid": "", "security": "none"},
            {"ssid": "a" * 33, "security": "none"},
            {"ssid": "ệ" * 11, "security": "none"},
            {"ssid": "bad\x00ssid", "security": "none"},
            {"ssid": "Cafe", "security": "wep", "password": "password123"},
            {"ssid": "Cafe", "security": "none", "password": "secret123"},
            {"ssid": "Cafe", "security": "wpa-psk", "password": "short"},
            {"ssid": "Cafe", "security": "sae", "password": "a" * 64},
            {"ssid": "Cafe", "security": "wpa-psk", "password": "pass\nword12"},
            {"ssid": "Cafe", "security": "none", "ifname": "../bad"},
        ]
        for case in bad_cases:
            with self.subTest(case=case):
                with self.assertRaises(ValueError):
                    network_profile.validate_join_hidden(case)

    def test_validate_hotspot_boundaries(self):
        ok_new = network_profile.validate_hotspot(
            {
                "name": "My Hotspot",
                "ssid": "LongHotspot",
                "password": "super-secret-pass",
                "band": "a",
                "security": "sae",
            }
        )
        self.assertEqual(ok_new["uuid"], "")
        self.assertEqual(ok_new["band"], "a")

        ok_edit = network_profile.validate_hotspot(
            {
                "uuid": UUID_HOTSPOT,
                "name": "Hotspot",
                "ssid": "Hotspot2G",
                "password": "password123",
                "band": "bg",
                "security": "wpa-psk",
            }
        )
        self.assertEqual(ok_edit["uuid"], UUID_HOTSPOT)

        bad_cases = [
            {"name": "", "ssid": "AP", "password": "password123", "band": "", "security": "wpa-psk"},
            {"name": "AP", "ssid": "a" * 33, "password": "password123", "band": "", "security": "wpa-psk"},
            {"name": "AP", "ssid": "AP", "password": "1234567", "band": "", "security": "wpa-psk"},
            {"name": "AP", "ssid": "AP", "password": "p" * 64, "band": "", "security": "wpa-psk"},
            {"name": "AP", "ssid": "AP", "password": "mật khẩu dài", "band": "", "security": "wpa-psk"},
            {"name": "AP", "ssid": "AP", "password": "password123", "band": "6ghz", "security": "wpa-psk"},
            {"name": "AP", "ssid": "AP", "password": "password123", "band": "", "security": "none"},
            {"uuid": "bad", "name": "AP", "ssid": "AP", "password": "password123", "band": "", "security": "wpa-psk"},
        ]
        for case in bad_cases:
            with self.subTest(case=case):
                with self.assertRaises(ValueError):
                    network_profile.validate_hotspot(case)


class NetworkProfileBehaviorTests(unittest.TestCase):
    def test_inspect_all_parses_types_escaped_colons_routes_and_skips_virtual_or_slaves(self):
        list_raw = "\n".join(
            [
                f"{UUID_WIFI}:802-11-wireless:Home\\:5G:wlo1:activated",
                f"{UUID_ETH}:802-3-ethernet:Wired 1::",
                f"{UUID_HOTSPOT}:802-11-wireless:Phone AP::",
                f"{UUID_VPN}:vpn:Work VPN::",
                f"{UUID_WG}:wireguard:wg-home::",
                f"{UUID_SLAVE}:802-3-ethernet:Bridge Port::",
                f"{UUID_LO}:loopback:lo:lo:activated",
                f"{UUID_TUN}:tun:tailscale0:tailscale0:activated",
                f"{UUID_BR}:bridge:br0:br0:activated",
            ]
        )
        device_raw = "\n".join(
            [
                "GENERAL.DEVICE:wlo1",
                "GENERAL.TYPE:wifi",
                "GENERAL.STATE:100 (connected)",
                "GENERAL.CONNECTION:Home\\:5G",
                f"GENERAL.CON-UUID:{UUID_WIFI}",
                "WIFI-PROPERTIES.AP:yes",
                "IP4.ADDRESS[1]:192.168.1.2/24",
                "IP4.GATEWAY:192.168.1.1",
                "IP4.DNS[1]:1.1.1.1",
                "IP6.ADDRESS[1]:fe80::1/64",
                "",
                "GENERAL.DEVICE:lo",
                "GENERAL.TYPE:loopback",
                "GENERAL.STATE:100 (connected)",
                "",
                "GENERAL.DEVICE:tailscale0",
                "GENERAL.TYPE:tun",
                "GENERAL.STATE:100 (connected)",
            ]
        )
        detail_raw = "\n".join(
            [
                f"connection.uuid:{UUID_WIFI}",
                "connection.id:Home\\:5G",
                "connection.type:802-11-wireless",
                "connection.interface-name:wlo1",
                "connection.autoconnect:yes",
                "connection.autoconnect-priority:10",
                "connection.metered:no",
                "802-11-wireless.ssid:Home:5G",
                "802-11-wireless.band:a",
                "802-11-wireless.hidden:no",
                "802-11-wireless.mode:infrastructure",
                "802-11-wireless-security.key-mgmt:wpa-psk",
                "ipv4.method:manual",
                "ipv4.addresses:192.168.1.10/24",
                "ipv4.gateway:192.168.1.1",
                "ipv4.dns:1.1.1.1,8.8.8.8",
                "ipv4.ignore-auto-dns:yes",
                "ipv4.routes:{ ip = 10.0.0.0/8, nh = 192.168.1.1, mt = 100 }, { ip = 172.16.0.0/12, nh = 192.168.1.1 }",
                "ipv6.method:ignore",
                "",
                f"connection.uuid:{UUID_ETH}",
                "connection.id:Wired 1",
                "connection.type:802-3-ethernet",
                "connection.interface-name:enp2s0",
                "connection.autoconnect:yes",
                "connection.autoconnect-priority:-999",
                "connection.metered:unknown",
                "ipv4.method:auto",
                "ipv4.routes:10.20.0.0/16 192.168.1.254",
                "ipv6.method:auto",
                "",
                f"connection.uuid:{UUID_HOTSPOT}",
                "connection.id:Phone AP",
                "connection.type:802-11-wireless",
                "connection.autoconnect:no",
                "802-11-wireless.ssid:PhoneAP",
                "802-11-wireless.band:bg",
                "802-11-wireless.hidden:no",
                "802-11-wireless.mode:ap",
                "802-11-wireless-security.key-mgmt:sae",
                "ipv4.method:shared",
                "ipv6.method:ignore",
                "",
                f"connection.uuid:{UUID_VPN}",
                "connection.id:Work VPN",
                "connection.type:vpn",
                "connection.autoconnect:no",
                "ipv4.method:auto",
                "ipv6.method:disabled",
                "",
                f"connection.uuid:{UUID_WG}",
                "connection.id:wg-home",
                "connection.type:wireguard",
                "connection.autoconnect:no",
                "ipv4.method:manual",
                "ipv4.addresses:10.66.0.2/32",
                "ipv6.method:disabled",
                "",
                f"connection.uuid:{UUID_SLAVE}",
                "connection.id:Bridge Port",
                "connection.type:802-3-ethernet",
                "connection.master:br0",
                "connection.slave-type:bridge",
            ]
        )

        def fake_nmcli(args, timeout=20):
            if args[:4] == ["-t", "-f", "UUID,TYPE,NAME,DEVICE,STATE", "connection"]:
                return list_raw
            if "device" in args:
                return device_raw
            return detail_raw

        with (
            mock.patch.object(network_profile, "_run_nmcli", side_effect=fake_nmcli),
            mock.patch("shutil.which", return_value="/usr/bin/nm-connection-editor"),
        ):
            res = network_profile.inspect_all()

        self.assertTrue(res["ok"])
        self.assertTrue(res["systemEditorAvailable"])
        self.assertEqual([d["interface"] for d in res["devices"]], ["wlo1"])
        self.assertEqual(res["devices"][0]["connection"], "Home:5G")
        self.assertTrue(res["devices"][0]["apSupported"])

        by_uuid = {p["uuid"]: p for p in res["profiles"]}
        self.assertEqual(set(by_uuid.keys()), {UUID_WIFI, UUID_ETH, UUID_HOTSPOT, UUID_VPN, UUID_WG})
        self.assertEqual(by_uuid[UUID_WIFI]["name"], "Home:5G")
        self.assertEqual(by_uuid[UUID_WIFI]["kind"], "wifi")
        self.assertTrue(by_uuid[UUID_WIFI]["active"])
        self.assertEqual(
            by_uuid[UUID_WIFI]["ipv4"]["routes"],
            ["10.0.0.0/8 192.168.1.1 100", "172.16.0.0/12 192.168.1.1"],
        )
        self.assertEqual(by_uuid[UUID_ETH]["ipv4"]["routes"], ["10.20.0.0/16 192.168.1.254"])
        self.assertEqual(by_uuid[UUID_HOTSPOT]["kind"], "hotspot")
        self.assertEqual(by_uuid[UUID_HOTSPOT]["wifi"]["mode"], "ap")
        self.assertEqual(by_uuid[UUID_HOTSPOT]["wifi"]["security"], "sae")
        self.assertEqual(by_uuid[UUID_VPN]["kind"], "vpn")
        self.assertEqual(by_uuid[UUID_WG]["kind"], "wireguard")

    def test_update_profile_runs_modify_and_optional_reactivate(self):
        calls = []

        def fake_nmcli(args, timeout=20):
            calls.append((args, timeout))
            return ""

        with mock.patch.object(network_profile, "_run_nmcli", side_effect=fake_nmcli):
            res = network_profile.update_profile(
                {
                    "uuid": UUID_ETH,
                    "name": "Office LAN",
                    "autoconnect": False,
                    "priority": -5,
                    "metered": "yes",
                    "reactivate": True,
                    "ipv4": {
                        "method": "manual",
                        "addresses": ["10.0.0.5/24"],
                        "gateway": "10.0.0.1",
                        "dns": ["9.9.9.9"],
                        "ignoreAutoDns": True,
                        "routes": [],
                    },
                }
            )
        self.assertTrue(res["ok"])
        self.assertEqual(res["uuid"], UUID_ETH)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0][0][:4], ["connection", "modify", "uuid", UUID_ETH])
        self.assertEqual(calls[1][0], ["--wait", "15", "connection", "up", "uuid", UUID_ETH])

    def test_join_hidden_uses_dbus_and_never_puts_password_in_subprocess_argv(self):
        secret = "HiddenPass!9876"
        captured = {}

        def fake_add(settings, *, activate=False, activate_ifname=""):
            captured["settings"] = settings
            captured["activate"] = activate
            captured["ifname"] = activate_ifname
            return settings["connection"]["uuid"]

        with (
            mock.patch.object(network_profile, "_nm_dbus_add_connection", side_effect=fake_add),
            mock.patch("subprocess.run", side_effect=AssertionError("subprocess.run must not be called")),
        ):
            res = network_profile.join_hidden(
                {"ssid": "StealthNet", "security": "wpa-psk", "password": secret, "ifname": "wlo1"}
            )

        self.assertTrue(res["ok"])
        self.assertIn("StealthNet", res["message"])
        settings = captured["settings"]
        self.assertTrue(captured["activate"])
        self.assertEqual(captured["ifname"], "wlo1")
        self.assertEqual(settings["802-11-wireless"]["ssid"], b"StealthNet")
        self.assertTrue(settings["802-11-wireless"]["hidden"])
        self.assertEqual(settings["802-11-wireless-security"]["key-mgmt"], "wpa-psk")
        self.assertEqual(settings["802-11-wireless-security"]["psk"], secret)
        self.assertEqual(settings["connection"]["interface-name"], "wlo1")

        encoded = network_profile._to_glib_settings(settings)
        import gi

        gi.require_version("GLib", "2.0")
        from gi.repository import GLib

        variant = GLib.Variant("(a{sa{sv}}oo)", (encoded, "/org/freedesktop/NetworkManager/Devices/1", "/"))
        self.assertEqual(variant.get_type_string(), "(a{sa{sv}}oo)")

    def test_hotspot_save_create_and_update_use_dbus_without_subprocess(self):
        secret = "HotspotSecret!42"
        added = {}
        updated = {}

        def fake_add(settings, *, activate=False, activate_ifname=""):
            added["settings"] = settings
            added["activate"] = activate
            return settings["connection"]["uuid"]

        def fake_update(conn_uuid, settings):
            updated["uuid"] = conn_uuid
            updated["settings"] = settings
            return conn_uuid

        with (
            mock.patch.object(network_profile, "_nm_dbus_add_connection", side_effect=fake_add),
            mock.patch.object(network_profile, "_nm_dbus_update_connection", side_effect=fake_update),
            mock.patch("subprocess.run", side_effect=AssertionError("subprocess.run must not be called")),
        ):
            res_create = network_profile.hotspot_save(
                {
                    "name": "My AP",
                    "ssid": "MyAP5G",
                    "password": secret,
                    "band": "a",
                    "security": "sae",
                }
            )
            res_update = network_profile.hotspot_save(
                {
                    "uuid": UUID_HOTSPOT,
                    "name": "Updated AP",
                    "ssid": "UpdatedAP",
                    "password": secret,
                    "band": "",
                    "security": "wpa-psk",
                }
            )

        self.assertTrue(res_create["ok"])
        self.assertFalse(added["activate"])
        self.assertEqual(added["settings"]["802-11-wireless"]["mode"], "ap")
        self.assertEqual(added["settings"]["802-11-wireless"]["band"], "a")
        self.assertEqual(added["settings"]["802-11-wireless"]["ssid"], b"MyAP5G")
        self.assertEqual(added["settings"]["802-11-wireless-security"]["psk"], secret)
        self.assertEqual(added["settings"]["ipv4"]["method"], "shared")
        self.assertEqual(added["settings"]["ipv6"]["method"], "ignore")
        self.assertFalse(added["settings"]["connection"]["autoconnect"])

        self.assertTrue(res_update["ok"])
        self.assertEqual(res_update["uuid"], UUID_HOTSPOT)
        self.assertEqual(updated["uuid"], UUID_HOTSPOT)
        self.assertNotIn("band", updated["settings"]["802-11-wireless"])
        self.assertEqual(updated["settings"]["connection"]["uuid"], UUID_HOTSPOT)

    def test_cli_stdin_reads_secret_payload_without_argv_leak(self):
        secret = "StdinOnlySecret99"
        payload = json.dumps({"ssid": "HiddenStdin", "security": "wpa-psk", "password": secret})
        stdout = io.StringIO()
        with (
            mock.patch.object(network_profile, "_nm_dbus_add_connection", return_value=UUID_WIFI),
            mock.patch.object(sys, "stdin", io.StringIO(payload)),
            mock.patch.object(sys, "stdout", stdout),
        ):
            rc = network_profile.main(["--op", "joinHidden", "--stdin"])
        self.assertEqual(rc, 0)
        parsed = json.loads(stdout.getvalue().strip())
        self.assertTrue(parsed["ok"])
        self.assertIn("HiddenStdin", parsed["message"])

    def test_wifi_secret_and_delete_profile(self):
        def fake_nmcli(args, timeout=20):
            if "--show-secrets" in args:
                return " spaced psk \n"
            if "delete" in args:
                return ""
            return "\n".join(
                [
                    f"connection.uuid:{UUID_WIFI}",
                    "802-11-wireless.ssid:CafeNet",
                    "802-11-wireless.hidden:yes",
                    "802-11-wireless-security.key-mgmt:wpa-psk",
                ]
            )

        with mock.patch.object(network_profile, "_run_nmcli", side_effect=fake_nmcli):
            sec = network_profile.wifi_secret({"uuid": UUID_WIFI})
            deleted = network_profile.delete_profile({"uuid": UUID_WIFI})

        self.assertEqual(
            sec,
            {
                "ok": True,
                "uuid": UUID_WIFI,
                "ssid": "CafeNet",
                "security": "wpa-psk",
                "hidden": True,
                "password": " spaced psk ",
            },
        )
        self.assertEqual(deleted, {"ok": True, "message": "Connection deleted", "uuid": UUID_WIFI})

        with self.assertRaises(ValueError):
            network_profile.wifi_secret({"uuid": "bad"})
        with self.assertRaises(ValueError):
            network_profile.delete_profile({"uuid": "bad"})


if __name__ == "__main__":
    unittest.main()
