pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "../../components"
import "../../services"
import "../../settings"
import "../../theme"

SettingsCard {
    id: root
    required property var profiles
    required property string selectedUuid
    required property bool busy
    signal selectRequested(string uuid)

    property string filterQuery: ""
    property string confirmDeleteUuid: ""

    title: qsTr("Saved connections")
    description: qsTr("Select a profile to edit IP, DNS, static routes, priority, metered mode, or Wi-Fi sharing.")

    readonly property var groups: {
        const q = filterQuery.trim().toLowerCase();
        const buckets = {wifi: [], ethernet: [], hotspot: [], vpn: []};
        const list = Array.isArray(profiles) ? profiles : [];
        for (let i = 0; i < list.length; i++) {
            const p = list[i];
            if (!p || !p.uuid) continue;
            const hay = [
                p.name || "",
                p.kind || "",
                p.interface || "",
                p.device || "",
                (p.wifi && p.wifi.ssid) || ""
            ].join(" ").toLowerCase();
            if (q && hay.indexOf(q) < 0) continue;
            if (p.kind === "wifi") buckets.wifi.push(p);
            else if (p.kind === "ethernet") buckets.ethernet.push(p);
            else if (p.kind === "hotspot") buckets.hotspot.push(p);
            else buckets.vpn.push(p);
        }
        const out = [];
        if (buckets.wifi.length) out.push({id: "wifi", title: qsTr("Wi-Fi"), icon: "wifi", items: buckets.wifi});
        if (buckets.ethernet.length) out.push({id: "ethernet", title: qsTr("Ethernet"), icon: "resources", items: buckets.ethernet});
        if (buckets.hotspot.length) out.push({id: "hotspot", title: qsTr("Hotspot"), icon: "wifi", items: buckets.hotspot});
        if (buckets.vpn.length) out.push({id: "vpn", title: qsTr("VPN"), icon: "shield", items: buckets.vpn});
        return out;
    }

    function profileSubtitle(prof) {
        const parts = [];
        const dev = prof.device || prof.interface || "";
        if (dev) parts.push(dev);
        const ips = prof.ipv4 && Array.isArray(prof.ipv4.addresses) ? prof.ipv4.addresses : [];
        if (ips.length) parts.push(ips[0]);
        if (prof.wifi && prof.wifi.ssid && prof.wifi.ssid !== prof.name) parts.push("SSID " + prof.wifi.ssid);
        if (prof.ipv4 && prof.ipv4.method) parts.push("IPv4 " + prof.ipv4.method);
        if (prof.autoconnect) parts.push(qsTr("Auto-connect"));
        return parts.join(" · ");
    }

    ExpressiveField {
        Layout.fillWidth: true
        placeholderText: qsTr("Filter profiles by name, SSID, device, or type…")
        text: root.filterQuery
        onTextChanged: root.filterQuery = text
        Accessible.name: qsTr("Filter saved network profiles")
    }

    LabelText {
        visible: root.groups.length === 0
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.muted
        font.pixelSize: Theme.smallSize
        text: root.filterQuery.trim().length > 0
            ? qsTr("No profiles match “%1”.").arg(root.filterQuery.trim())
            : qsTr("No saved NetworkManager connections found.")
    }

    Repeater {
        model: root.groups
        delegate: ColumnLayout {
            id: groupBlock
            required property var modelData
            Layout.fillWidth: true
            spacing: 8

            LabelText {
                text: groupBlock.modelData.title
                font.pixelSize: Theme.subheadingSize
                font.weight: Theme.emphasisWeight
                color: Theme.muted
            }

            Repeater {
                model: groupBlock.modelData.items
                delegate: Rectangle {
                    id: rowCard
                    required property var modelData
                    readonly property bool isSelected: root.selectedUuid === modelData.uuid
                    readonly property bool isActive: modelData.active === true
                    readonly property bool confirmingDelete: root.confirmDeleteUuid === modelData.uuid

                    Layout.fillWidth: true
                    implicitHeight: rowLayout.implicitHeight + 20
                    radius: Theme.smallRadius
                    color: rowCard.isSelected
                        ? Theme.alpha(Theme.accent, 0.14)
                        : rowCard.isActive
                            ? Theme.alpha(Theme.green, 0.08)
                            : Theme.surfaceContainerHigh
                    border.width: 1
                    border.color: rowCard.isSelected
                        ? Theme.accent
                        : rowCard.isActive
                            ? Theme.alpha(Theme.green, 0.45)
                            : Theme.border

                    RowLayout {
                        id: rowLayout
                        anchors.fill: parent
                        anchors.margins: 10
                        spacing: 10

                        ShellIcon {
                            name: groupBlock.modelData.icon
                            Layout.preferredWidth: 18
                            Layout.preferredHeight: 18
                            color: rowCard.isActive ? Theme.green : rowCard.isSelected ? Theme.accent : Theme.muted
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8

                                LabelText {
                                    text: rowCard.modelData.name || rowCard.modelData.uuid
                                    font.weight: Theme.subtleEmphasisWeight
                                    Layout.fillWidth: true
                                    Layout.maximumWidth: implicitWidth
                                    elide: Text.ElideRight
                                }

                                Rectangle {
                                    visible: rowCard.isActive
                                    radius: 9
                                    color: Theme.alpha(Theme.green, 0.18)
                                    implicitWidth: activeLbl.implicitWidth + 12
                                    implicitHeight: 20

                                    LabelText {
                                        id: activeLbl
                                        anchors.centerIn: parent
                                        text: qsTr("Active")
                                        color: Theme.green
                                        font.pixelSize: Theme.microSize
                                        font.weight: Theme.emphasisWeight
                                    }
                                }

                                Item { Layout.fillWidth: true }
                            }

                            LabelText {
                                text: root.profileSubtitle(rowCard.modelData)
                                color: Theme.muted
                                font.pixelSize: Theme.labelSize
                                Layout.fillWidth: true
                                elide: Text.ElideRight
                            }
                        }

                        LiquidButton {
                            text: rowCard.isSelected ? qsTr("Editing") : qsTr("Edit")
                            selected: rowCard.isSelected
                            enabled: !root.busy
                            onClicked: {
                                root.confirmDeleteUuid = "";
                                root.selectRequested(rowCard.modelData.uuid);
                            }
                        }

                        LiquidButton {
                            text: rowCard.isActive ? qsTr("Disconnect") : qsTr("Connect")
                            selected: rowCard.isActive
                            selectionColor: Theme.green
                            enabled: !root.busy
                            onClicked: {
                                root.confirmDeleteUuid = "";
                                ShellState.run(
                                    rowCard.isActive ? "networkProfileDisconnect" : "networkProfileConnect",
                                    {uuid: rowCard.modelData.uuid}
                                );
                            }
                        }

                        LiquidButton {
                            text: rowCard.confirmingDelete ? qsTr("Confirm") : qsTr("Delete")
                            selected: rowCard.confirmingDelete
                            selectionColor: Theme.red
                            enabled: !root.busy
                            onClicked: {
                                if (rowCard.confirmingDelete) {
                                    root.confirmDeleteUuid = "";
                                    ShellState.run("networkProfileDelete", {uuid: rowCard.modelData.uuid});
                                } else {
                                    root.confirmDeleteUuid = rowCard.modelData.uuid;
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
