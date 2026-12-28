import QtQuick

// Three terminal panes. Paint only when the desktop palette or size changes.
Canvas {
    id: mark
    implicitWidth: 232
    implicitHeight: 100
    required property color ink
    required property color paper
    onInkChanged: requestPaint()
    onPaperChanged: requestPaint()
    onPaint: {
        const c = getContext("2d")
        c.reset()
        c.translate(width / 2, height / 2)
        c.lineCap = "round"
        c.lineJoin = "round"
        c.strokeStyle = ink
        c.fillStyle = ink
        for (let i = -9; i <= 9; ++i) {
            for (let j = -4; j <= 4; ++j) {
                c.globalAlpha = Math.max(0, 0.24 - i*i*0.0022 - j*j*0.012)
                c.beginPath()
                c.arc(i*12,j*12,0.85,0,Math.PI*2)
                c.fill()
            }
        }
        function pane(x, y, w, h, strength) {
            c.beginPath()
            c.roundedRect(x,y,w,h,5,5)
            c.fillStyle = paper
            c.globalAlpha = 1
            c.fill()
            c.globalAlpha = strength*0.08
            c.fillStyle = ink
            c.fill()
            c.globalAlpha = strength
            c.stroke()
            c.beginPath()
            c.moveTo(x,y+13)
            c.lineTo(x+w,y+13)
            c.stroke()
            for (let i = 0; i < 3; i++) {
                c.beginPath()
                c.arc(x+8+i*5,y+7,1.1,0,Math.PI*2)
                c.fill()
            }
        }
        pane(-67.5,-17.5,53,41,0.27)
        pane(14.5,-17.5,53,41,0.27)
        pane(-42.5,-30.5,85,62,0.65)
        c.globalAlpha = 0.95
        c.lineWidth = 2.4
        c.beginPath()
        c.moveTo(-13,0)
        c.lineTo(-5,7)
        c.lineTo(-13,14)
        c.moveTo(1,14)
        c.lineTo(13,14)
        c.stroke()
    }
}
