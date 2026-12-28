import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Controls.Material
import QtQuick.Layouts

ApplicationWindow {
    id: win
    width: 1110
    height: 712
    minimumWidth: 790
    minimumHeight: 530
    visible: true
    title: backend.project ? backend.project + "  ·  Conspiracy" : "Conspiracy"
    color: theme.background
    Material.theme: theme.light ? Material.Light : Material.Dark
    Material.accent: theme.accent
    Material.background: theme.background
    Material.foreground: theme.foreground
    readonly property bool rtl: { const language = translator.language; return Qt.locale().textDirection === Qt.RightToLeft }
    readonly property int base: theme.textSize
    readonly property color fg: theme.foreground
    readonly property color muted: Qt.tint(theme.background, Qt.alpha(fg, 0.61))
    readonly property color line: Qt.alpha(fg, 0.115)
    readonly property color panel: Qt.tint(theme.background, Qt.alpha(fg, 0.033))
    readonly property color raised: Qt.tint(theme.background, Qt.alpha(fg, 0.075))
    readonly property color highlight: Qt.tint(theme.background, Qt.alpha(theme.accent, theme.light ? 0.17 : 0.11))
    readonly property var selected: backend.selected
    readonly property bool project: !!selected.id
    readonly property bool folder: !!selected.folder
    readonly property bool git: project && !folder
    readonly property bool canBranch: git && !!selected.head && !/^0+$/.test(selected.head)
    readonly property bool canDispatch: project && (canBranch || !live)
    readonly property bool live: project && selected.state !== "idle"
    readonly property bool popup: createBox.visible || help.visible || confirmBox.visible || projects.visible
    readonly property bool available: !backend.busy && !popup
    readonly property string session: live ? selected.id : ""
    readonly property string currentId: selected.id || ""
    property bool showDiff: false
    property string parentChoice: ""
    readonly property string provider: backend.providers.includes(parentChoice) ? parentChoice : backend.providers[0] || ""
    property string workerChoice: "auto"
    property string query: ""
    readonly property var visibleTrees: backend.trees.filter(t => !query || (branch(t)+" "+t.agent+" "+t.model).toLowerCase().includes(query))
    function branch(tree) { return tree.folder ? backend.project : tree.branch || (tree.head || "").substring(0,8) }
    function name(agent) {
        if (!agent) return ""
        if (agent === "auto") return qsTr("Automatic")
        return ({"codex": "Codex", "claude": "Claude Code", "agy": "Antigravity",
                 "pi": "Pi", "opencode": "OpenCode", "ollama": "Ollama  ·  OpenCode"})[agent] || agent
    }
    function stateLabel(state) {
        if (state === "running") return qsTr("Running")
        if (state === "done") return qsTr("Finished")
        if (state === "failed") return qsTr("Failed")
        return qsTr("Idle")
    }
    function stateColor(state) {
        if (state === "running") return theme.colors.green
        if (state === "done") return theme.colors.cyan
        if (state === "failed") return theme.colors.red
        return muted
    }
    function navigate(delta) {
        if (!visibleTrees.length) return
        const index = visibleTrees.findIndex(t => t.id === currentId)
        const next = (Math.max(0,index) + delta + visibleTrees.length) % visibleTrees.length
        backend.choose(visibleTrees[next].id)
        list.positionViewAtIndex(next,ListView.Contain)
    }
    function focusView() {
        if (!popup && !search.activeFocus && live && !showDiff) terminalView.forceActiveFocus()
    }
    function launch() {
        if (!live && project && provider && !backend.busy) backend.launch(provider)
    }
    function openCreate(worker) {
        createBox.worker = worker
        createBox.open()
    }
    onShowDiffChanged: { if (showDiff && project) backend.diff(); else focusView() }
    onCurrentIdChanged: {
        if (!git) showDiff = false
        else if (showDiff) backend.diff()
        search.clear()
    }
    onSessionChanged: Qt.callLater(function() {
        terminalView.attach(backend.socket, session)
        focusView()
    })
    Connections {
        target: backend
        function onCreated() {
            createBox.close()
            search.clear()
            win.showDiff = false
        }
    }

    Shortcut { sequence: "Ctrl+Q"; onActivated: win.close() }
    Shortcut { sequence: "Ctrl+W"; onActivated: win.close() }
    Shortcut { sequence: "Ctrl+O"; enabled: win.available; onActivated: backend.browse() }
    Shortcut { sequence: "Ctrl+K"; enabled: win.available && win.project; onActivated: { search.forceActiveFocus(); search.selectAll() } }
    Shortcut { sequence: "Ctrl+N"; enabled: win.available && win.canBranch; onActivated: win.openCreate(false) }
    Shortcut { sequence: "Ctrl+D"; enabled: win.available && win.canDispatch; onActivated: win.openCreate(true) }
    Shortcut { sequence: "Ctrl+T"; enabled: win.available && win.project; onActivated: backend.terminal() }
    Shortcut { sequence: "Ctrl+R"; enabled: win.available; onActivated: { backend.refresh(); if (win.showDiff) backend.diff() } }
    Shortcut { sequence: "Ctrl+G"; enabled: win.available && win.git; onActivated: win.showDiff = !win.showDiff }
    Shortcut { sequence: "Alt+Down"; enabled: !win.popup; onActivated: win.navigate(1) }
    Shortcut { sequence: "Alt+Up"; enabled: !win.popup; onActivated: win.navigate(-1) }
    Shortcut { sequence: "Return"; enabled: win.available && !search.activeFocus && !win.live && !win.showDiff; onActivated: win.project ? win.launch() : backend.browse() }
    Shortcut { sequence: "Ctrl+Shift+V"; enabled: terminalView.activeFocus; onActivated: terminalView.paste() }
    Shortcut { sequence: "Ctrl+Shift+C"; enabled: terminalView.activeFocus; onActivated: terminalView.copy() }
    Shortcut { sequence: "F1"; enabled: !createBox.visible && !confirmBox.visible; onActivated: help.visible ? help.close() : help.open() }
    Shortcut { sequence: "Ctrl+?"; enabled: !win.popup; onActivated: help.open() }

    component Caption: Text {
        color: win.fg
        font.pixelSize: win.base + 2
        textFormat: Text.PlainText
        elide: Text.ElideRight
        verticalAlignment: Text.AlignVCenter
    }
    component Minor: Caption { color: win.muted; font.pixelSize: win.base }
    component Hint: Minor {
        font.pixelSize: win.base - 1
        font.weight: Font.DemiBold
        font.letterSpacing: 1.3
    }
    component Rule: Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: win.line }
    component Spacer: Item { Layout.fillWidth: true }
    component ActionButton: Basic.AbstractButton {
        id: button
        property string symbol: ""
        property string hint: ""
        property bool primary: false
        property bool surface: false
        property color ink: primary ? theme.accentForeground : win.fg
        property int size: win.base + 1
        leftPadding: 12
        rightPadding: 12
        implicitHeight: Math.max(36, size + 21)
        opacity: enabled ? 1 : 0.44
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        background: Rectangle {
            radius: theme.radius
            color: button.primary ? (button.down ? Qt.darker(theme.accent,1.16) : theme.accent)
                    : button.hovered || button.down ? win.raised : button.surface ? win.panel : "transparent"
            border.width: button.visualFocus || (button.surface && !button.primary) ? 1 : 0
            border.color: button.visualFocus ? theme.accent : win.line
        }
        contentItem: RowLayout {
            spacing: 8
            Glyph { visible: button.symbol !== ""; name: button.symbol; ink: button.ink; size: 17 }
            Caption {
                visible: !!button.text
                text: button.text
                font.pixelSize: button.size
                font.weight: Font.DemiBold
                color: button.ink
                Layout.fillWidth: !!button.hint || !button.symbol
                horizontalAlignment: Text.AlignHCenter
            }
            Minor { visible: !!button.hint; text: button.hint; color: button.ink; opacity: 0.7; font.pixelSize: win.base - 1 }
        }
    }
    component AgentPicker: ActionButton {
        id: picker
        property bool worker: false
        readonly property string choice: worker ? win.workerChoice : win.provider
        surface: true
        enabled: !backend.busy
        onClicked: options.open()
        contentItem: RowLayout {
            Glyph { name: "agent"; ink: theme.accent; size: 17 }
            Caption { text: win.name(picker.choice); Layout.fillWidth: true; font.weight: Font.DemiBold }
            Glyph { name: "down"; ink: win.muted; size: 15 }
        }
        Menu {
            id: options
            objectName: picker.worker ? "workerMenu" : "parentMenu"
            y: picker.height+4
            width: picker.width
            Material.roundedScale: theme.radius
            Instantiator {
                model: picker.worker ? ["auto"].concat(Array.from(backend.providers)) : backend.providers
                delegate: MenuItem {
                    required property string modelData
                    text: win.name(modelData)
                    highlighted: modelData === picker.choice
                    onTriggered: {
                        if (picker.worker) win.workerChoice = modelData
                        else win.parentChoice = modelData
                    }
                }
                onObjectAdded: (index, object) => options.insertItem(index,object)
                onObjectRemoved: (index, object) => options.removeItem(object)
            }
        }
    }
    component Tab: ActionButton {
        property bool chosen: false
        ink: chosen ? win.fg : win.muted
        Layout.fillHeight: true
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 2; visible: parent.chosen; color: theme.accent }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        LayoutMirroring.enabled: win.rtl
        LayoutMirroring.childrenInherit: true
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0
            Rectangle {
                Layout.preferredWidth: Math.min(318,Math.max(246,win.width*0.265))
                Layout.fillHeight: true
                color: win.panel
                ColumnLayout {
                    anchors.fill: parent
                    spacing: 0
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.leftMargin: 20
                        Layout.rightMargin: 12
                        Layout.preferredHeight: 62
                        spacing: 11
                        Glyph { name: "logo"; ink: theme.accent; size: 26 }
                        Caption { text: "Conspiracy"; font.weight: Font.Bold; font.pixelSize: win.base+6; font.letterSpacing: -0.5 }
                        Spacer {}
                        ActionButton {
                            symbol: "folder"
                            ink: win.muted
                            Accessible.name: qsTr("Open folder")
                            ToolTip.visible: hovered
                            ToolTip.text: qsTr("Open folder") + "  Ctrl+O"
                            onClicked: backend.browse()
                        }
                    }
                    Rule {}
                    ColumnLayout {
                        Layout.fillHeight: true
                        Layout.fillWidth: true
                        Layout.margins: 14
                        spacing: 12
                        ActionButton {
                            id: projectButton
                            Layout.fillWidth: true
                            surface: true
                            onClicked: projects.open()
                            contentItem: RowLayout {
                                spacing: 9
                                Glyph { name: "folder"; ink: theme.accent; size: 16 }
                                Caption { Layout.fillWidth: true; text: backend.project || qsTr("Folders"); font.weight: Font.DemiBold }
                                Glyph { name: "down"; size: 15; ink: win.muted }
                            }
                            Menu {
                                id: projects
                                y: projectButton.height+4
                                width: projectButton.width
                                Material.roundedScale: theme.radius
                                MenuItem { text: qsTr("Open folder"); onTriggered: backend.browse() }
                                Instantiator {
                                    model: backend.recent
                                    delegate: MenuItem {
                                        required property string modelData
                                        text: modelData.split("/").pop()
                                        onTriggered: backend.open(modelData)
                                        ToolTip.visible: hovered
                                        ToolTip.text: modelData
                                    }
                                    onObjectAdded: (index, object) => projects.insertItem(index+1,object)
                                    onObjectRemoved: (index, object) => projects.removeItem(object)
                                }
                            }
                        }
                        Basic.TextField {
                            id: search
                            objectName: "search"
                            Layout.fillWidth: true
                            visible: win.project
                            leftPadding: win.rtl ? 8 : 36
                            rightPadding: win.rtl ? 36 : 8
                            implicitHeight: 36
                            placeholderText: win.folder ? qsTr("Find session") : qsTr("Find worktree")
                            font.pixelSize: win.base+1
                            color: win.fg
                            placeholderTextColor: win.muted
                            background: Rectangle {
                                color: theme.background
                                radius: theme.radius
                                border.color: search.activeFocus ? theme.accent : win.line
                                Glyph { anchors.left: parent.left; anchors.leftMargin: 10; anchors.verticalCenter: parent.verticalCenter; name: "search"; ink: win.muted; size: 16 }
                                Minor { anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; visible: !search.activeFocus && !search.text && parent.width>205; text: "Ctrl K"; font.pixelSize: win.base-1 }
                            }
                            onTextChanged: win.query = text.toLowerCase().trim()
                            onAccepted: {
                                if (win.visibleTrees.length) backend.choose(win.visibleTrees[0].id)
                                clear()
                                win.contentItem.forceActiveFocus()
                                win.focusView()
                            }
                            Keys.onEscapePressed: { clear(); win.contentItem.forceActiveFocus(); win.focusView() }
                        }
                        RowLayout {
                            Layout.topMargin: 10
                            Layout.leftMargin: 6
                            Layout.rightMargin: 6
                            Hint { text: win.folder ? qsTr("SESSION") : qsTr("WORKTREES"); Layout.fillWidth: true }
                            Minor { text: win.visibleTrees.length.toLocaleString(Qt.locale(), "f", 0) }
                        }
                        ListView {
                            id: list
                            objectName: "trees"
                            Layout.fillHeight: true
                            Layout.fillWidth: true
                            clip: true
                            spacing: 4
                            model: win.visibleTrees
                            ScrollBar.vertical: ScrollBar { width: 6 }
                            delegate: Rectangle {
                                id: row
                                required property var modelData
                                readonly property bool chosen: modelData.id === win.currentId
                                width: ListView.view.width
                                height: 62 + (win.base-12)*2
                                radius: theme.radius
                                color: chosen ? win.highlight : rowMouse.containsMouse ? win.raised : "transparent"
                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.verticalCenter: parent.verticalCenter
                                    color: theme.accent
                                    visible: row.chosen
                                    width: 3; height: parent.height-16
                                    radius: Math.min(2,theme.radius)
                                }
                                RowLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 12; anchors.rightMargin: 13
                                    spacing: 10
                                    Glyph { name: row.modelData.folder ? "folder" : "branch"; ink: row.chosen ? theme.accent : win.muted; size: 17 }
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 4
                                        Caption { Layout.fillWidth: true; text: win.branch(row.modelData); font.weight: Font.DemiBold; font.pixelSize: win.base+1 }
                                        Minor {
                                            Layout.fillWidth: true
                                            text: row.modelData.missing ? qsTr("Missing") : row.modelData.agent ?
                                                win.name(row.modelData.agent) + "  ·  " + (row.modelData.model || qsTr("Parent")) :
                                                row.modelData.folder ? qsTr("Local folder") : row.modelData.primary ? qsTr("Primary worktree") : qsTr("No agent")
                                        }
                                    }
                                    Rectangle {
                                        implicitWidth: 8; implicitHeight: 8; radius: 4
                                        color: row.modelData.state === "idle" ? "transparent" : win.stateColor(row.modelData.state)
                                        border.color: win.stateColor(row.modelData.state)
                                    }
                                }
                                MouseArea {
                                    id: rowMouse
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        backend.choose(row.modelData.id)
                                        win.showDiff = false
                                        win.contentItem.forceActiveFocus()
                                        win.focusView()
                                    }
                                    ToolTip.visible: containsMouse
                                    ToolTip.delay: 650
                                    ToolTip.text: row.modelData.path + "\n" + win.stateLabel(row.modelData.state)
                                }
                            }
                            Minor {
                                anchors.top: parent.top; anchors.topMargin: 14
                                width: parent.width
                                horizontalAlignment: Text.AlignHCenter
                                visible: !list.count
                                text: win.folder ? qsTr("No matching session") : win.project ? qsTr("No matching worktrees") : qsTr("No folder open")
                            }
                        }
                        ActionButton {
                            objectName: "newTree"
                            Layout.fillWidth: true
                            symbol: "plus"
                            hint: win.width > 920 ? (win.canBranch ? "Ctrl N" : "Ctrl O") : ""
                            text: win.canBranch ? qsTr("New worktree") : qsTr("Open folder")
                            surface: true
                            enabled: !backend.busy
                            onClicked: win.canBranch ? win.openCreate(false) : backend.browse()
                        }
                    }
                }
            }
            Rectangle { Layout.fillHeight: true; implicitWidth: 1; color: win.line }
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 0
                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 62
                    Layout.leftMargin: 22
                    Layout.rightMargin: 16
                    spacing: 10
                    Glyph { name: win.folder ? "folder" : "branch"; ink: win.muted; visible: win.project }
                    Caption { Layout.fillWidth: true; text: win.branch(win.selected); font.pixelSize: win.base+4; font.weight: Font.DemiBold }
                    ActionButton {
                        objectName: "terminalButton"
                        symbol: "terminal"; text: qsTr("Terminal"); hint: win.width > 1000 ? "Ctrl T" : ""
                        visible: win.project; onClicked: backend.terminal()
                    }
                    ActionButton {
                        primary: win.live
                        surface: true
                        symbol: "split"; text: qsTr("Dispatch")
                        visible: win.project; enabled: !backend.busy && win.canDispatch
                        onClicked: win.openCreate(true)
                    }
                }
                Rule {}
                RowLayout {
                    visible: win.project
                    Layout.fillWidth: true
                    Layout.preferredHeight: 44
                    Layout.maximumHeight: 44
                    Layout.leftMargin: 12; Layout.rightMargin: 12
                    spacing: 2
                    Tab { text: qsTr("Agent"); symbol: "agent"; chosen: !win.showDiff; onClicked: { win.showDiff=false; win.focusView() } }
                    Tab { visible: win.git; text: qsTr("Changes"); symbol: "changes"; chosen: win.showDiff; onClicked: { if (win.showDiff) backend.diff(); win.showDiff=true } }
                    Spacer {}
                    Minor { visible: win.live && win.width>910; text: win.selected.tier ? (win.selected.attempt === "2" ? "↻  " : "") + win.selected.tier + "  /  " + win.selected.model : win.name(win.selected.agent); Layout.maximumWidth: win.width*0.28; color: win.muted }
                    ActionButton {
                        visible: win.live
                        text: win.selected.state === "running" ? qsTr("Stop") : qsTr("Clear")
                        symbol: win.selected.state === "running" ? "stop" : "close"
                        ink: hovered ? theme.colors.red : win.muted
                        onClicked: confirmBox.open()
                    }
                }
                Rule { visible: win.project }
                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    Item {
                        id: viewport
                        objectName: "terminal"
                        anchors.fill: parent; anchors.margins: 12
                        visible: win.live && !win.showDiff
                        LayoutMirroring.enabled: false
                        Component.onCompleted: {
                            terminalView.parent = viewport
                            terminalView.width = Qt.binding(function() { return viewport.width })
                            terminalView.height = Qt.binding(function() { return viewport.height })
                        }
                    }
                    ScrollView {
                        anchors.fill: parent
                        anchors.margins: 16
                        visible: win.showDiff
                        clip: true
                        TextArea {
                            objectName: "changes"
                            readOnly: true
                            textFormat: TextEdit.PlainText
                            text: backend.changes
                            font.family: "monospace"
                            font.pixelSize: win.base+1
                            color: win.fg
                            selectByMouse: true
                            background: null
                        }
                    }
                    ColumnLayout {
                        anchors.centerIn: parent
                        visible: !win.showDiff && !win.live
                        width: Math.min(408, parent.width-32)
                        spacing: 12
                        NetworkMark { Layout.alignment: Qt.AlignHCenter; visible: win.height>580 }
                        Caption {
                            Layout.alignment: Qt.AlignHCenter
                            font.weight: Font.DemiBold
                            font.pixelSize: win.base+13
                            font.letterSpacing: -0.6
                            text: win.project ? qsTr("Start an agent") : qsTr("Open a folder")
                        }
                        Minor {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            horizontalAlignment: Text.AlignHCenter
                            font.pixelSize: win.base+2
                            text: !win.project ? qsTr("Choose a directory to get started.") :
                                  !win.provider ? qsTr("Install a supported agent to get started.") :
                                  qsTr("The session stays active when you close this window.")
                        }
                        AgentPicker {
                            Layout.topMargin: 12
                            Layout.preferredWidth: 290
                            Layout.maximumWidth: 290
                            Layout.alignment: Qt.AlignHCenter
                            visible: win.project && !!win.provider
                        }
                        ActionButton {
                            objectName: "launch"
                            primary: true
                            symbol: win.project ? "play" : "folder"
                            text: win.project ? qsTr("Launch %1").arg(win.name(win.provider)) : qsTr("Open folder")
                            visible: !win.project || !!win.provider
                            hint: win.project ? "↵" : "Ctrl O"
                            Layout.preferredWidth: 290
                            Layout.maximumWidth: 290
                            Layout.preferredHeight: 43
                            Layout.alignment: Qt.AlignHCenter
                            enabled: !backend.busy && !win.selected.missing
                            onClicked: win.project ? win.launch() : backend.browse()
                        }
                    }
                }
            }
        }
        Rectangle {
            visible: !!backend.error && !createBox.visible
            color: Qt.tint(theme.background, Qt.alpha(theme.colors.red,0.08))
            Layout.fillWidth: true
            implicitHeight: Math.max(40,errorText.implicitHeight+16)
            RowLayout {
                anchors.fill: parent; anchors.leftMargin: 16
                Caption { id: errorText; Layout.fillWidth: true; color: theme.colors.red; wrapMode: Text.Wrap; maximumLineCount: 3; text: backend.error }
                ActionButton { symbol: "close"; onClicked: backend.report("") }
            }
        }
        Rule {}
        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: 36
            Layout.leftMargin: 18; Layout.rightMargin: 8
            spacing: 10
            Rectangle { implicitWidth: 7; implicitHeight: 7; radius: 4; color: win.stateColor(win.selected.state) }
            Minor { text: backend.busy ? qsTr("Working…") : win.stateLabel(win.selected.state) }
            Rectangle { implicitWidth: 1; implicitHeight: 14; color: win.line }
            Glyph { name: "commit"; ink: win.muted; size: 16; visible: win.git }
            Minor { text: (win.selected.head || "").substring(0,8); font.family: "monospace" }
            Minor { Layout.fillWidth: true; elide: Text.ElideMiddle; text: win.selected.path || "" }
            ActionButton { symbol: "refresh"; ink: win.muted; visible: win.project; onClicked: { backend.refresh(); if (win.showDiff) backend.diff() } }
            ActionButton { symbol: "keys"; ink: win.muted; text: qsTr("Shortcuts"); hint: "F1"; size: win.base; onClicked: help.open() }
        }
    }

    component Sheet: Popup {
        modal: true
        focus: true
        anchors.centerIn: Overlay.overlay
        width: Math.min(win.width-48,460)
        padding: 24
        Material.roundedScale: theme.radius
        background: Rectangle { color: theme.background; border.color: win.line; radius: theme.radius }
        Overlay.modal: Rectangle { color: "#88000000" }
        onClosed: win.focusView()
    }
    Sheet {
        id: createBox
        objectName: "createBox"
        property bool worker: false
        readonly property bool here: worker && (!win.canBranch || (useCurrent.checked && !win.live))
        readonly property var plan: backend.preview
        readonly property int count: plan.context ? plan.context.parts.length : 0
        readonly property bool split: splitJobs.visible && splitJobs.checked
        readonly property string draft: visible && worker ? taskField.text : ""
        onDraftChanged: { splitJobs.checked = false; backend.route(draft, win.workerChoice) }
        Connections {
            target: win
            function onWorkerChoiceChanged() { backend.route(createBox.draft, win.workerChoice) }
        }
        closePolicy: backend.busy ? Popup.NoAutoClose : Popup.CloseOnEscape
        function submit() {
            if (!submitButton.enabled) return
            backend.create(here ? "" : branchField.text.trim(), worker ? taskField.text : "", split ? win.workerChoice : plan.agent || win.workerChoice, split)
        }
        onAboutToShow: backend.report("")
        onOpened: { if (here) taskField.forceActiveFocus(); else branchField.forceActiveFocus() }
        Connections {
            target: backend
            function onCreated() { branchField.clear(); taskField.clear(); useCurrent.checked=false }
        }
        ColumnLayout {
            anchors.fill: parent
            LayoutMirroring.enabled: win.rtl
            LayoutMirroring.childrenInherit: true
            spacing: win.height < 620 ? 6 : 11
            Caption { text: createBox.worker ? qsTr("Dispatch a worker") : qsTr("New worktree"); font.pixelSize: win.base+9; font.weight: Font.DemiBold }
            Minor { Layout.fillWidth: true; text: win.folder ? qsTr("Edits are made directly in this folder.") : createBox.here ? qsTr("Run in %1").arg(win.branch(win.selected)) : qsTr("Branch from %1 at %2").arg(win.branch(win.selected)).arg((win.selected.head || "").substring(0,8)) }
            CheckBox {
                id: useCurrent
                visible: createBox.worker && win.canBranch && !win.live
                text: qsTr("Use the selected worktree")
                enabled: !backend.busy
            }
            Basic.TextField {
                id: branchField
                color: win.fg
                placeholderTextColor: win.muted
                font.pixelSize: win.base+2
                leftPadding: 12; rightPadding: 12
                selectionColor: theme.accent
                selectedTextColor: theme.accentForeground
                objectName: "branchField"
                Layout.fillWidth: true
                visible: !createBox.here
                implicitHeight: 44
                topPadding: 10; bottomPadding: 10
                horizontalAlignment: win.rtl ? Text.AlignRight : Text.AlignLeft
                background: Rectangle { color: win.panel; radius: theme.radius; border.color: branchField.activeFocus ? theme.accent : win.line }
                placeholderText: createBox.split ? qsTr("Branch prefix") : qsTr("New branch name")
                enabled: !backend.busy
                onAccepted: createBox.worker ? taskField.forceActiveFocus() : createBox.submit()
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: win.height>600 ? 114 : 72
                visible: createBox.worker
                Basic.TextArea {
                    id: taskField
                    padding: 12
                    color: win.fg
                    placeholderTextColor: win.muted
                    selectionColor: theme.accent
                    selectedTextColor: theme.accentForeground
                    font.pixelSize: win.base+2
                    objectName: "taskField"
                    enabled: !backend.busy
                    wrapMode: TextEdit.Wrap
                    background: Rectangle { color: win.panel; radius: theme.radius; border.color: taskField.activeFocus ? theme.accent : win.line }
                    placeholderText: qsTr("Describe the worker’s task")
                    Keys.onReturnPressed: event => {
                        if (event.modifiers & Qt.ControlModifier) createBox.submit()
                        else event.accepted = false
                    }
                }
            }
            AgentPicker { objectName: "workerPicker"; Layout.fillWidth: true; visible: createBox.worker; worker: true }
            CheckBox {
                id: splitJobs
                visible: createBox.worker && !createBox.here && createBox.count > 1
                text: qsTr("Dispatch %1 workers in separate branches").arg(createBox.count)
                enabled: !backend.busy
            }
            Minor {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                maximumLineCount: 2
                visible: createBox.worker
                color: createBox.plan.error ? theme.colors.red : win.muted
                text: {
                    const plan = createBox.plan
                    if (!win.provider) return qsTr("Install a supported agent to get started.")
                    if (!createBox.draft.trim()) return qsTr("Laya previews the model locally. Use a list with file paths for parallel tasks.")
                    if (plan.error) return plan.error
                    if (createBox.split) return qsTr("Each task is routed separately using %1.").arg(win.name(win.workerChoice))
                    if (!plan.agent) return qsTr("Choosing a model locally…")
                    const summary = win.name(plan.agent) + "  ·  " + plan.model + "  ·  " + plan.tier
                    return plan.retry ? summary + "\n" + qsTr("One retry on failure with %1").arg(plan.retry) : summary
                }
            }
            Caption { visible: !!backend.error; Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 3; text: backend.error; color: theme.colors.red; font.pixelSize: win.base }
            RowLayout {
                Spacer {}
                ActionButton { text: qsTr("Cancel"); enabled: !backend.busy; onClicked: createBox.close() }
                ActionButton {
                    id: submitButton
                    objectName: "submitButton"
                    primary: true
                    text: backend.busy ? qsTr("Working…") : createBox.worker ? qsTr("Dispatch") : qsTr("Create")
                    enabled: !backend.busy && (createBox.here || !!branchField.text.trim()) && (!createBox.worker || (!!win.provider && !!taskField.text.trim() && !!createBox.plan.agent))
                    onClicked: createBox.submit()
                }
            }
        }
    }
    Sheet {
        id: confirmBox
        objectName: "confirmBox"
        ColumnLayout {
            anchors.fill: parent
            LayoutMirroring.enabled: win.rtl
            LayoutMirroring.childrenInherit: true
            spacing: 18
            Caption { text: qsTr("Close this session?"); font.weight: Font.DemiBold; font.pixelSize: win.base+8 }
            Caption { Layout.fillWidth: true; wrapMode: Text.Wrap; text: qsTr("This stops the agent and clears its terminal history. Your files stay in place.") }
            RowLayout {
                Spacer {}
                ActionButton { text: qsTr("Cancel"); onClicked: confirmBox.close() }
                ActionButton { text: qsTr("Close session"); surface: true; ink: theme.colors.red; onClicked: { confirmBox.close(); backend.stop() } }
            }
        }
    }
    Sheet {
        id: help
        objectName: "help"
        closePolicy: Popup.CloseOnPressOutside | Popup.CloseOnEscape
        ColumnLayout {
            anchors.fill: parent
            LayoutMirroring.enabled: win.rtl
            LayoutMirroring.childrenInherit: true
            spacing: 9
            RowLayout {
                Caption { text: qsTr("Shortcuts"); font.weight: Font.DemiBold; font.pixelSize: win.base+8 }
                Spacer {}
                ActionButton { symbol: "close"; onClicked: help.close() }
            }
            Repeater {
                model: [
                    [qsTr("Open folder"),"Ctrl O"], [win.folder ? qsTr("Find session") : qsTr("Find worktree"),"Ctrl K"],
                    [qsTr("Switch worktree"),"Alt ↑ / ↓"], [qsTr("New worktree"),"Ctrl N"],
                    [qsTr("Start an agent"),"Enter"], [qsTr("Dispatch a worker"),"Ctrl D"],
                    [qsTr("Submit task"),"Ctrl Enter"], [qsTr("Terminal"),"Ctrl T"],
                    [qsTr("Toggle changes"),"Ctrl G"], [qsTr("Refresh"),"Ctrl R"],
                    [qsTr("Copy or paste"),"Ctrl Shift C / V"], [qsTr("Shortcuts"),"F1 / Ctrl ?"],
                    [qsTr("Close window"),"Ctrl W / Q"]
                ].filter((entry, index) => (!win.folder || ![2,3,8].includes(index)) && (win.canBranch || index !== 3))
                delegate: RowLayout {
                    required property var modelData
                    Caption { text: modelData[0]; Layout.fillWidth: true }
                    Minor { text: modelData[1]; font.family: "monospace"; color: theme.accent }
                }
            }
        }
    }
}
