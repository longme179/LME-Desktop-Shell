// REL: qml/services/AudioDeviceState.qml, qml/services/Digest.js
.pragma library
.import "Digest.js" as Digest

function integer(value, maximum) {
    if (typeof value !== "number" || !Number.isInteger(value) || value < 0 || value > (maximum || 4294967295))
        throw "Invalid audio object index";
    return value;
}

function name(value) {
    if (typeof value !== "string" || value.length === 0 || value.length > 256) throw "Invalid audio option name";
    for (let index = 0; index < value.length; index++) {
        const code = value.charCodeAt(index);
        if (code < 32 || (code >= 0xd800 && code <= 0xdfff)) throw "Invalid audio option name";
    }
    return value;
}

function label(value, fallback) {
    if (typeof value !== "string") value = fallback;
    const cleaned = value.replace(/[\x00-\x1f\ud800-\udfff]/g, " ").split(/\s+/).filter(Boolean).join(" ");
    return cleaned.slice(0, 160) || fallback;
}

function serverId(info) {
    if (!info || typeof info !== "object" || Array.isArray(info)) throw "Invalid audio server information";
    const parts = [info.server_string, info.cookie, info.server_name];
    for (const part of parts)
        if (typeof part !== "string" || part.length === 0 || part.length > 4096)
            throw "Audio server identity is unavailable";
    return Digest.sha256hex(Digest.pyJson(parts));
}

function identity(kind, row) {
    const index = integer(row.index);
    const props = row.properties;
    let serial = props && typeof props === "object" ? props["object.serial"] : undefined;
    if (typeof serial === "number" && Number.isInteger(serial)) serial = String(serial);
    if (typeof serial !== "string" || !/^[0-9]{1,20}$/.test(serial) || Number(serial) > 18446744073709551615)
        throw "PipeWire object identity is unavailable; use Advanced audio settings";
    serial = String(parseInt(serial, 10));
    return {id: kind + "/" + index + "/" + serial, index: index, serial: serial};
}

function selected(value) {
    if (value !== null && typeof value === "object") return name(value.name);
    if (value === null || value === undefined || value === "") return "";
    return name(value);
}

function parseLatencyUsec(raw) {
    if (typeof raw === "number" && Number.isFinite(raw)) return Math.trunc(raw);
    if (typeof raw === "string") {
        const match = raw.trim().match(/^([+-]?\d+)(?:\s*usec)?$/i);
        if (match) {
            const parsed = parseInt(match[1], 10);
            if (Number.isFinite(parsed)) return parsed;
        }
    }
    return 0;
}

function parseVolume(volumeMap) {
    if (!volumeMap || typeof volumeMap !== "object" || Array.isArray(volumeMap))
        return {percent: 100, channels: []};
    const channels = [];
    let maxPercent = -1;
    for (const ch of Object.keys(volumeMap)) {
        const entry = volumeMap[ch];
        if (!entry || typeof entry !== "object") continue;
        const raw = entry.value_percent;
        let pct = NaN;
        if (typeof raw === "number" && Number.isFinite(raw)) {
            pct = Math.round(raw);
        } else if (typeof raw === "string") {
            const match = raw.trim().match(/^(\d+(?:\.\d+)?)\s*%?$/);
            if (match) pct = Math.round(parseFloat(match[1]));
        }
        if (!Number.isFinite(pct)) continue;
        const clamped = Math.max(0, Math.min(150, pct));
        channels.push({name: ch, percent: clamped});
        if (clamped > maxPercent) maxPercent = clamped;
    }
    return {percent: channels.length ? maxPercent : 100, channels: channels};
}

function parseBalance(value) {
    if (typeof value !== "number" || !Number.isFinite(value)) return 0;
    const clamped = Math.max(-1, Math.min(1, value));
    const rounded = Math.round(clamped * 100) / 100;
    return Object.is(rounded, -0) ? 0 : rounded;
}

