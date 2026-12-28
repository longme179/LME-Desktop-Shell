#!/usr/bin/env python3
"""Standalone one-shot CLI for NetworkManager profile inspection and editing."""
# SPDX-License-Identifier: AGPL-3.0-or-later
from __future__ import annotations

import json
import os
import re
import sys

_UUID_RE = re.compile(r"^[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$")
_IFACE_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.:-]{0,62}$")
_HEX64_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_INT_PREFIX_RE = re.compile(r"^-?[0-9]+")
_ROUTE_BLOCK_RE = re.compile(r"\{([^}]*)\}")

_CONN_TYPES = {
    "802-11-wireless": "wifi",
    "wifi": "wifi",
    "802-3-ethernet": "ethernet",
    "ethernet": "ethernet",
    "vpn": "vpn",
    "wireguard": "wireguard",
}
_DEVICE_KINDS = frozenset({"wifi", "ethernet", "vpn", "wireguard"})
_METERED_VALUES = frozenset({"unknown", "yes", "no"})
_IPV4_METHODS = frozenset({"auto", "manual", "link-local", "shared", "disabled"})
_IPV6_METHODS = frozenset({"auto", "manual", "link-local", "disabled", "ignore"})
_JOIN_SECURITY = frozenset({"none", "wpa-psk", "sae"})
_HOTSPOT_SECURITY = frozenset({"wpa-psk", "sae"})
_HOTSPOT_BANDS = frozenset({"", "bg", "a"})

_DETAIL_FIELDS = ",".join(
    (
        "connection.uuid",
        "connection.id",
        "connection.type",
        "connection.interface-name",
        "connection.autoconnect",
        "connection.autoconnect-priority",
        "connection.metered",
        "connection.master",
        "connection.controller",
        "connection.slave-type",
        "connection.port-type",
        "802-11-wireless.ssid",
        "802-11-wireless.band",
        "802-11-wireless.hidden",
        "802-11-wireless.mode",
        "802-11-wireless-security.key-mgmt",
        "ipv4.method",
        "ipv4.addresses",
        "ipv4.gateway",
        "ipv4.dns",
        "ipv4.ignore-auto-dns",
        "ipv4.routes",
        "ipv6.method",
        "ipv6.addresses",
        "ipv6.gateway",
        "ipv6.dns",
        "ipv6.ignore-auto-dns",
        "ipv6.routes",
    )
)
_WIFI_SECRET_FIELDS = ",".join(
    (
        "connection.uuid",
        "802-11-wireless.ssid",
        "802-11-wireless.hidden",
        "802-11-wireless-security.key-mgmt",
    )
)


def _has_control_chars(value: str) -> bool:
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in value)


def _is_printable_ascii(value: str) -> bool:
    return all(32 <= ord(ch) <= 126 for ch in value)


def _clean_nmcli_val(value: str) -> str:
    return "" if value == "--" else value


def _split_nmcli(line: str) -> list[str]:
    fields: list[str] = []
    buf: list[str] = []
    escaped = False
    for ch in line:
        if escaped:
            buf.append(ch)
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == ":":
            fields.append("".join(buf))
            buf.clear()
        else:
            buf.append(ch)
    if escaped:
        buf.append("\\")
    fields.append("".join(buf))
    return fields


def _parse_key_value(line: str) -> tuple[str, str] | None:
    cut = -1
    for idx, ch in enumerate(line):
        if ch != ":":
            continue
        backslashes = 0
        probe = idx - 1
        while probe >= 0 and line[probe] == "\\":
            backslashes += 1
            probe -= 1
        if backslashes % 2 == 0:
            cut = idx
            break
    if cut < 0:
        return None
    key = line[:cut]
    raw_val = line[cut + 1 :]
    out: list[str] = []
    idx = 0
    end = len(raw_val)
    while idx < end:
        if raw_val[idx] == "\\" and idx + 1 < end and raw_val[idx + 1] == ":":
            out.append(":")
            idx += 2
        else:
            out.append(raw_val[idx])
            idx += 1
    return key, _clean_nmcli_val("".join(out))


def _parse_blocks(raw: str, start_key: str) -> list[dict[str, str]]:
    blocks: list[dict[str, str]] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        pair = _parse_key_value(line)
        if pair is None:
            continue
        key, value = pair
        if key == start_key:
            blocks.append({})
        if blocks:
            blocks[-1][key] = value
    return blocks


def _parse_csv_field(value: str) -> list[str]:
    if not value:
        return []
    result: list[str] = []
    for item in value.split(","):
        cleaned = _clean_nmcli_val(item.strip())
        if cleaned:
            result.append(cleaned)
    return result


