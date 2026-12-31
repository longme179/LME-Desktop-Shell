import QtQuick
import QtQuick.Layouts
import "../components"
import "../theme"
Rectangle {
    id: root
    property string title: ""
    property string description: ""
    default property alias content: body.data
    Layout.fillWidth: true
    implicitHeight: column.implicitHeight + Theme.cardPadding * 2
    radius: Theme.cardRadius
    color: Theme.claudeStyle || Theme.glassStyle ? Theme.cardFill : Theme.alpha(Theme.cardFill, 0.78)
    border.width: Theme.claudeStyle || Theme.glassStyle ? 1 : 0
    border.color: Theme.outlineVariant
    Rectangle {
        visible: Theme.glassStyle
        anchors.top: parent.top
        anchors.topMargin: 1
        x: root.radius
        width: Math.max(0, parent.width - root.radius * 2)
        height: 1
        color: Theme.glassTopSheen
    }
    ColumnLayout {
        id: column
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: Theme.cardPadding
        spacing: Theme.cardSpacing
        ColumnLayout {
            visible: root.title.length > 0
            Layout.fillWidth: true; spacing: 6
            LabelText { text: root.title; font.family: Theme.headingFamily; font.pixelSize: Theme.cardTitleSize; font.weight: Theme.headingWeight; Layout.fillWidth: true; wrapMode: Text.Wrap }
            LabelText { visible: text.length > 0; text: root.description; color: Theme.muted; font.pixelSize: Theme.smallSize; Layout.fillWidth: true; wrapMode: Text.Wrap }
        }
        ColumnLayout { id: body; Layout.fillWidth: true; spacing: Theme.cardSpacing }
    }
}
