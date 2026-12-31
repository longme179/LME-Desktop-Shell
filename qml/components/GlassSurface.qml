// SPDX-License-Identifier: AGPL-3.0-or-later
// REL: qml/components/shaders/glass.frag(.qsb), qml/theme/Theme.qml – Tier-0 optical glass surface.
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Window
import "../theme"

Item {
    id: root
    objectName: "glassSurface"

    property real radius: 20
    property real topLeftRadius: -1
    property real topRightRadius: -1
    property real bottomLeftRadius: -1
    property real bottomRightRadius: -1
    property real shadow: 0
    property bool allowed: true
    property bool visualHidden: false
    property color tintColor: Theme.glassTint
    property real frostOpacity: Theme.glass.opacity ?? 0.58
    property real rimScale: 1.0
    property real pointerX: -1000
    property real pointerY: -1000
    property bool hovered: false
    property bool hoverGlint: false

    readonly property real pad: shadow > 0 ? Theme.glassShadowPad : 0
    readonly property bool software: GraphicsInfo.api === GraphicsInfo.Software
    readonly property var hostWindow: Window.window
    property var hostPage: null
    property var hostSlide: null
    property bool ready: false
    readonly property bool parked: (!!hostPage && hostPage.pageParked === true)
        || (!!hostSlide && hostSlide.dormant === true && !hostSlide.warmupActive)
    readonly property bool active: allowed
        && Theme.glassStyle
        && visible
        && !parked
        && width > 0
        && height > 0
        && !!hostWindow
        && hostWindow.visible
    readonly property real effTopLeftRadius: topLeftRadius < 0 ? radius : topLeftRadius
    readonly property real effTopRightRadius: topRightRadius < 0 ? radius : topRightRadius
    readonly property real effBottomLeftRadius: bottomLeftRadius < 0 ? radius : bottomLeftRadius
    readonly property real effBottomRightRadius: bottomRightRadius < 0 ? radius : bottomRightRadius

    property real pointerStrength: hovered
        && hoverGlint
        && Theme.glassPointerGlint
        && Theme.animations
        ? 1.0
        : 0.0
    Behavior on pointerStrength {
        enabled: Theme.animations
        NumberAnimation {
            duration: 180
            easing.type: Easing.OutCubic
        }
    }

    function findParkingHosts(item, stopAt) {
        let page = null;
        let slide = null;
        let ancestor = item ? item.parent : null;
        let depth = 0;
        while (ancestor && ancestor !== stopAt && depth < 48) {
            if (!page && ancestor["isPageHostSlot"] === true)
                page = ancestor;
            if (!slide && ancestor["isSlideLoader"] === true)
                slide = ancestor;
            if (page && slide)
                break;
            ancestor = ancestor.parent;
            depth++;
        }
        return {page: page, slide: slide};
    }

    function syncHostContainers() {
        const stop = root.hostWindow ? root.hostWindow.contentItem : null;
        const hosts = findParkingHosts(root, stop);
        if (hosts.page !== hostPage)
            hostPage = hosts.page;
        if (hosts.slide !== hostSlide)
            hostSlide = hosts.slide;
    }

    onParentChanged: if (ready) syncHostContainers()
    onHostWindowChanged: if (ready) syncHostContainers()
    Component.onCompleted: {
        ready = true;
        syncHostContainers();
    }

    Loader {
        anchors.centerIn: parent
        width: root.width + root.pad * 2
        height: root.height + root.pad * 2
        active: root.active
        visible: active && !root.visualHidden
        sourceComponent: root.software ? fallback : optical
    }

    Component {
        id: fallback
        Rectangle {
            anchors.centerIn: parent
            width: root.width
            height: root.height
            radius: root.radius
            topLeftRadius: root.effTopLeftRadius
            topRightRadius: root.effTopRightRadius
            bottomLeftRadius: root.effBottomLeftRadius
            bottomRightRadius: root.effBottomRightRadius
            color: Theme.alpha(
                root.tintColor,
                Math.min(0.92, Math.max(0.20, root.frostOpacity + (Theme.glassDark ? 0.08 : 0.14)))
            )
            border.width: 1
            border.color: Theme.outlineVariant
        }
    }

    Component {
        id: optical
        ShaderEffect {
            anchors.fill: parent
            property vector2d itemSize: Qt.vector2d(width, height)
            property vector4d radii: Qt.vector4d(
                root.effTopLeftRadius,
                root.effTopRightRadius,
                root.effBottomRightRadius,
                root.effBottomLeftRadius
            )
            property color tintColor: root.tintColor
            property real polarity: Theme.glassLight ? 1.0 : 0.0
            property real frostOpacity: root.frostOpacity
            property real rim: (Theme.glass.rim ?? 1.0) * root.rimScale
            property real bevel: Theme.glass.bevel ?? 1.0
            property real sheen: Theme.glass.sheen ?? 0.35
            property real grain: Theme.glass.grain ?? 0.008
            property real glassPad: root.pad
            property real shadowAmt: root.shadow
            property vector2d pointerPos: Qt.vector2d(root.pointerX, root.pointerY)
            property real pointerStrength: root.pointerStrength
            fragmentShader: Qt.resolvedUrl("shaders/glass.frag.qsb")
        }
    }
}