def _parse_routes(value: str) -> list[str]:
    if not value or not value.strip():
        return []
    routes: list[str] = []
    braced = _ROUTE_BLOCK_RE.findall(value)
    if braced:
        for body in braced:
            fields: dict[str, str] = {}
            for part in body.split(","):
                if "=" not in part:
                    continue
                k, v = part.split("=", 1)
                fields[k.strip()] = v.strip()
            dest = fields.get("ip") or fields.get("dst") or ""
            nh = fields.get("nh") or ""
            mt = fields.get("mt") or ""
            if not dest:
                continue
            tokens = [dest]
            if nh:
                tokens.append(nh)
            if mt and mt.isdigit():
                tokens.append(mt)
            routes.append(" ".join(tokens))
        return routes
    for chunk in re.split(r"[,;]", value):
        tokens = chunk.strip().split()
        if len(tokens) >= 2:
            routes.append(" ".join(tokens[:3]))
    return routes


def _indexed_values(block: dict[str, str], prefix: str) -> list[str]:
    items: list[tuple[int, str]] = []
    for key, val in block.items():
        if not val or not key.startswith(prefix) or not key.endswith("]"):
            continue
        idx_text = key[len(prefix) : -1]
        if idx_text.isdigit():
            items.append((int(idx_text), val))
    items.sort(key=lambda pair: pair[0])
    return [val for _, val in items]


def parse_devices(raw: str) -> list[dict]:
    devices: list[dict] = []
    for block in _parse_blocks(raw, "GENERAL.DEVICE"):
        kind = block.get("GENERAL.TYPE", "")
        if kind not in _DEVICE_KINDS:
            continue
        iface = block.get("GENERAL.DEVICE", "")
        if not iface:
            continue
        state_match = _INT_PREFIX_RE.match(block.get("GENERAL.STATE", ""))
        state = int(state_match.group(0)) if state_match else 0
        raw_uuid = block.get("GENERAL.CON-UUID", "")
        active_uuid = raw_uuid.lower() if _UUID_RE.fullmatch(raw_uuid) else ""
        devices.append(
            {
                "interface": iface,
                "kind": kind,
                "state": state,
                "connected": state == 100,
                "connection": block.get("GENERAL.CONNECTION", ""),
                "activeUuid": active_uuid,
                "ip4": _indexed_values(block, "IP4.ADDRESS["),
                "ip6": _indexed_values(block, "IP6.ADDRESS["),
                "dns4": _indexed_values(block, "IP4.DNS["),
                "gateway4": block.get("IP4.GATEWAY", ""),
                "apSupported": block.get("WIFI-PROPERTIES.AP", "") == "yes",
            }
        )
    return devices


def parse_connection_list(raw: str) -> list[dict]:
    rows: list[dict] = []
    seen: set[str] = set()
    for line in raw.splitlines():
        if not line.strip():
            continue
        fields = _split_nmcli(line)
        if len(fields) < 5:
            continue
        raw_uuid = _clean_nmcli_val(fields[0].strip())
        if not _UUID_RE.fullmatch(raw_uuid):
            continue
        conn_uuid = raw_uuid.lower()
        base_kind = _CONN_TYPES.get(_clean_nmcli_val(fields[1].strip()), "")
        if not base_kind or conn_uuid in seen:
            continue
        seen.add(conn_uuid)
        state = _clean_nmcli_val(fields[4].strip())
        rows.append(
            {
                "uuid": conn_uuid,
                "baseKind": base_kind,
                "name": _clean_nmcli_val(fields[2]),
                "device": _clean_nmcli_val(fields[3].strip()),
                "active": state == "activated",
            }
        )
    return rows


