import QtQuick
import QtQuick.Layouts
import Qt.labs.folderlistmodel
import Quickshell
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import "grid.js" as Grid

// The desktop on end-4's wallpaper layer: grid, icons, extra widgets, the right-click menu and the widgets panel.
Item {
    id: desk
    required property string screenName
    required property bool primary
    property bool locked: false
    property Item canvas: null      // where end-4 keeps its own widgets

    readonly property var opts: Config.options.sunshine4.desktop
    readonly property int cell: opts.cell
    visible: Config.ready && !locked

    // room for end-4's bar and dock, whichever edge they are on (the taskbar addon can put the dock at the top)
    readonly property bool dockAtTop: Config.options.sunshineTaskbar?.dock.top ?? false
    readonly property int barSpace: Config.options.bar.vertical ? 0 : Appearance.sizes.barHeight
    readonly property int dockSpace: Config.options.dock.enable ? Config.options.dock.height + 12 : 0
    readonly property int topSpace: (Config.options.bar.bottom ? 0 : barSpace) + (dockAtTop ? dockSpace : 0) + 8
    readonly property int bottomSpace: (Config.options.bar.bottom ? barSpace : 0) + (dockAtTop ? 0 : dockSpace) + 8
    readonly property int cols: Math.max(1, Math.floor((width - 16) / cell))
    readonly property int rows: Math.max(1, Math.floor((height - topSpace - bottomSpace) / cell))
    readonly property int originX: Math.floor((width - cols * cell) / 2)
    readonly property int originY: topSpace
    property bool moving: false
    readonly property bool overlayOpen: menu.shown || widgetsPanel.shown || picker.shown
    onOverlayOpenChanged: S4State.menuOn = overlayOpen ? screenName : (S4State.menuOn === screenName ? "" : S4State.menuOn)
    property int refresh: 0

    function mine(item) { return item.screen ? item.screen === screenName : primary }

    FolderListModel {
        id: folder
        folder: "file://" + FileUtils.trimFileProtocol(Directories.home) + "/Desktop"
        showDirs: true
        showHidden: false
        sortField: FolderListModel.Name
        onCountChanged: desk.refresh++
    }

    // application icons and widgets of this screen, then the files of ~/Desktop (first screen, when switched on)
    readonly property var things: {
        refresh
        if (!Config.ready) return []
        const out = Array.from(opts.items).filter(i => mine(i)).map(i => Object.assign({}, i))
        if (primary && opts.desktopFolder) {
            for (let n = 0; n < folder.count; n++) {
                const name = folder.get(n, "fileName")
                // a file with no free place is left out rather than stacked on another icon
                const at = (opts.filePositions || {})[name] || Grid.freeCell(grid, 1, 1, out)
                if (!at) continue
                out.push({ id: "file:" + name, type: "file", name: name, path: folder.get(n, "filePath"), dir: folder.get(n, "fileIsDir"), col: at.col, row: at.row, w: 1, h: 1 })
            }
        }
        return out.map(t => Object.assign(t, Grid.clamp(grid, t)))
    }

    // ------------------------------------------------------------ the grid (arithmetic in grid.js)
    readonly property var grid: ({ cols: cols, rows: rows })
    function overlaps(c, r, w, h, o) { return Grid.overlaps(c, r, w, h, o) }
    function fits(c, r, w, h, list, except) { return Grid.fits(grid, c, r, w, h, list, except) }
    // cells covered by end-4's clock and weather, so that nothing new is put on top of them
    function foreign() {
        const out = []
        for (const child of (canvas ? canvas.children : [])) {
            const widget = child.item
            if (!widget || !child.shown || widget.width < 20 || widget.height < 20) continue
            const x = widget.targetX ?? widget.x, y = widget.targetY ?? widget.y
            const c = Math.floor((x - originX) / cell), r = Math.floor((y - originY) / cell)
            out.push({ id: "end4", col: c, row: r, w: Math.ceil((x - originX + widget.width) / cell) - c, h: Math.ceil((y - originY + widget.height) / cell) - r })
        }
        return out
    }
    function cellAt(x, y) { return { col: Math.max(0, Math.min(cols - 1, Math.floor((x - originX) / cell))), row: Math.max(0, Math.min(rows - 1, Math.floor((y - originY) / cell))) } }

    // ------------------------------------------------------------ changes (stored in end-4's config.json)
    function stored() { return JSON.parse(JSON.stringify(Array.from(opts.items))) }
    function keepFiles() {   // automatically placed files keep their place when something else changes
        const places = JSON.parse(JSON.stringify(opts.filePositions || {}))
        let added = false
        for (const t of things) if (t.type === "file" && !places[t.name]) { places[t.name] = { col: t.col, row: t.row }; added = true }
        if (added) opts.filePositions = places
    }
    // false when there is no free place: nothing is ever put on top of something else
    function add(item, col, row) {
        keepFiles()
        const near = list => Grid.nearestFree(grid, item.w, item.h, Math.max(0, col), Math.max(0, row), list, "")
        const at = near(things.concat(foreign())) || near(things)
        if (!at) {
            Quickshell.execDetached(["notify-send", "-a", "Sunshine Desktop", Translation.tr("There is no room left on the desktop")])
            return false
        }
        const list = stored()
        list.push(Object.assign(item, { id: "s" + Date.now().toString(36) + Math.floor(Math.random() * 999), col: at.col, row: at.row, screen: primary ? "" : screenName }))
        opts.items = list
        return true
    }
    function change(id, edit) { const list = stored(); const found = list.find(i => i.id === id); if (found) { edit(found); opts.items = list } }
    function removeThing(id) { keepFiles(); opts.items = stored().filter(i => i.id !== id) }
    function place(thing, col, row) {
        const moves = Grid.dropMoves(grid, things, thing, col, row)
        if (!moves) return false
        keepFiles()
        const list = stored(), places = JSON.parse(JSON.stringify(opts.filePositions || {}))
        for (const [t, c, r] of moves) {
            if (t.type === "file") places[t.name] = { col: c, row: r }
            else { const i = list.find(x => x.id === t.id); i.col = c; i.row = r }
        }
        opts.filePositions = places
        opts.items = list
        return true
    }
    function resize(thing, dw, dh) {
        const w = Math.max(2, thing.w + dw), h = Math.max(2, thing.h + dh)
        if (fits(thing.col, thing.row, w, h, things, thing.id)) change(thing.id, i => { i.w = w; i.h = h })
    }
    function open(thing) {
        if (thing.type === "app") { const e = DesktopEntries.byId(thing.app); if (e) e.execute() }
        else if (thing.type === "file") Quickshell.execDetached(thing.name.endsWith(".desktop") ? ["gio", "launch", thing.path] : ["xdg-open", thing.path])
    }
    property var menuCell: ({ col: 0, row: 0 })
    function openMenu(x, y, thing) { menuCell = cellAt(x, y); widgetsPanel.shown = false; menu.open(x, y, thing) }

    // right click anywhere on the wallpaper; left clicks pass through to end-4's own widgets underneath
    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.RightButton
        enabled: desk.opts.menu
        onPressed: mouse => desk.openMenu(mouse.x, mouse.y, null)
    }
    // while something of ours is open, a click elsewhere closes it
    MouseArea {
        anchors.fill: parent
        enabled: menu.shown || widgetsPanel.shown
        acceptedButtons: Qt.LeftButton
        onPressed: { menu.close(); widgetsPanel.shown = false }
    }

    Item {
        id: gridLines
        opacity: desk.opts.showGrid || desk.moving ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { animation: Appearance.animation.elementMoveFast.numberAnimation.createObject(this) }
        Repeater {
            model: gridLines.visible ? desk.cols * desk.rows : 0
            Rectangle {
                required property int index
                x: desk.originX + (index % desk.cols) * desk.cell + 4
                y: desk.originY + Math.floor(index / desk.cols) * desk.cell + 4
                width: desk.cell - 8
                height: desk.cell - 8
                radius: Appearance.rounding.normal
                color: "transparent"
                border.width: 1
                border.color: ColorUtils.transparentize(Appearance.colors.colPrimary, 0.7)
            }
        }
    }
    Rectangle {
        id: target
        property bool ok: true
        visible: desk.moving
        radius: Appearance.rounding.normal
        color: ColorUtils.transparentize(ok ? Appearance.colors.colPrimary : Appearance.m3colors.m3error, 0.75)
        border.width: 2
        border.color: ok ? Appearance.colors.colPrimary : Appearance.m3colors.m3error
    }

    Repeater {
        model: ScriptModel { values: desk.things; objectProp: "id" }
        DesktopThing {
            required property var modelData
            thing: modelData
            desk: deskRef
            marker: target
        }
    }
    readonly property Item deskRef: desk

    WidgetsPanel { id: widgetsPanel; desk: desk.deskRef; z: 20 }
    AppPicker {
        id: picker
        screenName: desk.screenName
        z: 30
        onChosen: appId => desk.add({ type: "app", app: appId, w: 1, h: 1 }, desk.menuCell.col, desk.menuCell.row)
    }
    DesktopMenu { id: menu; desk: desk.deskRef; picker: picker; panel: widgetsPanel; z: 40 }
}
