import QtQuick
import QtQuick.Layouts
import Quickshell
import qs.services
import qs.modules.common
import qs.modules.common.widgets

// The "Sunshine" page of end-4's settings.
ContentPage {
    id: page
    forceWidth: true
    readonly property var desktop: Config.options.sunshine4?.desktop ?? null
    readonly property var dockExtra: Config.options.sunshineTaskbar.dock
    readonly property var barCfg: Config.options.sunshineTaskbar.bar
    readonly property var sections: [{ id: "left", name: Translation.tr("Left") }, { id: "center", name: Translation.tr("Center") }, { id: "right", name: Translation.tr("Right") }]
    readonly property var unused: BarModules.all.filter(m => !sections.some(s => Array.from(barCfg[s.id]).includes(m.id)))

    function edit(section, change) { const list = Array.from(barCfg[section]); change(list); barCfg[section] = list }
    function shift(section, index, by) { edit(section, l => { const to = Math.max(0, Math.min(l.length - 1, index + by)); l.splice(to, 0, l.splice(index, 1)[0]) }) }
    function moveTo(section, index, target) { const id = barCfg[section][index]; edit(section, l => l.splice(index, 1)); if (target) edit(target, l => l.push(id)) }

    component SmallButton: RippleButton {
        id: small
        property string symbol
        property string tip
        implicitWidth: 30; implicitHeight: 30; buttonRadius: Appearance.rounding.full
        opacity: enabled ? 1 : 0.3
        contentItem: MaterialSymbol { text: small.symbol; horizontalAlignment: Text.AlignHCenter; iconSize: Appearance.font.pixelSize.larger; color: Appearance.colors.colOnSecondaryContainer }
        StyledToolTip { text: small.tip }
    }

    ContentSection {
        visible: page.desktop !== null
        icon: "desktop_windows"
        title: Translation.tr("Desktop")
        ConfigSwitch { buttonIcon: "right_click"; text: Translation.tr("Right-click menu on the wallpaper"); checked: page.desktop?.menu ?? false; onCheckedChanged: if (page.desktop) page.desktop.menu = checked }
        ConfigSwitch { buttonIcon: "grid_on"; text: Translation.tr("Snap widgets to the grid"); checked: page.desktop?.snap ?? false; onCheckedChanged: if (page.desktop) page.desktop.snap = checked }
        ConfigSwitch { buttonIcon: "grid_view"; text: Translation.tr("Always show the grid"); checked: page.desktop?.showGrid ?? false; onCheckedChanged: if (page.desktop) page.desktop.showGrid = checked }
        ConfigSwitch { buttonIcon: "folder_open"; text: Translation.tr("Show the files of ~/Desktop"); checked: page.desktop?.desktopFolder ?? false; onCheckedChanged: if (page.desktop) page.desktop.desktopFolder = checked }
        ConfigSpinBox { icon: "aspect_ratio"; text: Translation.tr("Grid cell size"); from: 72; to: 180; stepSize: 4; value: page.desktop?.cell ?? 100; onValueChanged: if (page.desktop) page.desktop.cell = value }
    }

    ContentSection {
        icon: "dock_to_bottom"
        title: Translation.tr("Dock")
        ConfigSwitch { buttonIcon: "visibility"; text: Translation.tr("Dock enabled"); checked: Config.options.dock.enable; onCheckedChanged: Config.options.dock.enable = checked }
        ContentSubsection {
            title: Translation.tr("Edge")
            ConfigSelectionArray {
                currentValue: page.dockExtra.top
                onSelected: value => page.dockExtra.top = value
                options: [{ displayName: Translation.tr("Bottom"), icon: "arrow_downward", value: false }, { displayName: Translation.tr("Top"), icon: "arrow_upward", value: true }]
            }
        }
        ContentSubsection {
            title: Translation.tr("When to show it")
            ConfigSelectionArray {
                currentValue: Config.options.dock.pinnedOnStartup ? 2 : (Config.options.dock.hoverToReveal ? 1 : 0)
                onSelected: value => { Config.options.dock.pinnedOnStartup = value === 2; Config.options.dock.hoverToReveal = value === 1 }
                options: [{ displayName: Translation.tr("Empty workspace"), icon: "crop_square", value: 0 }, { displayName: Translation.tr("Also on hover"), icon: "pan_tool_alt", value: 1 }, { displayName: Translation.tr("Pinned from start"), icon: "keep", value: 2 }]
            }
        }
        ConfigSpinBox { icon: "height"; text: Translation.tr("Dock height"); from: 44; to: 100; stepSize: 2; value: Config.options.dock.height; onValueChanged: Config.options.dock.height = value }
        ConfigSwitch { buttonIcon: "drag_indicator"; text: Translation.tr("Drag pinned apps to reorder them"); checked: page.dockExtra.reorder; onCheckedChanged: page.dockExtra.reorder = checked }
    }

    ContentSection {
        icon: "toast"
        title: Translation.tr("Top bar layout")
        ConfigSwitch { buttonIcon: "tune"; text: Translation.tr("Arrange the bar myself"); checked: page.barCfg.custom; onCheckedChanged: page.barCfg.custom = checked }
        NoticeBox { Layout.fillWidth: true; visible: Config.options.bar.vertical; text: Translation.tr("The arrangement applies to the horizontal bar. Your bar is vertical now.") }
        Repeater {
            model: page.barCfg.custom ? page.sections : []
            ContentSubsection {
                id: sectionBox
                required property var modelData
                required property int index
                title: modelData.name
                Repeater {
                    model: Array.from(page.barCfg[sectionBox.modelData.id])
                    RowLayout {
                        id: line
                        required property string modelData
                        required property int index
                        readonly property string section: sectionBox.modelData.id
                        readonly property int order: sectionBox.index
                        Layout.fillWidth: true
                        MaterialSymbol { Layout.leftMargin: 8; text: BarModules.info(line.modelData).icon; iconSize: Appearance.font.pixelSize.larger; color: Appearance.colors.colOnSecondaryContainer }
                        StyledText { Layout.fillWidth: true; text: Translation.tr(BarModules.info(line.modelData).name); color: Appearance.colors.colOnSecondaryContainer }
                        SmallButton { symbol: "keyboard_arrow_up"; tip: Translation.tr("Earlier"); enabled: line.index > 0; onClicked: page.shift(line.section, line.index, -1) }
                        SmallButton { symbol: "keyboard_arrow_down"; tip: Translation.tr("Later"); enabled: line.index < page.barCfg[line.section].length - 1; onClicked: page.shift(line.section, line.index, 1) }
                        SmallButton { symbol: "keyboard_double_arrow_left"; tip: Translation.tr("To the section before"); enabled: line.order > 0; onClicked: page.moveTo(line.section, line.index, page.sections[line.order - 1].id) }
                        SmallButton { symbol: "keyboard_double_arrow_right"; tip: Translation.tr("To the next section"); enabled: line.order < 2; onClicked: page.moveTo(line.section, line.index, page.sections[line.order + 1].id) }
                        SmallButton { symbol: "visibility_off"; tip: Translation.tr("Take off the bar"); onClicked: page.moveTo(line.section, line.index, "") }
                    }
                }
            }
        }
        ContentSubsection {
            visible: page.barCfg.custom && page.unused.length > 0
            title: Translation.tr("Not on the bar (click to add on the right)")
            ConfigSelectionArray {
                currentValue: null
                onSelected: value => page.edit("right", l => l.unshift(value))
                options: page.unused.map(m => ({ displayName: Translation.tr(m.name), icon: m.icon, value: m.id }))
            }
        }
        RippleButtonWithIcon {
            visible: page.barCfg.custom
            materialIcon: "restart_alt"
            mainText: Translation.tr("Back to end-4's order")
            onClicked: { page.barCfg.left = ["sidebar", "window"]; page.barCfg.center = ["resources", "media", "files", "workspaces", "clock", "utils", "battery"]; page.barCfg.right = ["weather", "spacer", "tray", "indicators"] }
        }
    }
}
