import QtQuick 2.15

// Single line text field with placeholder; rightInset reserves room for a button inside the field.
Rectangle {
    id: field
    property real s: 1
    property string placeholder: ""
    property string fontFamily: Qt.application.font.family
    property real rightInset: 0
    property alias input: edit
    property alias text: edit.text

    implicitHeight: Math.round(58 * s)
    radius: Math.round(12 * s)
    color: "#d0110c18"
    border.width: edit.activeFocus ? Math.max(2, Math.round(2.5 * s)) : 1
    border.color: edit.activeFocus ? "#ffc98a" : "#66ffc98a"
    Behavior on border.color { ColorAnimation { duration: 120 } }

    MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onClicked: edit.forceActiveFocus() }
    Text {
        anchors.fill: edit
        verticalAlignment: Text.AlignVCenter
        visible: edit.text === "" && edit.preeditText === ""
        text: field.placeholder
        textFormat: Text.PlainText
        elide: Text.ElideRight
        color: "#90fdf0dc"
        font: edit.font
    }
    TextInput {
        id: edit
        anchors.fill: parent
        anchors.leftMargin: Math.round(18 * field.s)
        anchors.rightMargin: Math.round(18 * field.s) + field.rightInset
        verticalAlignment: TextInput.AlignVCenter
        clip: true
        color: "#fdf0dc"
        selectionColor: "#ff9e3d"
        selectedTextColor: "#2a1a0e"
        selectByMouse: echoMode === TextInput.Normal
        font.family: field.fontFamily
        font.pixelSize: Math.round(20 * field.s)
        maximumLength: 512
    }
}
