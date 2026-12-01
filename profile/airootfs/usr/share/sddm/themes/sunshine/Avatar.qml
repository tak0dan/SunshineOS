import QtQuick 2.15

// Round avatar. The initial letter is always there; a photo covers it only once it really loaded.
// Canvas does the round crop, so no shader effects are needed.
Item {
    id: avatar
    property string source: ""
    property string initial: "?"
    property real s: 1
    property bool highlighted: false
    property string fontFamily: Qt.application.font.family
    readonly property bool hasPhoto: source !== "" && probe.status === Image.Ready

    Rectangle {
        anchors.fill: parent
        radius: width / 2
        visible: !avatar.hasPhoto
        gradient: Gradient {
            GradientStop { position: 0; color: avatar.highlighted ? "#ffc98a" : "#6a4650" }
            GradientStop { position: 1; color: avatar.highlighted ? "#ff9e3d" : "#3a2638" }
        }
        Text {
            anchors.centerIn: parent
            text: avatar.initial
            textFormat: Text.PlainText
            color: avatar.highlighted ? "#2a1a0e" : "#fdf0dc"
            font.family: avatar.fontFamily
            font.pixelSize: Math.max(1, Math.round(avatar.height * 0.44))
            font.weight: Font.DemiBold
        }
    }
    Image {
        id: probe
        visible: false
        asynchronous: true
        source: avatar.source
        onStatusChanged: if (status === Image.Ready) { canvas.loadImage(avatar.source); canvas.requestPaint() }
    }
    Canvas {
        id: canvas
        anchors.fill: parent
        visible: avatar.hasPhoto
        onImageLoaded: requestPaint()
        onVisibleChanged: if (visible) requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        Component.onCompleted: if (avatar.hasPhoto) { loadImage(avatar.source); requestPaint() }
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            if (!avatar.hasPhoto || !isImageLoaded(avatar.source))
                return
            var w = probe.implicitWidth, h = probe.implicitHeight, side = Math.min(w, h)
            ctx.beginPath()
            ctx.arc(width / 2, height / 2, Math.min(width, height) / 2, 0, 2 * Math.PI)
            ctx.clip()
            ctx.drawImage(avatar.source, (w - side) / 2, (h - side) / 2, side, side, 0, 0, width, height)
        }
    }
    Rectangle {
        anchors.fill: parent
        radius: width / 2
        color: "transparent"
        border.width: Math.max(1, Math.round((avatar.highlighted ? 3 : 1) * avatar.s))
        border.color: avatar.highlighted ? "#ffc98a" : "#55ffc98a"
    }
}
