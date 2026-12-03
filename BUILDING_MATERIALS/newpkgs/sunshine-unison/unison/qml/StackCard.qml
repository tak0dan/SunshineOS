import QtQuick
import "."

Item {
    id: card
    property var stack: ({ name: "", enabled: true, members: [], settings: ({}) })
    property int position: 0
    property bool selected: false
    property bool dropTarget: false
    property bool held: grip.pressed
    property var stage
    signal choose()
    signal dragStarted()
    signal dragMoved(real dy)
    signal dragEnded()
    height: column.implicitHeight + 28
    scale: held ? 1.025 : 1
    z: held ? 10 : 0
    Behavior on scale { NumberAnimation { duration: Theme.quick; easing.type: Easing.OutCubic } }
    Behavior on height { NumberAnimation { duration: Theme.smooth; easing.type: Easing.OutCubic } }

    Glass {
        anchors.fill: parent
        radius: 16
        lifted: card.held
        tint: card.dropTarget ? "#66f5a97f" : (card.selected ? "#d02c2436" : "#98161420")
        opacity: card.stack.enabled ? 1 : 0.6
        Behavior on tint { ColorAnimation { duration: Theme.quick } }
    }
    Rectangle {
        anchors.fill: parent; radius: 16; color: "transparent"
        border.width: card.selected || card.dropTarget ? 1.5 : 0
        border.color: Theme.accent
        opacity: 0.85
    }
    MouseArea { anchors.fill: parent; onClicked: card.choose() }
    Column {
        id: column
        x: 14; y: 14; width: parent.width - 28
        spacing: 10
        Item {
            width: parent.width; height: 28
            Item {
                id: handle
                width: 24; height: 28
                Text { anchors.centerIn: parent; text: "⠿"; color: grip.containsMouse || card.held ? Theme.accent : Theme.faint; font.pixelSize: 18 }
                MouseArea {
                    id: grip
                    objectName: "grip"
                    anchors.fill: parent
                    hoverEnabled: true
                    preventStealing: true
                    cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                    property real startY
                    onPressed: mouse => { startY = mapToItem(card.stage, 0, mouse.y).y; card.choose(); card.dragStarted() }
                    onPositionChanged: mouse => { if (pressed) card.dragMoved(mapToItem(card.stage, 0, mouse.y).y - startY) }
                    onReleased: card.dragEnded()
                    onCanceled: card.dragEnded()
                }
            }
            Rectangle {
                id: badge
                x: 28; anchors.verticalCenter: parent.verticalCenter
                width: 22; height: 22; radius: 11
                color: card.position === 0 ? Theme.accent : Theme.glass
                Text { anchors.centerIn: parent; text: card.position + 1; color: card.position === 0 ? Theme.ink : Theme.dim; font.pixelSize: 11; font.bold: true }
            }
            TextInput {
                id: title
                x: 60; width: parent.width - 60 - 82; anchors.verticalCenter: parent.verticalCenter
                text: card.stack.name
                color: Theme.text; selectionColor: Theme.accent
                font.pixelSize: 15; font.weight: Font.DemiBold
                clip: true
                readOnly: !activeFocus
                activeFocusOnPress: false
                onEditingFinished: { focus = false; if (!unison.renameStack(card.stack.name, text)) text = card.stack.name }
                MouseArea {
                    anchors.fill: parent; enabled: !title.activeFocus
                    onClicked: card.choose()
                    onDoubleClicked: { title.forceActiveFocus(); title.selectAll() }
                }
            }
            Toggle {
                anchors.right: remove.left; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter
                scale: 0.85
                checked: card.stack.enabled
                onToggled: value => unison.enableStack(card.stack.name, value)
            }
            Text {
                id: remove
                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                text: "🗙"; font.pixelSize: 12
                color: removeArea.containsMouse ? Theme.danger : Theme.faint
                MouseArea { id: removeArea; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: card.stage.askRemove(card.stack.name) }
            }
        }
        Flow {
            width: parent.width
            spacing: 7
            move: Transition { NumberAnimation { properties: "x,y"; duration: Theme.smooth; easing.type: Easing.OutCubic } }
            add: Transition { NumberAnimation { property: "scale"; from: 0.6; to: 1; duration: Theme.smooth; easing.type: Easing.OutBack } }
            Repeater {
                model: card.stack.members
                Chip {
                    required property string modelData
                    program: card.stage.program(modelData)
                    source: card.stack.name
                    removable: true
                    stage: card.stage
                    onRemoved: unison.removeMember(card.stack.name, modelData)
                }
            }
            Text { visible: card.stack.members.length === 0; text: "Drag programs here"; color: Theme.faint; font.pixelSize: 12; height: 30; verticalAlignment: Text.AlignVCenter }
        }
        Text {
            text: { const n = Object.keys(card.stack.settings).length; return n === 0 ? "Nothing set yet: changes nothing" : n + (n === 1 ? " shared setting" : " shared settings") }
            color: Theme.faint; font.pixelSize: 11
        }
    }
}
