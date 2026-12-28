.pragma library

var VERSION_SPECS = [
    null,
    { cap: 14, totalData: 16, ecPerBlock: 10, g1Count: 1, g1Data: 16, g2Count: 0, g2Data: 0, align: [] },
    { cap: 26, totalData: 28, ecPerBlock: 16, g1Count: 1, g1Data: 28, g2Count: 0, g2Data: 0, align: [6, 18] },
    { cap: 42, totalData: 44, ecPerBlock: 26, g1Count: 1, g1Data: 44, g2Count: 0, g2Data: 0, align: [6, 22] },
    { cap: 62, totalData: 64, ecPerBlock: 18, g1Count: 2, g1Data: 32, g2Count: 0, g2Data: 0, align: [6, 26] },
    { cap: 84, totalData: 86, ecPerBlock: 24, g1Count: 2, g1Data: 43, g2Count: 0, g2Data: 0, align: [6, 30] },
    { cap: 106, totalData: 108, ecPerBlock: 16, g1Count: 4, g1Data: 27, g2Count: 0, g2Data: 0, align: [6, 34] },
    { cap: 122, totalData: 124, ecPerBlock: 18, g1Count: 4, g1Data: 31, g2Count: 0, g2Data: 0, align: [6, 22, 38] },
    { cap: 152, totalData: 154, ecPerBlock: 22, g1Count: 2, g1Data: 38, g2Count: 2, g2Data: 39, align: [6, 24, 42] },
    { cap: 180, totalData: 182, ecPerBlock: 22, g1Count: 3, g1Data: 36, g2Count: 2, g2Data: 37, align: [6, 26, 46] },
    { cap: 213, totalData: 216, ecPerBlock: 26, g1Count: 4, g1Data: 43, g2Count: 1, g2Data: 44, align: [6, 28, 50] }
];

var GF_EXP = new Array(512);
var GF_LOG = new Array(256);
(function initGalois() {
    var x = 1;
    for (var i = 0; i < 255; i++) {
        GF_EXP[i] = x;
        GF_LOG[x] = i;
        x <<= 1;
        if (x & 0x100) x ^= 0x11d;
    }
    for (var j = 255; j < 512; j++) GF_EXP[j] = GF_EXP[j - 255];
    GF_LOG[0] = 0;
})();

function gfMul(a, b) {
    if (a === 0 || b === 0) return 0;
    return GF_EXP[GF_LOG[a] + GF_LOG[b]];
}

function rsGenerator(degree) {
    var poly = [1];
    for (var i = 0; i < degree; i++) {
        var factor = GF_EXP[i];
        var next = new Array(poly.length + 1);
        for (var k = 0; k < next.length; k++) next[k] = 0;
        for (var j = 0; j < poly.length; j++) {
            next[j] ^= poly[j];
            next[j + 1] ^= gfMul(poly[j], factor);
        }
        poly = next;
    }
    return poly;
}

function rsRemainder(data, ecLen) {
    var gen = rsGenerator(ecLen);
    var rem = new Array(ecLen);
    for (var i = 0; i < ecLen; i++) rem[i] = 0;
    for (var d = 0; d < data.length; d++) {
        var factor = data[d] ^ rem[0];
        for (var j = 0; j < ecLen - 1; j++) rem[j] = rem[j + 1] ^ gfMul(gen[j + 1], factor);
        rem[ecLen - 1] = gfMul(gen[ecLen], factor);
    }
    return rem;
}

function utf8Bytes(text) {
    var str = String(text);
    var bytes = [];
    for (var i = 0; i < str.length; i++) {
        var code = str.charCodeAt(i);
        if (code >= 0xd800 && code <= 0xdbff && i + 1 < str.length) {
            var low = str.charCodeAt(i + 1);
            if (low >= 0xdc00 && low <= 0xdfff) {
                code = 0x10000 + ((code - 0xd800) << 10) + (low - 0xdc00);
                i++;
            }
        }
        if (code < 0x80) {
            bytes.push(code);
        } else if (code < 0x800) {
            bytes.push(0xc0 | (code >> 6), 0x80 | (code & 0x3f));
        } else if (code < 0x10000) {
            bytes.push(0xe0 | (code >> 12), 0x80 | ((code >> 6) & 0x3f), 0x80 | (code & 0x3f));
        } else {
            bytes.push(
                0xf0 | (code >> 18),
                0x80 | ((code >> 12) & 0x3f),
                0x80 | ((code >> 6) & 0x3f),
                0x80 | (code & 0x3f)
            );
        }
    }
    return bytes;
}