function balanceChannelVolumes(basePercent, balance, channelCount) {
    const rawBase = Number(basePercent);
    const base = Number.isFinite(rawBase) ? Math.max(0, Math.min(150, Math.round(rawBase))) : 0;
    const rawBal = Number(balance);
    const bal = Number.isFinite(rawBal) ? Math.max(-1, Math.min(1, rawBal)) : 0;
    const rawCount = Number(channelCount);
    const count = Number.isFinite(rawCount) && rawCount > 0 ? Math.max(1, Math.min(16, Math.round(rawCount))) : 2;
    if (count === 1) return [base + "%"];
    const left = bal > 0 ? Math.round(base * (1 - bal)) : base;
    const right = bal < 0 ? Math.round(base * (1 + bal)) : base;
    const out = [];
    for (let i = 0; i < count; i++) out.push((i % 2 === 0 ? left : right) + "%");
    return out;
}

function normalizeAvailability(item) {
    let available = "availability" in item ? item.availability : item.available !== undefined ? item.available : "unknown";
    if (typeof available === "string")
        available = {available: "yes", "not available": "no", "availability unknown": "unknown"}[available] || available;
    if (!(available === null || typeof available === "boolean"
            || (typeof available === "string" && (available === "yes" || available === "no" || available === "unknown"))))
        throw "Invalid audio availability";
    return available !== "no" && available !== false;
}

function optionList(values) {
    if (values && typeof values === "object" && !Array.isArray(values)) {
        const listed = [];
        for (const key of Object.keys(values)) {
            const item = values[key];
            if (!item || typeof item !== "object") throw "Invalid audio option";
            listed.push(Object.assign({}, item, {name: key}));
        }
        values = listed;
    }
    if (!Array.isArray(values) || values.length > 64) throw "Audio options exceed the supported inventory";
    return values;
}

// pactl --format=json emits profiles/ports as an object map or array and availability as string or bool across PipeWire versions.
function options(values) {
    const items = optionList(values);
    const result = [];
    const seen = {};
    for (const item of items) {
        if (!item || typeof item !== "object") throw "Invalid audio option";
        const key = name(item.name);
        if (seen[key]) throw "Ambiguous audio options";
        seen[key] = true;
        result.push({name: key, title: label(item.description, key), available: normalizeAvailability(item)});
    }
    return result;
}

function cardPorts(values) {
    if (values === undefined || values === null) return [];
    const items = optionList(values);
    const result = [];
    const seen = {};
    for (const item of items) {
        if (!item || typeof item !== "object") throw "Invalid audio option";
        const key = name(item.name);
        if (seen[key]) throw "Ambiguous audio options";
        seen[key] = true;
        result.push({name: key, title: label(item.description, key),
            available: normalizeAvailability(item), latencyOffset: parseLatencyUsec(item.latency_offset)});
    }
    return result;
}

function isPeakMonitor(row) {
    const props = row.properties && typeof row.properties === "object" ? row.properties : {};
    const appId = String(props["application.id"] || "").toLowerCase();
    const appName = String(props["application.name"] || "").toLowerCase();
    const binary = String(props["application.process.binary"] || "").toLowerCase();
    const mediaName = String(props["media.name"] || "").toLowerCase();
    return mediaName === "peak detect" || appId.includes("pavucontrol")
        || appName.includes("pavucontrol") || binary === "pavucontrol";
}

function hasValidSerial(row) {
    const props = row.properties;
    let serial = props && typeof props === "object" ? props["object.serial"] : undefined;
    if (typeof serial === "number" && Number.isInteger(serial)) serial = String(serial);
    return typeof serial === "string" && /^[0-9]{1,20}$/.test(serial) && Number(serial) <= 18446744073709551615;
}

function rows(values, kind) {
    if (!Array.isArray(values)) throw "Invalid audio inventory";
    const result = [];
    const indexes = {}, serials = {};
    for (const row of values) {
        if (!row || typeof row !== "object") throw "Invalid audio object";
        const ref = identity(kind, row);
        if (indexes[ref.index] || serials[ref.serial]) throw "Ambiguous audio identities; refresh devices";
        indexes[ref.index] = true; serials[ref.serial] = true;
        result.push([ref, row]);
    }
    return result;
}

