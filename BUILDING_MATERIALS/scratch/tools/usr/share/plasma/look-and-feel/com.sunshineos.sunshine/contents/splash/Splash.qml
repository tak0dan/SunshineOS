// Sunshine OS start-up splash. Port of the website's hero animation: sprite player (180-frame build-up, then the 10 s idle loop),
// the halo of nine pixel rays around the A, the two lines and the strip cut through the middle, and "SUNSHINE OS" in 5x7 pixel
// letters. All numbers come from the page's script and CSS. Everything is plain Images and Rectangles (no Canvas, no shaders).
import QtQuick

Rectangle {
    id: root
    color: "#0b1020"
    property int stage
    property real fixedTime: -1                  // test hook: >= 0 freezes the animation at that second
    property real elapsed: 0                     // seconds since the splash appeared
    property real startMs: 0
    readonly property real t: fixedTime >= 0 ? fixedTime : elapsed
    readonly property int tick: Math.floor(t * 20 + 1e-6)   // 20 fps clock
    readonly property real tq: tick / 20

    // sheets: the website's own, 12 columns of 80 x 80 cells; the art is the 64 x 76 window at (9, 3) of each cell.
    // Keep these file names and this layout: Splash.qml copies of earlier releases load the same files.
    readonly property int sheetCols: 12
    readonly property int gridW: 64
    readonly property int gridH: 76
    readonly property int cell: 80
    readonly property int cropX: 9
    readonly property int cropY: 3
    readonly property int introFrames: 180
    readonly property int loopFrames: 200
    readonly property bool inIntro: tick < introFrames
    readonly property int frame: inIntro ? tick : (tick - introFrames) % loopFrames

    // whole PHYSICAL screen pixels per logo cell, so fractional display scaling cannot make uneven pixels
    readonly property real dpr: Screen.devicePixelRatio > 0 ? Screen.devicePixelRatio : 1
    readonly property int cp: Math.max(1, Math.floor(Math.min(height * dpr * 0.62 / gridH, width * dpr * 0.5 / gridW)))

    // sunrise theme of the page: crest, hover, lit, lit, mid, mid, dim
    readonly property var wordColors: ["#fff2b8", "#ffd25c", "#ffb12e", "#ffb12e", "#ff8a3a", "#ff8a3a", "#d9531e"]

    function clamp01(x) { return Math.min(1, Math.max(0, x)) }
    function easeInOut(x) { x = clamp01(x); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2 }
    function bezier(x1, y1, x2, y2, x) {         // CSS cubic-bezier()
        if (x <= 0) return 0
        if (x >= 1) return 1
        function at(a, b, s) { return 3 * a * s * (1 - s) * (1 - s) + 3 * b * s * s * (1 - s) + s * s * s }
        var lo = 0, hi = 1, s = x
        for (var i = 0; i < 24; i++) { s = (lo + hi) / 2; if (at(x1, x2, s) < x) lo = s; else hi = s }
        return at(y1, y2, s)
    }

    readonly property int cutRows: Math.round(10 * easeInOut((t - 4.7) / 1.1))

    // one halo ray on the page's 104 x 76 halo grid, as [x, y, colour]
    function rayCells(i, grow, off) {
        if (grow <= 0) return []
        var W = 104, H = 76, CX = 51, CY = 70, len = 7, r0 = 41
        var ang = [180, 157.5, 135, 112.5, 90, 67.5, 45, 22.5, 0]
        var th = ang[i] * Math.PI / 180, dx = Math.cos(th), dy = -Math.sin(th), px = Math.sin(th), py = Math.cos(th)
        var seen = {}, out = []
        for (var s = 0; s <= len * grow; s += 0.5) {
            var hw = 1.05 * (1 - s / len) + 0.3, f = s / len
            var col = f < 0.35 ? "#ffb12e" : f < 0.7 ? "#ffd25c" : "#fff2b8"
            for (var u = -hw; u <= hw; u += 0.5) {
                var x = Math.floor(CX + dx * (r0 + off + s) + px * u), y = Math.floor(CY + dy * (r0 + off + s) + py * u), k = y * W + x
                if (x < 0 || y < 0 || x >= W || y >= H || seen[k]) continue
                seen[k] = 1
                out.push([x, y, col])
            }
        }
        return out
    }

    Timer {
        interval: 16; repeat: true; running: root.fixedTime < 0
        onTriggered: root.elapsed = (Date.now() - root.startMs) / 1000
    }
    Component.onCompleted: startMs = Date.now()

    Item {
        id: logo
        // everything inside is laid out in PHYSICAL pixels (integers) and scaled back, so cells never straddle a screen pixel
        width: root.gridW * root.cp; height: root.gridH * root.cp
        scale: 1 / root.dpr; transformOrigin: Item.TopLeft
        x: Math.round((root.width * root.dpr - width) / 2) / root.dpr
        y: Math.round(root.height * root.dpr / 2 - 37 * root.cp) / root.dpr     // the visible art spans rows 0..74

        Item {      // halo, below the logo as on the page
            x: -20 * root.cp; y: -20 * root.cp
            Repeater {
                model: 9
                Item {
                    id: ray
                    required property int index
                    readonly property int d: Math.abs(index - 4)       // steps from the central ray
                    readonly property real grow: root.tq < 4.3 ? 0 : 1 - Math.pow(1 - root.clamp01((root.tq - 4.5 - 0.16 * d) / 0.3), 2.2)
                    readonly property int off: root.tq - 6.4 > 0 ? Math.round(2 * Math.pow(Math.sin(Math.PI * (root.tq - 6.4 - 0.28 * d) / 3.2), 2)) : 0
                    readonly property var cells: root.rayCells(index, grow, off)
                    Repeater {
                        model: 40                                       // fixed pool; a full ray needs fewer
                        Rectangle {
                            required property int index
                            readonly property var q: index < ray.cells.length ? ray.cells[index] : null
                            visible: q !== null
                            x: q ? q[0] * root.cp : 0
                            y: q ? q[1] * root.cp : 0
                            width: root.cp; height: root.cp
                            color: q ? q[2] : "transparent"
                            antialiasing: false
                        }
                    }
                }
            }
        }

        Item {      // sprite player: the whole sheet is moved behind a one-frame window (decoded once)
            anchors.fill: parent
            clip: true
            Repeater {
                model: [ { file: "images/intro-sheet.png", rows: 15 }, { file: "images/loop-sheet.png", rows: 17 } ]
                Image {
                    required property var modelData
                    required property int index
                    visible: (index === 0) === root.inIntro
                    source: modelData.file
                    width: root.sheetCols * root.cell * root.cp
                    height: modelData.rows * root.cell * root.cp
                    x: visible ? -((root.frame % root.sheetCols) * root.cell + root.cropX) * root.cp : 0
                    y: visible ? -(Math.floor(root.frame / root.sheetCols) * root.cell + root.cropY) * root.cp : 0
                    smooth: false; mipmap: false
                    asynchronous: false
                }
            }
        }

        Rectangle {     // rows cut out of the middle of the logo
            visible: root.cutRows > 0
            width: parent.width
            y: Math.floor(32 - root.cutRows / 2) * root.cp
            height: root.cutRows * root.cp
            color: root.color
        }

        Repeater {      // the two lines: drawn across the middle (0..0.5 s), then slide to the strip edges (0.5..1.6 s)
            model: [-1, 1]
            Rectangle {
                required property int modelData
                readonly property real p: root.clamp01((root.t - 4.2) / 1.6)
                readonly property real drawn: p < 0.3125 ? root.bezier(0.2, 0.7, 0.2, 1, p / 0.3125) : 1
                readonly property real slid: p < 0.3125 ? 0 : root.bezier(0.65, 0, 0.2, 1, (p - 0.3125) / 0.6875)
                visible: root.t >= 4.2
                width: Math.round(parent.width * drawn)
                x: Math.round((parent.width - width) / 2)
                // top line rests on the first row of the strip, bottom line on the row just below it
                y: Math.round((32 + modelData * 5 * slid) * root.cp)
                height: Math.max(1, Math.round(root.dpr))             // one logical pixel
                opacity: 0.7 * drawn
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0.0;  color: "#00ffb12e" }
                    GradientStop { position: 0.14; color: "#ffb12e" }
                    GradientStop { position: 0.86; color: "#ffb12e" }
                    GradientStop { position: 1.0;  color: "#00ffb12e" }
                }
            }
        }

        Item {          // "SUNSHINE OS" written into the strip
            id: word
            readonly property string text: "SUNSHINE OS"
            readonly property int columns: text.length * 6 - 1
            readonly property int pp: Math.max(3, Math.floor(root.gridW * root.cp * 0.94 / columns))    // physical px
            readonly property int szp: Math.max(2, Math.round(pp * 0.8))
            readonly property int inset: Math.round((pp - szp) / 2)
            width: columns * pp; height: 7 * pp
            x: Math.round((parent.width - width) / 2)
            y: Math.round(32 * root.cp - height / 2)

            function hash(i, j) { var h = (i * 374761393 + j * 668265263) ^ 0x5bd1e995; h = (h ^ (h >>> 13)) * 1274126177; return ((h ^ (h >>> 16)) >>> 0) / 4294967295 }
            function letters() {
                var glyph = {
                    S: [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
                    U: ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
                    N: ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
                    H: ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
                    I: ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
                    E: ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
                    O: [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."]
                }
                var list = []
                for (var k = 0; k < text.length; k++) {
                    var g = glyph[text[k]]
                    if (!g) continue
                    for (var r = 0; r < 7; r++) for (var col = 0; col < 5; col++) if (g[r][col] === "#")
                        list.push({ c: k * 6 + col, r: r, d: (k * 6 + col) / columns * 0.85 + hash(k * 6 + col, r) * 0.5 })
                }
                return list
            }

            Repeater {
                model: word.letters()
                Rectangle {
                    id: dot
                    required property var modelData
                    readonly property real k: Math.round(root.clamp01((root.tq - 5.85 - modelData.d) / 0.4) * 3) / 3
                    readonly property real glint: k < 1 ? 0 : Math.max(0, Math.sin(root.tq * 0.8 - modelData.c * 0.3) - 0.94) * 14
                    x: modelData.c * word.pp + word.inset
                    y: modelData.r * word.pp + word.inset
                    width: word.szp; height: word.szp
                    visible: k > 0
                    color: root.wordColors[modelData.r]
                    opacity: k
                    antialiasing: false
                    Rectangle {
                        anchors.fill: parent
                        visible: dot.glint > 0.2
                        color: "#f3e6d0"
                        opacity: Math.min(0.55, dot.glint * 0.5)
                        antialiasing: false
                    }
                }
            }
        }
    }

    Rectangle {      // progress: orange to gold, follows the Plasma start-up stage (1..6)
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom; anchors.bottomMargin: parent.height * 0.08
        width: Math.min(parent.width * 0.3, 420); height: 4; radius: 2; color: "#24202a"
        Rectangle {
            height: parent.height; radius: 2
            width: parent.width * Math.min(1, Math.max(0, root.stage / 6))
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: "#e87932" }
                GradientStop { position: 0.6; color: "#f5a442" }
                GradientStop { position: 1.0; color: "#ffd27a" }
            }
            Behavior on width { NumberAnimation { duration: 300; easing.type: Easing.InOutQuad } }
        }
    }
}
