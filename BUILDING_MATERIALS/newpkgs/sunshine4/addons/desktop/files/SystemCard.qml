import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.widgets

// Processor, memory and swap from end-4's resource service.
Item {
    property var thing
    property Item desk
    Component.onCompleted: ResourceUsage.ensureRunning?.()
    RowLayout {
        anchors.centerIn: parent
        spacing: 18
        Repeater {
            model: [{ name: "CPU", symbol: "planner_review", key: "cpuUsage" }, { name: "RAM", symbol: "memory", key: "memoryUsedPercentage" }, { name: "Swap", symbol: "swap_horiz", key: "swapUsedPercentage" }]
            ColumnLayout {
                required property var modelData
                readonly property real value: Math.max(0, Math.min(1, ResourceUsage[modelData.key] || 0))
                spacing: 6
                CircularProgress {
                    Layout.alignment: Qt.AlignHCenter
                    implicitSize: 64
                    lineWidth: 6
                    value: parent.value
                    colPrimary: parent.value > 0.9 ? Appearance.m3colors.m3error : Appearance.colors.colPrimary
                    MaterialSymbol { anchors.centerIn: parent; text: modelData.symbol; iconSize: Appearance.font.pixelSize.larger; color: Appearance.colors.colOnLayer0 }
                }
                StyledText { Layout.alignment: Qt.AlignHCenter; text: modelData.name + "  " + Math.round(parent.value * 100) + "%"; color: Appearance.colors.colOnLayer0; font.pixelSize: Appearance.font.pixelSize.smaller }
            }
        }
    }
}
