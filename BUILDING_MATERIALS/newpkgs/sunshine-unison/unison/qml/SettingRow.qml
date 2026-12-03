import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import "."

Item {
    id: row
    property var spec
    property var stack
    property var stage
    readonly property bool managed: stack !== undefined && stack.settings[spec.key] !== undefined
    readonly property var value: managed ? stack.settings[spec.key] : spec.fallback
    readonly property var reaching: stack === undefined ? [] : stack.members.filter(m => spec.supports.indexOf(m) >= 0)
    readonly property string override: stack === undefined ? "" : (unison.overrides[stack.name + "|" + spec.key] || "")
    height: Math.max(64, info.implicitHeight + 24)
    opacity: reaching.length > 0 || managed ? 1 : 0.45
    Behavior on height { NumberAnimation { duration: Theme.quick } }

    function set(v) { unison.setValue(stack.name, spec.key, v) }

    Rectangle {
        anchors.fill: parent; anchors.bottomMargin: 6
        radius: 14
        color: row.managed ? "#26f5a97f" : (hover.hovered ? Theme.glass : Theme.glassSoft)
        border.width: 1
        border.color: row.managed ? "#55f5a97f" : "#14ffffff"
        Behavior on color { ColorAnimation { duration: Theme.quick } }
    }
    HoverHandler { id: hover }
    Toggle {
        id: use
        objectName: "use:" + row.spec.key
        x: 14; y: (row.height - 6 - height) / 2
        checked: row.managed
        onToggled: on => { if (on) row.set(row.spec.fallback === "" ? (row.spec.choices.length ? row.spec.choices[0] : "") : row.spec.fallback); else unison.unsetValue(row.stack.name, row.spec.key)
                           if (on && !row.managed && row.spec.type === "path") picker.open() }
    }
    Column {
        id: info
        anchors.left: use.right; anchors.leftMargin: 14; anchors.right: editor.left; anchors.rightMargin: 14
        y: (row.height - 6 - implicitHeight) / 2
        spacing: 4
        Text { text: row.spec.name; color: Theme.text; font.pixelSize: 14; font.weight: Font.Medium; width: parent.width; elide: Text.ElideRight }
        Row {
            spacing: 5
            Repeater {
                model: row.reaching
                Rectangle { required property string modelData; width: 8; height: 8; radius: 4; color: row.stage.program(modelData).color }
            }
            Text {
                text: row.reaching.length ? row.reaching.map(m => row.stage.program(m).name).join(", ") : "No program in this stack has this setting"
                color: Theme.faint; font.pixelSize: 11
            }
        }
        Text { visible: row.override !== ""; text: "▲ " + row.override; color: Theme.accent2; font.pixelSize: 11; width: parent.width; wrapMode: Text.WordWrap }
        Text { visible: row.spec.help !== "" && row.managed; text: row.spec.help; color: Theme.faint; font.pixelSize: 11; width: parent.width; wrapMode: Text.WordWrap }
    }
    Item {
        id: editor
        anchors.right: parent.right; anchors.rightMargin: 14
        width: 250; height: 36; y: (row.height - 6 - height) / 2
        enabled: row.managed
        opacity: row.managed ? 1 : 0.35
        Behavior on opacity { NumberAnimation { duration: Theme.quick } }
        Loader {
            anchors.fill: parent
            sourceComponent: {
                switch (row.spec.type) {
                case "bool": return boolEditor
                case "int": case "float": return numberEditor
                case "choice": return choiceEditor
                case "color": return colorEditor
                case "path": return pathEditor
                case "theme": return row.spec.choices.length ? choiceEditor : textEditor
                default: return textEditor
                }
            }
        }
    }
    Component {
        id: boolEditor
        Item {
            Row {
                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 10
                Text { text: row.value === true ? "On" : "Off"; color: Theme.dim; font.pixelSize: 13; anchors.verticalCenter: parent.verticalCenter }
                Toggle { checked: row.value === true; onToggled: v => row.set(v) }
            }
        }
    }
    Component {
        id: numberEditor
        Item {
            Slider {
                id: slider
                anchors.left: parent.left; anchors.right: readout.left; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter
                from: row.spec.min; to: row.spec.max
                stepSize: row.spec.type === "int" ? 1 : 0.05
                snapMode: Slider.SnapAlways
                value: Number(row.value)
                onPressedChanged: if (!pressed && Math.abs(value - Number(row.value)) > 0.001) row.set(value)
                background: Rectangle {
                    x: slider.leftPadding; y: slider.topPadding + slider.availableHeight / 2 - 3
                    width: slider.availableWidth; height: 6; radius: 3; color: "#40000000"
                    Rectangle { width: slider.visualPosition * parent.width; height: 6; radius: 3; color: Theme.accent }
                }
                handle: Rectangle {
                    x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width); y: slider.topPadding + slider.availableHeight / 2 - height / 2
                    width: 18; height: 18; radius: 9; color: "#fffaf5"; border.width: 3; border.color: Theme.accent
                    scale: slider.pressed ? 1.25 : 1
                    Behavior on scale { NumberAnimation { duration: Theme.quick; easing.type: Easing.OutBack } }
                }
            }
            Text {
                id: readout
                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; width: 40; horizontalAlignment: Text.AlignRight
                text: row.spec.type === "int" ? Math.round(slider.value) : slider.value.toFixed(2)
                color: Theme.text; font.pixelSize: 13
            }
        }
    }
    Component {
        id: choiceEditor
        Choice {
            model: row.spec.choices.indexOf(String(row.value)) >= 0 || row.value === "" ? row.spec.choices : [String(row.value)].concat(row.spec.choices)
            currentIndex: Math.max(0, model.indexOf(String(row.value)))
            onActivated: index => row.set(model[index])
        }
    }
    Component {
        id: colorEditor
        Item {
            Row {
                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 6
                Repeater {
                    model: ["#f5a97f", "#ed8796", "#c6a0f6", "#8aadf4", "#8bd5ca", "#a6da95"]
                    Rectangle {
                        required property string modelData
                        readonly property bool current: String(row.value).toLowerCase() === modelData
                        width: 20; height: 20; radius: 10; color: modelData; anchors.verticalCenter: parent.verticalCenter
                        border.width: current ? 3 : 0; border.color: "#fffaf5"
                        scale: current ? 1.15 : (swatch.containsMouse ? 1.1 : 1)
                        Behavior on scale { NumberAnimation { duration: Theme.quick; easing.type: Easing.OutBack } }
                        MouseArea { id: swatch; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: row.set(parent.modelData) }
                    }
                }
                Field { width: 86; text: String(row.value); onEditingFinished: if (text !== String(row.value) && !unison.setValue(row.stack.name, row.spec.key, text)) text = String(row.value) }
            }
        }
    }
    Component {
        id: textEditor
        Field {
            text: String(row.value)
            placeholderText: row.spec.type === "font" ? "Font name" : "Name"
            onEditingFinished: if (text !== String(row.value) && !unison.setValue(row.stack.name, row.spec.key, text)) text = String(row.value)
        }
    }
    Component {
        id: pathEditor
        Item {
            Row {
                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                Text { text: String(row.value).split("/").pop(); color: Theme.dim; font.pixelSize: 12; width: 150; elide: Text.ElideMiddle; horizontalAlignment: Text.AlignRight; anchors.verticalCenter: parent.verticalCenter }
                Pill { text: "Choose…"; onClicked: picker.open() }
            }
        }
    }
    FileDialog {
        id: picker
        title: "Choose a picture"
        nameFilters: ["Pictures (*.png *.jpg *.jpeg *.webp)"]
        onAccepted: unison.setValue(row.stack.name, row.spec.key, decodeURIComponent(String(selectedFile).replace(/^file:\/\//, "")))
    }
}
