import QtQuick
import "."

Rectangle {
    id: root
    property alias text: label.text
    property bool primary: false
    signal clicked()
    implicitWidth: label.implicitWidth + 34
    implicitHeight: 36
    radius: height / 2
    opacity: enabled ? 1 : 0.4
    color: primary ? Theme.accent : (area.containsMouse ? Theme.glassStrong : Theme.glass)
    border.width: primary ? 0 : 1
    border.color: Theme.edge
    scale: area.pressed ? 0.96 : (area.containsMouse ? 1.025 : 1)
    Behavior on scale { NumberAnimation { duration: Theme.quick; easing.type: Easing.OutBack } }
    Behavior on color { ColorAnimation { duration: Theme.quick } }
    Text { id: label; anchors.centerIn: parent; color: root.primary ? Theme.ink : Theme.text; font.pixelSize: 13; font.weight: Font.DemiBold }
    MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.clicked() }
}
