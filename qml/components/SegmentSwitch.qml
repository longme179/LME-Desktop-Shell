pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import "../theme"

// Adapted from Serpantinum Switch (AGPL-3.0-or-later, third_party/Serpantinum-NOTICE).
Rectangle {
    id: root
    property var options: []
    property int currentIndex: 0
    property real pillHeight: Math.max(30, Theme.buttonSize + 14)
    property color accentColor: Theme.accent
    signal activated(int index)
    implicitWidth: row.implicitWidth + 8
    implicitHeight: pillHeight + 8
    radius: Theme.controlRadius >= 0 ? Theme.controlRadius + 2 : height / 2
    color: Theme.glassStyle || Theme.claudeStyle ? Theme.surfaceContainer : Theme.alpha(Theme.surfaceContainerHigh, 0.5)
    border.width: 1
    border.color: Theme.outlineVariant

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 4

        Repeater {
            model: root.options
            delegate: AbstractButton {
                id: segment
                required property string modelData
                required property int index
                readonly property bool active: root.currentIndex === index
                width: label.implicitWidth + 22
                height: root.pillHeight
                hoverEnabled: true
                Accessible.name: modelData
                Accessible.role: Accessible.PageTab
                Accessible.selected: active
                onClicked: {
                    if (root.currentIndex === segment.index)
                        return;
                    root.activated(segment.index);
                }

                background: Rectangle {
                    radius: Theme.controlRadius >= 0 ? Theme.controlRadius : height / 2
                    color: segment.active
                        ? (Theme.glassStyle
                            ? (Theme.glassLight ? "#ccffffff" : Theme.buttonHover)
                            : Theme.claudeStyle
                                ? (Theme.claudeDark ? Theme.buttonFill : Theme.cardFill)
                                : root.accentColor)
                        : segment.hovered
                            ? (Theme.glassStyle
                                ? (Theme.glassLight ? Theme.alpha("#ffffff", 0.55) : Theme.buttonFill)
                                : Theme.buttonHover)
                            : "transparent"
                    border.width: segment.visualFocus ? 2 : ((Theme.glassStyle || Theme.claudeStyle) && segment.active ? 1 : 0)
                    border.color: segment.visualFocus ? Theme.accent : Theme.outlineVariant
                    Behavior on color { enabled: Theme.animations; ColorMotion {} }
                    Rectangle {
                        visible: Theme.glassStyle && segment.active
                        readonly property real inset: Math.min(parent.radius, parent.width / 2)
                        x: inset
                        y: 1
                        width: Math.max(0, parent.width - inset * 2)
                        height: 1
                        color: Theme.glassTopSheen
                    }
                }

                contentItem: LabelText {
                    id: label
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    text: segment.modelData
                    color: segment.active ? (Theme.glassStyle || Theme.claudeStyle ? Theme.text : Theme.onPrimary) : Theme.muted
                    font.family: Theme.buttonFamily
                    font.pixelSize: Theme.buttonSize
                    font.weight: segment.active ? Theme.strongButtonWeight : Theme.buttonWeight
                    Behavior on color { enabled: Theme.animations; ColorMotion {} }
                }
            }
        }
    }
}
