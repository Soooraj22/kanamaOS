import QtQuick 2.0
import calamares.slideshow 1.0

Presentation {
    id: presentation

    Timer {
        interval: 8000
        running: true
        repeat: true
        onTriggered: presentation.goToNextSlide()
    }

    Slide {
        Rectangle {
            anchors.fill: parent
            color: "#0f172a"
            Text {
                anchors.centerIn: parent
                color: "#f8fafc"
                font.pixelSize: 28
                font.bold: true
                text: "Welcome to Kanama OS"
            }
        }
    }

    Slide {
        Rectangle {
            anchors.fill: parent
            color: "#0f172a"
            Text {
                anchors.centerIn: parent
                color: "#38bdf8"
                font.pixelSize: 22
                text: "Unbreakable Btrfs Snapshots • Flatpak Apps • Phone Sync"
            }
        }
    }
}
