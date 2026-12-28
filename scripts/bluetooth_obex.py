#!/usr/bin/python3
"""On-demand BlueZ OBEX Object Push send/receive worker, using JSON lines and Gio."""

# SPDX-License-Identifier: AGPL-3.0-or-later
import json
import os
import pathlib
import re
import signal
import stat
import sys
import uuid


BT_ADDR_RE = re.compile(r"^(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$")
MAX_SEND_BYTES = 2 * 1024 * 1024 * 1024
OBEX_BUS_NAME = "org.bluez.obex"
OBEX_AGENT_PATH = "/org/lme/Shell/ObexAgent"
OBEX_AGENT_XML = """<node><interface name="org.bluez.obex.Agent1">
<method name="Release"/><method name="Cancel"/>
<method name="AuthorizePush"><arg type="o" direction="in"/><arg type="s" direction="out"/></method>
</interface></node>"""


def validate_bt_address(address):
    if not isinstance(address, str) or not BT_ADDR_RE.fullmatch(address):
        raise ValueError("Invalid Bluetooth device address")
    return address.upper()


def validate_send_file(raw_path):
    if (
        not isinstance(raw_path, str)
        or not raw_path
        or any(ord(c) < 32 or ord(c) == 127 for c in raw_path)
    ):
        raise ValueError("Invalid file path")
    path = pathlib.Path(raw_path)
    if not path.is_absolute():
        raise ValueError("File path must be absolute")
    if path.is_symlink():
        raise ValueError("Symlinks cannot be sent over Bluetooth")
    try:
        st = os.lstat(path)
    except OSError as exc:
        raise ValueError("Cannot access file: " + str(exc)) from exc
    if stat.S_ISLNK(st.st_mode):
        raise ValueError("Symlinks cannot be sent over Bluetooth")
    if not stat.S_ISREG(st.st_mode):
        raise ValueError("Only regular files can be sent over Bluetooth")
    if not os.access(path, os.R_OK):
        raise ValueError("File is not readable")
    if st.st_size <= 0:
        raise ValueError("Cannot send an empty file")
    if st.st_size > MAX_SEND_BYTES:
        raise ValueError("File exceeds the 2 GiB transfer limit")
    return str(path.resolve())


def _truncate_utf8(text, max_bytes):
    encoded = text.encode("utf-8")
    if len(encoded) <= max_bytes:
        return text
    return encoded[:max_bytes].decode("utf-8", errors="ignore")


def _truncate_utf8_filename(name, max_bytes=180):
    if len(name.encode("utf-8")) <= max_bytes:
        return name
    stem, dot, ext = name.rpartition(".")
    if dot and stem and ext:
        suffix = "." + ext
        suffix_bytes = len(suffix.encode("utf-8"))
        if suffix_bytes < max_bytes:
            truncated_stem = _truncate_utf8(stem, max_bytes - suffix_bytes).rstrip(".")
            if truncated_stem:
                return truncated_stem + suffix
    truncated = _truncate_utf8(name, max_bytes).lstrip(".")
    return truncated or "bluetooth-file"


def sanitize_receive_filename(raw):
    if not isinstance(raw, str):
        return "bluetooth-file"
    name = re.split(r"[/\\]", raw)[-1]
    name = "".join(c for c in name if ord(c) >= 32 and ord(c) != 127)
    name = re.sub(r"[/\\\x00]", "_", name)
    name = name.strip().lstrip(".")
    if not name or name in (".", ".."):
        return "bluetooth-file"
    return _truncate_utf8_filename(name, 180)


def unique_download_path(directory, raw_filename):
    base = pathlib.Path(directory)
    if base.is_symlink():
        raise ValueError("Download directory cannot be a symlink")
    base.mkdir(parents=True, exist_ok=True)
    if base.is_symlink() or not base.is_dir():
        raise ValueError("Download directory is invalid")
    base_resolved = base.resolve()
    clean = sanitize_receive_filename(raw_filename)
    stem, dot, ext = clean.rpartition(".")
    has_ext = bool(dot and stem and ext)
    suffix = "." + ext if has_ext else ""
    base_stem = stem if has_ext else clean

    for index in range(10000):
        if index == 0:
            filename = clean
        else:
            tag = f" ({index})"
            if has_ext:
                budget = max(1, 180 - len((tag + suffix).encode("utf-8")))
                filename = _truncate_utf8(base_stem, budget) + tag + suffix
            else:
                budget = max(1, 180 - len(tag.encode("utf-8")))
                filename = _truncate_utf8(base_stem, budget) + tag
        candidate = base / filename
        if candidate.is_symlink():
            raise ValueError("Refusing symlink download target")
        if candidate.resolve(strict=False).parent != base_resolved:
            raise ValueError("Download path escapes target directory")
        if not candidate.exists():
            return candidate
    raise ValueError("Too many duplicate files in download directory")


