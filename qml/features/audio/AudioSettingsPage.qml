pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import "../../components"
import "../../services"
import "../../theme"

ColumnLayout {
    id: root
    spacing: 20

    property bool presented: false
    property string pageTarget: ""
    signal navigateRequested(string pageId)

    readonly property var devices: ShellState.audioDevices || ({
        available: false,
        serverId: "",
        server: "",
        cards: [],
        sinks: [],
        sources: [],
        streams: [],
        recordingStreams: [],
        error: "",
        stale: false
    })
    readonly property string serverId: devices.serverId || ""
    readonly property bool busy: ["audioDevicesRefresh", "audioPort", "audioProfile", "audioRoute", "audioRecordRoute", "audioDefault"]
        .some(action => !!ShellState.pendingActions[action])

    function refresh() {
        if (!ShellState.demo && ShellState.backendReady && !ShellState.pendingActions.audioDevicesRefresh) {
            ShellState.run("audioDevicesRefresh");
        }
    }

    Component.onCompleted: if (presented) refresh()
    onPresentedChanged: if (presented) refresh()

    Connections {
        target: ShellState
        function onBackendReadyChanged() {
            if (root.presented && ShellState.backendReady) root.refresh();
        }
    }

    Flow {
        Layout.fillWidth: true
        spacing: 10

        LiquidButton {
            objectName: "audioSettingsRefresh"
            text: ShellState.pendingActions.audioDevicesRefresh ? qsTr("Refreshing…") : qsTr("Refresh")
            enabled: !root.busy
            onClicked: ShellState.run("audioDevicesRefresh")
        }

        LiquidButton {
            objectName: "audioSettingsEqualizer"
            text: qsTr("Equalizer settings")
            enabled: ShellState.settingsPageAvailable("equalizer")
            onClicked: root.navigateRequested("equalizer")
        }
    }

    Rectangle {
        visible: !!(root.devices.error && root.devices.error.length)
        Layout.fillWidth: true
        implicitHeight: errLabel.implicitHeight + 20
        radius: Theme.smallRadius
        color: Theme.alpha(Theme.red, 0.14)
        border.width: 1
        border.color: Theme.alpha(Theme.red, 0.45)

        LabelText {
            id: errLabel
            objectName: "audioSettingsError"
            anchors.fill: parent
            anchors.margins: 10
            text: root.devices.error || ""
            color: Theme.red
            font.pixelSize: Theme.smallSize
            wrapMode: Text.Wrap
        }
    }

    AudioOutputInputCard {
        devices: root.devices
        serverId: root.serverId
        busy: root.busy
    }

    AudioStreamsCard {
        devices: root.devices
        serverId: root.serverId
        busy: root.busy
    }

    AudioHardwareCard {
        devices: root.devices
        serverId: root.serverId
        busy: root.busy
    }

    RowLayout {
        visible: !ShellState.demo && ShellState.pavucontrolAvailable
        Layout.fillWidth: true

        Item { Layout.fillWidth: true }
        LiquidButton {
            flat: true
            text: qsTr("Open Pavucontrol…")
            onClicked: ShellState.run("openSettings", {target: "audio"})
        }
    }
}
