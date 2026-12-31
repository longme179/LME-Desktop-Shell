.pragma library

function initial() {
    return {
        apps: [
            {id: "org.mozilla.firefox.desktop", name: "Firefox", icon: "firefox", path: "", terminal: false},
            {id: "kitty.desktop", name: "Kitty", icon: "kitty", path: "", terminal: false},
            {id: "org.gnome.Nautilus.desktop", name: "Files", icon: "org.gnome.Nautilus", path: "", terminal: false}
        ],
        niri: {
            available: true,
            workspaces: [
                {id: 1, idx: 1, name: null, output: "eDP-1", is_focused: true, is_active: true},
                {id: 2, idx: 2, name: null, output: "eDP-1", is_focused: false, is_active: false},
                {id: 3, idx: 3, name: null, output: "eDP-1", is_focused: false, is_active: false},
                {id: 4, idx: 4, name: null, output: "eDP-1", is_focused: false, is_active: false}
            ],
            windows: [
                {id: 1, title: "Desktop preview", app_id: "firefox", workspace_id: 1, is_focused: true},
                {id: 2, title: "Terminal · project", app_id: "kitty", workspace_id: 1, is_focused: false},
                {id: 3, title: "Documents", app_id: "org.gnome.Nautilus", workspace_id: 2, is_focused: false}
            ]
        },
        system: {
            cpu: 12.4, memoryPercent: 34.2, memoryUsedGiB: 5.47, memoryTotalGiB: 16, tempC: 47,
            battery: {available: true, percent: 82, charging: false, acOnline: false},
            network: {
                available: true, enabled: true, connected: true, wifiConnected: true, ssid: "Home Wi-Fi", strength: 88, device: "wlp1s0", activeIp4: "192.168.1.42/24",
                saved: [
                    {uuid: "11111111-1111-4111-8111-111111111101", name: "Home Wi-Fi"},
                    {uuid: "11111111-1111-4111-8111-111111111102", name: "Studio 5G"},
                    {uuid: "11111111-1111-4111-8111-111111111103", name: "Cafe Downtown"}
                ],
                allSaved: [
                    {uuid: "11111111-1111-4111-8111-111111111101", name: "Home Wi-Fi"},
                    {uuid: "11111111-1111-4111-8111-111111111102", name: "Studio 5G"},
                    {uuid: "11111111-1111-4111-8111-111111111103", name: "Cafe Downtown"}
                ],
                networks: [
                    {ssid: "Home Wi-Fi", strength: 88, connected: true, saved: true, savedUuid: "11111111-1111-4111-8111-111111111101", secured: true, security: "WPA3", bssid: "AA:BB:CC:DD:EE:01"},
                    {ssid: "Studio 5G", strength: 76, connected: false, saved: true, savedUuid: "11111111-1111-4111-8111-111111111102", secured: true, security: "WPA2", bssid: "AA:BB:CC:DD:EE:03"},
                    {ssid: "Guest", strength: 62, connected: false, saved: false, savedUuid: "", secured: true, security: "WPA2", bssid: "AA:BB:CC:DD:EE:02"}
                ]
            },
            bluetooth: {
                available: true, enabled: true, softBlocked: false, hardBlocked: false, adapter: "/org/bluez/hci0",
                adapters: [{
                    path: "/org/bluez/hci0",
                    name: "lme-demo",
                    alias: "LME Workstation",
                    address: "AA:BB:CC:DD:EE:FF",
                    enabled: true,
                    powered: true,
                    discoverable: false,
                    discoverableTimeout: 180,
                    discovering: false
                }],
                devices: [
                    {path: "/org/bluez/hci0/dev_AA_BB_CC_DD_EE_FF", id: "bluetooth:AA:BB:CC:DD:EE:FF", name: "Headphones", address: "AA:BB:CC:DD:EE:FF", kind: "headphones", paired: true, connected: true, percentage: 58, charging: null},
                    {path: "/org/bluez/hci0/dev_11_22_33_44_55_66", id: "bluetooth:11:22:33:44:55:66", name: "MX Master Mouse", address: "11:22:33:44:55:66", kind: "mouse", paired: true, connected: false, percentage: null, charging: null}
                ]
            },
            peripheralBatteries: [
                {id: "bluetooth:AA:BB:CC:DD:EE:FF", name: "Headphones", kind: "headphones", connected: true, percentage: 58, charging: null},
                {id: "power_supply:demo-keyboard", name: "Wireless keyboard", kind: "keyboard", connected: true, percentage: 18, charging: false}
            ],
            audio: {available: true, volume: 42, muted: false},
            microphone: {available: true, volume: 60, muted: false},
            brightness: {available: true, percent: 65},
            powerProfile: "balanced",
            powerProfiles: ["power-saver", "balanced", "performance"],
            charging: {available: true, canSet: true, kind: "threshold", mode: "conservation", limitPercent: 85, supports85: true, reason: "", busy: false}
        },
        preferences: {
            language: "en", animations: true, opacity: 0.90, accent: "#9580ff",
            weatherUnit: "celsius", weatherAutoLocation: true, launcherRanking: true,
            surfaceStyle: "glass", popupBlur: true, barBlur: true, reducedTransparency: false
        },
        displays: {
            outputs: [{name: "eDP-1", make: "Demo", model: "Panel", currentMode: "1920x1080@60", modes: ["1920x1080@60"], scale: 1, transform: "normal", x: 0, y: 0, enabled: true}],
            preview: {}
        },
        weather: {
            available: true, configured: true, automatic: true, loading: false, stale: false, error: "",
            location: {name: "Ho Chi Minh City", country: "Vietnam", latitude: 10.82, longitude: 106.63},
            temperature: 29, feelsLike: 32, humidity: 76, wind: 10, windUnit: "km/h", unit: "°C",
            condition: "Partly cloudy", icon: "weather-cloud", updatedAt: Date.now() / 1000,
            daily: [
                {date: "2026-10-11", min: 25, max: 31, rainChance: 30},
                {date: "2026-10-12", min: 24, max: 30, rainChance: 65},
                {date: "2026-10-13", min: 25, max: 32, rainChance: 20}
            ],
            search: {query: "", loading: false, results: [], error: ""}
        },
        monitor: {
            cores: [{name: "CPU0", percent: 14.2}, {name: "CPU1", percent: 10.6}],
            interfaces: [{name: "wlp1s0", download: 124000, upload: 18500}],
            history: [],
            processes: [{pid: 101, name: "firefox", cpu: 5.4, memory: 420.5}],
            processCount: 1,
            sampledAt: Date.now() / 1000,
            error: ""
        },
        wallpaperTransitions: ["fade", "wipe", "grow", "outer", "none"],
        platform: {niriVersion: "Demo", popupBlurSupported: true},
        batterySaver: {active: false, busy: false, error: "", warnings: []},
        wallpaperLibrary: {entries: []},
        palettePreview: {colors: {}, path: ""},
        paletteSinks: {},
        imageUtilities: {themes: [], images: [], colors: []},
        launchpadJobs: {},
        audioDevices: {
            available: true,
            serverId: "0000000000000000000000000000000000000000000000000000000000000001",
            server: "PulseAudio (on PipeWire 1.2.7)",
            cards: [
                {
                    id: "card/42/42",
                    index: 42,
                    serial: "42",
                    name: "alsa_card.pci-0000_00_1f.3",
                    title: "Built-in Audio",
                    profiles: [
                        {name: "output:analog-stereo+input:analog-stereo", title: "Analog Stereo Duplex", available: true},
                        {name: "output:analog-stereo", title: "Analog Stereo Output", available: true},
                        {name: "output:hdmi-stereo", title: "Digital Stereo (HDMI) Output", available: false},
                        {name: "off", title: "Off", available: true}
                    ],
                    activeProfile: "output:analog-stereo+input:analog-stereo",
                    ports: [
                        {name: "analog-output-speaker", title: "Speakers", available: true, latencyOffset: 0},
                        {name: "analog-output-headphones", title: "Headphones", available: true, latencyOffset: 0},
                        {name: "analog-input-internal-mic", title: "Internal Microphone", available: true, latencyOffset: 0}
                    ]
                },
                {
                    id: "card/58/58",
                    index: 58,
                    serial: "58",
                    name: "bluez_card.AA_BB_CC_DD_EE_FF",
                    title: "Headphones (Bluetooth)",
                    profiles: [
                        {name: "a2dp-sink", title: "High Fidelity Playback (A2DP Sink)", available: true},
                        {name: "headset-head-unit", title: "Handsfree Head Unit (HFP)", available: true},
                        {name: "off", title: "Off", available: true}
                    ],
                    activeProfile: "a2dp-sink",
                    ports: [
                        {name: "headphone-output", title: "Bluetooth Headphones", available: true, latencyOffset: 0}
                    ]
                }
            ],
            sinks: [
                {
                    id: "sink/101/101",
                    index: 101,
                    serial: "101",
                    name: "alsa_output.pci-0000_00_1f.3.analog-stereo",
                    title: "Built-in Audio Analog Stereo",
                    kind: "sink",
                    cardId: "card/42/42",
                    ports: [
                        {name: "analog-output-speaker", title: "Speakers", available: true},
                        {name: "analog-output-headphones", title: "Headphones", available: true}
                    ],
                    activePort: "analog-output-speaker",
                    volumePercent: 70,
                    muted: false,
                    balance: 0,
                    channels: [
                        {name: "front-left", percent: 70},
                        {name: "front-right", percent: 70}
                    ],
                    isMonitor: false,
                    isDefault: true
                },
                {
                    id: "sink/102/102",
                    index: 102,
                    serial: "102",
                    name: "bluez_output.AA_BB_CC_DD_EE_FF.1",
                    title: "Headphones",
                    kind: "sink",
                    cardId: "card/58/58",
                    ports: [
                        {name: "headphone-output", title: "Bluetooth Headphones", available: true}
                    ],
                    activePort: "headphone-output",
                    volumePercent: 55,
                    muted: false,
                    balance: 0,
                    channels: [
                        {name: "front-left", percent: 55},
                        {name: "front-right", percent: 55}
                    ],
                    isMonitor: false,
                    isDefault: false
                }
            ],
            sources: [
                {
                    id: "source/201/201",
                    index: 201,
                    serial: "201",
                    name: "alsa_input.pci-0000_00_1f.3.analog-stereo",
                    title: "Built-in Audio Internal Microphone",
                    kind: "source",
                    cardId: "card/42/42",
                    ports: [
                        {name: "analog-input-internal-mic", title: "Internal Microphone", available: true},
                        {name: "analog-input-headset-mic", title: "Headset Microphone", available: false}
                    ],
                    activePort: "analog-input-internal-mic",
                    volumePercent: 60,
                    muted: false,
                    balance: 0,
                    channels: [
                        {name: "front-left", percent: 60},
                        {name: "front-right", percent: 60}
                    ],
                    isMonitor: false,
                    isDefault: true
                },
                {
                    id: "source/202/202",
                    index: 202,
                    serial: "202",
                    name: "alsa_output.pci-0000_00_1f.3.analog-stereo.monitor",
                    title: "Monitor of Built-in Audio Analog Stereo",
                    kind: "source",
                    cardId: "card/42/42",
                    ports: [],
                    activePort: "",
                    volumePercent: 100,
                    muted: false,
                    balance: 0,
                    channels: [
                        {name: "front-left", percent: 100},
                        {name: "front-right", percent: 100}
                    ],
                    isMonitor: true,
                    isDefault: false
                }
            ],
            streams: [
                {
                    id: "stream/301/301",
                    index: 301,
                    serial: "301",
                    title: "Firefox",
                    detail: "Lo-fi study beats",
                    sinkId: "sink/101/101",
                    volumePercent: 85,
                    muted: false
                }
            ],
            recordingStreams: [
                {
                    id: "recStream/401/401",
                    index: 401,
                    serial: "401",
                    title: "OBS Studio",
                    detail: "Audio Input Capture",
                    sourceId: "source/201/201",
                    volumePercent: 90,
                    muted: false
                }
            ],
            error: "",
            stale: false
        },
        networkProfiles: {
            available: true,
            systemEditorAvailable: true,
            devices: [
                {interface: "wlp1s0", kind: "wifi", state: "connected", ap: true},
                {interface: "enp2s0", kind: "ethernet", state: "disconnected", ap: false}
            ],
            profiles: [
                {
                    uuid: "11111111-1111-4111-8111-111111111101",
                    name: "Home Wi-Fi",
                    kind: "wifi",
                    interface: "wlp1s0",
                    active: true,
                    device: "wlp1s0",
                    autoconnect: true,
                    priority: 10,
                    metered: "unknown",
                    wifi: {ssid: "Home Wi-Fi", band: "", hidden: false, mode: "infrastructure", security: "wpa-psk"},
                    ipv4: {method: "auto", addresses: ["192.168.1.42/24"], gateway: "192.168.1.1", dns: ["1.1.1.1", "9.9.9.9"], ignoreAutoDns: false, routes: []},
                    ipv6: {method: "auto", addresses: [], gateway: "", dns: [], ignoreAutoDns: false, routes: []}
                },
                {
                    uuid: "11111111-1111-4111-8111-111111111104",
                    name: "Office Ethernet",
                    kind: "ethernet",
                    interface: "enp2s0",
                    active: false,
                    device: "",
                    autoconnect: true,
                    priority: 20,
                    metered: "no",
                    wifi: {ssid: "", band: "", hidden: false, mode: "", security: ""},
                    ipv4: {method: "manual", addresses: ["10.20.0.15/24"], gateway: "10.20.0.1", dns: ["10.20.0.1"], ignoreAutoDns: true, routes: ["10.99.0.0/16 10.20.0.254 100"]},
                    ipv6: {method: "disabled", addresses: [], gateway: "", dns: [], ignoreAutoDns: false, routes: []}
                },
                {
                    uuid: "11111111-1111-4111-8111-111111111105",
                    name: "Fedora Hotspot",
                    kind: "hotspot",
                    interface: "wlp1s0",
                    active: false,
                    device: "",
                    autoconnect: false,
                    priority: 0,
                    metered: "yes",
                    wifi: {ssid: "Fedora-Hotspot", band: "bg", hidden: false, mode: "ap", security: "wpa-psk"},
                    ipv4: {method: "shared", addresses: [], gateway: "", dns: [], ignoreAutoDns: false, routes: []},
                    ipv6: {method: "shared", addresses: [], gateway: "", dns: [], ignoreAutoDns: false, routes: []}
                }
            ],
            error: ""
        },
        wifiSecret: {uuid: "", ssid: "", security: "", hidden: false, password: "", error: ""},
        bluetoothObex: {
            ready: true,
            receiving: false,
            transfer: null,
            incoming: {},
            lastCompleted: null,
            error: ""
        },
        vpn: {
            ready: true,
            activeCount: 1,
            activeNames: ["wg-work"],
            profiles: [
                {
                    uuid: "11111111-1111-4111-8111-111111111111",
                    name: "wg-work",
                    kind: "wireguard",
                    serviceType: "wireguard",
                    interface: "wg-work",
                    boundInterface: "wg-work",
                    autoconnect: true,
                    active: true,
                    state: "activated",
                    activePath: "/org/freedesktop/NetworkManager/ActiveConnection/10",
                    ipv4Method: "manual",
                    ipv4NeverDefault: true,
                    ipv4Routes: ["10.42.0.0/16"],
                    ipv4Dns: ["10.42.0.1"],
                    ipv4DnsSearch: ["~corp.internal"],
                    ipv4DnsPriority: 50,
                    ipv6Method: "disabled",
                    split: {mode: "split", cidrs: ["10.42.0.0/16"], domains: ["corp.internal"], blockIpv6: true},
                    ipv6Leak: false
                },
                {
                    uuid: "22222222-2222-4222-8222-222222222222",
                    name: "ovpn-lab",
                    kind: "vpn",
                    serviceType: "org.freedesktop.NetworkManager.openvpn",
                    interface: "tun0",
                    boundInterface: "",
                    autoconnect: false,
                    active: false,
                    state: "",
                    activePath: "",
                    ipv4Method: "auto",
                    ipv4NeverDefault: false,
                    ipv4Routes: [],
                    ipv4Dns: ["1.1.1.1"],
                    ipv4DnsSearch: ["~."],
                    ipv4DnsPriority: -50,
                    ipv6Method: "ignore",
                    split: {mode: "full", cidrs: [], domains: [], blockIpv6: false},
                    ipv6Leak: false
                }
            ],
            activeTunnels: [
                {
                    uuid: "11111111-1111-4111-8111-111111111111",
                    name: "wg-work",
                    kind: "wireguard",
                    interface: "wg-work",
                    ip4: ["10.42.10.2/24"],
                    dns: ["10.42.0.1"],
                    rxBytes: 18432000,
                    txBytes: 4296000,
                    ipv6Leak: false
                }
            ],
            plugins: ["wireguard", "openvpn", "openconnect"],
            tailscale: {
                installed: true,
                running: true,
                backendState: "Running",
                selfName: "fedora-workstation.tailnet.ts.net",
                selfIps: ["100.64.0.12"],
                magicDns: "tailnet.ts.net",
                exitNodeId: "",
                exitNodes: [
                    {id: "node-1", name: "exit-sgp.tailnet.ts.net", ips: ["100.64.0.2"], online: true, active: false},
                    {id: "node-2", name: "exit-nyc.tailnet.ts.net", ips: ["100.64.0.3"], online: true, active: false}
                ],
                allowLan: true,
                acceptRoutes: true,
                peerCount: 2
            },
            optionalProviders: {
                mullvad: {kind: "mullvad", installed: false, connected: false, state: "unavailable", detail: ""},
                openvpn3: {kind: "openvpn3", installed: false, connected: false, state: "unavailable", detail: ""}
            },
            helperInstalled: true,
            killSwitchActive: false,
            killSwitchMode: "off",
            appSplitActive: false,
            wgStats: null,
            error: ""
        }
    };
}

