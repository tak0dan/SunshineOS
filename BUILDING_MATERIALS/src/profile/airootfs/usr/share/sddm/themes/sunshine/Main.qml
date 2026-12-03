// Sunshine OS login screen. Plain QtQuick only: no Controls, no desktop modules, no shader effects.
import QtQuick 2.15
import QtQml 2.15
import QtQml.Models 2.15

Rectangle {
    id: root
    width: 1920; height: 1080
    color: "#0b111d"

    // Scales with height; narrow or portrait screens are limited by width.
    readonly property real s: Math.max(0.55, Math.min(height / 1080, width / 1200))

    // Context objects given by SDDM. Each is guarded so a missing one cannot break loading.
    readonly property var greeter: typeof sddm !== "undefined" ? sddm : null
    readonly property var kbd: typeof keyboard !== "undefined" ? keyboard : null

    readonly property string fontFamily: setting("font") || Qt.application.font.family

    property var users: []
    property int userIndex: 0
    property string userName: ""          // login name of the selected card, "" for Other
    property bool usersReady: false
    readonly property bool otherMode: userIndex >= users.length

    property var sessions: []
    property int sessionIndex: -1
    property string sessionFile: ""       // remembered by file: indexes move when desktops come and go
    property string sessionNotice: ""

    property bool busy: false
    property bool showPassword: false
    property string message: ""
    property bool messageIsError: false
    property string loginInfo: ""         // what PAM said during this attempt, e.g. "account locked"

    function setting(key) {
        if (typeof config === "undefined" || !config) return ""
        var v = config[key]
        return v === undefined || v === null ? "" : String(v).trim()
    }
    // Absolute paths are encoded so that spaces, # and ? work; relative paths are relative to the theme.
    function toUrl(path) {
        if (!path) return ""
        if (path.charAt(0) === "/") return "file://" + path.split("/").map(encodeURIComponent).join("/")
        return path.indexOf(":") > 0 ? path : Qt.resolvedUrl(path).toString()
    }
    function avatarUrl(icon, home) {
        var p = String(icon || "")
        if (p === "") return ""
        var plain = p.indexOf("file://") === 0 ? p.substring(7) : p
        // SDDM reports a generic silhouette (<FacesDir>/.face.icon) when there is no picture; show the initial instead.
        if (/\/\.face\.icon$/.test(plain) && (!home || plain.indexOf(home + "/") !== 0)) return ""
        return plain.charAt(0) === "/" ? toUrl(plain) : p
    }

    // ---- users -------------------------------------------------------------
    function rebuildUsers() {
        var list = []
        for (var i = 0; i < userMirror.count; ++i) {
            var o = userMirror.objectAt(i)
            if (o && o.login !== "")
                list.push({ name: o.login, realName: o.fullName, avatar: avatarUrl(o.icon, o.home) })
        }
        var wasOther = usersReady && userName === ""
        var last = typeof userModel !== "undefined" && userModel && userModel.lastUser ? String(userModel.lastUser) : ""
        var wanted = usersReady ? userName : last
        var index = -1
        for (var j = 0; j < list.length; ++j)
            if (list[j].name === wanted) { index = j; break }
        if (index < 0) {
            var li = typeof userModel !== "undefined" && userModel ? userModel.lastIndex : -1
            index = (li >= 0 && li < list.length) ? li : 0
            // A user who is not listed because SDDM does not list everybody (network accounts).
            if (wasOther || (!usersReady && last !== "" && userModel.containsAllUsers === false))
                index = list.length
            if (!usersReady && last !== "") nameField.text = last
        }
        users = list
        userIndex = index
        userName = index < list.length ? list[index].name : ""
        // "Ready" only once real rows were seen, whatever order the components complete in.
        if (list.length > 0) usersReady = true
    }
    function selectUser(i) {
        if (busy || i === userIndex) return
        userIndex = i
        userName = i < users.length ? users[i].name : ""
        passField.text = ""
        showPassword = false
        message = ""
    }

    // ---- sessions ----------------------------------------------------------
    function preferredIndex(list) {
        var want = setting("preferredSession").toLowerCase()
        if (want !== "")
            for (var i = 0; i < list.length; ++i)
                if ((list[i].file + "\n" + list[i].name).toLowerCase().indexOf(want) >= 0) return i
        return list.length ? 0 : -1
    }
    function rebuildSessions() {
        var list = []
        for (var i = 0; i < sessionMirror.count; ++i) {
            var o = sessionMirror.objectAt(i)
            // Position must equal the model row, because sddm.login() takes the row number.
            list.push({ name: o && o.title !== "" ? o.title : "Unnamed session", file: o ? o.file : "" })
        }
        var index = -1
        for (var j = 0; j < list.length; ++j)
            if (sessionFile !== "" && list[j].file === sessionFile) { index = j; break }
        if (index < 0 && list.length) {
            if (sessionFile === "") {
                var li = typeof sessionModel !== "undefined" && sessionModel ? sessionModel.lastIndex : -1
                index = (li >= 0 && li < list.length) ? li : preferredIndex(list)
            } else {
                index = preferredIndex(list)
                sessionNotice = "The selected session was removed. Now using " + list[index].name + "."
            }
            sessionFile = list[index].file
        } else if (index >= 0) {
            sessionNotice = ""
        }
        sessions = list
        sessionIndex = index
    }
    function selectSession(i) {
        sessionIndex = i
        sessionFile = sessions[i].file
        sessionNotice = ""
    }

    Instantiator {
        id: userMirror
        model: typeof userModel !== "undefined" ? userModel : null
        delegate: QtObject {
            readonly property string login: String(model.name || "")
            readonly property string fullName: String(model.realName || "")
            readonly property string icon: String(model.icon || "")
            readonly property string home: String(model.homeDir || "")
        }
        onObjectAdded: Qt.callLater(root.rebuildUsers)
        onObjectRemoved: Qt.callLater(root.rebuildUsers)
    }
    Instantiator {
        id: sessionMirror
        model: typeof sessionModel !== "undefined" ? sessionModel : null
        delegate: QtObject {
            readonly property string title: String(model.name || "")
            readonly property string file: String(model.file || "")
        }
        onObjectAdded: Qt.callLater(root.rebuildSessions)
        onObjectRemoved: Qt.callLater(root.rebuildSessions)
    }

    // ---- login and focus ---------------------------------------------------
    function focusCredentials() {
        if (otherMode && nameField.text.trim() === "") nameField.input.forceActiveFocus()
        else passField.input.forceActiveFocus()
    }
    function submit() {
        if (busy) return
        rebuildSessions()
        var name = otherMode ? nameField.text.trim() : userName
        messageIsError = true
        if (name === "") {
            message = "Type a user name first."
            nameField.input.forceActiveFocus()
        } else if (sessionIndex < 0) {
            message = "No desktop session is installed, so nobody can log in here."
        } else if (!greeter) {
            message = "The login service is not available."
        } else {
            busy = true
            loginInfo = ""
            message = "Signing in..."
            messageIsError = false
            watchdog.restart()
            greeter.login(name, passField.text, sessionIndex)
        }
    }
    function focusChain() {
        return [userSelector.focusItem, nameField.input, passField.input, revealButton, loginButton,
                sessionPicker.focusItem, layoutButton, suspendButton, rebootButton, powerButton]
    }
    function moveFocus(step) {
        if (sessionPicker.open) sessionPicker.close(true)
        var chain = focusChain(), at = -1
        for (var i = 0; i < chain.length; ++i)
            if (chain[i].activeFocus) at = i
        if (at < 0) { focusCredentials(); return }
        for (var n = 1; n <= chain.length; ++n) {
            var item = chain[((at + step * n) % chain.length + chain.length) % chain.length]
            if (item.visible && item.enabled) { item.forceActiveFocus(Qt.TabFocusReason); return }
        }
    }
    function goBack() {
        message = ""
        if (passField.input.activeFocus && passField.text !== "") passField.text = ""
        else if (nameField.input.activeFocus && nameField.text !== "") nameField.text = ""
        else if ((passField.input.activeFocus || nameField.input.activeFocus) && users.length > 0)
            userSelector.focusItem.forceActiveFocus()
        else focusCredentials()
        showPassword = false
    }
    Keys.onPressed: function(event) {
        event.accepted = true
        if (event.key === Qt.Key_Backtab || (event.key === Qt.Key_Tab && (event.modifiers & Qt.ShiftModifier))) moveFocus(-1)
        else if (event.key === Qt.Key_Tab) moveFocus(1)
        else if (event.key === Qt.Key_Escape) goBack()
        else event.accepted = false
    }

    Timer {
        id: watchdog
        interval: 45000
        onTriggered: { root.busy = false; root.messageIsError = true; root.message = "No answer from the login service. Try again." }
    }
    Connections {
        target: root.greeter
        ignoreUnknownSignals: true
        function onLoginFailed() {
            watchdog.stop()
            root.busy = false
            passField.text = ""
            root.showPassword = false
            root.messageIsError = true
            root.message = root.loginInfo !== "" ? "Login failed. " + root.loginInfo
                                                 : "Login failed. Check the password and try again."
            passField.input.forceActiveFocus()
            shake.restart()
        }
        function onLoginSucceeded() { watchdog.stop(); root.messageIsError = false; root.message = "Starting your session..." }
        function onInformationMessage(text) { root.loginInfo = String(text); root.messageIsError = false; root.message = root.loginInfo }
    }

    // ---- visuals -----------------------------------------------------------
    Backdrop { anchors.fill: parent; source: root.toUrl(root.setting("background")) }
    MouseArea { anchors.fill: parent; onClicked: root.focusCredentials() }

    Column {
        id: clockBlock
        anchors.horizontalCenter: parent.horizontalCenter
        y: Math.round(48 * root.s)
        property date now: new Date()
        Timer { interval: 1000; running: true; repeat: true; onTriggered: clockBlock.now = new Date() }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: Qt.formatTime(clockBlock.now, "hh:mm")
            color: "#fdf0dc"; font.family: root.fontFamily
            font.pixelSize: Math.round(96 * root.s); font.weight: Font.Light
            style: Text.Raised; styleColor: "#90000000"
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: Qt.formatDate(clockBlock.now, "dddd, d MMMM")
            color: "#ffc98a"; font.family: root.fontFamily
            font.pixelSize: Math.round(23 * root.s)
            style: Text.Raised; styleColor: "#e0000000"
        }
    }

    Item {
        id: panel
        width: Math.round(900 * root.s)
        height: content.height + Math.round(44 * root.s)
        x: Math.round((root.width - width) / 2)
        // Centred in the space between the clock and the bottom bar.
        readonly property real topEdge: clockBlock.y + clockBlock.height + 20 * root.s
        // Positioned for its tallest state, so the cards do not jump when the name field appears.
        readonly property real fullHeight: height + (root.otherMode ? 0 : nameField.height + content.spacing)
        y: Math.round(Math.max(topEdge, topEdge + (bottomBar.y - 20 * root.s - topEdge - fullHeight) / 2) + rise)
        property real rise: 24 * root.s
        opacity: 0
        ParallelAnimation {
            running: true
            NumberAnimation { target: panel; property: "opacity"; to: 1; duration: 380 }
            NumberAnimation { target: panel; property: "rise"; to: 0; duration: 420; easing.type: Easing.OutCubic }
        }

        // Soft shadow and glass without blur: stacked translucent rectangles.
        Repeater {
            model: 4
            Rectangle {
                anchors.fill: parent
                anchors.margins: -Math.round((index + 1) * 4 * root.s)
                anchors.topMargin: -Math.round(index * 3 * root.s)
                radius: Math.round((30 + index * 4) * root.s)
                color: "transparent"
                border.width: Math.round(4 * root.s)
                border.color: Qt.rgba(0, 0, 0, 0.13 - index * 0.03)
            }
        }
        Rectangle {
            anchors.fill: parent
            radius: Math.round(28 * root.s)
            border.color: "#48ffc98a"
            gradient: Gradient {
                GradientStop { position: 0; color: "#c4342434" }
                GradientStop { position: 0.35; color: "#c01c1424" }
                GradientStop { position: 1; color: "#d0140f1c" }
            }
        }
        Rectangle { x: parent.width * 0.2; y: 1; width: parent.width * 0.6; height: 1; color: "#28fdf0dc" }

        Column {
            id: content
            x: Math.round(40 * root.s)
            y: Math.round(28 * root.s)
            width: parent.width - 2 * x
            spacing: Math.round(14 * root.s)
            transform: Translate { id: nudge }
            SequentialAnimation {
                id: shake
                NumberAnimation { target: nudge; property: "x"; to: -12 * root.s; duration: 50 }
                NumberAnimation { target: nudge; property: "x"; to: 10 * root.s; duration: 70 }
                NumberAnimation { target: nudge; property: "x"; to: -5 * root.s; duration: 60 }
                NumberAnimation { target: nudge; property: "x"; to: 0; duration: 50 }
            }

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.users.length ? "Welcome back" : "Welcome"
                color: "#ffc98a"; font.family: root.fontFamily
                font.pixelSize: Math.round(34 * root.s); font.italic: true
            }
            UserSelector {
                id: userSelector
                visible: root.users.length > 0
                enabled: !root.busy
                width: parent.width
                height: implicitHeight
                s: root.s
                fontFamily: root.fontFamily
                users: root.users
                currentIndex: root.userIndex
                onChosen: function(index) { root.selectUser(index) }
                onAccepted: root.focusCredentials()
            }
            Field {
                id: nameField
                input.objectName: "name"
                visible: root.otherMode
                anchors.horizontalCenter: parent.horizontalCenter
                width: Math.round(560 * root.s)
                s: root.s
                fontFamily: root.fontFamily
                placeholder: "User name"
                input.readOnly: root.busy
                input.inputMethodHints: Qt.ImhNoAutoUppercase | Qt.ImhNoPredictiveText
                input.onAccepted: passField.input.forceActiveFocus()
                input.Keys.onUpPressed: if (root.users.length) userSelector.focusItem.forceActiveFocus()
                input.Keys.onDownPressed: passField.input.forceActiveFocus()
            }
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: Math.round(12 * root.s)
                Field {
                    id: passField
                    input.objectName: "password"
                    width: Math.round(560 * root.s) - loginButton.width - parent.spacing
                    s: root.s
                    fontFamily: root.fontFamily
                    placeholder: "Password"
                    rightInset: revealButton.width
                    input.echoMode: root.showPassword ? TextInput.Normal : TextInput.Password
                    input.inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoAutoUppercase | Qt.ImhNoPredictiveText
                    input.readOnly: root.busy
                    input.onAccepted: root.submit()
                    input.onTextEdited: if (root.messageIsError) root.message = ""
                    input.Keys.onUpPressed: {
                        if (root.otherMode) nameField.input.forceActiveFocus()
                        else userSelector.focusItem.forceActiveFocus()
                    }
                    PillButton {
                        id: revealButton
                        anchors.right: parent.right
                        anchors.rightMargin: Math.round(7 * root.s)
                        anchors.verticalCenter: parent.verticalCenter
                        width: Math.round(82 * root.s)
                        height: parent.height - Math.round(14 * root.s)
                        s: root.s
                        fontFamily: root.fontFamily
                        fontSize: 17
                        label: root.showPassword ? "Hide" : "Show"
                        onClicked: root.showPassword = !root.showPassword
                    }
                }
                PillButton {
                    id: loginButton
                    width: Math.round(140 * root.s)
                    height: passField.height
                    s: root.s
                    fontFamily: root.fontFamily
                    fontSize: 21
                    primary: true
                    enabled: !root.busy && root.sessions.length > 0
                    label: root.busy ? "Wait..." : "Log in"
                    onClicked: root.submit()
                }
            }
            // Fixed height, so messages never move the fields.
            Column {
                width: parent.width
                height: Math.round(56 * root.s)
                spacing: Math.round(4 * root.s)
                Text {
                    visible: root.kbd !== null && root.kbd.capsLock === true
                    width: parent.width; horizontalAlignment: Text.AlignHCenter
                    text: "Caps Lock is on"
                    color: "#ffc98a"; font.family: root.fontFamily
                    font.pixelSize: Math.round(18 * root.s); font.bold: true
                }
                Text {
                    readonly property bool noSession: root.sessions.length === 0
                    width: parent.width; horizontalAlignment: Text.AlignHCenter
                    text: root.message !== "" ? root.message
                          : (noSession ? "No desktop session is installed. Install one to log in." : root.sessionNotice)
                    textFormat: Text.PlainText
                    wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight
                    color: (root.message !== "" ? root.messageIsError : noSession) ? "#ff9a8a" : "#fdf0dc"
                    font.family: root.fontFamily
                    font.pixelSize: Math.round(18 * root.s)
                }
            }
        }
    }

    Item {
        id: bottomBar
        x: Math.round(36 * root.s)
        width: parent.width - 2 * x
        height: Math.round(52 * root.s)
        y: parent.height - height - Math.round(32 * root.s)
        z: 10
        Row {
            spacing: Math.round(12 * root.s)
            SessionPicker {
                id: sessionPicker
                overlay: popupOverlay
                enabled: !root.busy
                width: Math.round(360 * root.s)
                height: bottomBar.height
                s: root.s
                fontFamily: root.fontFamily
                sessions: root.sessions
                currentIndex: root.sessionIndex
                onPicked: function(index) { root.selectSession(index) }
            }
            PillButton {
                id: layoutButton
                readonly property var layouts: root.kbd && root.kbd.layouts ? root.kbd.layouts : []
                readonly property var layout: layouts.length > 0 ? layouts[root.kbd.currentLayout] : null
                visible: !!layout
                height: bottomBar.height
                s: root.s
                fontFamily: root.fontFamily
                label: layout ? "Keyboard: " + String(layout.shortName || "?").toUpperCase() : ""
                onClicked: if (layouts.length > 1) root.kbd.currentLayout = (root.kbd.currentLayout + 1) % layouts.length
            }
        }
        Row {
            anchors.right: parent.right
            spacing: Math.round(12 * root.s)
            PillButton {
                id: suspendButton
                visible: !!root.greeter && root.greeter.canSuspend === true
                height: bottomBar.height; s: root.s; fontFamily: root.fontFamily
                label: "Suspend"
                onClicked: root.greeter.suspend()
            }
            PillButton {
                id: rebootButton
                visible: !!root.greeter && root.greeter.canReboot === true
                height: bottomBar.height; s: root.s; fontFamily: root.fontFamily
                label: "Restart"
                onClicked: root.greeter.reboot()
            }
            PillButton {
                id: powerButton
                visible: !!root.greeter && root.greeter.canPowerOff === true
                height: bottomBar.height; s: root.s; fontFamily: root.fontFamily
                label: "Shut down"
                onClicked: root.greeter.powerOff()
            }
        }
    }

    Item { id: popupOverlay; anchors.fill: parent; z: 20 }

    Component.onCompleted: {
        rebuildUsers()
        rebuildSessions()
        Qt.callLater(focusCredentials)
    }
}
