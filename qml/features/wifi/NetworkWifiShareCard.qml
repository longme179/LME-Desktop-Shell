pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "../../components"
import "../../services"
import "../../services/WifiQr.js" as WifiQr
import "../../settings"
import "../../theme"

SettingsCard {
    id: root
    required property var profile
    required property bool busy

    property bool showPlain: false
    readonly property string profileUuid: profile ? String(profile.uuid || "") : ""
    readonly property var secret: ShellState.wifiSecretState || ({
        uuid: "",
        ssid: "",
        security: "",
        hidden: false,
        password: "",
        error: ""
    })
    readonly property bool revealed: profileUuid.length > 0 && secret.uuid === profileUuid && !(secret.error && secret.error.length)
    readonly property var qrData: {
        if (!revealed) return null;
        try {
            const ssid = secret.ssid || (profile && profile.wifi && profile.wifi.ssid) || (profile && profile.name) || "";
            const sec = secret.security || (profile && profile.wifi && profile.wifi.security) || "";
            return WifiQr.encodeWifi(ssid, secret.password || "", sec, secret.hidden === true);
        } catch (_) {
            return null;
        }
    }

    title: qsTr("Wi-Fi password & QR sharing")
    description: qsTr("Reveal the saved passphrase or scan a QR code from another device. Secrets clear automatically when you leave.")

    onProfileUuidChanged: {
        showPlain = false;
        if (secret.uuid && secret.uuid !== profileUuid) {
            ShellState.run("networkWifiSecretClear");
        }
    }
    onQrDataChanged: qrCanvas.requestPaint()
    Component.onDestruction: ShellState.run("networkWifiSecretClear")

    RowLayout {
        Layout.fillWidth: true
        spacing: 10

        LiquidButton {
            visible: !root.revealed
            text: ShellState.pendingActions.networkWifiSecret ? qsTr("Loading secret…") : qsTr("Reveal password & QR")
            enabled: !root.busy && root.profileUuid.length > 0
            onClicked: ShellState.run("networkWifiSecret", {uuid: root.profileUuid})
        }

        LiquidButton {
            visible: root.revealed
            text: qsTr("Hide")
            onClicked: {
                root.showPlain = false;
                ShellState.run("networkWifiSecretClear");
            }
        }

        LiquidButton {
            visible: root.revealed && (root.secret.password || "").length > 0
            text: root.showPlain ? qsTr("Mask password") : qsTr("Show password")
            onClicked: root.showPlain = !root.showPlain
        }

        LiquidButton {
            visible: root.revealed && (root.secret.password || "").length > 0
            text: qsTr("Copy password")
            onClicked: ShellState.run("copyText", {text: root.secret.password || ""})
        }
    }

    LabelText {
        visible: root.profileUuid.length > 0 && root.secret.uuid === root.profileUuid && !!(root.secret.error && root.secret.error.length)
        text: root.secret.error || ""
        color: Theme.red
        font.pixelSize: Theme.smallSize
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }

    ColumnLayout {
        visible: root.revealed
        Layout.fillWidth: true
        spacing: 12

        ExpressiveField {
            visible: (root.secret.password || "").length > 0
            Layout.fillWidth: true
            readOnly: true
            text: root.secret.password || ""
            echoMode: root.showPlain ? TextInput.Normal : TextInput.Password
            font.family: Theme.monoFamily
            Accessible.name: qsTr("Saved Wi-Fi password")
        }

        LabelText {
            visible: (root.secret.password || "").length === 0
            text: qsTr("This network has no saved passphrase.")
            color: Theme.muted
            font.pixelSize: Theme.smallSize
        }

        RowLayout {
            visible: root.qrData !== null
            Layout.fillWidth: true
            spacing: 16

            Rectangle {
                implicitWidth: 212
                implicitHeight: 212
                radius: 16
                color: "#ffffff"
                border.width: 1
                border.color: Theme.border

                Canvas {
                    id: qrCanvas
                    anchors.centerIn: parent
                    width: 196
                    height: 196
                    onPaint: {
                        const ctx = getContext("2d");
                        if (!ctx) return;
                        ctx.fillStyle = "#ffffff";
                        ctx.fillRect(0, 0, width, height);
                        const qr = root.qrData;
                        if (!qr || !qr.size || !Array.isArray(qr.modules)) return;
                        const quiet = 4;
                        const total = qr.size + quiet * 2;
                        const cell = Math.max(1, Math.floor(Math.min(width, height) / total));
                        const drawn = cell * total;
                        const offsetX = Math.floor((width - drawn) / 2);
                        const offsetY = Math.floor((height - drawn) / 2);
                        ctx.fillStyle = "#000000";
                        for (let r = 0; r < qr.size; r++) {
                            const rowOff = r * qr.size;
                            for (let c = 0; c < qr.size; c++) {
                                if (qr.modules[rowOff + c] === 1) {
                                    ctx.fillRect(offsetX + (c + quiet) * cell, offsetY + (r + quiet) * cell, cell, cell);
                                }
                            }
                        }
                    }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 6

                LabelText {
                    text: root.secret.ssid || (root.profile ? root.profile.name : "")
                    font.weight: Theme.emphasisWeight
                    font.pixelSize: Theme.subheadingSize
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }

                LabelText {
                    text: qsTr("Scan this QR code with a phone camera to join automatically.")
                    color: Theme.muted
                    font.pixelSize: Theme.smallSize
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }

                LabelText {
                    text: qsTr("Security: %1").arg(root.secret.security || qsTr("Open"))
                    color: Theme.muted
                    font.pixelSize: Theme.labelSize
                }
            }
        }
    }
}
