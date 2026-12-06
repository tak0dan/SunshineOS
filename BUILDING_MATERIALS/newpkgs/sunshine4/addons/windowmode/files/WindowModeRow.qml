pragma ComponentBehavior: Bound
import qs.modules.common
import qs.services
import QtQuick
import QtQuick.Layouts

RowLayout {
    id: root
    spacing: 6

    Rectangle {
        implicitWidth: 132
        implicitHeight: 34
        radius: Appearance.rounding.small
        color: Config.options.sunshineWindowMode.tiling ? Appearance.colors.colLayer1 : Appearance.colors.colPrimary
        border.width: 1
        border.color: Appearance.colors.colLayer2

        Text {
            anchors.centerIn: parent
            text: Config.options.sunshineWindowMode.tiling ? "Tiling: On" : "Tiling: Off"
            color: Config.options.sunshineWindowMode.tiling ? Appearance.colors.colOnLayer1 : Appearance.colors.colOnPrimary
            font.family: Appearance.font.family
            font.pixelSize: Appearance.font.pixelSize.small
        }
        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.LeftButton
            onClicked: GlobalStates.sunshineWindowModeController?.setTiling(!Config.options.sunshineWindowMode.tiling)
        }
    }

    Repeater {
        model: {
            try {
                return JSON.parse(Config.options.sunshineWindowMode.minimizedJson || "[]");
            } catch (_) {
                return [];
            }
        }
        delegate: Rectangle {
            required property var modelData
            implicitWidth: Math.min(160, label.implicitWidth + 18)
            implicitHeight: 34
            radius: Appearance.rounding.small
            color: Appearance.colors.colLayer1
            border.width: 1
            border.color: Appearance.colors.colLayer2

            Text {
                id: label
                anchors.centerIn: parent
                width: parent.width - 14
                text: modelData.title || "Minimized window"
                color: Appearance.colors.colOnLayer1
                elide: Text.ElideRight
                font.family: Appearance.font.family
                font.pixelSize: Appearance.font.pixelSize.small
            }
            MouseArea {
                anchors.fill: parent
                acceptedButtons: Qt.LeftButton
                onClicked: GlobalStates.sunshineWindowModeController?.restore(modelData.address)
            }
        }
    }

    Item {
        Layout.fillWidth: true
    }
}
