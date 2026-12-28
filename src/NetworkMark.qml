import QtQuick

Canvas {
    id: mark
    implicitWidth: 320
    implicitHeight: 134
    property color accent: theme.accent
    property color fg: theme.foreground
    property color bg: theme.background
    onAccentChanged: requestPaint()
    onFgChanged: requestPaint()
    onBgChanged: requestPaint()
    onPaint: {
        const c = getContext("2d")
        c.reset()
        c.translate(width/2, height/2)
        function circle(x,y,r,fill) {
            c.beginPath()
            c.arc(x,y,r,0,Math.PI*2)
            if (fill) c.fill()
            else c.stroke()
        }
        c.fillStyle = fg
        for (let x=-12; x<=12; ++x) {
            for (let y=-5; y<=5; ++y) {
                c.globalAlpha = Math.max(0,0.26 - 0.00165*x*x - 0.008*y*y)
                circle(x*12,y*12,0.8,true)
            }
        }
        c.globalAlpha = 0.18
        c.strokeStyle = accent
        circle(0,0,51,false)
        c.beginPath()
        c.moveTo(-119,0); c.lineTo(-81,0); c.lineTo(-62,19); c.lineTo(-28,19)
        c.moveTo(119,0); c.lineTo(81,0); c.lineTo(62,-19); c.lineTo(10,-19)
        c.moveTo(0,-59); c.lineTo(0,-32)
        c.stroke()
        c.globalAlpha = 0.7
        c.fillStyle = accent
        for (const pt of [[-119,0],[-62,19],[119,0],[62,-19],[0,-51]]) circle(pt[0],pt[1],2.4,true)
        c.globalAlpha = 1
        c.lineWidth = 3
        c.beginPath()
        c.moveTo(0,-31); c.lineTo(-29,20); c.lineTo(29,20); c.closePath()
        c.moveTo(0,-31); c.lineTo(0,3); c.lineTo(-29,20)
        c.moveTo(0,3); c.lineTo(29,20)
        c.stroke()
        circle(0,3,5,true)
        c.fillStyle = bg
        for (const pt of [[0,-31],[-29,20],[29,20]]) {
            circle(pt[0],pt[1],6,true)
            circle(pt[0],pt[1],6,false)
        }
    }
}