def parse_profiles(list_rows: list[dict], detail_raw: str) -> list[dict]:
    details_by_uuid: dict[str, dict[str, str]] = {}
    for block in _parse_blocks(detail_raw, "connection.uuid"):
        raw_uuid = block.get("connection.uuid", "")
        if _UUID_RE.fullmatch(raw_uuid):
            details_by_uuid[raw_uuid.lower()] = block

    profiles: list[dict] = []
    for row in list_rows:
        conn_uuid = row["uuid"]
        block = details_by_uuid.get(conn_uuid)
        if block is None:
            continue
        if (
            block.get("connection.master")
            or block.get("connection.controller")
            or block.get("connection.slave-type")
            or block.get("connection.port-type")
        ):
            continue
        base_kind = _CONN_TYPES.get(block.get("connection.type", ""), row["baseKind"])
        if not base_kind:
            continue
        mode = block.get("802-11-wireless.mode", "")
        kind = "hotspot" if base_kind == "wifi" and mode == "ap" else base_kind
        raw_prio = block.get("connection.autoconnect-priority", "")
        try:
            priority = int(raw_prio) if raw_prio else 0
        except ValueError:
            priority = 0
        raw_metered = block.get("connection.metered", "unknown")
        metered = raw_metered if raw_metered in _METERED_VALUES else "unknown"
        is_wifi = base_kind == "wifi"
        profiles.append(
            {
                "uuid": conn_uuid,
                "name": block.get("connection.id", "") or row["name"],
                "kind": kind,
                "interface": block.get("connection.interface-name", ""),
                "active": row["active"],
                "device": row["device"] if row["active"] else "",
                "autoconnect": block.get("connection.autoconnect", "yes") != "no",
                "priority": priority,
                "metered": metered,
                "wifi": {
                    "ssid": block.get("802-11-wireless.ssid", "") if is_wifi else "",
                    "band": block.get("802-11-wireless.band", "") if is_wifi else "",
                    "hidden": (block.get("802-11-wireless.hidden", "") == "yes") if is_wifi else False,
                    "mode": (mode or "infrastructure") if is_wifi else "",
                    "security": block.get("802-11-wireless-security.key-mgmt", "") if is_wifi else "",
                },
                "ipv4": {
                    "method": block.get("ipv4.method", "") or "auto",
                    "addresses": _parse_csv_field(block.get("ipv4.addresses", "")),
                    "gateway": block.get("ipv4.gateway", ""),
                    "dns": _parse_csv_field(block.get("ipv4.dns", "")),
                    "ignoreAutoDns": block.get("ipv4.ignore-auto-dns", "") == "yes",
                    "routes": _parse_routes(block.get("ipv4.routes", "")),
                },
                "ipv6": {
                    "method": block.get("ipv6.method", "") or "auto",
                    "addresses": _parse_csv_field(block.get("ipv6.addresses", "")),
                    "gateway": block.get("ipv6.gateway", ""),
                    "dns": _parse_csv_field(block.get("ipv6.dns", "")),
                    "ignoreAutoDns": block.get("ipv6.ignore-auto-dns", "") == "yes",
                    "routes": _parse_routes(block.get("ipv6.routes", "")),
                },
            }
        )
    return profiles


def validate_uuid(value: object) -> str:
    if not isinstance(value, str) or not _UUID_RE.fullmatch(value):
        raise ValueError("Invalid connection UUID")
    return value.lower()


def _validate_name(value: object, label: str = "Connection name") -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 128 or _has_control_chars(value):
        raise ValueError(f"{label} must be 1 to 128 printable characters")
    return value


def _validate_ssid(value: object) -> str:
    if not isinstance(value, str) or not value or _has_control_chars(value):
        raise ValueError("SSID must be a non-empty string without control characters")
    if not (1 <= len(value.encode("utf-8")) <= 32):
        raise ValueError("SSID must be 1 to 32 UTF-8 bytes")
    return value


def _validate_ipv4_block(raw: object) -> dict:
    import ipaddress

    if not isinstance(raw, dict):
        raise ValueError("ipv4 settings must be an object")
    method = raw.get("method")
    if not isinstance(method, str) or method not in _IPV4_METHODS:
        raise ValueError("Invalid IPv4 method")

    raw_addresses = raw.get("addresses", [])
    if not isinstance(raw_addresses, list):
        raise ValueError("ipv4.addresses must be a list")
    addresses: list[str] = []
    for entry in raw_addresses:
        if not isinstance(entry, str) or "/" not in entry:
            raise ValueError(f"Invalid IPv4 CIDR address: {entry!r}")
        try:
            iface = ipaddress.IPv4Interface(entry.strip())
        except ValueError as exc:
            raise ValueError(f"Invalid IPv4 CIDR address: {entry!r}") from exc
        addresses.append(str(iface))

    if method == "manual" and not addresses:
        raise ValueError("Manual IPv4 requires at least one CIDR address")

    raw_gateway = raw.get("gateway", "")
    if raw_gateway is None:
        raw_gateway = ""
    if not isinstance(raw_gateway, str):
        raise ValueError("ipv4.gateway must be a string")
    gateway = raw_gateway.strip()
    if gateway:
        if not addresses:
            raise ValueError("IPv4 gateway requires at least one static address")
        try:
            gateway = str(ipaddress.IPv4Address(gateway))
        except ValueError as exc:
            raise ValueError(f"Invalid IPv4 gateway: {gateway!r}") from exc

    raw_dns = raw.get("dns", [])
    if not isinstance(raw_dns, list):
        raise ValueError("ipv4.dns must be a list")
    dns: list[str] = []
    for entry in raw_dns:
        if not isinstance(entry, str):
            raise ValueError(f"Invalid IPv4 DNS address: {entry!r}")
        try:
            dns.append(str(ipaddress.IPv4Address(entry.strip())))
        except ValueError as exc:
            raise ValueError(f"Invalid IPv4 DNS address: {entry!r}") from exc

    ignore_auto_dns = raw.get("ignoreAutoDns", False)
    if type(ignore_auto_dns) is not bool:
        raise ValueError("ipv4.ignoreAutoDns must be a boolean")

    raw_routes = raw.get("routes", [])
    if not isinstance(raw_routes, list):
        raise ValueError("ipv4.routes must be a list")
    routes: list[str] = []
    for entry in raw_routes:
        if not isinstance(entry, str):
            raise ValueError(f"Invalid IPv4 route: {entry!r}")
        parts = entry.strip().split()
        if len(parts) not in (2, 3) or "/" not in parts[0]:
            raise ValueError(f"Invalid IPv4 route: {entry!r}")
        try:
            net = ipaddress.IPv4Network(parts[0], strict=False)
            nh = ipaddress.IPv4Address(parts[1])
        except ValueError as exc:
            raise ValueError(f"Invalid IPv4 route: {entry!r}") from exc
        if len(parts) == 3:
            if not parts[2].isdigit() or int(parts[2]) > 4294967295:
                raise ValueError(f"Invalid IPv4 route metric: {parts[2]!r}")
            routes.append(f"{net} {nh} {int(parts[2])}")
        else:
            routes.append(f"{net} {nh}")

    return {
        "method": method,
        "addresses": addresses,
        "gateway": gateway,
        "dns": dns,
        "ignoreAutoDns": ignore_auto_dns,
        "routes": routes,
    }


