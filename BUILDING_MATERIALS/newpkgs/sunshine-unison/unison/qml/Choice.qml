import QtQuick
import QtQuick.Controls.Basic
import "."

ComboBox {
    id: root
    implicitHeight: 34
    font.pixelSize: 13
    contentItem: Text { leftPadding: 12; rightPadding: 28; text: root.displayText; color: Theme.text; font: root.font; elide: Text.ElideRight; verticalAlignment: Text.AlignVCenter }
    indicator: Text { x: root.width - 22; anchors.verticalCenter: parent.verticalCenter; text: "⌄"; color: Theme.dim; font.pixelSize: 14 }
    background: Rectangle { radius: 10; color: "#38000000"; border.width: 1; border.color: root.activeFocus ? Theme.accent : Theme.edge }
    delegate: ItemDelegate {
        id: row
        required property string modelData
        required property int index
        width: root.width - 8
        height: 32
        contentItem: Text { text: row.modelData; color: Theme.text; font.pixelSize: 13; elide: Text.ElideRight; verticalAlignment: Text.AlignVCenter }
        background: Rectangle { radius: 8; color: row.hovered || root.highlightedIndex === row.index ? Theme.glassStrong : "transparent" }
    }
    popup: Popup {
        y: root.height + 4
        width: root.width
        padding: 4
        implicitHeight: Math.min(contentItem.implicitHeight + 8, 300)
        contentItem: ListView { clip: true; implicitHeight: contentHeight; model: root.delegateModel; currentIndex: root.highlightedIndex; ScrollIndicator.vertical: ScrollIndicator {} }
        background: Rectangle { radius: 12; color: "#f21d1a26"; border.width: 1; border.color: Theme.edge }
        enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.quick } }
    }
}
