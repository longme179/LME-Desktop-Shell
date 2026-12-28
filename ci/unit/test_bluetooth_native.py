"""Unit tests for native BlueZ adapter controls and OBEX send/receive worker."""
# SPDX-License-Identifier: AGPL-3.0-or-later
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import bluetooth_agent  # noqa: E402
import bluetooth_obex  # noqa: E402


class _FakeError(Exception):
    pass


class _FakeVariant:
    def __init__(self, signature, value):
        self.signature = signature
        self.value = value

    def unpack(self):
        return self.value


class _FakeNodeInfo:
    def __init__(self):
        self.interfaces = [object()]

    @classmethod
    def new_for_xml(cls, _xml):
        return cls()


class _FakeGio:
    DBusNodeInfo = _FakeNodeInfo

    class DBusSignalFlags:
        NONE = 0

    class DBusCallFlags:
        NONE = 0


class _FakeGLib:
    Error = _FakeError
    Variant = _FakeVariant

    def __init__(self):
        self.timers = {}
        self._next_id = 1

    def timeout_add_seconds(self, seconds, callback):
        timer_id = self._next_id
        self._next_id += 1
        self.timers[timer_id] = (seconds, callback)
        return timer_id

    def timeout_add(self, ms, callback):
        timer_id = self._next_id
        self._next_id += 1
        self.timers[timer_id] = (ms, callback)
        return timer_id

    def source_remove(self, timer_id):
        self.timers.pop(timer_id, None)
        return True


class _FakeLoop:
    def __init__(self):
        self.quit_count = 0

    def quit(self):
        self.quit_count += 1


class _FakeInvocation:
    def __init__(self):
        self.returned = None
        self.dbus_error = None

    def return_value(self, variant):
        self.returned = variant

    def return_dbus_error(self, name, message):
        self.dbus_error = (name, message)


class _FakeBus:
    def __init__(self, sync_handler, async_handler=None):
        self.sync_handler = sync_handler
        self.async_handler = async_handler
        self.registered = []
        self.subscriptions = []
        self.sync_calls = []
        self.async_calls = []

    def register_object(self, path, iface, handler, *_rest):
        self.registered.append((path, iface, handler))
        return len(self.registered)

    def signal_subscribe(self, *args):
        self.subscriptions.append(args)
        return len(self.subscriptions)

    def call_sync(self, bus_name, path, iface, method, params, *_rest):
        self.sync_calls.append((bus_name, path, iface, method, params))
        return self.sync_handler(bus_name, path, iface, method, params)

    def call(self, bus_name, path, iface, method, params, _reply_type, _flags, _timeout, _cancellable, callback):
        self.async_calls.append((bus_name, path, iface, method, params))
        if callback is None:
            return
        if self.async_handler is None:
            callback(self, ("ok", _FakeVariant("()", ())))
            return
        outcome = self.async_handler(bus_name, path, iface, method, params)
        if outcome is not None:
            callback(self, outcome)

    def call_finish(self, result):
        kind, payload = result
        if kind == "error":
            raise _FakeError(payload)
        return payload


