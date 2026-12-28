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

    property string visibilityFilter: "hardware"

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

    readonly property var sinks: toList(devices.sinks)
    readonly property var rawSources: toList(devices.sources)
    readonly property var filteredSources: rawSources.filter(source => {
        if (!source) return false;
        if (visibilityFilter === "hardware") return !source.isMonitor;
        if (visibilityFilter === "monitors") return !!source.isMonitor;
        return true;
    })

    title: qsTr("Output & input devices")
    description: qsTr("Choose default audio devices, set per-device volume up to 150%, adjust stereo L/R balance, and switch active ports.")

    component DeviceCard: Rectangle {
        id: devCard
        required property var modelData
        required property bool isInput

        readonly property string deviceId: String(modelData.id || "")
        readonly property bool isDefault: modelData.isDefault === true
        readonly property bool isMonitor: modelData.isMonitor === true
        readonly property bool isMuted: modelData.muted === true
        readonly property int currentVolume: Math.max(
            0,
            Math.min(150, Math.round(Number(modelData.volumePercent !== undefined ? modelData.volumePercent : 0)))
        )
        readonly property real currentBalance: typeof modelData.balance === "number" && Number.isFinite(modelData.balance)
            ? Math.max(-1, Math.min(1, modelData.balance))
            : 0
        readonly property int currentBalancePct: Math.round(currentBalance * 100)
        readonly property var channels: root.toList(modelData.channels)
        readonly property bool hasStereoBalance: channels.length >= 2
        readonly property var ports: root.toList(modelData.ports)
        readonly property string activePort: String(modelData.activePort || "")
        readonly property int activePortIndex: ports.findIndex(p => p && p.name === activePort)
        readonly property color accentColor: isInput ? Theme.pink : Theme.cyan

        property int pendingVol: -1
        property int pendingBal: -999

        readonly property int displayVolume: volSlider.pressed || pendingVol >= 0
            ? Math.round(volSlider.value)
            : currentVolume
        readonly property int displayBalancePct: balSlider.pressed || pendingBal > -999
            ? snappedBalance(balSlider.value)
            : currentBalancePct
        readonly property string balanceLabel: displayBalancePct === 0
            ? qsTr("Center")
            : displayBalancePct < 0
                ? qsTr("L %1%").arg(Math.abs(displayBalancePct))
                : qsTr("R %1%").arg(displayBalancePct)

        function snappedBalance(rawValue) {
            const rounded = Math.round(Number(rawValue));
            if (Math.abs(rounded) <= 4) return 0;
            return Math.max(-100, Math.min(100, rounded));
        }

        function flushAudioVolume() {
            commitDelay.stop();
            const vol = pendingVol >= 0 ? pendingVol : Math.round(volSlider.value);
            const bal = pendingBal > -999
                ? pendingBal
                : (hasStereoBalance ? snappedBalance(balSlider.value) : currentBalancePct);
            pendingVol = -1;
            pendingBal = -999;
            ShellState.run("audioVolume", {
                serverId: root.serverId,
                deviceId: deviceId,
                volumePercent: Math.max(0, Math.min(150, Math.round(vol))),
                balance: Math.max(-1, Math.min(1, bal / 100))
            });
        }

        Timer {
            id: commitDelay
            interval: 80
            onTriggered: devCard.flushAudioVolume()
        }

        Layout.fillWidth: true
        implicitHeight: cardCol.implicitHeight + 20
        radius: Theme.smallRadius
        color: devCard.isDefault ? Theme.alpha(devCard.accentColor, 0.08) : Theme.surfaceContainerHigh
        border.width: 1
        border.color: devCard.isDefault ? Theme.alpha(devCard.accentColor, 0.45) : Theme.border

        ColumnLayout {
            id: cardCol
            anchors.fill: parent
            anchors.margins: 10
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                ShellIcon {
                    name: devCard.isInput ? "microphone" : "audio"
                    Layout.preferredWidth: 18
                    Layout.preferredHeight: 18
                    color: devCard.isMuted ? Theme.red : devCard.isDefault ? devCard.accentColor : Theme.muted
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    LabelText {
                        text: devCard.modelData.title || devCard.modelData.name || devCard.deviceId
                        font.weight: devCard.isDefault ? Theme.emphasisWeight : Theme.subtleEmphasisWeight
                        Layout.fillWidth: true
                        Layout.maximumWidth: implicitWidth
                        elide: Text.ElideRight
                    }

                    Rectangle {
                        visible: devCard.isDefault
                        radius: 9
                        color: Theme.alpha(devCard.accentColor, 0.18)
                        implicitWidth: defaultBadge.implicitWidth + 12
                        implicitHeight: 20

                        LabelText {
                            id: defaultBadge
                            anchors.centerIn: parent
                            text: qsTr("Default")
                            color: devCard.accentColor
                            font.pixelSize: Theme.microSize
                            font.weight: Theme.emphasisWeight
                        }
                    }

                    Rectangle {
                        visible: devCard.isMonitor
                        radius: 9
                        color: Theme.alpha(Theme.muted, 0.18)
                        implicitWidth: monitorBadge.implicitWidth + 12
                        implicitHeight: 20

                        LabelText {
                            id: monitorBadge
                            anchors.centerIn: parent
                            text: qsTr("Monitor")
                            color: Theme.muted
                            font.pixelSize: Theme.microSize
                            font.weight: Theme.subtleEmphasisWeight
                        }
                    }

                    Item { Layout.fillWidth: true }
                }

                LiquidButton {
                    visible: !devCard.isDefault
                    text: qsTr("Set default")
                    enabled: !!root.devices.available && !root.busy
                    onClicked: ShellState.run("audioDefault", {
                        serverId: root.serverId,
                        deviceId: devCard.deviceId
                    })
                }

                LiquidButton {
                    text: devCard.isMuted ? qsTr("Unmute") : qsTr("Mute")
                    selected: devCard.isMuted
                    selectionColor: Theme.red
                    enabled: !!root.devices.available
                    onClicked: ShellState.run("audioMute", {
                        serverId: root.serverId,
                        deviceId: devCard.deviceId,
                        muted: !devCard.isMuted
                    })
                }

                LabelText {
                    Layout.preferredWidth: 54
                    horizontalAlignment: Text.AlignRight
                    text: devCard.isMuted ? qsTr("Muted") : devCard.displayVolume + "%"
                    color: devCard.isMuted ? Theme.red : Theme.text
                    font.family: Theme.monoFamily
                    font.pixelSize: Theme.labelSize
                    font.weight: Theme.emphasisWeight
                    font.features: ({ "tnum": 1 })
                }
            }

            LiquidSlider {
                id: volSlider
                Layout.fillWidth: true
                implicitHeight: 30
                from: 0
                to: 150
                stepSize: 1
                enabled: !!root.devices.available
                opacity: devCard.isMuted ? 0.55 : 1
                palette.highlight: devCard.isMuted ? Theme.muted : devCard.accentColor
                Accessible.name: (devCard.modelData.title || devCard.deviceId) + " volume"
                onMoved: {
                    devCard.pendingVol = Math.round(value);
                    if (!commitDelay.running) commitDelay.start();
                }
                onPressedChanged: {
                    if (!pressed && (devCard.pendingVol >= 0 || Math.round(value) !== devCard.currentVolume)) {
                        devCard.pendingVol = Math.round(value);
                        devCard.flushAudioVolume();
                    }
                }
            }

            Binding {
                target: volSlider
                property: "value"
                value: devCard.currentVolume
                when: !volSlider.pressed && devCard.pendingVol < 0
                restoreMode: Binding.RestoreNone
            }

            RowLayout {
                visible: devCard.hasStereoBalance
                Layout.fillWidth: true
                spacing: 8

                LabelText {
                    text: qsTr("Balance")
                    color: Theme.muted
                    font.pixelSize: Theme.labelSize
                }

                LabelText {
                    text: qsTr("L")
                    color: Theme.muted
                    font.family: Theme.monoFamily
                    font.pixelSize: Theme.labelSize
                    font.weight: Theme.emphasisWeight
                }

                LiquidSlider {
                    id: balSlider
                    Layout.fillWidth: true
                    implicitHeight: 28
                    from: -100
                    to: 100
                    stepSize: 5
                    enabled: !!root.devices.available
                    palette.highlight: devCard.accentColor
                    Accessible.name: (devCard.modelData.title || devCard.deviceId) + " stereo balance"
                    onMoved: {
                        const snapped = devCard.snappedBalance(value);
                        if (snapped !== value) value = snapped;
                        devCard.pendingBal = snapped;
                        if (!commitDelay.running) commitDelay.start();
                    }
                    onPressedChanged: {
                        if (!pressed && (devCard.pendingBal > -999 || devCard.snappedBalance(value) !== devCard.currentBalancePct)) {
                            const snapped = devCard.snappedBalance(value);
                            value = snapped;
                            devCard.pendingBal = snapped;
                            devCard.flushAudioVolume();
                        }
                    }
                }

                Binding {
                    target: balSlider
                    property: "value"
                    value: devCard.currentBalancePct
                    when: !balSlider.pressed && devCard.pendingBal <= -999
                    restoreMode: Binding.RestoreNone
                }

                LabelText {
                    text: qsTr("R")
                    color: Theme.muted
                    font.family: Theme.monoFamily
                    font.pixelSize: Theme.labelSize
                    font.weight: Theme.emphasisWeight
                }

                LabelText {
                    Layout.preferredWidth: 56
                    horizontalAlignment: Text.AlignRight
                    text: devCard.balanceLabel
                    color: devCard.displayBalancePct === 0 ? Theme.muted : Theme.text
                    font.family: Theme.monoFamily
                    font.pixelSize: Theme.labelSize
                    font.features: ({ "tnum": 1 })
                }

                LiquidButton {
                    text: qsTr("Reset")
                    enabled: !!root.devices.available && devCard.displayBalancePct !== 0
                    onClicked: {
                        commitDelay.stop();
                        devCard.pendingVol = -1;
                        devCard.pendingBal = -999;
                        balSlider.value = 0;
                        ShellState.run("audioVolume", {
                            serverId: root.serverId,
                            deviceId: devCard.deviceId,
                            volumePercent: devCard.currentVolume,
                            balance: 0
                        });
                    }
                }
            }

            RowLayout {
                visible: devCard.ports.length > 1
                Layout.fillWidth: true
                spacing: 8

                LabelText {
                    text: qsTr("Port")
                    color: Theme.muted
                    font.pixelSize: Theme.labelSize
                }

                LiquidComboBox {
                    Layout.fillWidth: true
                    model: devCard.ports.map(p => (p.title || p.name) + (p.available === false ? " · unavailable" : ""))
                    disabledIndices: devCard.ports.map((p, idx) => p.available === false ? idx : -1).filter(idx => idx >= 0)
                    boundIndex: devCard.activePortIndex
                    enabled: !!root.devices.available && !root.busy && devCard.ports.some(p => p.available !== false)
                    Accessible.name: (devCard.modelData.title || devCard.deviceId) + " active port"
                    onActivated: index => {
                        const chosen = devCard.ports[index];
                        if (chosen && chosen.available !== false && chosen.name !== devCard.activePort) {
                            ShellState.run("audioPort", {
                                serverId: root.serverId,
                                deviceId: devCard.deviceId,
                                port: chosen.name
                            });
                        }
                    }
                }
            }
        }
    }

    Flow {
        Layout.fillWidth: true
        spacing: 8

        LiquidButton {
            objectName: "audioFilterHardware"
            text: qsTr("Hardware")
            selected: root.visibilityFilter === "hardware"
            onClicked: root.visibilityFilter = "hardware"
        }

        LiquidButton {
            objectName: "audioFilterAll"
            text: qsTr("All")
            selected: root.visibilityFilter === "all"
            onClicked: root.visibilityFilter = "all"
        }

        LiquidButton {
            objectName: "audioFilterMonitors"
            text: qsTr("Monitors")
            selected: root.visibilityFilter === "monitors"
            onClicked: root.visibilityFilter = "monitors"
        }
    }

    LabelText {
        text: qsTr("Output devices")
        font.pixelSize: Theme.subheadingSize
        font.weight: Theme.emphasisWeight
        color: Theme.muted
    }

    Repeater {
        model: root.sinks
        delegate: DeviceCard {
            isInput: false
        }
    }

    LabelText {
        visible: root.sinks.length === 0
        text: qsTr("No output devices detected.")
        color: Theme.muted
        font.pixelSize: Theme.smallSize
        wrapMode: Text.Wrap
        Layout.fillWidth: true
    }

    LabelText {
        text: qsTr("Input devices")
        font.pixelSize: Theme.subheadingSize
        font.weight: Theme.emphasisWeight
        color: Theme.muted
    }

    Repeater {
        model: root.filteredSources
        delegate: DeviceCard {
            isInput: true
        }
    }

    LabelText {
        visible: root.filteredSources.length === 0
        text: root.visibilityFilter === "monitors"
            ? qsTr("No monitor sources detected.")
            : qsTr("No input devices detected.")
        color: Theme.muted
        font.pixelSize: Theme.smallSize
        wrapMode: Text.Wrap
        Layout.fillWidth: true
    }
}
