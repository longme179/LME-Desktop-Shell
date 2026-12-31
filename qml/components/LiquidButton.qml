// REL: qml/theme/Theme.qml, config/glass-material.json – visual roles/tokens must remain coherent.
import QtQuick
import QtQuick.Controls
import "../theme"

Button {
    id: root
    property bool selected: checked
    property bool selectionFill: true
    property color selectionColor: Theme.buttonSelected
    readonly property color targetFill: {
        if (selected) {
            if (!selectionFill) return "transparent";
            if (Theme.claudeStyle && down && Qt.colorEqual(selectionColor, Theme.buttonSelected)) return Theme.pink;
            return selectionColor;
        }
        const base = palette.active.button;
        if (!down && !hovered) return base;
        if (Theme.claudeStyle && base.a === 0) return down ? Theme.buttonPressed : Theme.buttonHover;
        const custom = !Qt.colorEqual(base, Theme.buttonFill);
        if (down) return custom ? Qt.lighter(base, 1.14) : Theme.buttonPressed;
        return custom ? Qt.lighter(base, 1.08) : Theme.buttonHover;
    }
    property bool glassBackground: !flat && (selected || targetFill.a > 0)
    property real cornerRadius: Theme.controlRadius >= 0 ? Theme.controlRadius : height / 2
    readonly property Rectangle plate: background as Rectangle
    implicitWidth: Math.max(36, contentItem.implicitWidth + leftPadding + rightPadding)
    implicitHeight: Math.max(40, Math.ceil(contentItem.implicitHeight) + topPadding + bottomPadding)
    leftPadding: 16
    rightPadding: 16
    topPadding: 7
    bottomPadding: 7
    hoverEnabled: true
    opacity: enabled ? 1 : 0.35
    palette.button: Theme.buttonFill
    palette.buttonText: Theme.buttonText
    font.family: Theme.buttonFamily
    font.pixelSize: Theme.buttonSize
    font.weight: Theme.buttonWeight
    Accessible.name: text
    z: hovered || down ? 1 : 0
    readonly property real scaleTarget: !Theme.animations || flat || Theme.calmControls ? 1 : down ? .98 - Theme.deformation * .3 : hovered ? 1 + Math.min(.012 + Theme.deformation * .2, 4 / Math.max(1, width, height)) : 1
    readonly property real radiusTarget: flat || Theme.calmControls ? cornerRadius : down ? Math.min(cornerRadius, 12) : hovered && Theme.animations ? Math.min(cornerRadius, Math.max(14, height / 2 - 4)) : cornerRadius
    scale: scaleTarget
    Behavior on scale {
        enabled: Theme.animations
        ScaleAnimator {
            duration: Motion.durationFor("spatial", false, 0)
            easing.type: Easing.BezierSpline
            easing.bezierCurve: Theme.spatialCurve
        }
    }
    background: Rectangle {
        id: plateRect
        readonly property bool glassPlatter: Theme.glassStyle && !root.flat && root.glassBackground && !root.selected
        readonly property bool claudeOutline: Theme.claudeStyle && !root.flat && !(root.selected && root.selectionFill)
        readonly property real topInset: Math.min(radius, width / 2)
        readonly property real topSpan: Math.max(0, width - topInset * 2)
        radius: root.radiusTarget
        color: root.targetFill
        border.width: root.visualFocus ? 2 : (glassPlatter || claudeOutline ? 1 : 0)
        border.color: root.visualFocus
            ? Theme.accent
            : glassPlatter
                ? (root.hovered || root.down ? Theme.border : Theme.outlineVariant)
                : claudeOutline
                    ? (root.hovered || root.down ? Theme.alpha(Theme.text, Theme.claudeDark ? 0.16 : 0.18) : Theme.outlineVariant)
                    : Qt.rgba(1, 1, 1, root.hovered || root.down ? 0.24 : 0.14)
        Behavior on color { enabled: Theme.animations && Theme.animationDuration > 0; ColorMotion {} }
        Behavior on radius { enabled: Theme.animations; MotionAnimation {} }
        HoverHandler {
            id: glintHover
            enabled: plateRect.glassPlatter && Theme.glassPointerGlint
        }
        Rectangle {
            visible: plateRect.glassPlatter && plateRect.topSpan > 0
            x: plateRect.topInset
            y: 1
            width: plateRect.topSpan
            height: 1
            color: Theme.glassTopSheen
        }
        Rectangle {
            readonly property real glintWidth: Math.min(plateRect.topSpan, Math.max(36, plateRect.width * 0.48))
            readonly property real pointerX: glintHover.hovered ? glintHover.point.position.x : plateRect.width / 2
            x: plateRect.topInset + Math.max(0, Math.min(plateRect.topSpan - glintWidth, pointerX - plateRect.topInset - glintWidth / 2))
            y: 1
            width: glintWidth
            height: 1
            opacity: plateRect.glassPlatter && Theme.glassPointerGlint && root.hovered ? 1 : 0
            visible: opacity > 0.001 && plateRect.topSpan > 4
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: "transparent" }
                GradientStop { position: 0.5; color: Theme.glassLight ? "#ffffff" : "#70ffffff" }
                GradientStop { position: 1.0; color: "transparent" }
            }
            Behavior on opacity {
                enabled: Theme.animations
                NumberAnimation { duration: 150; easing.type: Easing.OutCubic }
            }
        }
    }
    LiquidFeedback { objectName: "liquidFeedback"; z: -.5; hovered: root.hovered; pressed: root.down; originX: root.pressX; originY: root.pressY; radius: root.plate ? root.plate.radius : root.cornerRadius }
    contentItem: ShellText {
        text: root.text
        textFormat: Text.PlainText
        color: root.selected && root.selectionFill
            ? (Theme.claudeStyle && Qt.colorEqual(root.selectionColor, Theme.buttonSelected) ? Theme.onPrimary : Theme.readableOn(root.selectionColor))
            : root.palette.buttonText
        font: root.font
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
}