class TestBluetoothAgentControls(unittest.TestCase):
    def test_adapter_validators(self):
        self.assertEqual(
            bluetooth_agent.validate_adapter_path("/org/bluez/hci0"),
            "/org/bluez/hci0",
        )
        self.assertEqual(
            bluetooth_agent.validate_adapter_path("/org/bluez/hci12"),
            "/org/bluez/hci12",
        )
        for bad in (
            "",
            "/org/bluez/hci",
            "/org/bluez/hci0/",
            "/org/bluez/hci0/dev_AA_BB_CC_DD_EE_FF",
            "../hci0",
            None,
            0,
        ):
            with self.assertRaises(ValueError):
                bluetooth_agent.validate_adapter_path(bad)

        self.assertEqual(bluetooth_agent.validate_adapter_alias("  Fedora Laptop  "), "Fedora Laptop")
        self.assertEqual(bluetooth_agent.validate_adapter_alias("a" * 64), "a" * 64)
        self.assertEqual(bluetooth_agent.validate_adapter_alias("Máy tính"), "Máy tính")
        for bad in ("", "   ", "a" * 65, "bad\nname", "bad\tname", "bad\x00name", "bad\x7fname", 123, None):
            with self.assertRaises(ValueError):
                bluetooth_agent.validate_adapter_alias(bad)

        self.assertEqual(bluetooth_agent.validate_discoverable_timeout(30), 30)
        self.assertEqual(bluetooth_agent.validate_discoverable_timeout(180), 180)
        self.assertEqual(bluetooth_agent.validate_discoverable_timeout(600), 600)
        for bad in (29, 0, -1, 601, 3600, True, False, 180.0, "180", None):
            with self.assertRaises(ValueError):
                bluetooth_agent.validate_discoverable_timeout(bad)

    def test_agent_adapters_alias_discoverable_and_close_cleanup(self):
        managed_objects = {
            "/org/bluez/hci1": {
                "org.bluez.Adapter1": {
                    "Name": "hci1-host",
                    "Alias": "USB Dongle",
                    "Address": "11:22:33:44:55:66",
                    "Powered": False,
                    "Discoverable": False,
                    "DiscoverableTimeout": 0,
                    "Discovering": False,
                }
            },
            "/org/bluez/hci0": {
                "org.bluez.Adapter1": {
                    "Name": "fedora",
                    "Alias": "My Laptop",
                    "Address": "AA:BB:CC:DD:EE:FF",
                    "Powered": True,
                    "Discoverable": False,
                    "DiscoverableTimeout": 240,
                    "Discovering": False,
                }
            },
        }

        def sync_handler(_bus_name, _path, _iface, method, _params):
            if method == "GetNameOwner":
                return _FakeVariant("(s)", (":1.10",))
            if method == "GetManagedObjects":
                return _FakeVariant("(a{oa{sa{sv}}})", (managed_objects,))
            return _FakeVariant("()", ())

        bus = _FakeBus(sync_handler)
        loop = _FakeLoop()
        fake_glib = _FakeGLib()
        emitted = []

        with mock.patch.object(bluetooth_agent, "Gio", _FakeGio, create=True), \
             mock.patch.object(bluetooth_agent, "GLib", fake_glib, create=True), \
             mock.patch("shutil.which", return_value="/usr/bin/blueman-manager"):
            agent = bluetooth_agent.BluetoothAgent(bus, loop, emitted.append)

            self.assertTrue(emitted[-1]["ready"])
            self.assertTrue(emitted[-1]["bluemanAvailable"])
            self.assertEqual(agent.adapter, "/org/bluez/hci0")
            self.assertEqual(
                emitted[-1]["adapters"],
                [
                    {
                        "path": "/org/bluez/hci0",
                        "name": "fedora",
                        "alias": "My Laptop",
                        "address": "AA:BB:CC:DD:EE:FF",
                        "powered": True,
                        "discoverable": False,
                        "discoverableTimeout": 240,
                        "discovering": False,
                    },
                    {
                        "path": "/org/bluez/hci1",
                        "name": "hci1-host",
                        "alias": "USB Dongle",
                        "address": "11:22:33:44:55:66",
                        "powered": False,
                        "discoverable": False,
                        "discoverableTimeout": 180,
                        "discovering": False,
                    },
                ],
            )

            agent.command({"action": "setAdapterAlias", "alias": "  Studio PC  "})
            self.assertEqual(emitted[-1]["error"], "")
            self.assertEqual(len(bus.async_calls), 1)
            _, path, iface, method, params = bus.async_calls[-1]
            self.assertEqual((path, iface, method), ("/org/bluez/hci0", "org.freedesktop.DBus.Properties", "Set"))
            self.assertEqual(params.signature, "(ssv)")
            self.assertEqual(params.value[0], "org.bluez.Adapter1")
            self.assertEqual(params.value[1], "Alias")
            self.assertEqual((params.value[2].signature, params.value[2].value), ("s", "Studio PC"))

            before_calls = len(bus.async_calls)
            agent.command({"action": "setAdapterAlias", "alias": "bad\nname"})
            self.assertNotEqual(emitted[-1]["error"], "")
            self.assertEqual(len(bus.async_calls), before_calls)

            agent.command({"action": "setDiscoverable", "enabled": True, "timeout": 300})
            self.assertEqual(emitted[-1]["error"], "")
            self.assertEqual(agent.discoverable_enabled_by_agent, {"/org/bluez/hci0"})
            timeout_call, disc_call = bus.async_calls[-2], bus.async_calls[-1]
            self.assertEqual(timeout_call[4].value[1], "DiscoverableTimeout")
            self.assertEqual((timeout_call[4].value[2].signature, timeout_call[4].value[2].value), ("u", 300))
            self.assertEqual(disc_call[4].value[1], "Discoverable")
            self.assertEqual((disc_call[4].value[2].signature, disc_call[4].value[2].value), ("b", True))

            agent.changed(
                bus,
                ":1.10",
                "/org/bluez/hci0",
                "org.freedesktop.DBus.Properties",
                "PropertiesChanged",
                _FakeVariant("(sa{sv}as)", ("org.bluez.Adapter1", {"Discoverable": True, "DiscoverableTimeout": 300}, [])),
            )
            self.assertTrue(emitted[-1]["adapters"][0]["discoverable"])
            self.assertEqual(emitted[-1]["adapters"][0]["discoverableTimeout"], 300)

            before_calls = len(bus.async_calls)
            agent.command({"action": "setDiscoverable", "enabled": True, "timeout": 15})
            self.assertNotEqual(emitted[-1]["error"], "")
            self.assertEqual(len(bus.async_calls), before_calls)

            agent.command({"action": "setDiscoverable", "adapter": "/org/bluez/hci1", "enabled": True})
            self.assertEqual(agent.discoverable_enabled_by_agent, {"/org/bluez/hci0", "/org/bluez/hci1"})
            agent.command({"action": "setDiscoverable", "adapter": "/org/bluez/hci1", "enabled": False})
            self.assertEqual(agent.discoverable_enabled_by_agent, {"/org/bluez/hci0"})

            bus.async_calls.clear()
            agent.close()
            self.assertEqual(loop.quit_count, 1)
            self.assertEqual(agent.discoverable_enabled_by_agent, set())
            self.assertEqual(len(bus.async_calls), 2)
            disable_call, unregister_call = bus.async_calls
            self.assertEqual(
                (disable_call[1], disable_call[2], disable_call[3]),
                ("/org/bluez/hci0", "org.freedesktop.DBus.Properties", "Set"),
            )
            self.assertEqual(disable_call[4].value[1], "Discoverable")
            self.assertEqual((disable_call[4].value[2].signature, disable_call[4].value[2].value), ("b", False))
            self.assertEqual(unregister_call[3], "UnregisterAgent")


