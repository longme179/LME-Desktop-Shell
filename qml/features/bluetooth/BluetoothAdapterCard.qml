pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "../../components"
import "../../services"
import "../../settings"
import "../../theme"

SettingsCard {
    id: root
    required property var adapters
    required property var currentAdapter
    required property bool adapterAvailable
    required property bool adapterPowered
    required property bool softBlocked
    required property bool hardBlocked
    required property bool agentReady

    property string aliasDraft: ""
    property string syncedAdapterPath: ""
    property string syncedAlias: ""
    property int selectedTimeout: 180

    readonly property var timeoutChoices: [
        {label: qsTr("1 min (60s)"), seconds: 60},
        {label: qsTr("3 min (180s)"), seconds: 180},
        {label: qsTr("5 min (300s)"), seconds: 300}
    ]
    readonly property string adapterPath: currentAdapter && currentAdapter.path ? String(currentAdapter.path) : ""
    readonly property string adapterAlias: currentAdapter ? String(currentAdapter.alias || currentAdapter.name || "") : ""
    readonly property string adapterAddress: currentAdapter && currentAdapter.address ? String(currentAdapter.address) : ""
    readonly property bool isDiscoverable: !!(currentAdapter && currentAdapter.discoverable === true)
    readonly property int adapterTimeout: currentAdapter && typeof currentAdapter.discoverableTimeout === "number"
        ? Math.round(currentAdapter.discoverableTimeout) : 180

    title: qsTr("Adapter & visibility")
    description: qsTr("Control Bluetooth radio power, choose the active adapter, edit its visible name, and toggle temporary discoverability.")

    function syncFromAdapter() {
        if (adapterPath !== syncedAdapterPath || adapterAlias !== syncedAlias) {
            syncedAdapterPath = adapterPath;
            syncedAlias = adapterAlias;
            aliasDraft = adapterAlias;
            if (aliasField.text !== adapterAlias) aliasField.text = adapterAlias;
        }
        if (adapterTimeout === 60 || adapterTimeout === 180 || adapterTimeout === 300) {
            selectedTimeout = adapterTimeout;
        }
    }

    function applyAlias() {
        const trimmed = aliasDraft.trim();
        if (!trimmed.length || trimmed === adapterAlias || !adapterPath.length) return;
        ShellState.run("bluetoothAdapterAlias", {adapter: adapterPath, alias: trimmed});
    }

    Component.onCompleted: syncFromAdapter()
    onCurrentAdapterChanged: syncFromAdapter()

    RowLayout {
        Layout.fillWidth: true
        spacing: 12

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                LabelText {
                    text: root.adapterAlias || qsTr("Bluetooth adapter")
                    font.weight: Theme.emphasisWeight
                    elide: Text.ElideRight
                    Layout.maximumWidth: 260
                }

                Rectangle {
                    radius: 9
                    color: root.hardBlocked
                        ? Theme.alpha(Theme.red, 0.18)
                        : root.adapterPowered
                            ? Theme.alpha(Theme.green, 0.18)
                            : Theme.surfaceContainerHigh
                    implicitWidth: statusPillText.implicitWidth + 12
                    implicitHeight: 20

                    LabelText {
                        id: statusPillText
                        anchors.centerIn: parent
                        text: root.hardBlocked
                            ? qsTr("Blocked")
                            : !root.adapterAvailable
                                ? qsTr("Unavailable")
                                : root.adapterPowered
                                    ? qsTr("Powered on")
                                    : qsTr("Powered off")
                        color: root.hardBlocked
                            ? Theme.red
                            : root.adapterPowered
                                ? Theme.green
                                : Theme.muted
                        font.pixelSize: Theme.microSize
                        font.weight: Theme.emphasisWeight
                    }
                }

                Rectangle {
                    visible: root.isDiscoverable
                    radius: 9
                    color: Theme.alpha(Theme.accent, 0.18)
                    implicitWidth: discPillText.implicitWidth + 12
                    implicitHeight: 20

                    LabelText {
                        id: discPillText
                        anchors.centerIn: parent
                        text: qsTr("Discoverable")
                        color: Theme.accent
                        font.pixelSize: Theme.microSize
                        font.weight: Theme.emphasisWeight
                    }
                }

                Item { Layout.fillWidth: true }
            }

            LabelText {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.muted
                font.family: root.adapterAddress.length > 0 && !root.hardBlocked && !root.softBlocked && root.adapterAvailable
                    ? Theme.monoFamily : Theme.fontFamily
                font.pixelSize: Theme.labelSize
                text: root.hardBlocked
                    ? qsTr("Hardware blocked. Disable airplane mode or use the laptop radio switch.")
                    : root.softBlocked
                        ? qsTr("Software blocked. Turning on will ask BlueZ to unblock the adapter.")
                        : !root.adapterAvailable
                            ? qsTr("No adapter found. Check bluetooth.service and the installed firmware.")
                            : root.adapterAddress.length > 0
                                ? root.adapterAddress
                                : root.adapterPath
            }
        }

        LiquidButton {
            objectName: "bluetoothSettingsPower"
            text: ShellState.pendingActions.bluetoothToggle
                ? qsTr("Wait…")
                : root.adapterPowered
                    ? qsTr("Turn off")
                    : qsTr("Turn on")
            selected: root.adapterPowered
            selectionColor: Theme.green
            enabled: root.adapterAvailable && !root.hardBlocked && !ShellState.pendingActions.bluetoothToggle
            onClicked: ShellState.run("bluetoothToggle")
        }
    }

    ColumnLayout {
        visible: Array.isArray(root.adapters) && root.adapters.length > 1
        Layout.fillWidth: true
        spacing: 6

        LabelText {
            text: qsTr("Default adapter")
            font.weight: Theme.subtleEmphasisWeight
        }

        LiquidComboBox {
            Layout.fillWidth: true
            model: (Array.isArray(root.adapters) ? root.adapters : []).map(a =>
                (a.alias || a.name || a.path) + (a.address ? " (" + a.address + ")" : "")
            )
            boundIndex: Math.max(0, (Array.isArray(root.adapters) ? root.adapters : []).findIndex(a => a && a.path === root.adapterPath))
            Accessible.name: qsTr("Default Bluetooth adapter")
            onActivated: {
                const chosen = root.adapters[currentIndex];
                if (chosen && chosen.path)
                    ShellState.run("setting", {key: "bluetoothAdapter", value: chosen.path});
            }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: 6

        LabelText {
            text: qsTr("Adapter name (alias)")
            font.weight: Theme.subtleEmphasisWeight
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            ExpressiveField {
                id: aliasField
                objectName: "bluetoothAdapterAliasField"
                Layout.fillWidth: true
                maximumLength: 64
                placeholderText: qsTr("Visible name for nearby devices")
                enabled: root.adapterAvailable && root.agentReady && !ShellState.pendingActions.bluetoothAdapterAlias
                Accessible.name: qsTr("Bluetooth adapter alias")
                onTextChanged: root.aliasDraft = text
                onAccepted: root.applyAlias()
            }

            LiquidButton {
                objectName: "bluetoothAdapterAliasApply"
                text: qsTr("Apply")
                selected: enabled
                enabled: root.adapterAvailable
                    && root.agentReady
                    && !ShellState.pendingActions.bluetoothAdapterAlias
                    && root.aliasDraft.trim().length > 0
                    && root.aliasDraft.trim() !== root.adapterAlias
                onClicked: root.applyAlias()
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 20

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4

            LabelText {
                text: qsTr("Discoverable")
                font.weight: Theme.subtleEmphasisWeight
                Layout.fillWidth: true
            }

            LabelText {
                text: qsTr("Allow nearby devices to find this computer. Discoverability turns off automatically when the timeout expires or when closing Settings.")
                color: Theme.muted
                font.pixelSize: Theme.smallSize
                wrapMode: Text.Wrap
                Layout.fillWidth: true
            }
        }

        ExpressiveSwitch {
            objectName: "bluetoothDiscoverableSwitch"
            checked: root.isDiscoverable
            enabled: root.adapterPowered && root.agentReady && !ShellState.pendingActions.bluetoothDiscoverable
            Accessible.name: qsTr("Make Bluetooth adapter discoverable")
            onToggled: {
                const requested = checked;
                checked = Qt.binding(() => root.isDiscoverable);
                ShellState.run("bluetoothDiscoverable", {
                    adapter: root.adapterPath,
                    enabled: requested,
                    timeout: root.selectedTimeout
                });
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 12

        LabelText {
            text: qsTr("Discoverable timeout")
            color: Theme.muted
            font.pixelSize: Theme.smallSize
            Layout.fillWidth: true
        }

        LiquidComboBox {
            objectName: "bluetoothDiscoverableTimeout"
            model: root.timeoutChoices.map(c => c.label)
            boundIndex: Math.max(0, root.timeoutChoices.findIndex(c => c.seconds === root.selectedTimeout))
            enabled: root.adapterPowered && root.agentReady && !ShellState.pendingActions.bluetoothDiscoverable
            Accessible.name: qsTr("Discoverable timeout")
            onActivated: {
                const choice = root.timeoutChoices[currentIndex];
                if (!choice) return;
                root.selectedTimeout = choice.seconds;
                if (root.isDiscoverable) {
                    ShellState.run("bluetoothDiscoverable", {
                        adapter: root.adapterPath,
                        enabled: true,
                        timeout: choice.seconds
                    });
                }
            }
        }
    }
}