def _validate_ipv6_block(raw: object) -> dict:
    import ipaddress

    if not isinstance(raw, dict):
        raise ValueError("ipv6 settings must be an object")
    method = raw.get("method")
    if not isinstance(method, str) or method not in _IPV6_METHODS:
        raise ValueError("Invalid IPv6 method")

    raw_addresses = raw.get("addresses", [])
    if not isinstance(raw_addresses, list):
        raise ValueError("ipv6.addresses must be a list")
    addresses: list[str] = []
    for entry in raw_addresses:
        if not isinstance(entry, str) or "/" not in entry:
            raise ValueError(f"Invalid IPv6 CIDR address: {entry!r}")
        try:
            iface = ipaddress.IPv6Interface(entry.strip())
        except ValueError as exc:
            raise ValueError(f"Invalid IPv6 CIDR address: {entry!r}") from exc
        addresses.append(str(iface))

    if method == "manual" and not addresses:
        raise ValueError("Manual IPv6 requires at least one CIDR address")

    raw_gateway = raw.get("gateway", "")
    if raw_gateway is None:
        raw_gateway = ""
    if not isinstance(raw_gateway, str):
        raise ValueError("ipv6.gateway must be a string")
    gateway = raw_gateway.strip()
    if gateway:
        if not addresses:
            raise ValueError("IPv6 gateway requires at least one static address")
        try:
            gateway = str(ipaddress.IPv6Address(gateway))
        except ValueError as exc:
            raise ValueError(f"Invalid IPv6 gateway: {gateway!r}") from exc

    raw_dns = raw.get("dns", [])
    if not isinstance(raw_dns, list):
        raise ValueError("ipv6.dns must be a list")
    dns: list[str] = []
    for entry in raw_dns:
        if not isinstance(entry, str):
            raise ValueError(f"Invalid IPv6 DNS address: {entry!r}")
        try:
            dns.append(str(ipaddress.IPv6Address(entry.strip())))
        except ValueError as exc:
            raise ValueError(f"Invalid IPv6 DNS address: {entry!r}") from exc

    ignore_auto_dns = raw.get("ignoreAutoDns", False)
    if type(ignore_auto_dns) is not bool:
        raise ValueError("ipv6.ignoreAutoDns must be a boolean")

    raw_routes = raw.get("routes", [])
    if not isinstance(raw_routes, list):
        raise ValueError("ipv6.routes must be a list")
    routes: list[str] = []
    for entry in raw_routes:
        if not isinstance(entry, str):
            raise ValueError(f"Invalid IPv6 route: {entry!r}")
        parts = entry.strip().split()
        if len(parts) not in (2, 3) or "/" not in parts[0]:
            raise ValueError(f"Invalid IPv6 route: {entry!r}")
        try:
            net = ipaddress.IPv6Network(parts[0], strict=False)
            nh = ipaddress.IPv6Address(parts[1])
        except ValueError as exc:
            raise ValueError(f"Invalid IPv6 route: {entry!r}") from exc
        if len(parts) == 3:
            if not parts[2].isdigit() or int(parts[2]) > 4294967295:
                raise ValueError(f"Invalid IPv6 route metric: {parts[2]!r}")
            routes.append(f"{net} {nh} {int(parts[2])}")
        else:
            routes.append(f"{net} {nh}")

    return {
        "method": method,
        "addresses": addresses,
        "gateway": gateway,
        "dns": dns,
        "ignoreAutoDns": ignore_auto_dns,
        "routes": routes,
    }


