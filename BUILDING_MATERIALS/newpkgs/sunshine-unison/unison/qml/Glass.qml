import QtQuick
import "."

// A pane of frosted glass: tinted fill, bright top edge, soft layered shadow.
Item {
    id: root
    property color tint: Theme.pane
    property real radius: Theme.radius
    property bool lifted: false
    default property alias content: inner.data

    Repeater {
        model: 4
        Rectangle {
            required property int index
            anchors.fill: parent
            anchors.margins: -(index + 1) * (root.lifted ? 4 : 2)
            anchors.topMargin: anchors.margins + (root.lifted ? 8 : 4)
            anchors.bottomMargin: anchors.margins - (root.lifted ? 8 : 4)
            radius: root.radius + (index + 1) * 3
            color: "#000000"
            opacity: (root.lifted ? 0.07 : 0.045) - index * 0.009
        }
    }
    Rectangle { anchors.fill: parent; radius: root.radius; color: root.tint }
    Rectangle {
        anchors.fill: parent
        radius: root.radius
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#1cffffff" }
            GradientStop { position: 0.35; color: "#08ffffff" }
            GradientStop { position: 1.0; color: "#03ffffff" }
        }
        border.width: 1
        border.color: Theme.edge
    }
    Item { id: inner; anchors.fill: parent }
}