function normalize(info, cards, sinks, sources, streams, recordingStreams) {
    const recList = recordingStreams === undefined ? [] : recordingStreams;
    const collections = [cards, sinks, sources, streams, recList];
    let total = 0;
    for (const collection of collections) {
        if (!Array.isArray(collection)) throw "Invalid audio inventory";
        total += collection.length;
    }
    if (total > 192) throw "Audio inventory exceeds 192 objects or is malformed";
    const model = {available: true, serverId: serverId(info), server: label(info.server_name, "Audio server"),
        cards: [], sinks: [], sources: [], streams: [], recordingStreams: [], error: "", stale: false};
    for (const [ref, row] of rows(cards, "card")) {
        const key = name(row.name);
        const props = row.properties || {};
        model.cards.push({id: ref.id, index: ref.index, serial: ref.serial, name: key,
            title: label(props["device.description"], key), profiles: options(row.profiles !== undefined ? row.profiles : {}),
            activeProfile: selected(row.active_profile), ports: cardPorts(row.ports)});
    }
    const cardIds = {};
    for (const card of model.cards) cardIds[card.index] = card.id;
    for (const [group, kind] of [["sinks", "sink"], ["sources", "source"]]) {
        const defaultName = group === "sinks" ? info.default_sink_name : info.default_source_name;
        for (const [ref, row] of rows(group === "sinks" ? sinks : sources, kind)) {
            const key = name(row.name);
            const card = row.card === null || row.card === undefined ? null : integer(row.card);
            const props = row.properties || {};
            const vol = parseVolume(row.volume);
            const isMonitor = Boolean(row.monitor_of_sink) || key.endsWith(".monitor")
                || String(props["device.class"] || "") === "monitor";
            const isDefault = typeof defaultName === "string" && defaultName.length > 0 && key === defaultName;
            model[group].push({id: ref.id, index: ref.index, serial: ref.serial, name: key,
                title: label(row.description, key), kind: kind, cardId: card === null ? "" : (cardIds[card] || ""),
                ports: options(row.ports !== undefined ? row.ports : []), activePort: selected(row.active_port),
                volumePercent: vol.percent, muted: row.mute === true, balance: parseBalance(row.balance),
                channels: vol.channels, isMonitor: isMonitor, isDefault: isDefault});
        }
    }
    const sinkIds = {};
    for (const sink of model.sinks) sinkIds[sink.index] = sink.id;
    for (const [ref, row] of rows(streams, "stream")) {
        const props = row.properties || {};
        const title = label(props["application.name"], "Audio application");
        const vol = parseVolume(row.volume);
        model.streams.push({id: ref.id, index: ref.index, serial: ref.serial, title: title,
            detail: label(props["media.name"], title), sinkId: sinkIds[integer(row.sink)] || "",
            volumePercent: vol.percent, muted: row.mute === true});
    }
    const sourceIds = {};
    for (const source of model.sources) sourceIds[source.index] = source.id;
    const recIndexes = {}, recSerials = {};
    for (const row of recList) {
        if (!row || typeof row !== "object") throw "Invalid audio object";
        if (isPeakMonitor(row) || !hasValidSerial(row)) continue;
        const ref = identity("recStream", row);
        if (recIndexes[ref.index] || recSerials[ref.serial]) throw "Ambiguous audio identities; refresh devices";
        recIndexes[ref.index] = true; recSerials[ref.serial] = true;
        const props = row.properties || {};
        const title = label(props["application.name"], "Recording application");
        const vol = parseVolume(row.volume);
        const srcIdx = row.source === null || row.source === undefined ? null : integer(row.source);
        model.recordingStreams.push({id: ref.id, index: ref.index, serial: ref.serial, title: title,
            detail: label(props["media.name"], title), sourceId: srcIdx === null ? "" : (sourceIds[srcIdx] || ""),
            volumePercent: vol.percent, muted: row.mute === true});
    }
    for (const group of ["cards", "sinks", "sources", "streams", "recordingStreams"])
        model[group].sort((left, right) => left.index - right.index);
    if (JSON.stringify(model).length > 256 * 1024) throw "Audio inventory exceeds 256 KiB";
    return model;
}

const ID_RE = /^(card|sink|source|stream|recStream)\/[0-9]{1,10}\/[0-9]{1,20}$/;

function validatePercent(value) {
    if (typeof value !== "number" || !Number.isInteger(value) || value < 0 || value > 150)
        throw "Volume must be an integer between 0 and 150";
}

