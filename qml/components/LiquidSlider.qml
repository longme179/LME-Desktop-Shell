// REL: qml/theme/Theme.qml – slider tokens.
import QtQuick
import QtQuick.Controls
import "../theme"

Slider {
    id: root
    implicitHeight: 36
    implicitWidth: 180
    leftPadding: 7
    rightPadding: 7
    hoverEnabled: true
    opacity: enabled ? 1 : 0.35
    palette.highlight: Theme.sliderFill
    background: Rectangle {
        x: root.leftPadding
        y: root.topPadding + root.availableHeight / 2 - height / 2
        width: root.availableWidth
        height: Theme.claudeStyle ? 4 : Theme.glassStyle ? 6 : 10
        radius: height / 2
        color: Theme.sliderTrack
        border.width: Theme.glassStyle ? 1 : 0
        border.color: Theme.outlineVariant
        Rectangle {
            width: root.visualPosition * parent.width
            height: parent.height
            radius: parent.radius
            color: root.palette.highlight
        }
    }
    handle: Rectangle {
        id: thumb
        readonly property real targetWidth: Theme.claudeStyle
            ? (root.hovered || root.pressed ? 16 : 14)
            : Theme.glassStyle
                ? (root.pressed ? 20 : root.hovered ? 18 : 16)
                : (root.pressed ? 4 : 6)
        readonly property real targetHeight: Theme.claudeStyle
            ? (root.hovered || root.pressed ? 16 : 14)
            : Theme.glassStyle
                ? targetWidth
                : (root.hovered && Theme.animations ? 32 : 28)
        x: root.leftPadding + root.visualPosition * (root.availableWidth - width)
        y: root.topPadding + root.availableHeight / 2 - height / 2
        width: targetWidth
        height: targetHeight
        radius: Theme.claudeStyle || Theme.glassStyle ? width / 2 : 3
        color: Theme.claudeStyle
            ? (Theme.claudeDark ? "#faf9f5" : "#ffffff")
            : Theme.glassStyle
                ? "#ffffff"
                : root.palette.highlight
        border.width: Theme.claudeStyle ? 2 : Theme.glassStyle ? (root.visualFocus ? 2 : 1) : (root.visualFocus ? 2 : 0)
        border.color: Theme.claudeStyle
            ? root.palette.highlight
            : Theme.glassStyle
                ? (root.visualFocus ? Theme.accent : (Theme.glassLight ? Theme.border : Theme.alpha("#0f1722", 0.38)))
                : Theme.text
        Behavior on width { enabled: Theme.animations; MotionAnimation {} }
        Behavior on height { enabled: Theme.animations; MotionAnimation {} }
    }
}
