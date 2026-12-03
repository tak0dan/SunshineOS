import QtQuick
import "."

Rectangle {
    id: root
    property bool checked: false
    signal toggled(bool value)
    implicitWidth: 44
    implicitHeight: 24
    radius: 12
    color: checked ? Theme.accent : "#30ffffff"
    border.width: 1
    border.color: Theme.edge
    Behavior on color { ColorAnimation { duration: Theme.quick } }
    Rectangle {
        width: 18; height: 18; radius: 9; y: 3
        x: root.checked ? root.width - width - 3 : 3
        color: "#fffaf5"
        Behavior on x { NumberAnimation { duration: Theme.smooth; easing.type: Easing.OutBack } }
    }
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.toggled(!root.checked) }
}
