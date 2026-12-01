import QtQuick 2.15

// Button without QtQuick.Controls. Focus is moved by Main.qml (Tab chain).
Rectangle {
    id: btn
    property string label: ""
    property real s: 1
    property bool primary: false
    property bool selected: false
    property string fontFamily: Qt.application.font.family
    property int fontSize: 19
    signal clicked()

    implicitWidth: Math.round(caption.implicitWidth + 40 * s)
    implicitHeight: Math.round(52 * s)
    radius: Math.round(12 * s)
    opacity: enabled ? 1 : 0.45
    color: primary ? (area.pressed ? "#e0801f" : (area.containsMouse || activeFocus ? "#ffb061" : "#ff9e3d"))
                   : (area.pressed ? "#50ffc98a" : (area.containsMouse || activeFocus || selected ? "#30ffc98a" : "#c0140f1c"))
    border.width: activeFocus ? Math.max(2, Math.round(2.5 * s)) : 1
    border.color: activeFocus ? (primary ? "#fdf0dc" : "#ffc98a") : "#55ffc98a"
    Behavior on color { ColorAnimation { duration: 120 } }

    function activate() { if (enabled) clicked() }
    Keys.onReturnPressed: activate()
    Keys.onEnterPressed: activate()
    Keys.onSpacePressed: activate()

    Text {
        id: caption
        anchors.centerIn: parent
        text: btn.label
        textFormat: Text.PlainText
        color: btn.primary ? "#2a1a0e" : "#fdf0dc"
        font.family: btn.fontFamily
        font.pixelSize: Math.round(btn.fontSize * btn.s)
        font.bold: btn.primary
    }
    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: { btn.forceActiveFocus(); btn.activate() }
    }
}
