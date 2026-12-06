// Sunshine's full Plasma layout belongs to its Global Theme package. Applying
// another theme may replace it; applying Sunshine again recreates it.
// A bare package name is only resolved in the "defaults" file; the wallpaper plugin needs a path here.
var image = "file:///usr/share/wallpapers/Sunshine/";
for (var desktop of desktopsForActivity(currentActivity())) {
    desktop.wallpaperPlugin = "org.kde.image";
    desktop.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    desktop.writeConfig("Image", image);
}

for (var oldPanel of panels()) oldPanel.remove();

function addBar(location, alignment, length, height, widgets) {
    var panel = new Panel;
    panel.location = location;
    panel.floating = false;
    panel.alignment = alignment;
    panel.height = height;
    panel.hiding = "none";
    panel.lengthMode = "custom";
    panel.minimumLength = length;
    panel.maximumLength = length;
    for (var plugin of widgets) {
        if (knownWidgetTypes.includes(plugin)) panel.addWidget(plugin);
    }
    return panel;
}

var width = screenGeometry(0).width;
var side = Math.floor(width * 0.4);
var middle = width - side * 2;
var topHeight = Math.max(32, Math.round(gridUnit * 1.9));
addBar("top", "left", side, topHeight, [
    "org.kde.plasma.weather", "org.kde.plasma.userswitcher", "org.kde.plasma.panelspacer"
]);
addBar("top", "center", middle, topHeight, [
    "org.kde.plasma.panelspacer", "org.kde.plasma.digitalclock", "org.kde.plasma.panelspacer"
]);
var graph = knownWidgetTypes.includes("com.sunshineos.graphs")
    ? "com.sunshineos.graphs" : "org.kde.plasma.systemmonitor";
addBar("top", "right", side, topHeight, ["org.kde.plasma.panelspacer", graph]);

var bottom = new Panel;
bottom.location = "bottom";
bottom.floating = false;
bottom.alignment = "center";
bottom.height = 48;
bottom.hiding = "none";
bottom.lengthMode = "fill";
bottom.addWidget("org.kde.plasma.panelspacer");
// Use Plasma's maintained launcher so mouse, keyboard, search and accessibility
// activation stay reliable across Plasma releases. Sunshine supplies its icon.
var launcher = bottom.addWidget("org.kde.plasma.kickoff");
launcher.globalShortcut = "Meta";
launcher.currentConfigGroup = ["General"];
launcher.writeConfig("icon", "sunshine-menu");
var launchers = [
    "applications:sunshine-store.desktop", "applications:org.kde.dolphin.desktop",
    "applications:firefox.desktop", "applications:org.kde.konsole.desktop",
    "applications:org.kde.kate.desktop", "applications:sunshine-welcome.desktop"
];
var tasks = bottom.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", launchers);
bottom.addWidget("org.kde.plasma.panelspacer");
bottom.addWidget(knownWidgetTypes.includes("com.sunshineos.updates")
    ? "com.sunshineos.updates" : "org.kde.plasma.marginsseparator");
bottom.addWidget("org.kde.plasma.systemtray");
bottom.addWidget("org.kde.plasma.digitalclock");
bottom.addWidget("org.kde.plasma.showdesktop");
