// Login screen (SDDM), a copy of the hyprlock design in hypr/hyprlock.conf.
// Esc / Ctrl+U clears what you've typed. Click the name to switch user and
// the session name (bottom left) to switch session.
import QtQuick
import QtQuick.Effects
import QtQuick.Window

Rectangle {
    id: root
    width: 1920
    height: 1080
    color: "black"

    // hyprlock sizes are physical pixels, so undo Qt's HiDPI scaling
    readonly property real px: 1 / Screen.devicePixelRatio
    // hyprlock font sizes are points at 96 dpi
    readonly property real pt: px * 96 / 72

    property var users: []
    property var sessions: []
    property int userIndex: Math.max(0, userModel.lastIndex)
    property int sessionIndex: Math.max(0, sessionModel.lastIndex)
    readonly property string userName: users[userIndex] || userModel.lastUser

    property string state_: ""   // "", "checking" or "failed"

    function submit() {
        if (state_ === "checking" || password.text === "")
            return
        state_ = "checking"
        sddm.login(userName, password.text, sessionIndex)
    }

    function focusPassword() {
        password.forceActiveFocus()
        if (Window.window)
            Window.window.requestActivate()
    }

    Connections {
        target: sddm
        function onLoginFailed() {
            password.text = ""
            root.state_ = "failed"
            failTimer.restart()
        }
    }

    Timer {
        id: failTimer
        interval: 1500
        onTriggered: root.state_ = ""
    }

    // Read the names out of SDDM's models
    Instantiator {
        model: userModel
        delegate: QtObject { required property string name }
        onObjectAdded: (i, o) => { const a = root.users.slice(); a[i] = o.name; root.users = a }
    }
    Instantiator {
        model: sessionModel
        delegate: QtObject { required property string name }
        onObjectAdded: (i, o) => { const a = root.sessions.slice(); a[i] = o.name; root.sessions = a }
    }

    component Shadowed: Text {
        color: Qt.rgba(1, 1, 1, 0.95)
        font.family: config.Font
        layer.enabled: true
        layer.effect: MultiEffect {
            shadowEnabled: true
            shadowColor: Qt.rgba(0, 0, 0, 0.35)
            shadowBlur: 0.4
            shadowVerticalOffset: 0
        }
    }

    component Glass: Rectangle {
        id: glass
        property alias text: label.text
        signal clicked()
        width: label.implicitWidth + 32 * root.px
        height: 36 * root.px
        radius: 12 * root.px
        color: Qt.rgba(1, 1, 1, mouse.containsMouse ? 0.22 : 0.10)
        border.width: root.px
        border.color: Qt.rgba(1, 1, 1, 0.18)
        Behavior on color { ColorAnimation { duration: 150 } }
        Text {
            id: label
            anchors.centerIn: parent
            color: Qt.rgba(1, 1, 1, 0.9)
            font.family: config.Font
            font.pixelSize: 11 * root.pt
        }
        MouseArea {
            id: mouse
            anchors.fill: parent
            hoverEnabled: true
            onClicked: { glass.clicked(); root.focusPassword() }
        }
    }

    // Wallpaper, blurred and dimmed by install.sh
    Image {
        anchors.fill: parent
        source: config.Background
        fillMode: Image.PreserveAspectCrop
    }

    MouseArea {
        anchors.fill: parent
        onClicked: root.focusPassword()
    }

    Item {
        id: content
        anchors.fill: parent
        opacity: 0
        NumberAnimation on opacity { to: 1; duration: 400; easing.type: Easing.OutCubic }

        // Date
        Shadowed {
            id: date
            anchors.centerIn: parent
            anchors.verticalCenterOffset: -340 * root.px
            color: Qt.rgba(1, 1, 1, 0.85)
            font.pixelSize: 24 * root.pt
        }

        // Time
        Shadowed {
            id: time
            anchors.centerIn: parent
            anchors.verticalCenterOffset: -230 * root.px
            font.pixelSize: 120 * root.pt
        }

        Timer {
            interval: 1000
            running: true
            repeat: true
            triggeredOnStart: true
            onTriggered: {
                const now = new Date()
                date.text = now.toLocaleDateString(Qt.locale(config.Locale), "dddd, MMMM d")
                time.text = (now.getHours() % 12 || 12) + ":" + String(now.getMinutes()).padStart(2, "0")
            }
        }

        // Profile picture (already cut round), or the first letter if none
        Rectangle {
            anchors.centerIn: parent
            anchors.verticalCenterOffset: 40 * root.px
            width: 134 * root.px
            height: width
            radius: width / 2
            color: Qt.rgba(1, 1, 1, 0.12)
            border.width: 2 * root.px
            border.color: Qt.rgba(1, 1, 1, 0.35)

            Text {
                anchors.centerIn: parent
                visible: face.status !== Image.Ready
                text: root.userName.charAt(0).toUpperCase()
                color: Qt.rgba(1, 1, 1, 0.9)
                font.family: config.Font
                font.pixelSize: 40 * root.pt
            }
            Image {
                id: face
                anchors.fill: parent
                anchors.margins: 2 * root.px
                source: root.userName ? "faces/" + root.userName + ".png" : ""
                smooth: true
                mipmap: true
            }
        }

        // Name
        Shadowed {
            anchors.centerIn: parent
            anchors.verticalCenterOffset: 135 * root.px
            text: root.userName
            font.pixelSize: 17 * root.pt
            font.bold: true
            MouseArea {
                anchors.fill: parent
                anchors.margins: -8 * root.px
                enabled: root.users.length > 1 && root.state_ !== "checking"
                cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                onClicked: {
                    root.userIndex = (root.userIndex + 1) % root.users.length
                    password.text = ""
                    root.focusPassword()
                }
            }
        }

        // Password box
        Rectangle {
            anchors.centerIn: parent
            anchors.verticalCenterOffset: 195 * root.px
            width: 320 * root.px
            height: 50 * root.px
            radius: 14 * root.px
            color: Qt.rgba(1, 1, 1, 0.12)
            border.width: root.px
            border.color: root.state_ === "failed" ? Qt.rgba(1, 0.27, 0.23, 0.9)
                        : root.state_ === "checking" ? Qt.rgba(0.04, 0.52, 1, 0.9)
                        : keyboard.capsLock ? Qt.rgba(1, 0.84, 0.04, 0.9)
                        : Qt.rgba(1, 1, 1, 0.25)
            Behavior on border.color { ColorAnimation { duration: 200 } }

            Text {
                anchors.centerIn: parent
                visible: root.state_ !== "" || password.text === ""
                text: root.state_ === "failed" ? "Wrong password"
                    : root.state_ === "checking" ? "Checking…" : "Enter Password"
                color: Qt.rgba(1, 1, 1, root.state_ === "" ? 0.67 : 0.95)
                font.family: config.Font
                font.pixelSize: 17 * root.px
            }

            Row {
                anchors.centerIn: parent
                visible: root.state_ === ""
                spacing: 4 * root.px
                Repeater {
                    // as many dots as fit in the box
                    model: Math.min(password.length, 19)
                    Rectangle {
                        width: 11 * root.px
                        height: width
                        radius: width / 2
                        color: Qt.rgba(1, 1, 1, 0.95)
                        NumberAnimation on scale { from: 0; to: 1; duration: 150 }
                    }
                }
            }

            // Takes the typing; the dots above are what you see
            TextInput {
                id: password
                anchors.fill: parent
                opacity: 0
                focus: true
                echoMode: TextInput.Password
                readOnly: root.state_ === "checking"
                onTextEdited: if (root.state_ === "failed") root.state_ = ""
                onAccepted: root.submit()
                Keys.onPressed: event => {
                    if (event.key === Qt.Key_Escape
                        || (event.key === Qt.Key_U && (event.modifiers & Qt.ControlModifier))) {
                        text = ""
                        event.accepted = true
                    }
                }
                Component.onCompleted: forceActiveFocus()
            }
        }

        Glass {
            anchors { left: parent.left; bottom: parent.bottom; margins: 32 * root.px }
            visible: root.sessions.length > 0
            text: root.sessions[root.sessionIndex] || ""
            onClicked: root.sessionIndex = (root.sessionIndex + 1) % root.sessions.length
        }

        Row {
            anchors { right: parent.right; bottom: parent.bottom; margins: 32 * root.px }
            spacing: 10 * root.px
            Glass { text: "Sleep"; visible: sddm.canSuspend; onClicked: sddm.suspend() }
            Glass { text: "Restart"; visible: sddm.canReboot; onClicked: sddm.reboot() }
            Glass { text: "Shut Down"; visible: sddm.canPowerOff; onClicked: sddm.powerOff() }
        }
    }
}
