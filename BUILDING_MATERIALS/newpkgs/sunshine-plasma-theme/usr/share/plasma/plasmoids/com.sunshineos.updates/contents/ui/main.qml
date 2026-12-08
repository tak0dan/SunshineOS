// Sunshine updates: a small icon for the taskbar. Red dot = package updates; download arrow = distro update, Sunshine repository
// (themes, configs, tools) update, or more than 50 packages. The popup lists what is pending and starts the update.
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as P5Support

PlasmoidItem {
    id: root
    property int packages: 0
    property int sunshine: 0
    property bool distro: false
    property string release: ""
    property string st: "none"
    readonly property string stateCmd: "cat \"${XDG_CACHE_HOME:-$HOME/.cache}/sunshine/update-state.json\" 2>/dev/null"

    toolTipMainText: st === "none" ? "System is up to date" : (st === "arrow" ? "Important updates are available" : packages + " package updates")
    toolTipSubText: "Click to see details"
    Plasmoid.icon: "system-software-update"
    Plasmoid.status: PlasmaCore.Types.ActiveStatus

    function apply(text) {
        try {
            var d = JSON.parse(text)
            packages = d.packages; sunshine = d.sunshine; distro = d.distro; release = d.release; st = d.state
        } catch (e) { }
    }
    P5Support.DataSource {
        id: reader
        engine: "executable"
        onNewData: (source, data) => { if (source === root.stateCmd) root.apply(String(data["stdout"])); disconnectSource(source) }
    }
    P5Support.DataSource {
        id: runner
        engine: "executable"
        onNewData: (source, data) => { disconnectSource(source); reader.connectSource(root.stateCmd) }
    }
    Timer { interval: 60000; running: true; repeat: true; triggeredOnStart: true; onTriggered: reader.connectSource(root.stateCmd) }
    Timer { interval: 120000; running: true; onTriggered: runner.connectSource("/usr/local/bin/sunshine-update-check --quiet") }

    compactRepresentation: Item {
        Layout.minimumWidth: Kirigami.Units.iconSizes.medium + Kirigami.Units.smallSpacing
        Layout.preferredWidth: Layout.minimumWidth
        Kirigami.Icon { id: ic; anchors.centerIn: parent; width: Kirigami.Units.iconSizes.smallMedium; height: width; source: "system-software-update"; isMask: false }
        // red dot at the right
        Rectangle {
            visible: root.st === "dot"
            width: 9; height: 9; radius: 5; color: "#e5484d"; border.width: 1; border.color: "#17121a"
            anchors.right: ic.right; anchors.top: ic.top; anchors.rightMargin: -3; anchors.topMargin: -2
        }
        // download arrow badge (like another distro's update widget)
        Rectangle {
            visible: root.st === "arrow"
            width: 14; height: 14; radius: 7; color: "#f5a442"; border.width: 1; border.color: "#17121a"
            anchors.right: ic.right; anchors.top: ic.top; anchors.rightMargin: -5; anchors.topMargin: -4
            Kirigami.Icon { anchors.centerIn: parent; width: 10; height: 10; source: "go-down-symbolic"; isMask: true; color: "#2a1a0e" }
        }
        MouseArea { anchors.fill: parent; onClicked: root.expanded = !root.expanded }
    }

    fullRepresentation: ColumnLayout {
        Layout.minimumWidth: Kirigami.Units.gridUnit * 18
        Layout.preferredWidth: Kirigami.Units.gridUnit * 18
        spacing: Kirigami.Units.largeSpacing
        // colours come from the Plasma theme, so the popup stays readable with any colour scheme
        PlasmaComponents.Label { text: root.st === "none" ? "Everything is up to date ☀" : "Updates are available"; font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.3; font.bold: true; Layout.margins: 8 }
        PlasmaComponents.Label { text: "Packages: " + root.packages; Layout.leftMargin: 8 }
        PlasmaComponents.Label { visible: root.sunshine > 0; text: "Sunshine themes, configs and tools: " + root.sunshine + " update(s)"; color: Kirigami.Theme.neutralTextColor; Layout.leftMargin: 8; Layout.fillWidth: true; wrapMode: Text.Wrap }
        PlasmaComponents.Label { visible: root.distro; text: "A new Sunshine OS release is available" + (root.release ? " (" + root.release + ")" : ""); color: Kirigami.Theme.neutralTextColor; Layout.leftMargin: 8; Layout.fillWidth: true; wrapMode: Text.Wrap }
        RowLayout {
            Layout.margins: 8
            PlasmaComponents.Button { Layout.fillWidth: true; text: "Update now"; icon.name: "system-software-update"
                onClicked: { runner.connectSource("/usr/local/bin/sunshine-update"); root.expanded = false } }
            PlasmaComponents.Button { Layout.fillWidth: true; text: "Check again"; icon.name: "view-refresh"
                onClicked: runner.connectSource("/usr/local/bin/sunshine-update-check --quiet") }
        }
    }
}
