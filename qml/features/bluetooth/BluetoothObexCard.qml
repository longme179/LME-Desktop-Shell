pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts
import "../../components"
import "../../services"
import "../../settings"
import "../../theme"

SettingsCard {
    id: root
    required property var obex
    required property var pairedDevices
    required property bool adapterPowered
    property string preselectedAddress: ""
    signal preselectedAddressConsumed()

    property string selectedAddress: ""
    property string sendFilePath: ""

    readonly property var sendTargets: (Array.isArray(pairedDevices) ? pairedDevices : []).filter(
        d => d && d.address && String(d.address).length > 0
    )
    readonly property bool receiving: !!(obex && obex.receiving === true)
    readonly property var activeTransfer: obex && obex.transfer ? obex.transfer : null
    readonly property var incomingRequest: obex && obex.incoming && obex.incoming.token ? obex.incoming : null
    readonly property var lastCompleted: obex && obex.lastCompleted ? obex.lastCompleted : null
    readonly property string obexError: obex && obex.error ? String(obex.error) : ""
    readonly property bool transferBusy: activeTransfer !== null || !!ShellState.pendingActions.bluetoothObexSend
    readonly property real transferRatio: {
        if (!activeTransfer) return 0;
        const size = Number(activeTransfer.size) || 0;
        const transferred = Number(activeTransfer.transferred) || 0;
        if (size <= 0) return 0;
        return Math.max(0, Math.min(1, transferred / size));
    }

    title: qsTr("File transfer (OBEX)")
    description: qsTr("Send files to paired devices or listen temporarily for incoming transfers without leaving an idle daemon running.")

    function formatBytes(value) {
        const bytes = Number(value);
        if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
        if (bytes < 1024) return Math.round(bytes) + " B";
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
        if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + " MB";
        return (bytes / (1024 * 1024 * 1024)).toFixed(2) + " GB";
    }

    function syncSelection() {
        if (preselectedAddress.length > 0) {
            selectedAddress = preselectedAddress;
            preselectedAddressConsumed();
            return;
        }
        if (sendTargets.length === 0) {
            selectedAddress = "";
            return;
        }
        if (!sendTargets.some(d => d.address === selectedAddress)) {
            selectedAddress = String(sendTargets[0].address);
        }
    }

    Component.onCompleted: syncSelection()
    onPreselectedAddressChanged: if (preselectedAddress.length > 0) syncSelection()
    onSendTargetsChanged: syncSelection()

    FileDialog {
        id: fileDialog
        title: qsTr("Choose file to send over Bluetooth")
        fileMode: FileDialog.OpenFile
        onAccepted: {
            const raw = String(selectedFile || "");
            const cleaned = decodeURIComponent(raw.replace(/^file:\/\//, ""));
            root.sendFilePath = cleaned;
            if (filePathField.text !== cleaned) filePathField.text = cleaned;
        }
    }

    Rectangle {
        visible: root.obexError.length > 0
        Layout.fillWidth: true
        implicitHeight: errText.implicitHeight + 16
        radius: Theme.smallRadius
        color: Theme.alpha(Theme.red, 0.14)
        border.width: 1
        border.color: Theme.alpha(Theme.red, 0.45)

        LabelText {
            id: errText
            anchors.fill: parent
            anchors.margins: 8
            text: root.obexError
            color: Theme.red
            font.pixelSize: Theme.smallSize
            wrapMode: Text.Wrap
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 20

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4

            LabelText {
                text: qsTr("Receive files")
                font.weight: Theme.subtleEmphasisWeight
                Layout.fillWidth: true
            }

            LabelText {
                text: root.receiving
                    ? qsTr("Listening for incoming transfers -> ~/Downloads")
                    : qsTr("Off (zero idle background process)")
                color: root.receiving ? Theme.green : Theme.muted
                font.pixelSize: Theme.smallSize
                wrapMode: Text.Wrap
                Layout.fillWidth: true
            }
        }

        ExpressiveSwitch {
            objectName: "bluetoothObexReceiveSwitch"
            checked: root.receiving
            enabled: root.adapterPowered && !ShellState.pendingActions.bluetoothObexReceive
            Accessible.name: qsTr("Receive files over Bluetooth")
            onToggled: {
                const requested = checked;
                checked = Qt.binding(() => root.receiving);
                ShellState.run("bluetoothObexReceive", {enabled: requested});
            }
        }
    }

    Rectangle {
        visible: root.incomingRequest !== null
        Layout.fillWidth: true
        implicitHeight: incomingCol.implicitHeight + 24
        radius: Theme.smallRadius
        color: Theme.alpha(Theme.accent, 0.12)
        border.width: 1
        border.color: Theme.accent

        ColumnLayout {
            id: incomingCol
            anchors.fill: parent
            anchors.margins: 12
            spacing: 8

            LabelText {
                text: qsTr("Incoming file transfer")
                font.weight: Theme.emphasisWeight
                Layout.fillWidth: true
            }

            LabelText {
                text: root.incomingRequest
                    ? ((root.incomingRequest.filename || qsTr("Unnamed file"))
                        + " · " + root.formatBytes(root.incomingRequest.size)
                        + (root.incomingRequest.address ? " · " + root.incomingRequest.address : ""))
                    : ""
                color: Theme.muted
                font.pixelSize: Theme.smallSize
                wrapMode: Text.Wrap
                Layout.fillWidth: true
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                LiquidButton {
                    text: qsTr("Decline")
                    onClicked: ShellState.run("bluetoothObexRespond", {
                        token: root.incomingRequest ? root.incomingRequest.token : "",
                        accept: false
                    })
                }

                Item { Layout.fillWidth: true }

                LiquidButton {
                    text: qsTr("Accept")
                    selected: true
                    selectionColor: Theme.green
                    onClicked: ShellState.run("bluetoothObexRespond", {
                        token: root.incomingRequest ? root.incomingRequest.token : "",
                        accept: true
                    })
                }
            }
        }
    }

    Rectangle {
        visible: root.activeTransfer !== null
        Layout.fillWidth: true
        implicitHeight: progressCol.implicitHeight + 24
        radius: Theme.smallRadius
        color: Theme.surfaceContainerHigh
        border.width: 1
        border.color: Theme.border

        ColumnLayout {
            id: progressCol
            anchors.fill: parent
            anchors.margins: 12
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2

                    LabelText {
                        text: root.activeTransfer
                            ? ((root.activeTransfer.direction === "receive" ? qsTr("Receiving ") : qsTr("Sending "))
                                + (root.activeTransfer.filename || qsTr("file")))
                            : ""
                        font.weight: Theme.subtleEmphasisWeight
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }

                    LabelText {
                        text: root.activeTransfer
                            ? (root.formatBytes(root.activeTransfer.transferred)
                                + (Number(root.activeTransfer.size) > 0 ? " / " + root.formatBytes(root.activeTransfer.size) : "")
                                + (root.activeTransfer.status ? " · " + root.activeTransfer.status : ""))
                            : ""
                        color: Theme.muted
                        font.family: Theme.monoFamily
                        font.pixelSize: Theme.labelSize
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }
                }

                LiquidButton {
                    text: qsTr("Cancel")
                    selected: true
                    selectionColor: Theme.red
                    onClicked: ShellState.run("bluetoothObexCancel")
                }
            }

            Rectangle {
                Layout.fillWidth: true
                implicitHeight: 6
                radius: 3
                color: Theme.sliderTrack
                clip: true

                Rectangle {
                    width: parent.width * root.transferRatio
                    height: parent.height
                    radius: 3
                    color: Theme.accent
                }
            }
        }
    }

    Rectangle {
        visible: root.lastCompleted !== null && root.activeTransfer === null
        Layout.fillWidth: true
        implicitHeight: completedText.implicitHeight + 16
        radius: Theme.smallRadius
        color: root.lastCompleted && root.lastCompleted.status === "complete"
            ? Theme.alpha(Theme.green, 0.12)
            : Theme.surfaceContainerHigh
        border.width: 1
        border.color: root.lastCompleted && root.lastCompleted.status === "complete"
            ? Theme.alpha(Theme.green, 0.4)
            : Theme.border

        LabelText {
            id: completedText
            anchors.fill: parent
            anchors.margins: 8
            font.pixelSize: Theme.smallSize
            wrapMode: Text.Wrap
            color: root.lastCompleted && root.lastCompleted.status === "complete" ? Theme.green : Theme.muted
            text: {
                if (!root.lastCompleted) return "";
                const name = root.lastCompleted.filename || qsTr("file");
                if (root.lastCompleted.status === "complete") {
                    if (root.lastCompleted.direction === "receive")
                        return qsTr("Saved to %1").arg(root.lastCompleted.savedPath || ("~/Downloads/" + name));
                    return qsTr("Sent %1").arg(name);
                }
                return qsTr("Transfer %1: %2").arg(root.lastCompleted.status || "ended").arg(name);
            }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: 8

        LabelText {
            text: qsTr("Send a file")
            font.pixelSize: Theme.subheadingSize
            font.weight: Theme.emphasisWeight
        }

        LabelText {
            visible: root.sendTargets.length === 0
            text: qsTr("Pair a Bluetooth device to send files.")
            color: Theme.muted
            font.pixelSize: Theme.smallSize
            wrapMode: Text.Wrap
            Layout.fillWidth: true
        }

        LiquidComboBox {
            visible: root.sendTargets.length > 0
            Layout.fillWidth: true
            model: root.sendTargets.map(d => (d.name || d.address) + " (" + d.address + ")")
            boundIndex: Math.max(0, root.sendTargets.findIndex(d => d.address === root.selectedAddress))
            enabled: root.adapterPowered && !root.transferBusy
            Accessible.name: qsTr("Target paired Bluetooth device")
            onActivated: {
                const chosen = root.sendTargets[currentIndex];
                if (chosen && chosen.address) root.selectedAddress = String(chosen.address);
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            ExpressiveField {
                id: filePathField
                objectName: "bluetoothObexFileField"
                Layout.fillWidth: true
                placeholderText: qsTr("Choose a file or enter an absolute path…")
                enabled: !root.transferBusy
                Accessible.name: qsTr("File path to send over Bluetooth")
                onTextChanged: root.sendFilePath = text
            }

            LiquidButton {
                text: qsTr("Browse…")
                enabled: !root.transferBusy
                onClicked: fileDialog.open()
            }

            LiquidButton {
                objectName: "bluetoothObexSendButton"
                text: qsTr("Send file")
                selected: true
                selectionColor: Theme.accent
                enabled: root.adapterPowered
                    && !root.transferBusy
                    && root.selectedAddress.length > 0
                    && root.sendFilePath.trim().startsWith("/")
                onClicked: ShellState.run("bluetoothObexSend", {
                    address: root.selectedAddress,
                    path: root.sendFilePath.trim()
                })
            }
        }
    }
}