class TestBluetoothObexBoundaries(unittest.TestCase):
    def test_validate_bt_address(self):
        self.assertEqual(
            bluetooth_obex.validate_bt_address("aa:bb:cc:dd:ee:ff"),
            "AA:BB:CC:DD:EE:FF",
        )
        self.assertEqual(
            bluetooth_obex.validate_bt_address("01:23:45:67:89:AB"),
            "01:23:45:67:89:AB",
        )
        for bad in ("", "AA-BB-CC-DD-EE-FF", "AA:BB:CC:DD:EE", "GG:BB:CC:DD:EE:FF", "AA:BB:CC:DD:EE:FF\n", 123, None):
            with self.assertRaises(ValueError):
                bluetooth_obex.validate_bt_address(bad)

    def test_validate_send_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            good = base / "note.txt"
            good.write_bytes(b"hello")
            self.assertEqual(bluetooth_obex.validate_send_file(str(good)), str(good))

            link = base / "link.txt"
            os.symlink(good, link)
            with self.assertRaises(ValueError):
                bluetooth_obex.validate_send_file(str(link))

            subdir = base / "folder"
            subdir.mkdir()
            with self.assertRaises(ValueError):
                bluetooth_obex.validate_send_file(str(subdir))

            with self.assertRaises(ValueError):
                bluetooth_obex.validate_send_file("relative/note.txt")

            empty = base / "empty.txt"
            empty.write_bytes(b"")
            with self.assertRaises(ValueError):
                bluetooth_obex.validate_send_file(str(empty))

            if os.geteuid() != 0:
                unreadable = base / "secret.txt"
                unreadable.write_bytes(b"secret")
                unreadable.chmod(0o000)
                try:
                    with self.assertRaises(ValueError):
                        bluetooth_obex.validate_send_file(str(unreadable))
                finally:
                    unreadable.chmod(0o600)

            for bad in ("", None, 42, str(good) + "\n", str(base / "missing.txt")):
                with self.assertRaises(ValueError):
                    bluetooth_obex.validate_send_file(bad)

            fake_stat = os.stat_result((0o100644, 0, 0, 1, 0, 0, bluetooth_obex.MAX_SEND_BYTES + 1, 0, 0, 0))
            with mock.patch("os.lstat", return_value=fake_stat):
                with self.assertRaises(ValueError):
                    bluetooth_obex.validate_send_file(str(good))

    def test_sanitize_receive_filename(self):
        self.assertEqual(bluetooth_obex.sanitize_receive_filename("../../etc/passwd"), "passwd")
        self.assertEqual(bluetooth_obex.sanitize_receive_filename("..\\..\\evil.exe"), "evil.exe")
        self.assertEqual(bluetooth_obex.sanitize_receive_filename(".bashrc"), "bashrc")
        self.assertEqual(bluetooth_obex.sanitize_receive_filename("...hidden.txt"), "hidden.txt")
        self.assertEqual(bluetooth_obex.sanitize_receive_filename("pic\x00\r\n\x7f.jpg"), "pic.jpg")
        for fallback in ("", ".", "..", "...", "   ", "\x00\x01", "../../", None, 123):
            self.assertEqual(bluetooth_obex.sanitize_receive_filename(fallback), "bluetooth-file")

        long_vi = "tài_liệu_tiếng_việt_" * 20 + ".pdf"
        cleaned = bluetooth_obex.sanitize_receive_filename(long_vi)
        self.assertLessEqual(len(cleaned.encode("utf-8")), 180)
        self.assertTrue(cleaned.endswith(".pdf"))
        self.assertEqual(cleaned.encode("utf-8").decode("utf-8"), cleaned)

    def test_unique_download_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve() / "Downloads"
            first = bluetooth_obex.unique_download_path(base, "file.txt")
            self.assertEqual(first, base / "file.txt")
            first.write_text("one", encoding="utf-8")

            second = bluetooth_obex.unique_download_path(base, "file.txt")
            self.assertEqual(second, base / "file (1).txt")
            second.write_text("two", encoding="utf-8")

            third = bluetooth_obex.unique_download_path(base, "file.txt")
            self.assertEqual(third, base / "file (2).txt")

            safe = bluetooth_obex.unique_download_path(base, "../../etc/passwd")
            self.assertEqual(safe.resolve(strict=False).parent, base.resolve())
            self.assertEqual(safe.name, "passwd")

            with mock.patch.object(bluetooth_obex, "sanitize_receive_filename", return_value="../escape.txt"):
                with self.assertRaises(ValueError):
                    bluetooth_obex.unique_download_path(base, "ignored")

            dangling = base / "trap.txt"
            os.symlink(base / "nonexistent-target", dangling)
            with self.assertRaises(ValueError):
                bluetooth_obex.unique_download_path(base, "trap.txt")

            dir_link = Path(tmp).resolve() / "link-downloads"
            os.symlink(base, dir_link)
            with self.assertRaises(ValueError):
                bluetooth_obex.unique_download_path(dir_link, "ok.txt")

    def test_bluetooth_obex_lazy_import_does_not_load_gi(self):
        code = (
            f"import sys; sys.path.insert(0, {str(SCRIPTS_DIR)!r}); "
            "import bluetooth_obex; "
            "assert 'gi' not in sys.modules, 'gi was imported eagerly'"
        )
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)


