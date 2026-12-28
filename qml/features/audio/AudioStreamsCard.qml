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

    readonly property var sinks: Array.isArray(devices.sinks) ? devices.sinks : []
    readonly property var sources: Array.isArray(devices.sources) ? devices.sources : []
    readonly property var hardwareSources: sources.filter(s => s && !s.isMonitor)
    readonly property var playbackStreams: Array.isArray(devices.streams) ? devices.streams : []
    readonly property var recordingStreams: Array.isArray(devices.recordingStreams) ? devices.recordingStreams : []

    function recordingTargetsFor(sourceId) {
        if (sources.some(s => s && s.id === sourceId && s.isMonitor)) return sources;
        return hardwareSources.length > 0 ? hardwareSources : sources;
    }

    title: qsTr("Application streams")
    description: qsTr("Adjust per-app volume, mute individual streams, and route playback outputs or recording microphones.")

    component StreamRow: Rectangle {
        id: streamCard
        required property var modelData
        required property bool isRecording
        required property var targetDevices

        readonly property string streamId: String(modelData.id || "")
        readonly property bool isMuted: modelData.muted === true
        readonly property int currentVolume: Math.max(
            0,
            Math.min(150, Math.round(Number(modelData.volumePercent !== undefined ? modelData.volumePercent : 100)))
        )
        readonly property string currentTargetId: String((isRecording ? modelData.sourceId : modelData.sinkId) || "")
        readonly property int targetIndex: targetDevices.findIndex(d => d && d.id === currentTargetId)
        readonly property string streamDetail: modelData.detail && modelData.detail !== modelData.title
            ? String(modelData.detail)
            : ""
        readonly property color accentColor: isRecording ? Theme.pink : Theme.accent

        property int pendingVol: -1
        readonly property int displayVolume: streamSlider.pressed || pendingVol >= 0
            ? Math.round(streamSlider.value)
            : currentVolume

        function flushStreamVolume() {
            streamDelay.stop();
            const vol = pendingVol >= 0 ? pendingVol : Math.round(streamSlider.value);
            pendingVol = -1;
            ShellState.run("audioStreamVolume", {
                serverId: root.serverId,
                streamId: streamId,
                volumePercent: Math.max(0, Math.min(150, Math.round(vol)))
            });
        }

        Timer {
            id: streamDelay
            interval: 80
            onTriggered: streamCard.flushStreamVolume()
        }

        Layout.fillWidth: true
        implicitHeight: streamCol.implicitHeight + 20
        radius: Theme.smallRadius
        color: Theme.surfaceContainerHigh
        border.width: 1
        border.color: Theme.border

        ColumnLayout {
            id: streamCol
            anchors.fill: parent
            anchors.margins: 10
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                ShellIcon {
                    name: streamCard.isRecording ? "microphone" : "media"
                    Layout.preferredWidth: 18
                    Layout.preferredHeight: 18
                    color: streamCard.isMuted ? Theme.red : streamCard.accentColor
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2

                    LabelText {
                        text: streamCard.modelData.title || streamCard.streamId
                        font.weight: Theme.subtleEmphasisWeight
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }

                    LabelText {
                        visible: streamCard.streamDetail.length > 0
                        text: streamCard.streamDetail
                        color: Theme.muted
                        font.pixelSize: Theme.labelSize
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }
                }

                LiquidButton {
                    text: streamCard.isMuted ? qsTr("Unmute") : qsTr("Mute")
                    selected: streamCard.isMuted
                    selectionColor: Theme.red
                    enabled: !!root.devices.available
                    onClicked: ShellState.run("audioStreamMute", {
                        serverId: root.serverId,
                        streamId: streamCard.streamId,
                        muted: !streamCard.isMuted
                    })
                }

                LabelText {
                    Layout.preferredWidth: 54
                    horizontalAlignment: Text.AlignRight
                    text: streamCard.isMuted ? qsTr("Muted") : streamCard.displayVolume + "%"
                    color: streamCard.isMuted ? Theme.red : Theme.text
                    font.family: Theme.monoFamily
                    font.pixelSize: Theme.labelSize
                    font.weight: Theme.emphasisWeight
                    font.features: ({ "tnum": 1 })
                }
            }

            LiquidSlider {
                id: streamSlider
                Layout.fillWidth: true
                implicitHeight: 28
                from: 0
                to: 150
                stepSize: 1
                enabled: !!root.devices.available
                opacity: streamCard.isMuted ? 0.55 : 1
                palette.highlight: streamCard.isMuted ? Theme.muted : streamCard.accentColor
                Accessible.name: (streamCard.modelData.title || streamCard.streamId) + " volume"
                onMoved: {
                    streamCard.pendingVol = Math.round(value);
                    if (!streamDelay.running) streamDelay.start();
                }
                onPressedChanged: {
                    if (!pressed && (streamCard.pendingVol >= 0 || Math.round(value) !== streamCard.currentVolume)) {
                        streamCard.pendingVol = Math.round(value);
                        streamCard.flushStreamVolume();
                    }
                }
            }

            Binding {
                target: streamSlider
                property: "value"
                value: streamCard.currentVolume
                when: !streamSlider.pressed && streamCard.pendingVol < 0
                restoreMode: Binding.RestoreNone
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                LabelText {
                    text: streamCard.isRecording ? qsTr("Input") : qsTr("Output")
                    color: Theme.muted
                    font.pixelSize: Theme.labelSize
                }

                LiquidComboBox {
                    Layout.fillWidth: true
                    model: streamCard.targetDevices.length > 0
                        ? streamCard.targetDevices.map(d => d.title || d.name || d.id)
                        : [qsTr("Default")]
                    boundIndex: streamCard.targetDevices.length > 0 ? Math.max(0, streamCard.targetIndex) : 0
                    enabled: !!root.devices.available && !root.busy && streamCard.targetDevices.length > 0
                    Accessible.name: (streamCard.modelData.title || streamCard.streamId) + (streamCard.isRecording ? " input source" : " output sink")
                    onActivated: index => {
                        const target = streamCard.targetDevices[index];
                        if (!target || target.id === streamCard.currentTargetId) return;
                        if (streamCard.isRecording) {
                            ShellState.run("audioRecordRoute", {
                                serverId: root.serverId,
                                streamId: streamCard.streamId,
                                sourceId: target.id
                            });
                        } else {
                            ShellState.run("audioRoute", {
                                serverId: root.serverId,
                                streamId: streamCard.streamId,
                                sinkId: target.id
                            });
                        }
                    }
                }
            }
        }
    }

    LabelText {
        text: qsTr("Playback apps")
        font.pixelSize: Theme.subheadingSize
        font.weight: Theme.emphasisWeight
        color: Theme.muted
    }

    Repeater {
        model: root.playbackStreams
        delegate: StreamRow {
            isRecording: false
            targetDevices: root.sinks
        }
    }

    LabelText {
        visible: root.playbackStreams.length === 0
        text: qsTr("No active playback streams")
        color: Theme.muted
        font.pixelSize: Theme.smallSize
        wrapMode: Text.Wrap
        Layout.fillWidth: true
    }

    LabelText {
        text: qsTr("Recording apps")
        font.pixelSize: Theme.subheadingSize
        font.weight: Theme.emphasisWeight
        color: Theme.muted
    }

    Repeater {
        model: root.recordingStreams
        delegate: StreamRow {
            isRecording: true
            targetDevices: root.recordingTargetsFor(String(modelData.sourceId || ""))
        }
    }

    LabelText {
        visible: root.recordingStreams.length === 0
        text: qsTr("No apps are currently recording")
        color: Theme.muted
        font.pixelSize: Theme.smallSize
        wrapMode: Text.Wrap
        Layout.fillWidth: true
    }
}
