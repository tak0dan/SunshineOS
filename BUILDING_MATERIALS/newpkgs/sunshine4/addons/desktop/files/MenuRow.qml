import QtQuick
import QtQuick.Layouts
import qs.modules.common
import qs.modules.common.widgets

RippleButton {
    id: root
    property string symbol: ""
    property string label: ""
    property bool ticky: false
    property bool ticked: false
    Layout.fillWidth: true
    implicitHeight: 34
    implicitWidth: 250
    buttonRadius: Appearance.rounding.small
    colBackground: "transparent"
    contentItem: RowLayout {
        spacing: 10
        MaterialSymbol { Layout.leftMargin: 4; text: root.symbol; iconSize: Appearance.font.pixelSize.larger; color: Appearance.colors.colOnLayer0 }
        StyledText { Layout.fillWidth: true; text: root.label; color: Appearance.colors.colOnLayer0 }
        MaterialSymbol { Layout.rightMargin: 4; visible: root.ticky; text: root.ticked ? "check_box" : "check_box_outline_blank"; iconSize: Appearance.font.pixelSize.larger; color: root.ticked ? Appearance.colors.colPrimary : Appearance.colors.colSubtext }
    }
}
