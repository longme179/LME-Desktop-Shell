// REL: qml/services/NetworkModel.js, qml/services/NetworkPlans.js, qml/services/CommandRunner.qml
pragma Singleton
import QtQuick
import Quickshell
import "NetworkModel.js" as NetworkModel
import "NetworkPlans.js" as NetworkPlans

QtObject {
    id: root

    property var section: null
    property var activation: null
    property CommandRunner tools: CommandRunner { id: runner }
    property CommandRunner profileRunner: CommandRunner { id: profileRunner }
    property var profileStore: ({
        available: false,
        systemEditorAvailable: false,
        devices: [],
        profiles: [],
        error: ""
    })
    property var wifiSecret: ({
        uuid: "",
        ssid: "",
        security: "",
        hidden: false,
        password: "",
        error: ""
    })
    signal editRequested(string uuid)

    readonly property var projection: {
        if (!activation) return Object.assign({}, section || {}, {operation: {}});
        return Object.assign({}, section || {}, {operation: {action: activation.action, uuid: activation.uuid,
            deviceId: activation.deviceId,
            cancellable: activation.action === "networkConnect" || activation.action === "networkHotspotStart",
            cancelling: activation.cancelling === true}});
    }

    readonly property var handledActions: [
        "networkRefresh",
        "networkConnect",
        "networkDisconnect",
        "networkHotspotPlan",
        "networkHotspotStart",
        "networkEdit",
        "networkCancel",
        "networkProfilesInspect",
        "networkProfileSave",
        "networkProfileDelete",
        "networkJoinHidden",
        "networkHotspotSave",
        "networkWifiSecret",
        "networkWifiSecretClear",
        "networkProfileConnect",
        "networkProfileDisconnect"
    ]
    function handles(action) { return handledActions.includes(action); }

    function perform(action, request, done, context) {
        if (action === "networkCancel") return cancel(done);
        if (action === "networkWifiSecretClear") {
            wifiSecret = {uuid: "", ssid: "", security: "", hidden: false, password: "", error: ""};
            return done(true, "");
        }
        if (action === "networkProfilesInspect") return runProfileOp("inspectAll", {}, false, done);
        if (action === "networkProfileSave") return runProfileOp("updateProfile", request || {}, true, done);
        if (action === "networkProfileDelete") return runProfileOp("deleteProfile", request || {}, true, done);
        if (action === "networkJoinHidden") return runProfileOp("joinHidden", request || {}, true, done);
        if (action === "networkHotspotSave") return runProfileOp("hotspotSave", request || {}, true, done);
        if (action === "networkWifiSecret") return runProfileOp("wifiSecret", request || {}, false, done);
        if (action === "networkProfileConnect") return toggleProfileConnection(true, request || {}, done);
        if (action === "networkProfileDisconnect") return toggleProfileConnection(false, request || {}, done);
        try { NetworkPlans.validate(action, request); }
        catch (error) { return done(false, String(error)); }
        const deadline = Date.now() + 40000;
        const mutation = NetworkPlans.MUTATIONS.indexOf(action) >= 0;
        if (mutation) activation = {action: action, uuid: request.uuid, deviceId: String(request.deviceId || ""),
            request: request, done: done, deadline: deadline, cancelling: false, attempted: false,
            mutating: false, finished: false, profile: null, device: null, before: []};
        read(mutation ? Math.min(deadline, Date.now() + 10000) : Date.now() + 10000, model => {
            if (mutation && action !== "networkEdit") return change(action, request, deadline, model, done);
            inspect(action, request, model, done);
        }, error => failed(error, null, done));
    }

    function runProfileOp(op, payload, refreshAfter, done) {
        const argv = [
            "/usr/bin/python3",
            "-u",
            Quickshell.shellPath("scripts/network_profile.py"),
            "--op",
            op,
            "--stdin"
        ];
        const stdinJson = JSON.stringify(payload || {});
        const timeoutMs = (op === "inspectAll" || op === "wifiSecret") ? 15000 : 25000;
        profileRunner.dispatchStdin("network_profile", argv, stdinJson, timeoutMs, 2 * 1024 * 1024, (succeeded, text, error) => {
            const parsed = profileRunner.parseLastJsonLine(text);
            if (!succeeded || !parsed || parsed.ok !== true) {
                const msg = (parsed && parsed.message) ? String(parsed.message) : (error || "Network profile operation failed");
                if (op === "inspectAll") {
                    profileStore = Object.assign({}, profileStore || {}, {
                        available: false,
                        error: msg
                    });
                } else if (op === "wifiSecret") {
                    wifiSecret = {
                        uuid: String((payload && payload.uuid) || ""),
                        ssid: "",
                        security: "",
                        hidden: false,
                        password: "",
                        error: msg
                    };
                }
                return done(false, msg);
            }
            if (op === "inspectAll") {
                profileStore = {
                    available: true,
                    systemEditorAvailable: parsed.systemEditorAvailable === true,
                    devices: Array.isArray(parsed.devices) ? parsed.devices : [],
                    profiles: Array.isArray(parsed.profiles) ? parsed.profiles : [],
                    error: ""
                };
                return done(true, "");
            }
            if (op === "wifiSecret") {
                wifiSecret = {
                    uuid: String(parsed.uuid || ""),
                    ssid: String(parsed.ssid || ""),
                    security: String(parsed.security || ""),
                    hidden: parsed.hidden === true,
                    password: String(parsed.password || ""),
                    error: ""
                };
                return done(true, "");
            }
            if (op === "deleteProfile" && wifiSecret && wifiSecret.uuid === String((payload && payload.uuid) || "")) {
                wifiSecret = {uuid: "", ssid: "", security: "", hidden: false, password: "", error: ""};
            }
            const msg = String(parsed.message || "Saved");
            const extra = parsed.uuid ? {uuid: String(parsed.uuid)} : undefined;
            if (refreshAfter) {
                refreshProfilesQuietly(() => done(true, msg, extra));
            } else {
                done(true, msg, extra);
            }
        });
    }

    function toggleProfileConnection(connect, request, done) {
        let targetUuid;
        try { targetUuid = NetworkModel.uuid(request.uuid); }
        catch (error) { return done(false, String(error)); }
        const argv = ["nmcli", "--wait", "15", "connection", connect ? "up" : "down", "uuid", targetUuid];
        profileRunner.dispatch("nmcli", argv, 20000, 128 * 1024, (succeeded, _text, error) => {
            if (!succeeded) {
                return refreshProfilesQuietly(() => done(false, NetworkModel.safeError(error)));
            }
            refreshProfilesQuietly(() => done(true, connect ? "Connection activated" : "Connection disconnected", {uuid: targetUuid}));
        });
    }

    function refreshProfilesQuietly(after) {
        const argv = [
            "/usr/bin/python3",
            "-u",
            Quickshell.shellPath("scripts/network_profile.py"),
            "--op",
            "inspectAll",
            "--stdin"
        ];
        profileRunner.dispatchStdin("network_profile", argv, "{}", 15000, 2 * 1024 * 1024, (succeeded, text) => {
            const parsed = profileRunner.parseLastJsonLine(text);
            if (succeeded && parsed && parsed.ok === true) {
                profileStore = {
                    available: true,
                    systemEditorAvailable: parsed.systemEditorAvailable === true,
                    devices: Array.isArray(parsed.devices) ? parsed.devices : [],
                    profiles: Array.isArray(parsed.profiles) ? parsed.profiles : [],
                    error: ""
                };
            }
            if (after) after();
        });
    }


    function command(deadline, argv, mutation, ok, fail) {
        const remaining = deadline - Date.now();
        if (remaining <= 0) return fail(NetworkModel.safeError("Network operation timed out"));
        runner.dispatch(argv[0], argv, Math.min(mutation ? 18000 : 2000, remaining), 1024 * 1024, (succeeded, text, error) => {
            if (!succeeded) {
                if (error === "Required command is unavailable: nmcli" || error === "Required command is unavailable: busctl")
                    return fail("Install NetworkManager/nmcli and systemd busctl to manage connections");
                return fail(NetworkModel.safeError(error));
            }
            ok(text);
        });
    }

    readonly property string batchSep: "\x1eLME_NET_PART\x1e"

    function readBatch(deadline, argv, ok, fail) {
        const remaining = deadline - Date.now();
        if (remaining <= 0) return fail(NetworkModel.safeError("Network operation timed out"));
        runner.dispatch("sh", argv, Math.min(6000, remaining), 2 * 1024 * 1024, (succeeded, text, error) => {
            if (!succeeded) {
                if (String(error || "").indexOf("__LME_MISSING_TOOLS__") >= 0)
                    return fail("Install NetworkManager/nmcli and systemd busctl to manage connections");
                return fail(NetworkModel.safeError(error));
            }
            ok(text);
        });
    }

    function read(deadline, ok, fail) {
        const script = [
            "if ! command -v busctl >/dev/null 2>&1 || ! command -v nmcli >/dev/null 2>&1; then echo __LME_MISSING_TOOLS__ >&2; exit 127; fi",
            "sep=$(printf '\\036LME_NET_PART\\036')",
            "busctl --system --json=short call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus GetId || exit $?",
            "printf '%s' \"$sep\"",
            "busctl --system --json=short call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus GetNameOwner s org.freedesktop.NetworkManager || exit $?",
            "printf '%s' \"$sep\"",
            "nmcli -t -f WIFI-HW,WIFI general || exit $?",
            "printf '%s' \"$sep\"",
            "nmcli -t -m multiline -f \"$1\" device show || exit $?",
            "printf '%s' \"$sep\"",
            "nmcli -t -f \"$2\" connection show || exit $?",
            "printf '%s' \"$sep\"",
            "busctl --system --json=short call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus GetId || exit $?",
            "printf '%s' \"$sep\"",
            "busctl --system --json=short call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus GetNameOwner s org.freedesktop.NetworkManager || exit $?"
        ].join("\n");
        readBatch(deadline, ["sh", "-c", script, "_", NetworkModel.DEVICE_FIELDS, NetworkModel.LIST_FIELDS], raw => {
            const parts = String(raw || "").split(batchSep);
            if (parts.length < 7) return fail(NetworkModel.safeError("Incomplete network inspection output"));
            let server, rows, ids;
            try {
                server = NetworkPlans.epochId(NetworkPlans.busIdentity(parts[0]), NetworkPlans.busIdentity(parts[1]));
                rows = NetworkModel.connections(parts[4]);
                ids = NetworkModel.candidates(rows);
            } catch (error) {
                return fail(String(error));
            }
            const radio = parts[2];
            const deviceRaw = parts[3];
            if (!ids.length) {
                let second;
                try {
                    second = NetworkPlans.epochId(NetworkPlans.busIdentity(parts[5]), NetworkPlans.busIdentity(parts[6]));
                } catch (error) {
                    return fail(String(error));
                }
                return finalizeModel(server, second, deviceRaw, rows, "", radio, ok, fail);
            }
            const stage2 = [
                "sep=$(printf '\\036LME_NET_PART\\036')",
                "fields=\"$1\"; shift",
                "nmcli -t -m multiline -f \"$fields\" connection show \"$@\" || exit $?",
                "printf '%s' \"$sep\"",
                "busctl --system --json=short call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus GetId || exit $?",
                "printf '%s' \"$sep\"",
                "busctl --system --json=short call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus GetNameOwner s org.freedesktop.NetworkManager || exit $?"
            ].join("\n");
            const argv2 = ["sh", "-c", stage2, "_", NetworkModel.PROFILE_FIELDS.join(",")];
            for (const id of ids) { argv2.push("uuid"); argv2.push(id); }
            readBatch(deadline, argv2, raw2 => {
                const p2 = String(raw2 || "").split(batchSep);
                if (p2.length < 3) return fail(NetworkModel.safeError("Incomplete network profile output"));
                let second;
                try {
                    second = NetworkPlans.epochId(NetworkPlans.busIdentity(p2[1]), NetworkPlans.busIdentity(p2[2]));
                } catch (error) {
                    return fail(String(error));
                }
                finalizeModel(server, second, deviceRaw, rows, p2[0], radio, ok, fail);
            }, fail);
        }, fail);
    }

    function finalizeModel(server, second, deviceRaw, rows, detailRaw, radio, ok, fail) {
        let model;
        try { model = NetworkModel.inventory(server, deviceRaw, rows, detailRaw, radio); }
        catch (error) { return fail(String(error)); }
        if (second !== server) return fail("NetworkManager changed during inspection; refresh");
        model.checkedAt = Date.now();
        ok(model);
    }

    function inspect(action, request, model, done) {
        if (action === "networkHotspotPlan") {
            try { model.hotspotPlan = NetworkPlans.hotspotPlan(model, request); }
            catch (error) { return failed(error, model, done); }
        }
        if (action === "networkEdit") {
            if (model.serverId !== request.serverId || !model.profiles.some(profile => profile.uuid === request.uuid))
                return failed("Saved connection changed; refresh before editing", model, done);
            editRequested(request.uuid);
        }
        const record = activation;
        install(model, "", NetworkPlans.MUTATIONS.indexOf(action) >= 0 ? hintFor(action, request) : null);
        const message = action === "networkEdit" ? "Opening Network settings" : "Network connections refreshed";
        if (record) settleDone(record, true, message); else done(true, message);
    }

    function change(action, request, deadline, model, done) {
        let plan;
        try { plan = NetworkPlans.planChange(action, request, model); }
        catch (error) { return failed(error, model, done); }
        if (plan.already) {
            install(model, "", hintFor(action, request));
            settleDone(activation, true, "Connection is already active (NetworkManager)");
            return;
        }
        activation.profile = plan.profile; activation.device = plan.device;
        activation.before = plan.existing.map(entry => entry.path);
        if (activation.cancelling) return cancelled(false);
        activation.attempted = true; activation.mutating = true;
        command(deadline, ["nmcli", "--wait", "15"].concat(plan.args), true, () => {
            activation.mutating = false;
            if (activation.cancelling) return cancelled(true);
            read(Math.min(deadline, Date.now() + 10000), fresh =>
                confirm(action, request, deadline, fresh, plan.profile, plan.device, activation.before, done),
                error => failed(error, null, done));
        }, error => { activation.mutating = false; failed(error, null, done); });
    }

    function confirm(action, request, deadline, model, profile, device, before, done) {
        if (model.serverId !== request.serverId) return failed("NetworkManager changed before confirmation; refresh", model, done);
        const actual = NetworkPlans.activeFor(model, profile, device);
        let message;
        if (action === "networkDisconnect") {
            if (model.active.some(entry => entry.path === request.activePath))
                return failed("Unable to confirm disconnection; showing observed state", model, done);
            message = "Selected connection disconnected";
        } else {
            if (!actual.some(entry => entry.state === "activated"))
                return failed("Unable to confirm activation; showing observed state", model, done);
            if (action === "networkHotspotStart") {
                const current = model.profiles.find(entry => entry.uuid === profile.uuid) || null;
                if (!current || current.kind !== "hotspot" || current.settings["ipv4.method"] !== "shared"
                        || (current.security !== "wpa-psk" && current.security !== "sae")) {
                    const complaint = "Hotspot settings changed during activation; check the observed state before retrying";
                    return stopAttempt(model, profile, device, before, deadline, () => {
                        read(Math.min(deadline, Date.now() + 10000), fresh2 => failed(complaint, fresh2, done),
                            error2 => failed(complaint, null, done));
                    }, error => failed(error, null, done));
                }
                message = "Hotspot active; Internet access is not verified";
            } else message = "Connection active (NetworkManager)";
        }
        model.notice = message;
        install(model, "", hintFor(action, request));
        settleDone(activation, true, message);
    }

    function stopAttempt(model, profile, device, before, deadline, ok, fail) {
        const targets = NetworkPlans.activeFor(model, profile, device)
            .filter(active => before.indexOf(active.path) < 0
                && model.active.filter(entry => entry.path === active.path).length === 1);
        function step(index) {
            if (index >= targets.length) return ok();
            command(deadline, ["nmcli", "--wait", "5", "connection", "down", "apath", targets[index].path], true,
                () => step(index + 1), fail);
        }
        step(0);
    }

    function cancel(done) {
        if (!activation || ["networkConnect", "networkHotspotStart"].indexOf(activation.action) < 0)
            return done(false, "No network activation is running");
        if (activation.finished) return done(true, "Activation already finished; check observed connections");
        activation.cancelling = true;
        const record = activation;
        if (record.mutating) runner.stopCurrent(() => { record.mutating = false; cancelled(true); });
        done(true, "Cancellation requested; waiting for the observed outcome");
    }

    function cancelled(attempted) {
        const record = activation;
        if (!record) return;
        read(Date.now() + 10000, model => {
            if (!attempted) return finishCancelled(record, attempted, model);
            if (model.serverId !== record.request.serverId)
                return failed("NetworkManager changed during cancellation; check actual connections", model, record.done, true);
            stopAttempt(model, record.profile, record.device, record.before, Date.now() + 8000, () => {
                read(Date.now() + 10000, fresh => {
                    const actual = NetworkPlans.activeFor(fresh, record.profile, record.device);
                    if (actual.some(entry => record.before.indexOf(entry.path) < 0))
                        return failed("Cancellation could not confirm disconnection; use Advanced network settings", fresh, record.done, true);
                    finishCancelled(record, attempted, fresh);
                }, error => failed(error, null, record.done, true));
            }, error => failed(error, null, record.done, true));
        }, error => failed(error, null, record.done, true));
    }

    function finishCancelled(record, attempted, model) {
        const message = "Activation cancelled." + (attempted && record.action === "networkHotspotStart" ? " Previous Wi-Fi may need reconnecting." : "");
        model.notice = message;
        install(model, "", hintFor(record.action, record.request));
        settleDone(record, true, message);
    }

    function failed(error, model, done, direct) {
        if (!direct && activation && activation.attempted) {
            read(Math.min(activation.deadline, Date.now() + 10000),
                fresh => surface(error, fresh, done), () => surface(error, model, done));
        } else surface(error, model, done);
    }

    function surface(error, model, done) {
        const message = String(error).slice(0, 400);
        install(model, message, null);
        if (activation) settleDone(activation, false, message); else done(false, message);
    }

    function install(model, error, hint) {
        const previous = section && section.lastRequest ? section.lastRequest : null;
        const base = model ? Object.assign({}, model) : {available: false, devices: [], profiles: [], active: [], hotspotPlan: null};
        if (error) base.error = String(error).slice(0, 400);
        const chosen = hint || previous;
        if (chosen && chosen.serverId !== undefined && chosen.serverId === base.serverId) base.lastRequest = chosen;
        section = base;
    }

    function hintFor(action, request) {
        return {serverId: request.serverId, action: action, uuid: request.uuid, deviceId: String(request.deviceId || "")};
    }

    function settleDone(record, ok, message) {
        if (record) { record.finished = true; record.done(ok, message); }
        if (activation === record) activation = null;
    }
}
