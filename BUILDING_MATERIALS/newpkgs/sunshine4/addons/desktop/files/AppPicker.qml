import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Widgets
import qs.services
import qs.modules.common
import qs.modules.common.widgets

// Choose an application, searched with end-4's own app search.
Card {
    id: picker
    required property string screenName
    property bool shown: false
    signal chosen(string appId)
    anchors.centerIn: parent
    width: 420
    height: Math.min(480, parent.height - 120)
    visible: opacity > 0
    opacity: shown ? 1 : 0
    scale: shown ? 1 : 0.95
    Behavior on opacity { animation: Appearance.animation.elementMoveFast.numberAnimation.createObject(this) }
    Behavior on scale { animation: Appearance.animation.elementMoveFast.numberAnimation.createObject(this) }

    readonly property var matches: !shown ? [] : (field.text === "" ? Array.from(AppSearch.list).sort((a, b) => a.name.localeCompare(b.name)) : AppSearch.fuzzyQuery(field.text))
    function open() { field.text = ""; shown = true; focusLater.restart() }
    function close() { shown = false }
    Timer { id: focusLater; interval: 60; onTriggered: field.forceActiveFocus() }
    function take(entry) { if (entry) { chosen(entry.id); close() } }

    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10
        RowLayout {
            ToolbarTextField {
                id: field
                Layout.fillWidth: true
                Layout.fillHeight: false
                implicitHeight: 40
                placeholderText: Translation.tr("Search applications")
                onAccepted: picker.take(picker.matches[0])
                Keys.onEscapePressed: picker.close()
            }
            RippleButton {
                implicitWidth: 34; implicitHeight: 34; buttonRadius: Appearance.rounding.full
                onClicked: picker.close()
                contentItem: MaterialSymbol { text: "close"; horizontalAlignment: Text.AlignHCenter; iconSize: Appearance.font.pixelSize.larger; color: Appearance.colors.colOnLayer0 }
            }
        }
        StyledListView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: picker.matches
            delegate: RippleButton {
                required property var modelData
                width: ListView.view.width
                implicitHeight: 40
                buttonRadius: Appearance.rounding.small
                colBackground: "transparent"
                onClicked: picker.take(modelData)
                contentItem: RowLayout {
                    spacing: 10
                    IconImage { Layout.leftMargin: 4; implicitSize: 26; source: Quickshell.iconPath(modelData.icon, "application-x-executable") }
                    StyledText { Layout.fillWidth: true; text: modelData.name; elide: Text.ElideRight; color: Appearance.colors.colOnLayer0 }
                }
            }
        }
    }
}
