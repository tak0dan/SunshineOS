import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.widgets

// What is playing, through end-4's media service.
Item {
    property var thing
    property Item desk
    readonly property var player: MprisController.activePlayer
    ColumnLayout {
        anchors.centerIn: parent
        width: parent.width
        spacing: 6
        StyledText { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; text: player?.trackTitle || Translation.tr("Nothing is playing"); font.pixelSize: Appearance.font.pixelSize.large; color: Appearance.colors.colOnLayer0 }
        StyledText { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; visible: text !== ""; text: player?.trackArtist || ""; color: Appearance.colors.colSubtext }
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            visible: player !== null
            spacing: 8
            Repeater {
                model: ["skip_previous", "play_pause", "skip_next"]
                RippleButton {
                    required property string modelData
                    implicitWidth: 40; implicitHeight: 40; buttonRadius: Appearance.rounding.full
                    colBackground: modelData === "play_pause" ? Appearance.colors.colSecondaryContainer : "transparent"
                    onClicked: { if (modelData === "skip_previous") MprisController.previous(); else if (modelData === "skip_next") MprisController.next(); else MprisController.togglePlaying() }
                    contentItem: MaterialSymbol { text: modelData === "play_pause" ? (MprisController.isPlaying ? "pause" : "play_arrow") : modelData; fill: 1; horizontalAlignment: Text.AlignHCenter; iconSize: Appearance.font.pixelSize.hugeass; color: Appearance.colors.colOnLayer0 }
                }
            }
        }
    }
}
