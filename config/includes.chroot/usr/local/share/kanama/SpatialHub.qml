import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: win
    width: 660
    height: 460
    visible: true
    color: "transparent"
    flags: Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint

    property string telemetryText: kanamaBridge ? kanamaBridge.telemetry : ""

    Rectangle {
        id: card
        anchors.fill: parent
        radius: 16
        color: "#ee0f172a"
        border.color: "#334155"
        border.width: 1
        scale: 0.94
        opacity: 0.0

        Component.onCompleted: {
            scaleAnim.start()
            opacityAnim.start()
            searchField.forceActiveFocus()
        }

        NumberAnimation { id: scaleAnim; target: card; property: "scale"; to: 1.0; duration: 220; easing.type: Easing.OutBack }
        NumberAnimation { id: opacityAnim; target: card; property: "opacity"; to: 1.0; duration: 180; easing.type: Easing.OutCubic }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 20
            spacing: 12

            RowLayout {
                Layout.fillWidth: true
                Label {
                    text: "◆ Kanama Spatial Hub"
                    color: "#38bdf8"
                    font.pixelSize: 16
                    font.bold: true
                }
                Item { Layout.fillWidth: true }
                Label {
                    text: win.telemetryText
                    color: "#94a3b8"
                    font.pixelSize: 12
                }
            }

            TextField {
                id: searchField
                Layout.fillWidth: true
                Layout.preferredHeight: 42
                placeholderText: "Search apps, files ('find ...'), or ask AI ('ai ...')..."
                color: "#f8fafc"
                placeholderTextColor: "#64748b"
                background: Rectangle {
                    radius: 10
                    color: "#1e293b"
                    border.color: searchField.activeFocus ? "#38bdf8" : "#334155"
                }
                onTextChanged: if (kanamaBridge) kanamaBridge.filter(text)
                onAccepted: if (kanamaBridge) kanamaBridge.runIndex(actionList.currentIndex, text)
            }

            Rectangle {
                visible: kanamaBridge && kanamaBridge.instantResult && kanamaBridge.instantResult.length > 0
                Layout.fillWidth: true
                Layout.preferredHeight: 36
                radius: 8
                color: "#172554"
                border.color: "#38bdf8"
                Label {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.leftMargin: 12
                    text: kanamaBridge ? kanamaBridge.instantResult : ""
                    color: "#e0f2fe"
                    font.pixelSize: 13
                    font.bold: true
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: [
                        { label: "Focus", mode: "focus" },
                        { label: "Performance", mode: "performance" },
                        { label: "Balanced", mode: "balanced" },
                        { label: "Battery", mode: "powersave" }
                    ]
                    delegate: Button {
                        Layout.fillWidth: true
                        text: modelData.label
                        onClicked: if (kanamaBridge) kanamaBridge.setMode(modelData.mode)
                    }
                }
            }

            ListView {
                id: actionList
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                model: kanamaBridge ? kanamaBridge.items : []
                currentIndex: 0
                delegate: Rectangle {
                    width: actionList.width
                    height: 38
                    radius: 8
                    color: ListView.isCurrentItem ? "#2563eb" : "transparent"
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left
                        anchors.leftMargin: 12
                        text: modelData
                        color: "#f8fafc"
                        font.pixelSize: 13
                    }
                    MouseArea {
                        anchors.fill: parent
                        onClicked: {
                            actionList.currentIndex = index
                            if (kanamaBridge) kanamaBridge.runIndex(index, searchField.text)
                        }
                    }
                }
            }

            Label {
                text: "Alt+Space to toggle • Esc to close • Enter to run"
                color: "#64748b"
                font.pixelSize: 12
            }
        }
    }

    Shortcut {
        sequence: "Escape"
        onActivated: Qt.quit()
    }
}
