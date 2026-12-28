pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "../../components"
import "../../services"
import "../../services/PeripheralIdentity.js" as Peripheral
import "../../settings"
import "../../theme"

SettingsCard {
    id: root
    required property bool presented
    required property var rawDevices
    required property bool adapterPowered
    required property bool agentReady
    signal sendFileRequested(var device)

    property string forgetPath: ""

    readonly property var btGroups: Peripheral.groupBluetoothDevices(
        Array.isArray(rawDevices) ? rawDevices : [],
        ShellState.system.peripheralBatteries || []
    )
    readonly property bool btBusy: !!ShellState.pendingActions.bluetoothDevice
        || !!ShellState.pendingActions.bluetoothForget
        || (!ShellState.demo && !!BluetoothState.state.pairing)

    title: qsTr("Devices")
    description: qsTr("Scan for nearby Bluetooth devices, pair or connect, send files to paired devices, or forget old pairings.")

    onPresentedChanged: if (!presented) forgetPath = ""

    component DeviceRow: Rectangle {
        id: rowCard
        required property var modelData
        readonly property bool isConnected: !!modelData.connected
        readonly property bool isPaired: modelData.paired !== false
        readonly property bool isPairing: !ShellState.demo && BluetoothState.state.pairing === modelData.path
        readonly property bool hasBattery: modelData.percentage !== null && modelData.percentage !== undefined
        readonly property bool confirmingForget: root.forgetPath === modelData.path
        readonly property string deviceAddress: modelData.address ? String(modelData.address) : ""

        Layout.fillWidth: true
        implicitHeight: Math.max(58, rowLayout.implicitHeight + 20)
        radius: Theme.smallRadius
        color: rowCard.isConnected ? Theme.alpha(Theme.green, 0.10) : Theme.surfaceContainerHigh
        border.width: 1
        border.color: rowCard.isConnected ? Theme.alpha(Theme.green, 0.42) : Theme.border

        RowLayout {
            id: rowLayout
            anchors.fill: parent
            anchors.margins: 10
            spacing: 8

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2

                LabelText {
                    text: rowCard.modelData.name || rowCard.deviceAddress || qsTr("Bluetooth device")
                    font.weight: rowCard.isConnected ? Theme.emphasisWeight : Theme.subtleEmphasisWeight
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }

                LabelText {
                    visible: rowCard.deviceAddress.length > 0
                    text: rowCard.deviceAddress
                    color: Theme.muted
                    font.family: Theme.monoFamily
                    font.pixelSize: Theme.labelSize
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
            }

            Rectangle {
                visible: rowCard.hasBattery
                Layout.alignment: Qt.AlignVCenter
                radius: 6
                color: Theme.alpha(rowCard.hasBattery && rowCard.modelData.percentage <= 20 ? Theme.red : Theme.cyan, 0.16)
                implicitWidth: pctText.implicitWidth + 10
                implicitHeight: pctText.implicitHeight + 4

                LabelText {
                    id: pctText
                    anchors.centerIn: parent
                    text: rowCard.hasBattery ? rowCard.modelData.percentage + "%" : ""
                    color: rowCard.hasBattery && rowCard.modelData.percentage <= 20 ? Theme.red : Theme.cyan
                    font.family: Theme.monoFamily
                    font.pixelSize: Theme.microSize
                    font.weight: Theme.subtleEmphasisWeight
                }
            }

            LiquidButton {
                visible: rowCard.isPaired && rowCard.deviceAddress.length > 0
                text: qsTr("Send file…")
                enabled: root.adapterPowered
                onClicked: {
                    root.forgetPath = "";
                    root.sendFileRequested(rowCard.modelData);
                }
            }

            LiquidButton {
                text: rowCard.isPairing
                    ? qsTr("Pairing…")
                    : rowCard.isConnected
                        ? qsTr("Disconnect")
                        : !rowCard.isPaired
                            ? qsTr("Pair")
                            : qsTr("Connect")
                selected: rowCard.isConnected
                selectionColor: Theme.green
                enabled: root.adapterPowered && !root.btBusy
                onClicked: {
                    root.forgetPath = "";
                    if (!rowCard.isPaired) BluetoothState.pair(rowCard.modelData.path);
                    else ShellState.run("bluetoothDevice", {path: rowCard.modelData.path, connected: !rowCard.isConnected});
                }
            }

            LiquidButton {
                visible: rowCard.isPaired
                text: rowCard.confirmingForget ? qsTr("Confirm") : qsTr("Forget")
                selected: rowCard.confirmingForget
                selectionColor: Theme.red
                enabled: root.adapterPowered && !root.btBusy
                onClicked: {
                    if (rowCard.confirmingForget) {
                        root.forgetPath = "";
                        ShellState.run("bluetoothForget", {path: rowCard.modelData.path});
                    } else {
                        root.forgetPath = rowCard.modelData.path;
                    }
                }
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 10

        LiquidButton {
            objectName: "bluetoothSettingsScan"
            text: !ShellState.demo && BluetoothState.state.scanPending
                ? qsTr("Starting…")
                : !ShellState.demo && BluetoothState.state.scanning
                    ? qsTr("Stop")
                    : qsTr("Scan")
            selected: !ShellState.demo && !!BluetoothState.state.scanning
            enabled: !ShellState.demo && root.adapterPowered && root.agentReady && !BluetoothState.state.scanPending
            onClicked: BluetoothState.scan(!BluetoothState.state.scanning)
        }

        LabelText {
            visible: !ShellState.demo && !!BluetoothState.state.scanning
            text: qsTr("Scanning for nearby devices…")
            color: Theme.accent
            font.pixelSize: Theme.labelSize
            Layout.fillWidth: true
            elide: Text.ElideRight
        }

        Item {
            visible: ShellState.demo || !BluetoothState.state.scanning
            Layout.fillWidth: true
        }
    }

    RowLayout {
        visible: !ShellState.demo && (!BluetoothState.state.ready || !!BluetoothState.error)
        Layout.fillWidth: true
        spacing: 10

        LabelText {
            text: BluetoothState.error || qsTr("Bluetooth agent is starting…")
            color: BluetoothState.error ? Theme.red : Theme.muted
            font.pixelSize: Theme.labelSize
            wrapMode: Text.Wrap
            Layout.fillWidth: true
        }

        LiquidButton {
            visible: !BluetoothState.state.ready
            text: qsTr("Retry")
            onClicked: BluetoothState.retry()
        }
    }

    Loader {
        Layout.fillWidth: true
        active: !ShellState.demo && !!BluetoothState.request.token
        visible: active
        sourceComponent: BluetoothPairing {}
    }

    RowLayout {
        visible: !ShellState.demo && !!BluetoothState.state.pairing && !BluetoothState.request.token
        Layout.fillWidth: true
        spacing: 10

        LabelText {
            text: qsTr("Pairing device…")
            Layout.fillWidth: true
        }

        LiquidButton {
            text: qsTr("Cancel")
            onClicked: BluetoothState.cancel()
        }
    }

    LabelText {
        visible: root.btGroups.connected.length > 0
        text: qsTr("Connected")
        font.pixelSize: Theme.subheadingSize
        font.weight: Theme.emphasisWeight
        color: Theme.muted
    }

    Repeater {
        model: root.presented ? root.btGroups.connected : []
        delegate: DeviceRow {}
    }

    LabelText {
        visible: root.btGroups.paired.length > 0
        text: qsTr("Paired")
        font.pixelSize: Theme.subheadingSize
        font.weight: Theme.emphasisWeight
        color: Theme.muted
    }

    Repeater {
        model: root.presented ? root.btGroups.paired : []
        delegate: DeviceRow {}
    }

    LabelText {
        visible: root.btGroups.available.length > 0
        text: qsTr("Available to pair")
        font.pixelSize: Theme.subheadingSize
        font.weight: Theme.emphasisWeight
        color: Theme.muted
    }

    Repeater {
        model: root.presented ? root.btGroups.available : []
        delegate: DeviceRow {}
    }

    LabelText {
        visible: !Array.isArray(root.rawDevices) || root.rawDevices.length === 0
        text: qsTr("No devices found. Put your device in pairing mode, then click Scan.")
        color: Theme.muted
        font.pixelSize: Theme.smallSize
        wrapMode: Text.Wrap
        Layout.fillWidth: true
    }
}
