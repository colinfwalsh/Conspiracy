import QtQuick
import QtQuick.Shapes

Item {
    id: root
    required property string name
    property color ink: theme.foreground
    property int size: 18
    implicitWidth: size
    implicitHeight: size
    readonly property var paths: ({
        logo: "M12 5 L4 18 H20 Z M12 5 V13 L4 18 M12 13 L20 18 M10 4 A2 2 0 1 0 14 4 A2 2 0 1 0 10 4 M2 19 A2 2 0 1 0 6 19 A2 2 0 1 0 2 19 M18 19 A2 2 0 1 0 22 19 A2 2 0 1 0 18 19",
        branch: "M6 3 V15 M6 15 A3 3 0 1 0 6 21 A3 3 0 1 0 6 15 M18 3 A3 3 0 1 0 18 9 A3 3 0 1 0 18 3 M18 9 Q18 14 13 14 Q9 14 8 16",
        folder: "M3 5 Q3 4 5 4 H9 L12 7 H20 Q21 7 21 9 V18 Q21 20 19 20 H5 Q3 20 3 18 Z",
        check: "M4 12 L10 18 L20 6",
        failed: "M12 3 A9 9 0 1 1 12 21 A9 9 0 1 1 12 3 M12 8 V13 M12 16 V16.1",
        plus: "M5 12 H19 M12 5 V19",
        search: "M3 10 A7 7 0 1 0 17 10 A7 7 0 1 0 3 10 M15 15 L21 21",
        terminal: "M4 5 L11 12 L4 19 M13 19 H21",
        changes: "M5 3 H14 L19 8 V21 H5 Z M14 3 V8 H19 M8 11 H12 M10 9 V13 M8 17 H13",
        agent: "M8 7 L3 12 L8 17 M16 7 L21 12 L16 17 M14 4 L10 20",
        down: "M6 9 L12 15 L18 9",
        close: "M6 6 L18 18 M18 6 L6 18",
        stop: "M5 5 H19 V19 H5 Z",
        play: "M6 4 L20 12 L6 20 Z",
        keys: "M2 5 H22 V19 H2 Z M6 9 H6.1 M10 9 H10.1 M14 9 H14.1 M18 9 H18.1 M6 12 H6.1 M10 12 H10.1 M14 12 H14.1 M18 12 H18.1 M8 15 H16",
        split: "M5 4 V15 M5 15 A3 3 0 1 0 5 21 A3 3 0 1 0 5 15 M5 7 Q5 12 12 12 H20 M16 8 L20 12 L16 16",
        commit: "M3 12 H8 M16 12 H21 M8 12 A4 4 0 1 0 16 12 A4 4 0 1 0 8 12",
        refresh: "M20 11 A8 8 0 1 0 18 17 M16 10 H21 V5"
    })
    Shape {
        width: 24
        height: 24
        transformOrigin: Item.TopLeft
        scale: root.size / 24
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            fillColor: "transparent"
            strokeColor: root.ink
            strokeWidth: 1.65
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathSvg { path: root.paths[root.name] || "" }
        }
    }
}