function selectVersion(byteLen) {
    if (byteLen <= 0) throw new Error("QR payload cannot be empty");
    for (var v = 1; v < VERSION_SPECS.length; v++) {
        if (byteLen <= VERSION_SPECS[v].cap) return v;
    }
    throw new Error("QR payload exceeds 213 UTF-8 bytes");
}

function buildCodewords(bytes, version) {
    var spec = VERSION_SPECS[version];
    var bits = [];
    function pushBits(val, len) {
        for (var i = len - 1; i >= 0; i--) bits.push((val >> i) & 1);
    }
    pushBits(0x4, 4);
    pushBits(bytes.length, version >= 10 ? 16 : 8);
    for (var i = 0; i < bytes.length; i++) pushBits(bytes[i], 8);

    var maxBits = spec.totalData * 8;
    var term = Math.min(4, maxBits - bits.length);
    for (var t = 0; t < term; t++) bits.push(0);
    while (bits.length % 8 !== 0) bits.push(0);

    var data = [];
    for (var b = 0; b < bits.length; b += 8) {
        var byteVal = 0;
        for (var k = 0; k < 8; k++) byteVal = (byteVal << 1) | bits[b + k];
        data.push(byteVal);
    }
    var padIdx = 0;
    while (data.length < spec.totalData) {
        data.push(padIdx % 2 === 0 ? 0xec : 0x11);
        padIdx++;
    }

    var blocks = [];
    var ecBlocks = [];
    var offset = 0;
    var maxDataLen = 0;
    for (var g1 = 0; g1 < spec.g1Count; g1++) {
        var slice1 = data.slice(offset, offset + spec.g1Data);
        offset += spec.g1Data;
        blocks.push(slice1);
        ecBlocks.push(rsRemainder(slice1, spec.ecPerBlock));
        if (slice1.length > maxDataLen) maxDataLen = slice1.length;
    }
    for (var g2 = 0; g2 < spec.g2Count; g2++) {
        var slice2 = data.slice(offset, offset + spec.g2Data);
        offset += spec.g2Data;
        blocks.push(slice2);
        ecBlocks.push(rsRemainder(slice2, spec.ecPerBlock));
        if (slice2.length > maxDataLen) maxDataLen = slice2.length;
    }

    var interleaved = [];
    for (var di = 0; di < maxDataLen; di++) {
        for (var bi = 0; bi < blocks.length; bi++) {
            if (di < blocks[bi].length) interleaved.push(blocks[bi][di]);
        }
    }
    for (var ei = 0; ei < spec.ecPerBlock; ei++) {
        for (var eb = 0; eb < ecBlocks.length; eb++) interleaved.push(ecBlocks[eb][ei]);
    }
    return interleaved;
}

function formatBits(mask) {
    var data = (0 << 3) | mask;
    var rem = data << 10;
    for (var i = 14; i >= 10; i--) {
        if ((rem >> i) & 1) rem ^= 0x537 << (i - 10);
    }
    return ((data << 10) | rem) ^ 0x5412;
}

function versionBits(version) {
    var rem = version << 12;
    for (var i = 17; i >= 12; i--) {
        if ((rem >> i) & 1) rem ^= 0x1f25 << (i - 12);
    }
    return (version << 12) | rem;
}

function setModule(modules, isFn, size, r, c, dark) {
    var idx = r * size + c;
    modules[idx] = dark ? 1 : 0;
    isFn[idx] = 1;
}

function drawFinder(modules, isFn, size, top, left) {
    for (var dr = -1; dr <= 7; dr++) {
        var r = top + dr;
        if (r < 0 || r >= size) continue;
        for (var dc = -1; dc <= 7; dc++) {
            var c = left + dc;
            if (c < 0 || c >= size) continue;
            var inside = dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6;
            var dark = inside && (
                dr === 0 || dr === 6 || dc === 0 || dc === 6
                || (dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4)
            );
            setModule(modules, isFn, size, r, c, dark);
        }
    }
}

