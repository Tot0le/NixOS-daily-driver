// The colours of Serpantinum's theme for quickshell-overview, which loads this
// file when its colorSource is "matugen". Read again each time the theme
// changes. The values below are Serpantinum's own defaults, for an account
// whose theme file does not exist yet.
import QtQuick
import Quickshell
import Quickshell.Io

QtObject {
    id: root

    property var theme: ({})

    function pick(name, fallback) {
        const value = `${root.theme[name] ?? ""}`;
        return /^#[0-9a-fA-F]{6}$/.test(value) ? value : fallback;
    }

    readonly property color base: pick("base", "#1e1e2e")
    readonly property color crust: pick("crust", "#11111b")
    readonly property color surface0: pick("surface0", "#313244")
    readonly property color surface1: pick("surface1", "#45475a")
    readonly property color surface2: pick("surface2", "#585b70")
    readonly property color overlay1: pick("overlay1", "#7f849c")
    readonly property color text: pick("text", "#cdd6f4")
    readonly property color subtext0: pick("subtext0", "#a6adc8")
    readonly property color accent: pick("blue", "#89b4fa")

    property bool darkmode: base.hslLightness < 0.5
    property color m3primary: accent
    property color m3onPrimary: crust
    property color m3primaryContainer: surface2
    property color m3onPrimaryContainer: text
    property color m3secondary: accent
    property color m3onSecondary: crust
    property color m3secondaryContainer: surface2
    property color m3onSecondaryContainer: text
    property color m3background: base
    property color m3onBackground: text
    property color m3surface: base
    property color m3surfaceContainerLow: surface0
    property color m3surfaceContainer: surface1
    property color m3surfaceContainerHigh: surface1
    property color m3surfaceContainerHighest: surface2
    property color m3onSurface: text
    property color m3surfaceVariant: surface1
    property color m3onSurfaceVariant: text
    property color m3inverseSurface: surface2
    property color m3inverseOnSurface: text
    property color m3outline: overlay1
    property color m3outlineVariant: surface2
    property color m3shadow: "#000000"

    property FileView file: FileView {
        path: (Quickshell.env("XDG_STATE_HOME") || `${Quickshell.env("HOME")}/.local/state`) + "/serpantinum/qs_colors.json"
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: {
            try {
                root.theme = JSON.parse(text()) ?? {};
            } catch (error) {
                console.warn("overview: unreadable theme file, colours kept", error);
            }
        }
    }
}
