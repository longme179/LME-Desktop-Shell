// REL: qml/theme/Theme.qml, qml/components/GlassSurface.qml – role/color/blur semantics.
import QtQuick
import "../theme"

Rectangle {
    id: root
    property string role: "panelFill"
    readonly property bool isGlassFill: true
    property bool allowed: true
    property bool suppressVisual: false
    property bool keepMaterialWarm: false
    property bool opaqueGlass: false
    property real shadow: 0
    property bool hoverGlint: false
    property real pointerX: -1000
    property real pointerY: -1000
    property bool hovered: false
    radius: Theme.radius
    color: suppressVisual || Theme.glassStyle
        ? "transparent"
        : Theme.alpha(Theme.tokenColor(role), Theme.panelOpacity)
    border.width: suppressVisual || Theme.glassStyle ? 0 : 1
    border.color: Theme.outlineVariant
    GlassSurface {
        anchors.fill: parent
        allowed: root.allowed && (!root.suppressVisual || root.keepMaterialWarm)
        visualHidden: root.suppressVisual
        radius: root.radius
        topLeftRadius: root.topLeftRadius
        topRightRadius: root.topRightRadius
        bottomLeftRadius: root.bottomLeftRadius
        bottomRightRadius: root.bottomRightRadius
        shadow: root.shadow
        tintColor: Theme.tokenColor(root.role)
        frostOpacity: root.opaqueGlass ? 0.94 : (Theme.glass.opacity ?? 0.58)
        hoverGlint: root.hoverGlint
        pointerX: root.pointerX
        pointerY: root.pointerY
        hovered: root.hovered
    }
    Rectangle {
        visible: (!root.suppressVisual && !Theme.glassStyle && !Theme.claudeStyle && parent.border.width === 0) || (!root.suppressVisual && Theme.claudeDark)
        readonly property real leftR: parent.topLeftRadius >= 0 ? parent.topLeftRadius : parent.radius
        readonly property real rightR: parent.topRightRadius >= 0 ? parent.topRightRadius : parent.radius
        anchors.top: parent.top
        anchors.topMargin: Theme.claudeDark ? 1 : 0
        x: leftR
        width: Math.max(0, parent.width - leftR - rightR)
        height: 1
        color: Theme.claudeDark ? Theme.alpha("#faf9f5", 0.06) : Theme.alpha(Theme.text, 0.14)
    }
}
