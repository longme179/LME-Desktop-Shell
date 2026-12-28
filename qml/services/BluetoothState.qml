pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Bluetooth
import "PeripheralIdentity.js" as Peripheral

Singleton {
    id: root
    property var consumers: []
    property var state: ({ready: false, devices: [], adapters: [], bluemanAvailable: false, request: {}})
    property string error: ""
    property bool failed: false
    property bool restartOnExit: false
    property string preferredAdapter: ""
    property bool pairingAllowed: true
    readonly property string adapter: preferredAdapter || nativeAdapterPath
    readonly property bool wanted: consumers.length > 0 && pairingAllowed
    readonly property var request: state.request || {}
    readonly property var agentAdapters: Array.isArray(state.adapters) ? state.adapters : []
    readonly property bool bluemanAvailable: state.bluemanAvailable === true

    property var obexConsumers: []
    property bool obexReceiveWanted: false
    property bool obexReceiveDispatched: false
    property var obexPendingSend: null
    property bool obexSendDispatched: false
    property string obexSendBaselineCompleted: "null"
    property bool obexRestartOnExit: false
    property var obexState: ({ready: false, receiving: false, transfer: null, incoming: {}, lastCompleted: null, error: ""})
    readonly property bool obexWanted: obexConsumers.length > 0 && (
        obexReceiveWanted
        || obexPendingSend !== null
        || !!obexState.transfer
        || !!(obexState.incoming && obexState.incoming.token)
    )

    onObexWantedChanged: {
        if (obexWanted) {
            if (obexStopDeadline.running && obexProc.running) {
                obexRestartOnExit = true;
            } else if (obexProc.running) {
                obexFlushDesired();
            } else {
                startObex();
            }
        } else if (obexProc.running) {
            obexRestartOnExit = false;
            sendObex({action: "close"});
            obexStopDeadline.restart();
        }
    }

    function watchObex(consumer, enabled) {
        const next = obexConsumers.filter(item => item !== consumer);
        if (enabled) next.push(consumer);
        obexConsumers = next;
        if (next.length === 0) {
            obexReceiveWanted = false;
            obexPendingSend = null;
            obexSendDispatched = false;
            if (!obexProc.running) {
                obexState = {ready: false, receiving: false, transfer: null, incoming: {}, lastCompleted: null, error: ""};
            }
        }
    }

    function startObex() {
        if (obexWanted && !obexProc.running) {
            obexReceiveDispatched = false;
            obexSendDispatched = false;
            obexState = {ready: false, receiving: false, transfer: null, incoming: {}, lastCompleted: null, error: ""};
            obexProc.running = true;
        }
    }

    function sendObex(data) {
        if (obexProc.running) obexProc.write(JSON.stringify(data) + "\n");
    }

    function obexFlushDesired() {
        if (!obexProc.running || !obexState || !obexState.ready) return;
        if (obexReceiveWanted !== obexReceiveDispatched) {
            obexReceiveDispatched = obexReceiveWanted;
            sendObex({action: "receive", enabled: obexReceiveWanted});
        }
        if (obexPendingSend !== null && !obexSendDispatched && !obexState.transfer) {
            obexSendDispatched = true;
            sendObex({action: "send", address: obexPendingSend.address, path: obexPendingSend.path});
        }
    }
    onWantedChanged: {
        if (wanted) { failed = false; if (stopDeadline.running && agent.running) restartOnExit = true; else start(); }
        else if (agent.running) { send({action: "close"}); stopDeadline.restart(); }
    }
    onAdapterChanged: if (agent.running) send({action: "watch", adapter: adapter})
    function watch(consumer, enabled) {
        const next = consumers.filter(item => item !== consumer);
        if (enabled) next.push(consumer);
        consumers = next;
    }

    readonly property var nativeAdapters: Bluetooth.adapters.values.map(adapter => ({
        path: adapter.dbusPath, name: adapter.name, enabled: adapter.enabled
    }))
    readonly property string nativeAdapterPath: Bluetooth.defaultAdapter ? Bluetooth.defaultAdapter.dbusPath : ""

    function sectionFor(preferred) {
        const adapters = nativeAdapters;
        const selected = adapters.find(item => item.path === preferred) || adapters[0] || null;
        const section = {available: !!selected, enabled: selected ? selected.enabled : false,
                         adapters: adapters, devices: [], batteries: [], adapter: selected ? selected.path : ""};
        for (const adapter of Bluetooth.adapters.values) {
            for (const device of adapter.devices.values) {
                if (!device.paired && !device.connected) continue;
                const record = nativeDevice(device);
                section.batteries.push(record);
                if (selected && record.path.startsWith(selected.path + "/dev_")) section.devices.push(record);
            }
        }
        return section;
    }

    function nativeDevice(device) {
        return {path: device.dbusPath, id: Peripheral.identity(device.address, "bluez:" + device.dbusPath),
                name: device.name || device.deviceName || device.address || "Bluetooth device",
                address: device.address || "",
                kind: Peripheral.kind(device.icon || device.name),
                connected: device.connected, paired: device.paired,
                percentage: device.connected && device.batteryAvailable ? Math.round(device.battery * 100) : null,
                charging: null};
    }

    function start() { if (wanted && !agent.running) { state = {ready: false, devices: [], adapters: [], bluemanAvailable: false, request: {}}; error = ""; agent.running = true; } }
    function send(data) { if (agent.running) agent.write(JSON.stringify(data) + "\n"); }
    function scan(enabled) { send({action: "scan", enabled: enabled}); }
    function pair(path) { send({action: "pair", path: path}); }
    function forget(path) { send({action: "forget", path: path}); }
    function reply(token, accepted, value) { send({action: "reply", token: token, accept: accepted, value: value || ""}); }
    function cancel() { send({action: "cancel"}); }
    function retry() { failed = false; if (agent.running) { restartOnExit = true; agent.running = false; } else start(); }
    Timer { id: stopDeadline; interval: 2000; onTriggered: if (!root.wanted) agent.running = false }
    Process {
        id: agent
        // Gio is supplied by Fedora's system Python / python3-gobject-base.
        command: ["/usr/bin/python3", "-u", Quickshell.shellPath("scripts/bluetooth_agent.py")]
        stdinEnabled: true
        onStarted: root.send({action: "watch", adapter: root.adapter})
        stdout: SplitParser {
            onRead: line => {
                try {
                    const value = JSON.parse(line);
                    root.state = value;
                    root.error = value.error || "";
                } catch (error) { root.error = "Invalid Bluetooth agent response"; }
            }
        }
        // Quickshell 0.3.2 does not export QProcess::ExitStatus to qmllint; the handler does not use it.
        // qmllint disable signal-handler-parameters
        onExited: {
            stopDeadline.stop(); root.state = {ready: false, devices: [], adapters: [], bluemanAvailable: false, request: {}};
            if (root.restartOnExit) { root.restartOnExit = false; Qt.callLater(root.start); }
            else if (root.wanted) { root.failed = true; if (!root.error) root.error = "Bluetooth pairing agent stopped. Retry to reconnect."; }
        }
    }

    Timer { id: obexStopDeadline; interval: 1500; onTriggered: if (!root.obexWanted) obexProc.running = false }
    Process {
        id: obexProc
        command: ["/usr/bin/python3", "-u", Quickshell.shellPath("scripts/bluetooth_obex.py")]
        stdinEnabled: true
        stdout: SplitParser {
            onRead: line => {
                try {
                    const value = JSON.parse(line);
                    if (root.obexSendDispatched && root.obexPendingSend !== null) {
                        const completedChanged = JSON.stringify(value.lastCompleted || null) !== root.obexSendBaselineCompleted;
                        if (value.transfer || completedChanged || (value.error && String(value.error).length > 0)) {
                            root.obexPendingSend = null;
                            root.obexSendDispatched = false;
                        }
                    }
                    root.obexState = value;
                    if (root.obexWanted) root.obexFlushDesired();
                } catch (_error) {
                    root.obexState = Object.assign({}, root.obexState || {}, {error: "Invalid Bluetooth OBEX response"});
                }
            }
        }
        onExited: exitCode => {
            obexStopDeadline.stop();
            root.obexReceiveDispatched = false;
            root.obexSendDispatched = false;
            const keepSummary = root.obexConsumers.length > 0;
            const lastCompleted = keepSummary && root.obexState ? root.obexState.lastCompleted : null;
            const prevError = keepSummary && root.obexState ? (root.obexState.error || "") : "";
            const exitError = root.obexWanted && exitCode !== 0 && !prevError
                ? "Bluetooth OBEX worker stopped unexpectedly."
                : prevError;
            if (root.obexRestartOnExit) {
                root.obexRestartOnExit = false;
                root.obexState = {ready: false, receiving: false, transfer: null, incoming: {}, lastCompleted: lastCompleted, error: ""};
                Qt.callLater(root.startObex);
                return;
            }
            if (root.obexWanted) {
                root.obexReceiveWanted = false;
                root.obexPendingSend = null;
            }
            root.obexState = {
                ready: false,
                receiving: false,
                transfer: null,
                incoming: {},
                lastCompleted: lastCompleted,
                error: exitError
            };
        }
    }

    readonly property var handledActions: [
        "bluetoothToggle",
        "bluetoothDevice",
        "bluetoothForget",
        "bluetoothAdapterAlias",
        "bluetoothDiscoverable",
        "bluetoothObexReceive",
        "bluetoothObexSend",
        "bluetoothObexRespond",
        "bluetoothObexCancel"
    ]
    function handles(action) { return handledActions.includes(action); }

    function adapterPathProblem(path) {
        if (typeof path !== "string" || !/^\/org\/bluez\/hci[0-9]+$/.test(path))
            return "Invalid Bluetooth adapter";
        return "";
    }

    function devicePathProblem(path) {
        if (typeof path !== "string"
                || !/^\/org\/bluez\/hci[0-9]+\/dev_([0-9A-Fa-f]{2}_){5}[0-9A-Fa-f]{2}$/.test(path))
            return "Unknown Bluetooth device";
        return "";
    }

    function deviceProblem(request, paths) {
        const path = request && request.path, connected = request && request.connected;
        if (devicePathProblem(path) || typeof connected !== "boolean" || !paths.includes(path))
            return "Unknown Bluetooth device or state";
        return "";
    }

    function selectedAdapter() {
        for (const item of Bluetooth.adapters.values)
            if (item.dbusPath === adapter) return item;
        return Bluetooth.adapters.values[0] || null;
    }

    function nativeDevicePaths() {
        const paths = [];
        for (const item of Bluetooth.adapters.values)
            for (const device of item.devices.values)
                paths.push(device.dbusPath);
        return paths;
    }

    function findDevice(path) {
        for (const item of Bluetooth.adapters.values)
            for (const device of item.devices.values)
                if (device.dbusPath === path) return device;
        return null;
    }

    property CommandRunner rfkillTool: CommandRunner { }
    property bool toggleInFlight: false

    function perform(action, request, done, context) {
        if (action === "bluetoothToggle") {
            if (toggleInFlight) return done(false, "A Bluetooth toggle is already running.");
            const item = selectedAdapter();
            if (!item) return done(false, "No Bluetooth adapter is available. Check bluetooth.service and the adapter firmware.");
            const bluetooth = (context && context.system ? context.system.bluetooth : null) || {};
            if (!item.enabled && bluetooth.hardBlocked === true) {
                return done(false, "Bluetooth is blocked by a hardware switch.");
            }
            toggleInFlight = true;
            if (!item.enabled && bluetooth.softBlocked === true) {
                rfkillTool.dispatch("rfkill", ["rfkill", "unblock", "bluetooth"], 3000, 65536, (ok, text, error) => {
                    if (!ok) { toggleInFlight = false; return done(false, error || "Failed to unblock Bluetooth."); }
                    const current = selectedAdapter();
                    if (!current) { toggleInFlight = false; return done(false, "No Bluetooth adapter is available. Check bluetooth.service and the adapter firmware."); }
                    current.enabled = true;
                    toggleConfirm.enabling = true; toggleConfirm.done = done; toggleConfirm.ticks = 0;
                    toggleConfirm.restart();
                });
                return;
            }
            const enabling = !item.enabled;
            item.enabled = enabling;
            toggleConfirm.enabling = enabling; toggleConfirm.done = done; toggleConfirm.ticks = 0;
            toggleConfirm.restart();
            return;
        }
        if (action === "bluetoothAdapterAlias") {
            const adapterPath = String((request && request.adapter) || adapter || "");
            const pathErr = adapterPathProblem(adapterPath);
            if (pathErr) return done(false, pathErr);
            const alias = String(request && request.alias !== undefined ? request.alias : "").trim();
            if (!alias.length || alias.length > 64 || /[\x00-\x1f\x7f]/.test(alias))
                return done(false, "Enter an adapter name between 1 and 64 characters");
            if (!agent.running || !state.ready)
                return done(false, "Bluetooth agent is not ready");
            send({action: "setAdapterAlias", adapter: adapterPath, alias: alias});
            return done(true, "Adapter name updated");
        }
        if (action === "bluetoothDiscoverable") {
            const adapterPath = String((request && request.adapter) || adapter || "");
            const pathErr = adapterPathProblem(adapterPath);
            if (pathErr) return done(false, pathErr);
            const enabled = !!(request && request.enabled === true);
            const rawTimeout = request && request.timeout !== undefined ? Number(request.timeout) : 180;
            const timeout = Number.isFinite(rawTimeout) ? Math.max(0, Math.min(3600, Math.round(rawTimeout))) : 180;
            if (!agent.running || !state.ready)
                return done(false, "Bluetooth agent is not ready");
            send({action: "setDiscoverable", adapter: adapterPath, enabled: enabled, timeout: timeout});
            return done(true, enabled ? "Adapter is now discoverable" : "Discoverability turned off");
        }
        if (action === "bluetoothObexReceive") {
            const enabled = !!(request && request.enabled === true);
            if (enabled && obexConsumers.length === 0)
                return done(false, "Open Bluetooth settings to receive files");
            obexReceiveWanted = enabled;
            if (obexWanted && obexProc.running && obexState && obexState.ready)
                obexFlushDesired();
            return done(true, enabled ? "Listening for incoming Bluetooth files" : "Stopped receiving Bluetooth files");
        }
        if (action === "bluetoothObexSend") {
            const address = String((request && request.address) || "").trim().toUpperCase();
            const filePath = String((request && request.path) || "").trim();
            if (!/^([0-9A-F]{2}:){5}[0-9A-F]{2}$/.test(address))
                return done(false, "Select a paired Bluetooth device");
            if (!filePath.startsWith("/") || /[\x00\r\n]/.test(filePath))
                return done(false, "Choose a valid file to send");
            if (obexConsumers.length === 0)
                return done(false, "Open Bluetooth settings to send files");
            if (obexPendingSend !== null || (obexState && obexState.transfer))
                return done(false, "Another Bluetooth file transfer is already running");
            obexSendDispatched = false;
            obexSendBaselineCompleted = JSON.stringify((obexState && obexState.lastCompleted) || null);
            obexPendingSend = {address: address, path: filePath};
            if (obexProc.running && obexState && obexState.ready)
                obexFlushDesired();
            return done(true, "Sending file…");
        }
        if (action === "bluetoothObexRespond") {
            const token = String((request && request.token) || "");
            const accept = !!(request && request.accept === true);
            if (!token || !obexProc.running)
                return done(false, "No incoming Bluetooth transfer to answer");
            sendObex({action: "respond", token: token, accept: accept});
            return done(true, accept ? "Accepted incoming file" : "Declined incoming file");
        }
        if (action === "bluetoothObexCancel") {
            if (obexPendingSend !== null && !obexSendDispatched) {
                obexPendingSend = null;
                return done(true, "Transfer canceled");
            }
            if (!obexProc.running)
                return done(false, "No active Bluetooth transfer");
            sendObex({action: "cancel"});
            obexPendingSend = null;
            obexSendDispatched = false;
            return done(true, "Transfer canceled");
        }
        if (action === "bluetoothForget") {
            const path = String((request && request.path) || "");
            const err = devicePathProblem(path);
            if (err) return done(false, err);
            const adapterPath = path.slice(0, path.lastIndexOf("/"));
            rfkillTool.dispatch(
                "bluetoothForget",
                ["busctl", "call", "org.bluez", adapterPath, "org.bluez.Adapter1", "RemoveDevice", "o", path],
                6000,
                16384,
                (ok, _out, errorText) => {
                    if (ok && agent.running) send({action: "watch", adapter: adapter});
                    done(ok, ok ? "Bluetooth device removed" : (errorText || "Could not remove Bluetooth device"));
                }
            );
            return;
        }
        if (deviceTarget) return done(false, "An audio device operation is already running.");
        const problem = deviceProblem(request, nativeDevicePaths());
        if (problem) return done(false, problem);
        const device = findDevice(String(request.path));
        const wanted = request.connected === true;
        if (!device || device.connected === wanted)
            return done(true, wanted ? "Bluetooth device connected" : "Bluetooth device disconnected");
        deviceTarget = device; deviceDone = done; deviceWanted = wanted;
        device.connected = wanted;
        deviceTimeout.restart();
    }

    // BlueZ adapter power writes lag asynchronously; poll until enabled matches or fail after 8 ticks.
    property Timer toggleConfirm: Timer {
        interval: 120
        property int ticks: 0
        property bool enabling: false
        property var done: null
        onTriggered: {
            const item = root.selectedAdapter();
            if (item && item.enabled === enabling) {
                const done = toggleConfirm.done; toggleConfirm.done = null;
                root.toggleInFlight = false;
                if (done) done(true, "Bluetooth turned " + (enabling ? "on" : "off"));
                return;
            }
            if (++ticks >= 8) {
                const done = toggleConfirm.done; toggleConfirm.done = null;
                root.toggleInFlight = false;
                if (done) done(false, "BlueZ did not confirm the requested power state. Check journalctl -b -u bluetooth and rfkill list bluetooth.");
                return;
            }
            restart();
        }
    }

    // Quickshell BluetoothDevice emits no connect-failure signal; timeout handles unresponsive devices.
    property var deviceTarget: null
    property var deviceDone: null
    property bool deviceWanted: false
    property Timer deviceTimeout: Timer {
        interval: 15000
        onTriggered: root.finishDevice(false, "Bluetooth device did not respond. Check the device and try again.")
    }
    property Connections deviceWatch: Connections {
        target: root.deviceTarget
        function onConnectedChanged() {
            if (root.deviceTarget && root.deviceTarget.connected === root.deviceWanted)
                root.finishDevice(true, root.deviceWanted ? "Bluetooth device connected" : "Bluetooth device disconnected");
        }
    }
    function finishDevice(ok, message) {
        const done = deviceDone;
        deviceTarget = null; deviceDone = null;
        deviceTimeout.stop();
        if (done) done(ok, message);
    }
}
