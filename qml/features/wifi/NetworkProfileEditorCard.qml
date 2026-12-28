pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "../../components"
import "../../services"
import "../../settings"
import "../../theme"

SettingsCard {
    id: root
    required property var profile
    required property bool busy
    signal editHotspotRequested(var profile)
    signal closeRequested()

    readonly property var meteredValues: ["unknown", "yes", "no"]
    readonly property var meteredLabels: [qsTr("Auto (Unknown)"), qsTr("Metered"), qsTr("Unmetered")]
    readonly property var ipv4MethodValues: ["auto", "manual", "link-local", "shared", "disabled"]
    readonly property var ipv4MethodLabels: [qsTr("Automatic (DHCP)"), qsTr("Manual"), qsTr("Link-Local"), qsTr("Shared"), qsTr("Disabled")]
    readonly property var ipv6MethodValues: ["auto", "manual", "link-local", "disabled", "ignore"]
    readonly property var ipv6MethodLabels: [qsTr("Automatic"), qsTr("Manual"), qsTr("Link-Local"), qsTr("Disabled"), qsTr("Ignore")]

    property bool autoconnectVal: true
    property int meteredIndex: 0
    property int ipv4MethodIndex: 0
    property bool ipv4IgnoreAutoDnsVal: false
    property int ipv6MethodIndex: 0
    property bool ipv6IgnoreAutoDnsVal: false
    property string validationError: ""

    readonly property string ipv4Method: ipv4MethodValues[ipv4MethodIndex] || "auto"
    readonly property string ipv6Method: ipv6MethodValues[ipv6MethodIndex] || "auto"
    readonly property bool showIpv4Details: ipv4Method === "manual" || ipv4Method === "auto"
    readonly property bool showIpv6Details: ipv6Method === "manual" || ipv6Method === "auto"

    title: profile ? qsTr("Edit profile: %1").arg(profile.name || profile.uuid) : qsTr("Edit profile")
    description: qsTr("Modify general settings, IPv4, IPv6, DNS servers, and static routes.")

    function joinList(items) {
        return Array.isArray(items) ? items.join(", ") : "";
    }

    function splitList(raw) {
        return String(raw || "")
            .split(/[,\n]+/)
            .map(s => s.trim())
            .filter(s => s.length > 0);
    }

    function indexFor(values, raw, fallback) {
        const idx = values.indexOf(String(raw || ""));
        return idx >= 0 ? idx : fallback;
    }

    function loadProfile() {
        validationError = "";
        if (!profile) return;
        nameField.text = String(profile.name || "");
        autoconnectVal = profile.autoconnect === true;
        priorityField.text = String(profile.priority !== undefined ? profile.priority : 0);
        meteredIndex = indexFor(meteredValues, profile.metered, 0);

        const v4 = profile.ipv4 || {};
        ipv4MethodIndex = indexFor(ipv4MethodValues, v4.method, 0);
        ipv4AddrField.text = joinList(v4.addresses);
        ipv4GwField.text = String(v4.gateway || "");
        ipv4DnsField.text = joinList(v4.dns);
        ipv4IgnoreAutoDnsVal = v4.ignoreAutoDns === true;
        ipv4RoutesField.text = joinList(v4.routes);

        const v6 = profile.ipv6 || {};
        ipv6MethodIndex = indexFor(ipv6MethodValues, v6.method, 0);
        ipv6AddrField.text = joinList(v6.addresses);
        ipv6GwField.text = String(v6.gateway || "");
        ipv6DnsField.text = joinList(v6.dns);
        ipv6IgnoreAutoDnsVal = v6.ignoreAutoDns === true;
        ipv6RoutesField.text = joinList(v6.routes);
    }

    function submit(reactivate) {
        if (!profile) return;
        validationError = "";
        const name = nameField.text.trim();
        if (!name) {
            validationError = qsTr("Profile name cannot be empty.");
            return;
        }
        const prioRaw = priorityField.text.trim();
        if (!/^-?[0-9]+$/.test(prioRaw)) {
            validationError = qsTr("Priority must be an integer between -999 and 999.");
            return;
        }
        const prio = parseInt(prioRaw, 10);
        if (prio < -999 || prio > 999) {
            validationError = qsTr("Priority must be between -999 and 999.");
            return;
        }
        const v4Addrs = splitList(ipv4AddrField.text);
        if (ipv4Method === "manual" && v4Addrs.length === 0) {
            validationError = qsTr("Manual IPv4 requires at least one CIDR address (for example 192.168.1.10/24).");
            return;
        }
        const v6Addrs = splitList(ipv6AddrField.text);
        if (ipv6Method === "manual" && v6Addrs.length === 0) {
            validationError = qsTr("Manual IPv6 requires at least one CIDR address.");
            return;
        }
        ShellState.run("networkProfileSave", {
            uuid: profile.uuid,
            name: name,
            autoconnect: autoconnectVal,
            priority: prio,
            metered: meteredValues[meteredIndex] || "unknown",
            ipv4: {
                method: ipv4Method,
                addresses: showIpv4Details ? v4Addrs : [],
                gateway: showIpv4Details ? ipv4GwField.text.trim() : "",
                dns: showIpv4Details ? splitList(ipv4DnsField.text) : [],
                ignoreAutoDns: showIpv4Details ? ipv4IgnoreAutoDnsVal : false,
                routes: showIpv4Details ? splitList(ipv4RoutesField.text) : []
            },
            ipv6: {
                method: ipv6Method,
                addresses: showIpv6Details ? v6Addrs : [],
                gateway: showIpv6Details ? ipv6GwField.text.trim() : "",
                dns: showIpv6Details ? splitList(ipv6DnsField.text) : [],
                ignoreAutoDns: showIpv6Details ? ipv6IgnoreAutoDnsVal : false,
                routes: showIpv6Details ? splitList(ipv6RoutesField.text) : []
            },
            resetAuto: false,
            reactivate: reactivate === true
        });
    }

    onProfileChanged: loadProfile()
    Component.onCompleted: loadProfile()

    LabelText {
        text: qsTr("General")
        font.pixelSize: Theme.subheadingSize
        font.weight: Theme.emphasisWeight
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 12

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            LabelText { text: qsTr("Profile name"); font.pixelSize: Theme.labelSize; color: Theme.muted }
            ExpressiveField {
                id: nameField
                Layout.fillWidth: true
                enabled: !root.busy
                placeholderText: qsTr("Connection name")
                Accessible.name: qsTr("Profile name")
            }
        }

        ColumnLayout {
            Layout.preferredWidth: 140
            spacing: 4
            LabelText { text: qsTr("Priority (-999..999)"); font.pixelSize: Theme.labelSize; color: Theme.muted }
            ExpressiveField {
                id: priorityField
                Layout.fillWidth: true
                enabled: !root.busy
                placeholderText: "0"
                Accessible.name: qsTr("Autoconnect priority")
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 16

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            LabelText { text: qsTr("Auto-connect"); font.weight: Theme.subtleEmphasisWeight }
            LabelText { text: qsTr("Connect automatically when this network is available."); color: Theme.muted; font.pixelSize: Theme.smallSize; wrapMode: Text.Wrap; Layout.fillWidth: true }
        }

        ExpressiveSwitch {
            checked: root.autoconnectVal
            enabled: !root.busy
            Accessible.name: qsTr("Auto-connect")
            onToggled: root.autoconnectVal = checked
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 12

        LabelText { text: qsTr("Metered connection"); font.weight: Theme.subtleEmphasisWeight; Layout.fillWidth: true }
        LiquidComboBox {
            Layout.preferredWidth: 220
            enabled: !root.busy
            model: root.meteredLabels
            boundIndex: root.meteredIndex
            Accessible.name: qsTr("Metered connection")
            onActivated: idx => root.meteredIndex = idx
        }
    }

    Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border; opacity: 0.4 }

    RowLayout {
        Layout.fillWidth: true
        spacing: 12

        LabelText { text: qsTr("IPv4"); font.pixelSize: Theme.subheadingSize; font.weight: Theme.emphasisWeight; Layout.fillWidth: true }
        LiquidComboBox {
            Layout.preferredWidth: 220
            enabled: !root.busy
            model: root.ipv4MethodLabels
            boundIndex: root.ipv4MethodIndex
            Accessible.name: qsTr("IPv4 method")
            onActivated: idx => root.ipv4MethodIndex = idx
        }
    }

    ColumnLayout {
        visible: root.showIpv4Details
        Layout.fillWidth: true
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                LabelText { text: qsTr("Addresses (comma-separated CIDRs)"); font.pixelSize: Theme.labelSize; color: Theme.muted }
                ExpressiveField {
                    id: ipv4AddrField
                    Layout.fillWidth: true
                    enabled: !root.busy
                    placeholderText: "192.168.1.50/24"
                    Accessible.name: qsTr("IPv4 addresses")
                }
            }

            ColumnLayout {
                Layout.preferredWidth: 200
                spacing: 4
                LabelText { text: qsTr("Gateway"); font.pixelSize: Theme.labelSize; color: Theme.muted }
                ExpressiveField {
                    id: ipv4GwField
                    Layout.fillWidth: true
                    enabled: !root.busy
                    placeholderText: "192.168.1.1"
                    Accessible.name: qsTr("IPv4 gateway")
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            LabelText { text: qsTr("DNS servers (comma-separated)"); font.pixelSize: Theme.labelSize; color: Theme.muted }
            ExpressiveField {
                id: ipv4DnsField
                Layout.fillWidth: true
                enabled: !root.busy
                placeholderText: "1.1.1.1, 9.9.9.9"
                Accessible.name: qsTr("IPv4 DNS servers")
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            LabelText { text: qsTr("Ignore automatic IPv4 DNS"); color: Theme.muted; font.pixelSize: Theme.smallSize; Layout.fillWidth: true }
            ExpressiveSwitch {
                checked: root.ipv4IgnoreAutoDnsVal
                enabled: !root.busy
                Accessible.name: qsTr("Ignore automatic IPv4 DNS")
                onToggled: root.ipv4IgnoreAutoDnsVal = checked
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            LabelText { text: qsTr("Static routes (<cidr> <gateway> [metric], comma-separated)"); font.pixelSize: Theme.labelSize; color: Theme.muted }
            ExpressiveField {
                id: ipv4RoutesField
                Layout.fillWidth: true
                enabled: !root.busy
                placeholderText: "10.0.0.0/8 192.168.1.1 100"
                Accessible.name: qsTr("IPv4 static routes")
            }
        }
    }

    Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border; opacity: 0.4 }

    RowLayout {
        Layout.fillWidth: true
        spacing: 12

        LabelText { text: qsTr("IPv6"); font.pixelSize: Theme.subheadingSize; font.weight: Theme.emphasisWeight; Layout.fillWidth: true }
        LiquidComboBox {
            Layout.preferredWidth: 220
            enabled: !root.busy
            model: root.ipv6MethodLabels
            boundIndex: root.ipv6MethodIndex
            Accessible.name: qsTr("IPv6 method")
            onActivated: idx => root.ipv6MethodIndex = idx
        }
    }

    ColumnLayout {
        visible: root.showIpv6Details
        Layout.fillWidth: true
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                LabelText { text: qsTr("Addresses (comma-separated CIDRs)"); font.pixelSize: Theme.labelSize; color: Theme.muted }
                ExpressiveField {
                    id: ipv6AddrField
                    Layout.fillWidth: true
                    enabled: !root.busy
                    placeholderText: "fd00::10/64"
                    Accessible.name: qsTr("IPv6 addresses")
                }
            }

            ColumnLayout {
                Layout.preferredWidth: 200
                spacing: 4
                LabelText { text: qsTr("Gateway"); font.pixelSize: Theme.labelSize; color: Theme.muted }
                ExpressiveField {
                    id: ipv6GwField
                    Layout.fillWidth: true
                    enabled: !root.busy
                    placeholderText: "fd00::1"
                    Accessible.name: qsTr("IPv6 gateway")
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            LabelText { text: qsTr("DNS servers (comma-separated)"); font.pixelSize: Theme.labelSize; color: Theme.muted }
            ExpressiveField {
                id: ipv6DnsField
                Layout.fillWidth: true
                enabled: !root.busy
                placeholderText: "2606:4700:4700::1111"
                Accessible.name: qsTr("IPv6 DNS servers")
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            LabelText { text: qsTr("Ignore automatic IPv6 DNS"); color: Theme.muted; font.pixelSize: Theme.smallSize; Layout.fillWidth: true }
            ExpressiveSwitch {
                checked: root.ipv6IgnoreAutoDnsVal
                enabled: !root.busy
                Accessible.name: qsTr("Ignore automatic IPv6 DNS")
                onToggled: root.ipv6IgnoreAutoDnsVal = checked
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            LabelText { text: qsTr("Static routes (<cidr> <gateway> [metric], comma-separated)"); font.pixelSize: Theme.labelSize; color: Theme.muted }
            ExpressiveField {
                id: ipv6RoutesField
                Layout.fillWidth: true
                enabled: !root.busy
                placeholderText: "fd10::/48 fd00::1 100"
                Accessible.name: qsTr("IPv6 static routes")
            }
        }
    }

    LabelText {
        visible: root.validationError.length > 0
        text: root.validationError
        color: Theme.red
        font.pixelSize: Theme.smallSize
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }

    Flow {
        Layout.fillWidth: true
        spacing: 10

        LiquidButton {
            visible: !!root.profile && root.profile.kind === "hotspot"
            text: qsTr("Edit hotspot SSID/password…")
            enabled: !root.busy
            onClicked: root.editHotspotRequested(root.profile)
        }

        LiquidButton {
            text: qsTr("Reset to Automatic (DHCP)")
            enabled: !root.busy && !!root.profile
            onClicked: {
                root.validationError = "";
                ShellState.run("networkProfileSave", {
                    uuid: root.profile.uuid,
                    resetAuto: true,
                    reactivate: false
                });
            }
        }

        LiquidButton {
            text: qsTr("Save")
            enabled: !root.busy && !!root.profile
            onClicked: root.submit(false)
        }

        LiquidButton {
            text: qsTr("Save & Reconnect")
            selected: true
            enabled: !root.busy && !!root.profile
            onClicked: root.submit(true)
        }

        LiquidButton {
            flat: true
            text: qsTr("Close editor")
            onClicked: root.closeRequested()
        }
    }
}
