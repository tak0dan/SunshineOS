import QtQuick
import QtQuick.Layouts
import Quickshell
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets

Card {
    id: menu
    required property Item desk
    required property Item picker
    required property Item panel
    property var thing: null
    property bool shown: false
    property point wanted
    radius: Appearance.rounding.normal
    width: rows.implicitWidth + 12
    height: rows.implicitHeight + 12
    x: Math.max(8, Math.min(wanted.x, desk.width - width - 8))
    y: Math.max(desk.topSpace, Math.min(wanted.y, desk.height - height - 8))
    visible: opacity > 0
    opacity: shown ? 1 : 0
    scale: shown ? 1 : 0.95
    transformOrigin: Item.TopLeft
    Behavior on opacity { animation: Appearance.animation.elementMoveFast.numberAnimation.createObject(this) }
    Behavior on scale { animation: Appearance.animation.elementMoveFast.numberAnimation.createObject(this) }

    function open(px, py, t) { thing = t; wanted = Qt.point(px, py); shown = true }
    function close() { shown = false }
    function act(what) { close(); what() }

    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }

    ColumnLayout {
        id: rows
        x: 6; y: 6
        spacing: 1
        // ---- the wallpaper itself
        ColumnLayout {
            visible: menu.thing === null
            spacing: 1
            MenuRow { symbol: "add"; label: Translation.tr("Add application…"); onClicked: menu.act(() => menu.picker.open()) }
            MenuRow { symbol: "widgets"; label: Translation.tr("Widgets…"); onClicked: menu.act(() => menu.panel.shown = true) }
            Rectangle { Layout.fillWidth: true; Layout.margins: 4; implicitHeight: 1; color: Appearance.colors.colOutlineVariant }
            MenuRow { symbol: "grid_view"; label: Translation.tr("Show grid"); ticky: true; ticked: menu.desk.opts.showGrid; onClicked: menu.desk.opts.showGrid = !menu.desk.opts.showGrid }
            MenuRow { symbol: "grid_on"; label: Translation.tr("Snap widgets to grid"); ticky: true; ticked: menu.desk.opts.snap; onClicked: menu.desk.opts.snap = !menu.desk.opts.snap }
            MenuRow { symbol: "folder_open"; label: Translation.tr("Show ~/Desktop files"); ticky: true; ticked: menu.desk.opts.desktopFolder; onClicked: menu.desk.opts.desktopFolder = !menu.desk.opts.desktopFolder }
            Rectangle { Layout.fillWidth: true; Layout.margins: 4; implicitHeight: 1; color: Appearance.colors.colOutlineVariant }
            MenuRow { symbol: "wallpaper"; label: Translation.tr("Change wallpaper…"); onClicked: menu.act(() => GlobalStates.wallpaperSelectorOpen = true) }
            MenuRow { symbol: "terminal"; label: Translation.tr("Open terminal"); onClicked: menu.act(() => Quickshell.execDetached(["bash", "-c", Config.options.apps.terminal])) }
            MenuRow { symbol: "settings"; label: Translation.tr("Settings…"); onClicked: menu.act(() => Quickshell.execDetached(["qs", "-p", Quickshell.shellPath("settings.qml")])) }
        }
        // ---- one thing on it
        ColumnLayout {
            visible: menu.thing !== null
            spacing: 1
            readonly property string kind: menu.thing ? menu.thing.type : ""
            MenuRow { visible: parent.kind !== "widget"; symbol: "open_in_new"; label: Translation.tr("Open"); onClicked: { const t = menu.thing; menu.act(() => menu.desk.open(t)) } }
            MenuRow {
                visible: parent.kind === "app"
                symbol: "keep"
                label: menu.thing && parent.kind === "app" && TaskbarApps.isPinned(menu.thing.app) ? Translation.tr("Unpin from dock") : Translation.tr("Pin to dock")
                onClicked: { const id = menu.thing.app; menu.act(() => TaskbarApps.togglePin(id)) }
            }
            MenuRow { visible: parent.kind === "widget"; symbol: "arrow_range"; label: Translation.tr("Wider"); onClicked: { const t = menu.thing; menu.act(() => menu.desk.resize(t, 1, 0)) } }
            MenuRow { visible: parent.kind === "widget"; symbol: "compress"; label: Translation.tr("Narrower"); onClicked: { const t = menu.thing; menu.act(() => menu.desk.resize(t, -1, 0)) } }
            MenuRow { visible: parent.kind === "widget"; symbol: "height"; label: Translation.tr("Taller"); onClicked: { const t = menu.thing; menu.act(() => menu.desk.resize(t, 0, 1)) } }
            MenuRow { visible: parent.kind === "widget"; symbol: "unfold_less"; label: Translation.tr("Shorter"); onClicked: { const t = menu.thing; menu.act(() => menu.desk.resize(t, 0, -1)) } }
            MenuRow { visible: parent.kind !== "file"; symbol: "delete"; label: Translation.tr("Remove from desktop"); onClicked: { const id = menu.thing.id; menu.act(() => menu.desk.removeThing(id)) } }
        }
    }
}
