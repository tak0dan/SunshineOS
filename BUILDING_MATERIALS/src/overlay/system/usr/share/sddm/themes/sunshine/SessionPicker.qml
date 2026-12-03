import QtQuick 2.15

// Session button with a scrollable list that opens upwards.
Item {
    id: root
    property var sessions: []
    property int currentIndex: -1
    property real s: 1
    property string fontFamily: Qt.application.font.family
    property alias focusItem: button
    property Item overlay: null          // full-screen item that hosts the list
    readonly property alias open: layer.visible
    signal picked(int index)

    implicitWidth: Math.round(360 * s)
    implicitHeight: Math.round(52 * s)

    function show() {
        if (sessions.length === 0) return
        var at = root.mapToItem(layer.parent, 0, 0)
        popup.x = at.x
        popup.y = at.y - popup.height - Math.round(8 * s)
        layer.visible = true
        list.currentIndex = Math.max(0, currentIndex)
        list.forceLayout()
        list.positionViewAtIndex(list.currentIndex, ListView.Contain)
        list.forceActiveFocus()
    }
    function close(refocus) {
        layer.visible = false
        if (refocus) button.forceActiveFocus()
    }
    function pick(i) {
        if (i >= 0 && i < sessions.length) picked(i)
        close(true)
    }
    onSessionsChanged: if (layer.visible) close(true)
    onWidthChanged: if (layer.visible) close(true)

    PillButton {
        id: button
        objectName: "session"
        anchors.fill: parent
        s: root.s
        fontFamily: root.fontFamily
        label: ""
        selected: layer.visible
        onClicked: layer.visible ? root.close(true) : root.show()
        Text {
            anchors.fill: parent
            anchors.leftMargin: Math.round(18 * root.s)
            anchors.rightMargin: Math.round(18 * root.s)
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
            textFormat: Text.PlainText
            color: root.sessions.length ? "#fdf0dc" : "#ff9a8a"
            font.family: root.fontFamily
            font.pixelSize: Math.round(19 * root.s)
            text: root.currentIndex >= 0 && root.currentIndex < root.sessions.length
                  ? "Session:  " + root.sessions[root.currentIndex].name : "No session installed"
        }
    }

    // The list lives in a full-screen layer: items outside their parent's bounds do not reliably get mouse events.
    Item {
        id: layer
        parent: root.overlay ? root.overlay : root
        anchors.fill: parent
        visible: false

        // Click anywhere else closes the list.
        MouseArea { anchors.fill: parent; onClicked: root.close(true) }

        Rectangle {
            id: popup
            width: root.width
            height: Math.min(6, Math.max(1, root.sessions.length)) * Math.round(48 * root.s) + Math.round(12 * root.s)
            radius: Math.round(14 * root.s)
            color: "#f61a1220"
            border.color: "#ffc98a"
            MouseArea { anchors.fill: parent }

            ListView {
                id: list
                objectName: "sessionlist"
                anchors.fill: parent
                anchors.margins: Math.round(6 * root.s)
                clip: true
                model: root.sessions.length
                boundsBehavior: Flickable.StopAtBounds
                highlightMoveDuration: 0
                keyNavigationEnabled: false
                onActiveFocusChanged: if (!activeFocus) layer.visible = false
                Keys.onPressed: function(event) {
                    event.accepted = true
                    if (event.key === Qt.Key_Up) currentIndex = Math.max(0, currentIndex - 1)
                    else if (event.key === Qt.Key_Down) currentIndex = Math.min(count - 1, currentIndex + 1)
                    else if (event.key === Qt.Key_Home) currentIndex = 0
                    else if (event.key === Qt.Key_End) currentIndex = count - 1
                    else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space) root.pick(currentIndex)
                    else if (event.key === Qt.Key_Escape) root.close(true)
                    else event.accepted = false      // Tab is handled by Main.qml
                }
                delegate: Rectangle {
                    width: list.width
                    height: Math.round(48 * root.s)
                    radius: Math.round(9 * root.s)
                    readonly property bool lit: index === list.currentIndex
                    color: lit ? "#ff9e3d" : (index === root.currentIndex ? "#38ffc98a" : "transparent")
                    Text {
                        anchors.fill: parent
                        anchors.leftMargin: Math.round(14 * root.s)
                        anchors.rightMargin: Math.round(14 * root.s)
                        verticalAlignment: Text.AlignVCenter
                        elide: Text.ElideRight
                        textFormat: Text.PlainText
                        text: index < root.sessions.length ? root.sessions[index].name : ""
                        color: parent.lit ? "#2a1a0e" : "#fdf0dc"
                        font.family: root.fontFamily
                        font.pixelSize: Math.round(19 * root.s)
                    }
                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onPositionChanged: list.currentIndex = index
                        onClicked: root.pick(index)
                    }
                }
            }
            // Scroll position marker for long lists.
            Rectangle {
                visible: list.contentHeight > list.height + 1
                anchors.right: parent.right
                anchors.rightMargin: 2
                width: Math.max(2, Math.round(4 * root.s))
                radius: width / 2
                color: "#90ffc98a"
                y: list.y + list.visibleArea.yPosition * list.height
                height: list.visibleArea.heightRatio * list.height
            }
        }
    }
}
