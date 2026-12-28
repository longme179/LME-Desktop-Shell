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
    property string selectedUuid: ""

    readonly property var store: ShellState.networkProfiles || ({
        available: false,
        systemEditorAvailable: false,
        devices: [],
        profiles: [],
        error: ""
    })
    readonly property var profiles: Array.isArray(store.profiles) ? store.profiles : []
    readonly property var devices: Array.isArray(store.devices) ? store.devices : []
    readonly property var selectedProfile: profiles.find(p => p && p.uuid === selectedUuid) || null
    readonly property bool busy: !!ShellState.pendingActions.networkProfilesInspect
        || !!ShellState.pendingActions.networkProfileSave
        || !!ShellState.pendingActions.networkProfileDelete
        || !!ShellState.pendingActions.networkJoinHidden
        || !!ShellState.pendingActions.networkHotspotSave
        || !!ShellState.pendingActions.networkWifiSecret
        || !!ShellState.pendingActions.networkProfileConnect
        || !!ShellState.pendingActions.networkProfileDisconnect

    function applyTarget() {
        const target = pageTarget || (ShellState.demo ? ShellState.settingsTarget : "");
        if (target && profiles.some(p => p && p.uuid === target)) {
            selectedUuid = target;
            return;
        }
        if (selectedUuid && !profiles.some(p => p && p.uuid === selectedUuid)) {
            selectedUuid = "";
        }
    }

    onPresentedChanged: {
        if (presented) {
            ShellState.run("networkProfilesInspect");
            applyTarget();
        } else {
            ShellState.run("networkWifiSecretClear");
        }
    }
    onPageTargetChanged: applyTarget()
    onProfilesChanged: applyTarget()
    Component.onCompleted: {
        if (presented) ShellState.run("networkProfilesInspect");
        applyTarget();
    }
    Component.onDestruction: ShellState.run("networkWifiSecretClear")

    Connections {
        target: ShellState
        function onLastResultChanged() {
            const res = ShellState.lastResult;
            if (!res || res.pending || !res.ok || !res.uuid) return;
            if (res.action === "networkJoinHidden" || res.action === "networkHotspotSave") {
                root.selectedUuid = String(res.uuid);
            }
        }
        function onSettingsTargetChanged() {
            if (ShellState.demo) root.applyTarget();
        }
    }

    Flow {
        Layout.fillWidth: true
        spacing: 10

        LiquidButton {
            text: ShellState.pendingActions.networkProfilesInspect ? qsTr("Refreshing…") : qsTr("Refresh")
            enabled: !root.busy
            onClicked: ShellState.run("networkProfilesInspect")
        }
        LiquidButton {
            text: qsTr("Join hidden Wi-Fi…")
            enabled: !root.busy
            onClicked: hiddenDialog.openForm()
        }
        LiquidButton {
            text: qsTr("Create hotspot…")
            enabled: !root.busy
            onClicked: hotspotDialog.openCreate()
        }
    }

    Rectangle {
        visible: !!(root.store.error && root.store.error.length)
        Layout.fillWidth: true
        implicitHeight: errLabel.implicitHeight + 20
        radius: Theme.smallRadius
        color: Theme.alpha(Theme.red, 0.14)
        border.width: 1
        border.color: Theme.alpha(Theme.red, 0.45)

        LabelText {
            id: errLabel
            anchors.fill: parent
            anchors.margins: 10
            text: root.store.error || ""
            color: Theme.red
            font.pixelSize: Theme.smallSize
            wrapMode: Text.Wrap
        }
    }

    NetworkProfileEditorCard {
        visible: root.selectedProfile !== null
        profile: root.selectedProfile
        busy: root.busy
        onEditHotspotRequested: prof => hotspotDialog.openEdit(prof)
        onCloseRequested: {
            root.selectedUuid = "";
            ShellState.run("networkWifiSecretClear");
        }
    }

    NetworkWifiShareCard {
        visible: root.selectedProfile !== null
            && (root.selectedProfile.kind === "wifi" || root.selectedProfile.kind === "hotspot")
        profile: root.selectedProfile
        busy: root.busy
    }

    NetworkProfilesCard {
        profiles: root.profiles
        selectedUuid: root.selectedUuid
        busy: root.busy
        onSelectRequested: uuid => root.selectedUuid = uuid
    }

    RowLayout {
        visible: root.store.systemEditorAvailable === true
        Layout.fillWidth: true

        Item { Layout.fillWidth: true }
        LiquidButton {
            flat: true
            text: qsTr("Open system network editor…")
            onClicked: ShellState.run("openSettings", {target: "network"})
        }
    }

    NetworkHiddenWifiDialog {
        id: hiddenDialog
        devices: root.devices
        busy: root.busy
    }

    NetworkHotspotDialog {
        id: hotspotDialog
        busy: root.busy
    }
}
