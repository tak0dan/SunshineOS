import QtQuick 2.0
import calamares.slideshow 1.0

Presentation {
    id: presentation
    Rectangle { anchors.fill: parent; color: "#1d1526"; z: -10 }   // no white margin around the slides
    // The Cancel button is grey while files are written (stopping half way leaves an unusable system): say why, on every slide (research/360, 390)
    Text { z: 20; anchors.bottom: parent.bottom; anchors.bottomMargin: 10; anchors.horizontalCenter: parent.horizontalCenter; width: parent.width - 40
        horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; color: "#c9b99f"; font.pixelSize: 13
        text: "Cancel is off while the installation writes to your disk: stopping half way would leave an unusable system. Please wait until it ends." }
    Timer { interval: 6000; running: true; repeat: true; onTriggered: presentation.goToNextSlide() }
    Slide { anchors.fill: parent; Rectangle { anchors.fill: parent; color: "#1d1526"
        Column { anchors.centerIn: parent; spacing: 14
            Image { source: "logo.png"; width: 200; height: 200; fillMode: Image.PreserveAspectFit; anchors.horizontalCenter: parent.horizontalCenter }
            Text { text: "Welcome to Sunshine OS"; color: "#ffb86b"; font.pixelSize: 30; anchors.horizontalCenter: parent.horizontalCenter }
            Text { text: "A friendly start with everything you need."; color: "#f6ead6"; font.pixelSize: 16; anchors.horizontalCenter: parent.horizontalCenter } } } }
    Slide { anchors.fill: parent; Rectangle { anchors.fill: parent; color: "#1d1526"
        Column { anchors.centerIn: parent; spacing: 14
            Text { text: "Get apps in one click"; color: "#ffb86b"; font.pixelSize: 28; anchors.horizontalCenter: parent.horizontalCenter }
            Text { text: "Open \"Get apps\" to browse and install programs.\nUpdates are one button: \"Update System\"."; color: "#f6ead6"; font.pixelSize: 16; horizontalAlignment: Text.AlignHCenter; anchors.horizontalCenter: parent.horizontalCenter } } } }
    Slide { anchors.fill: parent; Rectangle { anchors.fill: parent; color: "#1d1526"
        Column { anchors.centerIn: parent; spacing: 14
            Text { text: "Restore points"; color: "#ffb86b"; font.pixelSize: 28; anchors.horizontalCenter: parent.horizontalCenter }
            Text { text: "Something went wrong? Roll the system back\nto an earlier day from Sunshine Welcome."; color: "#f6ead6"; font.pixelSize: 16; horizontalAlignment: Text.AlignHCenter; anchors.horizontalCenter: parent.horizontalCenter } } } }
    Slide { anchors.fill: parent; Rectangle { anchors.fill: parent; color: "#1d1526"
        Column { anchors.centerIn: parent; spacing: 14
            Text { text: "No network? You can still install"; color: "#ffb86b"; font.pixelSize: 28; anchors.horizontalCenter: parent.horizontalCenter }
            Text { text: "Newer packages, AUR apps and extra drivers come later,\nwith your first \"Update System\" online."; color: "#f6ead6"; font.pixelSize: 16; horizontalAlignment: Text.AlignHCenter; anchors.horizontalCenter: parent.horizontalCenter } } } }
}
