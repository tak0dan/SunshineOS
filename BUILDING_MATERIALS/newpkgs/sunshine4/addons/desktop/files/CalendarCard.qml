import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.widgets

// A month calendar in end-4's type and colours.
Item {
    id: root
    property var thing
    property Item desk
    property int offset: 0
    readonly property date today: DateTime.clock.date
    readonly property date month: new Date(today.getFullYear(), today.getMonth() + offset, 1)
    readonly property int lead: (month.getDay() + 6) % 7
    readonly property int days: new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate()
    ColumnLayout {
        anchors.fill: parent
        spacing: 4
        RowLayout {
            Layout.topMargin: 6
            StyledText { Layout.fillWidth: true; text: root.month.toLocaleDateString(Qt.locale(), "MMMM yyyy"); font.pixelSize: Appearance.font.pixelSize.large; font.weight: Font.Medium; color: Appearance.colors.colOnLayer0; MouseArea { anchors.fill: parent; onClicked: root.offset = 0 } }
            Repeater {
                model: [{ s: "chevron_left", d: -1 }, { s: "chevron_right", d: 1 }]
                RippleButton {
                    required property var modelData
                    implicitWidth: 28; implicitHeight: 28; buttonRadius: Appearance.rounding.full
                    onClicked: root.offset += modelData.d
                    contentItem: MaterialSymbol { text: modelData.s; horizontalAlignment: Text.AlignHCenter; iconSize: Appearance.font.pixelSize.large; color: Appearance.colors.colOnLayer0 }
                }
            }
        }
        GridLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            columns: 7
            rowSpacing: 0
            columnSpacing: 0
            uniformCellWidths: true
            uniformCellHeights: true
            Repeater {
                model: 7
                StyledText { required property int index; Layout.fillWidth: true; Layout.fillHeight: true; horizontalAlignment: Text.AlignHCenter; text: Qt.locale().dayName((index + 1) % 7, Locale.ShortFormat).slice(0, 2); color: Appearance.colors.colSubtext; font.pixelSize: Appearance.font.pixelSize.smaller }
            }
            Repeater {
                model: 42
                Item {
                    required property int index
                    readonly property int day: index - root.lead + 1
                    readonly property bool now: root.offset === 0 && day === root.today.getDate()
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Rectangle { visible: parent.now; anchors.centerIn: parent; width: Math.min(parent.width, parent.height); height: width; radius: Appearance.rounding.full; color: Appearance.colors.colPrimary }
                    StyledText { anchors.centerIn: parent; text: parent.day >= 1 && parent.day <= root.days ? parent.day : ""; color: parent.now ? Appearance.colors.colOnPrimary : Appearance.colors.colOnLayer0; font.pixelSize: Appearance.font.pixelSize.small }
                }
            }
        }
    }
}