class ObexWorker:
    def __init__(self, bus, loop, emit, downloads_dir=None):
        self.bus = bus
        self.loop = loop
        self.emit = emit
        self.downloads_dir = (
            pathlib.Path(downloads_dir)
            if downloads_dir is not None
            else pathlib.Path.home() / "Downloads"
        )
        self.owner = ""
        self.ready = False
        self.receiving = False
        self.agent_registered = False
        self.transfer = None
        self.incoming = {}
        self.pending_invocation = None
        self.pending_transfer_path = ""
        self.pending_saved_path = ""
        self.prompt_timer = 0
        self.session_path = ""
        self.last_completed = None
        self.error = ""
        self.generation = 0
        self.closing = False
        bus.register_object(
            OBEX_AGENT_PATH,
            Gio.DBusNodeInfo.new_for_xml(OBEX_AGENT_XML).interfaces[0],
            self.agent_call,
            None,
            None,
        )
        bus.signal_subscribe(
            "org.freedesktop.DBus",
            "org.freedesktop.DBus",
            "NameOwnerChanged",
            "/org/freedesktop/DBus",
            OBEX_BUS_NAME,
            Gio.DBusSignalFlags.NONE,
            self.owner_changed,
        )
        bus.signal_subscribe(
            OBEX_BUS_NAME,
            "org.freedesktop.DBus.Properties",
            "PropertiesChanged",
            None,
            None,
            Gio.DBusSignalFlags.NONE,
            self.properties_changed,
        )
        self.initialize()

    def call(self, path, interface, method, signature="()", args=(), callback=None, timeout=15000):
        generation = self.generation

        def done(bus, result):
            try:
                reply = bus.call_finish(result)
                error = None
            except GLib.Error as exc:
                reply, error = None, str(exc)
            if generation != self.generation:
                return
            if callback:
                callback(reply, error)
            elif error:
                self.error = error
                self.publish()

        self.bus.call(
            OBEX_BUS_NAME,
            path,
            interface,
            method,
            GLib.Variant(signature, args),
            None,
            Gio.DBusCallFlags.NONE,
            timeout,
            None,
            done,
        )

    def _get_name_owner(self):
        return self.bus.call_sync(
            "org.freedesktop.DBus",
            "/org/freedesktop/DBus",
            "org.freedesktop.DBus",
            "GetNameOwner",
            GLib.Variant("(s)", (OBEX_BUS_NAME,)),
            None,
            Gio.DBusCallFlags.NONE,
            2000,
            None,
        ).unpack()[0]

    def initialize(self):
        try:
            try:
                self.owner = self._get_name_owner()
            except GLib.Error:
                self.bus.call_sync(
                    "org.freedesktop.DBus",
                    "/org/freedesktop/DBus",
                    "org.freedesktop.DBus",
                    "StartServiceByName",
                    GLib.Variant("(su)", (OBEX_BUS_NAME, 0)),
                    None,
                    Gio.DBusCallFlags.NONE,
                    3000,
                    None,
                )
                self.owner = self._get_name_owner()
            self.ready = True
            self.error = ""
        except GLib.Error as exc:
            self.ready = False
            self.error = "OBEX service unavailable: " + str(exc)
        self.publish()

    def owner_changed(self, bus, sender, path, iface, name, params):
        _, _old, new = params.unpack()
        self.generation += 1
        self.ready = False
        self.receiving = False
        self.agent_registered = False
        self.reject_pending("org.bluez.obex.Error.Canceled", "OBEX service disconnected")
        self.transfer = None
        self.pending_saved_path = ""
        self.session_path = ""
        self.owner = new
        if new:
            self.initialize()
        else:
            self.error = "Bluetooth OBEX service disconnected"
            self.publish()

    def stop_timer(self, name):
        timer = getattr(self, name)
        if timer:
            GLib.source_remove(timer)
            setattr(self, name, 0)

    def publish(self):
        if not self.closing:
            self.emit(
                dict(
                    ready=self.ready,
                    receiving=self.receiving,
                    transfer=dict(self.transfer) if self.transfer is not None else None,
                    incoming=dict(self.incoming),
                    lastCompleted=dict(self.last_completed)
                    if self.last_completed is not None
                    else None,
                    error=self.error,
                )
            )

    def reject_pending(self, dbus_error, message):
        self.stop_timer("prompt_timer")
        invocation = self.pending_invocation
        self.pending_invocation = None
        self.pending_transfer_path = ""
        self.incoming = {}
        if invocation is not None:
            invocation.return_dbus_error(dbus_error, message)

    def _get_properties(self, path, iface):
        try:
            reply = self.bus.call_sync(
                OBEX_BUS_NAME,
                path,
                "org.freedesktop.DBus.Properties",
                "GetAll",
                GLib.Variant("(s)", (iface,)),
                None,
                Gio.DBusCallFlags.NONE,
                2000,
                None,
            )
            props = reply.unpack()[0]
            return props if isinstance(props, dict) else {}
        except GLib.Error:
            return {}

    def _remove_session(self, session_path):
        if not session_path:
            return
        if self.session_path == session_path:
            self.session_path = ""
        self.call(
            "/org/bluez/obex",
            "org.bluez.obex.Client1",
            "RemoveSession",
            "(o)",
            (session_path,),
            callback=lambda _r, _e: None,
        )

    def _finish_transfer(self, status):
        current = self.transfer
        if current is None:
            return
        saved_path = (
            self.pending_saved_path
            if current["direction"] == "receive" and status == "complete"
            else ""
        )
        self.last_completed = dict(
            direction=current["direction"],
            filename=current["filename"],
            savedPath=saved_path,
            status=status,
        )
        self.transfer = None
        self.pending_saved_path = ""
        if status == "error" and not self.error:
            self.error = "Bluetooth file transfer failed"
        if self.session_path:
            self._remove_session(self.session_path)
        self.publish()

    def properties_changed(self, bus, sender, path, iface, name, params):
        target_iface, changes, _invalidated = params.unpack()
        if target_iface != "org.bluez.obex.Transfer1":
            return
        if self.transfer is None or path != self.transfer.get("path"):
            return
        if "Status" in changes:
            self.transfer["status"] = str(changes["Status"])
        if "Transferred" in changes:
            self.transfer["transferred"] = int(changes["Transferred"])
        if "Size" in changes:
            self.transfer["size"] = int(changes["Size"])
        if "Name" in changes and self.transfer["direction"] == "receive" and not self.transfer["filename"]:
            self.transfer["filename"] = sanitize_receive_filename(changes["Name"])
        if "Filename" in changes and self.transfer["direction"] == "receive" and changes["Filename"]:
            self.pending_saved_path = str(changes["Filename"])
        if self.transfer["status"] in ("complete", "error"):
            self._finish_transfer(self.transfer["status"])
        else:
            self.publish()

    def agent_call(self, bus, sender, path, interface, method, params, invocation):
        if self.owner and sender != self.owner:
            invocation.return_dbus_error(
                "org.bluez.obex.Error.Rejected", "Only BlueZ OBEX may call this agent"
            )
            return
        if method == "Release":
            self.reject_pending("org.bluez.obex.Error.Canceled", "OBEX agent released")
            self.receiving = False
            self.agent_registered = False
            invocation.return_value(GLib.Variant("()", ()))
            self.publish()
            return
        if method == "Cancel":
            self.reject_pending("org.bluez.obex.Error.Canceled", "Incoming transfer canceled")
            invocation.return_value(GLib.Variant("()", ()))
            self.publish()
            return
        if method != "AuthorizePush":
            invocation.return_dbus_error(
                "org.bluez.obex.Error.Rejected", "Unsupported OBEX agent method"
            )
            return
        if not self.receiving or self.closing:
            invocation.return_dbus_error(
                "org.bluez.obex.Error.Rejected", "Not accepting incoming files"
            )
            return
        if self.pending_invocation is not None or self.transfer is not None:
            invocation.return_dbus_error(
                "org.bluez.obex.Error.Rejected", "Another transfer is already in progress"
            )
            return
        transfer_path = params.unpack()[0]
        props = self._get_properties(transfer_path, "org.bluez.obex.Transfer1")
        address = ""
        session_path = props.get("Session")
        if isinstance(session_path, str) and session_path:
            session_props = self._get_properties(session_path, "org.bluez.obex.Session1")
            dest = session_props.get("Destination")
            if isinstance(dest, str):
                address = dest
        filename = sanitize_receive_filename(props.get("Name", ""))
        size = int(props.get("Size") or 0)
        self.pending_invocation = invocation
        self.pending_transfer_path = transfer_path
        self.incoming = dict(
            token=uuid.uuid4().hex,
            filename=filename,
            size=size,
            address=address,
        )
        self.stop_timer("prompt_timer")
        self.prompt_timer = GLib.timeout_add_seconds(60, self.prompt_expired)
        self.publish()

    def prompt_expired(self):
        self.prompt_timer = 0
        self.reject_pending("org.bluez.obex.Error.Rejected", "Incoming transfer prompt timed out")
        self.error = "Incoming transfer prompt timed out"
        self.publish()
        return False

    def receive(self, enabled):
        if type(enabled) is not bool:
            raise ValueError("Receive state must be boolean")
        if not self.ready:
            raise ValueError("Bluetooth OBEX service is not ready")
        if enabled:
            if self.receiving:
                return
            self.error = ""

            def registered(_reply, error):
                if error:
                    self.error = error
                    self.receiving = False
                    self.agent_registered = False
                else:
                    self.agent_registered = True
                    self.receiving = True
                self.publish()

            self.call(
                "/org/bluez/obex",
                "org.bluez.obex.AgentManager1",
                "RegisterAgent",
                "(o)",
                (OBEX_AGENT_PATH,),
                callback=registered,
            )
        else:
            self.reject_pending("org.bluez.obex.Error.Canceled", "Receive mode disabled")
            was_registered = self.agent_registered or self.receiving
            self.receiving = False
            self.agent_registered = False
            if was_registered:
                self.call(
                    "/org/bluez/obex",
                    "org.bluez.obex.AgentManager1",
                    "UnregisterAgent",
                    "(o)",
                    (OBEX_AGENT_PATH,),
                    callback=lambda _r, _e: self.publish(),
                )

    def respond(self, request):
        if not self.incoming or request.get("token") != self.incoming.get("token"):
            raise ValueError("This transfer prompt is no longer active")
        if type(request.get("accept")) is not bool:
            raise ValueError("Transfer decision must be boolean")
        accept = request["accept"]
        self.stop_timer("prompt_timer")
        invocation = self.pending_invocation
        transfer_path = self.pending_transfer_path
        info = dict(self.incoming)
        self.pending_invocation = None
        self.pending_transfer_path = ""
        self.incoming = {}
        if not accept:
            if invocation is not None:
                invocation.return_dbus_error(
                    "org.bluez.obex.Error.Rejected", "Transfer declined"
                )
            return
        try:
            target = unique_download_path(self.downloads_dir, info["filename"])
        except ValueError as exc:
            if invocation is not None:
                invocation.return_dbus_error("org.bluez.obex.Error.Rejected", str(exc))
            raise
        self.error = ""
        self.pending_saved_path = str(target)
        self.transfer = dict(
            direction="receive",
            path=transfer_path,
            filename=target.name,
            address=info.get("address", ""),
            status="queued",
            transferred=0,
            size=info.get("size", 0),
        )
        if invocation is not None:
            invocation.return_value(GLib.Variant("(s)", (str(target),)))

    def send(self, address, raw_path):
        if not self.ready:
            raise ValueError("Bluetooth OBEX service is not ready")
        if self.transfer is not None or self.pending_invocation is not None:
            raise ValueError("Another transfer is already in progress")
        clean_address = validate_bt_address(address)
        file_path = validate_send_file(raw_path)
        file_size = os.path.getsize(file_path)
        filename = pathlib.Path(file_path).name
        self.error = ""
        self.transfer = dict(
            direction="send",
            path="",
            filename=filename,
            address=clean_address,
            status="connecting",
            transferred=0,
            size=file_size,
        )

        def session_created(reply, error):
            if error:
                self.transfer = None
                self.error = error
                self.publish()
                return
            session_path = reply.unpack()[0]
            if self.closing or self.transfer is None:
                self._remove_session(session_path)
                return
            self.session_path = session_path

            def file_queued(send_reply, send_error):
                if send_error:
                    self.transfer = None
                    self.error = send_error
                    self._remove_session(session_path)
                    self.publish()
                    return
                if self.closing or self.transfer is None:
                    self._remove_session(session_path)
                    return
                transfer_path, props = send_reply.unpack()
                props = props if isinstance(props, dict) else {}
                status = str(props.get("Status") or "queued")
                self.transfer = dict(
                    direction="send",
                    path=transfer_path,
                    filename=filename,
                    address=clean_address,
                    status=status,
                    transferred=int(props.get("Transferred") or 0),
                    size=int(props.get("Size") or file_size),
                )
                if status in ("complete", "error"):
                    self._finish_transfer(status)
                else:
                    self.publish()

            self.call(
                session_path,
                "org.bluez.obex.ObjectPush1",
                "SendFile",
                "(s)",
                (file_path,),
                callback=file_queued,
                timeout=30000,
            )

        self.call(
            "/org/bluez/obex",
            "org.bluez.obex.Client1",
            "CreateSession",
            "(sa{sv})",
            (clean_address, {"Target": GLib.Variant("s", "opp")}),
            callback=session_created,
            timeout=30000,
        )

    def cancel(self):
        if self.pending_invocation is not None or self.incoming:
            self.reject_pending("org.bluez.obex.Error.Rejected", "Transfer canceled")
            return
        if self.transfer is not None:
            transfer_path = self.transfer.get("path", "")
            self.transfer = None
            self.pending_saved_path = ""
            if transfer_path:
                self.call(
                    transfer_path,
                    "org.bluez.obex.Transfer1",
                    "Cancel",
                    callback=lambda _r, _e: None,
                )
            if self.session_path:
                self._remove_session(self.session_path)

    def command(self, request):
        try:
            if not isinstance(request, dict) or not isinstance(
                request.get("action"), str
            ):
                raise ValueError("Expected an OBEX action")
            action = request["action"]
            if action == "receive":
                self.receive(request.get("enabled"))
            elif action == "respond":
                self.respond(request)
            elif action == "send":
                self.send(request.get("address"), request.get("path"))
            elif action == "cancel":
                self.cancel()
            elif action == "close":
                self.close()
                return
            else:
                raise ValueError("Unknown OBEX action")
        except (ValueError, TypeError) as exc:
            self.error = str(exc)
        self.publish()

    def close(self):
        if self.closing:
            return False
        self.closing = True
        self.reject_pending("org.bluez.obex.Error.Canceled", "OBEX worker closing")
        if self.transfer is not None and self.transfer.get("path"):
            self.call(
                self.transfer["path"],
                "org.bluez.obex.Transfer1",
                "Cancel",
                callback=lambda _r, _e: None,
            )
        self.transfer = None
        self.pending_saved_path = ""
        if self.session_path:
            self._remove_session(self.session_path)
        if self.ready and self.agent_registered:
            self.agent_registered = False
            self.receiving = False
            self.call(
                "/org/bluez/obex",
                "org.bluez.obex.AgentManager1",
                "UnregisterAgent",
                "(o)",
                (OBEX_AGENT_PATH,),
                callback=lambda _r, _e: self.loop.quit(),
            )
            GLib.timeout_add(1500, self.loop.quit)
        else:
            self.receiving = False
            self.loop.quit()
        return False


