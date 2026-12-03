pragma Singleton
import QtQuick
import Quickshell

// The parts the bar can be built from.
Singleton {
    readonly property var all: [
        { id: "sidebar", name: "Left sidebar button", icon: "side_navigation" },
        { id: "window", name: "Active window title", icon: "title" },
        { id: "apps", name: "Open and pinned apps", icon: "apps" },
        { id: "resources", name: "Resources", icon: "memory" },
        { id: "media", name: "Media", icon: "music_note" },
        { id: "files", name: "Config files", icon: "description" },
        { id: "workspaces", name: "Workspaces", icon: "workspaces" },
        { id: "clock", name: "Clock", icon: "schedule" },
        { id: "utils", name: "Utility buttons", icon: "build" },
        { id: "battery", name: "Battery", icon: "battery_full" },
        { id: "tray", name: "System tray", icon: "inventory_2" },
        { id: "weather", name: "Weather", icon: "partly_cloudy_day" },
        { id: "indicators", name: "Status and right sidebar", icon: "wifi" },
        { id: "spacer", name: "Flexible space", icon: "space_bar" }
    ]
    function info(id) { return all.find(m => m.id === id) || { id: id, name: id, icon: "help" } }
}