function clamp(v, lo, hi) { return Math.min(hi, Math.max(lo, Math.round(Number(v)))); }

function apply(snapshot, action, payload) {
    const req = payload || {};
    const next = JSON.parse(JSON.stringify(snapshot || initial()));
    const sys = next.system || (next.system = {});
    let ok = true;
    let message = "";

    if (action === "setting") {
        const prefs = next.preferences || (next.preferences = {});
        if (req.key === "glass" && req.token !== undefined) {
            prefs.glass = Object.assign({}, prefs.glass || {}, {[req.token]: req.value});
        } else if (req.key === "glass" && req.value && typeof req.value === "object") {
            prefs.glass = Object.assign({}, prefs.glass || {}, req.value);
        } else if (req.key) {
            prefs[req.key] = req.value;
        }
    } else if (action === "volume") {
        const cur = sys.audio.volume || 0;
        sys.audio.volume = clamp("delta" in req ? cur + Number(req.delta) : req.value, 0, 100);
        message = "Volume " + sys.audio.volume + "%";
    } else if (action === "mute") {
        sys.audio.muted = !sys.audio.muted;
        message = "Mute toggled";
    } else if (action === "micVolume") {
        sys.microphone.volume = clamp(req.value, 0, 100);
        message = "Microphone " + sys.microphone.volume + "%";
    } else if (action === "micMute") {
        sys.microphone.muted = !sys.microphone.muted;
        message = "Microphone mute toggled";
    } else if (action === "brightness") {
        sys.brightness.percent = clamp(req.value, 1, 100);
        message = "Brightness " + sys.brightness.percent + "%";
    } else if (action === "wifiToggle") {
        sys.network.enabled = !sys.network.enabled;
        if (!sys.network.enabled) sys.network.connected = false;
        message = sys.network.enabled ? "Wi-Fi enabled" : "Wi-Fi disabled";
    } else if (action === "powerProfile") {
        sys.powerProfile = req.value || "balanced";
        message = "Power profile: " + sys.powerProfile;
    } else if (action === "batterySaver") {
        next.batterySaver = Object.assign({}, next.batterySaver || {}, {active: !!req.enabled, busy: false, error: ""});
        message = next.batterySaver.active ? "Battery saver enabled" : "Battery saver disabled";
    } else if (action === "appearanceSave" || action === "appearanceApply" || action === "appearanceDelete") {
        message = "Demo mode: " + action;
    } else if (action === "palettePreset" || action === "paletteReset") {
        message = "Demo mode: " + action;
    } else if (action === "displayApply") {
        next.displays = Object.assign({}, next.displays || {}, {preview: {status: "pending"}});
        message = "Display changes previewed";
    } else if (action === "displayConfirm" || action === "displayRevert") {
        next.displays = Object.assign({}, next.displays || {}, {preview: {}});
        message = action === "displayConfirm" ? "Display settings confirmed" : "Display settings reverted";
    } else if (action === "monitor") {
        if (next.monitor) next.monitor.sampledAt = Date.now() / 1000;
    } else if (action === "calculate") {
        const expr = String(req.query !== undefined ? req.query : (req.expression || "")).trim();
        let answer = "";
        try {
            if (/^[0-9+\-*/().\s]+$/.test(expr) && expr.length > 0) answer = String(Function("\"use strict\";return (" + expr + ")")());
            else { ok = false; message = "Invalid expression"; }
        } catch (_) { ok = false; message = "Invalid expression"; }
        next.calculator = {expression: expr, result: answer, error: ok ? "" : message};
    } else if (["openSettings", "lock", "logout", "suspend", "reboot", "poweroff", "launch"].includes(action)) {
        message = "Demo mode: " + action;
    } else if (action === "refresh" || action === "controlsRefresh" || action === "vpnRefresh") {
        message = "";
    } else if (action === "vpnConnect" || action === "vpnDisconnect" || action === "vpnDisconnectAll") {
        const vpn = next.vpn || (next.vpn = initial().vpn);
        const targetUuid = String(req.uuid || "");
        const allowMulti = !!req.allowMultiple;
        if (action === "vpnDisconnectAll") {
            for (const p of vpn.profiles) { p.active = false; p.state = ""; }
            vpn.activeTunnels = [];
            message = "All VPN tunnels disconnected";
        } else if (action === "vpnConnect") {
            for (const p of vpn.profiles) {
                if (p.uuid === targetUuid) { p.active = true; p.state = "activated"; }
                else if (!allowMulti) { p.active = false; p.state = ""; }
            }
            vpn.activeTunnels = vpn.profiles.filter(p => p.active).map(p => ({
                uuid: p.uuid, name: p.name, kind: p.kind, interface: p.interface || "wg0",
                ip4: ["10.42.10.2/24"], dns: p.ipv4Dns || ["10.42.0.1"], rxBytes: 1024, txBytes: 512, ipv6Leak: false
            }));
            message = "VPN connected";
        } else {
            for (const p of vpn.profiles) {
                if (p.uuid === targetUuid || p.activePath === req.target) { p.active = false; p.state = ""; }
            }
            vpn.activeTunnels = vpn.profiles.filter(p => p.active).map(p => ({
                uuid: p.uuid, name: p.name, kind: p.kind, interface: p.interface || "wg0",
                ip4: ["10.42.10.2/24"], dns: p.ipv4Dns || ["10.42.0.1"], rxBytes: 1024, txBytes: 512, ipv6Leak: false
            }));
            message = "VPN disconnected";
        }
        vpn.activeCount = vpn.activeTunnels.length;
        vpn.activeNames = vpn.activeTunnels.map(t => t.name);
    } else if (action === "vpnImport") {
        message = "Demo mode: VPN profile imported";
    } else if (action === "vpnDelete") {
        const vpn = next.vpn || (next.vpn = initial().vpn);
        vpn.profiles = vpn.profiles.filter(p => p.uuid !== req.uuid);
        vpn.activeTunnels = vpn.activeTunnels.filter(t => t.uuid !== req.uuid);
        vpn.activeCount = vpn.activeTunnels.length;
        vpn.activeNames = vpn.activeTunnels.map(t => t.name);
        message = "VPN profile removed";
    } else if (action === "vpnSetAutoconnect") {
        const vpn = next.vpn || (next.vpn = initial().vpn);
        for (const p of vpn.profiles) if (p.uuid === req.uuid) p.autoconnect = !!req.enabled;
        message = "Autoconnect updated";
    } else if (action === "vpnApplySplit") {
        const vpn = next.vpn || (next.vpn = initial().vpn);
        for (const p of vpn.profiles) {
            if (p.uuid === req.uuid) {
                p.split = {
                    mode: req.mode === "split" ? "split" : "full",
                    cidrs: Array.isArray(req.cidrs) ? req.cidrs.slice() : [],
                    domains: Array.isArray(req.domains) ? req.domains.slice() : [],
                    blockIpv6: !!req.blockIpv6
                };
            }
        }
        message = "Split tunneling updated";
    } else if (action === "vpnTailscaleToggle") {
        const vpn = next.vpn || (next.vpn = initial().vpn);
        vpn.tailscale.running = req.up !== undefined ? !!req.up : !vpn.tailscale.running;
        vpn.tailscale.backendState = vpn.tailscale.running ? "Running" : "Stopped";
        message = vpn.tailscale.running ? "Tailscale connected" : "Tailscale disconnected";
    } else if (action === "vpnTailscaleExitNode" || action === "vpnTailscaleOptions") {
        const vpn = next.vpn || (next.vpn = initial().vpn);
        if (req.nodeId !== undefined) vpn.tailscale.exitNodeId = String(req.nodeId || "");
        if (req.allowLan !== undefined) vpn.tailscale.allowLan = !!req.allowLan;
        if (req.acceptRoutes !== undefined) vpn.tailscale.acceptRoutes = !!req.acceptRoutes;
        for (const node of vpn.tailscale.exitNodes) node.active = node.id === vpn.tailscale.exitNodeId;
        message = "Tailscale options updated";
    } else if (action === "vpnKillSwitch") {
        const vpn = next.vpn || (next.vpn = initial().vpn);
        const mode = req.mode || (req.enabled ? "allow-lan" : "off");
        vpn.killSwitchMode = mode;
        vpn.killSwitchActive = mode !== "off";
        message = vpn.killSwitchActive ? "Kill switch enabled (" + mode + ")" : "Kill switch disabled";
    } else if (action === "vpnAppSplitApply" || action === "vpnAppSplitClear") {
        const vpn = next.vpn || (next.vpn = initial().vpn);
        vpn.appSplitActive = action === "vpnAppSplitApply" && req.mode !== "off";
        message = vpn.appSplitActive ? "App split rules applied" : "App split rules cleared";
    } else if (action === "vpnWgStats") {
        const vpn = next.vpn || (next.vpn = initial().vpn);
        vpn.wgStats = {interface: req.iface || "wg-work", listenPort: 51820, peers: []};
        message = "WireGuard stats refreshed";
    } else if (action === "networkProfilesInspect") {
        if (!next.networkProfiles) next.networkProfiles = initial().networkProfiles;
        message = "";
    } else if (action === "networkWifiSecret") {
        const store = next.networkProfiles || (next.networkProfiles = initial().networkProfiles);
        const prof = (store.profiles || []).find(p => p.uuid === req.uuid);
        if (!prof) {
            ok = false;
            message = "Profile not found";
        } else {
            next.wifiSecret = {
                uuid: prof.uuid,
                ssid: (prof.wifi && prof.wifi.ssid) || prof.name,
                security: (prof.wifi && prof.wifi.security) || "wpa-psk",
                hidden: !!(prof.wifi && prof.wifi.hidden),
                password: "demo-wifi-password",
                error: ""
            };
            message = "";
        }
    } else if (action === "networkWifiSecretClear") {
        next.wifiSecret = {uuid: "", ssid: "", security: "", hidden: false, password: "", error: ""};
        message = "";
    } else if (action === "networkProfileSave") {
        const store = next.networkProfiles || (next.networkProfiles = initial().networkProfiles);
        const prof = (store.profiles || []).find(p => p.uuid === req.uuid);
        if (!prof) {
            ok = false;
            message = "Profile not found";
        } else {
            if (req.name) prof.name = String(req.name);
            if (req.autoconnect !== undefined) prof.autoconnect = !!req.autoconnect;
            if (req.priority !== undefined) prof.priority = Number(req.priority) || 0;
            if (req.metered !== undefined) prof.metered = String(req.metered);
            if (req.resetAuto) {
                prof.ipv4 = {method: "auto", addresses: [], gateway: "", dns: [], ignoreAutoDns: false, routes: []};
                prof.ipv6 = {method: "auto", addresses: [], gateway: "", dns: [], ignoreAutoDns: false, routes: []};
            } else {
                if (req.ipv4) prof.ipv4 = Object.assign({}, prof.ipv4 || {}, req.ipv4);
                if (req.ipv6) prof.ipv6 = Object.assign({}, prof.ipv6 || {}, req.ipv6);
            }
            message = req.reactivate ? "Profile saved and reconnected" : "Profile saved";
        }
    } else if (action === "networkProfileDelete") {
        const store = next.networkProfiles || (next.networkProfiles = initial().networkProfiles);
        store.profiles = (store.profiles || []).filter(p => p.uuid !== req.uuid);
        if (next.wifiSecret && next.wifiSecret.uuid === req.uuid)
            next.wifiSecret = {uuid: "", ssid: "", security: "", hidden: false, password: "", error: ""};
        message = "Profile deleted";
    } else if (action === "networkJoinHidden") {
        const store = next.networkProfiles || (next.networkProfiles = initial().networkProfiles);
        const ssid = String(req.ssid || "").trim();
        if (!ssid) {
            ok = false;
            message = "SSID is required";
        } else {
            const newUuid = "11111111-1111-4111-8111-" + String(Date.now()).slice(-12).padStart(12, "0");
            store.profiles.push({
                uuid: newUuid,
                name: ssid,
                kind: "wifi",
                interface: String(req.ifname || "wlp1s0"),
                active: true,
                device: String(req.ifname || "wlp1s0"),
                autoconnect: true,
                priority: 0,
                metered: "unknown",
                wifi: {ssid: ssid, band: "", hidden: true, mode: "infrastructure", security: String(req.security || "wpa-psk")},
                ipv4: {method: "auto", addresses: [], gateway: "", dns: [], ignoreAutoDns: false, routes: []},
                ipv6: {method: "auto", addresses: [], gateway: "", dns: [], ignoreAutoDns: false, routes: []}
            });
            message = "Connected to hidden network " + ssid;
            return {snapshot: next, result: {action: action, ok: true, message: message, pending: false, uuid: newUuid}};
        }
    } else if (action === "networkHotspotSave") {
        const store = next.networkProfiles || (next.networkProfiles = initial().networkProfiles);
        const existing = req.uuid ? (store.profiles || []).find(p => p.uuid === req.uuid) : null;
        if (existing) {
            existing.name = String(req.name || existing.name);
            existing.wifi = Object.assign({}, existing.wifi || {}, {
                ssid: String(req.ssid || existing.name),
                band: String(req.band || ""),
                mode: "ap",
                security: String(req.security || "wpa-psk")
            });
            message = "Hotspot updated";
            return {snapshot: next, result: {action: action, ok: true, message: message, pending: false, uuid: existing.uuid}};
        }
        const newUuid = "11111111-1111-4111-8111-" + String(Date.now()).slice(-12).padStart(12, "0");
        store.profiles.push({
            uuid: newUuid,
            name: String(req.name || req.ssid || "Hotspot"),
            kind: "hotspot",
            interface: "wlp1s0",
            active: false,
            device: "",
            autoconnect: false,
            priority: 0,
            metered: "yes",
            wifi: {ssid: String(req.ssid || "Hotspot"), band: String(req.band || ""), hidden: false, mode: "ap", security: String(req.security || "wpa-psk")},
            ipv4: {method: "shared", addresses: [], gateway: "", dns: [], ignoreAutoDns: false, routes: []},
            ipv6: {method: "shared", addresses: [], gateway: "", dns: [], ignoreAutoDns: false, routes: []}
        });
        message = "Hotspot saved";
        return {snapshot: next, result: {action: action, ok: true, message: message, pending: false, uuid: newUuid}};
    } else if (action === "networkProfileConnect" || action === "networkProfileDisconnect") {
        const store = next.networkProfiles || (next.networkProfiles = initial().networkProfiles);
        const prof = (store.profiles || []).find(p => p.uuid === req.uuid);
        if (prof) {
            prof.active = action === "networkProfileConnect";
            prof.device = prof.active ? (prof.interface || "wlp1s0") : "";
            message = prof.active ? "Connection activated" : "Connection disconnected";
        }
    } else if (action === "bluetoothToggle") {
        const bt = sys.bluetooth || (sys.bluetooth = initial().system.bluetooth);
        bt.enabled = !bt.enabled;
        const selectedPath = bt.adapter || (bt.adapters && bt.adapters[0] ? bt.adapters[0].path : "");
        for (const a of bt.adapters || []) {
            if (a.path === selectedPath) {
                a.enabled = bt.enabled;
                a.powered = bt.enabled;
                if (!bt.enabled) { a.discoverable = false; a.discovering = false; }
            }
        }
        if (!bt.enabled) {
            for (const d of bt.devices || []) d.connected = false;
        }
        message = bt.enabled ? "Bluetooth turned on" : "Bluetooth turned off";
    } else if (action === "bluetoothDevice") {
        const bt = sys.bluetooth || (sys.bluetooth = initial().system.bluetooth);
        const dev = (bt.devices || []).find(d => d.path === req.path);
        if (!dev) {
            ok = false;
            message = "Unknown Bluetooth device";
        } else {
            dev.connected = req.connected === true;
            message = dev.connected ? "Bluetooth device connected" : "Bluetooth device disconnected";
        }
    } else if (action === "bluetoothForget") {
        const bt = sys.bluetooth || (sys.bluetooth = initial().system.bluetooth);
        bt.devices = (bt.devices || []).filter(d => d.path !== req.path);
        message = "Bluetooth device removed";
    } else if (action === "bluetoothAdapterAlias") {
        const bt = sys.bluetooth || (sys.bluetooth = initial().system.bluetooth);
        const targetPath = req.adapter || bt.adapter || (bt.adapters && bt.adapters[0] ? bt.adapters[0].path : "");
        const adapter = (bt.adapters || []).find(a => a.path === targetPath);
        const alias = String(req.alias !== undefined ? req.alias : "").trim();
        if (!adapter || !alias) {
            ok = false;
            message = "Enter a valid adapter name";
        } else {
            adapter.alias = alias;
            message = "Adapter name updated";
        }
    } else if (action === "bluetoothDiscoverable") {
        const bt = sys.bluetooth || (sys.bluetooth = initial().system.bluetooth);
        const targetPath = req.adapter || bt.adapter || (bt.adapters && bt.adapters[0] ? bt.adapters[0].path : "");
        const adapter = (bt.adapters || []).find(a => a.path === targetPath);
        if (!adapter) {
            ok = false;
            message = "Bluetooth adapter not found";
        } else {
            adapter.discoverable = !!req.enabled;
            if (req.timeout !== undefined && Number.isFinite(Number(req.timeout)))
                adapter.discoverableTimeout = Math.max(0, Math.round(Number(req.timeout)));
            message = adapter.discoverable ? "Adapter is now discoverable" : "Discoverability turned off";
        }
    } else if (action === "bluetoothObexReceive") {
        const obex = next.bluetoothObex || (next.bluetoothObex = initial().bluetoothObex);
        obex.receiving = !!req.enabled;
        obex.error = "";
        message = obex.receiving ? "Listening for incoming Bluetooth files" : "Stopped receiving Bluetooth files";
    } else if (action === "bluetoothObexSend") {
        const obex = next.bluetoothObex || (next.bluetoothObex = initial().bluetoothObex);
        const filePath = String(req.path || "").trim();
        const address = String(req.address || "").trim();
        if (!address || !filePath.startsWith("/")) {
            ok = false;
            message = "Select a paired device and file to send";
        } else {
            const parts = filePath.split("/");
            const filename = parts[parts.length - 1] || filePath;
            obex.transfer = null;
            obex.error = "";
            obex.lastCompleted = {direction: "send", filename: filename, savedPath: "", status: "complete"};
            message = "Sent " + filename;
        }
    } else if (action === "bluetoothObexRespond") {
        const obex = next.bluetoothObex || (next.bluetoothObex = initial().bluetoothObex);
        const inc = obex.incoming || {};
        obex.incoming = {};
        if (req.accept) {
            const filename = inc.filename || "received-file";
            obex.lastCompleted = {direction: "receive", filename: filename, savedPath: "~/Downloads/" + filename, status: "complete"};
            message = "Accepted incoming file";
        } else {
            message = "Declined incoming file";
        }
    } else if (action === "bluetoothObexCancel") {
        const obex = next.bluetoothObex || (next.bluetoothObex = initial().bluetoothObex);
        obex.transfer = null;
        obex.incoming = {};
        message = "Transfer canceled";
    } else if (action === "audioDevicesRefresh") {
        if (!next.audioDevices) next.audioDevices = initial().audioDevices;
        message = "";
    } else if (action === "audioDefault") {
        const audio = next.audioDevices || (next.audioDevices = initial().audioDevices);
        const deviceId = String(req.deviceId || "");
        let found = false;
        for (const list of [audio.sinks || [], audio.sources || []]) {
            if (list.some(d => d && d.id === deviceId)) {
                for (const d of list) if (d) d.isDefault = d.id === deviceId;
                found = true;
                break;
            }
        }
        if (!found) { ok = false; message = "Audio device not found"; }
        else message = "Default audio device updated";
    } else if (action === "audioVolume") {
        const audio = next.audioDevices || (next.audioDevices = initial().audioDevices);
        const deviceId = String(req.deviceId || "");
        const dev = (audio.sinks || []).find(d => d && d.id === deviceId)
            || (audio.sources || []).find(d => d && d.id === deviceId);
        if (!dev) {
            ok = false;
            message = "Audio device not found";
        } else {
            const vol = clamp(req.volumePercent !== undefined ? req.volumePercent : dev.volumePercent, 0, 150);
            const rawBal = req.balance !== undefined ? Number(req.balance) : (dev.balance || 0);
            const bal = Number.isFinite(rawBal) ? Math.max(-1, Math.min(1, rawBal)) : 0;
            dev.volumePercent = vol;
            dev.balance = bal;
            if (Array.isArray(dev.channels) && dev.channels.length >= 2) {
                const leftPct = bal > 0 ? Math.round(vol * (1 - bal)) : vol;
                const rightPct = bal < 0 ? Math.round(vol * (1 + bal)) : vol;
                dev.channels[0].percent = leftPct;
                dev.channels[1].percent = rightPct;
            }
            message = "";
        }
    } else if (action === "audioMute") {
        const audio = next.audioDevices || (next.audioDevices = initial().audioDevices);
        const deviceId = String(req.deviceId || "");
        const dev = (audio.sinks || []).find(d => d && d.id === deviceId)
            || (audio.sources || []).find(d => d && d.id === deviceId);
        if (!dev) {
            ok = false;
            message = "Audio device not found";
        } else {
            dev.muted = req.muted !== undefined ? !!req.muted : !dev.muted;
            message = "";
        }
    } else if (action === "audioPort") {
        const audio = next.audioDevices || (next.audioDevices = initial().audioDevices);
        const deviceId = String(req.deviceId || "");
        const dev = (audio.sinks || []).find(d => d && d.id === deviceId)
            || (audio.sources || []).find(d => d && d.id === deviceId);
        if (!dev) {
            ok = false;
            message = "Audio device not found";
        } else {
            dev.activePort = String(req.port || "");
            message = "Audio port updated";
        }
    } else if (action === "audioProfile") {
        const audio = next.audioDevices || (next.audioDevices = initial().audioDevices);
        const card = (audio.cards || []).find(c => c && c.id === String(req.cardId || ""));
        if (!card) {
            ok = false;
            message = "Audio card not found";
        } else {
            card.activeProfile = String(req.profile || "");
            message = "Audio profile updated";
        }
    } else if (action === "audioRoute") {
        const audio = next.audioDevices || (next.audioDevices = initial().audioDevices);
        const stream = (audio.streams || []).find(s => s && s.id === String(req.streamId || ""));
        if (!stream) {
            ok = false;
            message = "Playback stream not found";
        } else {
            stream.sinkId = String(req.sinkId || "");
            message = "Playback output updated";
        }
    } else if (action === "audioRecordRoute") {
        const audio = next.audioDevices || (next.audioDevices = initial().audioDevices);
        const stream = (audio.recordingStreams || []).find(s => s && s.id === String(req.streamId || ""));
        if (!stream) {
            ok = false;
            message = "Recording stream not found";
        } else {
            stream.sourceId = String(req.sourceId || "");
            message = "Recording input updated";
        }
    } else if (action === "audioStreamVolume") {
        const audio = next.audioDevices || (next.audioDevices = initial().audioDevices);
        const streamId = String(req.streamId || "");
        const stream = (audio.streams || []).find(s => s && s.id === streamId)
            || (audio.recordingStreams || []).find(s => s && s.id === streamId);
        if (!stream) {
            ok = false;
            message = "Audio stream not found";
        } else {
            stream.volumePercent = clamp(req.volumePercent !== undefined ? req.volumePercent : stream.volumePercent, 0, 150);
            message = "";
        }
    } else if (action === "audioStreamMute") {
        const audio = next.audioDevices || (next.audioDevices = initial().audioDevices);
        const streamId = String(req.streamId || "");
        const stream = (audio.streams || []).find(s => s && s.id === streamId)
            || (audio.recordingStreams || []).find(s => s && s.id === streamId);
        if (!stream) {
            ok = false;
            message = "Audio stream not found";
        } else {
            stream.muted = req.muted !== undefined ? !!req.muted : !stream.muted;
            message = "";
        }
    } else if (action === "audioLatencyOffset") {
        const audio = next.audioDevices || (next.audioDevices = initial().audioDevices);
        const card = (audio.cards || []).find(c => c && c.id === String(req.cardId || ""));
        const port = card ? (card.ports || []).find(p => p && p.name === String(req.port || "")) : null;
        if (!port) {
            ok = false;
            message = "Audio port not found";
        } else {
            port.latencyOffset = clamp(req.offsetUs, -500000, 500000);
            message = "";
        }
    } else if (action === "copyText") {
        message = "Copied";
    }

    return {
        snapshot: next,
        result: {action: action, ok: ok, message: message, pending: false}
    };
}
