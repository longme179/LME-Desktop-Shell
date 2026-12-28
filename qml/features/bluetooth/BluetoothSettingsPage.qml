pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "../../components"
import "../../services"

ColumnLayout {
    id: root
    spacing: 20

    property bool presented: false
    property string pageTarget: ""
    property string preselectedSendAddress: ""

    readonly property var bluetooth: ShellState.system.bluetooth || ({})
    readonly property var adapters: Array.isArray(ShellState.bluetoothAdapters) ? ShellState.bluetoothAdapters : []
    readonly property string selectedAdapterPath: (!ShellState.demo && BluetoothState.state.adapter)
        || ShellState.preferences.bluetoothAdapter
        || (bluetooth.adapter || "")
        || (adapters.length && adapters[0] ? adapters[0].path : "")
    readonly property var currentAdapter: adapters.find(a => a && a.path === selectedAdapterPath)
        || (adapters.length ? adapters[0] : null)
    readonly property bool adapterAvailable: currentAdapter !== null || bluetooth.available === true
    readonly property bool adapterPowered: currentAdapter
        ? (currentAdapter.powered === true || currentAdapter.enabled === true)
        : (bluetooth.enabled === true)
    readonly property var rawDevices: (!ShellState.demo && BluetoothState.state.ready)
        ? (BluetoothState.state.devices || [])
        : (bluetooth.devices || [])
    readonly property var pairedDevices: rawDevices.filter(d => d && d.paired !== false)
    readonly property var obex: ShellState.bluetoothObex || ({
        ready: false,
        receiving: false,
        transfer: null,
        incoming: {},
        lastCompleted: null,
        error: ""
    })
    readonly property bool agentReady: ShellState.demo || BluetoothState.state.ready

    function syncWatch() {
        const active = presented && !ShellState.demo;
        BluetoothState.watch(root, active);
        BluetoothState.watchObex(root, active);
    }

    Component.onCompleted: syncWatch()
    Component.onDestruction: {
        BluetoothState.watch(root, false);
        BluetoothState.watchObex(root, false);
    }
    onPresentedChanged: {
        syncWatch();
        if (!presented) preselectedSendAddress = "";
    }

    BluetoothAdapterCard {
        adapters: root.adapters
        currentAdapter: root.currentAdapter
        adapterAvailable: root.adapterAvailable
        adapterPowered: root.adapterPowered
        softBlocked: root.bluetooth.softBlocked === true
        hardBlocked: root.bluetooth.hardBlocked === true
        agentReady: root.agentReady
    }

    BluetoothDevicesCard {
        presented: root.presented
        rawDevices: root.rawDevices
        adapterPowered: root.adapterPowered
        agentReady: root.agentReady
        onSendFileRequested: device => {
            if (device && device.address) root.preselectedSendAddress = String(device.address);
        }
    }

    BluetoothObexCard {
        obex: root.obex
        pairedDevices: root.pairedDevices
        adapterPowered: root.adapterPowered
        preselectedAddress: root.preselectedSendAddress
        onPreselectedAddressConsumed: root.preselectedSendAddress = ""
    }

    RowLayout {
        visible: !ShellState.demo && BluetoothState.bluemanAvailable
        Layout.fillWidth: true

        Item { Layout.fillWidth: true }
        LiquidButton {
            flat: true
            text: qsTr("Open Blueman…")
            onClicked: ShellState.run("openSettings", {target: "bluetooth"})
        }
    }
}