def validate_profile_update(payload: object) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object")
    out: dict[str, object] = {"uuid": validate_uuid(payload.get("uuid"))}

    if "name" in payload and payload["name"] is not None:
        out["name"] = _validate_name(payload["name"])

    if "autoconnect" in payload and payload["autoconnect"] is not None:
        if type(payload["autoconnect"]) is not bool:
            raise ValueError("autoconnect must be a boolean")
        out["autoconnect"] = payload["autoconnect"]

    if "priority" in payload and payload["priority"] is not None:
        prio = payload["priority"]
        if type(prio) is not int or not (-999 <= prio <= 999):
            raise ValueError("priority must be an integer between -999 and 999")
        out["priority"] = prio

    if "metered" in payload and payload["metered"] is not None:
        metered = payload["metered"]
        if not isinstance(metered, str) or metered not in _METERED_VALUES:
            raise ValueError("metered must be one of unknown, yes, no")
        out["metered"] = metered

    if "resetAuto" in payload and payload["resetAuto"] is not None:
        if type(payload["resetAuto"]) is not bool:
            raise ValueError("resetAuto must be a boolean")
        out["resetAuto"] = payload["resetAuto"]

    reactivate = payload.get("reactivate", False)
    if type(reactivate) is not bool:
        raise ValueError("reactivate must be a boolean")
    out["reactivate"] = reactivate

    if "ipv4" in payload and payload["ipv4"] is not None:
        out["ipv4"] = _validate_ipv4_block(payload["ipv4"])

    if "ipv6" in payload and payload["ipv6"] is not None:
        out["ipv6"] = _validate_ipv6_block(payload["ipv6"])

    return out


def build_modify_args(validated: dict) -> list[str]:
    args: list[str] = []
    if "name" in validated:
        args.extend(["connection.id", str(validated["name"])])
    if "autoconnect" in validated:
        args.extend(["connection.autoconnect", "yes" if validated["autoconnect"] else "no"])
    if "priority" in validated:
        args.extend(["connection.autoconnect-priority", str(validated["priority"])])
    if "metered" in validated:
        args.extend(["connection.metered", str(validated["metered"])])

    if validated.get("resetAuto"):
        args.extend(
            [
                "ipv4.gateway", "",
                "ipv4.addresses", "",
                "ipv4.method", "auto",
                "ipv4.dns", "",
                "ipv4.ignore-auto-dns", "no",
                "ipv4.routes", "",
                "ipv6.gateway", "",
                "ipv6.addresses", "",
                "ipv6.method", "auto",
                "ipv6.dns", "",
                "ipv6.ignore-auto-dns", "no",
                "ipv6.routes", "",
            ]
        )
        return args

    for family in ("ipv4", "ipv6"):
        block = validated.get(family)
        if not isinstance(block, dict):
            continue
        method = block["method"]
        addresses = ",".join(block["addresses"])
        gateway = block["gateway"]
        if method == "manual":
            args.extend([f"{family}.addresses", addresses, f"{family}.gateway", gateway, f"{family}.method", method])
        else:
            args.extend([f"{family}.gateway", gateway, f"{family}.addresses", addresses, f"{family}.method", method])
        args.extend(
            [
                f"{family}.dns", ",".join(block["dns"]),
                f"{family}.ignore-auto-dns", "yes" if block["ignoreAutoDns"] else "no",
                f"{family}.routes", ",".join(block["routes"]),
            ]
        )
    return args


def validate_join_hidden(payload: object) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object")
    ssid = _validate_ssid(payload.get("ssid"))
    security = payload.get("security")
    if not isinstance(security, str) or security not in _JOIN_SECURITY:
        raise ValueError("security must be one of none, wpa-psk, sae")

    raw_password = payload.get("password")
    if security == "none":
        if raw_password not in (None, ""):
            raise ValueError("Open networks do not accept a password")
        password = ""
    else:
        if not isinstance(raw_password, str):
            raise ValueError("Password is required for secured Wi-Fi networks")
        valid_passphrase = 8 <= len(raw_password) <= 63 and _is_printable_ascii(raw_password)
        valid_hex = security == "wpa-psk" and bool(_HEX64_RE.fullmatch(raw_password))
        if not (valid_passphrase or valid_hex):
            raise ValueError("Password must be 8 to 63 printable ASCII characters")
        password = raw_password

    raw_ifname = payload.get("ifname")
    if raw_ifname in (None, ""):
        ifname = ""
    else:
        if not isinstance(raw_ifname, str) or not _IFACE_RE.fullmatch(raw_ifname):
            raise ValueError("Invalid network interface name")
        ifname = raw_ifname

    return {"ssid": ssid, "security": security, "password": password, "ifname": ifname}


