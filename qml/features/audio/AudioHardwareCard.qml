pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "../../components"
import "../../services"
import "../../settings"
import "../../theme"

SettingsCard {
    id: root
    required property var devices
    required property string serverId
    required property bool busy

    function toList(value) {
        if (!value) return [];
        if (Array.isArray(value)) return value;
        if (typeof value.length === "number") {
            const out = [];
            for (let i = 0; i < value.length; i++) out.push(value[i]);
            return out;
        }
        return [];
    }

    readonly property var cards: toList(devices.cards)

    title: qsTr("Hardware profiles & latency")
    description: qsTr("Switch sound card profiles and fine-tune per-port audio latency offset to sync wireless or external devices.")

    LabelText {
        visible: root.cards.length === 0
        text: qsTr("No audio hardware cards detected.")
        color: Theme.muted
        font.pixelSize: Theme.smallSize
        wrapMode: Text.Wrap
        Layout.fillWidth: true
    }

    Repeater {
        model: root.cards
        delegate: Rectangle {
            id: cardBox
            required property var modelData

            readonly property string cardId: String(modelData.id || "")
            readonly property var profiles: root.toList(modelData.profiles)
            readonly property string activeProfile: String(modelData.activeProfile || "")
            readonly property int activeProfileIndex: profiles.findIndex(p => p && p.name === activeProfile)
            readonly property var rawPorts: root.toList(modelData.ports)
            readonly property var visiblePorts: {
                const availablePorts = rawPorts.filter(p => p && p.available !== false);
                return availablePorts.length > 0 ? availablePorts : rawPorts;
            }

            Layout.fillWidth: true
            implicitHeight: cardCol.implicitHeight + 20
            radius: Theme.smallRadius
            color: Theme.surfaceContainerHigh
            border.width: 1
            border.color: Theme.border

            ColumnLayout {
                id: cardCol
                anchors.fill: parent
                anchors.margins: 10
                spacing: 10

                LabelText {
                    text: cardBox.modelData.title || cardBox.modelData.name || cardBox.cardId
                    font.weight: Theme.emphasisWeight
                    Layout.fillWidth: true
                    elide: Text.ElideRight
                }

                RowLayout {
                    visible: cardBox.profiles.length > 0
                    Layout.fillWidth: true
                    spacing: 8

                    LabelText {
                        text: qsTr("Profile")
                        color: Theme.muted
                        font.pixelSize: Theme.labelSize
                    }

                    LiquidComboBox {
                        Layout.fillWidth: true
                        model: cardBox.profiles.map(p => (p.title || p.name) + (p.available === false ? " · unavailable" : ""))
                        disabledIndices: cardBox.profiles.map((p, idx) => p.available === false ? idx : -1).filter(idx => idx >= 0)
                        boundIndex: cardBox.activeProfileIndex
                        enabled: !!root.devices.available && !root.busy && cardBox.profiles.some(p => p.available !== false)
                        Accessible.name: (cardBox.modelData.title || cardBox.cardId) + " profile"
                        onActivated: index => {
                            const chosen = cardBox.profiles[index];
                            if (chosen && chosen.available !== false && chosen.name !== cardBox.activeProfile) {
                                ShellState.run("audioProfile", {
                                    serverId: root.serverId,
                                    cardId: cardBox.cardId,
                                    profile: chosen.name
                                });
                            }
                        }
                    }
                }

                ColumnLayout {
                    visible: cardBox.visiblePorts.length > 0
                    Layout.fillWidth: true
                    spacing: 8

                    LabelText {
                        text: qsTr("Port latency offset")
                        color: Theme.muted
                        font.pixelSize: Theme.labelSize
                        font.weight: Theme.subtleEmphasisWeight
                    }

                    Repeater {
                        model: cardBox.visiblePorts
                        delegate: ColumnLayout {
                            id: portRow
                            required property var modelData

                            readonly property string portName: String(modelData.name || "")
                            readonly property int currentOffsetMs: Math.max(
                                -500,
                                Math.min(500, Math.round(Number(modelData.latencyOffset || 0) / 1000))
                            )
                            property int pendingMs: -9999
                            readonly property int displayMs: latSlider.pressed || pendingMs > -9999
                                ? Math.round(latSlider.value)
                                : currentOffsetMs

                            function formatMs(ms) {
                                return (ms > 0 ? "+" : "") + ms + " ms";
                            }

                            function commitOffset(ms) {
                                const clamped = Math.max(-500, Math.min(500, Math.round(ms)));
                                pendingMs = -9999;
                                ShellState.run("audioLatencyOffset", {
                                    serverId: root.serverId,
                                    cardId: cardBox.cardId,
                                    port: portName,
                                    offsetUs: clamped * 1000
                                });
                            }

                            Layout.fillWidth: true
                            spacing: 4

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8

                                LabelText {
                                    text: portRow.modelData.title || portRow.portName
                                    font.pixelSize: Theme.smallSize
                                    Layout.fillWidth: true
                                    elide: Text.ElideRight
                                }

                                LabelText {
                                    Layout.preferredWidth: 68
                                    horizontalAlignment: Text.AlignRight
                                    text: portRow.formatMs(portRow.displayMs)
                                    color: portRow.displayMs === 0 ? Theme.muted : Theme.text
                                    font.family: Theme.monoFamily
                                    font.pixelSize: Theme.labelSize
                                    font.features: ({ "tnum": 1 })
                                }

                                LiquidButton {
                                    text: qsTr("0 ms")
                                    enabled: !!root.devices.available && !root.busy && portRow.displayMs !== 0
                                    onClicked: {
                                        latSlider.value = 0;
                                        portRow.commitOffset(0);
                                    }
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8

                                LabelText {
                                    text: qsTr("-500 ms")
                                    color: Theme.muted
                                    font.family: Theme.monoFamily
                                    font.pixelSize: Theme.microSize
                                }

                                LiquidSlider {
                                    id: latSlider
                                    Layout.fillWidth: true
                                    implicitHeight: 28
                                    from: -500
                                    to: 500
                                    stepSize: 5
                                    enabled: !!root.devices.available && !root.busy
                                    Accessible.name: (portRow.modelData.title || portRow.portName) + " latency offset"
                                    onMoved: portRow.pendingMs = Math.round(value)
                                    onPressedChanged: {
                                        if (!pressed && (portRow.pendingMs > -9999 || Math.round(value) !== portRow.currentOffsetMs)) {
                                            portRow.commitOffset(value);
                                        }
                                    }
                                }

                                Binding {
                                    target: latSlider
                                    property: "value"
                                    value: portRow.currentOffsetMs
                                    when: !latSlider.pressed && portRow.pendingMs <= -9999
                                    restoreMode: Binding.RestoreNone
                                }

                                LabelText {
                                    text: qsTr("+500 ms")
                                    color: Theme.muted
                                    font.family: Theme.monoFamily
                                    font.pixelSize: Theme.microSize
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