class TestObexWorkerTransitions(unittest.TestCase):
    def test_receive_accept_decline_timeout_cancel_send_and_close(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            downloads = base / "Downloads"
            sample = base / "send.bin"
            sample.write_bytes(b"0123456789")

            def sync_handler(_bus_name, path, iface, method, params):
                if method == "GetNameOwner":
                    return _FakeVariant("(s)", (":1.50",))
                if method == "GetAll" and params.value == ("org.bluez.obex.Transfer1",):
                    return _FakeVariant(
                        "(a{sv})",
                        (
                            {
                                "Name": "../../incoming.txt",
                                "Size": 1024,
                                "Session": "/org/bluez/obex/server/session1",
                            },
                        ),
                    )
                if method == "GetAll" and params.value == ("org.bluez.obex.Session1",):
                    return _FakeVariant("(a{sv})", ({"Destination": "AA:BB:CC:DD:EE:FF"},))
                return _FakeVariant("()", ())

            def async_handler(_bus_name, _path, _iface, method, _params):
                if method == "CreateSession":
                    return ("ok", _FakeVariant("(o)", ("/org/bluez/obex/client/session2",)))
                if method == "SendFile":
                    return (
                        "ok",
                        _FakeVariant(
                            "(oa{sv})",
                            (
                                "/org/bluez/obex/client/session2/transfer1",
                                {"Status": "queued", "Size": 10, "Transferred": 0},
                            ),
                        ),
                    )
                return ("ok", _FakeVariant("()", ()))

            bus = _FakeBus(sync_handler, async_handler)
            loop = _FakeLoop()
            fake_glib = _FakeGLib()
            emitted = []

            with mock.patch.object(bluetooth_obex, "Gio", _FakeGio, create=True), \
                 mock.patch.object(bluetooth_obex, "GLib", fake_glib, create=True):
                worker = bluetooth_obex.ObexWorker(bus, loop, emitted.append, downloads_dir=downloads)
                self.assertTrue(emitted[-1]["ready"])
                self.assertFalse(emitted[-1]["receiving"])

                worker.command({"action": "receive", "enabled": True})
                self.assertTrue(emitted[-1]["receiving"])
                self.assertEqual(bus.async_calls[-1][3], "RegisterAgent")

                inv1 = _FakeInvocation()
                worker.agent_call(
                    bus,
                    ":1.50",
                    bluetooth_obex.OBEX_AGENT_PATH,
                    "org.bluez.obex.Agent1",
                    "AuthorizePush",
                    _FakeVariant("(o)", ("/org/bluez/obex/server/session1/transfer1",)),
                    inv1,
                )
                self.assertEqual(emitted[-1]["incoming"]["filename"], "incoming.txt")
                self.assertEqual(emitted[-1]["incoming"]["size"], 1024)
                self.assertEqual(emitted[-1]["incoming"]["address"], "AA:BB:CC:DD:EE:FF")
                token1 = emitted[-1]["incoming"]["token"]
                self.assertEqual(len(fake_glib.timers), 1)

                worker.command({"action": "respond", "token": token1, "accept": True})
                expected_target = str(downloads / "incoming.txt")
                self.assertEqual(inv1.returned.signature, "(s)")
                self.assertEqual(inv1.returned.value, (expected_target,))
                self.assertEqual(emitted[-1]["incoming"], {})
                self.assertEqual(emitted[-1]["transfer"]["direction"], "receive")
                self.assertEqual(emitted[-1]["transfer"]["filename"], "incoming.txt")

                worker.properties_changed(
                    bus,
                    ":1.50",
                    "/org/bluez/obex/server/session1/transfer1",
                    "org.freedesktop.DBus.Properties",
                    "PropertiesChanged",
                    _FakeVariant("(sa{sv}as)", ("org.bluez.obex.Transfer1", {"Status": "active", "Transferred": 512}, [])),
                )
                self.assertEqual(emitted[-1]["transfer"]["transferred"], 512)
                self.assertEqual(emitted[-1]["transfer"]["status"], "active")

                worker.properties_changed(
                    bus,
                    ":1.50",
                    "/org/bluez/obex/server/session1/transfer1",
                    "org.freedesktop.DBus.Properties",
                    "PropertiesChanged",
                    _FakeVariant("(sa{sv}as)", ("org.bluez.obex.Transfer1", {"Status": "complete", "Transferred": 1024}, [])),
                )
                self.assertIsNone(emitted[-1]["transfer"])
                self.assertEqual(
                    emitted[-1]["lastCompleted"],
                    {
                        "direction": "receive",
                        "filename": "incoming.txt",
                        "savedPath": expected_target,
                        "status": "complete",
                    },
                )

                inv2 = _FakeInvocation()
                worker.agent_call(
                    bus,
                    ":1.50",
                    bluetooth_obex.OBEX_AGENT_PATH,
                    "org.bluez.obex.Agent1",
                    "AuthorizePush",
                    _FakeVariant("(o)", ("/org/bluez/obex/server/session1/transfer2",)),
                    inv2,
                )
                token2 = emitted[-1]["incoming"]["token"]
                worker.command({"action": "respond", "token": token2, "accept": False})
                self.assertEqual(inv2.dbus_error[0], "org.bluez.obex.Error.Rejected")
                self.assertEqual(emitted[-1]["incoming"], {})

                inv3 = _FakeInvocation()
                worker.agent_call(
                    bus,
                    ":1.50",
                    bluetooth_obex.OBEX_AGENT_PATH,
                    "org.bluez.obex.Agent1",
                    "AuthorizePush",
                    _FakeVariant("(o)", ("/org/bluez/obex/server/session1/transfer3",)),
                    inv3,
                )
                worker.prompt_expired()
                self.assertEqual(inv3.dbus_error[0], "org.bluez.obex.Error.Rejected")
                self.assertEqual(emitted[-1]["incoming"], {})

                bus.async_calls.clear()
                worker.command({"action": "send", "address": "aa:bb:cc:dd:ee:ff", "path": str(sample)})
                self.assertEqual([c[3] for c in bus.async_calls], ["CreateSession", "SendFile"])
                self.assertEqual(emitted[-1]["transfer"]["direction"], "send")
                self.assertEqual(emitted[-1]["transfer"]["address"], "AA:BB:CC:DD:EE:FF")

                worker.command({"action": "cancel"})
                self.assertEqual([c[3] for c in bus.async_calls[-2:]], ["Cancel", "RemoveSession"])
                self.assertIsNone(emitted[-1]["transfer"])

                bus.async_calls.clear()
                worker.command({"action": "close"})
                self.assertEqual(bus.async_calls[-1][3], "UnregisterAgent")
                self.assertEqual(loop.quit_count, 1)


if __name__ == "__main__":
    unittest.main()
