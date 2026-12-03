import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.widgets

// The widgets menu: end-4's own widgets are switches (never copies); the others can be added any number of times.
Card {
    id: panel
    required property Item desk
    property bool shown: false
    width: 340
    height: Math.min(column.implicitHeight + 28, desk.height - desk.topSpace - 20)
    y: desk.topSpace
    x: shown ? desk.width - width - 12 : desk.width + 20
    visible: x < desk.width
    Behavior on x { animation: Appearance.animation.elementMove.numberAnimation.createObject(this) }

    readonly property var extras: [
        { widget: "calendar", name: Translation.tr("Calendar"), symbol: "calendar_month", w: 4, h: 4 },
        { widget: "system", name: Translation.tr("System monitor"), symbol: "monitoring", w: 3, h: 2 },
        { widget: "note", name: Translation.tr("Note"), symbol: "sticky_note_2", w: 3, h: 3 },
        { widget: "media", name: Translation.tr("Media player"), symbol: "music_note", w: 4, h: 2 }
    ]

    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }
    StyledFlickable {
        anchors.fill: parent
        anchors.margins: 14
        contentHeight: column.implicitHeight
        clip: true
        ColumnLayout {
            id: column
            width: parent.width
            spacing: 4
            RowLayout {
                StyledText { Layout.fillWidth: true; text: Translation.tr("Widgets"); font.pixelSize: Appearance.font.pixelSize.larger; font.weight: Font.Medium; color: Appearance.colors.colOnLayer0 }
                RippleButton {
                    implicitWidth: 30; implicitHeight: 30; buttonRadius: Appearance.rounding.full
                    onClicked: panel.shown = false
                    contentItem: MaterialSymbol { text: "close"; horizontalAlignment: Text.AlignHCenter; iconSize: Appearance.font.pixelSize.large; color: Appearance.colors.colOnLayer0 }
                }
            }
            StyledText { text: Translation.tr("From end-4"); color: Appearance.colors.colSubtext; font.pixelSize: Appearance.font.pixelSize.smaller }
            MenuRow { symbol: "schedule"; label: Translation.tr("Clock"); ticky: true; ticked: Config.options.background.widgets.clock.enable; onClicked: Config.options.background.widgets.clock.enable = !Config.options.background.widgets.clock.enable }
            MenuRow {
                visible: Config.options.background.widgets.clock.enable
                symbol: "drag_pan"; label: Translation.tr("    Place the clock myself"); ticky: true
                ticked: Config.options.background.widgets.clock.placementStrategy === "free"
                onClicked: Config.options.background.widgets.clock.placementStrategy = ticked ? "leastBusy" : "free"
            }
            MenuRow { symbol: "partly_cloudy_day"; label: Translation.tr("Weather"); ticky: true; ticked: Config.options.background.widgets.weather.enable; onClicked: Config.options.background.widgets.weather.enable = !Config.options.background.widgets.weather.enable }
            StyledText { Layout.topMargin: 8; text: Translation.tr("More (click to add, drag them by their top edge)"); color: Appearance.colors.colSubtext; font.pixelSize: Appearance.font.pixelSize.smaller }
            Repeater {
                model: panel.extras
                MenuRow {
                    required property var modelData
                    symbol: modelData.symbol
                    label: modelData.name
                    onClicked: panel.desk.add({ type: "widget", widget: modelData.widget, w: modelData.w, h: modelData.h }, -1, -1)
                }
            }
        }
    }
}