def main():
    global Gio, GLib

    def emit(value):
        print(json.dumps(value, ensure_ascii=False), flush=True)

    try:
        import gi
        from gi.repository import Gio, GLib
    except ImportError:
        emit(
            {
                "error": "Bluetooth file transfer needs python3-gobject-base (Gio/GLib). Install it with DNF.",
                "ready": False,
            }
        )
        return 1
    loop = GLib.MainLoop()
    try:
        worker = ObexWorker(Gio.bus_get_sync(Gio.BusType.SESSION, None), loop, emit)
    except GLib.Error as exc:
        emit({"error": "Cannot connect to the session bus: " + str(exc), "ready": False})
        return 1
    pending = bytearray()
    os.set_blocking(sys.stdin.fileno(), False)

    def read(channel, condition):
        try:
            data = os.read(sys.stdin.fileno(), 65536)
        except BlockingIOError:
            return True
        if not data:
            worker.close()
            return False
        pending.extend(data)
        while b"\n" in pending:
            line, _, rest = pending.partition(b"\n")
            pending[:] = rest
            try:
                if len(line) > 65536:
                    raise ValueError("OBEX request is too large")
                worker.command(json.loads(line))
            except (ValueError, UnicodeError) as exc:
                worker.error = str(exc)
                worker.publish()
        if len(pending) > 65536:
            worker.error = "OBEX request is too large"
            worker.publish()
            worker.close()
            return False
        return True

    GLib.io_add_watch(sys.stdin, GLib.IO_IN | GLib.IO_HUP, read)
    for sig in (signal.SIGTERM, signal.SIGINT):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, worker.close)
    loop.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
