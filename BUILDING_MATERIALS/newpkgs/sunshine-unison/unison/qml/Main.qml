import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
import "."

Window {
    id: win
    width: 1220
    height: 780
    minimumWidth: 940
    minimumHeight: 600
    visible: true
    title: "Sunshine Unison"
    color: "transparent"
    // delegates have a property called "stage" themselves, so they reach the item below through this name
    readonly property Item stageRef: stage

    Item {
        id: stage
        anchors.fill: parent

        property string selected: ""
        property var current: unison.stacks.find(s => s.name === selected)
        property string category: unison.categories[0].id
        property var dragProgram: null
        property string dragSource: ""
        property string hoverStack: ""
        property var order: []
        property string heldName: ""
        property real heldY: 0
        property real heldStart: 0
        property int layoutTick: 0

        function program(id) { return unison.programs.find(p => p.id === id) || { id: id, name: id, color: "#9aa0b5", installed: false } }
        function syncOrder() {
            order = unison.stacks.map(s => s.name)
            if (order.indexOf(selected) < 0) selected = order.length ? order[0] : ""
        }
        function cardByName(name) {
            for (let i = 0; i < cards.count; i++) { const c = cards.itemAt(i); if (c && c.stack.name === name) return c }
            return null
        }
        function slotY(name) {
            let y = 0
            for (const n of order) { if (n === name) return y; const c = cardByName(n); y += (c ? c.height : 0) + 12 }
            return y
        }
        function totalHeight() { let y = 0; for (const n of order) { const c = cardByName(n); y += (c ? c.height : 0) + 12 } return y }

        // dragging a whole stack: the others make room while it moves
        function stackDragStart(name) { heldStart = slotY(name); heldY = heldStart; heldName = name }
        function stackDragMove(dy) {
            if (heldName === "") return
            heldY = heldStart + dy
            const me = cardByName(heldName)
            const centre = heldY + me.height / 2
            const others = order.filter(n => n !== heldName)
            let y = 0, index = others.length
            for (let i = 0; i < others.length; i++) {
                const h = cardByName(others[i]).height
                if (centre < y + h / 2 + 6) { index = i; break }
                y += h + 12
            }
            others.splice(index, 0, heldName)
            if (others.join("\n") !== order.join("\n")) { order = others; layoutTick++ }
        }
        function stackDragEnd() {
            const name = heldName
            if (name === "") return
            const index = order.indexOf(name)
            heldName = ""
            layoutTick++
            settle.name = name; settle.index = index; settle.restart()
        }
        Timer { id: settle; property string name; property int index; interval: Theme.smooth; onTriggered: unison.moveStack(name, index) }

        function beginChipDrag(p, source) { dragProgram = p; dragSource = source }
        function moveChipDrag(x, y) {
            ghost.x = x - ghost.width / 2; ghost.y = y - ghost.height / 2
            let over = ""
            for (let i = 0; i < cards.count; i++) {
                const c = cards.itemAt(i)
                const p = c.mapFromItem(stage, x, y)
                const v = stackView.mapFromItem(stage, x, y)
                if (c.contains(p) && stackView.contains(v)) over = c.stack.name
            }
            hoverStack = over
        }
        function endChipDrag() {
            const p = dragProgram, from = dragSource, to = hoverStack
            cancelChipDrag()
            if (p && to !== "") { selected = to; unison.dropMember(p.id, from, to) }
        }
        function cancelChipDrag() { dragProgram = null; hoverStack = "" }
        function askRemove(name) { confirmRemove.name = name; confirmRemove.open() }

        Component.onCompleted: syncOrder()
        Connections {
            target: unison
            function onChanged() { stage.syncOrder() }
            function onMessage(text, bad) { toast.show(text, bad) }
        }

        // ---------------------------------------------------------- backdrop
        Image {
            anchors.fill: parent
            source: "image://backdrop/wallpaper"
            fillMode: Image.PreserveAspectCrop
            opacity: 0.94
        }
        Repeater {
            model: [{ c: "#f5a97f", x: 0.05, y: 0.75, s: 560, t: 19000 }, { c: "#8aadf4", x: 0.78, y: 0.02, s: 520, t: 23000 }, { c: "#c6a0f6", x: 0.5, y: 0.55, s: 420, t: 29000 }]
            Canvas {
                required property var modelData
                width: modelData.s; height: modelData.s
                x: stage.width * modelData.x - width / 2 + drift
                y: stage.height * modelData.y - height / 2 - drift / 2
                property real drift: 0
                onPaint: {
                    const g = getContext("2d"), r = width / 2
                    const f = g.createRadialGradient(r, r, 0, r, r, r)
                    f.addColorStop(0, Qt.alpha(modelData.c, 0.30)); f.addColorStop(1, Qt.alpha(modelData.c, 0))
                    g.fillStyle = f; g.fillRect(0, 0, width, height)
                }
                SequentialAnimation on drift {
                    loops: Animation.Infinite; running: win.active
                    NumberAnimation { to: 70; duration: modelData.t; easing.type: Easing.InOutSine }
                    NumberAnimation { to: -70; duration: modelData.t; easing.type: Easing.InOutSine }
                }
            }
        }
        Rectangle { anchors.fill: parent; color: "#55100d16" }

        // ---------------------------------------------------------- header
        Item {
            id: header
            x: 24; y: 18; width: parent.width - 48; height: 48
            Column {
                anchors.verticalCenter: parent.verticalCenter
                Text { text: "Unison"; color: Theme.text; font.pixelSize: 24; font.weight: Font.Bold }
                Text { text: "One set of settings for all your desktops"; color: Theme.dim; font.pixelSize: 12 }
            }
            Row {
                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 10
                BusyIndicator { running: unison.busy; visible: running; width: 30; height: 30; anchors.verticalCenter: parent.verticalCenter }
                Pill { text: "↺  Undo last apply"; enabled: unison.canUndo && !unison.busy; onClicked: unison.undo() }
                Pill { objectName: "review"; text: "Review & apply  →"; primary: true; enabled: !unison.busy; onClicked: { sheet.plan = unison.preview(); sheet.open = true } }
            }
        }

        // ---------------------------------------------------------- stacks and programs
        Glass {
            id: sidebar
            x: 24; y: 82; width: 400; height: parent.height - y - 20
            tint: "#8a12101b"
            Item {
                anchors.fill: parent; anchors.margins: 16
                Item {
                    id: sideTitle
                    width: parent.width; height: 36
                    Column {
                        anchors.verticalCenter: parent.verticalCenter
                        Text { text: "Stacks"; color: Theme.text; font.pixelSize: 16; font.weight: Font.DemiBold }
                        Text { text: "Drag ⠿ to rank them: the higher one wins"; color: Theme.faint; font.pixelSize: 11 }
                    }
                    Pill { anchors.right: parent.right; text: "+ New stack"; onClicked: if (unison.addStack("New stack")) stage.selected = stage.order[stage.order.length - 1] }
                }
                Flickable {
                    id: stackView
                    anchors.top: sideTitle.bottom; anchors.topMargin: 12; anchors.bottom: palette.top; anchors.bottomMargin: 12
                    width: parent.width
                    contentHeight: stackArea.height
                    clip: true
                    interactive: stage.heldName === "" && stage.dragProgram === null
                    Item {
                        id: stackArea
                        width: parent.width
                        height: { stage.layoutTick; return stage.totalHeight() }
                        Repeater {
                            id: cards
                            model: unison.stacks
                            onItemAdded: stage.layoutTick++
                            StackCard {
                                required property var modelData
                                x: 2; width: stackArea.width - 4
                                stack: modelData
                                stage: win.stageRef
                                position: stage.order.indexOf(modelData.name)
                                selected: stage.selected === modelData.name
                                dropTarget: stage.hoverStack === modelData.name && stage.dragSource !== modelData.name
                                y: { stage.layoutTick; stage.order; return stage.heldName === modelData.name ? stage.heldY : stage.slotY(modelData.name) }
                                Behavior on y { enabled: stage.heldName !== modelData.name && stage.ready; NumberAnimation { duration: Theme.smooth; easing.type: Easing.OutCubic } }
                                onHeightChanged: stage.layoutTick++
                                onChoose: stage.selected = modelData.name
                                onDragStarted: stage.stackDragStart(modelData.name)
                                onDragMoved: dy => stage.stackDragMove(dy)
                                onDragEnded: stage.stackDragEnd()
                            }
                        }
                    }
                }
                Column {
                    id: palette
                    anchors.bottom: parent.bottom
                    width: parent.width
                    spacing: 8
                    Rectangle { width: parent.width; height: 1; color: Theme.edge }
                    Text { text: "Programs — drag onto a stack"; color: Theme.dim; font.pixelSize: 12; font.weight: Font.Medium }
                    Flow {
                        width: parent.width; spacing: 7
                        Repeater {
                            model: unison.programs
                            Chip { required property var modelData; objectName: "palette:" + modelData.id; program: modelData; stage: win.stageRef }
                        }
                    }
                }
            }
        }
        property bool ready: false
        Timer { interval: 400; running: true; onTriggered: stage.ready = true }

        // ---------------------------------------------------------- settings of the chosen stack
        Glass {
            id: panel
            x: sidebar.x + sidebar.width + 18; y: 82
            width: parent.width - x - 24; height: parent.height - y - 20
            Item {
                anchors.fill: parent; anchors.margins: 18
                Item {
                    id: panelTitle
                    width: parent.width; height: 36
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width - importBox.width - 12; elide: Text.ElideRight
                        text: stage.current ? stage.current.name : "No stack selected"
                        color: Theme.text; font.pixelSize: 19; font.weight: Font.DemiBold
                    }
                    Choice {
                        id: importBox
                        anchors.right: parent.right; width: 230
                        visible: stage.current !== undefined && stage.current.members.length > 0
                        model: visible ? stage.current.members.map(m => stage.program(m).name) : []
                        displayText: "⤓  Copy current settings from…"
                        onActivated: index => unison.importFrom(stage.current.name, stage.current.members[index])
                    }
                }
                Rectangle {
                    id: tabs
                    anchors.top: panelTitle.bottom; anchors.topMargin: 12
                    width: parent.width; height: 40; radius: 20; color: "#30000000"
                    readonly property int index: unison.categories.findIndex(c => c.id === stage.category)
                    readonly property real cell: (width - 8) / unison.categories.length
                    Rectangle {
                        x: 4 + tabs.index * tabs.cell; y: 4; width: tabs.cell; height: 32; radius: 16; color: Theme.glassStrong; border.width: 1; border.color: Theme.edge
                        Behavior on x { NumberAnimation { duration: Theme.smooth; easing.type: Easing.OutCubic } }
                    }
                    Row {
                        x: 4; y: 4
                        Repeater {
                            model: unison.categories
                            Item {
                                required property var modelData
                                width: tabs.cell; height: 32
                                Text { anchors.centerIn: parent; text: parent.modelData.name; color: stage.category === parent.modelData.id ? Theme.text : Theme.faint; font.pixelSize: 12; font.weight: Font.DemiBold; width: parent.width - 8; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight }
                                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { stage.category = parent.modelData.id; list.positionViewAtBeginning(); enter.restart() } }
                            }
                        }
                    }
                }
                ListView {
                    id: list
                    anchors.top: tabs.bottom; anchors.topMargin: 14; anchors.bottom: parent.bottom
                    width: parent.width
                    clip: true
                    visible: stage.current !== undefined
                    boundsBehavior: Flickable.StopAtBounds
                    model: unison.settings.filter(s => s.category === stage.category)
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                    // a change reloads the stacks: rows read them live, so the list keeps its place
                    delegate: SettingRow {
                        required property var modelData
                        width: list.width - 10
                        spec: modelData
                        stack: stage.current
                        stage: win.stageRef
                        visible: stack !== undefined
                    }
                    ParallelAnimation {
                        id: enter
                        NumberAnimation { target: list; property: "opacity"; from: 0; to: 1; duration: Theme.smooth }
                        NumberAnimation { target: list.contentItem; property: "x"; from: 26; to: 0; duration: Theme.smooth; easing.type: Easing.OutCubic }
                    }
                }
                Text { anchors.centerIn: parent; visible: stage.current === undefined; text: "Make a stack to start"; color: Theme.faint; font.pixelSize: 14 }
            }
        }

        // ---------------------------------------------------------- preview sheet
        Item {
            id: sheet
            property bool open: false
            property var plan: ({ changes: [], skipped: [] })
            anchors.fill: parent
            z: 40
            visible: shade.opacity > 0
            Rectangle {
                id: shade
                anchors.fill: parent; color: "#99080610"
                opacity: sheet.open ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: Theme.smooth } }
                MouseArea { anchors.fill: parent; enabled: sheet.open; onClicked: sheet.open = false; onWheel: wheel => wheel.accepted = true }
            }
            Glass {
                width: Math.min(parent.width - 80, 860)
                height: Math.min(parent.height - 90, 560)
                anchors.horizontalCenter: parent.horizontalCenter
                y: sheet.open ? (parent.height - height) / 2 : parent.height + 30
                Behavior on y { NumberAnimation { duration: Theme.smooth + 80; easing.type: Easing.OutCubic } }
                tint: "#f01a1724"
                lifted: true
                MouseArea { anchors.fill: parent }
                Item {
                    anchors.fill: parent; anchors.margins: 22
                    Text { id: sheetTitle; text: sheet.plan.changes.length ? sheet.plan.changes.length + " change(s) to apply" : "Nothing to change"; color: Theme.text; font.pixelSize: 19; font.weight: Font.DemiBold }
                    ListView {
                        anchors.top: sheetTitle.bottom; anchors.topMargin: 14; anchors.bottom: actions.top; anchors.bottomMargin: 14
                        width: parent.width; clip: true; spacing: 6
                        model: sheet.plan.changes.concat(sheet.plan.skipped)
                        ScrollBar.vertical: ScrollBar {}
                        delegate: Rectangle {
                            required property var modelData
                            readonly property bool leftOut: modelData.reason !== undefined
                            width: ListView.view.width - 10; height: 46; radius: 12
                            color: leftOut ? "#10ffffff" : Theme.glass
                            Column {
                                x: 14; anchors.verticalCenter: parent.verticalCenter; width: parent.width * 0.42
                                Text { text: modelData.program + " · " + modelData.label; color: leftOut ? Theme.faint : Theme.text; font.pixelSize: 13; width: parent.width; elide: Text.ElideRight }
                                Text { text: leftOut ? "left out" : "from " + modelData.stack; color: Theme.faint; font.pixelSize: 11 }
                            }
                            Text {
                                anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter
                                width: parent.width * 0.52; horizontalAlignment: Text.AlignRight; elide: Text.ElideMiddle
                                text: leftOut ? modelData.reason : modelData.old + "   →   " + modelData.new
                                color: leftOut ? Theme.faint : Theme.accent2; font.pixelSize: 12
                            }
                        }
                    }
                    Row {
                        id: actions
                        anchors.bottom: parent.bottom; anchors.right: parent.right; spacing: 10
                        Pill { text: "Close"; onClicked: sheet.open = false }
                        Pill { objectName: "confirm"; text: "Apply now"; primary: true; enabled: sheet.plan.changes.length > 0; onClicked: { sheet.open = false; unison.apply() } }
                    }
                    Text { anchors.bottom: parent.bottom; anchors.bottomMargin: 10; text: "You can undo this afterwards."; color: Theme.faint; font.pixelSize: 12 }
                }
            }
            Shortcut { sequence: "Escape"; enabled: sheet.open; onActivated: sheet.open = false }
        }

        Popup {
            id: confirmRemove
            property string name
            anchors.centerIn: parent
            modal: true
            padding: 22
            background: Rectangle { radius: 18; color: "#f51d1a26"; border.width: 1; border.color: Theme.edge }
            Overlay.modal: Rectangle { color: "#80080610" }
            contentItem: Column {
                spacing: 16
                Text { text: "Remove the stack ‘" + confirmRemove.name + "’?"; color: Theme.text; font.pixelSize: 15; font.weight: Font.DemiBold }
                Text { text: "Settings already applied stay as they are."; color: Theme.dim; font.pixelSize: 12 }
                Row {
                    anchors.right: parent.right; spacing: 10
                    Pill { text: "Keep"; onClicked: confirmRemove.close() }
                    Pill { text: "Remove"; primary: true; onClicked: { confirmRemove.close(); unison.removeStack(confirmRemove.name) } }
                }
            }
        }

        Chip {
            id: ghost
            z: 100
            visible: stage.dragProgram !== null
            program: stage.dragProgram || ({ id: "", name: "", color: "#9aa0b5", installed: true })
            color: "#e0322a40"
            scale: visible ? 1.12 : 1
            enabled: false
        }

        Glass {
            id: toast
            z: 90
            property bool shown: false
            property bool bad: false
            function show(text, isBad) { toastText.text = text; bad = isBad; shown = true; hide.restart() }
            width: Math.min(toastText.implicitWidth + 44, parent.width - 60)
            height: 44; radius: 22
            anchors.horizontalCenter: parent.horizontalCenter
            y: shown ? parent.height - 78 : parent.height + 20
            Behavior on y { NumberAnimation { duration: Theme.smooth; easing.type: Easing.OutBack } }
            tint: bad ? "#f06b2f3c" : "#f0262232"
            lifted: true
            opacity: shown ? 1 : 0
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: Theme.quick } }
            Text { id: toastText; anchors.centerIn: parent; width: Math.min(implicitWidth, parent.width - 30); elide: Text.ElideRight; color: Theme.text; font.pixelSize: 13 }
            Timer { id: hide; interval: 4200; onTriggered: toast.shown = false }
        }
    }
}
