pragma ComponentBehavior: Bound
import qs.modules.common
import qs.modules.common.widgets
import qs.services
import Quickshell
import Quickshell.Hyprland
import Quickshell.Wayland
import QtQuick
import QtQuick.Layouts

Scope {
    id: root

    Variants {
        model: ToplevelManager.toplevels.values

        PanelWindow {
            id: chrome
            required property var modelData
            readonly property var client: HyprlandData.clientForToplevel(modelData)
            readonly property var monitorData: HyprlandData.monitors.find(m => m.id === client?.monitor)
            readonly property var shellScreen: Quickshell.screens.find(s => Hyprland.monitorFor(s)?.id === monitorData?.id)
            readonly property string address: client?.address ?? ""
            screen: shellScreen
            visible: !Config.options.sunshineWindowMode.tiling && client?.floating === true && client?.workspace?.name !== "special:sunshine-minimized" && !!shellScreen && !!address
            exclusiveZone: 0
            color: "transparent"
            WlrLayershell.namespace: "sunshine4:window-chrome"
            WlrLayershell.layer: WlrLayer.Overlay
            anchors {
                top: true
                left: true
            }
            margins {
                top: Math.max(0, (client?.at?.[1] ?? monitorData?.y ?? 0) - (monitorData?.y ?? 0))
                left: Math.max(0, (client?.at?.[0] ?? monitorData?.x ?? 0) - (monitorData?.x ?? 0))
            }
            implicitWidth: Math.max(1, client?.size?.[0] ?? 1)
            implicitHeight: 34

            mask: Region {
                item: titleBar
            }

            Rectangle {
                id: titleBar
                anchors.fill: parent
                color: Appearance.colors.colLayer0
                border.width: 1
                border.color: Appearance.colors.colLayer0Border
                topLeftRadius: Appearance.rounding.small
                topRightRadius: Appearance.rounding.small

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 8
                    anchors.rightMargin: 4
                    spacing: 4

                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Text {
                            anchors.fill: parent
                            verticalAlignment: Text.AlignVCenter
                            elide: Text.ElideRight
                            text: chrome.client?.title ?? chrome.client?.class ?? "Window"
                            color: Appearance.colors.colOnLayer0
                            font.family: Appearance.font.family
                            font.pixelSize: Appearance.font.pixelSize.small
                        }
                        DragHandler {
                            id: drag
                            target: null
                            property real lastX: 0
                            property real lastY: 0
                            onActiveChanged: {
                                if (active) {
                                    lastX = 0;
                                    lastY = 0;
                                }
                            }
                            onActiveTranslationChanged: {
                                const dx = activeTranslation.x - lastX;
                                const dy = activeTranslation.y - lastY;
                                lastX = activeTranslation.x;
                                lastY = activeTranslation.y;
                                GlobalStates.sunshineWindowModeController?.move(chrome.address, dx, dy);
                            }
                        }
                    }

                    Repeater {
                        model: [
                            {
                                glyph: "open_in_full",
                                action: "maximize"
                            },
                            {
                                glyph: "remove",
                                action: "minimize"
                            },
                            {
                                glyph: "close",
                                action: "close"
                            }
                        ]
                        delegate: Rectangle {
                            required property var modelData
                            Layout.preferredWidth: 28
                            Layout.fillHeight: true
                            radius: Appearance.rounding.small
                            color: controlArea.containsMouse ? Appearance.colors.colLayer1Hover : "transparent"

                            MaterialSymbol {
                                anchors.centerIn: parent
                                text: modelData.glyph
                                iconSize: Appearance.font.pixelSize.normal
                                color: Appearance.colors.colOnLayer0
                            }
                            MouseArea {
                                id: controlArea
                                anchors.fill: parent
                                hoverEnabled: true
                                acceptedButtons: Qt.LeftButton
                                onClicked: {
                                    const manager = GlobalStates.sunshineWindowModeController;
                                    if (modelData.action === "maximize")
                                        manager?.maximize(chrome.address);
                                    else if (modelData.action === "minimize")
                                        manager?.minimize(chrome.address);
                                    else
                                        manager?.close(chrome.address);
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