function drawAlignment(modules, isFn, size, centerR, centerC) {
    for (var dr = -2; dr <= 2; dr++) {
        for (var dc = -2; dc <= 2; dc++) {
            var dist = Math.max(Math.abs(dr), Math.abs(dc));
            setModule(modules, isFn, size, centerR + dr, centerC + dc, dist !== 1);
        }
    }
}

function writeFormat(modules, isFn, size, mask) {
    var bits = formatBits(mask);
    var c1 = [
        [8, 0], [8, 1], [8, 2], [8, 3], [8, 4], [8, 5], [8, 7], [8, 8],
        [7, 8], [5, 8], [4, 8], [3, 8], [2, 8], [1, 8], [0, 8]
    ];
    var c2 = [
        [size - 1, 8], [size - 2, 8], [size - 3, 8], [size - 4, 8],
        [size - 5, 8], [size - 6, 8], [size - 7, 8],
        [8, size - 8], [8, size - 7], [8, size - 6], [8, size - 5],
        [8, size - 4], [8, size - 3], [8, size - 2], [8, size - 1]
    ];
    for (var k = 0; k < 15; k++) {
        var dark = ((bits >> (14 - k)) & 1) === 1;
        setModule(modules, isFn, size, c1[k][0], c1[k][1], dark);
        setModule(modules, isFn, size, c2[k][0], c2[k][1], dark);
    }
}

function writeVersion(modules, isFn, size, version) {
    if (version < 7) return;
    var bits = versionBits(version);
    for (var i = 0; i < 18; i++) {
        var dark = ((bits >> i) & 1) === 1;
        var a = Math.floor(i / 3);
        var b = size - 11 + (i % 3);
        setModule(modules, isFn, size, b, a, dark);
        setModule(modules, isFn, size, a, b, dark);
    }
}

function maskBit(mask, r, c) {
    switch (mask) {
    case 0: return (r + c) % 2 === 0;
    case 1: return r % 2 === 0;
    case 2: return c % 3 === 0;
    case 3: return (r + c) % 3 === 0;
    case 4: return (Math.floor(r / 2) + Math.floor(c / 3)) % 2 === 0;
    case 5: return ((r * c) % 2 + (r * c) % 3) === 0;
    case 6: return (((r * c) % 2 + (r * c) % 3) % 2) === 0;
    default: return (((r + c) % 2 + (r * c) % 3) % 2) === 0;
    }
}

function penaltyLine(line) {
    var score = 0;
    var runColor = line[0];
    var runLen = 1;
    for (var i = 1; i < line.length; i++) {
        if (line[i] === runColor) {
            runLen++;
        } else {
            if (runLen >= 5) score += 3 + (runLen - 5);
            runColor = line[i];
            runLen = 1;
        }
    }
    if (runLen >= 5) score += 3 + (runLen - 5);

    for (var j = 0; j <= line.length - 11; j++) {
        if (
            (line[j] === 1 && line[j + 1] === 0 && line[j + 2] === 1 && line[j + 3] === 1
                && line[j + 4] === 1 && line[j + 5] === 0 && line[j + 6] === 1
                && line[j + 7] === 0 && line[j + 8] === 0 && line[j + 9] === 0 && line[j + 10] === 0)
            || (line[j] === 0 && line[j + 1] === 0 && line[j + 2] === 0 && line[j + 3] === 0
                && line[j + 4] === 1 && line[j + 5] === 0 && line[j + 6] === 1
                && line[j + 7] === 1 && line[j + 8] === 1 && line[j + 9] === 0 && line[j + 10] === 1)
        ) {
            score += 40;
        }
    }
    return score;
}

function penaltyScore(modules, size) {
    var score = 0;
    var row = new Array(size);
    var col = new Array(size);
    for (var r = 0; r < size; r++) {
        for (var c = 0; c < size; c++) {
            row[c] = modules[r * size + c];
            col[c] = modules[c * size + r];
        }
        score += penaltyLine(row) + penaltyLine(col);
    }
    for (var br = 0; br < size - 1; br++) {
        for (var bc = 0; bc < size - 1; bc++) {
            var v = modules[br * size + bc];
            if (
                v === modules[br * size + bc + 1]
                && v === modules[(br + 1) * size + bc]
                && v === modules[(br + 1) * size + bc + 1]
            ) {
                score += 3;
            }
        }
    }
    var dark = 0;
    for (var i = 0; i < modules.length; i++) dark += modules[i];
    var total = size * size;
    var k = Math.floor(Math.abs(dark * 20 - total * 10) / total);
    score += k * 10;
    return score;
}

