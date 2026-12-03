import QtQuick
import QtQuick.Layouts
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.weather

// end-4's own bar parts, arranged the way you chose.
Item {
    id: bar
    required property var screen
    required property real shortened
    readonly property var cfg: Config.options.sunshineTaskbar.bar

    // scrolling on the free space keeps end-4's habit: brightness on the left, volume on the right
    FocusedScrollMouseArea {
        anchors { left: parent.left; right: middle.left; top: parent.top; bottom: parent.bottom }
        onScrollDown: Brightness.decreaseBrightness()
        onScrollUp: Brightness.increaseBrightness()
        onPressed: GlobalStates.sidebarLeftOpen = !GlobalStates.sidebarLeftOpen
    }
    FocusedScrollMouseArea {
        anchors { left: middle.right; right: parent.right; top: parent.top; bottom: parent.bottom }
        onScrollDown: Audio.decrementVolume()
        onScrollUp: Audio.incrementVolume()
        onPressed: GlobalStates.sidebarRightOpen = !GlobalStates.sidebarRightOpen
    }

    // end-4 puts these side by side in one pill; neighbours of this kind share a pill here too
    readonly property var pilled: ["resources", "media", "clock", "utils", "battery"]
    function segments(list) {
        const out = []
        for (const id of list) {
            const last = out[out.length - 1]
            if (last && last.pill && pilled.includes(id)) last.ids.push(id)
            else out.push({ pill: pilled.includes(id), ids: [id] })
        }
        return out
    }
    // end-4 gives the two pills beside the workspaces one fixed width, which keeps the workspaces in the middle
    readonly property real sideWidth: shortened === 2 ? Appearance.sizes.barCenterSideModuleWidthHellaShortened : shortened === 1 ? Appearance.sizes.barCenterSideModuleWidthShortened : Appearance.sizes.barCenterSideModuleWidth

    component Segment: Item {
        id: segment
        required property var modelData
        property bool centred: false
        readonly property bool pill: modelData.pill
        readonly property bool fixed: pill && centred && modelData.ids.some(i => i === "media" || i === "clock")
        implicitWidth: pill ? (fixed ? bar.sideWidth : group.implicitWidth) : single.implicitWidth
        implicitHeight: Appearance.sizes.baseBarHeight
        Layout.fillHeight: true
        Layout.fillWidth: !pill && (modelData.ids[0] === "spacer" || modelData.ids[0] === "window")
        BarGroup {
            id: group
            visible: segment.pill
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width
            Repeater { model: segment.pill ? segment.modelData.ids : []; Part {} }
        }
        RowLayout {
            id: single
            anchors.fill: parent
            Repeater { model: segment.pill ? [] : segment.modelData.ids; Part {} }
        }
    }

    component Part: Loader {
        required property string modelData
        Layout.fillHeight: true
        Layout.alignment: Qt.AlignVCenter
        Layout.fillWidth: modelData === "spacer" || modelData === "window" || modelData === "media" || modelData === "clock"
        // a part says itself whether it has something to show (reading item.visible here would hide it for ever)
        visible: item !== null && (item.s4show ?? true)
        sourceComponent: ({ sidebar: sidebarPart, window: windowPart, apps: appsPart, resources: resourcesPart, media: mediaPart, files: filesPart,
                            workspaces: workspacesPart, clock: clockPart, utils: utilsPart, battery: batteryPart, tray: trayPart, weather: weatherPart,
                            indicators: indicatorsPart, spacer: spacerPart })[modelData] || null
    }

    RowLayout {
        anchors { left: parent.left; leftMargin: Appearance.rounding.screenRounding; right: middle.left; rightMargin: 8; top: parent.top; bottom: parent.bottom }
        spacing: 6
        clip: true
        Repeater { model: bar.segments(Array.from(bar.cfg.left)); Segment {} }
        Item { Layout.fillWidth: true; visible: !Array.from(bar.cfg.left).some(m => m === "window" || m === "spacer") }
    }
    RowLayout {
        id: middle
        anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; bottom: parent.bottom }
        spacing: 4
        Repeater { model: bar.segments(Array.from(bar.cfg.center)); Segment { centred: true } }
    }
    RowLayout {
        anchors { left: middle.right; leftMargin: 8; right: parent.right; rightMargin: Appearance.rounding.screenRounding; top: parent.top; bottom: parent.bottom }
        spacing: 5
        layoutDirection: Qt.RightToLeft      // like end-4: the outermost part always stays on screen
        Repeater { model: bar.segments(Array.from(bar.cfg.right)).reverse(); Segment {} }
        Item { Layout.fillWidth: true; visible: !Array.from(bar.cfg.right).includes("spacer") }
    }

    Component { id: spacerPart; Item {} }
    Component { id: sidebarPart; Item { implicitWidth: b.implicitWidth; LeftSidebarButton { id: b; anchors.centerIn: parent } } }
    Component { id: windowPart; ActiveWindow {} }
    Component { id: resourcesPart; Resources { alwaysShowAllResources: bar.shortened === 2 } }
    Component { id: mediaPart; Media { readonly property bool s4show: bar.shortened < 2 } }
    Component {
        id: filesPart
        BarGroup {
            // not part of end-4 itself: only shells that have the config-files popup show this button
            readonly property bool s4show: GlobalStates.configFilesOpen !== undefined
            CircleUtilButton {
                Layout.alignment: Qt.AlignVCenter
                onClicked: GlobalStates.configFilesOpen = !GlobalStates.configFilesOpen
                MaterialSymbol { horizontalAlignment: Qt.AlignHCenter; text: "description"; fill: GlobalStates.configFilesOpen === true ? 1 : 0; iconSize: Appearance.font.pixelSize.large; color: Appearance.colors.colOnLayer2 }
            }
        }
    }
    Component { id: workspacesPart; BarGroup { padding: ws.widgetPadding ?? 5; Workspaces { id: ws; Layout.fillHeight: true } } }
    Component {
        id: clockPart
        ClockWidget {
            showDate: Config.options.bar.verbose && bar.shortened < 2
            MouseArea { anchors.fill: parent; z: -1; onPressed: GlobalStates.sidebarRightOpen = !GlobalStates.sidebarRightOpen }
        }
    }
    Component { id: utilsPart; UtilButtons { readonly property bool s4show: Config.options.bar.verbose && bar.shortened === 0 } }
    Component { id: batteryPart; BatteryIndicator { readonly property bool s4show: Battery.available && bar.shortened < 2 } }
    Component { id: trayPart; SysTray { readonly property bool s4show: bar.shortened === 0; invertSide: Config.options.bar.bottom } }
    Component { id: weatherPart; BarGroup { readonly property bool s4show: Config.options.bar.weather.enable; WeatherBar {} } }
    Component { id: appsPart; BarApps {} }
    Component { id: indicatorsPart; Indicators {} }
}
