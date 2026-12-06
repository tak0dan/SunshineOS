import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Widgets
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import qs.modules.ii.bar

// Pinned and open applications in the bar, from the same list the dock uses. Click: open or switch. Right-click: pin or unpin.
BarGroup {
    Repeater {
        model: ScriptModel { objectProp: "appId"; values: TaskbarApps.apps.filter(a => a.appId !== "SEPARATOR") }
        RippleButton {
            id: button
            required property var modelData
            property int next: 0
            Layout.alignment: Qt.AlignVCenter
            implicitWidth: 28
            implicitHeight: 28
            buttonRadius: Appearance.rounding.small
            colBackground: modelData.toplevels.some(t => t.activated) ? Appearance.colors.colSecondaryContainer : "transparent"
            onClicked: {
                if (modelData.toplevels.length === 0) { DesktopEntries.heuristicLookup(modelData.appId)?.execute(); return }
                next = (next + 1) % modelData.toplevels.length
                modelData.toplevels[next].activate()
            }
            altAction: () => TaskbarApps.togglePin(button.modelData.appId)
            contentItem: Item {
                IconImage { anchors.centerIn: parent; implicitSize: 20; source: Quickshell.iconPath(AppSearch.guessIcon(button.modelData.appId), "image-missing") }
                Rectangle { visible: button.modelData.toplevels.length > 0; anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter; bottomMargin: -3 }
                    width: 8; height: 2; radius: 1; color: Appearance.colors.colPrimary }
            }
        }
    }
}
