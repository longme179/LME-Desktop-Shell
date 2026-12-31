pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../components"
import "../../services"
import "../../theme"

MotionPopup {
    id: root
    required property bool busy

    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(480, parent ? parent.width - 32 : 480)
    padding: 24
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape

    readonly property var securityValues: ["wpa-psk", "sae"]
    readonly property var securityLabels: [qsTr("WPA2 / WPA3 Personal"), qsTr("WPA3 Personal (SAE)")]
    readonly property var bandValues: ["", "bg", "a"]
    readonly property var bandLabels: [qsTr("Automatic"), qsTr("2.4 GHz"), qsTr("5 GHz")]

    property string editingUuid: ""
    property int securityIndex: 0
    property int bandIndex: 0
    property bool showPassword: false
    property string errorMessage: ""
    property bool awaitingResult: false

    function openCreate() {
        editingUuid = "";
        nameField.text = qsTr("Hotspot");
        ssidField.text = "";
        passwordField.text = "";
        securityIndex = 0;
        bandIndex = 0;
        showPassword = false;
        errorMessage = "";
        awaitingResult = false;
        open();
    }

    function openEdit(profile) {
        if (!profile) return openCreate();
        editingUuid = String(profile.uuid || "");
        nameField.text = String(profile.name || "");
        ssidField.text = String((profile.wifi && profile.wifi.ssid) || profile.name || "");
        passwordField.text = "";
        const sec = String((profile.wifi && profile.wifi.security) || "wpa-psk");
        securityIndex = Math.max(0, securityValues.indexOf(sec));
        const band = String((profile.wifi && profile.wifi.band) || "");
        bandIndex = Math.max(0, bandValues.indexOf(band));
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
            if (!root.awaitingResult || !res || res.pending || res.action !== "networkHotspotSave") return;
            root.awaitingResult = false;
            if (res.ok) root.close();
            else root.errorMessage = res.message || qsTr("Could not save hotspot profile.");
        }
    }

    background: Rectangle {
        id: hotspotBg
        radius: Theme.cardRadius
        color: Theme.glassStyle ? "transparent" : Theme.panel
        border.width: Theme.glassStyle ? 0 : 1
        border.color: Theme.border
        GlassSurface {
            anchors.fill: parent
            radius: hotspotBg.radius
            visible: root.visible
            frostOpacity: Math.max(0.88, Theme.glass.opacity ?? 0.58)
            shadow: 2.0
        }
    }

    contentItem: ColumnLayout {
        spacing: 14

        LabelText {
            text: root.editingUuid.length > 0 ? qsTr("Edit Wi-Fi hotspot") : qsTr("Create Wi-Fi hotspot")
            font.family: Theme.headingFamily
            font.pixelSize: Theme.cardTitleSize
            font.weight: Theme.headingWeight
            Layout.fillWidth: true
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            LabelText { text: qsTr("Profile name"); font.pixelSize: Theme.labelSize; color: Theme.muted }
            ExpressiveField {
                id: nameField
                Layout.fillWidth: true
                enabled: !root.busy
                placeholderText: qsTr("Hotspot")
                maximumLength: 64
                Accessible.name: qsTr("Hotspot profile name")
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            LabelText { text: qsTr("Broadcast SSID"); font.pixelSize: Theme.labelSize; color: Theme.muted }
            ExpressiveField {
                id: ssidField
                Layout.fillWidth: true
                enabled: !root.busy
                placeholderText: qsTr("My-Hotspot")
                maximumLength: 32
                Accessible.name: qsTr("Hotspot SSID")
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                LabelText { text: qsTr("Security"); font.pixelSize: Theme.labelSize; color: Theme.muted }
                LiquidComboBox {
                    Layout.fillWidth: true
                    enabled: !root.busy
                    model: root.securityLabels
                    boundIndex: root.securityIndex
                    Accessible.name: qsTr("Hotspot security")
                    onActivated: idx => root.securityIndex = idx
                }
            }

            ColumnLayout {
                Layout.preferredWidth: 150
                spacing: 4
                LabelText { text: qsTr("Band"); font.pixelSize: Theme.labelSize; color: Theme.muted }
                LiquidComboBox {
                    Layout.fillWidth: true
                    enabled: !root.busy
                    model: root.bandLabels
                    boundIndex: root.bandIndex
                    Accessible.name: qsTr("Hotspot band")
                    onActivated: idx => root.bandIndex = idx
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 6
            LabelText { text: qsTr("Password (8–63 characters)"); font.pixelSize: Theme.labelSize; color: Theme.muted }
            ExpressiveField {
                id: passwordField
                Layout.fillWidth: true
                enabled: !root.busy
                placeholderText: qsTr("8–63 character WPA passphrase")
                maximumLength: 63
                echoMode: root.showPassword ? TextInput.Normal : TextInput.Password
                inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
                Accessible.name: qsTr("Hotspot password")
            }
            RowLayout {
                spacing: 8
                ExpressiveSwitch {
                    checked: root.showPassword
                    enabled: !root.busy
                    Accessible.name: qsTr("Show hotspot password")
                    onToggled: root.showPassword = checked
                }
                LabelText { text: qsTr("Show password"); font.pixelSize: Theme.smallSize; color: Theme.muted }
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
                text: root.awaitingResult ? qsTr("Saving…") : qsTr("Save")
                selected: true
                enabled: !root.busy
                onClicked: {
                    root.errorMessage = "";
                    const name = nameField.text.trim();
                    const ssid = ssidField.text.trim();
                    const secret = passwordField.text;
                    if (!name) {
                        root.errorMessage = qsTr("Profile name is required.");
                        return;
                    }
                    if (!ssid) {
                        root.errorMessage = qsTr("Hotspot SSID is required.");
                        return;
                    }
                    if (secret.length < 8 || secret.length > 63) {
                        root.errorMessage = qsTr("Hotspot password must be between 8 and 63 characters.");
                        return;
                    }
                    const payload = {
                        name: name,
                        ssid: ssid,
                        password: secret,
                        band: root.bandValues[root.bandIndex] || "",
                        security: root.securityValues[root.securityIndex] || "wpa-psk"
                    };
                    if (root.editingUuid.length > 0) payload.uuid = root.editingUuid;
                    passwordField.text = "";
                    root.showPassword = false;
                    root.awaitingResult = true;
                    ShellState.run("networkHotspotSave", payload);
                }
            }
        }
    }
}
