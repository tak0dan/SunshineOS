import QtQuick
import Quickshell
import Quickshell.Widgets
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions

// One icon or widget on the grid.
Item {
    id: item
    required property var thing
    required property Item desk
    required property Item marker
    readonly property bool widget: thing.type === "widget"
    readonly property var entry: thing.type === "app" ? DesktopEntries.byId(thing.app) : null
    readonly property var kinds: ({ calendar: "CalendarCard.qml", system: "SystemCard.qml", note: "NoteCard.qml", media: "MediaCard.qml" })
    property bool dragging: false

    readonly property real homeX: desk.originX + thing.col * desk.cell
    readonly property real homeY: desk.originY + thing.row * desk.cell
    x: homeX
    y: homeY
    width: thing.w * desk.cell
    height: thing.h * desk.cell
    z: dragging ? 15 : (widget ? 1 : 2)
    scale: dragging ? 1.04 : 1
    Behavior on x { enabled: !item.dragging; animation: Appearance.animation.elementMove.numberAnimation.createObject(this) }
    Behavior on y { enabled: !item.dragging; animation: Appearance.animation.elementMove.numberAnimation.createObject(this) }
    Behavior on scale { animation: Appearance.animation.elementMoveFast.numberAnimation.createObject(this) }

    // widgets: a card around end-4 styled content
    Card {
        visible: item.widget
        anchors.fill: parent
        anchors.margins: 6
        Loader {
            id: body
            anchors.fill: parent
            anchors.margins: 12
            Component.onCompleted: if (item.widget && item.kinds[item.thing.widget]) setSource(Qt.resolvedUrl(item.kinds[item.thing.widget]), { thing: item.thing, desk: item.desk })
        }
    }
    // icons: only a soft highlight under the pointer
    Rectangle {
        visible: !item.widget
        anchors.fill: parent
        anchors.margins: 4
        radius: Appearance.rounding.normal
        color: area.containsMouse || item.dragging ? ColorUtils.transparentize(Appearance.colors.colLayer0, 0.35) : "transparent"
    }
    Column {
        visible: !item.widget
        anchors.centerIn: parent
        width: parent.width - 14
        spacing: 6
        IconImage {
            anchors.horizontalCenter: parent.horizontalCenter
            implicitSize: Math.round(item.desk.cell * 0.46)
            source: item.thing.type === "app" ? Quickshell.iconPath(item.entry ? item.entry.icon : AppSearch.guessIcon(item.thing.app), "application-x-executable")
                  : item.thing.type === "file" ? Quickshell.iconPath(item.thing.dir ? "folder" : (item.thing.name.endsWith(".desktop") ? "application-x-executable" : "text-x-generic"), "text-x-generic") : ""
        }
        StyledText {
            width: parent.width
            text: item.thing.type === "app" ? (item.entry ? item.entry.name : item.thing.app) : (item.thing.name || "")
            color: "#ffffff"
            style: Text.Outline
            styleColor: "#80000000"
            font.pixelSize: Appearance.font.pixelSize.smaller
            horizontalAlignment: Text.AlignHCenter
            elide: Text.ElideRight
            wrapMode: Text.Wrap
            maximumLineCount: 2
        }
    }

    // icons move from anywhere; widgets by their top edge, so their content stays usable
    MouseArea {
        id: area
        width: parent.width
        height: item.widget ? 22 : parent.height
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: item.dragging ? Qt.ClosedHandCursor : (item.widget ? Qt.OpenHandCursor : Qt.PointingHandCursor)
        property point grab
        property bool held: false
        onPressed: mouse => {
            if (mouse.button === Qt.RightButton) { const p = mapToItem(item.desk, mouse.x, mouse.y); item.desk.openMenu(p.x, p.y, item.thing); return }
            held = true
            grab = Qt.point(mouse.x, mouse.y)
        }
        onPositionChanged: mouse => {
            if (!held) return
            if (!item.dragging && Math.abs(mouse.x - grab.x) + Math.abs(mouse.y - grab.y) < 10) return
            item.dragging = true
            item.desk.moving = true
            const p = mapToItem(item.desk, mouse.x, mouse.y)
            item.x = p.x - grab.x; item.y = p.y - grab.y
            const at = item.desk.cellAt(item.x + item.desk.cell / 2, item.y + item.desk.cell / 2)
            const c = Math.max(0, Math.min(item.desk.cols - item.thing.w, at.col)), r = Math.max(0, Math.min(item.desk.rows - item.thing.h, at.row))
            item.marker.x = item.desk.originX + c * item.desk.cell + 4
            item.marker.y = item.desk.originY + r * item.desk.cell + 4
            item.marker.width = item.thing.w * item.desk.cell - 8
            item.marker.height = item.thing.h * item.desk.cell - 8
            const hit = item.desk.things.filter(o => o.id !== item.thing.id && item.desk.overlaps(c, r, item.thing.w, item.thing.h, o))
            item.marker.ok = hit.length === 0 || (hit.length === 1 && item.thing.w * item.thing.h === 1 && hit[0].w * hit[0].h === 1)
        }
        onReleased: {
            held = false
            if (!item.dragging) return
            const at = item.desk.cellAt(item.x + item.desk.cell / 2, item.y + item.desk.cell / 2)
            item.dragging = false
            item.desk.moving = false
            const moved = item.desk.place(item.thing, at.col, at.row)
            item.x = Qt.binding(() => item.homeX); item.y = Qt.binding(() => item.homeY)
        }
        onDoubleClicked: mouse => { if (mouse.button === Qt.LeftButton && !item.widget) item.desk.open(item.thing) }
    }
    Rectangle {
        visible: item.widget && (area.containsMouse || item.dragging)
        anchors.horizontalCenter: parent.horizontalCenter
        y: 11; width: 36; height: 4; radius: 2
        color: Appearance.colors.colSubtext
    }
}
