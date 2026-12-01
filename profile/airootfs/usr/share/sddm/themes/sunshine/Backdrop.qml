import QtQuick 2.15

// Drawn warm sunset underneath; the wallpaper covers it only when it loaded.
Item {
    id: root
    property string source: ""

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#0b111d" }
            GradientStop { position: 0.45; color: "#251a30" }
            GradientStop { position: 0.72; color: "#5c2f3a" }
            GradientStop { position: 0.9; color: "#8a4a30" }
            GradientStop { position: 1.0; color: "#2a1520" }
        }
    }
    Canvas {
        anchors.fill: parent
        visible: picture.status !== Image.Ready
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            var cx = width * 0.5, cy = height * 0.9
            var glow = ctx.createRadialGradient(cx, cy, 0, cx, cy, height * 0.75)
            glow.addColorStop(0.0, "rgba(255,201,138,0.75)")
            glow.addColorStop(0.16, "rgba(255,158,61,0.45)")
            glow.addColorStop(0.5, "rgba(224,128,31,0.12)")
            glow.addColorStop(1.0, "rgba(224,128,31,0.0)")
            ctx.fillStyle = glow
            ctx.fillRect(0, 0, width, height)
        }
    }
    Image {
        id: picture
        anchors.fill: parent
        source: root.source
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        visible: status === Image.Ready
        sourceSize.height: Math.min(2160, Math.max(1, Math.round(root.height)))
    }
    // Same darkening as the previous theme, so text stays readable on bright wallpapers.
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#a0000000" }
            GradientStop { position: 0.2; color: "#70000000" }
            GradientStop { position: 0.34; color: "#18000000" }
            GradientStop { position: 0.6; color: "#28000000" }
            GradientStop { position: 1.0; color: "#d00b0713" }
        }
    }
}
