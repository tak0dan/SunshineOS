import QtQuick
import QtQuick.Controls.Basic
import "."

TextField {
    id: root
    color: Theme.text
    placeholderTextColor: Theme.faint
    selectionColor: Theme.accent
    selectedTextColor: Theme.ink
    font.pixelSize: 13
    leftPadding: 12
    rightPadding: 12
    implicitHeight: 34
    background: Rectangle {
        radius: 10
        color: "#38000000"
        border.width: 1
        border.color: root.activeFocus ? Theme.accent : Theme.edge
        Behavior on border.color { ColorAnimation { duration: Theme.quick } }
    }
}