def validate_hotspot(payload: object) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object")
    raw_uuid = payload.get("uuid")
    conn_uuid = validate_uuid(raw_uuid) if raw_uuid not in (None, "") else ""
    name = _validate_name(payload.get("name"), "Hotspot name")
    ssid = _validate_ssid(payload.get("ssid"))

    password = payload.get("password")
    if not isinstance(password, str) or not (8 <= len(password) <= 63) or not _is_printable_ascii(password):
        raise ValueError("Hotspot password must be 8 to 63 printable ASCII characters")

    band = payload.get("band", "")
    if band is None:
        band = ""
    if not isinstance(band, str) or band not in _HOTSPOT_BANDS:
        raise ValueError("Hotspot band must be auto, bg, or a")

    security = payload.get("security")
    if not isinstance(security, str) or security not in _HOTSPOT_SECURITY:
        raise ValueError("Hotspot security must be wpa-psk or sae")

    return {
        "uuid": conn_uuid,
        "name": name,
        "ssid": ssid,
        "password": password,
        "band": band,
        "security": security,
    }


def _build_join_hidden_settings(validated: dict, conn_uuid: str) -> dict[str, dict[str, object]]:
    connection: dict[str, object] = {
        "id": validated["ssid"],
        "type": "802-11-wireless",
        "uuid": conn_uuid,
        "autoconnect": True,
    }
    if validated["ifname"]:
        connection["interface-name"] = validated["ifname"]

    settings: dict[str, dict[str, object]] = {
        "connection": connection,
        "802-11-wireless": {
            "ssid": validated["ssid"].encode("utf-8"),
            "mode": "infrastructure",
            "hidden": True,
        },
        "ipv4": {"method": "auto"},
        "ipv6": {"method": "auto"},
    }
    if validated["security"] != "none":
        settings["802-11-wireless-security"] = {
            "key-mgmt": validated["security"],
            "psk": validated["password"],
        }
    return settings


def _build_hotspot_settings(validated: dict, conn_uuid: str) -> dict[str, dict[str, object]]:
    wifi: dict[str, object] = {
        "ssid": validated["ssid"].encode("utf-8"),
        "mode": "ap",
    }
    if validated["band"]:
        wifi["band"] = validated["band"]
    return {
        "connection": {
            "id": validated["name"],
            "type": "802-11-wireless",
            "uuid": conn_uuid,
            "autoconnect": False,
        },
        "802-11-wireless": wifi,
        "802-11-wireless-security": {
            "key-mgmt": validated["security"],
            "psk": validated["password"],
        },
        "ipv4": {"method": "shared"},
        "ipv6": {"method": "ignore"},
    }


