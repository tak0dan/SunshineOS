import QtQuick
import qs.services
import qs.modules.common
import qs.modules.common.widgets

// A note; it is stored with the widget in end-4's config.json.
Item {
    id: root
    property var thing
    property Item desk
    StyledFlickable {
        id: view
        anchors.fill: parent
        anchors.topMargin: 6
        contentHeight: edit.implicitHeight
        clip: true
        TextEdit {
            id: edit
            width: view.width
            height: Math.max(implicitHeight, view.height)
            wrapMode: TextEdit.Wrap
            renderType: Text.NativeRendering
            color: Appearance.colors.colOnLayer0
            selectionColor: Appearance.colors.colSecondaryContainer
            font.family: Appearance.font.family.main
            font.pixelSize: Appearance.font.pixelSize.normal
            Component.onCompleted: text = root.thing.text || ""
            onActiveFocusChanged: S4State.noteEditOn = activeFocus ? root.desk.screenName : ""
            onTextChanged: if (activeFocus) save.restart()
            Keys.onEscapePressed: focus = false
            StyledText { visible: edit.text === "" && !edit.activeFocus; text: Translation.tr("Click to write…"); color: Appearance.colors.colSubtext }
        }
        MouseArea { anchors.fill: parent; enabled: !edit.activeFocus; cursorShape: Qt.IBeamCursor; onClicked: edit.forceActiveFocus() }
    }
    HoverHandler { onHoveredChanged: S4State.noteHoverOn = hovered ? root.desk.screenName : "" }
    // saved without rebuilding the desktop, so the cursor stays where it is
    Timer { id: save; interval: 700; onTriggered: { const value = edit.text; root.thing.text = value; root.desk.change(root.thing.id, i => i.text = value) } }
}
