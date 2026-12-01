import QtQuick 2.15

// Horizontal user cards plus a trailing "Other user" card. currentIndex === users.length means "Other".
Item {
    id: root
    property var users: []
    property real s: 1
    property int currentIndex: 0
    property string fontFamily: Qt.application.font.family
    property alias focusItem: view
    signal chosen(int index)      // selection made by the person (keys, mouse)
    signal accepted()             // move on to the credentials

    readonly property int total: users.length + 1
    readonly property real cardW: Math.round(180 * s)
    readonly property real gap: Math.round(14 * s)
    readonly property real arrowW: Math.round(44 * s)
    readonly property real fullW: total * cardW + (total - 1) * gap
    readonly property bool overflow: fullW > width

    implicitHeight: Math.round(226 * s)

    function select(i) {
        var n = Math.max(0, Math.min(total - 1, i))
        if (n !== currentIndex)
            chosen(n)
    }
    function reveal(animated) {
        if (width <= 0 || view.count === 0)
            return
        var max = Math.max(0, fullW - view.width)
        var x = Math.max(0, Math.min(max, currentIndex * (cardW + gap) + cardW / 2 - view.width / 2))
        scroll.stop()
        if (animated) { scroll.from = view.contentX; scroll.to = x; scroll.start() }
        else view.contentX = x
    }
    onCurrentIndexChanged: reveal(true)
    onUsersChanged: Qt.callLater(reveal, false)
    onWidthChanged: Qt.callLater(reveal, false)
    onSChanged: Qt.callLater(reveal, false)
    Component.onCompleted: Qt.callLater(reveal, false)

    ListView {
        id: view
        objectName: "users"
        anchors.horizontalCenter: parent.horizontalCenter
        width: root.overflow ? root.width - 2 * (root.arrowW + root.gap) : root.fullW
        height: parent.height
        orientation: ListView.Horizontal
        spacing: root.gap
        model: root.total
        clip: true
        interactive: root.overflow
        boundsBehavior: Flickable.StopAtBounds
        cacheBuffer: Math.round(root.cardW * 4)
        keyNavigationEnabled: false

        NumberAnimation { id: scroll; target: view; property: "contentX"; duration: 190; easing.type: Easing.OutCubic }

        Keys.onPressed: function(event) {
            event.accepted = true
            if (event.key === Qt.Key_Left || event.key === Qt.Key_Up) root.select(root.currentIndex - 1)
            else if (event.key === Qt.Key_Right) root.select(root.currentIndex + 1)
            else if (event.key === Qt.Key_Home) root.select(0)
            else if (event.key === Qt.Key_End) root.select(root.total - 1)
            else if (event.key === Qt.Key_PageUp) root.select(root.currentIndex - 5)
            else if (event.key === Qt.Key_PageDown) root.select(root.currentIndex + 5)
            else if (event.key === Qt.Key_Down || event.key === Qt.Key_Return || event.key === Qt.Key_Enter) root.accepted()
            else event.accepted = false
        }

        delegate: Item {
            id: cell
            width: root.cardW
            height: view.height
            readonly property bool other: index >= root.users.length
            readonly property var user: other ? null : root.users[index]
            readonly property bool current: index === root.currentIndex
            readonly property string title: other || !user ? "Other user" : (user.realName || user.name)

            Rectangle {
                anchors.fill: parent
                anchors.margins: Math.round((cell.current ? 3 : 8) * root.s)   // no scale: it breaks corners in software
                radius: Math.round(18 * root.s)
                color: cell.current ? "#38ffc98a" : (hover.containsMouse ? "#20ffc98a" : "#70140f1c")
                border.width: cell.current ? Math.max(2, Math.round((view.activeFocus ? 3 : 1.5) * root.s)) : 1
                border.color: cell.current ? (view.activeFocus ? "#ffc98a" : "#b0ffc98a") : "#30ffc98a"
                Behavior on anchors.margins { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
                Behavior on color { ColorAnimation { duration: 140 } }

                Avatar {
                    id: pic
                    anchors.top: parent.top
                    anchors.topMargin: Math.round((cell.current ? 18 : 13) * root.s)
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: Math.round(108 * root.s)
                    height: width
                    s: root.s
                    fontFamily: root.fontFamily
                    highlighted: cell.current
                    source: cell.user ? cell.user.avatar : ""
                    initial: cell.other ? "+" : String.fromCodePoint(cell.title.codePointAt(0) || 63).toUpperCase()
                }
                Text {
                    id: realName
                    anchors.top: pic.bottom
                    anchors.topMargin: Math.round(14 * root.s)
                    x: Math.round(8 * root.s)
                    width: parent.width - 2 * x
                    horizontalAlignment: Text.AlignHCenter
                    text: cell.title
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    color: "#fdf0dc"
                    font.family: root.fontFamily
                    font.pixelSize: Math.round(20 * root.s)
                    font.weight: Font.DemiBold
                }
                Text {
                    anchors.top: realName.bottom
                    anchors.topMargin: Math.round(3 * root.s)
                    x: realName.x
                    width: realName.width
                    horizontalAlignment: Text.AlignHCenter
                    text: cell.other || !cell.user ? "type a name" : cell.user.name
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    color: "#d0ffc98a"
                    font.family: root.fontFamily
                    font.pixelSize: Math.round(17 * root.s)
                }
            }
            MouseArea {
                id: hover
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: { root.select(index); root.accepted() }
            }
        }
        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.NoButton
            onWheel: function(wheel) {
                var d = wheel.angleDelta.y !== 0 ? wheel.angleDelta.y : wheel.angleDelta.x
                if (d !== 0) root.select(root.currentIndex + (d < 0 ? 1 : -1))
            }
        }
    }

    Repeater {
        model: [-1, 1]
        delegate: PillButton {
            visible: root.overflow
            enabled: root.currentIndex + modelData >= 0 && root.currentIndex + modelData < root.total
            x: modelData < 0 ? 0 : root.width - width
            anchors.verticalCenter: parent.verticalCenter
            width: root.arrowW
            height: Math.round(90 * root.s)
            s: root.s
            fontSize: 28
            fontFamily: root.fontFamily
            label: modelData < 0 ? "<" : ">"
            onClicked: { root.select(root.currentIndex + modelData); view.forceActiveFocus() }
        }
    }
}