function encodeMatrix(text) {
    if (typeof text !== "string" || text.length === 0) {
        throw new Error("QR payload cannot be empty");
    }
    var bytes = utf8Bytes(text);
    var version = selectVersion(bytes.length);
    var spec = VERSION_SPECS[version];
    var size = 21 + 4 * (version - 1);
    var base = new Array(size * size);
    var isFn = new Array(size * size);
    for (var i = 0; i < base.length; i++) {
        base[i] = 0;
        isFn[i] = 0;
    }

    drawFinder(base, isFn, size, 0, 0);
    drawFinder(base, isFn, size, 0, size - 7);
    drawFinder(base, isFn, size, size - 7, 0);

    for (var p = 8; p < size - 8; p++) {
        var dark = p % 2 === 0;
        setModule(base, isFn, size, 6, p, dark);
        setModule(base, isFn, size, p, 6, dark);
    }

    var align = spec.align;
    for (var ar = 0; ar < align.length; ar++) {
        for (var ac = 0; ac < align.length; ac++) {
            var cr = align[ar];
            var cc = align[ac];
            if ((cr < 9 && cc < 9) || (cr < 9 && cc >= size - 8) || (cr >= size - 8 && cc < 9)) continue;
            drawAlignment(base, isFn, size, cr, cc);
        }
    }

    setModule(base, isFn, size, size - 8, 8, true);
    writeFormat(base, isFn, size, 0);
    writeVersion(base, isFn, size, version);

    var codewords = buildCodewords(bytes, version);
    var bitIdx = 0;
    var totalBits = codewords.length * 8;
    var upward = true;
    for (var col = size - 1; col > 0; col -= 2) {
        if (col === 6) col--;
        for (var step = 0; step < size; step++) {
            var r = upward ? size - 1 - step : step;
            for (var dx = 0; dx < 2; dx++) {
                var c = col - dx;
                var idx = r * size + c;
                if (isFn[idx]) continue;
                var bit = 0;
                if (bitIdx < totalBits) {
                    bit = (codewords[bitIdx >> 3] >> (7 - (bitIdx & 7))) & 1;
                    bitIdx++;
                }
                base[idx] = bit;
            }
        }
        upward = !upward;
    }

    var bestScore = Infinity;
    var bestModules = null;
    for (var m = 0; m < 8; m++) {
        var candidate = base.slice();
        var candFn = isFn.slice();
        for (var mr = 0; mr < size; mr++) {
            for (var mc = 0; mc < size; mc++) {
                var midx = mr * size + mc;
                if (!candFn[midx] && maskBit(m, mr, mc)) candidate[midx] ^= 1;
            }
        }
        writeFormat(candidate, candFn, size, m);
        var sc = penaltyScore(candidate, size);
        if (sc < bestScore) {
            bestScore = sc;
            bestModules = candidate;
        }
    }
    return { version: version, size: size, modules: bestModules };
}

function escapeWifiField(value) {
    return String(value === null || value === undefined ? "" : value).replace(/([\\;,:"])/g, "\\$1");
}

function wifiPayload(ssid, password, security, hidden) {
    var sec = String(security || "").toLowerCase();
    var type = (!sec || sec === "none" || sec === "nopass" || sec === "open")
        ? "nopass"
        : (sec === "wep" ? "WEP" : "WPA");
    var parts = ["T:" + type, "S:" + escapeWifiField(ssid)];
    if (type !== "nopass") parts.push("P:" + escapeWifiField(password || ""));
    parts.push("H:" + (hidden ? "true" : "false"));
    return "WIFI:" + parts.join(";") + ";;";
}

function encodeWifi(ssid, password, security, hidden) {
    var payload = wifiPayload(ssid, password, security, hidden);
    var qr = encodeMatrix(payload);
    return { version: qr.version, size: qr.size, modules: qr.modules, payload: payload };
}
