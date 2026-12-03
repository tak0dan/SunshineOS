import QtQuick
import qs.modules.common
import qs.modules.common.widgets

// The surface everything of ours sits on: end-4's own layer colour, border, rounding and shadow.
Item {
    id: root
    property real radius: Appearance.rounding.large
    default property alias content: inside.data
    StyledRectangularShadow { target: face }
    Rectangle {
        id: face
        anchors.fill: parent
        radius: root.radius
        color: Appearance.colors.colLayer0
        border.width: 1
        border.color: Appearance.colors.colLayer0Border
    }
    Item { id: inside; anchors.fill: parent }
}