def _run_nmcli(args: list[str], *, timeout: int = 20) -> str:
    import shutil
    import subprocess

    nmcli = shutil.which("nmcli")
    if not nmcli:
        raise RuntimeError("nmcli is not available")
    env = dict(os.environ)
    env["LC_ALL"] = "C"
    proc = subprocess.run(
        [nmcli, *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(detail or f"nmcli exited with status {proc.returncode}")
    return proc.stdout


def _to_glib_settings(settings_dict: dict[str, dict[str, object]]) -> dict[str, dict[str, object]]:
    import gi

    gi.require_version("GLib", "2.0")
    from gi.repository import GLib

    def encode(val: object):
        if type(val) is bool:
            return GLib.Variant("b", val)
        if type(val) is int:
            return GLib.Variant("i", val)
        if isinstance(val, bytes):
            return GLib.Variant("ay", val)
        if isinstance(val, str):
            return GLib.Variant("s", val)
        if isinstance(val, list):
            return GLib.Variant("as", [str(item) for item in val])
        raise ValueError(f"Unsupported D-Bus setting value type: {type(val).__name__}")

    return {
        section: {key: encode(val) for key, val in entries.items()}
        for section, entries in settings_dict.items()
    }


def _find_wifi_device_path(bus, ifname: str) -> str:
    import gi

    gi.require_version("Gio", "2.0")
    gi.require_version("GLib", "2.0")
    from gi.repository import Gio, GLib

    nm_dest = "org.freedesktop.NetworkManager"
    nm_path = "/org/freedesktop/NetworkManager"
    if ifname:
        try:
            res = bus.call_sync(
                nm_dest,
                nm_path,
                nm_dest,
                "GetDeviceByIpIface",
                GLib.Variant("(s)", (ifname,)),
                GLib.VariantType("(o)"),
                Gio.DBusCallFlags.NONE,
                5000,
                None,
            )
            return str(res.unpack()[0])
        except Exception:
            return ""
    try:
        res = bus.call_sync(
            nm_dest,
            nm_path,
            nm_dest,
            "GetDevices",
            None,
            GLib.VariantType("(ao)"),
            Gio.DBusCallFlags.NONE,
            5000,
            None,
        )
        for dev_path in res.unpack()[0]:
            prop = bus.call_sync(
                nm_dest,
                dev_path,
                "org.freedesktop.DBus.Properties",
                "Get",
                GLib.Variant("(ss)", ("org.freedesktop.NetworkManager.Device", "DeviceType")),
                GLib.VariantType("(v)"),
                Gio.DBusCallFlags.NONE,
                5000,
                None,
            )
            if prop.unpack()[0] == 2:
                return str(dev_path)
    except Exception:
        return ""
    return ""


def _nm_dbus_add_connection(
    settings_dict: dict[str, dict[str, object]],
    *,
    activate: bool = False,
    activate_ifname: str = "",
) -> str:
    import gi

    gi.require_version("Gio", "2.0")
    gi.require_version("GLib", "2.0")
    from gi.repository import Gio, GLib

    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    nm_dest = "org.freedesktop.NetworkManager"
    encoded = _to_glib_settings(settings_dict)

    if activate:
        dev_path = _find_wifi_device_path(bus, activate_ifname)
        if dev_path:
            bus.call_sync(
                nm_dest,
                "/org/freedesktop/NetworkManager",
                nm_dest,
                "AddAndActivateConnection",
                GLib.Variant("(a{sa{sv}}oo)", (encoded, dev_path, "/")),
                GLib.VariantType("(oo)"),
                Gio.DBusCallFlags.NONE,
                20000,
                None,
            )
            return str(settings_dict["connection"]["uuid"])

    bus.call_sync(
        nm_dest,
        "/org/freedesktop/NetworkManager/Settings",
        "org.freedesktop.NetworkManager.Settings",
        "AddConnection",
        GLib.Variant("(a{sa{sv}})", (encoded,)),
        GLib.VariantType("(o)"),
        Gio.DBusCallFlags.NONE,
        15000,
        None,
    )
    return str(settings_dict["connection"]["uuid"])


def _nm_dbus_update_connection(conn_uuid: str, settings_dict: dict[str, dict[str, object]]) -> str:
    import gi

    gi.require_version("Gio", "2.0")
    gi.require_version("GLib", "2.0")
    from gi.repository import Gio, GLib

    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    nm_dest = "org.freedesktop.NetworkManager"
    found = bus.call_sync(
        nm_dest,
        "/org/freedesktop/NetworkManager/Settings",
        "org.freedesktop.NetworkManager.Settings",
        "GetConnectionByUuid",
        GLib.Variant("(s)", (conn_uuid,)),
        GLib.VariantType("(o)"),
        Gio.DBusCallFlags.NONE,
        10000,
        None,
    )
    conn_path = str(found.unpack()[0])
    encoded = _to_glib_settings(settings_dict)
    bus.call_sync(
        nm_dest,
        conn_path,
        "org.freedesktop.NetworkManager.Settings.Connection",
        "Update",
        GLib.Variant("(a{sa{sv}})", (encoded,)),
        None,
        Gio.DBusCallFlags.NONE,
        15000,
        None,
    )
    return conn_uuid


def inspect_all() -> dict:
    import shutil

    list_raw = _run_nmcli(["-t", "-f", "UUID,TYPE,NAME,DEVICE,STATE", "connection", "show"])
    device_raw = _run_nmcli(["-t", "-m", "multiline", "-f", "GENERAL,WIFI-PROPERTIES,IP4,IP6", "device", "show"])
    rows = parse_connection_list(list_raw)
    detail_raw = ""
    if rows:
        args = ["-t", "-m", "multiline", "-f", _DETAIL_FIELDS, "connection", "show"]
        for row in rows:
            args.extend(["uuid", row["uuid"]])
        detail_raw = _run_nmcli(args)
    return {
        "ok": True,
        "systemEditorAvailable": bool(shutil.which("nm-connection-editor")),
        "devices": parse_devices(device_raw),
        "profiles": parse_profiles(rows, detail_raw),
    }


def update_profile(payload: dict) -> dict:
    validated = validate_profile_update(payload)
    conn_uuid = str(validated["uuid"])
    mod_args = build_modify_args(validated)
    if mod_args:
        _run_nmcli(["connection", "modify", "uuid", conn_uuid, *mod_args])
    if validated.get("reactivate"):
        _run_nmcli(["--wait", "15", "connection", "up", "uuid", conn_uuid], timeout=25)
    return {"ok": True, "message": "Connection settings saved", "uuid": conn_uuid}


def join_hidden(payload: dict) -> dict:
    import uuid as uuid_mod

    validated = validate_join_hidden(payload)
    conn_uuid = str(uuid_mod.uuid4())
    settings = _build_join_hidden_settings(validated, conn_uuid)
    _nm_dbus_add_connection(settings, activate=True, activate_ifname=validated["ifname"])
    return {
        "ok": True,
        "message": f"Connected to hidden network {validated['ssid']}",
        "uuid": conn_uuid,
    }


def hotspot_save(payload: dict) -> dict:
    import uuid as uuid_mod

    validated = validate_hotspot(payload)
    existing_uuid = validated["uuid"]
    conn_uuid = existing_uuid or str(uuid_mod.uuid4())
    settings = _build_hotspot_settings(validated, conn_uuid)
    if existing_uuid:
        _nm_dbus_update_connection(existing_uuid, settings)
    else:
        _nm_dbus_add_connection(settings, activate=False)
    return {"ok": True, "message": "Hotspot profile saved", "uuid": conn_uuid}


def wifi_secret(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object")
    conn_uuid = validate_uuid(payload.get("uuid"))
    meta_raw = _run_nmcli(["-t", "-m", "multiline", "-f", _WIFI_SECRET_FIELDS, "connection", "show", "uuid", conn_uuid])
    blocks = _parse_blocks(meta_raw, "connection.uuid")
    if not blocks:
        raise RuntimeError("Saved connection not found")
    block = blocks[0]
    ssid = block.get("802-11-wireless.ssid", "")
    if not ssid:
        raise ValueError("Selected connection is not a Wi-Fi profile")
    security = block.get("802-11-wireless-security.key-mgmt", "")
    hidden = block.get("802-11-wireless.hidden", "") == "yes"
    password = ""
    if security:
        psk_raw = _run_nmcli(
            ["--show-secrets", "-g", "802-11-wireless-security.psk", "connection", "show", "uuid", conn_uuid]
        )
        password = psk_raw.rstrip("\r\n")
    return {
        "ok": True,
        "uuid": conn_uuid,
        "ssid": ssid,
        "security": security,
        "hidden": hidden,
        "password": password,
    }


def delete_profile(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object")
    conn_uuid = validate_uuid(payload.get("uuid"))
    _run_nmcli(["connection", "delete", "uuid", conn_uuid])
    return {"ok": True, "message": "Connection deleted", "uuid": conn_uuid}


def dispatch(op: str, payload: dict) -> dict:
    if op == "inspectAll":
        return inspect_all()
    if op == "updateProfile":
        return update_profile(payload)
    if op == "joinHidden":
        return join_hidden(payload)
    if op == "hotspotSave":
        return hotspot_save(payload)
    if op == "wifiSecret":
        return wifi_secret(payload)
    if op == "deleteProfile":
        return delete_profile(payload)
    raise ValueError(f"Unsupported operation: {op}")


def _parse_args(argv: list[str]) -> tuple[str, str, bool]:
    if any(tok in ("-h", "--help") for tok in argv):
        import argparse

        parser = argparse.ArgumentParser(description="NetworkManager profile one-shot CLI")
        parser.add_argument("--op", required=True)
        parser.add_argument("--payload", default="{}")
        parser.add_argument("--stdin", action="store_true", dest="use_stdin")
        parsed = parser.parse_args(argv)
        return parsed.op, parsed.payload, parsed.use_stdin

    op = ""
    payload = "{}"
    use_stdin = False
    idx = 0
    while idx < len(argv):
        tok = argv[idx]
        if tok == "--op" and idx + 1 < len(argv):
            op = argv[idx + 1]
            idx += 2
        elif tok.startswith("--op="):
            op = tok.split("=", 1)[1]
            idx += 1
        elif tok == "--payload" and idx + 1 < len(argv):
            payload = argv[idx + 1]
            idx += 2
        elif tok.startswith("--payload="):
            payload = tok.split("=", 1)[1]
            idx += 1
        elif tok == "--stdin":
            use_stdin = True
            idx += 1
        else:
            raise ValueError(f"Unknown argument: {tok}")
    if not op:
        raise ValueError("Missing required --op argument")
    return op, payload, use_stdin


def main(argv: list[str] | None = None) -> int:
    try:
        op, raw_payload, use_stdin = _parse_args(sys.argv[1:] if argv is None else argv)
        source = sys.stdin.read() if use_stdin else raw_payload
        payload = json.loads(source) if source.strip() else {}
        if not isinstance(payload, dict):
            raise ValueError("Payload must be a JSON object")
        result = dispatch(op, payload)
        sys.stdout.write(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n")
        sys.stdout.flush()
        return 0
    except Exception as exc:
        sys.stdout.write(
            json.dumps({"ok": False, "message": str(exc)}, ensure_ascii=False, separators=(",", ":")) + "\n"
        )
        sys.stdout.flush()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