function validate(action, request) {
    if (action === "audioDevicesRefresh") return;
    const fields = {
        audioProfile: ["cardId", "profile"],
        audioPort: ["deviceId", "port"],
        audioRoute: ["streamId", "sinkId"],
        audioDefault: ["deviceId"],
        audioVolume: ["deviceId"],
        audioMute: ["deviceId"],
        audioStreamVolume: ["streamId"],
        audioStreamMute: ["streamId"],
        audioRecordRoute: ["streamId", "sourceId"],
        audioLatencyOffset: ["cardId", "port"]
    };
    if (!fields[action]) throw "Unknown audio device action";
    if (!request || typeof request !== "object" || typeof request.serverId !== "string" || !/^[0-9a-f]{64}$/.test(request.serverId))
        throw "Invalid audio device request; refresh devices";
    for (const field of fields[action]) {
        const value = request[field];
        if (field.slice(-2) === "Id") {
            if (typeof value !== "string" || !ID_RE.test(value))
                throw "Invalid audio device identity";
        } else name(value);
    }
    if (action === "audioVolume" || action === "audioStreamVolume") {
        validatePercent(request.volumePercent);
        if (action === "audioVolume" && request.balance !== undefined && request.balance !== null) {
            if (typeof request.balance !== "number" || !Number.isFinite(request.balance)
                    || request.balance < -1 || request.balance > 1)
                throw "Balance must be between -1 and 1";
        }
    } else if (action === "audioMute" || action === "audioStreamMute") {
        if (typeof request.muted !== "boolean") throw "Invalid audio mute state";
    } else if (action === "audioLatencyOffset") {
        if (typeof request.offsetUs !== "number" || !Number.isInteger(request.offsetUs))
            throw "Latency offset must be between -500 ms and +500 ms";
        if (request.offsetUs < -500000 || request.offsetUs > 500000)
            throw "Latency offset must be between -500 ms and +500 ms";
    }
}

function selection(model, action, request) {
    validate(action, request);
    if (request.serverId !== model.serverId) throw "Audio server changed; refresh devices before retrying";
    function find(groups, ident) {
        const found = [];
        for (const group of groups)
            for (const row of (model[group] || []))
                if (row.id === ident) found.push([group, row]);
        if (found.length !== 1) throw "Audio object changed or disappeared; refresh devices";
        return found[0];
    }
    if (action === "audioRoute") {
        const [group, row] = find(["streams"], request.streamId);
        const target = find(["sinks"], request.sinkId)[1];
        return {argv: ["move-sink-input", String(row.index), String(target.index)], group: group, id: row.id,
            field: "sinkId", value: target.id, message: "Application output confirmed"};
    }
    if (action === "audioRecordRoute") {
        const [group, row] = find(["recordingStreams"], request.streamId);
        const target = find(["sources"], request.sourceId)[1];
        return {argv: ["move-source-output", String(row.index), String(target.index)], group: group, id: row.id,
            field: "sourceId", value: target.id, message: "Recording input confirmed"};
    }
    if (action === "audioDefault") {
        const [group, row] = find(["sinks", "sources"], request.deviceId);
        return {argv: [group === "sinks" ? "set-default-sink" : "set-default-source", row.name],
            group: group, id: row.id, field: "isDefault", value: true, message: "Default audio device updated"};
    }
    if (action === "audioVolume") {
        const [group, row] = find(["sinks", "sources"], request.deviceId);
        const bal = request.balance !== undefined && request.balance !== null
            ? request.balance : (typeof row.balance === "number" ? row.balance : 0);
        const vols = balanceChannelVolumes(request.volumePercent, bal, (row.channels || []).length);
        return {argv: [group === "sinks" ? "set-sink-volume" : "set-source-volume", String(row.index)].concat(vols),
            group: group, id: row.id, instant: true, message: "Volume updated"};
    }
    if (action === "audioMute") {
        const [group, row] = find(["sinks", "sources"], request.deviceId);
        return {argv: [group === "sinks" ? "set-sink-mute" : "set-source-mute", String(row.index), request.muted ? "1" : "0"],
            group: group, id: row.id, instant: true, message: request.muted ? "Muted" : "Unmuted"};
    }
    if (action === "audioStreamVolume") {
        const [group, row] = find(["streams", "recordingStreams"], request.streamId);
        const isRec = group === "recordingStreams";
        return {argv: [isRec ? "set-source-output-volume" : "set-sink-input-volume", String(row.index), request.volumePercent + "%"],
            group: group, id: row.id, instant: true, message: "App volume updated"};
    }
    if (action === "audioStreamMute") {
        const [group, row] = find(["streams", "recordingStreams"], request.streamId);
        const isRec = group === "recordingStreams";
        return {argv: [isRec ? "set-source-output-mute" : "set-sink-input-mute", String(row.index), request.muted ? "1" : "0"],
            group: group, id: row.id, instant: true, message: request.muted ? "App muted" : "App unmuted"};
    }
    if (action === "audioLatencyOffset") {
        const [group, row] = find(["cards"], request.cardId);
        if (!(row.ports || []).some(item => item.name === request.port)) throw "This audio port is unavailable";
        return {argv: ["set-port-latency-offset", String(row.index), request.port, String(request.offsetUs)],
            group: group, id: row.id, instant: true, message: "Port latency offset updated"};
    }
    const key = action === "audioProfile" ? "cardId" : "deviceId";
    const [group, row] = find(action === "audioProfile" ? ["cards"] : ["sinks", "sources"], request[key]);
    const choice = action === "audioProfile" ? request.profile : request.port;
    const choices = action === "audioProfile" ? row.profiles : row.ports;
    if (!choices.some(item => item.name === choice && item.available)) throw "This audio option is unavailable";
    const profile = action === "audioProfile";
    return {argv: [profile ? "set-card-profile" : group === "sinks" ? "set-sink-port" : "set-source-port", String(row.index), choice],
        group: group, id: row.id, field: profile ? "activeProfile" : "activePort", value: choice,
        message: profile ? "Audio profile confirmed" : "Audio port confirmed"};
}

