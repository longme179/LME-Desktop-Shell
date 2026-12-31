pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../components"
import "../../services"
import "../../theme"

MotionPopup {
    id: root
    required property var devices
    required property bool busy

    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(480, parent ? parent.width - 32 : 480)
    padding: 24
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape

    readonly property var securityValues: ["wpa-psk", "sae", "none"]
    readonly property var securityLabels: [qsTr("WPA2 / WPA3 Personal"), qsTr("WPA3 Personal (SAE)"), qsTr("Open")]
    readonly property var wifiDevices: {
        const list = Array.isArray(devices) ? devices : [];
        return list.filter(d => d && d.kind === "wifi" && d.interface);
    }
    readonly property var adapterLabels: [qsTr("Automatic")].concat(wifiDevices.map(d => d.interface))

    property int securityIndex: 0
    property int adapterIndex: 0
    property bool showPassword: false
    property string errorMessage: ""
    property bool awaitingResult: false

    readonly property string selectedSecurity: securityValues[securityIndex] || "wpa-psk"
    readonly property bool needsPassword: selectedSecurity !== "none"

    function openForm() {
        ssidField.text = "";
        passwordField.text = "";
        securityIndex = 0;
        adapterIndex = 0;
        showPassword = false;
        errorMessage = "";
        awaitingResult = false;
        open();
    }

    onClosed: {
        passwordField.text = "";
        showPassword = false;
        errorMessage = "";
        awaitingResult = false;
    }

    Connections {
        target: ShellState
        function onLastResultChanged() {
            const res = ShellState.lastResult;
            if (!root.awaitingResult || !res || res.pending || res.action !== "networkJoinHidden") return;
            root.awaitingResult = false;
            if (res.ok) root.close();
            else root.errorMessage = res.message || qsTr("Could not join hidden Wi-Fi network.");
        }
    }

    background: Rectangle {
        id: hiddenBg
        radius: Theme.cardRadius
        color: Theme.glassStyle ? "transparent" : Theme.panel
        border.width: Theme.glassStyle ? 0 : 1
        border.color: Theme.border
        GlassSurface {
            anchors.fill: parent
            radius: hiddenBg.radius
            visible: root.visible
            frostOpacity: Math.max(0.88, Theme.glass.opacity ?? 0.58)
            shadow: 2.0
        }
    }

    contentItem: ColumnLayout {
        spacing: 14

        LabelText {
            text: qsTr("Join hidden Wi-Fi")
            font.family: Theme.headingFamily
            font.pixelSize: Theme.cardTitleSize
            font.weight: Theme.headingWeight
            Layout.fillWidth: true
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            LabelText { text: qsTr("Network name (SSID)"); font.pixelSize: Theme.labelSize; color: Theme.muted }
            ExpressiveField {
                id: ssidField
                Layout.fillWidth: true
                enabled: !root.busy
                placeholderText: qsTr("Hidden network SSID")
                maximumLength: 64
                Accessible.name: qsTr("Hidden network SSID")
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            LabelText { text: qsTr("Security"); font.pixelSize: Theme.labelSize; color: Theme.muted }
            LiquidComboBox {
                Layout.fillWidth: true
                enabled: !root.busy
                model: root.securityLabels
                boundIndex: root.securityIndex
                Accessible.name: qsTr("Wi-Fi security")
                onActivated: idx => root.securityIndex = idx
            }
        }

        ColumnLayout {
            visible: root.needsPassword
            Layout.fillWidth: true
            spacing: 6
            LabelText { text: qsTr("Password"); font.pixelSize: Theme.labelSize; color: Theme.muted }
            ExpressiveField {
                id: passwordField
                Layout.fillWidth: true
                enabled: !root.busy
                placeholderText: qsTr("Wi-Fi password")
                maximumLength: 128
                echoMode: root.showPassword ? TextInput.Normal : TextInput.Password
                inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
                Accessible.name: qsTr("Hidden Wi-Fi password")
            }
            RowLayout {
                spacing: 8
                ExpressiveSwitch {
                    checked: root.showPassword
                    enabled: !root.busy
                    Accessible.name: qsTr("Show password")
                    onToggled: root.showPassword = checked
                }
                LabelText { text: qsTr("Show password"); font.pixelSize: Theme.smallSize; color: Theme.muted }
            }
        }

        ColumnLayout {
            visible: root.wifiDevices.length > 0
            Layout.fillWidth: true
            spacing: 4
            LabelText { text: qsTr("Wi-Fi adapter (optional)"); font.pixelSize: Theme.labelSize; color: Theme.muted }
            LiquidComboBox {
                Layout.fillWidth: true
                enabled: !root.busy
                model: root.adapterLabels
                boundIndex: root.adapterIndex
                Accessible.name: qsTr("Wi-Fi adapter")
                onActivated: idx => root.adapterIndex = idx
            }
        }

        LabelText {
            visible: root.errorMessage.length > 0
            text: root.errorMessage
            color: Theme.red
            font.pixelSize: Theme.smallSize
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            LiquidButton {
                text: qsTr("Cancel")
                onClicked: root.close()
            }
            Item { Layout.fillWidth: true }
            LiquidButton {
                text: root.awaitingResult ? qsTr("Connecting…") : qsTr("Connect")
                selected: true
                enabled: !root.busy
                onClicked: {
                    root.errorMessage = "";
                    const ssid = ssidField.text.trim();
                    if (!ssid) {
                        root.errorMessage = qsTr("Enter the hidden network SSID.");
                        return;
                    }
                    const secret = root.needsPassword ? passwordField.text : "";
                    if (root.needsPassword && secret.length < 8) {
                        root.errorMessage = qsTr("Enter a password with at least 8 characters.");
                        return;
                    }
                    const ifname = root.adapterIndex > 0 && root.wifiDevices[root.adapterIndex - 1]
                        ? root.wifiDevices[root.adapterIndex - 1].interface : "";
                    passwordField.text = "";
                    root.showPassword = false;
                    root.awaitingResult = true;
                    ShellState.run("networkJoinHidden", {
                        ssid: ssid,
                        security: root.selectedSecurity,
                        password: secret,
                        ifname: ifname
                    });
                }
            }
        }
    }
}
