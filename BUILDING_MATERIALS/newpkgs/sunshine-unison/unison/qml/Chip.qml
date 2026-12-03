import QtQuick
import "."

// A program. Drag it onto a stack (from the palette it is added, from a stack it moves).
Rectangle {
    id: root
    property var program: ({ id: "", name: "", color: "#9aa0b5", installed: true })
    property string source: ""
    property bool removable: false
    property var stage
    signal removed()
    implicitHeight: 30
    implicitWidth: row.implicitWidth + 22
    radius: 15
    color: area.containsMouse ? Theme.glassStrong : Theme.glass
    border.width: 1
    border.color: Qt.alpha(program.color, 0.55)
    opacity: program.installed ? 1 : 0.55
    scale: area.containsMouse ? 1.04 : 1
    Behavior on scale { NumberAnimation { duration: Theme.quick; easing.type: Easing.OutCubic } }
    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        preventStealing: true
        cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
        property point start
        property bool dragging: false
        onPressed: mouse => { start = Qt.point(mouse.x, mouse.y); dragging = false }
        onPositionChanged: mouse => {
            if (!pressed) return
            if (!dragging && Math.abs(mouse.x - start.x) + Math.abs(mouse.y - start.y) > 8) { dragging = true; root.stage.beginChipDrag(root.program, root.source) }
            if (dragging) { const p = mapToItem(root.stage, mouse.x, mouse.y); root.stage.moveChipDrag(p.x, p.y) }
        }
        onReleased: if (dragging) { dragging = false; root.stage.endChipDrag() }
        onCanceled: if (dragging) { dragging = false; root.stage.cancelChipDrag() }
    }
    Row {
        id: row
        anchors.centerIn: parent
        spacing: 7
        Rectangle { width: 8; height: 8; radius: 4; color: root.program.color; anchors.verticalCenter: parent.verticalCenter }
        Text { text: root.program.name; color: Theme.text; font.pixelSize: 12; font.weight: Font.Medium }
        Text {
            visible: root.removable
            text: "✕"; color: closer.containsMouse ? Theme.danger : Theme.faint; font.pixelSize: 11
            anchors.verticalCenter: parent.verticalCenter
            MouseArea { id: closer; anchors.fill: parent; anchors.margins: -5; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.removed() }
        }
    }
}