function routePlan(info, objects, streamSerial, targetSerial, isInput) {
    if (!info || typeof info !== "object") throw "Invalid audio server information";
    const cookie = info.cookie;
    if (typeof cookie !== "string" || !/^[0-9a-fA-F]{4}:[0-9a-fA-F]{4}$/.test(cookie))
        throw "Cannot verify the local PipeWire core for this audio server";
    if (!Array.isArray(objects) || objects.length > 2048) throw "Invalid PipeWire inventory";
    const cores = objects.filter(obj => obj && typeof obj === "object" && obj.type === "PipeWire:Interface:Core");
    const core = cores.length === 1 ? cores[0].info : null;
    if (!core || typeof core !== "object" || typeof core.cookie !== "number" || !Number.isInteger(core.cookie)
            || core.cookie !== parseInt(cookie.replace(":", ""), 16))
        throw "Audio server does not match the local PipeWire core; use Advanced audio settings";
    function node(serial, kind) {
        const found = [];
        for (const obj of objects) {
            if (!obj || typeof obj !== "object" || obj.type !== "PipeWire:Interface:Node") continue;
            const details = obj.info;
            const props = details && typeof details === "object" ? details.props : null;
            if (!props || typeof props !== "object") continue;
            if (String(props["object.serial"]) === serial && props["media.class"] === kind)
                found.push(integer(obj.id));
        }
        if (found.length !== 1) throw "Audio node changed or is ambiguous; refresh devices";
        return found[0];
    }
    const streamClass = isInput === true ? "Stream/Input/Audio" : "Stream/Output/Audio";
    const targetClass = isInput === true ? "Audio/Source" : "Audio/Sink";
    const source = node(streamSerial, streamClass);
    node(targetSerial, targetClass);
    return [source, targetSerial];
}

// Write target.object (object.serial) and clear deprecated target.node (object.id) metadata so WirePlumber routes cleanly.
function applyRouteArgv(node, serial) {
    return [["pw-metadata", "-n", "default", String(node), "target.object", serial, "Spa:Id"],
            ["pw-metadata", "-n", "default", String(node), "target.node"]];
}

function observed(data, change) {
    const kind = {cards: "card", sinks: "sink", sources: "source", streams: "stream", recordingStreams: "recStream"}[change.group];
    if (!Array.isArray(data) || data.length > 192) throw "Invalid audio read-back";
    for (const row of data) {
        if (!row || typeof row !== "object") throw "Invalid audio read-back";
        if (change.group === "recordingStreams") {
            if (!hasValidSerial(row)) continue;
            if (identity(kind, row).id !== change.id) continue;
            return integer(row.source) === Number(change.argv[2]);
        }
        if (identity(kind, row).id !== change.id) continue;
        return change.group === "streams" ? integer(row.sink) === Number(change.argv[2])
            : selected(change.group === "cards" ? row.active_profile : row.active_port) === change.value;
    }
    return false;
}
