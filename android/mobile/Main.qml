import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Controls.Material
import QtQuick.Dialogs

ApplicationWindow {
    id: root
    width: 430
    height: 800
    visible: true
    title: "Launchpad App " + mobileProductVersion
    property bool german: workspace.language === "de"
    readonly property bool tabletLayout: width >= 760
    Material.theme: workspace.theme === "dark" ? Material.Dark : workspace.theme === "light" ? Material.Light : Material.System
    // Shared presentation tokens; provider state remains in the existing controllers.
    readonly property bool darkMode: workspace.theme === "dark" ||
                        (workspace.theme === "system" && Qt.styleHints.colorScheme === Qt.Dark)
    readonly property color canvasColor: darkMode ? "#10151e" : "#f4f6fa"
    readonly property color surfaceColor: darkMode ? "#1a2331" : "#ffffff"
    readonly property color subtleColor: darkMode ? "#253347" : "#edf2f8"
    readonly property color ink: darkMode ? "#eef3fa" : "#172334"
    readonly property color muted: darkMode ? "#a5b4c8" : "#526378"
    readonly property color outline: darkMode ? "#344459" : "#dce3ed"
    readonly property color accent: darkMode ? "#8abaff" : "#225eb5"
    readonly property color successColor: darkMode ? "#70d6a5" : "#187347"
    readonly property color dangerColor: darkMode ? "#ff9696" : "#b72e37"
    readonly property color warningColor: darkMode ? "#f5c46b" : "#8a5708"
    Material.primary: accent
    Material.accent: accent
    Material.foreground: ink
    Material.background: canvasColor
    color: canvasColor

    component SectionTitle: Label {
        font.pixelSize: 22
        font.weight: Font.DemiBold
        color: root.ink
        wrapMode: Text.Wrap
        Layout.fillWidth: true
    }
    component Secondary: Label {
        color: root.muted
        font.pixelSize: 13
        wrapMode: Text.Wrap
        Layout.fillWidth: true
    }
    component Panel: Frame {
        padding: 14
        Layout.fillWidth: true
        background: Rectangle {
            radius: 14
            color: root.surfaceColor
            border.color: root.outline
        }
    }
    component ActionButton: Button {
        id: actionButton
        property bool primaryAction: false
        property bool destructive: false
        property bool updateAvailable: false
        padding: 9
        horizontalPadding: 12
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        Layout.minimumHeight: 44
        font.pixelSize: 13
        font.weight: Font.Medium
        background: Rectangle {
            implicitHeight: 44
            radius: 9
            color: !actionButton.enabled ? root.subtleColor :
                   actionButton.updateAvailable ? (actionButton.down ? Qt.darker(root.successColor, 1.15) : root.successColor) :
                   actionButton.primaryAction ? (actionButton.down ? Qt.darker(root.accent, 1.15) : root.accent) :
                   actionButton.down ? root.outline : root.subtleColor
            border.color: actionButton.activeFocus ? root.accent : "transparent"
            opacity: actionButton.enabled ? 1 : 0.55
        }
        contentItem: Label {
            text: actionButton.text
            textFormat: Text.PlainText
            font: actionButton.font
            color: !actionButton.enabled ? root.muted :
                   (actionButton.primaryAction || actionButton.updateAvailable) ? (root.darkMode ? "#10151e" : "#ffffff") :
                   actionButton.destructive ? root.dangerColor : root.ink
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            wrapMode: Text.Wrap
        }
    }
    component Metric: Panel {
        id: metric
        property string value: "–"
        property string caption: ""
        property color valueColor: root.ink
        padding: 12
        Layout.preferredWidth: 1
        contentItem: ColumnLayout {
            spacing: 4
            Label {
                text: metric.value
                font.pixelSize: 27
                font.weight: Font.DemiBold
                color: metric.valueColor
            }
            Secondary { text: metric.caption }
        }
    }
    // Original local vector glyphs, independent of platform fonts and trademarks.
    component OverviewGlyph: Canvas {
        property string kind: "package"
        property color strokeColor: root.accent
        Layout.preferredWidth: 24
        Layout.preferredHeight: 24
        onKindChanged: requestPaint()
        onStrokeColorChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const c = getContext("2d")
            c.clearRect(0, 0, width, height)
            c.save()
            c.scale(width / 24, height / 24)
            c.strokeStyle = strokeColor
            c.lineWidth = 1.8
            c.lineCap = "round"
            c.lineJoin = "round"
            c.beginPath()
            switch (kind) {
            case "refresh":
                c.arc(12, 12, 8, -Math.PI * 0.8, Math.PI * 0.15)
                c.moveTo(20, 6); c.lineTo(20, 12); c.lineTo(14, 12)
                c.moveTo(4, 12); c.arc(12, 12, 8, Math.PI, Math.PI * 2.15, true)
                c.moveTo(4, 18); c.lineTo(4, 12); c.lineTo(10, 12)
                break
            case "check":
                c.moveTo(5, 12); c.lineTo(10, 17); c.lineTo(19, 7)
                break
            case "clock":
                c.arc(12, 12, 8, 0, Math.PI * 2)
                c.moveTo(12, 7); c.lineTo(12, 12); c.lineTo(16, 14)
                break
            case "alert":
                c.moveTo(12, 5); c.lineTo(12, 14)
                c.moveTo(12, 18); c.lineTo(12, 19)
                break
            case "home":
                c.moveTo(3, 11); c.lineTo(12, 3); c.lineTo(21, 11)
                c.moveTo(5, 10); c.lineTo(5, 21); c.lineTo(10, 21); c.lineTo(10, 15)
                c.lineTo(14, 15); c.lineTo(14, 21); c.lineTo(19, 21); c.lineTo(19, 10)
                break
            case "git":
                c.moveTo(6, 8); c.lineTo(6, 16); c.moveTo(6, 12); c.lineTo(13, 12)
                c.quadraticCurveTo(18, 12, 18, 7)
                c.moveTo(9, 5); c.arc(6, 5, 3, 0, Math.PI * 2)
                c.moveTo(9, 19); c.arc(6, 19, 3, 0, Math.PI * 2)
                c.moveTo(21, 4); c.arc(18, 4, 3, 0, Math.PI * 2)
                break
            case "build":
                c.arc(12, 12, 9, 0, Math.PI * 2)
                c.moveTo(10, 8); c.lineTo(16, 12); c.lineTo(10, 16); c.closePath()
                break
            case "account":
                c.arc(12, 7, 4, 0, Math.PI * 2)
                c.moveTo(4, 21); c.quadraticCurveTo(4, 13, 12, 13); c.quadraticCurveTo(20, 13, 20, 21)
                break
            case "team":
                c.arc(12, 6, 3, 0, Math.PI * 2)
                c.moveTo(6, 20); c.quadraticCurveTo(6, 12, 12, 12); c.quadraticCurveTo(18, 12, 18, 20)
                c.moveTo(5, 5); c.arc(4, 7, 2.2, -1.1, 1.2)
                c.moveTo(19, 5); c.arc(20, 7, 2.2, 1.9, 4.3)
                c.moveTo(2, 17); c.quadraticCurveTo(2, 12, 6, 12)
                c.moveTo(22, 17); c.quadraticCurveTo(22, 12, 18, 12)
                break
            default:
                c.moveTo(3, 8); c.lineTo(12, 3); c.lineTo(21, 8); c.lineTo(21, 17)
                c.lineTo(12, 22); c.lineTo(3, 17); c.closePath()
                c.moveTo(3, 8); c.lineTo(12, 13); c.lineTo(21, 8)
                c.moveTo(12, 13); c.lineTo(12, 22)
            }
            c.stroke()
            c.restore()
        }
    }
    component NavItem: Button {
        id: nav
        property string glyph: "home"
        property bool active: false
        property bool railMode: false
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        Layout.preferredHeight: railMode ? 46 : 56
        Layout.minimumWidth: 0
        padding: 5
        Accessible.name: text
        background: Rectangle {
            radius: 10
            color: nav.active ? (root.darkMode ? "#253f60" : "#dfedff") : "transparent"
        }
        contentItem: Item {
            GridLayout {
                anchors.centerIn: parent
                width: parent.width
                columns: nav.railMode ? 2 : 1
                rowSpacing: 2
                columnSpacing: 9
                OverviewGlyph {
                    kind: nav.glyph
                    Layout.alignment: Qt.AlignHCenter
                    strokeColor: nav.active ? root.accent : root.muted
                }
                Label {
                    text: nav.text
                    font.pixelSize: nav.railMode ? 13 : 11
                    font.weight: nav.active ? Font.DemiBold : Font.Normal
                    color: nav.active ? root.accent : root.muted
                    Layout.fillWidth: true
                    horizontalAlignment: nav.railMode ? Text.AlignLeft : Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    textFormat: Text.PlainText
                }
            }
        }
    }
    function fieldColor(label, value) {
        const name = String(label).toLowerCase()
        const state = String(value).toLowerCase()
        if (!["status", "build-status", "state", "ergebnis", "conclusion"].includes(name))
            return muted
        if (["success", "successfully built", "published"].includes(state))
            return successColor
        if (["failure", "failed", "failed to build", "failed to upload", "dependency wait", "timed_out", "action_required"].includes(state))
            return dangerColor
        if (["queued", "in_progress", "pending", "waiting", "requested", "needs building", "currently building", "gathering build output", "uploading build", "cancelling build"].includes(state))
            return warningColor
        return muted
    }
    function metricCaption(key) {
        const labels = {
            total: remote.currentActivity ? tr("Current builds", "Aktuelle Builds") : tr("Total", "Gesamt"),
            pending: tr("Waiting / running", "Wartend / laufend"),
            failed: tr("Errors / dependencies", "Fehler / Abhängigkeiten"),
            succeeded: tr("Successful", "Erfolgreich"),
            superseded: remote.currentActivity ? tr("Older attempts", "Ältere Versuche") : tr("Superseded", "Überholt")
        }
        return labels[key] || key
    }
    property bool showHomeActivity: false
    property bool showHomeTools: false
    property bool showHomeTeams: false
    property bool showActivityTools: false
    function homePreviewEntries() {
        let entries = []
        for (const group of remote.personalResources) {
            for (const entry of group.entries.slice(0, 2))
                entries.push(Object.assign({}, entry, {provider: group.provider}))
        }
        return entries
    }
    property bool showAllHomeRepositories: false
    property bool showRepositoryTools: false
    property int checkAfterOpen: 0 // 1 explicit page check, 2 bounded initial check
    property string remoteSearch: ""
    property string packageFilter: "all"
    property int packageSort: 0
    property int branchSort: 0
    readonly property var packageFilters: [
        {key: "all", label: tr("All packages", "Alle Pakete")},
        {key: "available", label: tr("Updates available", "Aktualisierbar")},
        {key: "package_current", label: tr("Current", "Aktuell")},
        {key: "building", label: tr("Build running / queued", "Build läuft / wartet")},
        {key: "failed", label: tr("Build failed", "Build fehlgeschlagen")},
        {key: "setup", label: tr("Setup / mapping outstanding", "Einrichtung / Zuordnung offen")},
        {key: "unknown", label: tr("Unknown package status", "Paketstand unbekannt")}
    ]
    property string logFeedbackText: ""
    property bool showBuildTechnical: false
    property bool showPackageSummaryTechnical: false
    function packageStatusExplanation(state) {
        switch (state) {
        case "import_available": return tr("New source code is available. Launchpad must import it before building.", "Neuer Quellcode verfügbar. Launchpad muss ihn vor dem Paketbau übernehmen.")
        case "import_waiting": return tr("Import requested. Waiting for confirmation.", "Import angefordert. Bestätigung steht noch aus.")
        case "build_available": return tr("A new package build is needed.", "Ein neuer Paketbau ist erforderlich.")
        case "building": return tr("Package build is running or queued.", "Paketbau läuft oder wartet.")
        case "failed": return tr("The last build failed. Open the build history for details.", "Der letzte Paketbau ist fehlgeschlagen. Details stehen in den Builds.")
        case "package_current": return tr("Current package publication confirmed.", "Aktuelle Paketveröffentlichung bestätigt.")
        case "publishing": return tr("Built successfully; publication is still pending.", "Paket gebaut; Veröffentlichung steht noch aus.")
        case "publication_unknown": return tr("Build confirmed; publication not verified.", "Paketbau bestätigt; Veröffentlichung nicht nachgewiesen.")
        case "import_current": return tr("Source imported; current package not confirmed.", "Quellcode importiert; aktuelles Paket nicht bestätigt.")
        case "diverged": return tr("Source revisions differ; update direction is not confirmed.", "Quellstände weichen ab; Aktualisierungsrichtung unklar.")
        default: return tr("Current package status could not be confirmed.", "Aktueller Paketstand konnte nicht bestätigt werden.")
        }
    }
    function packageStatusAction(state) {
        return state === "import_available" ? tr("Import source code", "Quellcode importieren")
            : state === "build_available" ? tr("Request package build", "Paketbau starten")
            : tr("Refresh package", "Paket aktualisieren")
    }
    // Presentation state belongs to the view, not recycled ListView delegates.
    property var expandedDetailRows: ({})
    readonly property int detailViewEpoch: remote.viewEpoch
    onDetailViewEpochChanged: {
        expandedDetailRows = ({})
        showBuildTechnical = false
        showPackageSummaryTechnical = false
    }
    function toggleRowDetails(identity) {
        const next = Object.assign({}, expandedDetailRows)
        if (next[identity]) delete next[identity]
        else next[identity] = true
        expandedDetailRows = next
    }
    function resetScroll() {
        showBuildTechnical = false
        if (page === 3) { accountScroll.updateAnchorActive = false; accountScroll.contentY = 0 }
        else mainScroll.positionViewAtBeginning()
    }
    property var mainPageHistory: []
    property int previousMainPage: 0
    property bool restoringMainPage: false
    readonly property bool canNavigateBack: page !== 0 || mainPageHistory.length > 0
    onPageChanged: {
        const previous = previousMainPage
        previousMainPage = page
        if (!restoringMainPage && previous !== page) {
            if (page === 2) {
                // Use the actual originating view, not a caller's default.
                remoteReturnPage = previous
            } else {
                // A provider view cleared by a main-tab switch is no longer
                // restorable. Keep its actual origin, not a stale request.
                const origin = previous === 2 ? remoteReturnPage : previous
                if (origin !== page) {
                    const history = mainPageHistory.slice()
                    if (!history.length || history[history.length - 1] !== origin)
                        history.push(origin)
                    mainPageHistory = history.slice(-32)
                }
            }
        }
        expandedDetailRows = ({})
        if (page !== 2) { packageFilter = "all"; remoteSearch = ""; checkAfterOpen = 0; launchpadEntry = false }
        if (page === 0) { showHomeActivity = false; showHomeTeams = false; showHomeTools = false }
        showRepositoryTools = false
        Qt.callLater(root.resetScroll)
    }
    property bool pullArmed: false
    property int page: 0
    property int remoteReturnPage: 1
    property bool launchpadEntry: false
    function tr(en, de) { return german ? de : en }
    readonly property string personalGithubOwner: mobileAuth.githubAccount || mobileAuth.githubStoredAccount || workspace.account
    function openProjectPackages(identity) {
        if (remote.openProjectRecipes(identity) || remote.openRepositoryScope("project:" + identity)) {
            remoteSearch = ""; packageFilter = "all"; remoteReturnPage = 0; page = 2
            checkAfterOpen = 2
        } else page = 1
    }
    function openProjectGithub(identity) {
        if (remote.openRepositoryScope("project:" + identity)) {
            remoteSearch = ""; packageFilter = "all"; remoteReturnPage = 0; page = 2
            checkAfterOpen = 2
        }
    }
    function openPersonalPackages(check, category) {
        if (remote.openHomeRepositories()) {
            remoteSearch = ""; packageFilter = category || "all"; remoteReturnPage = 0; page = 2
            checkAfterOpen = check ? 1 : (!category || category === "all" ? 2 : 0)
        } else { page = 3 }
    }
    function openHomeEntry(provider, key) {
        const github = provider === "github"
        if (github ? remote.openExactRepository(key) : remote.openPersonalRecipe(key)) {
            remoteSearch = ""; packageFilter = "all"; remoteReturnPage = 0; page = 2
            checkAfterOpen = github ? 1 : 0
        }
    }
    function openOwnedGithubRepositories() {
        if (remote.openHomeOwnedRepositories()) {
            remoteSearch = ""; packageFilter = "all"; remoteReturnPage = 0; page = 2
            checkAfterOpen = 2
        }
    }
    function openPersonalRecipes(check, category) {
        if (category && category !== "all" ? remote.openPersonalTaskPackages() : remote.openPersonalRecipePackages()) {
            remoteSearch = ""; packageFilter = category || "all"; remoteReturnPage = 0; page = 2
            checkAfterOpen = check ? 1 : (!category || category === "all" ? 2 : 0)
        } else { page = 3 }
    }
    function openTeamArea(owner, view, check) {
        if (remote.openTeamResource(owner, view)) {
            remoteSearch = ""; packageFilter = "all"; remoteReturnPage = view === "archives" ? 4 : 0; page = 2
            checkAfterOpen = view === "team_packages" ? (check ? 1 : 2) : 0
        }
    }
    function teamPreview(owner) {
        return remote.teamResources.find(p => p.owner === owner) || {entries: [], more: false, error: "", loaded: false, busy: false}
    }
    function teamChoices() {
        let teams = remote.membershipChoices.filter(item => item.provider === "launchpad")
        let configured = workspace.ownerContext.launchpad
        if (configured && !teams.some(item => item.owner === configured))
            teams.push({owner: configured, provider: "launchpad"})
        return teams
    }
    function chainState(state) {
        const labels = {
            draft: tr("Draft", "Vorschlag"), active: tr("Active", "Aktiv"), paused: tr("Paused", "Pausiert"),
            complete: tr("Complete", "Abgeschlossen"), published: tr("Published", "Veröffentlicht"),
            ready: tr("Step ready", "Einzelschritt bereit"), dependency_wait: tr("Waiting for predecessor", "Wartet auf Vorgänger"),
            waiting: tr("Tracking", "Wird verfolgt"), repair: tr("Repair receipt", "Reparaturbeleg"),
            build_receipt: tr("Build receipt", "Buildbeleg"), import_receipt: tr("Import receipt", "Importbeleg"),
            setup: tr("Setup receipt", "Einrichtungsbeleg"), failed: tr("Failed", "Fehlgeschlagen"),
            changed: tr("Plan changed", "Plan geändert"), saved: tr("Unchecked", "Ungeprüft"),
            checked: tr("Checked", "Geprüft"), unknown: tr("Unconfirmed", "Nicht bestätigt"),
            unconfirmed: tr("Check request", "Auftrag erneut prüfen"), stopped: tr("Check target", "Ziel erneut prüfen")
        }
        return labels[state] || state
    }
    function confirmChainAction(mode, index) {
        const reviewed = mode === "adopt" ? remote.chainProposalText
            : mode === "repair" ? remote.repairAutomaticText(remote.revision) : remote.chainActionText(mode, index, remote.revision)
        if (!reviewed) return
        chainConfirm.mode = mode
        chainConfirm.stepIndex = index
        chainConfirm.openedRevision = remote.revision
        chainConfirm.reviewed = reviewed
        chainConfirm.open()
    }
    function openStartGithub() {
        if (remote.openHomeOwnedRepositories()) {
            launchpadEntry = false
            remoteSearch = ""; packageFilter = "all"; page = 2; checkAfterOpen = 0
        } else page = 3
    }
    function openStartLaunchpad() {
        openLaunchpadSection("archives")
    }
    function openLaunchpadTools() {
        if (remote.commandBusy) return
        remote.clear()
        page = 5
    }
    function openLaunchpadSection(view) {
        if (remote.commandBusy) return
        if (view === "activity") { page = 4; return }
        if (remote.openAccount(view)) {
            remoteSearch = ""; packageFilter = "all"; page = 2; checkAfterOpen = 0
            launchpadEntry = true
        } else page = 3
    }
    function navigateMain(key) {
        if (remote.commandBusy) return
        if (key === "github") { openStartGithub(); return }
        if (key === "launchpad") { openStartLaunchpad(); return }
        if (key === "projects") { remote.clear(); page = 1; return }
        if (key === "packages") {
            if (workspace.selectedProject.id) openProjectPackages(workspace.selectedProject.id)
            else if (workspace.ownerContext.team && workspace.ownerContext.launchpad)
                openTeamArea(workspace.ownerContext.launchpad, "team_packages", false)
            else openPersonalRecipes(false)
        } else {
            remote.clear()
            page = key === "home" ? 0 : key === "builds" ? 4 : 3
        }
    }
    readonly property string activeMainArea: {
        if (page === 1) return "projects"
        if (page === 3) return "accounts"
        if (page === 5) return "launchpad"
        if (page !== 2) return "home"
        if (remote.repositoryScope.startsWith("project:")) return "projects"
        if (remote.providerArea === "github") return "github"
        if (remote.providerArea === "launchpad") return "launchpad"
        return remoteReturnPage === 1 ? "projects" : remoteReturnPage === 3 ? "accounts" :
               remoteReturnPage === 5 ? "launchpad" : "home"
    }
    function mainNavigationActive(key) {
        return key === activeMainArea
    }
    function mainNavigation() {
        return [{key: "home", glyph: "home", label: tr("Home", "Start")},
                {key: "github", glyph: "git", label: "GitHub"},
                {key: "launchpad", glyph: "package", label: "Launchpad"},
                {key: "projects", glyph: "team", label: tr("Projects", "Projekte")},
                {key: "accounts", glyph: "account", label: tr("Settings", "Setup")}]
    }
    function matchesPackageTask(row, category) {
        return category === "all" || row.packageTaskCategories.includes(category)
    }
    function pageStatusCount(category) {
        return remote.rows.filter(r => r.packageState !== "" &&
            matchesPackageTask(r, category)).length
    }
    function outstandingPackageRows() {
        const rows = remote.homeTaskInventory ? filteredRemoteRows() : remote.rows
        return rows.filter(r => r.packageCanCompare && r.packageNeedsCheck)
    }
    function checkOutstanding() {
        const ids = outstandingPackageRows().map(r => r.index)
        if (ids.length) remote.comparePackages(ids, remote.revision)
    }
    function statusText(state) {
        const labels = {
            package_current: tr("Current", "Aktuell"), available: tr("Outdated · update available", "Veraltet · aktualisierbar"),
            failed: tr("Build error", "Buildfehler"), building: tr("Building", "Build läuft"),
            unchecked: tr("Unchecked", "Noch nicht geprüft"), unmapped: tr("No confirmed package", "Kein Paket zugeordnet"),
            import_current: tr("Import current · package unverified", "Import aktuell · Paket unbestätigt"),
            import_waiting: tr("Import pending", "Import ausstehend"),
            choose: tr("Select recipe / target", "Rezept / Ziel auswählen"),
            checking: tr("Checking…", "Wird geprüft …"), queued: tr("Waiting", "Wartet")
        }
        return labels[state] || tr("Unknown", "Unbekannt")
    }
    function packageLifecycle(source) {
        let parts = []
        if (source.buildState) parts.push(tr("Source build: ", "Quellpaket-Build: ") + remote.displayState("State", source.buildState, german))
        if (source.binaryState === "building") parts.push(tr("Binary builds running / queued", "Binär-Builds laufen / warten"))
        else if (source.binaryState === "failed") parts.push(tr("Binary build failed", "Binär-Build fehlgeschlagen"))
        else if (source.binaryState === "built") parts.push(tr("Binary builds successful", "Binär-Builds erfolgreich"))
        if (source.publicationState === "observed") parts.push(tr("Binary publication observed", "Binärpublikation nachgewiesen"))
        else if (source.publicationState === "waiting") parts.push(tr("Publication pending", "Veröffentlichung ausstehend"))
        else if (source.publicationState === "unknown") parts.push(tr("Publication unverified", "Veröffentlichung unbestätigt"))
        else if (source.sourcePublished) parts.push(source.sourceCurrent ? tr("Source published", "Quellpaket veröffentlicht") : tr("Source published · current commit unverified", "Quellpaket veröffentlicht · aktueller Commit nicht bestätigt"))
        return parts.join(" · ")
    }
    function openObservedPackageBuild(index, revision, kind, link) {
        if (remote.openPackageBuild(index, revision, kind, link)) {
            remoteSearch = ""
            Qt.callLater(resetScroll)
        }
    }
    function openObservedPackageFailure(index, revision, kind, link) {
        if (remote.openPackageFailure(index, revision, kind, link)) {
            remoteSearch = ""
            Qt.callLater(resetScroll)
        }
    }
    function matrixArchiveLabel(link) {
        const parts = String(link || "").split("/")
        const archive = parts.indexOf("+archive")
        return archive > 0 && parts.length > archive + 2
            ? parts[archive - 1].replace(/^~/, "") + " / " + parts[archive + 2]
            : (parts[parts.length - 1] || "—")
    }
    function matrixRows(rows) {
        let entries = []
        for (const row of rows) {
            for (const source of (row.packageSourceStates || [])) {
                entries.push({name: row.packageSourceName || row.heading, index: row.index,
                              revision: row.revision, source: source})
            }
            if (!(row.packageSourceStates || []).length)
                entries.push({name: row.packageSourceName || row.heading, index: row.index,
                              revision: row.revision, source: {archive: "", archiveLink: "", series: "",
                                  seriesLink: "", state: "unknown", architectureBuilds: []}})
        }
        return entries
    }
    function compactTargetSummary(sources, fallback) {
        if (!sources.length) return fallback || ""
        let groups = new Map()
        for (const source of sources) {
            const archive = source.archive || tr("Unknown PPA", "Unbekannte PPA")
            if (!groups.has(archive)) groups.set(archive, new Set())
            if (source.series) groups.get(archive).add(source.series)
        }
        // At most one archive name on a collapsed multi-target card.
        // Counts refer only to the observed target rows, never total inventory.
        const first = groups.entries().next().value
        if (groups.size === 1) {
            const series = Array.from(first[1])
            return first[0] + (series.length ? " · " + series.slice(0, 2).join(", ") : "") +
                   (series.length > 2 ? " +" + (series.length - 2) : "") +
                   (sources.length > series.length && sources.length > 1 ? " · " + sources.length + tr(" targets", " Ziele") : "")
        }
        return first[0] + " +" + (groups.size - 1) + " PPA · " + sources.length + tr(" targets", " Ziele")
    }
    function setupStateText(state) {
        const labels = {
            complete: tr("Setup confirmed", "Einrichtung bestätigt"),
            cancelled: tr("Paused", "Angehalten"),
            conflict: tr("Review required", "Konflikt – Plan prüfen"),
            error: tr("Read failed", "Prüfung fehlgeschlagen"),
            unconfirmed: tr("Confirmation pending", "Bestätigung steht aus"),
            waiting: tr("Waiting for Launchpad", "Warte auf Launchpad"),
            confirmed: tr("Confirmed", "Bestätigt"),
            accepted: tr("Build requested", "Build beauftragt"),
            observed: tr("Build observed", "Build beobachtet"),
            pending: tr("Pending", "Ausstehend")
        }
        return labels[state] || state
    }
    function setupStateColor(state) {
        if (["complete", "confirmed", "accepted", "observed"].includes(state)) return successColor
        if (["unconfirmed", "waiting"].includes(state)) return warningColor
        if (["conflict", "error"].includes(state)) return dangerColor
        return muted
    }
    function setupStepText(key) {
        // QML's parser treats import as a reserved word. Use explicit
        // string cases rather than a bare import property in a JS object.
        switch (key) {
        case "project": return tr("Launchpad project", "Launchpad-Projekt")
        case "import": return tr("Create Git import", "Git-Import anlegen")
        case "import_ref": return tr("Imported branch", "Importierten Branch bestätigen")
        case "packaging_import": return tr("Packaging import", "Packaging-Import anlegen")
        case "packaging_import_ref": return tr("Imported packaging branch", "Packaging-Import bestätigen")
        case "packaging_ref": return tr("Packaging branch", "Packaging-Branch bestätigen")
        case "recipe": return tr("Build recipe", "Build-Rezept")
        case "repair-recipe": return tr("Update recipe branch", "Rezeptzweig aktualisieren")
        case "repair-import": return tr("Import repaired revision", "Korrigierten Commit importieren")
        case "repair-build": return tr("Request repair build", "Reparaturbuild anfordern")
        case "repair-publication": return tr("Verify publication", "Veröffentlichung prüfen")
        default:
            if (key.startsWith("build:"))
                return tr("Request build · ", "Build anfordern · ") + key.slice(6)
            return key
        }
    }
    function statusColor(state) {
        return state === "package_current" ? successColor : state === "failed" ? dangerColor :
               state === "available" ? accent : state === "building" ? warningColor : muted
    }
    function openFilteredPackages(category) {
        if (workspace.ownerContext.team ? remote.openTeamPackages() : remote.openContextRepositories()) {
            remoteSearch = ""; remoteReturnPage = 0; page = 2; packageFilter = category
        } else { page = 3 }
    }
    function filteredRemoteRows() {
        if (remote.repositoryTargetName !== "") return remote.rows
        if (remote.isBuildDetails && !showBuildTechnical) return []
        let rows = remote.rows.filter(r => remote.isPackageList
            ? matchesPackageTask(r, packageFilter) &&
              [r.heading, r.packageSourceName || "", r.packageDailyPpa || ""].some(value => value.toLowerCase().includes(remoteSearch.trim().toLowerCase()))
            : JSON.stringify(r).toLowerCase().includes(remoteSearch.toLowerCase()))
        if (remote.isPackageList && packageSort !== 0)
            rows.sort((a, b) => (packageSort === 1 ? 1 : -1) * (a.packageSourceName || a.heading).toLowerCase().localeCompare((b.packageSourceName || b.heading).toLowerCase()))
        if (remote.isBranchList) {
            rows.sort((a, b) => {
                const nameOrder = a.heading.toLowerCase().localeCompare(b.heading.toLowerCase())
                if (branchSort === 2) return nameOrder
                if (!a.branchDate && b.branchDate) return 1
                if (a.branchDate && !b.branchDate) return -1
                if (a.branchDate !== b.branchDate)
                    return (branchSort === 1 ? 1 : -1) * a.branchDate.localeCompare(b.branchDate)
                return nameOrder
            })
        }
        return rows
    }
    function backRemote() {
        root.remoteSearch = ""
        if (!remote.back()) {
            root.packageFilter = "all"
            restoringMainPage = true
            try { page = remoteReturnPage } finally { restoringMainPage = false }
        } else {
            if (!remote.homeTaskInventory) root.packageFilter = "all"
            resetScroll()
        }
    }
    function navigateBack() {
        if (page === 2) {
            backRemote()
            return
        }
        const history = mainPageHistory.slice()
        while (history.length && history[history.length - 1] === page) history.pop()
        const previous = history.length ? history.pop() : 0
        mainPageHistory = history
        restoringMainPage = true
        try { page = previous } finally { restoringMainPage = false }
    }
    function resetNavigationContext() {
        mainPageHistory = []
        restoringMainPage = true
        try {
            if (page === 2) page = 1
            previousMainPage = page
            remoteReturnPage = 1
        } finally { restoringMainPage = false }
    }
    function followResult(index, action, revision) {
        // follow() clears the current page synchronously. A virtualized
        // delegate may be destroyed before it returns; keep navigation and
        // subsequent search/scroll updates in this persistent window scope.
        if (remote.follow(index, action, revision)) {
            remoteSearch = ""
            Qt.callLater(resetScroll)
        }
    }
    function openAutomaticPackage(index, revision) {
        if (remote.openAutomaticSetup(index, revision)) {
            remoteSearch = ""
            Qt.callLater(resetScroll)
        }
    }
    function openPackageDestination(index, revision, setup) {
        // Navigation can synchronously destroy the originating list delegate.
        const opened = setup ? remote.openPackageSetup(index, revision)
                             : remote.openPackageTargets(index, revision)
        if (opened) {
            remoteSearch = ""
            Qt.callLater(resetScroll)
        }
    }
    function repositoryScopeOptions() {
        const choices = [
            {key: "own", label: tr("My repositories", "Meine Repositories")},
            {key: "shared", label: tr("All accessible repositories", "Alle freigegebenen Repositories")}
        ]
        for (const project of workspace.projects) {
            if (project.repositoryCount > 0)
                choices.push({key: "project:" + project.id, label: project.name})
        }
        choices.push({key: "public", label: tr("My public repositories", "Meine öffentlichen Repositories")})
        if (remote.repositoryScope === "exact") choices.push({key: "exact", label: tr("Exact repository", "Direkt geöffnetes Repository")})
        return choices
    }
    function chooseRepositoryScope(scope) {
        if (scope !== remote.repositoryScope && scope.startsWith("project:")) {
            if (workspace.selectProject(scope.slice(8))) root.openProjectPackages(scope.slice(8))
            return
        }
        if (scope !== remote.repositoryScope && remote.openRepositoryScope(scope)) {
            remoteSearch = ""; packageFilter = "all"; checkAfterOpen = 0
            Qt.callLater(resetScroll)
        }
    }
    function actionTitle(action) {
        const labels = {
            organization_repositories: tr("GitHub repositories", "GitHub-Repositories"),
            team_repositories: tr("Launchpad repositories", "Launchpad-Repositories"),
            team_archives: tr("PPAs", "PPAs"), team_recipes: tr("Recipes", "Rezepte"),
            package_refresh: tr("Refresh package", "Paket aktualisieren"),
            commit_packaging_repair: tr("Commit reviewed repair", "Geprüften Vorschlag committen"),
            debian_editor: tr("Edit Debian packaging", "Debian-Paketierung bearbeiten"),
            debian_edit_file: tr("Edit file", "Datei bearbeiten"),
            debian_review: tr("Review all file changes", "Alle Dateiänderungen prüfen"),
            debian_quilt_change: tr("Patch order / activation", "Patch-Reihenfolge / Aktivierung"),
            debian_quilt_add: tr("Add existing patch", "Vorhandenen Patch hinzufügen"),
            debian_quilt_new: tr("Create patch", "Patch anlegen"),
            use_existing_repair: tr("Use verified existing fix and continue build", "Vorhandene Korrektur übernehmen und Build fortsetzen"),
            advance_repair_followup: tr("Request import / package build", "Import / Paketbau anfordern"),
            team_package_status: tr("Check package status", "Paketstatus prüfen"),
            inspect_project: tr("Inspect project chain", "Projektkette prüfen"),
            assistant_repository: tr("Create GitHub repository", "GitHub-Repository erstellen"),
            assistant_project: tr("Register Launchpad project", "Launchpad-Projekt registrieren"),
            assistant_import: tr("Create Git import", "Git-Import erstellen"),
            assistant_recipe: tr("Create recipe", "Rezept erstellen"),
            assistant_build: tr("Request build", "Build anfordern"),
            assistant_setup_review: tr("Configure package setup", "Paketierung konfigurieren"),
            assistant_adopt_template: tr("Adopt Debian packaging", "Debian-Paketierung übernehmen"),
            assistant_commit_adoption: tr("Commit reviewed packaging", "Geprüfte Paketierung committen"),
            assistant_edit_adoption: tr("Edit Quilt file", "Quilt-Datei bearbeiten"),
            assistant_compare_adoption: tr("Find packaging updates", "Fremdpaketierung auf Updates prüfen"),
            assistant_prepare_sync: tr("Prepare synchronization", "Synchronisierungsentwurf erstellen"),
            assistant_edit_sync: tr("Merge file manually", "Datei manuell zusammenführen"),
            assistant_commit_sync: tr("Commit synchronization", "Synchronisierung committen"),
            sync_recipes: tr("Review existing recipes", "Vorhandene Rezepte prüfen"),
            sync_source_import: tr("Source import", "Quellimport"),
            sync_packaging_import: tr("Packaging import", "Packaging-Import"),
            sync_version: tr("Apply proposed version", "Versionsvorschlag speichern"),
            sync_import: tr("Request selected import", "Import anfordern"),
            sync_build: tr("Request verified build", "Geprüften Build anfordern"),
            sync_continue: tr("Update imports, then request build", "Importe aktualisieren, anschließend Build anfordern"),
            sync_diagnose_build: tr("Analyze build failure", "Fehler analysieren und beheben"),
            sync_repair_status: tr("Open repair status", "Reparaturstatus öffnen"),
            assistant_setup_confirm: tr("Start automatic package setup", "Automatische Paketierung starten"),
            assistant_setup_advance: tr("Check again", "Erneut prüfen"),
            assistant_setup_cancel: tr("Pause setup job", "Anhalten"),
            copy_review: tr("Copy or compare source", "Quelle kopieren oder vergleichen"),
            copy_package: tr("Submit package copy", "Kopierauftrag senden"),
            copy_batch: tr("Copy multiple packages", "Mehrere Pakete kopieren"),
            copy_details: tr("Copy details", "Kopierdetails"), compare_copy: tr("Compare publications", "Publikationen vergleichen"),
            remove_source: tr("Remove source publication", "Quellpublikation entfernen"), check_copy: tr("Check copy status", "Kopierstatus prüfen"),
            create_ppa: tr("Create public PPA", "Öffentliche PPA erstellen"), save_ppa: tr("Edit PPA", "PPA bearbeiten"),
            save_architectures: tr("Edit architectures", "Architekturen bearbeiten"), add_dependency: tr("Add dependency", "Abhängigkeit hinzufügen"),
            priority_dependency: tr("Change priority", "Priorität ändern"), remove_dependency: tr("Remove dependency", "Abhängigkeit entfernen"),
            create_recipe: tr("Create recipe", "Rezept erstellen"), save_recipe_text: tr("Edit recipe text", "Rezepttext bearbeiten"),
            save_recipe_settings: tr("Edit settings", "Einstellungen bearbeiten"), set_recipe_target: tr("Set daily target", "Daily-Ziel setzen"),
            request_recipe_build: tr("Request build", "Build anfordern"), request_import: tr("Request import", "Import anfordern"),
            import_create: tr("New Git import", "Neuer Git-Import"), create_import: tr("Create Git import", "Git-Import erstellen"),
            create_repo: tr("Create repository", "Repository erstellen"), edit_description: tr("Edit description", "Beschreibung bearbeiten"),
            archive_repo: tr("Archive repository", "Repository archivieren"), restore_repo: tr("Restore repository", "Repository reaktivieren"),
            delete_preview: tr("Review deletion", "Löschung prüfen"), delete_repo: tr("Delete repository", "Repository löschen"),
            retry_build: tr("Retry build", "Build wiederholen"), cancel_build: tr("Cancel build", "Build abbrechen"),
            dispatch: tr("Start workflow", "Workflow starten"), cancel_run: tr("Cancel run", "Run abbrechen"),
            rerun_failed: tr("Rerun failed jobs", "Fehlgeschlagene Jobs wiederholen"),
            rerun_job: tr("Rerun job", "Job wiederholen"),
            checks: tr("Check runs", "Check Runs"), annotations: tr("Annotations", "Annotationen"),
            issues: tr("Open issues", "Offene Issues"), issues_closed: tr("Closed issues", "Geschlossene Issues"),
            issue_detail: tr("Issue details", "Issue-Details"), issue_comments: tr("Comments", "Kommentare"),
            issue_create: tr("Create issue", "Issue erstellen"), issue_edit: tr("Edit issue", "Issue bearbeiten"),
            issue_comment: tr("Write comment", "Kommentar verfassen"), issue_close: tr("Close issue", "Issue schließen"),
            issue_reopen: tr("Reopen issue", "Issue wieder öffnen"),
            issue_labels: tr("Labels", "Labels"), issue_assignees: tr("Assignees", "Zuweisungen"),
            issue_milestones: tr("Milestones", "Meilensteine"),
            issue_metadata_add: tr("Add", "Hinzufügen"), issue_metadata_remove: tr("Remove", "Entfernen"),
            issue_metadata_set: tr("Set milestone", "Meilenstein übernehmen"),
            repo_labels: tr("Repository labels", "Repository-Labels"), repo_milestones: tr("Repository milestones", "Repository-Meilensteine"),
            lp_bugs: tr("Open Launchpad bugs", "Offene Launchpad Bugs"), lp_bugs_all: tr("All Launchpad bugs", "Alle Launchpad Bugs"),
            lp_bug_detail: tr("Bug details", "Bug-Details"), lp_bug_comments: tr("Bug comments", "Bug-Kommentare"),
            lp_bug_edit: tr("Edit bug", "Bug bearbeiten"), lp_bug_task: tr("Status / assignment", "Status / Zuweisung"),
            lp_bug_comment: tr("Write comment", "Kommentar verfassen"),
            lp_bug_create: tr("Create project bug", "Projekt-Bug erstellen"), lp_bug_milestone: tr("Assign milestone", "Meilenstein zuweisen"),
            catalog_create: tr("Create entry", "Eintrag erstellen"), catalog_edit: tr("Edit entry", "Eintrag bearbeiten"),
            artifacts: tr("Artifacts", "Artefakte"),
            attempt_choices: tr("Attempts / compare", "Versuche / Vergleich"),
            comparison_choices: tr("Compare with", "Vergleichen mit"),
            comparison: tr("Compare", "Vergleichen"),
            log: tr("Open log", "Log öffnen"), jobs: "Jobs", runs: "Runs",
            workflows: "Workflows", branches: "Branches", repositories: "Repositories",
            repository_workspace: tr("Open repository", "Repository öffnen"),
            source_tree: tr("Source code / folder", "Quellcode / Ordner"), source_blob: tr("Open file", "Datei öffnen"),
            pulls: tr("Open pull requests", "Offene Pull Requests"), pulls_closed: tr("Closed pull requests", "Geschlossene Pull Requests"),
            fork_pulls: tr("Fork pull requests", "Fork-Pull-Requests"),
            upstreams: tr("Upstream repositories", "Upstream-Repositories"),
            pull_create: tr("Create pull request", "Pull Request erstellen"),
            pull_create_upstream: tr("Create upstream pull request", "Pull Request zum Upstream erstellen"),
            pull_comment: tr("Write comment", "Kommentar verfassen"),
            pull_review: tr("Submit review", "Review abgeben"),
            pull_merge: tr("Merge pull request", "Pull Request mergen"),
            pull_inline_comment: tr("Write inline comment", "Inline-Kommentar verfassen"),
            pull_detail: tr("Pull request details", "Pull-Request-Details"), pull_files: tr("Changed files", "Geänderte Dateien"),
            pull_reviews: "Reviews", pull_comments: tr("Comments", "Kommentare"), pull_inline: tr("Inline comments", "Inline-Kommentare"),
            dashboard: tr("Dashboard", "Build-Übersicht"), builds: tr("Binary builds", "Binär-Builds"), packages: tr("Sources", "Quellpakete"),
            binaries: tr("Binaries", "Binärpakete"), details: tr("PPA details", "PPA-Details"),
            architectures: tr("Architectures", "Architekturen"), source_builds: tr("Source builds", "Builds der Quelle"),
            source_binaries: tr("Source binaries", "Binärpublikationen der Quelle"),
            recipe_details: tr("Recipe details", "Rezeptdetails"), recipe_builds: tr("Recipe builds", "Rezept-Builds"),
            project_overview: tr("Project chain", "Projektkette"), import_details: tr("Import details", "Importdetails"),
            repository_recipes: tr("Associated recipes", "Zugeordnete Rezepte"),
            recipe_target_ppa: tr("Open target PPA", "Ziel-PPA öffnen"),
            ppa_repository_links: tr("GitHub sources and targets", "GitHub-Quellen und Ziele"), build_details: tr("Build details", "Build-Details")
        }
        return labels[action] || action
    }
    function openResource(kind, value, view) {
        if (remote.open(kind, value, view)) { root.remoteSearch = ""; remoteReturnPage = 1; page = 2 }
    }
    Connections {
        target: remote
        function onChanged() {
            if (root.checkAfterOpen && root.page === 2 && remote.isPackageList && remote.loaded && !remote.busy) {
                const mode = root.checkAfterOpen
                const revision = remote.revision
                root.checkAfterOpen = 0
                Qt.callLater(function() {
                    if (root.page !== 2 || remote.revision !== revision || remote.busy) return
                    if (mode === 1) root.checkOutstanding()
                    else remote.compareInitialPackages(revision)
                })
            }
        }
    }

    Connections {
        target: workspace
        function onChanged() { root.resetNavigationContext() }
    }

    Connections {
        target: mobileAuth
        function onIdentityChanged() { root.resetNavigationContext() }
    }

    // Qt 6.9+ automatically insets ApplicationWindow.contentItem for the
    // platform safe area. Keep all interactive chrome INSIDE that content
    // item; ApplicationWindow.header/footer themselves are not inset.
    ColumnLayout {
        id: mobileShell
        objectName: "mobileShell"
        anchors.fill: parent
        spacing: 0
        Rectangle {
            id: topBar
            objectName: "mobileTopBar"
            color: root.surfaceColor
            Layout.fillWidth: true
            Layout.preferredHeight: Math.max(64, headerRow.implicitHeight + 12)
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: root.outline }
            RowLayout {
                id: headerRow
                anchors.fill: parent
                anchors.leftMargin: 16
                anchors.rightMargin: 10
                anchors.topMargin: 6
                anchors.bottomMargin: 6
                ToolButton {
                    objectName: "mobileBackButton"
                    visible: root.canNavigateBack
                    text: "‹"
                    font.pixelSize: 30
                    Accessible.name: root.tr("Back", "Zurück")
                    onClicked: root.navigateBack()
                }
                OverviewGlyph {
                    kind: "package"
                    Layout.preferredWidth: 30
                    Layout.preferredHeight: 30
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    Label {
                        Layout.fillWidth: true
                        text: "Launchpad App"
                        color: root.ink
                        font.pixelSize: 20
                        font.weight: Font.DemiBold
                        elide: Text.ElideRight
                    }
                    Secondary {
                        objectName: "mobileVersionLabel"
                        text: "Version " + mobileProductVersion
                        wrapMode: Text.NoWrap
                        elide: Text.ElideRight
                    }
                }
                ToolButton {
                    objectName: "appearanceButton"
                    contentItem: Item {
                        implicitWidth: 24
                        implicitHeight: 24
                        Canvas {
                            objectName: "appearanceGlyph"
                            anchors.centerIn: parent
                            width: 24; height: 24
                            property string themeMode: workspace.theme
                            property color strokeColor: root.ink
                            onThemeModeChanged: requestPaint()
                            onStrokeColorChanged: requestPaint()
                            onPaint: {
                                const c = getContext("2d")
                                c.clearRect(0, 0, width, height)
                                c.strokeStyle = strokeColor
                                c.fillStyle = strokeColor
                                c.lineWidth = 1.8
                                c.lineCap = "round"
                                c.beginPath()
                                if (themeMode === "dark") {
                                    c.arc(12, 12, 8, 0.8, 4.7)
                                    c.quadraticCurveTo(8, 13, 17.6, 17.7)
                                    c.closePath()
                                } else if (themeMode === "light") {
                                    c.arc(12, 12, 4.5, 0, 2 * Math.PI)
                                    for (let i = 0; i < 8; ++i) {
                                        const a = i * Math.PI / 4
                                        c.moveTo(12 + 7*Math.cos(a), 12 + 7*Math.sin(a))
                                        c.lineTo(12 + 10*Math.cos(a), 12 + 10*Math.sin(a))
                                    }
                                } else {
                                    c.arc(12, 12, 8, 0, 2 * Math.PI)
                                }
                                c.stroke()
                                if (themeMode === "system") {
                                    c.beginPath()
                                    c.arc(12, 12, 8, -Math.PI/2, Math.PI/2)
                                    c.closePath()
                                    c.fill()
                                }
                            }
                        }
                    }
                    Accessible.name: root.tr("Change appearance", "Darstellung wechseln")
                    onClicked: workspace.setTheme(workspace.theme === "system" ? "light" : workspace.theme === "light" ? "dark" : "system")
                }
                ToolButton {
                    text: root.german ? "DE" : "EN"
                    onClicked: workspace.setLanguage(root.german ? "en" : "de")
                    Accessible.name: root.tr("Change language", "Sprache ändern")
                }
            }
        }

        // Keep package feedback outside the scrollable header.
        Rectangle {
            objectName: "packageReadStrip"
            visible: root.page === 2 && remote.isPackageList && remote.busy
            Layout.fillWidth: true
            Layout.preferredHeight: 72
            color: root.surfaceColor
            RowLayout {
                anchors.fill: parent
                anchors.margins: 8
                spacing: 8
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    spacing: 2
                    Label {
                        objectName: "packageReadStripTitle"
                        Layout.fillWidth: true
                        text: remote.readCancelling ? root.tr("Cancelling…", "Abbruch läuft …") :
                              (remote.packageProgress ? remote.packageProgress + " · " : "") +
                              (remote.readActivity ? remote.readActivity.split("/").pop() : root.tr("Loading packages", "Pakete werden geladen"))
                        color: root.ink
                        font.weight: Font.DemiBold
                        elide: Text.ElideRight
                        textFormat: Text.PlainText
                    }
                    Label {
                        objectName: "packageReadStripPhase"
                        Layout.fillWidth: true
                        text: remote.readCancelling
                            ? root.tr("Finished results are kept.", "Fertige Ergebnisse bleiben erhalten.")
                            : (remote.readPhase || root.tr("Waiting for response…", "Warte auf Antwort …"))
                        color: root.muted
                        font.pixelSize: 11
                        elide: Text.ElideRight
                        textFormat: Text.PlainText
                    }
                    ProgressBar {
                        Layout.fillWidth: true
                        from: 0
                        to: remote.packageProgress ? Math.max(1, Number(remote.packageProgress.split("/")[1])) : 1
                        value: remote.packageProgress ? Number(remote.packageProgress.split("/")[0]) : 0
                        indeterminate: !remote.packageProgress
                    }
                }
                ToolButton {
                    objectName: "cancelPackageReadStrip"
                    text: root.tr("Cancel", "Abbrechen")
                    enabled: !remote.readCancelling
                    onClicked: remote.cancelRead()
                }
            }
        }

        // One active scrolling viewport per page. Settings use a dedicated
        // Flickable; result pages retain the existing virtualized ListView.
        RowLayout {
            id: mobileBody
            objectName: "mobileBody"
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0
            spacing: 0
            Rectangle {
                objectName: "tabletNavigation"
                visible: root.tabletLayout
                Layout.preferredWidth: 156
                Layout.fillHeight: true
                color: root.surfaceColor
                Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: root.outline }
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 5
                    Repeater {
                        model: root.mainNavigation()
                        delegate: NavItem {
                            required property var modelData
                            objectName: "tabletNav_" + modelData.key
                            railMode: true
                            glyph: modelData.glyph
                            text: modelData.label
                            active: root.mainNavigationActive(modelData.key)
                            onClicked: root.navigateMain(modelData.key)
                        }
                    }
                    Item { Layout.fillHeight: true }
                }
            }
        // Settings are a form, not a virtualized result list. Keep a stable
        // content origin while asynchronous status text and actions change.
        Flickable {
            id: accountScroll
            objectName: "accountScroll"
            visible: root.page === 3
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumWidth: 0
            Layout.minimumHeight: 0
            clip: true
            contentWidth: width
            contentHeight: accountContent.implicitHeight
            flickableDirection: Flickable.VerticalFlick
            boundsBehavior: Flickable.DragOverBounds
            // Keep the actual update button at its viewport position, even
            // when a previous candidate disappears or a new result is laid out.
            property bool updateAnchorActive: false
            property real updateAnchorOffset: 0
            function captureUpdateAnchor() {
                updateAnchorOffset = updateCheckButton.mapToItem(accountScroll, 0, 0).y
                updateAnchorActive = true
            }
            function restoreUpdateAnchor() {
                if (!updateAnchorActive || root.page !== 3 || moving || dragging) return
                const target = updateCheckButton.mapToItem(contentItem, 0, 0).y - updateAnchorOffset
                const bounded = Math.max(0, Math.min(target, Math.max(0, contentHeight - height)))
                if (Math.abs(contentY - bounded) > 0.5) contentY = bounded
            }
            onContentHeightChanged: Qt.callLater(restoreUpdateAnchor)
            onContentYChanged: if (updateAnchorActive && !moving) Qt.callLater(restoreUpdateAnchor)
            onMovementStarted: updateAnchorActive = false
            onVisibleChanged: if (!visible) updateAnchorActive = false
            Connections {
                target: mobileUpdates
                function onChanged() { Qt.callLater(accountScroll.restoreUpdateAnchor) }
            }
            ScrollBar.vertical: ScrollBar {
                onPressedChanged: if (pressed) accountScroll.updateAnchorActive = false
            }
            ColumnLayout {
                id: accountContent
                width: accountScroll.width
                height: implicitHeight
                spacing: 4
                ColumnLayout {
                    objectName: "workspaceSettings"
                    visible: root.page === 3
                    Layout.fillWidth: true
                    Layout.margins: 16
                    SectionTitle { text: root.tr("Accounts", "Konten") }
                    Secondary { text: "Version " + mobileProductVersion }
                    Secondary { text: "Build " + mobileBuildLabel }
                    Panel {
                        contentItem: ColumnLayout {
                            spacing: 8
                            SectionTitle { text: "Launchpad" }
                            Secondary {
                                objectName: "launchpadIdentity"
                                text: mobileAuth.launchpadAccount
                                      ? root.tr("Signed in as ", "Angemeldet als ") + mobileAuth.launchpadAccount
                                      : root.tr("Not signed in", "Nicht angemeldet")
                                color: mobileAuth.launchpadAccount ? root.successColor : root.muted
                            }
                            Secondary {
                                text: root.tr("Enter your Launchpad account. Sign in directly or open your local projects without signing in.",
                                              "Launchpad-Kontonamen eingeben und direkt anmelden oder lokale Projekte ohne Anmeldung öffnen.")
                            }
                            TextField {
                                id: accountField
                                objectName: "launchpadAccountField"
                                Layout.fillWidth: true
                                text: workspace.account
                                enabled: !mobileAuth.busy
                                placeholderText: root.tr("Launchpad account name", "Launchpad-Kontoname")
                                onAccepted: {
                                    if (launchpadLogin.enabled)
                                        mobileAuth.loginLaunchpadAccount(text)
                                }
                            }
                            Secondary {
                                visible: workspace.account !== "" && accountField.text.trim().toLowerCase() !== workspace.account
                                text: root.tr("Current workspace: ", "Aktueller Arbeitsbereich: ") + workspace.account
                            }
                            ActionButton {
                                id: launchpadLogin
                                objectName: "launchpadLogin"
                                primaryAction: true
                                text: mobileAuth.busy ? root.tr("Account operation in progress…", "Kontovorgang läuft…")
                                      : root.tr("Sign in to Launchpad", "Bei Launchpad anmelden")
                                enabled: !mobileAuth.busy && accountField.text.trim() !== "" &&
                                         mobileAuth.launchpadAccount !== accountField.text.trim().toLowerCase()
                                onClicked: mobileAuth.loginLaunchpadAccount(accountField.text)
                            }
                            Secondary {
                                visible: mobileAuth.launchpadAccount === ""
                                text: root.tr("If authorization is required, the system browser opens. Return here afterwards.",
                                              "Falls eine Autorisierung nötig ist, öffnet sich der Systembrowser. Danach hierher zurückkehren.")
                            }
                            ActionButton {
                                objectName: "launchpadLocalOnly"
                                text: root.tr("Open workspace without signing in", "Arbeitsbereich ohne Anmeldung öffnen")
                                enabled: !mobileAuth.busy && accountField.text.trim() !== ""
                                onClicked: workspace.openWorkspace(accountField.text)
                            }
                            Secondary {
                                visible: workspace.error !== ""
                                color: root.dangerColor
                                text: workspace.error === "invalid_account"
                                      ? root.tr("Invalid account name", "Ungültiger Kontoname")
                                      : root.tr("Check the project name and resource formats.", "Projektnamen und Ressourcenformate prüfen.")
                            }
                            Secondary {
                                objectName: "launchpadLoginError"
                                visible: mobileAuth.launchpadError !== ""
                                color: root.dangerColor
                                text: remote.displayError(mobileAuth.launchpadError, root.german)
                                textFormat: Text.PlainText
                            }
                            ActionButton {
                                visible: workspace.account !== "" && accountField.text.trim().toLowerCase() === workspace.account
                                enabled: !mobileAuth.busy
                                text: mobileAuth.launchpadAccount
                                      ? root.tr("Sign out of Launchpad", "Launchpad abmelden")
                                      : root.tr("Forget saved Launchpad login", "Gespeicherte Launchpad-Anmeldung entfernen")
                                onClicked: mobileAuth.logoutLaunchpad()
                            }
                            BusyIndicator { running: mobileAuth.busy; visible: running }
                            ActionButton {
                                visible: mobileAuth.busy
                                text: root.tr("Cancel", "Abbrechen")
                                onClicked: mobileAuth.cancel()
                            }
                        }
                    }
                }

                ColumnLayout {
                    visible: root.page === 3
                    Layout.fillWidth: true
                    Layout.margins: 16
                    Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: mobileAuth.storeState === "ready"
                              ? root.tr("Credentials encrypted by Android Keystore; stored sign-ins are verified again on startup.", "Zugangsdaten durch Android Keystore verschlüsselt; gespeicherte Anmeldungen werden beim Start erneut geprüft.")
                              : mobileAuth.storeState === "checking"
                              ? root.tr("Checking Android Keystore…", "Android Keystore wird geprüft…")
                              : mobileAuth.storeState === "unavailable"
                              ? root.tr("Android Keystore unavailable. Public views remain available.", "Android Keystore nicht verfügbar. Öffentliche Ansichten bleiben verfügbar.")
                              : root.tr("Credentials are held in memory for this session only.", "Zugangsdaten bleiben nur für diese Sitzung im Arbeitsspeicher.")
                    }
                    ActionButton {
                        visible: mobileAuth.storeState === "unavailable"
                        enabled: !mobileAuth.busy
                        text: root.tr("Retry credential storage", "Zugangsspeicher erneut prüfen")
                        onClicked: mobileAuth.retryStore()
                    }
                    Panel {
                        contentItem: ColumnLayout {
                            spacing: 8
                            SectionTitle { text: "GitHub" }
                            Secondary {
                                text: mobileAuth.githubAccount ? "✓  @" + mobileAuth.githubAccount : root.tr("Not signed in", "Nicht angemeldet")
                                color: mobileAuth.githubAccount ? root.successColor : root.muted
                            }
                            Secondary {
                                visible: mobileAuth.githubAccount === ""
                                text: root.tr("Use a personal access token to connect your account.", "Mit einem persönlichen Zugriffstoken verbinden.")
                            }
                            Secondary {
                                visible: mobileAuth.githubError !== ""
                                color: root.dangerColor
                                text: remote.displayError(mobileAuth.githubError, root.german)
                            }
                            TextField {
                                id: githubAccount
                                visible: mobileAuth.githubAccount === ""
                                Layout.fillWidth: true
                                text: mobileAuth.githubStoredAccount
                                readOnly: mobileAuth.githubStoredAccount !== ""
                                placeholderText: root.tr("GitHub account", "GitHub-Konto")
                            }
                            TextField {
                                id: githubToken
                                visible: mobileAuth.githubAccount === ""
                                Layout.fillWidth: true
                                echoMode: TextInput.Password
                                inputMethodHints: Qt.ImhHiddenText | Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
                                placeholderText: root.tr("Personal access token", "Persönlicher Zugriffstoken")
                            }
                            ActionButton {
                                primaryAction: true
                                text: root.tr("Connect GitHub", "GitHub verbinden")
                                visible: mobileAuth.githubAccount === ""
                                enabled: !mobileAuth.busy && githubAccount.text.trim() !== "" && githubToken.text.trim() !== ""
                                onClicked: {
                                    if (mobileAuth.loginGithub(githubAccount.text, githubToken.text))
                                        githubToken.clear()
                                }
                            }
                            ActionButton {
                                visible: mobileAuth.githubAccount === "" && mobileAuth.githubStoredAccount !== ""
                                enabled: !mobileAuth.busy
                                text: root.tr("Check saved GitHub login", "Gespeicherten GitHub-Zugang prüfen")
                                onClicked: mobileAuth.retryGithub()
                            }
                            ActionButton {
                                visible: mobileAuth.githubAccount !== ""
                                text: root.tr("My accessible repositories", "Meine freigegebenen Repositories")
                                onClicked: { if (remote.openRepositoryScope("shared")) { root.remoteSearch = ""; root.remoteReturnPage = 3; root.page = 2 } }
                            }
                            ActionButton {
                                visible: mobileAuth.githubStoredAccount !== ""
                                enabled: !mobileAuth.busy
                                text: root.tr("Sign out of GitHub", "GitHub abmelden")
                                onClicked: mobileAuth.logoutGithub()
                            }
                            ActionButton {
                                visible: mobileAuth.busy
                                text: root.tr("Cancel", "Abbrechen")
                                onClicked: mobileAuth.cancel()
                            }
                        }
                    }
                    Label {
                        visible: mobileAuth.error !== ""
                        text: root.tr("Account operation: ", "Kontovorgang: ") + remote.displayAccountError(mobileAuth.error, root.german)
                        color: root.dangerColor
                        textFormat: Text.PlainText
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                    }
                }

                ColumnLayout {
                    objectName: "templateSourceSettings"
                    visible: root.page === 3
                    Layout.fillWidth: true
                    Layout.margins: 16
                    SectionTitle { text: root.tr("Packaging templates", "Paketierungsvorlagen") }
                    Secondary {
                        text: root.tr("Preferred public sources, up to four entries each. Target PPA and its dependencies are searched independently. Separate entries with commas; empty lists omit preferred sources.", "Bevorzugte öffentliche Quellen, jeweils bis zu vier Einträge. Ziel-PPA und ihre Abhängigkeiten werden unabhängig durchsucht. Einträge durch Kommas trennen; leere Listen lassen bevorzugte Quellen weg.")
                    }
                    Secondary { text: root.tr("Launchpad owners or owner/PPA", "Launchpad-Eigentümer oder Eigentümer/PPA") }
                    TextField {
                        id: templateLaunchpad
                        objectName: "templateLaunchpadSources"
                        Layout.fillWidth: true
                        text: workspace.templateSources
                        placeholderText: "yavdr, owner/ppa"
                    }
                    Secondary { text: root.tr("GitHub owners or owner/repository", "GitHub-Eigentümer oder Eigentümer/Repository") }
                    TextField {
                        id: templateGithub
                        objectName: "templateGithubSources"
                        Layout.fillWidth: true
                        text: workspace.githubTemplateSources
                        placeholderText: "yavdr, owner/repository"
                    }
                    ActionButton {
                        objectName: "saveTemplateSources"
                        text: root.tr("Save sources", "Quellen speichern")
                        enabled: templateLaunchpad.text !== workspace.templateSources || templateGithub.text !== workspace.githubTemplateSources
                        onClicked: workspace.saveTemplateSources(templateLaunchpad.text, templateGithub.text)
                    }
                    ActionButton {
                        objectName: "resetTemplateSources"
                        text: root.tr("Restore default sources", "Standardquellen wiederherstellen")
                        onClicked: {
                            workspace.resetTemplateSources()
                            templateLaunchpad.text = workspace.templateSources
                            templateGithub.text = workspace.githubTemplateSources
                        }
                    }
                }

                ColumnLayout {
                    objectName: "teamSettings"
                    visible: root.page === 3
                    Layout.fillWidth: true
                    Layout.margins: 16
                    SectionTitle { text: root.tr("Team settings", "Team-Einstellungen") }
                    ComboBox {
                        objectName: "detectedMemberships"
                        Layout.fillWidth: true
                        textRole: "label"
                        model: [{provider: "", owner: "", label: root.tr("Choose detected membership", "Erkannte Mitgliedschaft auswählen")}].concat(remote.membershipChoices)
                        currentIndex: 0
                        enabled: remote.membershipChoices.length > 0 && workspace.account !== ""
                        onActivated: {
                            const choice = model[currentIndex]
                            if (choice.owner) remote.selectMembership(choice.provider, choice.owner)
                            currentIndex = 0
                        }
                    }
                    Secondary {
                        visible: remote.membershipBusy
                        text: root.tr("Finding memberships…", "Mitgliedschaften werden ermittelt …")
                    }
                    Repeater {
                        model: remote.membershipStatus
                        delegate: Secondary {
                            required property var modelData
                            visible: !modelData.busy
                            text: (modelData.provider === "github" ? "GitHub" : "Launchpad") + ": " +
                                  (modelData.error ? remote.displayError(modelData.error, root.german) :
                                   modelData.count + (modelData.more ? "+" : "") + root.tr(" visible memberships", " sichtbare Mitgliedschaften")) +
                                  (modelData.note ? " · " + modelData.note : "")
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        ActionButton {
                            text: root.tr("Refresh teams", "Teams aktualisieren")
                            enabled: !remote.membershipBusy && (mobileAuth.githubAccount !== "" || mobileAuth.launchpadAccount !== "")
                            onClicked: remote.refreshMemberships()
                        }
                        ActionButton {
                            text: root.tr("Link providers", "Team verknüpfen")
                            enabled: workspace.account !== ""
                            onClicked: ownerEditor.open()
                        }
                    }
                }

                Panel {
                    objectName: "mobileUpdatePanel"
                    onYChanged: Qt.callLater(accountScroll.restoreUpdateAnchor)
                    visible: mobileUpdates.supported
                    Layout.fillWidth: true
                    Layout.margins: 16
                    contentItem: ColumnLayout {
                        spacing: 6
                        SectionTitle { text: "Updates" }
                        Secondary { text: root.tr("Installed version: ", "Installierte Version: ") + mobileProductVersion }
                        Secondary { text: root.tr("Build: ", "Build: ") + mobileUpdates.installedVersion }
                        Secondary {
                            visible: mobileAuth.githubAccount === ""
                            text: root.tr("Sign in to GitHub to check and download test updates.", "Für die Prüfung und den Download von Testupdates bei GitHub anmelden.")
                        }
                        CheckBox {
                            text: root.tr("Check automatically once per day", "Täglich automatisch prüfen")
                            checked: mobileUpdates.automatic
                            onToggled: mobileUpdates.setAutomatic(checked)
                        }
                        ActionButton {
                            id: updateCheckButton
                            objectName: "checkMobileUpdate"
                            focusPolicy: Qt.TabFocus
                            text: mobileUpdates.status === "check" ? root.tr("Checking…", "Prüfe…")
                                  : root.tr("Check for updates", "Nach Updates suchen")
                            enabled: !mobileUpdates.busy
                            onClicked: { accountScroll.captureUpdateAnchor(); mobileUpdates.checkNow() }
                        }
                        Secondary {
                            visible: mobileUpdates.candidate !== ""
                            text: root.tr("Available build: ", "Verfügbarer Build: ") + mobileUpdates.candidate
                        }
                        Secondary {
                            objectName: "mobileUpdateFeedback"
                            visible: mobileUpdates.status !== ""
                            text: {
                                switch (mobileUpdates.status) {
                                case "check": return root.tr("Checking…", "Prüfe…")
                                case "download": return root.tr("Downloading and verifying…", "Lade herunter und prüfe…")
                                case "install": return root.tr("Checking APK…", "Prüfe APK…")
                                case "available": return root.tr("A newer tested build is available.", "Ein neuerer geprüfter Build ist verfügbar.")
                                case "current": return root.tr("No newer tested build found. Installed: ", "Kein neuerer geprüfter Build gefunden. Installiert: ") + mobileProductVersion + " (" + mobileUpdates.installedVersion + ")"
                                case "login-required": return root.tr("Sign in to GitHub above. Test updates are in a private repository.", "Oben bei GitHub anmelden. Testupdates liegen in einem privaten Repository.")
                                case "store-unavailable": return root.tr("Android Keystore unavailable. Retry credential storage above; a manual APK update is also possible.", "Android Keystore nicht verfügbar. Oben Zugangsspeicher erneut prüfen; ein manuelles APK-Update ist ebenfalls möglich.")
                                case "unsupported": return root.tr("This build has no supported update identity.", "Dieser Build hat keine unterstützte Update-Identität.")
                                case "ready": return root.tr("APK verified; install when ready.", "APK geprüft; Installation kann gestartet werden.")
                                case "permission": return root.tr("Android requires permission to install apps from this source.", "Android verlangt die Erlaubnis zur Installation aus dieser Quelle.")
                                case "installer-requested": return root.tr("Installer requested. Confirm in Android.", "Installer angefordert. In Android bestätigen.")
                                case "cancelled": return root.tr("Cancelled", "Abgebrochen")
                                case "error":
                                    if (mobileUpdates.error === "HTTP 403" || mobileUpdates.error === "HTTP 404")
                                        return root.tr("Update access denied. Check repository access and Actions: Read. ", "Updatezugriff nicht möglich. Repository-Zugriff und Actions: Read prüfen. ") + mobileUpdates.error
                                    return root.tr("Update operation failed: ", "Updatevorgang fehlgeschlagen: ") + remote.displayError(mobileUpdates.error, root.german)
                                default: return ""
                                }
                            }
                            textFormat: Text.PlainText
                        }
                        ActionButton {
                            objectName: "downloadMobileUpdate"
                            visible: mobileUpdates.candidate !== "" && !mobileUpdates.ready
                            enabled: !mobileUpdates.busy
                            text: root.tr("Download and verify APK", "APK herunterladen und prüfen")
                            onClicked: { accountScroll.captureUpdateAnchor(); mobileUpdates.download() }
                        }
                        ActionButton {
                            visible: mobileUpdates.ready && mobileUpdates.status === "permission"
                            text: root.tr("Open Android installation settings", "Android-Installationseinstellungen öffnen")
                            onClicked: mobileUpdates.settingsPage()
                        }
                        ActionButton {
                            visible: mobileUpdates.ready
                            enabled: !mobileUpdates.busy
                            text: root.tr("Install update", "Update installieren")
                            primaryAction: true
                            onClicked: { accountScroll.captureUpdateAnchor(); mobileUpdates.install() }
                        }
                        ActionButton {
                            visible: mobileUpdates.busy && mobileUpdates.status !== "install"
                            text: root.tr("Cancel", "Abbrechen")
                            onClicked: { accountScroll.captureUpdateAnchor(); mobileUpdates.cancel() }
                        }
                    }
                }

            }
        }
        ListView {
            id: mainScroll
            objectName: "mobileScroll"
            visible: root.page !== 3
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0
            clip: true
            spacing: 6
            reuseItems: true
            cacheBuffer: 400
            boundsBehavior: Flickable.DragOverBounds
            flickableDirection: Flickable.VerticalFlick
            ScrollBar.vertical: ScrollBar {}
            // The model is the number of visible rows, not their data.
            // Status-only updates therefore keep the same ListView delegates.
            readonly property var visibleRows: root.page === 2 && !remote.isLog && !remote.isPackageChain
                ? root.filteredRemoteRows() : []
            model: visibleRows.length
            readonly property var emptyRow: ({index: -1, revision: -1, heading: "", headingIsLabel: false,
                packageState: "", packageTargets: "", packageDailyPpa: "", packageCheckedAt: "",
                packageEvidence: "", packageStatusCard: {}, fields: [], steps: [], actions: [], writeActions: []})
            onVerticalOvershootChanged: {
                if (dragging && root.page === 2)
                    root.pullArmed = verticalOvershoot < -72
            }
            onDraggingChanged: {
                if (!dragging) {
                    if (root.pullArmed && root.page === 2 && !remote.busy && !remote.commandBusy)
                        remote.refresh()
                    root.pullArmed = false
                }
            }
            header: ColumnLayout {
                width: mainScroll.width
                height: implicitHeight
                spacing: 4

                Panel {
                    objectName: "commandStatusPanel"
                    Layout.fillWidth: true
                    Layout.margins: 16
                    visible: (remote.commandBusy && !remote.setupPolling) || (remote.commandMessage !== "" && remote.setupView !== "setup_jobs" && !remote.setupPolling)
                    padding: 10
                    contentItem: ColumnLayout {
                        spacing: 5
                        Label {
                            Layout.fillWidth: true
                            color: remote.commandBusy ? root.accent : root.ink
                            font.weight: Font.DemiBold
                            wrapMode: Text.Wrap
                            textFormat: Text.PlainText
                            text: remote.commandBusy ? root.tr("Command in progress…", "Auftrag läuft…") : remote.displayMessage(remote.commandMessage, root.german)
                        }
                        ProgressBar {
                            Layout.fillWidth: true
                            visible: remote.commandBusy
                            indeterminate: true
                        }
                    }
                }

                Panel {
                    visible: root.page !== 0 && root.page !== 4 && buildMonitor.enabled && (buildMonitor.succeeded > 0 || buildMonitor.failed > 0)
                    Layout.fillWidth: true
                    Layout.margins: 16
                    contentItem: ColumnLayout {
                        Label {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            text: root.tr("Observed builds: ", "Beobachtete Builds: ") + buildMonitor.succeeded +
                                  root.tr(" successful, ", " erfolgreich, ") + buildMonitor.failed +
                                  root.tr(" failed", " fehlgeschlagen")
                        }
                        ActionButton {
                            text: root.tr("Dismiss", "Ausblenden")
                            onClicked: buildMonitor.acknowledge()
                        }
                    }
                }

                ColumnLayout {
                    objectName: "launchpadPage"
                    visible: root.page === 4
                    Layout.fillWidth: true
                    Layout.margins: 16
                    SectionTitle { objectName: "activityTitle"; text: root.tr("Build activity", "Build-Aktivität") }
                    Secondary {
                        Layout.fillWidth: true
                        text: workspace.ownerContext.team ? (workspace.ownerContext.launchpad || root.tr("No Launchpad team linked", "Kein Launchpad-Team verknüpft")) : workspace.account
                        textFormat: Text.PlainText
                    }
                    ActionButton {
                        objectName: "activityProjectBuilds"
                        visible: !!workspace.selectedProject.ppas
                        enabled: !!workspace.account && !remote.commandBusy
                        primaryAction: true
                        text: root.tr("Current project builds", "Aktuelle Projekt-Builds")
                        onClicked: {
                            if (remote.openProjectBuildActivity()) {
                                root.remoteSearch = ""; root.packageFilter = "all"; root.remoteReturnPage = 4; root.page = 2
                            }
                        }
                    }
                    Secondary {
                        visible: !!workspace.selectedProject.ppas
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: workspace.selectedName + " · " + workspace.resources.filter(r => r.kind === "ppa").length + " PPAs"
                        textFormat: Text.PlainText
                    }
                    ActionButton {
                        objectName: "activityOpenBuilds"
                        primaryAction: !workspace.selectedProject.ppas
                        enabled: !!workspace.account && (!workspace.ownerContext.team || !!workspace.ownerContext.launchpad) && !remote.commandBusy
                        text: root.tr("Open build status / PPAs", "Buildstatus / PPAs öffnen")
                        onClicked: {
                            if (remote.openContextAccount("archives")) {
                                root.remoteSearch = ""; root.packageFilter = "all"; root.remoteReturnPage = 4; root.page = 2
                            }
                        }
                    }
                    Secondary {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: root.tr("View current builds across the project's PPAs, or open other PPAs and their build history.", "Aktuelle Builds der Projekt-PPAs ansehen oder andere PPAs und ihre Bauhistorie öffnen.")
                    }
                    Panel {
                        objectName: "activityMonitorPanel"
                        visible: !workspace.ownerContext.team && !!workspace.account
                        Layout.fillWidth: true
                        contentItem: ColumnLayout {
                            spacing: 6
                            Label { text: root.tr("Build monitoring", "Buildüberwachung"); color: root.ink; font.weight: Font.DemiBold }
                            Secondary {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                text: !buildMonitor.enabled ? root.tr("Monitoring is off.", "Überwachung ist aus.") :
                                      buildMonitor.targetCount === 0 ? root.tr("Select a project with PPAs.", "Wähle ein Projekt mit PPAs.") :
                                      root.tr("Observed changes in selected PPAs; not total builds.", "Beobachtete Änderungen in gewählten PPAs; keine Gesamtzahlen.")
                            }
                            RowLayout {
                                visible: buildMonitor.enabled && buildMonitor.targetCount > 0
                                Layout.fillWidth: true
                                Metric { value: String(buildMonitor.succeeded); caption: root.tr("Successful", "Erfolgreich"); valueColor: root.successColor }
                                Metric { value: String(buildMonitor.failed); caption: root.tr("Failed", "Fehlgeschlagen"); valueColor: root.dangerColor }
                            }
                            Secondary {
                                visible: buildMonitor.enabled && buildMonitor.unavailable > 0
                                color: root.warningColor
                                text: root.tr("Unavailable PPAs: ", "Nicht erreichbare PPAs: ") + buildMonitor.unavailable
                            }
                            ActionButton {
                                text: root.tr("Project and monitoring settings", "Projekt- und Überwachungseinstellungen")
                                onClicked: root.page = 1
                            }
                            ActionButton {
                                visible: buildMonitor.enabled && (buildMonitor.succeeded > 0 || buildMonitor.failed > 0)
                                text: root.tr("Clear activity", "Aktivität zurücksetzen")
                                onClicked: buildMonitor.acknowledge()
                            }
                        }
                    }
                    ActionButton {
                        objectName: "activityChainPlan"
                        visible: !!workspace.account
                        enabled: !remote.commandBusy
                        text: root.tr("Package chain / job center", "Paketkette / Auftragszentrum")
                        onClicked: {
                            if (remote.openChainPlan()) {
                                root.remoteSearch = ""; root.packageFilter = "all"; root.remoteReturnPage = 4; root.page = 2
                            }
                        }
                    }
                    ActionButton {
                        objectName: "activitySetupJobs"
                        visible: !workspace.ownerContext.team && !!workspace.account
                        enabled: !remote.commandBusy
                        text: root.tr("Package setup jobs", "Paketierungsaufträge")
                        onClicked: {
                            if (remote.openAccount("setup_jobs")) {
                                root.remoteSearch = ""; root.packageFilter = "all"; root.remoteReturnPage = 4; root.page = 2
                            }
                        }
                    }
                    SectionTitle {
                        objectName: "activityRepairsTitle"
                        visible: remote.repairJobs.length > 0
                        text: root.tr("Tracked repairs", "Verfolgte Reparaturen")
                    }
                    Repeater {
                        model: root.page === 4 ? remote.repairJobs : []
                        delegate: Panel {
                            required property var modelData
                            Layout.fillWidth: true
                            contentItem: ColumnLayout {
                                Secondary {
                                    Layout.fillWidth: true
                                    textFormat: Text.PlainText
                                    text: modelData.name + " · " + modelData.target + "\n" +
                                        modelData.commit.slice(0, 12) + " · " + root.chainState(modelData.phase)
                                }
                                ActionButton {
                                    text: root.tr("Open repair status", "Reparaturstatus öffnen")
                                    enabled: !remote.commandBusy && !remote.busy
                                    onClicked: {
                                        if (remote.openTrackedRepair(modelData.key)) {
                                            root.remoteSearch = ""; root.packageFilter = "all"; root.remoteReturnPage = 4; root.page = 2
                                        }
                                    }
                                }
                                ActionButton {
                                    visible: ["waiting", "paused", "stopped"].includes(modelData.phase)
                                    text: modelData.phase === "waiting" ? root.tr("Pause tracking", "Verfolgung pausieren") : root.tr("Resume tracking", "Verfolgung fortsetzen")
                                    onClicked: remote.toggleTrackedRepair(modelData.key)
                                }
                            }
                        }
                    }
                    ToolButton {
                        objectName: "activityToolsToggle"
                        text: root.showActivityTools ? root.tr("Hide Launchpad management", "Launchpad-Verwaltung ausblenden") : root.tr("Launchpad management ›", "Launchpad-Verwaltung ›")
                        onClicked: root.showActivityTools = !root.showActivityTools
                    }
                    ActionButton {
                        visible: root.showActivityTools
                        text: root.tr("Change workspace", "Arbeitsbereich wechseln")
                        onClicked: root.page = 0
                    }
                    ActionButton {
                        visible: workspace.account === ""
                        text: root.tr("Choose workspace", "Arbeitsbereich wählen")
                        onClicked: root.page = 3
                    }
                    GridLayout {
                        objectName: "activityManagementGrid"
                        visible: root.showActivityTools
                        Layout.fillWidth: true
                        columns: root.width >= 600 ? 3 : 2
                        rowSpacing: 8
                        columnSpacing: 8
                    Repeater {
                        model: [{view: "archives", label: "PPAs"},
                                {view: "recipes", label: root.tr("Recipes", "Rezepte")},
                                {view: "owned_projects", label: root.tr("Owned projects", "Eigene Projekte")},
                                {view: "personal_repositories", label: root.tr("Repositories", "Repositories")},
                                {view: "ppa_create", label: root.actionTitle("create_ppa")},
                                {view: "recipe_create", label: root.actionTitle("create_recipe")},
                                {view: "copy_history", label: root.tr("Copy history", "Kopierhistorie")},
                                {view: "project_assistant", label: root.tr("Project assistant", "Projektassistent")}]
                        delegate: ActionButton {
                            required property var modelData
                            visible: !workspace.ownerContext.team || ["archives", "recipes", "personal_repositories"].includes(modelData.view)
                            enabled: workspace.account !== "" && (!workspace.ownerContext.team || workspace.ownerContext.launchpad !== "")
                            Layout.preferredWidth: 1
                            Layout.preferredHeight: 56
                            text: modelData.label
                            onClicked: {
                                const scoped = ["archives", "recipes", "personal_repositories"].includes(modelData.view)
                                if (scoped ? remote.openContextAccount(modelData.view) : remote.openAccount(modelData.view)) {
                                    root.remoteSearch = ""; root.remoteReturnPage = 4; root.page = 2
                                }
                            }
                        }
                    }
                    }
                }

                ColumnLayout {
                    objectName: "overviewPage"
                    visible: root.page === 0
                    Layout.fillWidth: true
                    Layout.margins: 16
                    spacing: 8
                    SectionTitle {
                        objectName: "homeHero"
                        text: root.tr("Welcome", "Willkommen")
                        font.pixelSize: 22
                    }
                    Secondary { Layout.fillWidth: true; wrapMode: Text.Wrap; text: root.tr("What would you like to work on?", "Womit möchtest du arbeiten?"); font.pixelSize: 14 }
                    GridLayout {
                        objectName: "homeProviderTiles"
                        Layout.fillWidth: true
                        columns: root.tabletLayout ? 2 : 1
                        columnSpacing: 8
                        Button {
                            id: githubTile
                            objectName: "personalOwnerContext"
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            Layout.minimumHeight: 86
                            padding: 8
                            text: "GitHub · " + root.personalGithubOwner
                            enabled: !remote.commandBusy
                            background: Rectangle {
                                radius: 11
                                color: root.darkMode ? "#21344d" : "#e5effc"
                                border.color: githubTile.activeFocus ? root.accent : "transparent"
                            }
                            contentItem: RowLayout {
                                spacing: 6
                                OverviewGlyph { kind: "git"; Layout.preferredWidth: 26; Layout.preferredHeight: 26; strokeColor: root.accent }
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 1
                                    Label { Layout.fillWidth: true; color: root.ink; font.weight: Font.DemiBold; font.pixelSize: 15; text: "GitHub" }
                                    Secondary { Layout.fillWidth: true; text: root.personalGithubOwner || root.tr("Choose an account", "Konto auswählen"); textFormat: Text.PlainText; wrapMode: Text.WrapAnywhere }
                                    Secondary {
                                        font.pixelSize: 12
                                        text: {
                                            const group = remote.personalResources.find(g => g.provider === "github")
                                            return group && group.loaded ? String(group.entryCount) + (group.morePages ? "+" : "") + root.tr(" repositories", " Repositories") : root.tr("Repositories", "Repositories")
                                        }
                                        wrapMode: Text.Wrap
                                    }
                                }
                                Label { text: "›"; color: root.ink; font.pixelSize: 19 }
                            }
                            onClicked: root.openStartGithub()
                        }
                        Button {
                            id: launchpadTile
                            objectName: "startLaunchpad"
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            Layout.minimumHeight: 72
                            padding: 8
                            enabled: !remote.commandBusy
                            background: Rectangle {
                                radius: 11
                                color: root.darkMode ? "#352d27" : "#fbf1e4"
                                border.color: launchpadTile.activeFocus ? root.accent : "transparent"
                            }
                            contentItem: RowLayout {
                                spacing: 6
                                OverviewGlyph { kind: "package"; Layout.preferredWidth: 26; Layout.preferredHeight: 26; strokeColor: root.warningColor }
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 1
                                    Label { Layout.fillWidth: true; color: root.ink; font.weight: Font.DemiBold; font.pixelSize: 15; text: "Launchpad" }
                                    Secondary { Layout.fillWidth: true; text: workspace.account || root.tr("Choose an account", "Konto auswählen"); textFormat: Text.PlainText; wrapMode: Text.WrapAnywhere }
                                    Secondary {
                                        objectName: "homeRecipeCount"
                                        font.pixelSize: 12
                                        text: root.tr("Open PPAs", "PPAs öffnen")
                                    }
                                }
                                Label { text: "›"; color: root.ink; font.pixelSize: 19 }
                            }
                            onClicked: root.openStartLaunchpad()
                        }
                    }
                    ActionButton {
                        objectName: "startLaunchpadProjects"
                        text: root.tr("Launchpad projects", "Launchpad-Projekte") + " ›"
                        onClicked: root.openLaunchpadSection("owned_projects")
                    }
                    ToolButton {
                        objectName: "startLaunchpadTools"
                        text: root.tr("More Launchpad tools", "Weitere Launchpad-Werkzeuge") + " ›"
                        onClicked: root.openLaunchpadTools()
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        SectionTitle { text: root.tr("Local projects", "Lokale Projekte"); font.pixelSize: 19 }
                        ToolButton {
                            objectName: "homeAllProjects"
                            text: root.tr("Manage / new ›", "Verwalten / neu ›")
                            onClicked: root.page = 1
                        }
                    }
                    Secondary { Layout.fillWidth: true; wrapMode: Text.Wrap; text: root.tr("Organize GitHub and Launchpad resources in shared local projects.", "GitHub- und Launchpad-Ressourcen in gemeinsamen Projekten organisieren.") }
                    Repeater {
                        model: workspace.projects
                        delegate: ActionButton {
                            required property var modelData
                            objectName: "homeProject_" + modelData.id
                            Layout.fillWidth: true
                            text: modelData.name + " · " + modelData.repositoryCount + root.tr(" repos", " Repos") +
                                  (modelData.recipeCount ? " · " + modelData.recipeCount + root.tr(" recipes", " Rezepte") : "") +
                                  (modelData.ppaCount ? " · " + modelData.ppaCount + " PPAs" : "") + " ›"
                            enabled: !remote.commandBusy
                            onClicked: {
                                if (workspace.selectProject(modelData.id)) root.openProjectPackages(modelData.id)
                            }
                        }
                    }
                    Secondary {
                        visible: workspace.projects.length === 0
                        text: root.tr("Group repositories, recipes and PPAs in a project.", "Repositories, Rezepte und PPAs in einem Projekt zusammenfassen.")
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                    }
                    ActionButton {
                        objectName: "startActivity"
                        text: root.tr("Activity and running builds", "Aufgaben und laufende Builds") + " ›"
                        onClicked: root.page = 4
                    }
                    ToolButton {
                        objectName: "homeActivityToggle"
                        text: root.showHomeActivity ? root.tr("Hide package tasks", "Paketaufgaben ausblenden") : root.tr("Package tasks ›", "Paketaufgaben ›")
                        onClicked: root.showHomeActivity = !root.showHomeActivity
                    }
                    ColumnLayout {
                        visible: root.showHomeActivity
                        Layout.fillWidth: true
                        ActionButton {
                            objectName: "homeAllOwnPackages"
                            text: root.tr("My packages", "Meine Pakete")
                            enabled: !!workspace.account && !remote.commandBusy
                            onClicked: root.openPersonalRecipes(false)
                        }
                        GridLayout {
                            objectName: "homeStatusGrid"
                            Layout.fillWidth: true
                            columns: 2
                            columnSpacing: 5
                            rowSpacing: 5
                            Repeater {
                                model: [{key: "failed", label: root.tr("Review problems", "Probleme prüfen")},
                                        {key: "available", label: root.tr("Update packages", "Pakete aktualisieren")},
                                        {key: "building", label: root.tr("Running builds", "Laufende Builds")},
                                        {key: "unknown", label: root.tr("Check package status", "Paketstände prüfen")},
                                        {key: "package_current", label: root.tr("Current packages", "Aktuelle Pakete")}]
                                delegate: Button {
                                    id: statusTile
                                    required property var modelData
                                    objectName: modelData.key === "available" ? "homePackageUpdates" : "homeStatus_" + modelData.key
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 1
                                    Layout.minimumHeight: 64
                                    padding: 8
                                    enabled: !!workspace.account && !remote.commandBusy
                                    background: Rectangle {
                                        radius: 10
                                        color: statusTile.down ? root.subtleColor : root.surfaceColor
                                        border.color: root.outline
                                    }
                                    contentItem: ColumnLayout {
                                        spacing: 3
                                        Label {
                                            text: remote.personalSummary.loaded ? String(remote.personalSummary[statusTile.modelData.key]) : "—"
                                            font.pixelSize: 22
                                            font.weight: Font.DemiBold
                                            color: root.statusColor(statusTile.modelData.key)
                                        }
                                        Secondary { Layout.fillWidth: true; text: statusTile.modelData.label; font.pixelSize: 13; wrapMode: Text.Wrap }
                                    }
                                    onClicked: root.openPersonalRecipes(false, statusTile.modelData.key)
                                }
                            }
                        }
                        Secondary {
                            objectName: "homeInventoryStatus"
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            font.pixelSize: 12
                            text: !remote.personalSummary.loaded
                                ? (remote.personalSummary.busy ? root.tr("Loading package inventory…", "Paketbestand wird geladen …")
                                    : root.tr("Package status not loaded yet.", "Paketstände noch nicht geladen."))
                                : root.tr("Own recipes loaded: ", "Eigene Rezepte geladen: ") + remote.personalSummary.total
                                  + (remote.personalSummary.partial ? root.tr(" · partial inventory", " · Teilbestand") : "")
                                  + root.tr(". Counts reflect saved observations, not a complete error check. Problems and running builds may be last-known states. Tasks can overlap.", ". Zähler beruhen auf bisherigen Prüfungen, nicht auf einer vollständigen Fehlerprüfung. Probleme und laufende Builds können zuletzt bekannte Zustände sein. Aufgaben können sich überschneiden.")
                        }
                        ActionButton {
                            objectName: "homeCheckOwnPackages"
                            text: root.tr("Check my packages", "Meine Pakete prüfen")
                            primaryAction: true
                            enabled: !!workspace.account && !remote.commandBusy
                            onClicked: root.openPersonalRecipes(true)
                        }
                        ActionButton {
                            objectName: "homeFullInventory"
                            visible: remote.personalSummary.loaded && remote.personalSummary.partial
                            enabled: !remote.personalSummary.busy
                            text: root.tr("Load more recipes", "Weitere Rezepte laden")
                            onClicked: remote.loadPersonalInventory()
                        }
    
                    }
                    ColumnLayout {
                        visible: root.showHomeTools
                        Layout.fillWidth: true
                        SectionTitle { text: root.tr("Recent resources", "Zuletzt geladene Ressourcen"); font.pixelSize: 16 }
                        Repeater {
                            model: root.homePreviewEntries()
                            delegate: Button {
                                id: homeEntry
                                required property var modelData
                                objectName: "homeEntry_" + modelData.key
                                Layout.fillWidth: true
                                Layout.minimumHeight: 54
                                padding: 7
                                enabled: !remote.commandBusy
                                background: Rectangle {
                                    radius: 10
                                    color: homeEntry.down ? root.subtleColor : root.surfaceColor
                                    border.color: root.outline
                                }
                                contentItem: RowLayout {
                                    spacing: 7
                                    OverviewGlyph {
                                        kind: homeEntry.modelData.provider === "github" ? "git" : "package"
                                        strokeColor: homeEntry.modelData.provider === "github" ? root.ink : root.warningColor
                                        Layout.preferredWidth: 22
                                        Layout.preferredHeight: 22
                                    }
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        spacing: 1
                                        Label {
                                            Layout.fillWidth: true
                                            text: homeEntry.modelData.name.split("/").pop()
                                            font.pixelSize: 14
                                            font.weight: Font.DemiBold
                                            color: root.ink
                                            textFormat: Text.PlainText
                                            wrapMode: Text.WrapAnywhere
                                        }
                                        Secondary {
                                            text: homeEntry.modelData.provider === "github" ? "GitHub" + (homeEntry.modelData.private ? root.tr(" · private", " · privat") : "") : "Launchpad" + (homeEntry.modelData.ppa ? " · " + homeEntry.modelData.ppa : "")
                                            font.pixelSize: 11
                                            wrapMode: Text.WrapAnywhere
                                        }
                                    }
                                    ColumnLayout {
                                        Layout.preferredWidth: root.tabletLayout ? 150 : 96
                                        spacing: 2
                                        Rectangle {
                                            Layout.fillWidth: true
                                            implicitHeight: homeState.implicitHeight + 8
                                            radius: 10
                                            color: Qt.rgba(homeState.color.r, homeState.color.g, homeState.color.b, 0.13)
                                            Label {
                                                id: homeState
                                                anchors.fill: parent
                                                anchors.margins: 4
                                                text: root.statusText(homeEntry.modelData.state) + (homeEntry.modelData.stale ? root.tr(" · stale", " · veraltet") : "")
                                                color: root.statusColor(homeEntry.modelData.stale ? "unknown" : homeEntry.modelData.state)
                                                font.pixelSize: 11
                                                font.weight: Font.DemiBold
                                                horizontalAlignment: Text.AlignHCenter
                                                wrapMode: Text.Wrap
                                            }
                                        }
                                        Secondary {
                                            visible: !!homeEntry.modelData.checked
                                            text: homeEntry.modelData.checked.replace("T", " ").slice(0, 16)
                                            font.pixelSize: 10
                                            wrapMode: Text.WrapAnywhere
                                        }
                                    }
                                    Label { text: "›"; color: root.muted; font.pixelSize: 19 }
                                }
                                onClicked: root.openHomeEntry(homeEntry.modelData.provider, homeEntry.modelData.key)
                            }
                        }
                        Secondary {
                            visible: root.homePreviewEntries().length === 0
                            text: root.tr("No recent entries loaded.", "Noch keine Einträge geladen.")
                        }
                        Repeater {
                            model: remote.personalResources.filter(g => !!g.error)
                            delegate: Secondary {
                                required property var modelData
                                color: root.dangerColor
                                text: modelData.provider + ": " + remote.displayError(modelData.error, root.german)
                            }
                        }
    
                    }
                    ToolButton {
                        objectName: "homeTeamsToggle"
                        text: root.showHomeTeams ? root.tr("Hide teams", "Teams ausblenden") : root.tr("Teams ›", "Teams ›")
                        onClicked: { root.showHomeTeams = !root.showHomeTeams; if (root.showHomeTeams) remote.refreshTeamPreview() }
                    }
                    GridLayout {
                        visible: root.showHomeTeams
                        Layout.fillWidth: true
                        columns: mainScroll.width >= 680 ? 2 : 1
                        Repeater {
                            model: root.teamChoices()
                            delegate: Panel {
                                id: teamCard
                                required property var modelData
                                property bool expanded: false
                                padding: 6
                                contentItem: ColumnLayout {
                                    spacing: 3
                                    RowLayout {
                                        Layout.fillWidth: true
                                        OverviewGlyph { kind: "team" }
                                        Label {
                                            text: teamCard.modelData.owner
                                            Layout.fillWidth: true
                                            font.weight: Font.DemiBold
                                            color: root.ink
                                            textFormat: Text.PlainText
                                        }
                                        ToolButton {
                                            objectName: "teamPackages_" + teamCard.modelData.owner
                                            text: root.tr("Packages ›", "Pakete ›")
                                            onClicked: root.openTeamArea(teamCard.modelData.owner, "team_packages", false)
                                        }
                                        ToolButton {
                                            text: teamCard.expanded ? "−" : "+"
                                            Accessible.name: root.tr("Team options", "Teamoptionen")
                                            onClicked: teamCard.expanded = !teamCard.expanded
                                        }
                                    }
                                    Secondary {
                                        visible: teamCard.expanded && !root.teamPreview(teamCard.modelData.owner).loaded && !root.teamPreview(teamCard.modelData.owner).error
                                        text: root.teamPreview(teamCard.modelData.owner).busy
                                            ? root.tr("Loading recipes…", "Rezepte werden geladen…")
                                            : root.tr("Recipes not loaded", "Rezepte noch nicht geladen")
                                    }
                                    Secondary {
                                        visible: teamCard.expanded && !!root.teamPreview(teamCard.modelData.owner).error
                                        color: root.dangerColor
                                        text: remote.displayError(root.teamPreview(teamCard.modelData.owner).error, root.german)
                                    }
                                    ActionButton {
                                        visible: teamCard.expanded && (!root.teamPreview(teamCard.modelData.owner).loaded || !!root.teamPreview(teamCard.modelData.owner).error)
                                        enabled: !remote.teamResources.some(p => p.busy)
                                        text: root.tr("Load preview", "Paketauszug laden")
                                        onClicked: remote.loadTeamPreview(teamCard.modelData.owner)
                                    }
                                    Repeater {
                                        model: teamCard.expanded ? root.teamPreview(teamCard.modelData.owner).entries : []
                                        delegate: Button {
                                            id: teamEntry
                                            required property var modelData
                                            Layout.fillWidth: true
                                            padding: 6
                                            background: Rectangle { radius: 8; color: teamEntry.down ? root.subtleColor : root.surfaceColor; border.color: root.outline }
                                            contentItem: RowLayout {
                                                OverviewGlyph { kind: "package"; strokeColor: root.warningColor }
                                                ColumnLayout {
                                                    Layout.fillWidth: true
                                                    Layout.minimumWidth: 0
                                                    spacing: 1
                                                    Label {
                                                        Layout.fillWidth: true
                                                        text: teamEntry.modelData.name
                                                        color: root.ink
                                                        font.weight: Font.DemiBold
                                                        wrapMode: Text.WrapAnywhere
                                                        textFormat: Text.PlainText
                                                    }
                                                    Secondary { visible: !!teamEntry.modelData.ppa; text: teamEntry.modelData.ppa }
                                                }
                                                Label {
                                                    text: root.statusText(teamEntry.modelData.state) + (teamEntry.modelData.stale ? root.tr(" · stale", " · veraltet") : "")
                                                    color: root.statusColor(teamEntry.modelData.stale ? "unknown" : teamEntry.modelData.state)
                                                    font.pixelSize: 11
                                                    wrapMode: Text.Wrap
                                                    Layout.preferredWidth: 84
                                                }
                                                Label { text: "›"; color: root.muted }
                                            }
                                            onClicked: {
                                                if (remote.openTeamRecipe(teamCard.modelData.owner, modelData.key)) {
                                                    root.remoteSearch = ""; root.packageFilter = "all"; root.remoteReturnPage = 0; root.page = 2
                                                }
                                            }
                                        }
                                    }
                                    Secondary {
                                        visible: teamCard.expanded && root.teamPreview(teamCard.modelData.owner).loaded && root.teamPreview(teamCard.modelData.owner).more
                                        text: root.tr("Preview · open all packages for more", "Auszug · weitere Pakete öffnen")
                                    }
                                    RowLayout {
                                        Layout.fillWidth: true
                                        ActionButton {
                                            objectName: "teamBuilds_" + teamCard.modelData.owner
                                            text: "PPAs"
                                            onClicked: root.openTeamArea(teamCard.modelData.owner, "archives", false)
                                        }
                                        ActionButton {
                                            text: root.tr("Check", "Prüfen")
                                            onClicked: root.openTeamArea(teamCard.modelData.owner, "team_packages", true)
                                        }
                                    }
                                }
                            }
                        }
                    }
                    ToolButton {
                        objectName: "homeToolsToggle"
                        text: root.showHomeTools ? root.tr("Fewer tools", "Weniger Funktionen") : root.tr("More tools", "Weitere Funktionen")
                        onClicked: root.showHomeTools = !root.showHomeTools
                    }
                    ColumnLayout {
                        visible: root.showHomeTools
                        Layout.fillWidth: true
                        ActionButton {
                            objectName: "homeBuildTasks"
                            text: root.tr("My PPAs / builds", "Eigene PPAs / Builds")
                            onClicked: {
                                const c = workspace.ownerContext
                                if (workspace.selectOwnerContext(c.name, c.github, c.launchpad, false) && remote.openAccount("archives")) {
                                    root.remoteSearch = ""; root.packageFilter = "all"; root.remoteReturnPage = 0; root.page = 2
                                } else root.page = 3
                            }
                        }
                        ActionButton {
                            text: root.tr("Local projects", "Lokale Projekte")
                            onClicked: root.page = 1
                        }
                        ActionButton {
                            text: root.tr("Reload overview", "Übersicht neu laden")
                            onClicked: { remote.refreshPersonalResources(); remote.refreshMemberships() }
                        }
                        ActionButton {
                            objectName: "homePublicGithub"
                            text: root.tr("My public GitHub repositories", "Meine öffentlichen GitHub-Repositories")
                            enabled: !!mobileAuth.githubAccount && !remote.commandBusy
                            onClicked: {
                                const c = workspace.ownerContext
                                if (workspace.selectOwnerContext(c.name, c.github, c.launchpad, false) && remote.openRepositoryScope("public")) {
                                    root.remoteSearch = ""; root.packageFilter = "all"; root.remoteReturnPage = 0; root.page = 2
                                }
                            }
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            TextField { id: exactRepoName; objectName: "exactRepoName"; Layout.fillWidth: true; placeholderText: root.tr("Repository name", "Repository-Name") }
                            ActionButton {
                                objectName: "exactRepoOpen"
                                Layout.fillWidth: false
                                text: root.tr("Open", "Öffnen")
                                enabled: !!mobileAuth.githubAccount && exactRepoName.text.trim() !== ""
                                onClicked: {
                                    if (remote.openExactRepository(exactRepoName.text)) { root.remoteSearch = ""; root.packageFilter = "all"; root.remoteReturnPage = 0; root.page = 2 }
                                }
                            }
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            ActionButton {
                                text: root.tr("Updates", "Aktualisierbar")
                                onClicked: root.openFilteredPackages("available")
                            }
                            ActionButton {
                                text: root.tr("Build errors", "Buildfehler")
                                onClicked: root.openFilteredPackages("failed")
                            }
                        }
                        ActionButton {
                            objectName: "homePersonalLaunchpad"
                            text: root.tr("Launchpad repositories", "Launchpad-Repositories")
                            onClicked: {
                                if (remote.openContextAccount("personal_repositories")) { root.remoteSearch = ""; root.packageFilter = "all"; root.remoteReturnPage = 0; root.page = 2 }
                            }
                        }
                        ActionButton {
                            objectName: "homeProjectAssistant"
                            text: root.tr("New project", "Projekt neu")
                            visible: !workspace.ownerContext.team
                            onClicked: {
                                if (remote.openAccount("project_assistant")) { root.remoteSearch = ""; root.packageFilter = "all"; root.remoteReturnPage = 0; root.page = 2 }
                            }
                        }
                        ActionButton {
                            text: root.tr("Package setup jobs", "Paketierungsaufträge")
                            visible: !workspace.ownerContext.team
                            onClicked: {
                                if (remote.openAccount("setup_jobs")) { root.remoteSearch = ""; root.packageFilter = "all"; root.remoteReturnPage = 0; root.page = 2 }
                            }
                        }
                        ActionButton {
                            text: root.tr("More teams", "Weitere Teams")
                            onClicked: { if (remote.openAccount("teams")) { root.remoteSearch = ""; root.remoteReturnPage = 0; root.page = 2 } }
                        }
                        ActionButton {
                            text: root.tr("GitHub organizations", "GitHub-Organisationen")
                            onClicked: { if (remote.openOrganizations()) { root.remoteSearch = ""; root.remoteReturnPage = 0; root.page = 2 } }
                        }
                    }
                    Panel {
                        visible: workspace.account === ""
                        contentItem: ColumnLayout {
                            Label {
                                text: root.tr("Get started", "Erste Schritte")
                                font.weight: Font.DemiBold
                                color: root.ink
                            }
                            Secondary { text: root.tr("Choose a local workspace in Accounts to organize projects and browse Launchpad.", "Wähle unter Konten einen Arbeitsbereich für Projekte und Launchpad.") }
                            ActionButton {
                                text: root.tr("Open accounts", "Konten öffnen")
                                primaryAction: true
                                onClicked: root.page = 3
                            }
                        }
                    }
                    RowLayout {
                        visible: root.showHomeTools && workspace.projects.length > 0 && !workspace.ownerContext.team
                        Layout.fillWidth: true
                        spacing: 8
                        Metric { value: String(workspace.projects.length); caption: root.tr("Local projects", "Lokale Projekte") }
                        Metric { value: String(buildMonitor.targetCount); caption: root.tr("Selected PPAs", "Gewählte PPAs") }
                    }


                }

                ColumnLayout {
                    objectName: "launchpadWorkspacePage"
                    visible: root.page === 5
                    Layout.fillWidth: true
                    Layout.margins: 16
                    spacing: 12
                    SectionTitle { text: "Launchpad" }
                    Secondary { text: workspace.account || root.tr("Choose an account in Settings", "Konto in Einstellungen auswählen"); textFormat: Text.PlainText }
                    GridLayout {
                        Layout.fillWidth: true
                        columns: root.tabletLayout ? 2 : 1
                        columnSpacing: 10
                        rowSpacing: 10
                        Repeater {
                            model: [
                                {key: "archives", glyph: "package", title: root.tr("PPAs", "PPAs"), desc: root.tr("Archives, packages and PPA bugs", "Archive, Pakete und PPA-Bugs")},
                                {key: "recipes", glyph: "git", title: root.tr("Recipes", "Rezepte"), desc: root.tr("Build recipes and history", "Build-Rezepte und Verlauf")},
                                {key: "activity", glyph: "build", title: root.tr("Builds", "Builds"), desc: root.tr("Current builds and logs", "Laufende Builds und Logs")},
                                {key: "owned_projects", glyph: "team", title: root.tr("Projects and bugs", "Projekte und Bugs"), desc: root.tr("Launchpad projects and issue tracking", "Launchpad-Projekte und Bugtracking")},
                                {key: "personal_repositories", glyph: "git", title: root.tr("Git imports", "Git-Importe"), desc: root.tr("Repositories and imports", "Repositories und Importe")},
                                {key: "copy_history", glyph: "clock", title: root.tr("Package copies", "Kopieraufträge"), desc: root.tr("Track publication copies", "Paketkopien verfolgen")},
                                {key: "ppa_create", glyph: "package", title: root.tr("New PPA", "Neue PPA"), desc: root.tr("Create a public archive", "Öffentliches Archiv erstellen")}
                            ]
                            delegate: Button {
                                id: launchpadSection
                                required property var modelData
                                objectName: "launchpadSection_" + modelData.key
                                Layout.fillWidth: true
                                Layout.minimumHeight: 76
                                padding: 12
                                enabled: !remote.commandBusy
                                background: Rectangle {
                                    radius: 12
                                    color: launchpadSection.down ? root.subtleColor : root.surfaceColor
                                    border.color: launchpadSection.activeFocus ? root.accent : root.outline
                                }
                                contentItem: RowLayout {
                                    spacing: 12
                                    OverviewGlyph { kind: launchpadSection.modelData.glyph; strokeColor: root.warningColor }
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Label { text: launchpadSection.modelData.title; color: root.ink; font.weight: Font.DemiBold; font.pixelSize: 16 }
                                        Secondary { text: launchpadSection.modelData.desc }
                                    }
                                    Label { text: "›"; color: root.muted; font.pixelSize: 22 }
                                }
                                onClicked: root.openLaunchpadSection(modelData.key)
                            }
                        }
                    }
                    ActionButton {
                        objectName: "launchpadOwnPackages"
                        text: root.tr("My package tasks", "Meine Paketaufgaben")
                        onClicked: root.openPersonalRecipes(false)
                    }
                }

                ColumnLayout {
                    objectName: "resourcesPage"
                    visible: root.page === 1
                    Layout.fillWidth: true
                    Layout.margins: 16
                    RowLayout {
                        Layout.fillWidth: true
                        SectionTitle { text: root.tr("Local projects", "Lokale Projekte") }
                        ActionButton {
                            Layout.fillWidth: false
                            text: root.tr("+ Add", "+ Neu")
                            primaryAction: true
                            enabled: workspace.account !== ""
                            onClicked: { editor.editingId = ""; editor.open() }
                        }
                    }
                    Secondary {
                        visible: workspace.projects.length === 0
                        text: root.tr("No local projects yet. Add a project to group repositories and PPAs.", "Noch keine lokalen Projekte. Lege ein Projekt für Repositories und PPAs an.")
                    }
                    GridLayout {
                        Layout.fillWidth: true
                        columns: root.width >= 700 ? 3 : root.width >= 500 ? 2 : 1
                        Repeater {
                            model: workspace.projects
                            delegate: Button {
                                id: projectCard
                                required property var modelData
                                Layout.fillWidth: true
                                Layout.minimumHeight: 58
                                padding: 7
                                Accessible.name: modelData.name
                                background: Rectangle {
                                    radius: 14
                                    color: projectCard.down ? root.subtleColor : root.surfaceColor
                                    border.color: projectCard.modelData.selected ? root.accent : root.outline
                                }
                                contentItem: RowLayout {
                                    spacing: 12
                                    Rectangle {
                                        Layout.preferredWidth: 44
                                        Layout.preferredHeight: 44
                                        radius: 11
                                        color: root.subtleColor
                                        Image {
                                            anchors.fill: parent
                                            anchors.margins: 5
                                            source: projectCard.modelData.logo
                                            fillMode: Image.PreserveAspectFit
                                            sourceSize.width: 96
                                            sourceSize.height: 96
                                        }
                                        Label {
                                            anchors.centerIn: parent
                                            visible: !projectCard.modelData.logo
                                            text: projectCard.modelData.name.slice(0, 2).toUpperCase()
                                            font.weight: Font.DemiBold
                                            color: root.accent
                                        }
                                    }
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Label {
                                            Layout.fillWidth: true
                                            text: projectCard.modelData.name
                                            textFormat: Text.PlainText
                                            color: root.ink
                                            font.weight: Font.DemiBold
                                            wrapMode: Text.Wrap
                                        }
                                        Secondary { text: projectCard.modelData.repositoryCount + root.tr(" repositories", " Repositories") + (projectCard.modelData.recipeCount ? " · " + projectCard.modelData.recipeCount + root.tr(" linked recipes", " verknüpfte Rezepte") : "") + (projectCard.modelData.ppaCount ? " · " + projectCard.modelData.ppaCount + " PPAs" : "") }
                                    }
                                    Label { text: "›"; font.pixelSize: 24; color: root.muted }
                                }
                                onClicked: {
                                    if (workspace.selectProject(modelData.id))
                                        root.openProjectPackages(modelData.id)
                                }
                            }
                        }
                    }
                    SectionTitle { text: workspace.selectedName || root.tr("Resources", "Ressourcen"); textFormat: Text.PlainText }
                    ActionButton { text: root.tr("Project packages", "Projektpakete"); visible: !!workspace.selectedProject.id; onClicked: root.openProjectPackages(workspace.selectedProject.id) }
                    ActionButton { text: root.tr("Project GitHub", "Projekt-GitHub"); visible: !!workspace.selectedProject.repositories; onClicked: root.openProjectGithub(workspace.selectedProject.id) }
                    Repeater {
                        model: remote.forkWatchNotices
                        delegate: Label {
                            required property var modelData
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            textFormat: Text.PlainText
                            text: modelData.repository + " · " + modelData.label
                                  + (modelData.messages.length ? "\n" + modelData.messages.join("\n") : "")
                            font.bold: modelData.unread > 0
                        }
                    }
                    ActionButton {
                        text: root.tr("Mark PR notices read", "PR-Meldungen gelesen")
                        visible: remote.forkWatchNotices.some(n => n.unread > 0)
                        enabled: !remote.commandBusy
                        onClicked: remote.acknowledgeForkWatch()
                    }
                    Label {
                        visible: workspace.resources.length === 0
                        text: root.tr("Select a project with resources.", "Projekt mit Ressourcen auswählen.")
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                    }
                    CheckBox {
                        visible: workspace.selectedName !== ""
                        text: root.tr("Monitor PPA builds", "PPA-Builds überwachen")
                        Accessible.description: root.tr("Monitor selected PPAs while app is active", "Ausgewählte PPAs bei aktiver App überwachen")
                        checked: buildMonitor.enabled
                        onToggled: buildMonitor.setEnabled(checked)
                    }
                    Secondary {
                        visible: workspace.selectedName !== ""
                        text: root.tr("Only selected PPAs. Foreground checks every two minutes.", "Nur gewählte PPAs. Vordergrundprüfung alle zwei Minuten.")
                    }
                    CheckBox {
                        visible: buildMonitor.backgroundSupported && buildMonitor.enabled && workspace.selectedName !== ""
                        text: root.tr("Monitor in Android background", "Auch im Android-Hintergrund überwachen")
                        checked: buildMonitor.backgroundEnabled
                        onToggled: buildMonitor.setBackgroundEnabled(checked)
                    }
                    Secondary {
                        visible: buildMonitor.backgroundSupported && buildMonitor.backgroundEnabled && buildMonitor.enabled
                        text: buildMonitor.backgroundState === "error"
                              ? root.tr("Background scheduling unavailable. Foreground monitoring continues.", "Hintergrundplanung nicht verfügbar. Vordergrundüberwachung läuft weiter.")
                              : root.tr("Android schedules checks no more frequently than every 15 minutes; battery restrictions may delay them.", "Android plant Prüfungen frühestens alle 15 Minuten; Akku-Beschränkungen können sie verzögern.")
                    }
                    CheckBox {
                        visible: remote.forkNotificationsSupported && workspace.selectedName !== ""
                        text: root.tr("Android pull request notifications", "Android-PR-Benachrichtigungen")
                        checked: remote.forkNotificationsEnabled
                        onToggled: remote.setForkNotificationsEnabled(checked)
                    }
                    Secondary {
                        visible: remote.forkNotificationsSupported && remote.forkNotificationsEnabled
                        text: remote.forkNotificationState === "allowed"
                              ? root.tr("PR notifications allowed.", "PR-Benachrichtigungen erlaubt.")
                              : root.tr("PR notification permission or bridge not confirmed; in-app notices remain.", "PR-Benachrichtigungen nicht bestätigt; In-App-Meldungen bleiben.")
                    }
                    ActionButton {
                        visible: remote.forkNotificationsSupported && remote.forkNotificationsEnabled && remote.forkNotificationState !== "allowed"
                        text: root.tr("Android notification settings", "Android-Benachrichtigungseinstellungen")
                        onClicked: remote.openForkNotificationSettings()
                    }
                    CheckBox {
                        visible: buildMonitor.notificationsSupported && buildMonitor.enabled && workspace.selectedName !== ""
                        text: root.tr("Android build notifications", "Android-Buildbenachrichtigungen")
                        checked: buildMonitor.notificationsEnabled
                        onToggled: buildMonitor.setNotificationsEnabled(checked)
                    }
                    Secondary {
                        visible: buildMonitor.notificationsSupported && buildMonitor.enabled && buildMonitor.notificationsEnabled
                        text: buildMonitor.notificationState === "allowed"
                              ? root.tr("System notifications allowed.", "Systembenachrichtigungen erlaubt.")
                              : buildMonitor.notificationState === "error"
                                ? root.tr("Notification bridge unavailable; in-app monitoring continues.", "Benachrichtigungen nicht verfügbar; Überwachung in der App läuft weiter.")
                                : root.tr("Allow notifications in Android; in-app monitoring continues.", "Benachrichtigungen in Android erlauben; Überwachung in der App läuft weiter.")
                    }
                    ActionButton {
                        visible: buildMonitor.notificationsSupported && buildMonitor.enabled &&
                                 buildMonitor.notificationsEnabled && buildMonitor.notificationState !== "allowed"
                        text: root.tr("Android notification settings", "Android-Benachrichtigungseinstellungen")
                        onClicked: buildMonitor.openNotificationSettings()
                    }
                    Label {
                        visible: buildMonitor.enabled && buildMonitor.unavailable > 0
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: root.tr("PPA build lists unavailable: ", "PPA-Buildlisten nicht erreichbar: ") + buildMonitor.unavailable
                    }
                    RowLayout {
                        visible: workspace.selectedName !== ""
                        Layout.fillWidth: true
                        ActionButton {
                            Layout.fillWidth: true
                            text: root.tr("Edit project", "Projekt bearbeiten")
                            onClicked: { editor.editingId = workspace.selectedProject.id; editor.open() }
                        }
                        ActionButton {
                            Layout.fillWidth: true
                            destructive: true
                            text: root.tr("Remove", "Entfernen")
                            onClicked: {
                                removeDialog.targetId = workspace.selectedProject.id
                                removeDialog.targetName = workspace.selectedName
                                removeDialog.targetAccount = workspace.account
                                removeDialog.open()
                            }
                        }
                    }
                    RowLayout {
                        visible: workspace.selectedName !== ""
                        Layout.fillWidth: true
                        ActionButton {
                            Layout.fillWidth: true
                            text: root.tr("Move earlier", "Nach vorne")
                            enabled: workspace.canMoveEarlier
                            onClicked: workspace.moveProject(-1)
                        }
                        ActionButton {
                            Layout.fillWidth: true
                            text: root.tr("Move later", "Nach hinten")
                            enabled: workspace.canMoveLater
                            onClicked: workspace.moveProject(1)
                        }
                    }
                    Repeater {
                        model: workspace.resources
                        delegate: Panel {
                            required property var modelData
                            contentItem: ColumnLayout {
                                spacing: 8
                                Label {
                                    Layout.fillWidth: true
                                    text: modelData.label
                                    textFormat: Text.PlainText
                                    font.weight: Font.DemiBold
                                    wrapMode: Text.Wrap
                                }
                                GridLayout {
                                    Layout.fillWidth: true
                                    columns: 2
                                    columnSpacing: 6
                                    rowSpacing: 6
                                ActionButton {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 1
                                    text: modelData.kind === "ppa" ? root.tr("Packages", "Pakete")
                                          : modelData.kind === "github" ? "Branches" : "Repositories"
                                    onClicked: root.openResource(modelData.kind, modelData.value,
                                        modelData.kind === "ppa" ? "packages" :
                                        modelData.kind === "github" ? "branches" : "repositories")
                                }
                                ActionButton {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 1
                                    visible: modelData.kind === "project"
                                    text: root.actionTitle("import_create")
                                    onClicked: root.openResource(modelData.kind, modelData.value, "import_create")
                                }
                                ActionButton {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 1
                                    visible: modelData.kind === "ppa"
                                    primaryAction: true
                                    text: root.tr("Dashboard", "Build-Übersicht")
                                    onClicked: root.openResource(modelData.kind, modelData.value, "dashboard")
                                }
                                ActionButton {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 1
                                    visible: modelData.kind === "ppa" || modelData.kind === "github"
                                    text: modelData.kind === "ppa" ? "Builds" : "Workflows"
                                    onClicked: root.openResource(modelData.kind, modelData.value,
                                        modelData.kind === "ppa" ? "builds" : "workflows")
                                }
                                }
                            }
                        }
                    }
                    Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: root.tr("Public browsing; supported commands require the verified account.",
                                      "Öffentliche Navigation; unterstützte Aktionen benötigen das verifizierte Konto.")
                    }
                }
                ColumnLayout {
                    objectName: "remotePage"
                    visible: root.page === 2
                    Layout.fillWidth: true
                    Layout.margins: 16
                    SectionTitle { text: remote.setupView === "setup_jobs" ? root.tr("Package setup jobs", "Paketierungsaufträge") : remote.setupView === "setup_review" ? remote.displayTitle(remote.title, root.german) : remote.setupView === "setup_options" ? root.tr("Package configuration", "Paket konfigurieren") : remote.repositoryScope !== "" && remote.providerListKind === "repositories" ? root.tr("GitHub repositories", "GitHub-Repositories") + " · " + remote.providerListOwner : remote.displayTitle(remote.title, root.german); textFormat: Text.PlainText }
                    ColumnLayout {
                        visible: remote.providerListKind !== ""
                        Layout.fillWidth: true
                        Secondary {
                            text: root.tr("Owner: ", "Eigentümer: ") + remote.providerListOwner
                            textFormat: Text.PlainText
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            TextField {
                                id: providerOwnerInput
                                objectName: "providerOwnerInput"
                                Layout.fillWidth: true
                                placeholderText: remote.providerArea === "github"
                                    ? root.tr("User or organization", "Benutzer oder Organisation")
                                    : root.tr("User or team", "Benutzer oder Team")
                                text: remote.providerListOwner
                                selectByMouse: true
                                onAccepted: providerOwnerOpen.clicked()
                            }
                            ActionButton {
                                id: providerOwnerOpen
                                objectName: "providerOwnerOpen"
                                Layout.fillWidth: false
                                text: root.tr("Open", "Öffnen")
                                enabled: !remote.commandBusy && !remote.busy && providerOwnerInput.text.trim() !== ""
                                onClicked: {
                                    if (remote.browseProviderOwner(remote.providerArea, providerOwnerInput.text, remote.providerListKind)) {
                                        root.remoteSearch = ""; root.packageFilter = "all"; root.checkAfterOpen = 0
                                        root.resetScroll()
                                    }
                                }
                            }
                        }
                        ComboBox {
                            objectName: "providerMembershipSelector"
                            Layout.fillWidth: true
                            textRole: "label"
                            model: [{owner: "", label: root.tr("Choose membership", "Mitgliedschaft auswählen")}].concat(
                                remote.membershipChoices.filter(choice => choice.provider === remote.providerArea))
                            visible: count > 1
                            enabled: !remote.busy && !remote.commandBusy
                            currentIndex: 0
                            onActivated: {
                                const choice = model[currentIndex]
                                if (choice.owner && remote.browseProviderOwner(remote.providerArea, choice.owner, remote.providerListKind)) {
                                    root.remoteSearch = ""; root.packageFilter = "all"; root.checkAfterOpen = 0
                                    root.resetScroll()
                                }
                                currentIndex = 0
                            }
                        }
                        ActionButton {
                            objectName: "providerListSwitch"
                            visible: remote.providerListKind === "archives" || remote.providerListKind === "owned_projects"
                            enabled: !remote.commandBusy && !remote.busy
                            text: remote.providerListKind === "archives" ? root.tr("Projects", "Projekte") : "PPAs"
                            onClicked: {
                                if (remote.browseProviderOwner("launchpad", remote.providerListOwner,
                                        remote.providerListKind === "archives" ? "owned_projects" : "archives")) {
                                    root.remoteSearch = ""; root.packageFilter = "all"; root.resetScroll()
                                }
                            }
                        }
                    }
                    Secondary {
                        objectName: "projectWorkspaceIdentity"
                        visible: remote.projectWorkspaceName !== ""
                        text: remote.projectWorkspaceName
                        textFormat: Text.PlainText
                        font.weight: Font.DemiBold
                    }
                    GridLayout {
                        objectName: "projectWorkspaceNavigation"
                        visible: remote.projectWorkspaceName !== ""
                        Layout.fillWidth: true
                        columns: root.width >= 650 ? 3 : 2
                        Repeater {
                            model: ["lp_bugs", "import_create", "lp_bugs_all"]
                            delegate: ActionButton {
                                required property string modelData
                                objectName: "projectWorkspace_" + modelData
                                text: root.actionTitle(modelData)
                                enabled: remote.loaded && !remote.busy && !remote.commandBusy
                                onClicked: if (remote.openProjectSection(modelData, remote.revision)) {
                                    root.remoteSearch = ""; Qt.callLater(root.resetScroll)
                                }
                            }
                        }
                    }
                    Secondary {
                        objectName: "homeTaskInventoryScope"
                        visible: remote.homeTaskInventory
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: root.tr("Loaded own recipes: ", "Geladene eigene Rezepte: ") + remote.rows.length
                              + (remote.homeTaskInventoryPartial ? root.tr(" · partial inventory", " · Teilbestand") : "")
                    }
                    ActionButton {
                        objectName: "browseAllRecipePages"
                        visible: remote.homeTaskInventory
                        enabled: !remote.busy && !remote.commandBusy
                        text: root.tr("Browse all recipe pages", "Alle Rezeptseiten durchsuchen")
                        onClicked: {
                            if (remote.openPersonalRecipePackages()) {
                                root.remoteSearch = ""; root.checkAfterOpen = 0; root.resetScroll()
                            }
                        }
                    }
                    TextField {
                        id: search
                        objectName: "localPageFilter"
                        visible: !remote.isLog && !remote.isBuildDetails && remote.setupView === "" && remote.repositoryTargetName === ""
                        Layout.fillWidth: true
                        text: root.remoteSearch
                        onTextEdited: root.remoteSearch = text
                        placeholderText: remote.isPackageList ? root.tr("Search package or repository", "Paket oder Repository suchen") : root.tr("Filter this page", "Diese Seite filtern")
                    }
                    ComboBox {
                        objectName: "branchSort"
                        visible: remote.isBranchList
                        Layout.fillWidth: true
                        model: [root.tr("Newest commits first", "Neueste Commits zuerst"),
                                root.tr("Oldest commits first", "Älteste Commits zuerst"),
                                root.tr("Name A–Z", "Name A–Z")]
                        currentIndex: root.branchSort
                        onActivated: { root.branchSort = currentIndex; root.resetScroll() }
                    }
                    RowLayout {
                        visible: remote.isPackageList
                        Layout.fillWidth: true
                        spacing: 4
                        Repeater {
                            model: [{key: "all", label: root.tr("All", "Alle")},
                                    {key: "available", label: root.tr("Updates", "Updates")},
                                    {key: "failed", label: root.tr("Problems", "Probleme")}]
                            delegate: ActionButton {
                                required property var modelData
                                objectName: "quickPackageFilter_" + modelData.key
                                Layout.minimumHeight: 34
                                padding: 3
                                horizontalPadding: 4
                                primaryAction: root.packageFilter === modelData.key
                                text: modelData.label + " (" + root.pageStatusCount(modelData.key) + ")"
                                onClicked: root.packageFilter = modelData.key
                            }
                        }
                    }
                    Secondary {
                        objectName: "lastKnownUpdatesNote"
                        readonly property int count: remote.rows.filter(r =>
                            (r.packageLastState === "available" || r.packageState === "available") &&
                            !r.packageTaskCategories.includes("available")).length
                        visible: remote.isPackageList && count > 0
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: root.tr("Last-known updates awaiting verification: ", "Zuletzt bekannte Updates, erneut zu prüfen: ") + count
                    }
                    ColumnLayout {
                        visible: remote.repositoryScope !== "" && root.showRepositoryTools
                        Layout.fillWidth: true
                        Secondary { text: root.tr("Show repositories from", "Repositories anzeigen aus") }
                        ComboBox {
                            objectName: "repositoryScopeSelector"
                            Layout.fillWidth: true
                            textRole: "label"
                            valueRole: "key"
                            model: root.repositoryScopeOptions()
                            currentIndex: indexOfValue(remote.repositoryScope)
                            enabled: !remote.busy && !remote.commandBusy
                            onActivated: root.chooseRepositoryScope(currentValue)
                        }
                        Secondary {
                            visible: remote.repositoryScope.startsWith("project:") && (remote.hasNext || remote.offset > 0)
                            text: root.tr("Additional project pages may contain more repositories.", "Weitere Projektseiten können zusätzliche Repositories enthalten.")
                        }
                    }
                    Secondary {
                        objectName: "remoteScopeSummary"
                        visible: remote.setupView === "" && !remote.isBuildDetails
                        text: remote.repositoryScope === "public" || remote.repositoryScope === "team_public"
                            ? root.tr("Public repositories", "Öffentliche Repositories")
                            : remote.repositoryScope === "own" ? root.tr("My repositories", "Meine Repositories")
                            : remote.repositoryScope === "shared" ? root.tr("All accessible repositories", "Alle freigegebenen Repositories")
                            : remote.authenticated ? root.tr("Signed-in GitHub", "Angemeldetes GitHub")
                              : root.tr("Public data", "Öffentliche Daten")
                        Layout.fillWidth: true
                    }
                    Secondary {
                        objectName: "setupOptionalAI"
                        visible: remote.setupView === "setup_options" || remote.setupView === "setup_review"
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: root.tr("AI packaging · AI required · currently available on desktop only",
                                      "KI-Paketierung · KI erforderlich · derzeit nur am Desktop verfügbar")
                    }
                    Secondary {
                        objectName: "setupPollFeedback"
                        visible: remote.setupView === "setup_jobs" && remote.setupPollError !== ""
                        text: root.tr("Automatic check: ", "Automatische Prüfung: ") + remote.displayError(remote.setupPollError, root.german)
                        color: root.dangerColor
                        textFormat: Text.PlainText
                    }
                    Secondary {
                        objectName: "packageStatusIntro"
                        visible: remote.isPackageStatus
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: root.tr("Each card is a separate Ubuntu build target. Choose the next action for the desired version.",
                                      "Jede Karte ist ein eigenes Ubuntu-Paketziel. Wähle die nächste Aktion für die gewünschte Version.")
                    }
                    ToolButton {
                        objectName: "packageSummaryDetails"
                        visible: remote.isPackageStatus && remote.summary !== ""
                        text: root.showPackageSummaryTechnical ? root.tr("Hide diagnostics", "Diagnose ausblenden")
                            : root.tr("Technical diagnostics", "Technische Diagnose")
                        onClicked: root.showPackageSummaryTechnical = !root.showPackageSummaryTechnical
                    }
                    Secondary {
                        objectName: "packageRawSummary"
                        visible: (!remote.isPackageStatus || root.showPackageSummaryTechnical) && remote.summary !== "" && (remote.repositoryScope === "" || remote.repositoryScope.startsWith("project:")) && (remote.dashboardMetrics.length === 0 || remote.multiDashboard)
                        text: remote.setupView === "setup_jobs" ? root.tr("Confirmed setup jobs. Build success and publication are checked separately.", "Bestätigte Aufträge. Bauerfolg und Veröffentlichung werden separat geprüft.") : remote.setupView === "setup_options" ? root.tr("No changes yet.", "Noch keine Änderungen in Launchpad.") : remote.displaySummary(remote.summary, root.german)
                        textFormat: Text.PlainText
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                    }
                    ActionButton {
                        objectName: "templateSearchExternal"
                        visible: remote.templateSearchUrl !== ""
                        enabled: !remote.busy
                        text: root.tr("Search more public PPAs on Launchpad", "Weitere öffentliche PPAs auf Launchpad suchen")
                        onClicked: Qt.openUrlExternally(remote.templateSearchUrl)
                    }
                    ActionButton {
                        objectName: "repositoryRecipeMapping"
                        visible: remote.isRepositoryRecipeMapping
                        enabled: !remote.busy && !remote.commandBusy
                        text: root.tr("Change Launchpad mapping", "Launchpad-Zuordnung ändern")
                        onClicked: {
                            packageMapping.rowIndex = -1
                            packageMapping.revision = remote.revision
                            packagePath.text = remote.repositoryMappingPath
                            packageMapping.open()
                        }
                    }
                    ActionButton {
                        objectName: "rememberRepositoryRecipeMapping"
                        visible: remote.canRememberRepositoryMapping
                        enabled: !remote.busy && !remote.commandBusy
                        property int savedRevision: -1
                        text: savedRevision === remote.revision
                            ? root.tr("Mapping saved locally", "Zuordnung lokal gespeichert")
                            : root.tr("Remember mapping locally", "Zuordnung lokal merken")
                        onClicked: {
                            if (remote.rememberRepositoryMapping(remote.revision))
                                savedRevision = remote.revision
                        }
                    }
                    ActionButton {
                        objectName: "checkSavedChain"
                        visible: remote.isPackageChain
                        enabled: !remote.busy && !remote.commandBusy
                        primaryAction: true
                        text: root.tr("Check package status", "Paketstände prüfen")
                        onClicked: remote.checkChain()
                    }
                    Secondary {
                        objectName: "knownRepairNotice"
                        Layout.fillWidth: true
                        visible: remote.knownRepairCommit !== ""
                        textFormat: Text.PlainText
                        text: root.tr("Known fix: previously published for the same failure and target; current candidate rechecked. New build not yet confirmed.",
                            "Bekannte Korrektur: Für denselben Fehler und dasselbe Ziel bereits veröffentlicht; aktueller Vorschlag erneut geprüft. Neuer Build noch nicht bestätigt.")
                            + "\n" + remote.knownRepairCommit.slice(0, 12)
                    }
                    ActionButton {
                        objectName: "mobileRepairAutomatic"
                        visible: remote.isRepairFollowup && remote.repairAutomaticText(remote.revision) !== ""
                        text: root.tr("Continue repair automatically", "Reparatur automatisch fortsetzen")
                        enabled: !remote.busy && !remote.commandBusy
                        onClicked: root.confirmChainAction("repair", -1)
                    }
                    ColumnLayout {
                        objectName: "mobileChainControls"
                        visible: remote.isPackageChain && remote.chainItems.length > 0
                        Layout.fillWidth: true
                        Secondary {
                            Layout.fillWidth: true
                            text: remote.chainAutomatic ? root.tr("Automatic execution running · current app session", "Automatik läuft · aktuelle App-Sitzung")
                                : root.tr("Plan: ", "Plan: ") + root.chainState(remote.chainPhase)
                            textFormat: Text.PlainText
                        }
                        Secondary {
                            Layout.fillWidth: true
                            visible: remote.chainMessage !== ""
                            text: remote.chainMessage
                            textFormat: Text.PlainText
                        }
                        ActionButton {
                            objectName: "mobileToggleChain"
                            text: remote.chainPhase === "active" ? root.tr("Pause plan", "Plan pausieren") : root.tr("Activate manual plan", "Manuellen Plan aktivieren")
                            enabled: !remote.busy && !remote.commandBusy
                            onClicked: remote.toggleChain()
                        }
                        ActionButton {
                            objectName: "mobileAutoChain"
                            visible: remote.chainPhase !== "complete"
                            text: remote.chainAutomatic ? root.tr("Pause automation", "Automatik anhalten") : root.tr("Run chain automatically", "Paketkette automatisch abarbeiten")
                            enabled: remote.chainAutomatic || (remote.chainAuthorized && !remote.busy && !remote.commandBusy)
                            onClicked: {
                                if (remote.chainAutomatic) remote.pauseChainAutomatic()
                                else root.confirmChainAction("auto", -1)
                            }
                        }
                        Repeater {
                            model: remote.isPackageChain ? remote.chainItems : []
                            delegate: Panel {
                                required property var modelData
                                Layout.fillWidth: true
                                contentItem: ColumnLayout {
                                    Label {
                                        Layout.fillWidth: true
                                        text: (modelData.layer || "—") + ". " + modelData.name
                                        color: root.ink; font.bold: true; wrapMode: Text.WrapAnywhere
                                        textFormat: Text.PlainText
                                    }
                                    Secondary {
                                        Layout.fillWidth: true
                                        text: modelData.target + "\n" + modelData.branch + " · " + modelData.sha.slice(0, 12)
                                        textFormat: Text.PlainText
                                    }
                                    Secondary {
                                        Layout.fillWidth: true
                                        text: (modelData.stale ? root.tr("Last known: ", "Zuletzt: ") : "") + root.chainState(modelData.state) +
                                              (modelData.checkedAt ? "\n" + modelData.checkedAt : "") +
                                              (modelData.evidence ? "\n" + modelData.evidence : "") +
                                              (modelData.unresolved ? "\n" + root.tr("Unresolved dependencies: ", "Offene Abhängigkeiten: ") + modelData.unresolved : "")
                                        textFormat: Text.PlainText
                                    }
                                    ActionButton {
                                        objectName: "mobileChainStep_" + modelData.index
                                        visible: modelData.action !== ""
                                        text: modelData.action === "import_available" ? root.tr("Request import", "Import anfordern") : root.tr("Request build", "Build anfordern")
                                        enabled: remote.chainAuthorized && !remote.busy && !remote.commandBusy
                                        onClicked: root.confirmChainAction("step", modelData.index)
                                    }
                                    ActionButton {
                                        visible: modelData.state === "failed"
                                        text: root.tr("Analyze build failure", "Buildfehler reparieren")
                                        enabled: !remote.busy && !remote.commandBusy
                                        onClicked: remote.requestChainRepair("failure", modelData.index, remote.revision)
                                    }
                                    ActionButton {
                                        visible: ["failed", "changed", "repair"].includes(modelData.state)
                                        text: root.tr("Check repaired source", "Reparaturstand prüfen")
                                        enabled: !remote.busy && !remote.commandBusy
                                        onClicked: remote.requestChainRepair("adopt", modelData.index, remote.revision)
                                    }
                                }
                            }
                        }
                        Repeater {
                            model: remote.chainFailures
                            delegate: ActionButton {
                                required property var modelData
                                text: root.tr("Analyze", "Analysieren") + " · " + modelData.kind + " · " + modelData.state
                                enabled: !remote.busy && !remote.commandBusy
                                onClicked: if (remote.openChainFailure(modelData.index, remote.revision)) root.resetScroll()
                            }
                        }
                        ActionButton {
                            objectName: "mobileAdoptChainRepair"
                            visible: remote.chainProposalText !== ""
                            text: root.tr("Adopt verified repair", "Bestätigte Reparatur übernehmen")
                            enabled: !remote.busy && !remote.commandBusy
                            onClicked: root.confirmChainAction("adopt", -1)
                        }
                    }
                    Secondary {
                        objectName: "currentActivityIntro"
                        visible: remote.currentActivity
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: root.tr("See the latest observed build attempts. Older failures are hidden when a newer build is known. Unknown totals mean the available build records are incomplete.",
                                      "Hier siehst du die zuletzt ermittelten Bauversuche. Ältere Fehler werden bei einem nachgewiesenen neueren Bau ausgeblendet. Sind die Daten unvollständig, bleiben die Gesamtzahlen offen.")
                    }
                    Secondary {
                        objectName: "ppaWorkspaceIdentity"
                        visible: remote.ppaWorkspaceName !== ""
                        text: remote.ppaWorkspaceName
                        textFormat: Text.PlainText
                        font.weight: Font.DemiBold
                    }
                    RowLayout {
                        objectName: "ppaWorkspaceNavigation"
                        visible: remote.ppaWorkspaceName !== ""
                        Layout.fillWidth: true
                        ActionButton {
                            objectName: "ppaWorkspacePackages"
                            text: root.tr("Packages", "Pakete")
                            enabled: remote.loaded && !remote.busy && !remote.commandBusy
                            onClicked: if (remote.openPpaSection("packages", remote.revision)) {
                                root.remoteSearch = ""; Qt.callLater(root.resetScroll)
                            }
                        }
                        ActionButton {
                            objectName: "ppaWorkspaceLinks"
                            text: root.tr("GitHub sources and targets", "GitHub-Quellen und Ziele")
                            enabled: remote.loaded && !remote.busy && !remote.commandBusy
                            onClicked: if (remote.openPpaSection("ppa_repository_links", remote.revision)) {
                                root.remoteSearch = ""; Qt.callLater(root.resetScroll)
                            }
                        }
                        ActionButton {
                            objectName: "ppaWorkspaceMore"
                            Layout.fillWidth: false
                            text: root.tr("More", "Mehr") + " ▾"
                            enabled: remote.loaded && !remote.busy && !remote.commandBusy
                            onClicked: ppaWorkspaceMenu.open()
                            Menu {
                                id: ppaWorkspaceMenu
                                Repeater {
                                    model: ["builds", "binaries", "details", "architectures", "lp_bugs", "lp_bugs_all"]
                                    delegate: MenuItem {
                                        required property string modelData
                                        text: root.actionTitle(modelData)
                                        onTriggered: if (remote.openPpaSection(modelData, remote.revision)) {
                                            root.remoteSearch = ""; Qt.callLater(root.resetScroll)
                                        }
                                    }
                                }
                            }
                        }
                    }
                    GridLayout {
                        objectName: "dashboardCounters"
                        visible: remote.dashboardMetrics.length > 0
                        Layout.fillWidth: true
                        columns: root.width >= 650 ? 3 : 2
                        columnSpacing: 8
                        rowSpacing: 8
                        Repeater {
                            model: remote.dashboardMetrics
                            delegate: Metric {
                                required property var modelData
                                value: modelData.value
                                caption: root.metricCaption(modelData.key)
                                valueColor: modelData.key === "succeeded" ? root.successColor :
                                            modelData.key === "failed" ? root.dangerColor :
                                            modelData.key === "pending" ? root.warningColor : root.ink
                            }
                        }
                    }
                    Secondary {
                        visible: remote.dashboardMetrics.length > 0
                        text: (remote.currentActivity ? remote.dashboardScope + " · " :
                               remote.multiDashboard ? root.tr("Selected PPA group only · ", "Nur diese PPA-Gruppe · ") :
                               root.tr("Launchpad binary build counters · ", "Launchpad-Binär-Buildzähler · ")) + remote.dashboardObservedAt
                    }
                    GridLayout {
                        visible: remote.repositoryScope.startsWith("project:") && root.showRepositoryTools
                        Layout.fillWidth: true
                        columns: 2
                        Repeater {
                            model: [{key: "package_current", label: root.tr("Current", "Aktuell")},
                                    {key: "available", label: root.tr("Updates", "Updates")},
                                    {key: "failed", label: root.tr("Build errors", "Buildfehler")},
                                    {key: "unknown", label: root.tr("Unverified", "Unbestätigt")}]
                            delegate: Metric {
                                required property var modelData
                                value: String(root.pageStatusCount(modelData.key))
                                caption: modelData.label + ((remote.hasNext || remote.offset > 0) ? root.tr(" · page", " · Seite") : "")
                                valueColor: root.statusColor(modelData.key)
                            }
                        }
                    }
                    RowLayout {
                        visible: remote.repositoryScope.startsWith("project:") && root.showRepositoryTools
                        Layout.fillWidth: true
                        ActionButton {
                            text: "GitHub"
                            visible: !!workspace.selectedProject.repositories
                            enabled: !remote.commandBusy
                            onClicked: root.openProjectGithub(workspace.selectedProject.id)
                        }
                        ActionButton {
                            text: "Launchpad"
                            visible: !!workspace.selectedProject.recipes
                            enabled: !remote.commandBusy
                            onClicked: root.openProjectPackages(workspace.selectedProject.id)
                        }
                    }
                    RowLayout {
                        visible: remote.repositoryScope.startsWith("project:") && root.showRepositoryTools
                        Layout.fillWidth: true
                        ActionButton {
                            text: root.tr("Edit project", "Projekt bearbeiten")
                            enabled: !remote.commandBusy && !!workspace.selectedProject.id
                            onClicked: { editor.editingId = workspace.selectedProject.id; editor.open() }
                        }
                        ActionButton {
                            text: root.tr("Project resources", "Projektressourcen")
                            onClicked: { remote.clear(); root.page = 1 }
                        }
                    }
                    Secondary {
                        visible: remote.isPackageList && root.showRepositoryTools
                        text: root.tr("GitHub source → Launchpad import → PPA build", "GitHub-Quellstand → Launchpad-Import → PPA-Build")
                    }
                    ActionButton {
                        objectName: "openCompatibilityMatrix"
                        visible: remote.isPackageList && root.showRepositoryTools
                        enabled: remote.loaded && !remote.busy && !remote.commandBusy && mainScroll.visibleRows.length > 0
                        text: root.tr("Build status by Ubuntu release", "Buildstatus nach Ubuntu-Version")
                        onClicked: {
                            compatibilityDialog.entries = root.matrixRows(mainScroll.visibleRows)
                            compatibilityDialog.openedRevision = remote.revision
                            compatibilityDialog.open()
                        }
                    }
                    ActionButton {
                        objectName: "openPackagePreflight"
                        visible: remote.isPackageList && root.showRepositoryTools
                        enabled: remote.loaded && !remote.busy && !remote.commandBusy && mainScroll.visibleRows.length > 0
                        text: root.tr("Check build requirements", "Build-Voraussetzungen prüfen")
                        onClicked: {
                            preflightDialog.openedRevision = remote.revision
                            if (remote.startPreflight(mainScroll.visibleRows.map(r => r.index), remote.revision))
                                preflightDialog.open()
                        }
                    }
                    ActionButton {
                        objectName: "selectPackagePreflight"
                        visible: remote.isPackageList && root.showRepositoryTools
                        enabled: remote.loaded && !remote.busy && !remote.commandBusy && mainScroll.visibleRows.length > 0
                        text: root.tr("Check selected targets …", "Bestimmte Ubuntu-Ziele prüfen …")
                        onClicked: {
                            preflightScopeDialog.openedRevision = remote.revision
                            preflightScopeDialog.choices = remote.preparePreflightSelection(mainScroll.visibleRows.map(r => r.index), remote.revision)
                            preflightScopeDialog.selected = []
                            preflightScopeDialog.open()
                        }
                    }
                    ActionButton {
                        objectName: "openFailureGroups"
                        visible: remote.currentActivity || (remote.isPackageList && root.showRepositoryTools)
                        enabled: remote.loaded && !remote.busy && !remote.commandBusy && mainScroll.visibleRows.length > 0
                        text: remote.currentActivity ? root.tr("Investigate build problems", "Bauprobleme untersuchen") : root.tr("Compare build failures", "Buildfehler vergleichen")
                        onClicked: {
                            failureGroupsDialog.openedRevision = remote.revision
                            if (remote.startFailureGroups(mainScroll.visibleRows.map(r => r.index), remote.revision))
                                failureGroupsDialog.open()
                        }
                    }
                    ActionButton {
                        objectName: "compareVisiblePackages"
                        visible: remote.isPackageList && (remote.busy || root.outstandingPackageRows().length > 0)
                        enabled: !remote.busy && !remote.commandBusy && root.outstandingPackageRows().length > 0
                        text: remote.homeTaskInventory ? root.tr("Check visible package status", "Sichtbare Paketstände prüfen")
                                                       : root.tr("Check remaining packages", "Offene Paketstände prüfen")
                        primaryAction: true
                        onClicked: root.checkOutstanding()
                    }
                    ActionButton {
                        objectName: "updateSelectedPackages"
                        property var visibleChoices: remote.packageBatchChoices.filter(choice => mainScroll.visibleRows.some(row => row.packageKey === choice.packageKey))
                        visible: visibleChoices.length > 0 && (root.showRepositoryTools || new Set(visibleChoices.map(c => c.packageKey)).size > 1)
                        enabled: !remote.busy && !remote.commandBusy
                        text: root.tr("Update selected packages", "Mehrere Pakete aktualisieren")
                        onClicked: {
                            packageBatchDialog.choices = visibleChoices
                            packageBatchDialog.revision = remote.revision
                            packageBatchDialog.selected = []
                            packageBatchDialog.open()
                        }
                    }
                    ProgressBar {
                        Layout.fillWidth: true
                        indeterminate: remote.busy
                        visible: remote.busy && !remote.isPackageList
                    }
                    Secondary {
                        visible: remote.packageProgress !== "" && !remote.isPackageList
                        text: root.tr("Packages checked: ", "Pakete geprüft: ") + remote.packageProgress
                    }
                    Secondary {
                        visible: remote.busy && !remote.isPackageList
                        text: remote.readCancelling
                              ? root.tr("Cancelling read; waiting for current request to return.", "Abbruch läuft; laufende Netzwerkanfrage wird beendet.")
                              : remote.readActivity !== ""
                                ? root.tr("Comparing package: ", "Paketvergleich: ") + remote.readActivity
                                : root.tr("Loading data…", "Daten werden geladen …")
                    }
                    ActionButton {
                        objectName: "cancelRemoteRead"
                        visible: remote.busy && !remote.isPackageList
                        enabled: !remote.readCancelling
                        text: root.tr("Cancel read", "Abfrage abbrechen")
                        onClicked: remote.cancelRead()
                    }
                    Label {
                        visible: remote.error !== ""
                        text: root.tr("Read failed: ", "Abruf fehlgeschlagen: ") + remote.displayError(remote.error, root.german)
                        color: root.dangerColor
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                    }
                    RowLayout {
                        visible: !remote.isPackageList || root.showRepositoryTools
                        Layout.fillWidth: true
                        ActionButton {
                            text: root.tr("Back", "Zurück")
                            onClicked: root.backRemote()
                        }
                        ActionButton {
                            text: root.tr("Refresh", "Aktualisieren")
                            primaryAction: true
                            enabled: !remote.busy
                            onClicked: remote.refresh()
                        }
                    }
                    Panel {
                        objectName: "buildSummaryPanel"
                        visible: remote.isBuildDetails && remote.loaded
                        padding: 10
                        contentItem: ColumnLayout {
                            spacing: 6
                            RowLayout {
                                Layout.fillWidth: true
                                OverviewGlyph {
                                    kind: root.fieldColor("State", remote.buildDetails.state || "") === root.dangerColor ? "alert"
                                        : root.fieldColor("State", remote.buildDetails.state || "") === root.successColor ? "check" : "clock"
                                    strokeColor: root.fieldColor("State", remote.buildDetails.state || "")
                                }
                                Label {
                                    objectName: "buildSummaryState"
                                    Layout.fillWidth: true
                                    text: remote.buildDetails.state === "Failed to upload"
                                        ? (remote.buildDetails.architecture === "Quellpaket" ? root.tr("Source package upload rejected", "Quellpaket-Upload abgelehnt") : root.tr("Binary package upload failed", "Binärpaket-Upload fehlgeschlagen"))
                                        : remote.buildDetails.state ? remote.displayState("State", remote.buildDetails.state, root.german) : root.tr("Status unknown", "Status unbekannt")
                                    color: root.fieldColor("State", remote.buildDetails.state || "")
                                    font.pixelSize: 17
                                    font.weight: Font.DemiBold
                                    textFormat: Text.PlainText
                                    wrapMode: Text.Wrap
                                }
                            }
                            Secondary {
                                objectName: "buildSummaryTarget"
                                text: [remote.buildDetails.archiveName ? "PPA: " + remote.buildDetails.archiveName : "",
                                       remote.buildDetails.series || "", remote.buildDetails.architecture || ""].filter(v => !!v).join(" · ")
                                textFormat: Text.PlainText
                                wrapMode: Text.WrapAnywhere
                            }
                            Secondary {
                                visible: !!remote.buildDetails.duration
                                text: root.tr("Duration: ", "Dauer: ") + (remote.buildDetails.duration || "")
                                textFormat: Text.PlainText
                            }
                        }
                    }
                    ActionButton {
                        objectName: "openBuildLog"
                        visible: remote.isBuildDetails && remote.loaded && remote.buildLogIndex >= 0
                        primaryAction: true
                        text: remote.buildDetails.state === "Failed to upload"
                            ? root.tr("View upload rejection", "Ablehnungsgrund ansehen")
                            : root.fieldColor("State", remote.buildDetails.state || "") === root.dangerColor
                                ? root.tr("View error cause", "Fehlerursache ansehen") : root.tr("Open build log", "Buildlog öffnen")
                        enabled: !remote.busy
                        onClicked: root.followResult(remote.buildLogIndex, "log", remote.revision)
                    }
                    Secondary {
                        visible: remote.isBuildDetails && remote.loaded && !remote.busy && remote.buildLogIndex < 0
                        text: root.tr("Launchpad has not provided a build log yet.", "Launchpad stellt noch keinen Buildlog bereit.")
                    }
                    ActionButton {
                        objectName: "buildTechnicalToggle"
                        visible: remote.isBuildDetails && remote.loaded
                        text: root.showBuildTechnical ? root.tr("Hide technical details", "Technische Details ausblenden") : root.tr("Technical details", "Technische Details")
                        onClicked: root.showBuildTechnical = !root.showBuildTechnical
                    }
                    ActionButton {
                        visible: remote.canCreateRepository && (!remote.isPackageList || root.showRepositoryTools)
                        enabled: !remote.busy && !remote.commandBusy
                        text: root.actionTitle("create_repo")
                        onClicked: {
                            commandDialog.rowIndex = -1
                            commandDialog.revision = remote.revision
                            commandDialog.action = "create_repo"
                            commandDialog.targetText = remote.commandTarget(-1, "create_repo", remote.revision)
                            commandDialog.initialDescription = ""
                            commandDialog.open()
                        }
                    }
                    ActionButton {
                        objectName: "createPullRequest"
                        visible: remote.canCreatePull
                        enabled: !remote.busy && !remote.commandBusy
                        text: root.actionTitle("pull_create")
                        onClicked: {
                            commandDialog.rowIndex = -1
                            commandDialog.revision = remote.revision
                            commandDialog.action = "pull_create"
                            commandDialog.targetText = remote.commandTarget(-1, "pull_create", remote.revision)
                            commandDialog.initialDescription = ""
                            commandDialog.open()
                        }
                    }
                    ActionButton {
                        objectName: "createIssue"
                        visible: remote.canCreateIssue
                        enabled: !remote.busy && !remote.commandBusy
                        text: root.actionTitle("issue_create")
                        onClicked: {
                            commandDialog.rowIndex = -1
                            commandDialog.revision = remote.revision
                            commandDialog.action = "issue_create"
                            commandDialog.targetText = remote.commandTarget(-1, "issue_create", remote.revision)
                            commandDialog.initialDescription = ""
                            commandDialog.open()
                        }
                    }
                    ActionButton {
                        objectName: "createLaunchpadBug"
                        visible: remote.canCreateLaunchpadBug
                        enabled: !remote.busy && !remote.commandBusy
                        text: root.actionTitle("lp_bug_create")
                        onClicked: {
                            commandDialog.rowIndex = -1
                            commandDialog.revision = remote.revision
                            commandDialog.action = "lp_bug_create"
                            commandDialog.targetText = remote.commandTarget(-1, "lp_bug_create", remote.revision)
                            commandDialog.initialDescription = ""
                            commandDialog.open()
                        }
                    }
                    ActionButton {
                        objectName: "createIssueCatalog"
                        visible: remote.canCreateCatalog
                        enabled: !remote.busy && !remote.commandBusy
                        text: remote.catalogCreateLabel === "label" ? root.tr("Create label", "Label erstellen") : root.tr("Create milestone", "Meilenstein erstellen")
                        onClicked: {
                            commandDialog.rowIndex = -1
                            commandDialog.revision = remote.revision
                            commandDialog.action = "catalog_create"
                            commandDialog.targetText = remote.commandTarget(-1, "catalog_create", remote.revision)
                            commandDialog.initialDescription = ""
                            commandDialog.open()
                        }
                    }
                    ActionButton {
                        objectName: "activityLoadedBuilds"
                        visible: remote.archiveChoices.length > 0
                        enabled: !remote.busy && !remote.commandBusy
                        text: root.tr("Current builds in loaded PPAs", "Aktuelle Builds der geladenen PPAs")
                        onClicked: {
                            if (remote.openLoadedBuildActivity(remote.revision)) {
                                root.remoteSearch = ""
                                Qt.callLater(root.resetScroll)
                            }
                        }
                    }
                    ActionButton {
                        visible: remote.archiveChoices.length > 1
                        enabled: !remote.busy && !remote.commandBusy
                        text: root.tr("Multi-PPA history dashboard", "PPA-übergreifende Bauhistorie")
                        onClicked: archiveSelection.open()
                    }
                    ActionButton {
                        visible: remote.canCopyBatch
                        enabled: !remote.busy && !remote.commandBusy
                        text: root.actionTitle("copy_batch")
                        onClicked: {
                            if (remote.openBatch()) {
                                root.remoteSearch = ""
                                Qt.callLater(root.resetScroll)
                            }
                        }
                    }
                    Panel {
                        visible: remote.filterStates.length > 0
                        contentItem: ColumnLayout {
                            spacing: 6
                            Secondary {
                                text: (remote.currentActivity ? root.tr("Build status", "Baustatus") : root.tr("Server filter", "Serverfilter")) + ": " +
                                      (remote.multiDashboard ? "" : (remote.filterName || root.tr("All packages", "Alle Pakete")) + " · ") +
                                      (remote.filterState ? remote.displayState("Status", remote.filterState, root.german) : root.tr("All states", "Alle Zustände"))
                                textFormat: Text.PlainText
                            }
                            ActionButton {
                                objectName: "openServerFilter"
                                enabled: !remote.busy && !remote.commandBusy
                                text: root.tr("Edit filter", "Filter bearbeiten")
                                onClicked: serverFilter.open()
                            }
                        }
                    }
                    ComboBox {
                        objectName: "packageStatusFilter"
                        visible: remote.isPackageList && root.showRepositoryTools
                        Layout.fillWidth: true
                        model: root.packageFilters
                        textRole: "label"
                        currentIndex: root.packageFilters.findIndex(item => item.key === root.packageFilter)
                        onActivated: root.packageFilter = root.packageFilters[currentIndex].key
                    }
                    ToolButton {
                        objectName: "repositoryToolsToggle"
                        visible: remote.isPackageList
                        text: root.showRepositoryTools ? root.tr("Hide project tools", "Projektwerkzeuge ausblenden") : root.tr("More project tools", "Weitere Projektwerkzeuge")
                        onClicked: root.showRepositoryTools = !root.showRepositoryTools
                    }
                    CheckBox {
                        objectName: "autoPackageCheck"
                        visible: remote.isPackageList && root.showRepositoryTools
                        Layout.fillWidth: true
                        text: root.tr("Check up to 3 packages on opening", "Beim Öffnen bis zu 3 Pakete prüfen")
                        checked: workspace.autoPackageCheck
                        onToggled: workspace.setAutoPackageCheck(checked)
                    }
                    ComboBox {
                        objectName: "packageSort"
                        visible: remote.isPackageList && root.showRepositoryTools
                        Layout.fillWidth: true
                        model: [root.tr("Default order", "Standard"), root.tr("Name A–Z", "Name A–Z"), root.tr("Name Z–A", "Name Z–A")]
                        currentIndex: root.packageSort
                        onActivated: root.packageSort = currentIndex
                    }

                    Label {
                        objectName: "remoteEmptyMessage"
                        visible: !remote.isLog && (!remote.isBuildDetails || root.showBuildTechnical) && remote.loaded && mainScroll.visibleRows.length === 0
                        text: remote.rows.length === 0
                              ? root.tr("No entries on this page.", "Keine Einträge auf dieser Seite.")
                              : remote.isPackageList && root.packageFilter === "failed" && !root.remoteSearch
                                ? root.tr("No known problems on this page. Unchecked packages may still have errors.", "Keine bekannten Probleme auf dieser Seite. Ungeprüfte Pakete können noch Fehler enthalten.")
                              : remote.isPackageList && root.packageFilter === "available" && !root.remoteSearch
                                ? root.tr("No known updates on this page. Check unchecked packages first.", "Keine bekannten Updates auf dieser Seite. Prüfe zuerst ungeprüfte Pakete.")
                              : root.tr("No matching entries. The current filter hides existing entries.", "Keine passenden Einträge. Der Filter blendet vorhandene Einträge aus.")
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                    }
                    ActionButton {
                        objectName: "clearPackageFilter"
                        visible: remote.isPackageList && remote.loaded && mainScroll.visibleRows.length === 0 && remote.rows.length > 0
                        text: root.tr("Show all packages", "Alle Pakete anzeigen")
                        onClicked: { root.packageFilter = "all"; root.remoteSearch = "" }
                    }
                    Secondary {
                        visible: remote.isArtifactList && remote.exportStatus !== ""
                        Layout.fillWidth: true
                        wrapMode: Text.WrapAnywhere
                        textFormat: Text.PlainText
                        text: {
                            switch (remote.exportStatus) {
                            case "running": return root.tr("Downloading artifact…", "Artefakt wird geladen…")
                            case "artifact-verified": return root.tr("GitHub SHA-256 verified", "GitHub-SHA-256 bestätigt") + " · " + remote.exportDetail
                            case "artifact-local": return root.tr("Local SHA-256 only; no GitHub digest", "Nur lokale SHA-256; kein GitHub-Digest") + " · " + remote.exportDetail
                            case "cancelled": return root.tr("Export cancelled", "Export abgebrochen")
                            case "document-error": return root.tr("Document write failed; check destination", "Dokument konnte nicht vollständig gespeichert werden; Zieldatei prüfen")
                            case "failed": return root.tr("Export failed", "Export fehlgeschlagen") + ": " + remote.displayError(remote.exportDetail, root.german)
                            default: return ""
                            }
                        }
                    }
                    Label {
                        visible: remote.isLog && remote.logTruncated
                        text: root.tr("Preview limited to 2 MiB. Save the complete log or copy its link.", "Vorschau auf 2 MiB begrenzt. Vollständigen Log speichern oder Link kopieren.")
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                    }
                    ColumnLayout {
                        visible: remote.isLog && remote.loaded
                        Layout.fillWidth: true
                        spacing: 6
                        property int shownRevision: remote.revision
                        property bool showRepairHints: false
                        property bool showLogDetails: false
                        readonly property string problemSummary: {
                            const revision = remote.revision
                            return remote.logProblemSummary(root.german)
                        }
                        readonly property bool technicalVisible: !problemSummary || showLogDetails
                        onShownRevisionChanged: {
                            showRepairHints = false
                            showLogDetails = false
                            logSearch.clear()
                            root.logFeedbackText = ""
                        }
                        function findNext() {
                            const needle = logSearch.text
                            if (!needle.length) return
                            const haystack = logEditor.text
                            let at = haystack.indexOf(needle, logEditor.selectionEnd)
                            if (at < 0) at = haystack.indexOf(needle)
                            if (at < 0) {
                                root.logFeedbackText = root.tr("No match in preview", "Kein Treffer in der Vorschau")
                                return
                            }
                            logEditor.forceActiveFocus()
                            logEditor.select(at, at + needle.length)
                            root.logFeedbackText = root.tr("Match found", "Treffer gefunden")
                            Qt.callLater(function() {
                                const target = logEditor.mapToItem(mainScroll, 0, logEditor.cursorRectangle.y)
                                mainScroll.contentY += target.y - 20
                                mainScroll.returnToBounds()
                            })
                        }
                        id: logTools
                        Label {
                            objectName: "uploadProblemSummary"
                            visible: !!logTools.problemSummary
                            Layout.fillWidth: true
                            textFormat: Text.PlainText
                            wrapMode: Text.WrapAnywhere
                            text: logTools.problemSummary
                        }
                        ActionButton {
                            objectName: "checkRecipeVersion"
                            visible: !!logTools.problemSummary && remote.logCanOpenRecipe
                            primaryAction: true
                            text: root.tr("Check recipe version", "Rezeptversion prüfen")
                            enabled: !remote.busy && !remote.commandBusy
                            onClicked: if (remote.openLogRecipe(remote.revision)) {
                                root.remoteSearch = ""
                                Qt.callLater(root.resetScroll)
                            }
                        }
                        ToolButton {
                            objectName: "uploadLogDetailsToggle"
                            visible: !!logTools.problemSummary
                            text: logTools.showLogDetails ? root.tr("Hide technical details", "Technische Details ausblenden")
                                  : root.tr("Show technical details / original log", "Technische Details / Originalprotokoll")
                            onClicked: logTools.showLogDetails = !logTools.showLogDetails
                        }
                        Label {
                            objectName: "buildLogDiagnosis"
                            visible: logTools.technicalVisible && remote.logMissingInstallCount > 0
                            Layout.fillWidth: true
                            font.bold: true
                            textFormat: Text.PlainText
                            wrapMode: Text.Wrap
                            text: root.tr("Packaging error: missing source files", "Packaging-Fehler: fehlende Quelldateien") + " (" + remote.logMissingInstallCount + ")"
                        }
                        Label {
                            visible: logTools.technicalVisible && remote.logMissingInstallCount > 0
                            Layout.fillWidth: true
                            textFormat: Text.PlainText
                            wrapMode: Text.WrapAnywhere
                            text: remote.logMissingInstallFiles
                        }
                        Label {
                            visible: logTools.technicalVisible && remote.logFindingCount > 0
                            Layout.fillWidth: true
                            font.bold: true
                            text: root.tr("Other detected error messages", "Weitere erkannte Fehlermeldungen")
                            wrapMode: Text.Wrap
                        }
                        Label {
                            objectName: "buildLogFindings"
                            visible: logTools.technicalVisible && remote.logFindingCount > 0
                            Layout.fillWidth: true
                            textFormat: Text.PlainText
                            wrapMode: Text.WrapAnywhere
                            text: {
                                // Revision is the notification dependency for the localized slot.
                                const revision = remote.revision
                                const count = remote.logFindingCount
                                return count > 0 ? remote.logFindingsText(root.german) : ""
                            }
                        }
                        ActionButton {
                            objectName: "buildLogRepairToggle"
                            visible: logTools.technicalVisible && remote.logHasRepairHints
                            text: logTools.showRepairHints
                                  ? root.tr("Hide repair hints", "Reparaturhinweise ausblenden")
                                  : root.tr("Show repair hints", "Reparaturhinweise anzeigen")
                            onClicked: logTools.showRepairHints = !logTools.showRepairHints
                        }
                        Label {
                            objectName: "buildLogRepairHints"
                            visible: logTools.technicalVisible && remote.logHasRepairHints && logTools.showRepairHints
                            Layout.fillWidth: true
                            textFormat: Text.PlainText
                            wrapMode: Text.WrapAnywhere
                            text: {
                                const revision = remote.revision
                                return remote.logHasRepairHints ? remote.logRepairHintsText(root.german) : ""
                            }
                        }
                        ActionButton {
                            objectName: "buildLogJumpToEvidence"
                            visible: logTools.technicalVisible && remote.logEvidenceNeedle !== ""
                            enabled: !remote.busy
                            text: root.tr("Jump to detected evidence", "Zur erkannten Belegstelle")
                            onClicked: {
                                logSearch.text = remote.logEvidenceNeedle
                                logEditor.select(0, 0)
                                logTools.findNext()
                            }
                        }
                        ActionButton {
                            objectName: "buildLogPackagingAnalysis"
                            visible: remote.logCanAnalyze
                            enabled: !remote.busy && !remote.commandBusy
                            primaryAction: !remote.logCanOpenRecipe
                            text: root.tr("Inspect source and packaging", "Quellstand und Paketierung prüfen")
                            onClicked: if (remote.openLogAnalysis(remote.revision)) {
                                root.remoteSearch = ""
                                Qt.callLater(root.resetScroll)
                            }
                        }
                        Secondary {
                            objectName: "buildLogOptionalAI"
                            visible: remote.logCanAnalyze
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            text: root.tr("AI failure analysis · AI required · currently available on desktop only",
                                          "KI-Fehleranalyse · KI erforderlich · derzeit nur am Desktop verfügbar")
                        }
                        ActionButton {
                            objectName: "openOriginalBuildLog"
                            visible: logTools.technicalVisible && remote.publicLogUrl !== ""
                            enabled: !remote.busy
                            text: root.tr("Open original build log", "Original-Buildlog öffnen")
                            onClicked: Qt.openUrlExternally(remote.publicLogUrl)
                        }
                        ActionButton {
                            objectName: "copyBuildLog"
                            visible: logTools.technicalVisible
                            text: remote.logTruncated ? root.tr("Copy log preview", "Log-Vorschau kopieren") : root.tr("Copy log", "Buildlog kopieren")
                            primaryAction: true
                            enabled: !remote.busy && remote.logText !== ""
                            onClicked: {
                                root.logFeedbackText = remote.copyLog(remote.revision, false)
                                    ? root.tr("Copied to clipboard", "In Zwischenablage kopiert")
                                    : root.tr("Copy unavailable", "Kopieren nicht möglich")
                            }
                        }
                        ActionButton {
                            objectName: "copyBuildLogLink"
                            visible: logTools.technicalVisible && remote.publicLogUrl !== ""
                            enabled: !remote.busy
                            text: root.tr("Copy log link", "Log-Link kopieren")
                            onClicked: if (remote.copyLog(remote.revision, true))
                                root.logFeedbackText = root.tr("Copied to clipboard", "In Zwischenablage kopiert")
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            visible: logTools.technicalVisible
                            TextField {
                                id: logSearch
                                Layout.fillWidth: true
                                placeholderText: root.tr("Find in preview (case-sensitive)", "Vorschau durchsuchen (exakt)")
                                onAccepted: logTools.findNext()
                            }
                            ActionButton {
                                Layout.fillWidth: false
                                text: root.tr("Next", "Weiter")
                                enabled: logSearch.text.length > 0
                                onClicked: logTools.findNext()
                            }
                        }
                        ActionButton {
                            objectName: "exportFullLog"
                            visible: logTools.technicalVisible
                            text: root.tr("Save complete log", "Vollständigen Log speichern")
                            enabled: !remote.busy && !remote.exportBusy
                            onClicked: {
                                logSaveDialog.revision = remote.revision
                                logSaveDialog.open()
                            }
                        }
                        Secondary {
                            visible: remote.exportStatus !== ""
                            text: {
                                switch (remote.exportStatus) {
                                case "running": return root.tr("Downloading complete log…", "Vollständiger Log wird geladen…")
                                case "success": return root.tr("Saved", "Gespeichert") + " · " + remote.exportDetail + " B"
                                case "cancelled": return root.tr("Export cancelled", "Export abgebrochen")
                                case "document-error": return root.tr("Could not save complete document. Check the selected file.",
                                    "Dokument konnte nicht vollständig gespeichert werden. Zieldatei prüfen.")
                                case "failed": return root.tr("Export failed", "Export fehlgeschlagen") + ": " + remote.displayError(remote.exportDetail, root.german)
                                default: return ""
                                }
                            }
                            textFormat: Text.PlainText
                        }
                        Secondary { objectName: "logCopyFeedback"; text: root.logFeedbackText; visible: text !== ""; color: root.accent }
                        TextArea {
                            id: logEditor
                            objectName: "rawBuildLog"
                            visible: logTools.technicalVisible
                            Layout.fillWidth: true
                            readOnly: true
                            selectByMouse: true
                            textFormat: TextEdit.PlainText
                            font.family: "monospace"
                            wrapMode: TextEdit.WrapAnywhere
                            text: remote.logText
                        }
                    }
                }
            }
            delegate: Panel {
                id: resultCard
                objectName: "resultCard_" + rowData.index
                required property int index
                readonly property var rowData: mainScroll.visibleRows[index] || mainScroll.emptyRow
                readonly property string rowIdentity: remote.viewEpoch + ":" + (rowData.setupJob && rowData.setupJob.jobId ? "setup:" + rowData.setupJob.jobId : rowData.packageKey ? "package:" + rowData.packageKey : rowData.revision + ":" + rowData.index)
                readonly property bool packageDetails: !!root.expandedDetailRows[rowIdentity]
                readonly property bool repositoryOverview: remote.repositoryTargetName !== ""
                readonly property bool ppaListRow: remote.providerListKind === "archives"
                readonly property bool projectListRow: remote.providerListKind === "owned_projects"
                readonly property var resourcePrimaryActions: ppaListRow ? ["dashboard", "packages"] : ["repositories", "lp_bugs"]
                readonly property var repositoryExtraActions: ["pulls_closed", "issues_closed", "repo_labels", "repo_milestones"]
                readonly property var repositoryPackagingActions: ["package_refresh", "repository_recipes"]
                property bool packageListRow: rowData.packageState !== ""
                readonly property var sources: rowData.packageSourceStates || []
                readonly property var statusCard: rowData.packageStatusCard || ({})
                readonly property bool packageStatusRow: !!statusCard.state
                readonly property var setup: rowData.setupJob || ({})
                readonly property bool setupJobRow: !!setup.jobId
                readonly property bool buildHistoryRow: !!rowData.buildKind
                readonly property string historyState: {
                    const field = rowData.fields.find(f => f.label === "Build-Status")
                    return field ? field.value : ""
                }
                width: Math.max(0, mainScroll.width - 32)
                x: 16
                padding: packageListRow || repositoryOverview || ppaListRow || projectListRow ? 8 : 14
                height: implicitHeight
                contentItem: ColumnLayout {
                    spacing: 3
                    RowLayout {
                        Layout.fillWidth: true
                        OverviewGlyph { visible: resultCard.packageListRow; kind: resultCard.rowData.teamPackage && !resultCard.rowData.packageSourceName ? "package" : "git"; Layout.preferredWidth: 20; Layout.preferredHeight: 20 }
                        Label {
                            objectName: "packageSourceTitle_" + resultCard.rowData.index
                            Layout.fillWidth: true
                            visible: !resultCard.repositoryOverview
                            text: resultCard.setupJobRow ? resultCard.setup.github.split("/").pop() : resultCard.rowData.headingIsLabel ? remote.displayLabel(resultCard.rowData.heading, root.german)
                                : resultCard.packageListRow && resultCard.rowData.teamPackage ? (resultCard.rowData.packageSourceName ? resultCard.rowData.packageSourceName.split("/").pop() : resultCard.rowData.heading)
                                : resultCard.packageListRow ? resultCard.rowData.heading.split("/").pop()
                                : resultCard.buildHistoryRow && resultCard.rowData.buildKind === "recipe" && /\/\+git\/[^ ]+ recipe build in ubuntu /i.test(resultCard.rowData.heading)
                                    ? resultCard.rowData.heading.split("/+git/").pop().split(" recipe build in ubuntu ")[0]
                                    : resultCard.rowData.heading
                            color: root.ink
                            font.pixelSize: 14
                            textFormat: Text.PlainText
                            font.weight: Font.DemiBold
                            wrapMode: Text.WrapAnywhere
                        }
                        Rectangle {
                            visible: resultCard.packageListRow
                            Layout.preferredWidth: 8
                            Layout.preferredHeight: 8
                            radius: 4
                            color: root.statusColor(resultCard.rowData.packageState)
                        }
                    }
                    ActionButton {
                        objectName: "openRepository_" + resultCard.rowData.index
                        visible: resultCard.rowData.actions.includes("repository_workspace")
                        text: root.actionTitle("repository_workspace") + " ›"
                        primaryAction: true
                        enabled: !remote.busy && !remote.commandBusy
                        onClicked: root.followResult(resultCard.rowData.index, "repository_workspace", resultCard.rowData.revision)
                    }
                    ColumnLayout {
                        objectName: "setupProgress_" + resultCard.rowData.index
                        visible: resultCard.setupJobRow
                        Layout.fillWidth: true
                        spacing: 9
                        Secondary {
                            text: resultCard.setupJobRow ? resultCard.setup.archive + " · " + resultCard.setup.branch : ""
                            textFormat: Text.PlainText
                        }
                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: setupStatus.implicitHeight + 20
                            radius: 9
                            color: Qt.rgba(setupStatus.color.r, setupStatus.color.g, setupStatus.color.b, 0.12)
                            border.color: setupStatus.color
                            Label {
                                id: setupStatus
                                anchors.fill: parent
                                anchors.margins: 10
                                objectName: "setupState_" + resultCard.rowData.index
                                text: resultCard.setup.repairJob && resultCard.setup.state === "complete"
                                      ? root.tr("Published", "Veröffentlicht")
                                      : resultCard.setup.syncCommit ? root.tr("Commit confirmed", "Commit bestätigt")
                                      : resultCard.setup.syncRecipe && resultCard.setup.state === "complete"
                                      ? root.tr("Build requested", "Build beauftragt")
                                      : root.setupStateText(resultCard.setup.state || "")
                                color: root.setupStateColor(resultCard.setup.state || "")
                                font.pixelSize: 16
                                font.weight: Font.DemiBold
                                wrapMode: Text.Wrap
                                textFormat: Text.PlainText
                            }
                        }
                        ProgressBar {
                            objectName: "setupProgressBar_" + resultCard.rowData.index
                            Layout.fillWidth: true
                            from: 0
                            to: Math.max(1, resultCard.setup.total || 0)
                            value: resultCard.setup.done || 0
                        }
                        Secondary {
                            text: (resultCard.setup.done || 0) + " / " + (resultCard.setup.total || 0) +
                                  root.tr(" steps confirmed / requested", " Schritte bestätigt / beauftragt")
                        }
                        Repeater {
                            model: resultCard.setup.steps || []
                            delegate: RowLayout {
                                required property var modelData
                                Layout.fillWidth: true
                                spacing: 9
                                Rectangle {
                                    Layout.preferredWidth: 24
                                    Layout.preferredHeight: 24
                                    radius: 12
                                    color: Qt.rgba(stepIcon.strokeColor.r, stepIcon.strokeColor.g, stepIcon.strokeColor.b, 0.15)
                                    border.color: stepIcon.strokeColor
                                    OverviewGlyph {
                                        id: stepIcon
                                        anchors.centerIn: parent
                                        width: 18; height: 18
                                        strokeColor: root.setupStateColor(modelData.state)
                                        kind: ["confirmed", "accepted", "observed"].includes(modelData.state) ? "check" : modelData.state === "unconfirmed" ? "alert" : "clock"
                                    }
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 1
                                    Label {
                                        Layout.fillWidth: true
                                        text: root.setupStepText(modelData.key)
                                        color: root.ink
                                        font.weight: Font.DemiBold
                                        wrapMode: Text.Wrap
                                    }
                                    Secondary {
                                        text: root.setupStateText(modelData.state) + (modelData.detail ? " · " + modelData.detail : "")
                                        color: root.setupStateColor(modelData.state)
                                    }
                                    Secondary {
                                        visible: resultCard.packageDetails && !!modelData.link
                                        text: modelData.link
                                        textFormat: Text.PlainText
                                        wrapMode: Text.WrapAnywhere
                                        font.pixelSize: 11
                                    }
                                }
                            }
                        }
                        Secondary {
                            text: resultCard.setup.message || ""
                            textFormat: Text.PlainText
                            wrapMode: Text.Wrap
                        }
                        Secondary {
                            visible: resultCard.setup.state === "waiting" || resultCard.setup.state === "unconfirmed"
                            color: root.warningColor
                            text: root.tr("The app checks again automatically while active. Uncertain requests are not sent twice.", "Die aktive App prüft automatisch erneut. Unbestätigte Aufträge werden nicht doppelt gesendet.")
                        }
                        ToolButton {
                            text: resultCard.packageDetails ? root.tr("Hide technical details", "Technische Details ausblenden") : root.tr("Technical details", "Technische Details")
                            onClicked: root.toggleRowDetails(resultCard.rowIdentity)
                        }
                        Secondary {
                            visible: resultCard.packageDetails
                            text: resultCard.setup.archiveLink || ""
                            textFormat: Text.PlainText
                            wrapMode: Text.WrapAnywhere
                        }
                    }
                    Secondary {
                        objectName: "packageRecipeName_" + resultCard.rowData.index
                        visible: resultCard.packageListRow && resultCard.rowData.teamPackage &&
                                 (resultCard.packageDetails || !resultCard.rowData.packageSourceName)
                        text: resultCard.rowData.packageSourceName
                              ? root.tr("Recipe: ", "Rezept: ") + resultCard.rowData.heading
                              : root.tr("Recipe · GitHub source not verified", "Rezept · GitHub-Quelle nicht bestätigt")
                        font.pixelSize: 11
                        textFormat: Text.PlainText
                        wrapMode: Text.WrapAnywhere
                    }
                    Secondary {
                        objectName: "packageUpdateStatus_" + resultCard.rowData.index
                        visible: resultCard.packageListRow
                        readonly property bool inCheck: ["checking", "queued"].includes(resultCard.rowData.packageState)
                        readonly property string observedState: inCheck ? (resultCard.rowData.packageLastState || "") : resultCard.rowData.packageState
                        text: inCheck && !observedState ? root.tr("Not checked yet", "Noch nicht geprüft") :
                              ((inCheck || (resultCard.rowData.packageCached && resultCard.rowData.packageNeedsCheck)) ? root.tr("Last known: ", "Letzter Stand: ") : "") +
                              root.statusText(observedState)
                        color: root.statusColor(observedState)
                        font.weight: Font.DemiBold
                    }
                     Secondary {
                        objectName: "compactTargetSummary_" + resultCard.rowData.index
                        visible: resultCard.packageListRow && !resultCard.packageDetails &&
                                 (resultCard.sources.length > 1 || (resultCard.sources.length === 0 && !!resultCard.rowData.packageDailyPpa))
                        text: "PPA: " + root.compactTargetSummary(resultCard.sources, resultCard.rowData.packageDailyPpa)
                        font.pixelSize: 12
                        elide: Text.ElideRight
                        wrapMode: Text.NoWrap
                        textFormat: Text.PlainText
                    }
                    Secondary {
                        objectName: "compactSingleVersion_" + resultCard.rowData.index
                        visible: false // full package version remains in technical details
                        text: resultCard.sources.length === 1 && resultCard.sources[0].version ? resultCard.sources[0].version : ""
                        font.pixelSize: 11
                        elide: Text.ElideRight
                        wrapMode: Text.NoWrap
                        textFormat: Text.PlainText
                    }
                    Secondary {
                        objectName: "compactPackageLifecycle_" + resultCard.rowData.index
                        visible: false // detailed lifecycle is available under Details
                        text: Array.from(new Set(resultCard.sources.map(source => root.packageLifecycle(source)).filter(value => !!value))).join(" / ")
                        font.pixelSize: 12
                        maximumLineCount: 2
                        elide: Text.ElideRight
                        textFormat: Text.PlainText
                    }
                    ColumnLayout {
                        visible: resultCard.packageListRow && !!resultCard.rowData.packageUploadRejected &&
                                 !resultCard.sources.some(s => s.uploadRejected)
                        Layout.fillWidth: true
                        Label {
                            Layout.fillWidth: true
                            color: root.dangerColor
                            wrapMode: Text.Wrap
                            text: root.tr("Last known problem: source package rejected. Check again for the exact target and cause.",
                                          "Letztes bekanntes Problem: Quellpaket abgelehnt. Erneut prüfen, um Ziel und Ursache zu sehen.")
                        }
                        ActionButton {
                            text: root.tr("Check problem", "Problem prüfen")
                            enabled: !remote.busy && !remote.commandBusy && resultCard.rowData.packageCanCompare
                            onClicked: remote.comparePackage(resultCard.rowData.index, resultCard.rowData.revision, "")
                        }
                    }
                    Repeater {
                        model: resultCard.packageListRow && !resultCard.packageDetails ? resultCard.sources.filter(s => s.uploadRejected) : []
                        delegate: ColumnLayout {
                            required property var modelData
                            Layout.fillWidth: true
                            Label {
                                Layout.fillWidth: true
                                color: root.dangerColor
                                font.weight: Font.DemiBold
                                wrapMode: Text.Wrap
                                text: "Ubuntu " + modelData.series + " · " + modelData.archive + "\n" + root.tr("Last source package rejected by PPA", "Letztes Quellpaket vom PPA abgelehnt")
                            }
                            ActionButton {
                                readonly property var attempt: (modelData.builds || []).find(b => b.kind === "recipe" && b.state === "Failed to upload")
                                visible: !!attempt
                                text: root.tr("Understand / resolve problem", "Problem verstehen / lösen")
                                primaryAction: true
                                enabled: (!remote.busy || resultCard.rowData.packageReadyDuringBatch) && !remote.commandBusy
                                onClicked: if (attempt && remote.openPackageFailure(resultCard.rowData.index, resultCard.rowData.revision, attempt.kind, attempt.link)) {
                                    root.remoteSearch = ""
                                    Qt.callLater(root.resetScroll)
                                }
                            }
                        }
                    }
                    Secondary {
                        visible: resultCard.packageListRow && !resultCard.packageDetails && resultCard.sources.length === 1
                        text: resultCard.sources.length === 1 ? "Ubuntu " + resultCard.sources[0].series + " · " + resultCard.sources[0].archive : ""
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                    }
                    Label {
                        objectName: "packageNextStep_" + resultCard.rowData.index
                        Layout.fillWidth: true
                        visible: resultCard.packageListRow && text !== ""
                        color: root.ink
                        wrapMode: Text.Wrap
                        textFormat: Text.PlainText
                        text: {
                            if (resultCard.rowData.packageError)
                                return root.tr("The package check failed. Check again; the last known status may be outdated.",
                                               "Die Paketprüfung ist fehlgeschlagen. Erneut prüfen; der letzte bekannte Stand kann veraltet sein.")
                            if (resultCard.rowData.packageCached && resultCard.rowData.packageNeedsCheck)
                                return root.tr("Check again before updating.", "Vor dem Aktualisieren erneut prüfen.")
                            const groups = new Map()
                            for (const source of resultCard.sources) {
                                const message = root.german ? source.nextStepDe : source.nextStepEn
                                if (!message) continue
                                const target = "Ubuntu " + source.series + " · " + source.archive
                                const targets = groups.get(message) || []
                                if (!targets.includes(target)) targets.push(target)
                                groups.set(message, targets)
                            }
                            if (!groups.size && resultCard.rowData.packageDiagnostic)
                                return root.tr("Package status could not be confirmed. Check again or open details.",
                                               "Paketstand nicht bestätigt. Erneut prüfen oder Details öffnen.")
                            return Array.from(groups.entries()).map(entry => (groups.size > 1 ? entry[1].join(", ") + ": " : "") + entry[0]).join("\n\n")
                        }
                    }
                    RowLayout {
                        visible: resultCard.rowData.packageState !== ""
                        Layout.fillWidth: true
                        Secondary {
                            objectName: "packageReadPhase_" + resultCard.rowData.index
                            visible: ["checking", "queued"].includes(resultCard.rowData.packageState)
                            Layout.fillWidth: true
                            text: resultCard.rowData.packageState === "queued" ? root.tr("Waiting for package check", "Wartet auf Paketprüfung") :
                                  (remote.readActivity === resultCard.rowData.packageKey && remote.readPhase ? remote.readPhase : root.tr("Checking package…", "Paket wird geprüft …"))
                            color: root.accent
                            font.pixelSize: 12
                            wrapMode: Text.Wrap
                            textFormat: Text.PlainText
                        }
                        ActionButton {
                            objectName: "inlinePackage_" + resultCard.rowData.index
                            visible: !["checking", "queued"].includes(resultCard.rowData.packageState)
                            Layout.fillWidth: true
                            Layout.minimumHeight: Math.max(44, implicitHeight)
                            Layout.preferredHeight: Math.max(44, implicitHeight)
                            padding: 6
                            primaryAction: false
                            updateAvailable: resultCard.rowData.packageState === "available" && !resultCard.rowData.packageCached
                            text: {
                                if (resultCard.rowData.packageUpdating) return root.tr("Submitting…", "Wird beauftragt …")
                                if (resultCard.rowData.packageState === "checking") return root.tr("Checking…", "Wird geprüft …")
                                if (resultCard.rowData.packageState === "queued") return root.tr("Waiting", "Wartet")
                                if (resultCard.rowData.packageCached) return root.tr("Check again", "Erneut prüfen")
                                if (resultCard.rowData.packageCanSetup) return resultCard.rowData.packageCanAutoSetup
                                    ? root.tr("Set up / resume package", "Paket einrichten / fortsetzen")
                                    : root.tr("Set up package", "Paket einrichten")
                                switch (resultCard.rowData.packageState) {
                                case "available": return resultCard.rowData.packageCanUpdate
                                    ? root.tr("Update", "Aktualisieren")
                                    : root.tr("Select updates", "Updates wählen")
                                case "building": return root.tr("Build details", "Builddetails")
                                case "package_current": return root.tr("Package details", "Paketdetails")
                                case "import_current": return root.tr("Check package", "Paketstand prüfen")
                                case "import_waiting": return root.tr("Check requested import", "Import erneut prüfen")
                                case "failed": return root.tr("View problem", "Problem ansehen")
                                case "choose": return root.tr("Check recipe / target", "Rezept / Ziel prüfen")
                                case "unmapped": return root.tr("Check package", "Paketstand prüfen")
                                case "unknown": return resultCard.rowData.packageHasTargets ? root.tr("Package details", "Paketdetails") : root.tr("Retry check", "Erneut prüfen")
                                default: return root.tr("Check package", "Paketstand prüfen")
                                }
                            }
                            enabled: !remote.commandBusy && resultCard.rowData.packageCanCompare &&
                                     (!remote.busy || (resultCard.rowData.packageReadyDuringBatch &&
                                      (resultCard.rowData.packageCanSetup ||
                                       (resultCard.rowData.packageHasTargets &&
                                        ["choose", "available", "unknown", "package_current", "failed", "building"].includes(resultCard.rowData.packageState)))))
                            onClicked: {
                                const row = resultCard.rowData
                                if (row.packageState === "failed" && (!remote.busy || row.packageReadyDuringBatch) && row.packageSingleProblem.link) {
                                    root.openObservedPackageFailure(row.index, row.revision, row.packageSingleProblem.kind, row.packageSingleProblem.link)
                                } else if (row.packageState === "available" && row.packageCanUpdate) {
                                    const target = remote.commandTarget(row.index, "package_refresh", row.revision)
                                    if (target !== "") {
                                        commandDialog.rowIndex = row.index
                                        commandDialog.revision = row.revision
                                        commandDialog.action = "package_refresh"
                                        commandDialog.targetText = target
                                        commandDialog.initialDescription = ""
                                        commandDialog.open()
                                    }
                                } else if (row.packageHasTargets && (row.packageState === "choose" || row.packageState === "available" || row.packageState === "unknown" || row.packageState === "package_current" || row.packageState === "failed" || row.packageState === "building")) {
                                    root.openPackageDestination(row.index, row.revision, false)
                                } else if (row.packageCanSetup) {
                                    if (row.packageCanAutoSetup) root.openAutomaticPackage(row.index, row.revision)
                                    else root.openPackageDestination(row.index, row.revision, true)
                                } else {
                                    remote.comparePackage(row.index, row.revision, "")
                                }
                            }
                        }
                        ActionButton {
                            id: packageRecheckButton
                            visible: !resultCard.rowData.packageCached && resultCard.rowData.packageHasTargets &&
                                     resultCard.rowData.packageState !== "checking" && resultCard.rowData.packageState !== "queued"
                            Layout.preferredWidth: 44
                            Layout.maximumWidth: 50
                            Layout.minimumHeight: 44
                            padding: 4
                            objectName: "packageRecheck_" + resultCard.rowData.index
                            text: root.tr("Recheck", "Erneut prüfen")
                            Accessible.name: text
                            contentItem: Item {
                                implicitWidth: 24
                                implicitHeight: 24
                                OverviewGlyph {
                                    objectName: "packageRecheckGlyph_" + resultCard.rowData.index
                                    kind: "refresh"
                                    anchors.centerIn: parent
                                    width: 24; height: 24
                                    strokeColor: packageRecheckButton.enabled ? root.ink : root.muted
                                }
                            }
                            enabled: !remote.busy && !remote.commandBusy && resultCard.rowData.packageCanCompare
                            onClicked: remote.comparePackage(resultCard.rowData.index, resultCard.rowData.revision, "")
                        }
                        ToolButton {
                            objectName: "packageDetails_" + resultCard.rowData.index
                            Layout.preferredWidth: Math.max(64, implicitWidth)
                            text: resultCard.packageDetails ? root.tr("Less", "Weniger") : root.tr("Details", "Details")
                            Accessible.description: resultCard.packageDetails ? root.tr("Hide technical details", "Technische Details ausblenden") : root.tr("Show all package targets and technical details", "Alle Paketziele und technischen Details anzeigen")
                            onClicked: root.toggleRowDetails(resultCard.rowIdentity)
                        }
                    }
                    Repeater {
                        model: resultCard.packageListRow && resultCard.packageDetails ? resultCard.sources : []
                        delegate: ColumnLayout {
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: 2
                            Secondary {
                                objectName: "packageTargetState_" + resultCard.rowData.index
                                font.pixelSize: 12
                                text: "PPA: " + modelData.archive + " · " + modelData.series + (resultCard.packageDetails ? " · " + (modelData.state === "package_current" ? "✓ " : modelData.state === "failed" ? "✗ " : modelData.state === "available" ? "↑ " : "") + root.statusText(modelData.state) : "")
                                color: resultCard.packageDetails ? root.statusColor(modelData.state) : root.muted
                                font.weight: resultCard.packageDetails ? Font.DemiBold : Font.Normal
                                wrapMode: Text.Wrap
                            }
                            Secondary {
                                objectName: "packageLifecycle_" + resultCard.rowData.index
                                visible: text !== ""
                                text: root.packageLifecycle(modelData)
                                textFormat: Text.PlainText
                            }
                            Secondary {
                                visible: resultCard.packageDetails || resultCard.sources.length === 1
                                text: modelData.architectureObserved
                                    ? root.tr("Observed architecture builds", "Beobachtete Architektur-Builds")
                                    : root.tr("Architecture coverage unverified", "Architekturabdeckung unbestätigt")
                            }
                            Repeater {
                                model: modelData.builds || []
                                delegate: ActionButton {
                                    required property var modelData
                                    objectName: "packageObservedBuild_" + resultCard.rowData.index
                                    text: (modelData.kind === "binary" ? root.tr("Binary build", "Binär-Build") + (modelData.architecture ? " · " + modelData.architecture : "") : root.tr("Source build", "Quellpaket-Build")) + " · " + remote.displayState("State", modelData.state, root.german) + root.tr(" · Details", " · Details")
                                    enabled: (!remote.busy || resultCard.rowData.packageReadyDuringBatch) && !remote.commandBusy
                                    onClicked: root.openObservedPackageBuild(resultCard.rowData.index, resultCard.rowData.revision, modelData.kind, modelData.link)
                                }
                            }
                            Secondary {
                                objectName: "packageSourceRelation_" + resultCard.rowData.index
                                visible: resultCard.packageDetails || resultCard.sources.length === 1
                                color: modelData.relation === "equal" ? root.successColor : modelData.relation === "ahead" ? root.warningColor : root.muted
                                text: (modelData.relation === "equal" ? root.tr("✓ Import current", "✓ Import aktuell")
                                    : modelData.relation === "ahead" ? root.tr("GitHub newer than import", "GitHub neuer als Import")
                                    : modelData.relation === "different" ? root.tr("Import differs", "Import weicht ab")
                                    : root.tr("Import status unknown", "Importstand unbekannt")) + " · " + modelData.branch
                            }
                            Secondary {
                                objectName: "packageCommitDetails_" + resultCard.rowData.index
                                visible: resultCard.packageDetails
                                text: "GitHub " + (modelData.github || "—") + " / LP " + (modelData.imported || "—")
                                font.pixelSize: 11
                            }
                            Secondary {
                                visible: resultCard.packageDetails
                                text: root.tr("Built: ", "Gebaut: ") + (modelData.built || "—") + " · " + modelData.series +
                                    (modelData.version ? " · PPA " + modelData.version : "")
                                font.pixelSize: 11
                            }
                            Secondary {
                                visible: resultCard.packageDetails && !!modelData.note
                                text: modelData.note || ""
                                font.pixelSize: 11
                                textFormat: Text.PlainText
                                wrapMode: Text.Wrap
                            }
                        }
                    }
                    Secondary {
                        visible: resultCard.packageListRow && resultCard.rowData.packageCanSetup && resultCard.rowData.packageCanAutoSetup
                        text: root.tr("Existing setup jobs are reused. Otherwise select the PPA and Ubuntu versions; existing resources are checked before changes.",
                                      "Vorhandene Aufträge werden fortgesetzt. Sonst PPA und Ubuntu-Versionen wählen; vorhandene Ressourcen werden vor Änderungen geprüft.")
                        textFormat: Text.PlainText
                    }
                    ActionButton {
                        objectName: "automaticSetup_" + resultCard.rowData.index
                        Layout.fillWidth: true
                        visible: resultCard.packageDetails && !!resultCard.rowData.packageCanAutoSetup && !resultCard.rowData.packageCanSetup
                        text: resultCard.rowData.packageHasTargets ? root.tr("Set up additional target", "Weiteres Ziel einrichten")
                              : root.tr("Set up / resume package", "Paket einrichten / fortsetzen")
                        enabled: !remote.busy && !remote.commandBusy
                        onClicked: {
                            const index = resultCard.rowData.index
                            const revision = resultCard.rowData.revision
                            if (remote.openAutomaticSetup(index, revision)) {
                                root.remoteSearch = ""
                                Qt.callLater(root.resetScroll)
                            }
                        }
                    }
                    Secondary {
                        objectName: "packageCommandResult_" + resultCard.rowData.index
                        visible: resultCard.packageListRow && !!resultCard.rowData.packageCommandResult
                        text: resultCard.rowData.packageCommandResult || ""
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                    }
                    Secondary {
                        objectName: "packageReadError_" + resultCard.rowData.index
                        visible: resultCard.packageListRow && resultCard.packageDetails && !!resultCard.rowData.packageError
                        color: root.dangerColor
                        text: resultCard.rowData.packageError || ""
                        textFormat: Text.PlainText
                        wrapMode: Text.WrapAnywhere
                    }
                    Secondary {
                        objectName: "packageDiagnostic_" + resultCard.rowData.index
                        visible: resultCard.packageListRow && resultCard.packageDetails && !!resultCard.rowData.packageDiagnostic && !resultCard.rowData.packageError
                        text: resultCard.rowData.packageDiagnostic || ""
                        color: root.warningColor
                        textFormat: Text.PlainText
                        wrapMode: Text.WrapAnywhere
                    }
                    Secondary {
                        visible: resultCard.rowData.packageState === "choose"
                        text: root.tr("Select a recipe or target to complete the comparison.", "Rezept oder Ziel auswählen, um den Vergleich abzuschließen.")
                    }
                    Secondary {
                        visible: resultCard.packageDetails && resultCard.sources.length === 0 && (resultCard.rowData.packageTargets !== "" || resultCard.rowData.packageDailyPpa !== "")
                        text: "PPA: " + (resultCard.rowData.packageTargets || resultCard.rowData.packageDailyPpa)
                    }
                    Secondary {
                        visible: resultCard.packageDetails && resultCard.rowData.packageCheckedAt !== ""
                        text: root.tr("Checked (UTC): ", "Geprüft (UTC): ") + resultCard.rowData.packageCheckedAt.replace("T", " ").replace("+00:00", "") + (resultCard.rowData.packageCached && resultCard.rowData.packageNeedsCheck ? root.tr(" · refresh needed", " · erneut prüfen") : "")
                    }
                    ActionButton {
                        objectName: "packageHistory_" + resultCard.rowData.index
                        visible: resultCard.packageListRow && resultCard.rowData.actions.includes("recipe_builds") && resultCard.packageDetails
                        text: root.tr("Build history", "Build-Verlauf")
                        enabled: !remote.busy && !remote.commandBusy
                        onClicked: root.followResult(resultCard.rowData.index, "recipe_builds", resultCard.rowData.revision)
                    }

                    ActionButton {
                        objectName: "advancedImportMapping_" + resultCard.rowData.index
                        visible: root.showRepositoryTools && !resultCard.rowData.teamPackage && resultCard.packageDetails && (resultCard.rowData.packageCanSetup || (resultCard.rowData.packageState === "unknown" && !resultCard.rowData.packageHasTargets))
                        text: root.tr("Choose existing Launchpad import", "Vorhandenen Launchpad-Import zuordnen")
                        enabled: !remote.busy && !remote.commandBusy
                        onClicked: {
                            packageMapping.rowIndex = resultCard.rowData.index
                            packageMapping.revision = resultCard.rowData.revision
                            packagePath.text = ""
                            packageMapping.open()
                        }
                    }
                    Secondary {
                        visible: resultCard.packageDetails && resultCard.rowData.packageEvidence !== "" && (!resultCard.rowData.packageCanSetup || root.showRepositoryTools)
                        text: resultCard.rowData.packageEvidence
                    }
                    Secondary {
                        visible: resultCard.packageDetails && !resultCard.rowData.packageCached && (resultCard.rowData.packageState === "package_current" || resultCard.rowData.packageState === "import_current")
                        text: resultCard.rowData.packageState === "package_current"
                              ? root.tr("Source commit and binary builds confirmed", "Quellcommit und Binär-Builds im PPA bestätigt")
                              : root.tr("Published package not yet verified", "Veröffentlichtes Paket nicht bestätigt")
                    }
                    ColumnLayout {
                        objectName: "compactPackageStatus_" + resultCard.rowData.index
                        visible: resultCard.packageStatusRow
                        Layout.fillWidth: true
                        spacing: 5
                        Label {
                            Layout.fillWidth: true
                            color: root.ink
                            font.weight: Font.DemiBold
                            text: "Ubuntu " + (resultCard.statusCard.series || "—") + " · " + (resultCard.statusCard.archive || "—")
                            textFormat: Text.PlainText
                            wrapMode: Text.Wrap
                        }
                        Label {
                            objectName: "packageStatusExplanation_" + resultCard.rowData.index
                            Layout.fillWidth: true
                            color: root.statusColor(resultCard.statusCard.state === "import_available" || resultCard.statusCard.state === "build_available" ? "available" : resultCard.statusCard.state || "unknown")
                            font.weight: Font.DemiBold
                            text: root.packageStatusExplanation(resultCard.statusCard.state)
                            wrapMode: Text.Wrap
                        }
                        Secondary {
                            objectName: "packageStatusNextStep_" + resultCard.rowData.index
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            textFormat: Text.PlainText
                            text: root.german ? (resultCard.statusCard.nextStepDe || "") : (resultCard.statusCard.nextStepEn || "")
                            visible: text !== ""
                        }
                        Secondary {
                            visible: resultCard.packageDetails
                            Layout.fillWidth: true
                            wrapMode: Text.WrapAnywhere
                            textFormat: Text.PlainText
                            text: resultCard.statusCard.version
                                ? root.tr("PPA source version: ", "PPA-Quellversion: ") + resultCard.statusCard.version +
                                    (resultCard.statusCard.versionConfirmed ? "" : root.tr(" (source revision unverified)", " (Quellstand nicht zugeordnet)"))
                                : root.tr("PPA source version not verified", "PPA-Quellversion nicht nachgewiesen")
                        }
                        Secondary {
                            objectName: "packageStages_" + resultCard.rowData.index
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            textFormat: Text.PlainText
                            text: root.german ? (resultCard.statusCard.stagesDe || "") : (resultCard.statusCard.stagesEn || "")
                            visible: resultCard.packageDetails && text !== ""
                        }
                        Secondary {
                            visible: ["import_available", "build_available"].includes(resultCard.statusCard.state) &&
                                !resultCard.rowData.writeActions.includes("package_refresh")
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            text: root.tr("This action requires the matching signed-in Launchpad account. Read-only inspection remains available.",
                                          "Für diese Aktion ist das passende angemeldete Launchpad-Konto erforderlich. Lesen bleibt möglich.")
                        }
                        ToolButton {
                            objectName: "packageStatusDetails_" + resultCard.rowData.index
                            text: resultCard.packageDetails ? root.tr("Less", "Weniger") : root.tr("Technical details", "Technische Details")
                            onClicked: root.toggleRowDetails(resultCard.rowIdentity)
                        }
                    }
                    Repeater {
                        model: !resultCard.setupJobRow && ((!resultCard.packageListRow && !resultCard.packageStatusRow) || resultCard.packageDetails)
                            ? (resultCard.buildHistoryRow && !resultCard.packageDetails
                                ? resultCard.rowData.fields.filter(f => ["Ubuntu-Serie", "Ziel-PPA", "Architektur", "Build-Status"].includes(f.label))
                                : resultCard.rowData.fields) : []
                        delegate: Label {
                            required property var modelData
                            Layout.fillWidth: true
                            text: resultCard.buildHistoryRow && modelData.label === "Build-Status" && modelData.value === "Failed to upload"
                                ? (resultCard.rowData.buildKind === "recipe" ? root.tr("Source package upload rejected", "Quellpaket-Upload abgelehnt") : root.tr("Binary upload failed", "Binärpaket-Upload fehlgeschlagen"))
                                : remote.displayLabel(modelData.label, root.german) + ": " +
                                  remote.displayState(resultCard.rowData.headingIsLabel && modelData.label === "Value"
                                      ? resultCard.rowData.heading : modelData.label,
                                      remote.displayRowValue(resultCard.rowData.heading, modelData.label, modelData.value, root.german),
                                      root.german)
                            color: root.fieldColor(modelData.label, modelData.value)
                            font.pixelSize: 13
                            font.weight: color === root.muted ? Font.Normal : Font.DemiBold
                            textFormat: Text.PlainText
                            wrapMode: Text.WrapAnywhere
                        }
                    }
                    ActionButton {
                        objectName: "manualSetup_" + resultCard.rowData.index
                        visible: root.showRepositoryTools && resultCard.packageDetails && resultCard.rowData.packageCanSetup && resultCard.rowData.packageCanAutoSetup
                        text: root.tr("Manual setup", "Manuelle Einrichtung")
                        enabled: !remote.commandBusy && (!remote.busy || resultCard.rowData.packageReadyDuringBatch)
                        onClicked: root.openPackageDestination(resultCard.rowData.index, resultCard.rowData.revision, true)
                    }
                    Repeater {
                        model: resultCard.rowData.steps
                        delegate: Label {
                            required property string modelData
                            Layout.fillWidth: true
                            text: modelData
                            textFormat: Text.PlainText
                            wrapMode: Text.WrapAnywhere
                        }
                    }
                    ActionButton {
                        objectName: "debianLocalDiff_" + resultCard.rowData.index
                        visible: !!resultCard.rowData.debianLocalChanged
                        enabled: !remote.busy && !remote.commandBusy
                        text: root.tr("Local diff preview", "Lokale Diff-Vorschau")
                        onClicked: {
                            const preview = remote.debianLocalDiff(resultCard.rowData.index, resultCard.rowData.revision)
                            if (preview !== "") {
                                debianDiffDialog.preview = preview
                                debianDiffDialog.open()
                            }
                        }
                    }
                    ActionButton {
                        objectName: "copyPackagingDiff_" + resultCard.rowData.index
                        visible: !!resultCard.rowData.analysisCandidateDiff
                        enabled: !remote.busy
                        text: root.tr("Copy proposed patch", "Änderungsvorschlag kopieren")
                        onClicked: remote.copyAnalysisDiff(resultCard.rowData.index, resultCard.rowData.revision)
                    }
                    ActionButton {
                        visible: !!resultCard.rowData.analysisEvidenceLink
                        enabled: !remote.busy
                        text: root.tr("Open evidence", "Beleg öffnen")
                        onClicked: remote.openAnalysisEvidence(resultCard.rowData.index, resultCard.rowData.revision)
                    }
                    ToolButton {
                        visible: resultCard.buildHistoryRow
                        text: resultCard.packageDetails ? root.tr("Less", "Weniger") : root.tr("Technical details", "Technische Details")
                        onClicked: root.toggleRowDetails(resultCard.rowIdentity)
                    }
                    ActionButton {
                        objectName: "artifactExport_" + resultCard.rowData.index
                        visible: !!resultCard.rowData.canExportArtifact
                        enabled: !remote.busy && !remote.exportBusy
                        text: root.tr("Save ZIP artifact", "ZIP-Artefakt speichern")
                        onClicked: {
                            artifactSaveDialog.rowIndex = resultCard.rowData.index
                            artifactSaveDialog.revision = resultCard.rowData.revision
                            artifactSaveDialog.open()
                        }
                    }
                    ColumnLayout {
                        objectName: "guidedRepositoryActions"
                        visible: resultCard.repositoryOverview
                        Layout.fillWidth: true
                        spacing: 8
                        Label {
                            Layout.fillWidth: true
                            text: root.tr("What would you like to do next?", "Was möchtest du als Nächstes tun?")
                            color: root.ink; font.pixelSize: 17; font.weight: Font.DemiBold
                            wrapMode: Text.Wrap
                        }
                        ActionButton {
                            objectName: "guidedRepository_existing"
                            visible: resultCard.rowData.actions.includes("repository_recipes")
                            text: root.tr("Update existing package\nFind associated recipes and check package status", "Vorhandenes Paket aktualisieren\nZugeordnete Rezepte und Paketstatus prüfen") + " ›"
                            Layout.minimumHeight: 66
                            enabled: !remote.busy
                            onClicked: root.followResult(resultCard.rowData.index, "repository_recipes", resultCard.rowData.revision)
                        }
                        ActionButton {
                            objectName: "guidedRepository_setup"
                            visible: resultCard.rowData.actions.includes("package_refresh")
                            text: root.tr("Adopt packaging or create a package\nChoose target PPA and search for existing packaging", "Paketierung übernehmen oder neues Paket erstellen\nZiel-PPA wählen und vorhandene Paketierung suchen") + " ›"
                            Layout.minimumHeight: 66
                            enabled: !remote.busy && !remote.commandBusy
                            onClicked: root.openAutomaticPackage(resultCard.rowData.index, resultCard.rowData.revision)
                        }
                        ActionButton {
                            objectName: "guidedRepository_upstream"
                            visible: resultCard.rowData.actions.includes("upstreams")
                            text: root.tr("Compare with upstream / create pull request\nCheck fork origin and offer changes upstream", "Mit Upstream vergleichen / Pull Request erstellen\nFork-Herkunft prüfen und Änderungen upstream anbieten") + " ›"
                            Layout.minimumHeight: 66
                            enabled: !remote.busy
                            onClicked: root.followResult(resultCard.rowData.index, "upstreams", resultCard.rowData.revision)
                        }
                        ActionButton {
                            objectName: "guidedRepository_fork_pulls"
                            visible: resultCard.rowData.actions.includes("fork_pulls")
                            text: root.tr("Fork pull requests\nCheck incoming and outgoing PRs and upstream reactions", "Pull Requests des Forks\nEingehende und ausgehende PRs sowie Upstream-Reaktionen prüfen") + " ›"
                            Layout.minimumHeight: 66
                            enabled: !remote.busy
                            onClicked: root.followResult(resultCard.rowData.index, "fork_pulls", resultCard.rowData.revision)
                        }
                        ActionButton {
                            objectName: "guidedRepository_targets"
                            visible: resultCard.repositoryOverview
                            text: root.tr("Manage packaging targets\nAssociate repository, branch, recipe and PPA", "Paketierungsziele verwalten\nRepository, Branch, Rezept und PPA zuordnen") + " ›"
                            Layout.minimumHeight: 66
                            enabled: repositoryTargetButton.enabled
                            onClicked: repositoryTargetButton.clicked()
                        }
                    }
                    Secondary {
                        visible: resultCard.repositoryOverview
                        text: "GitHub"
                        font.weight: Font.DemiBold
                        Layout.topMargin: 8
                    }
                    GridLayout {
                        objectName: "resultActions_" + resultCard.rowData.index
                        visible: (!resultCard.packageListRow || resultCard.packageDetails) && (resultCard.rowData.actions.length > 0 || resultCard.rowData.writeActions.length > 0)
                        Layout.fillWidth: true
                        columns: root.width >= 650 ? 3 : 2
                        columnSpacing: 6
                        rowSpacing: 6
                    Repeater {
                        model: resultCard.rowData.actions.filter(a => a !== "repository_workspace" &&
                            (!resultCard.repositoryOverview ||
                             (!resultCard.repositoryPackagingActions.includes(a) &&
                              (resultCard.packageDetails || !resultCard.repositoryExtraActions.includes(a)))) &&
                            (!(resultCard.ppaListRow || resultCard.projectListRow) || resultCard.packageDetails || resultCard.resourcePrimaryActions.includes(a)))
                        delegate: ActionButton {
                            required property string modelData
                            objectName: "readAction_" + modelData + "_" + resultCard.rowData.index
                            Layout.preferredWidth: 1
                            text: resultCard.ppaListRow && modelData === "dashboard" ? root.tr("Open PPA", "PPA öffnen")
                                : resultCard.ppaListRow && modelData === "packages" ? root.tr("Packages", "Pakete")
                                : resultCard.projectListRow && modelData === "repositories" ? root.tr("Open project", "Projekt öffnen")
                                : resultCard.repositoryOverview && modelData === "source_tree" ? root.tr("Code", "Quellcode")
                                : resultCard.repositoryOverview && modelData === "pulls" ? "Pull Requests"
                                : resultCard.repositoryOverview && modelData === "issues" ? "Issues"
                                : resultCard.repositoryOverview && modelData === "workflows" ? "Actions"
                                : modelData === "log" && resultCard.buildHistoryRow && root.fieldColor("State", resultCard.historyState) === root.dangerColor
                                ? root.tr("View error cause", "Fehlerursache ansehen") : root.actionTitle(modelData)
                            primaryAction: modelData === "dashboard" || modelData === "log"
                            enabled: !remote.busy || resultCard.rowData.packageReadyDuringBatch
                            onClicked: root.followResult(resultCard.rowData.index, modelData,
                                                         resultCard.rowData.revision)
                        }
                    }
                    Repeater {
                        model: resultCard.rowData.writeActions
                        delegate: ActionButton {
                            required property string modelData
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            text: modelData === "package_refresh" && resultCard.packageStatusRow
                                ? root.packageStatusAction(resultCard.statusCard.state) : root.actionTitle(modelData)
                            primaryAction: modelData === "assistant_setup_confirm" || modelData === "assistant_setup_advance" ||
                                (modelData === "package_refresh" && resultCard.packageStatusRow)
                            updateAvailable: modelData === "package_refresh"
                            destructive: ["delete_repo", "remove_source", "cancel_build", "cancel_run", "remove_dependency"].includes(modelData)
                            enabled: !remote.busy && !remote.commandBusy
                            onClicked: {
                                const target = remote.commandTarget(resultCard.rowData.index, modelData,
                                                                    resultCard.rowData.revision)
                                if (target !== "") {
                                    commandDialog.rowIndex = resultCard.rowData.index
                                    commandDialog.revision = resultCard.rowData.revision
                                    commandDialog.action = modelData
                                    commandDialog.targetText = target
                                    commandDialog.initialDescription = modelData === "edit_description" && resultCard.rowData.fields.length
                                        ? resultCard.rowData.fields[0].value : ""
                                    commandDialog.open()
                                }
                            }
                        }
                    }
                    }
                    ActionButton {
                        objectName: "branchPackageSetup_" + resultCard.rowData.index
                        visible: remote.canOpenBranchSetup
                        Layout.fillWidth: true
                        enabled: remote.loaded && !remote.busy && !remote.commandBusy
                        text: root.tr("Set up packaging for branch", "Paketierung für Branch einrichten") + " ›"
                        onClicked: root.openAutomaticPackage(resultCard.rowData.index, resultCard.rowData.revision)
                    }
                    ActionButton {
                        objectName: "branchTargetEdit_" + resultCard.rowData.index
                        visible: remote.isBranchList
                        Layout.fillWidth: true
                        enabled: remote.loaded && !remote.busy && !remote.commandBusy
                        text: root.tr("Packaging targets", "Paketierungsziele") + " ›"
                        onClicked: {
                            const branch = remote.branchTargetName(resultCard.rowData.index, resultCard.rowData.revision)
                            if (!branch) return
                            repositoryTargets.openedRevision = remote.revision
                            repositoryTargets.repository = remote.repositoryPolicyName
                            repositoryTargets.seedBranch = branch
                            repositoryTargets.projects = remote.repositoryTargetProjects(remote.revision)
                            repositoryTargets.open()
                        }
                    }
                    ToolButton {
                        objectName: (resultCard.projectListRow ? "projectMoreActions_" : "ppaMoreActions_") + resultCard.rowData.index
                        visible: (resultCard.ppaListRow || resultCard.projectListRow) &&
                            resultCard.rowData.actions.some(a => !resultCard.resourcePrimaryActions.includes(a))
                        Layout.fillWidth: true
                        text: resultCard.projectListRow
                            ? (resultCard.packageDetails ? root.tr("Fewer project functions", "Weniger Projektfunktionen")
                                : root.tr("More project functions", "Weitere Projektfunktionen") + " ›")
                            : (resultCard.packageDetails ? root.tr("Fewer PPA functions", "Weniger PPA-Funktionen")
                                : root.tr("More PPA functions", "Weitere PPA-Funktionen") + " ›")
                        onClicked: root.toggleRowDetails(resultCard.rowIdentity)
                    }
                    ToolButton {
                        objectName: "repositoryMoreActions_" + resultCard.rowData.index
                        visible: resultCard.repositoryOverview &&
                            resultCard.rowData.actions.some(a => resultCard.repositoryExtraActions.includes(a))
                        Layout.fillWidth: true
                        text: resultCard.packageDetails ? root.tr("Fewer GitHub functions", "Weniger GitHub-Funktionen")
                            : root.tr("More GitHub functions", "Weitere GitHub-Funktionen") + " (" +
                              resultCard.rowData.actions.filter(a => resultCard.repositoryExtraActions.includes(a)).length + ") ›"
                        onClicked: root.toggleRowDetails(resultCard.rowIdentity)
                    }
                    Secondary {
                        visible: resultCard.repositoryOverview
                        text: "Launchpad"
                        font.weight: Font.DemiBold
                        Layout.topMargin: 8
                    }
                    GridLayout {
                        objectName: "repositoryPackagingActions_" + resultCard.rowData.index
                        visible: resultCard.repositoryOverview
                        Layout.fillWidth: true
                        columns: root.width >= 650 ? 3 : 2
                        columnSpacing: 6
                        rowSpacing: 6
                        Repeater {
                            model: resultCard.repositoryOverview
                                ? resultCard.rowData.actions.filter(a => resultCard.repositoryPackagingActions.includes(a)) : []
                            delegate: ActionButton {
                                required property string modelData
                                objectName: "readAction_" + modelData + "_" + resultCard.rowData.index
                                Layout.preferredWidth: 1
                                text: root.actionTitle(modelData)
                                enabled: !remote.busy || resultCard.rowData.packageReadyDuringBatch
                                onClicked: root.followResult(resultCard.rowData.index, modelData, resultCard.rowData.revision)
                            }
                        }
                        ActionButton {
                            id: repositoryTargetButton
                            objectName: "repositoryTargetEdit"
                            visible: resultCard.repositoryOverview
                            Layout.preferredWidth: 1
                            enabled: remote.loaded && !remote.busy && !remote.commandBusy
                            text: root.tr("Packaging targets", "Paketierungsziele") + " ›"
                            onClicked: {
                                repositoryTargets.openedRevision = remote.revision
                                repositoryTargets.repository = remote.repositoryTargetName
                                repositoryTargets.seedBranch = ""
                                repositoryTargets.projects = remote.repositoryTargetProjects(remote.revision)
                                repositoryTargets.open()
                            }
                        }
                    }
                }
            }

            footer: Item {
                width: mainScroll.width
                visible: root.page === 2 && !remote.isLog && (remote.offset > 0 || remote.hasNext)
                height: visible ? pager.implicitHeight + 16 : 0
                RowLayout {
                    id: pager
                    anchors.fill: parent
                    anchors.margins: 16
                    ActionButton {
                        text: root.tr("Previous", "Zurückblättern")
                        enabled: remote.offset > 0 && !remote.busy
                        onClicked: { if (remote.repositoryScope.startsWith("project:")) root.checkAfterOpen = 2; remote.turnPage(-1); Qt.callLater(root.resetScroll) }
                    }
                    ActionButton {
                        text: root.tr("Next", "Weiterblättern")
                        enabled: remote.hasNext && !remote.busy
                        onClicked: { if (remote.repositoryScope.startsWith("project:")) root.checkAfterOpen = 2; remote.turnPage(1); Qt.callLater(root.resetScroll) }
                    }
                }
            }
        }

        }

        Rectangle {
            id: bottomBar
            objectName: "mobileBottomBar"
            visible: !root.tabletLayout
            color: root.surfaceColor
            Layout.fillWidth: true
            Layout.preferredHeight: Math.max(64, navRow.implicitHeight + 8)
            Rectangle { width: parent.width; height: 1; color: root.outline }
            RowLayout {
                id: navRow
                anchors.fill: parent
                anchors.margins: 4
                spacing: 2
                Repeater {
                    model: root.mainNavigation()
                    delegate: NavItem {
                        required property var modelData
                        objectName: "phoneNav_" + modelData.key
                        glyph: modelData.glyph
                        text: modelData.label
                        active: root.mainNavigationActive(modelData.key)
                        onClicked: root.navigateMain(modelData.key)
                    }
                }
            }
        }
    }

    Dialog {
        id: chainConfirm
        objectName: "mobileChainConfirmation"
        modal: true
        anchors.centerIn: parent
        width: Math.min(root.width - 32, 500)
        title: root.tr("Confirm package chain action", "Paketkettenaktion bestätigen")
        property string mode: ""
        property int stepIndex: -1
        property int openedRevision: -1
        property string reviewed: ""
        standardButtons: Dialog.Cancel
        contentItem: ColumnLayout {
            Secondary {
                Layout.fillWidth: true
                text: chainConfirm.mode === "auto"
                    ? root.tr("One import or build per pass. Wait for publication. Unresolved dependencies are not an APT guarantee. No automatic restart after app exit.",
                        "Höchstens ein Import oder Build pro Durchlauf. Veröffentlichung abwarten. Offene Abhängigkeiten sind keine APT-Garantie. Kein automatischer Neustart nach App-Ende.")
                    : chainConfirm.mode === "adopt" ? root.tr("Adopt the updated plan; automation remains paused.", "Aktualisierten Plan übernehmen; Automatik bleibt pausiert.")
                    : chainConfirm.mode === "repair" ? root.tr("Automatically request import and build for this exact repair and observe publication. No automatic restart after app exit.", "Import und Paketbau für diese konkrete Reparatur automatisch anfordern und Veröffentlichung beobachten. Kein automatischer Neustart nach App-Ende.")
                    : root.tr("Confirm this exact single step.", "Diesen konkreten Einzelschritt bestätigen.")
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(chainReview.implicitHeight + 20, root.height * 0.48)
                contentWidth: availableWidth
                clip: true
                TextArea {
                    id: chainReview
                    readOnly: true
                    wrapMode: TextEdit.WrapAnywhere
                    textFormat: TextEdit.PlainText
                    text: chainConfirm.reviewed
                }
            }
            ActionButton {
                text: root.tr("Confirm", "Bestätigen")
                primaryAction: true
                enabled: !remote.busy && !remote.commandBusy
                onClicked: {
                    const ok = chainConfirm.mode === "adopt"
                        ? remote.acceptChainRepair(chainConfirm.openedRevision, chainConfirm.reviewed)
                        : chainConfirm.mode === "repair" ? remote.startRepairAutomatic(chainConfirm.openedRevision, chainConfirm.reviewed)
                        : remote.runChainAction(chainConfirm.mode, chainConfirm.stepIndex, chainConfirm.openedRevision, chainConfirm.reviewed)
                    if (ok) chainConfirm.close()
                }
            }
        }
    }
    Dialog {
        id: archiveSelection
        title: root.tr("Select PPAs", "PPAs auswählen")
        modal: true
        anchors.centerIn: parent
        width: Math.min(root.width - 32, 500)
        standardButtons: Dialog.Cancel
        Component.onCompleted: standardButton(Dialog.Cancel).text = root.tr("Cancel", "Abbrechen")
        onAboutToShow: standardButton(Dialog.Cancel).text = root.tr("Cancel", "Abbrechen")
        property int openedRevision: -1
        property var choices: []
        property var selected: []
        onOpened: {
            openedRevision = remote.revision
            choices = remote.archiveChoices.slice()
            selected = []
        }
        contentItem: ColumnLayout {
            Secondary { text: root.tr("Only PPAs on this loaded page. The dashboard reads bounded groups.", "Nur PPAs dieser geladenen Seite. Das Dashboard ruft begrenzte Gruppen ab.") }
            RowLayout {
                Layout.fillWidth: true
                ActionButton {
                    text: root.tr("Select all", "Alle auswählen")
                    onClicked: archiveSelection.selected = archiveSelection.choices.slice()
                }
                ActionButton {
                    text: root.tr("Clear", "Auswahl aufheben")
                    onClicked: archiveSelection.selected = []
                }
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(archiveList.implicitHeight, root.height * 0.42)
                contentWidth: availableWidth
                clip: true
                ColumnLayout {
                    id: archiveList
                    width: parent.width
                    Repeater {
                        model: archiveSelection.choices
                        delegate: CheckBox {
                            required property string modelData
                            Layout.fillWidth: true
                            text: modelData
                            checked: archiveSelection.selected.includes(modelData)
                            onToggled: {
                                let next = archiveSelection.selected.filter(v => v !== modelData)
                                if (checked) next.push(modelData)
                                archiveSelection.selected = next
                            }
                        }
                    }
                }
            }
            ActionButton {
                text: root.tr("Open dashboard", "Dashboard öffnen") + " · " + archiveSelection.selected.length
                primaryAction: true
                enabled: archiveSelection.selected.length > 0 && !remote.busy &&
                         archiveSelection.openedRevision === remote.revision
                onClicked: {
                    if (remote.openMultiDashboard(archiveSelection.selected, archiveSelection.openedRevision)) {
                        root.remoteSearch = ""
                        Qt.callLater(root.resetScroll)
                        archiveSelection.close()
                    }
                }
            }
        }
    }

    Dialog {
        id: serverFilter
        title: root.tr("Filter all results", "Alle Ergebnisse filtern")
        modal: true
        anchors.centerIn: parent
        width: Math.min(root.width - 32, 500)
        standardButtons: Dialog.Cancel
        Component.onCompleted: standardButton(Dialog.Cancel).text = root.tr("Cancel", "Abbrechen")
        onAboutToShow: standardButton(Dialog.Cancel).text = root.tr("Cancel", "Abbrechen")
        property int openedRevision: -1
        onOpened: {
            openedRevision = remote.revision
            filterNameField.text = remote.filterName
            filterStateBox.currentIndex = remote.filterStates.indexOf(remote.filterState)
        }
        contentItem: ColumnLayout {
            Secondary { text: remote.currentActivity
                ? root.tr("Filter current builds after comparing versions.", "Aktuelle Builds nach dem Versionsvergleich filtern.")
                : root.tr("The server filters before pagination.", "Der Server filtert vor dem Blättern.") }
            TextField {
                id: filterNameField
                visible: !remote.multiDashboard
                objectName: "serverPackageName"
                Layout.fillWidth: true
                placeholderText: remote.binaryFilter ? root.tr("Exact binary package name", "Exakter Binärpaketname") :
                                  root.tr("Exact source package name", "Exakter Quellpaketname")
            }
            ComboBox {
                id: filterStateBox
                objectName: "serverState"
                Layout.fillWidth: true
                model: remote.filterStates.map(s => s ? remote.displayState("Status", s, root.german) : root.tr("All states", "Alle Zustände"))
            }
            RowLayout {
                Layout.fillWidth: true
                ActionButton {
                    text: root.tr("Reset", "Zurücksetzen")
                    onClicked: {
                        filterNameField.clear()
                        filterStateBox.currentIndex = remote.filterStates.indexOf(remote.binaryFilter ? "Published" : "")
                    }
                }
                ActionButton {
                    objectName: "applyServerFilter"
                    primaryAction: true
                    text: root.tr("Apply", "Anwenden")
                    enabled: filterStateBox.currentIndex >= 0 && !remote.busy && serverFilter.openedRevision === remote.revision
                    onClicked: {
                        if (remote.applyFilter(filterNameField.text, remote.filterStates[filterStateBox.currentIndex])) {
                            root.remoteSearch = ""
                            Qt.callLater(root.resetScroll)
                            serverFilter.close()
                        }
                    }
                }
            }
        }
    }

    Dialog {
        id: compatibilityDialog
        objectName: "compatibilityDialog"
        title: root.tr("Build status by Ubuntu release", "Buildstatus nach Ubuntu-Version")
        modal: true
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - 24, 720)
        standardButtons: Dialog.Close
        property var entries: []
        property int openedRevision: -1
        property string archiveFilter: ""
        property string seriesFilter: ""
        property string statusFilter: ""
        readonly property var archiveKeys: ["", ...Array.from(new Set(entries.map(e => e.source.archiveLink).filter(v => !!v))).sort()]
        readonly property var seriesKeys: ["", ...Array.from(new Set(entries.map(e => e.source.seriesLink).filter(v => !!v))).sort()]
        readonly property var architectures: {
            let names = []
            for (const entry of entries)
                for (const build of (entry.source.architectureBuilds || []))
                    if (names.indexOf(build.architecture) < 0) names.push(build.architecture)
            return names.sort()
        }
        function category(s) {
            if (s.stale) return "unknown"
            if (s.state === "failed" || s.state === "recipe_error") return "failed"
            if (s.state === "available") return "available"
            if (s.state === "building" || s.state === "import_waiting" || s.publicationState === "waiting") return "pending"
            if (s.state === "package_current" && s.publicationState === "observed") return "current"
            return "unknown"
        }
        readonly property var filteredEntries: entries.filter(e =>
            (!archiveFilter || e.source.archiveLink === archiveFilter) &&
            (!seriesFilter || e.source.seriesLink === seriesFilter) &&
            (!statusFilter || category(e.source) === statusFilter))
        onAboutToShow: {
            archiveFilter = ""; seriesFilter = ""; statusFilter = ""
            matrixPpa.currentIndex = 0; matrixSeries.currentIndex = 0; matrixStatus.currentIndex = 0
        }
        contentItem: ColumnLayout {
            Secondary {
                text: root.tr("Package targets on this page. Tap a build to see its details and log.",
                              "Paketziele dieser Seite. Einen Build antippen, um Details und Protokoll zu öffnen.")
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            ComboBox {
                id: matrixPpa
                objectName: "matrixPpaFilter"
                Layout.fillWidth: true
                model: compatibilityDialog.archiveKeys.map(k => k ? root.matrixArchiveLabel(k) : root.tr("All PPAs", "Alle PPAs"))
                onActivated: compatibilityDialog.archiveFilter = compatibilityDialog.archiveKeys[currentIndex]
            }
            ComboBox {
                id: matrixSeries
                objectName: "matrixSeriesFilter"
                Layout.fillWidth: true
                model: compatibilityDialog.seriesKeys.map(k => k ? k.split("/").pop() : root.tr("All Ubuntu series", "Alle Ubuntu-Serien"))
                onActivated: compatibilityDialog.seriesFilter = compatibilityDialog.seriesKeys[currentIndex]
            }
            ComboBox {
                id: matrixStatus
                objectName: "matrixStatusFilter"
                Layout.fillWidth: true
                readonly property var choices: [{key:"",label:root.tr("All tasks","Alle Aufgaben")},
                    {key:"failed",label:root.tr("Failures","Fehler")},
                    {key:"available",label:root.tr("Updates","Aktualisierungen")},
                    {key:"pending",label:root.tr("In progress","Laufend")},
                    {key:"current",label:root.tr("Publication observed","Publikation nachgewiesen")},
                    {key:"unknown",label:root.tr("Unverified","Unbestätigt")}]
                textRole: "label"
                model: choices
                onActivated: compatibilityDialog.statusFilter = choices[currentIndex].key
            }
            Secondary {
                objectName: "matrixResultCount"
                text: compatibilityDialog.filteredEntries.length + " / " + compatibilityDialog.entries.length + root.tr(" observed targets / sources", " beobachtete Ziele / Quellen")
            }
            ListView {
                id: matrixList
                objectName: "matrixTargets"
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(root.height * 0.46, 420)
                clip: true
                spacing: 6
                model: compatibilityDialog.filteredEntries.length
                ScrollBar.vertical: ScrollBar {}
                delegate: ColumnLayout {
                    id: matrixEntry
                    required property int index
                    readonly property var rowData: compatibilityDialog.filteredEntries[index] ||
                        ({name: "", index: -1, revision: -1, source: {architectureBuilds: []}})
                    width: matrixList.width
                    Label {
                        Layout.fillWidth: true
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                        font.bold: true
                        text: matrixEntry.rowData.name
                    }
                    Secondary {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: (matrixEntry.rowData.source.series || "—") + " · " + root.matrixArchiveLabel(matrixEntry.rowData.source.archiveLink)
                    }
                    Secondary {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        color: root.statusColor(matrixEntry.rowData.source.state)
                        text: root.statusText(matrixEntry.rowData.source.state)
                    }
                    Secondary {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: matrixEntry.rowData.source.publicationState === "observed" && matrixEntry.rowData.source.sourceCurrent
                            ? root.tr("Publication confirmed", "Veröffentlichung bestätigt")
                            : root.tr("Current publication not confirmed", "Aktuelle Veröffentlichung nicht bestätigt")
                    }
                    Repeater {
                        model: (matrixEntry.rowData.source.builds || []).filter(b => b.kind === "recipe" && b.state === "Failed to upload")
                        delegate: ActionButton {
                            required property var modelData
                            Layout.fillWidth: true
                            text: root.tr("Source package upload failed · View cause", "Quellpaket-Upload fehlgeschlagen · Ursache ansehen")
                            enabled: !remote.busy && !remote.commandBusy && compatibilityDialog.openedRevision === remote.revision
                            onClicked: {
                                const entry = matrixEntry.rowData
                                if (remote.openPackageBuild(entry.index, entry.revision, "recipe", modelData.link)) {
                                    compatibilityDialog.close()
                                    root.remoteSearch = ""
                                    Qt.callLater(root.resetScroll)
                                }
                            }
                        }
                    }
                    Secondary {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        readonly property var missing: compatibilityDialog.architectures.filter(a => !(matrixEntry.rowData.source.architectureBuilds || []).some(b => b.architecture === a))
                        visible: missing.length > 0 || !compatibilityDialog.architectures.length
                        text: compatibilityDialog.architectures.length
                            ? root.tr("Not verified: ", "Nicht bestätigt: ") + missing.join(", ")
                            : root.tr("No verified architecture builds", "Keine bestätigten Architektur-Builds")
                    }
                    Repeater {
                        model: compatibilityDialog.architectures
                        delegate: ColumnLayout {
                            id: archEntry
                            required property string modelData
                            Layout.fillWidth: true
                            readonly property var attempts: (matrixEntry.rowData.source.architectureBuilds || []).filter(b => b.architecture === modelData)
                            visible: archEntry.attempts.length > 0
                            Repeater {
                                model: archEntry.attempts
                                delegate: ActionButton {
                                    required property var modelData
                                    Layout.fillWidth: true
                                    text: modelData.architecture + " · " + (modelData.state === "Failed to upload"
                                        ? root.tr("Binary upload failed · View cause", "Binärpaket-Upload fehlgeschlagen · Ursache ansehen")
                                        : remote.displayState("State", modelData.state, root.german) + root.tr(" · Details", " · Details"))
                                    enabled: !remote.busy && !remote.commandBusy && compatibilityDialog.openedRevision === remote.revision
                                    onClicked: {
                                        const entry = matrixEntry.rowData
                                        const link = modelData.link
                                        if (remote.openPackageBuild(entry.index, entry.revision, "binary", link)) {
                                            compatibilityDialog.close()
                                            root.remoteSearch = ""
                                            Qt.callLater(root.resetScroll)
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    Dialog {
        id: failureGroupsDialog
        objectName: "failureGroupsDialog"
        title: root.tr("Compare build failures", "Buildfehler vergleichen")
        modal: true
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - 24, 720)
        standardButtons: Dialog.Close
        property int openedRevision: -1
        readonly property var failureData: remote.failureGroupsResult
        onClosed: remote.cancelFailureGroups()
        contentItem: ColumnLayout {
            Secondary {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: remote.currentActivity
                    ? root.tr("Inspect up to 12 current failed builds in this view. Without a verified common source, each problem is analysed separately.",
                              "Bis zu 12 fehlgeschlagene aktuelle Builds dieser Ansicht untersuchen. Ohne bestätigten gemeinsamen Quellstand wird jeder Fehler einzeln analysiert.")
                    : root.tr("Compare up to 12 current build logs from verified source revisions.", "Bis zu 12 aktuelle Buildprotokolle aus bestätigten Quellständen vergleichen.")
            }
            Secondary {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: root.tr("AI summary · AI required · mobile runtime not available", "KI-Zusammenfassung · KI erforderlich · mobile Laufzeit nicht verfügbar")
            }
            BusyIndicator {
                Layout.alignment: Qt.AlignHCenter
                running: failureGroupsDialog.visible && remote.busy
                visible: running
            }
            Secondary {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                visible: !!failureGroupsDialog.failureData.error
                text: failureGroupsDialog.failureData.error === "No current verified binary failures in the visible selection."
                      ? root.tr("No current verified binary failures in the visible selection.", "Keine aktuellen bestätigten Binärfehler in der sichtbaren Auswahl.")
                      : (failureGroupsDialog.failureData.error || "")
            }
            Secondary {
                text: (failureGroupsDialog.failureData.entries || []).length + root.tr(" inspected builds", " geprüfte Builds")
                      + ((failureGroupsDialog.failureData.skipped || 0) ? " · +" + failureGroupsDialog.failureData.skipped + root.tr(" omitted", " ausgelassen") : "")
            }
            ListView {
                id: failureList
                objectName: "failureGroupEntries"
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(root.height * 0.48, 380)
                clip: true
                spacing: 8
                model: failureGroupsDialog.failureData.entries || []
                delegate: ColumnLayout {
                    required property var modelData
                    width: failureList.width
                    property bool technical: false
                    Secondary {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        textFormat: Text.PlainText
                        text: (modelData.count > 1 ? root.tr("Matching errors: ", "Gleiche Fehlermeldungen: ") + modelData.count : modelData.group ? root.tr("Problem found", "Problem erkannt") : root.tr("Cause not yet confirmed", "Ursache noch nicht bestätigt")) + " · " + modelData.repository
                    }
                    Secondary {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        textFormat: Text.PlainText
                        text: modelData.archive + " · " + modelData.series + " · " + modelData.architecture
                    }
                    Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        textFormat: Text.PlainText
                        color: root.ink
                        text: (root.german ? modelData.diagnosisDe : modelData.diagnosisEn) ||
                              root.tr("The cause could not be established from the available log. Open the build to investigate.",
                                      "Die Ursache konnte aus dem verfügbaren Protokoll nicht ermittelt werden. Öffne den Bau zur weiteren Prüfung.")
                    }
                    ToolButton {
                        text: technical ? root.tr("Hide technical details", "Technische Details ausblenden") : root.tr("Technical details", "Technische Details")
                        onClicked: technical = !technical
                    }
                    Secondary {
                        visible: technical
                        Layout.fillWidth: true
                        wrapMode: Text.WrapAnywhere
                        textFormat: Text.PlainText
                        text: [modelData.version, modelData.recipe, modelData.revision, modelData.publication, modelData.evidence].filter(Boolean).join("\n")
                    }
                    ActionButton {
                        text: remote.currentActivity ? root.tr("Open error log", "Fehlerprotokoll öffnen") : root.tr("Build details", "Build-Details")
                        enabled: !remote.busy && !remote.commandBusy && failureGroupsDialog.openedRevision === remote.revision
                        onClicked: {
                            if (remote.openFailureGroupBuild(modelData.link, failureGroupsDialog.openedRevision)) {
                                failureGroupsDialog.close()
                                root.remoteSearch = ""
                                Qt.callLater(root.resetScroll)
                            }
                        }
                    }
                }
            }
        }
    }

    Dialog {
        id: preflightScopeDialog
        objectName: "preflightScopeDialog"
        property int openedRevision: -1
        property var choices: []
        property var selected: []
        title: root.tr("Select preflight targets", "Vorabprüfungsziele auswählen")
        modal: true
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - 24, 720)
        standardButtons: Dialog.Cancel
        contentItem: ColumnLayout {
            Secondary {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: preflightScopeDialog.choices.length ?
                    root.tr("Select one or up to eight exact reviewed targets.", "Ein bis acht exakt geprüfte Ziele auswählen.") :
                    root.tr("No reviewed targets. Check the visible packages first.", "Keine geprüften Ziele. Zuerst sichtbare Pakete prüfen.")
            }
            ListView {
                id: preflightChoicesList
                objectName: "preflightChoices"
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(root.height * 0.43, 360)
                clip: true
                model: preflightScopeDialog.choices.length
                delegate: ColumnLayout {
                    id: preflightChoice
                    required property int index
                    readonly property var choice: preflightScopeDialog.choices[index] || ({index: -1, label:"", source:""})
                    width: preflightChoicesList.width
                    CheckBox {
                        id: choiceCheck
                        Layout.fillWidth: true
                        text: preflightChoice.choice.label
                        checked: preflightScopeDialog.selected.includes(preflightChoice.choice.index)
                        enabled: checked || preflightScopeDialog.selected.length < 8
                        onToggled: {
                            const i = preflightChoice.choice.index
                            let next = preflightScopeDialog.selected.filter(v => v !== i)
                            if (checked && next.length < 8) next.push(i)
                            preflightScopeDialog.selected = next
                        }
                        contentItem: Label {
                            leftPadding: choiceCheck.indicator.width + choiceCheck.spacing
                            text: choiceCheck.text
                            textFormat: Text.PlainText
                            wrapMode: Text.Wrap
                            color: root.ink
                        }
                    }
                    Secondary {
                        Layout.fillWidth: true
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                        text: preflightChoice.choice.source
                    }
                }
            }
            ActionButton {
                objectName: "runSelectedPreflight"
                primaryAction: true
                text: root.tr("Inspect selected targets", "Ausgewählte Ziele prüfen") + " (" + preflightScopeDialog.selected.length + ")"
                enabled: preflightScopeDialog.selected.length > 0 && !remote.busy && !remote.commandBusy &&
                         preflightScopeDialog.openedRevision === remote.revision
                onClicked: {
                    preflightDialog.openedRevision = preflightScopeDialog.openedRevision
                    if (remote.startSelectedPreflight(preflightScopeDialog.selected, preflightScopeDialog.openedRevision)) {
                        preflightScopeDialog.close()
                        preflightDialog.open()
                    }
                }
            }
        }
    }

    Dialog {
        id: preflightDialog
        objectName: "preflightDialog"
        title: root.tr("Preflight / dependencies", "Vorabprüfung / Abhängigkeiten")
        modal: true
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - 24, 720)
        standardButtons: Dialog.Close
        property int openedRevision: -1
        readonly property var preflightData: remote.preflightResult
        onClosed: remote.cancelPreflight()
        function navigate(index, action) {
            if (remote.openPreflightTarget(index, openedRevision, action)) {
                close()
                root.remoteSearch = ""
                Qt.callLater(root.resetScroll)
            }
        }
        contentItem: ColumnLayout {
            Secondary {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: root.tr("Up to 8 reviewed targets. Arrows are advisory, not an APT solution or build permission.",
                              "Bis zu 8 geprüfte Ziele. Pfeile sind Hinweise, keine APT-Lösung oder Baufreigabe.")
            }
            Secondary {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: root.tr("AI explanation · AI required · mobile runtime not available", "KI-Erklärung · KI erforderlich · mobile Laufzeit nicht verfügbar")
            }
            BusyIndicator {
                Layout.alignment: Qt.AlignHCenter
                running: preflightDialog.visible && remote.busy
                visible: running
            }
            Secondary {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                visible: !!preflightDialog.preflightData.error
                text: preflightDialog.preflightData.error === "No reviewed targets. Check the visible packages first."
                      ? root.tr("No reviewed targets. Check the visible packages first.", "Keine geprüften Ziele. Zuerst sichtbare Pakete prüfen.")
                      : (preflightDialog.preflightData.error || "")
            }
            ActionButton {
                objectName: "savePackageChain"
                visible: (preflightDialog.preflightData.nodes || []).length > 0
                enabled: !remote.busy && !remote.commandBusy && preflightDialog.openedRevision === remote.revision
                text: root.tr("Save plan (replaces previous plan)", "Plan speichern (ersetzt bisherigen Plan)")
                onClicked: {
                    if (remote.saveChainPlan(preflightDialog.openedRevision)) {
                        preflightDialog.close()
                        root.remoteSearch = ""
                        Qt.callLater(root.resetScroll)
                    }
                }
            }
            Secondary {
                objectName: "preflightCount"
                text: (preflightDialog.preflightData.nodes || []).length + root.tr(" inspected targets", " geprüfte Ziele")
                      + ((preflightDialog.preflightData.skipped || 0) ? " · +" + preflightDialog.preflightData.skipped + root.tr(" omitted", " ausgelassen") : "")
            }
            ListView {
                id: preflightList
                objectName: "preflightNodes"
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(root.height * 0.48, 480)
                clip: true
                spacing: 10
                model: (preflightDialog.preflightData.nodes || []).length
                ScrollBar.vertical: ScrollBar {}
                header: Canvas {
                    objectName: "preflightGraph"
                    width: preflightList.width
                    property var nodes: preflightDialog.preflightData.nodes || []
                    property color lineColor: root.outline
                    property color textColor: root.ink
                    property color nodeColor: root.accent
                    property color cycleColor: root.dangerColor
                    property color uncertainColor: root.warningColor
                    readonly property int maxLayer: nodes.reduce((n, node) => Math.max(n, node.layer), 0)
                    readonly property bool hasUnordered: nodes.some(node => !node.layer)
                    height: nodes.length ? 44 * (maxLayer + (hasUnordered ? 1 : 0)) + 12 : 0
                    onNodesChanged: requestPaint()
                    onWidthChanged: requestPaint()
                    onHeightChanged: requestPaint()
                    onLineColorChanged: requestPaint()
                    onTextColorChanged: requestPaint()
                    onNodeColorChanged: requestPaint()
                    onCycleColorChanged: requestPaint()
                    onUncertainColorChanged: requestPaint()
                    onPaint: {
                        const ctx = getContext("2d")
                        ctx.clearRect(0, 0, width, height)
                        const points = {}
                        for (let layer = 1; layer <= maxLayer + (hasUnordered ? 1 : 0); ++layer) {
                            const group = nodes.filter(n => (n.layer || maxLayer + 1) === layer)
                            for (let j = 0; j < group.length; ++j)
                                points[group[j].index] = {x: width * (j + 0.5) / group.length, y: 23 + (layer - 1) * 44}
                        }
                        ctx.lineWidth = 1.5
                        ctx.strokeStyle = lineColor
                        ctx.fillStyle = lineColor
                        for (const n of nodes) {
                            const to = points[n.index]
                            for (const edge of n.incoming) {
                                const from = points[edge.fromIndex]
                                if (!from || !to) continue
                                const dx = to.x - from.x, dy = to.y - from.y
                                const length = Math.sqrt(dx * dx + dy * dy)
                                if (!length) {
                                    ctx.beginPath(); ctx.arc(to.x + 10, to.y - 6, 12, 0, 2 * Math.PI); ctx.stroke()
                                    continue
                                }
                                const ux = dx / length, uy = dy / length
                                const x = to.x - ux * 13, y = to.y - uy * 13
                                ctx.beginPath(); ctx.moveTo(from.x + ux * 13, from.y + uy * 13); ctx.lineTo(x, y); ctx.stroke()
                                ctx.beginPath(); ctx.moveTo(x, y)
                                ctx.lineTo(x - ux * 7 - uy * 4, y - uy * 7 + ux * 4)
                                ctx.lineTo(x - ux * 7 + uy * 4, y - uy * 7 - ux * 4)
                                ctx.closePath(); ctx.fill()
                            }
                        }
                        ctx.font = "12px sans-serif"
                        ctx.textAlign = "center"; ctx.textBaseline = "middle"
                        for (const n of nodes) {
                            const p = points[n.index]
                            if (!p) continue
                            ctx.fillStyle = root.surfaceColor
                            ctx.strokeStyle = n.cycle ? cycleColor : (n.layer ? nodeColor : uncertainColor)
                            ctx.lineWidth = 2
                            ctx.beginPath(); ctx.arc(p.x, p.y, 12, 0, 2 * Math.PI); ctx.fill(); ctx.stroke()
                            ctx.fillStyle = textColor; ctx.fillText(String(n.index + 1), p.x, p.y)
                        }
                    }
                }
                delegate: ColumnLayout {
                    id: preflightNode
                    required property int index
                    readonly property var node: (preflightDialog.preflightData.nodes || [])[index] ||
                        ({index: -1, name: "", incoming: [], unresolved: [], checks: [], builds: []})
                    width: preflightList.width
                    property bool expanded: false
                    Label {
                        Layout.fillWidth: true
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                        font.bold: true
                        color: preflightNode.node.cycle ? root.dangerColor : (preflightNode.node.layer ? root.successColor : root.warningColor)
                        text: "#" + (preflightNode.node.index + 1) + " · " + (preflightNode.node.layer ? root.tr("Layer ", "Schicht ") + preflightNode.node.layer :
                               preflightNode.node.cycle ? root.tr("Cycle", "Zyklus") :
                               preflightNode.node.blocked ? root.tr("Blocked by cycle", "Durch Zyklus blockiert") :
                               root.tr("Unverified", "Unbestätigt")) + " · " + preflightNode.node.name
                    }
                    Secondary {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: (preflightNode.node.archive || "").split("/").pop() + " · Ubuntu " + (preflightNode.node.series || "").split("/").pop()
                    }
                    Secondary {
                        objectName: "preflightFindingSummary_" + preflightNode.node.index
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        readonly property var counts: preflightNode.node.findings || ({})
                        text: (preflightNode.node.verified ? root.tr("Metadata checked", "Metadaten geprüft") : root.tr("Metadata unconfirmed", "Metadaten unbestätigt")) +
                              " · " + (counts.warnings || 0) + root.tr(" notices", " Hinweise") +
                              " · " + (counts.unknown || 0) + root.tr(" open checks", " offene Prüfpunkte") +
                              " · " + (counts.unresolved || 0) + root.tr(" unresolved dependencies", " offene Abhängigkeiten")
                    }
                    Repeater {
                        model: preflightNode.expanded ? preflightNode.node.incoming : []
                        delegate: Secondary {
                            required property var modelData
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            textFormat: Text.PlainText
                            text: "#" + (modelData.fromIndex + 1) + " " + modelData.from + " → #" + (preflightNode.node.index + 1) + " " + preflightNode.node.name + " · " + modelData.term
                        }
                    }
                    Repeater {
                        model: preflightNode.expanded ? preflightNode.node.unresolved : []
                        delegate: Secondary {
                            required property var modelData
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            textFormat: Text.PlainText
                            text: "⚠ " + (modelData.term ? modelData.term + " · " : "") + modelData.reason
                        }
                    }
                    ActionButton {
                        objectName: "preflightEvidence_" + preflightNode.node.index
                        Layout.fillWidth: true
                        text: preflightNode.expanded ? root.tr("Hide technical details", "Technische Details ausblenden")
                            : root.tr("Technical details / actions", "Technische Details / Aktionen")
                        onClicked: preflightNode.expanded = !preflightNode.expanded
                    }
                    ColumnLayout {
                        visible: preflightNode.expanded
                        Layout.fillWidth: true
                        Secondary {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            textFormat: Text.PlainText
                            text: (preflightNode.node.github || "") + " · " + (preflightNode.node.branch || "") + " @ " + (preflightNode.node.revision || "") + "\n" + (preflightNode.node.recipe || "")
                        }
                        Repeater {
                            model: preflightNode.expanded ? preflightNode.node.checks : []
                            delegate: Secondary {
                                required property var modelData
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                textFormat: Text.PlainText
                                text: modelData.state + " · " + modelData.subject + "\n" + modelData.detail
                            }
                        }
                        Repeater {
                            model: preflightNode.expanded ? preflightNode.node.builds : []
                            delegate: ActionButton {
                                required property var modelData
                                Layout.fillWidth: true
                                text: root.tr("Build", "Build") + " · " + (modelData.architecture || root.tr("Recipe", "Rezept")) + " · " + remote.displayState("State", modelData.state, root.german)
                                enabled: !remote.busy && !remote.commandBusy && preflightDialog.openedRevision === remote.revision
                                onClicked: {
                                    if (remote.openPreflightBuild(preflightNode.node.index, preflightDialog.openedRevision, modelData.kind, modelData.link)) {
                                        preflightDialog.close()
                                        root.remoteSearch = ""
                                        Qt.callLater(root.resetScroll)
                                    }
                                }
                            }
                        }
                        Repeater {
                            model: [{key:"status", label:root.tr("Package status", "Paketstatus")},
                                    {key:"recipe", label:root.tr("Recipe", "Rezept")},
                                    {key:"builds", label:root.tr("Build history", "Build-Historie")}]
                            delegate: ActionButton {
                                required property var modelData
                                Layout.fillWidth: true
                                text: modelData.label
                                enabled: !remote.busy && !remote.commandBusy && preflightDialog.openedRevision === remote.revision
                                onClicked: preflightDialog.navigate(preflightNode.node.index, modelData.key)
                            }
                        }
                    }
                }
            }
        }
    }

    Dialog {
        id: packageBatchDialog
        property var choices: []
        property var selected: []
        property int revision: -1
        title: root.tr("Update selected packages", "Pakete gesammelt aktualisieren")
        modal: true
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - 32, 500)
        standardButtons: Dialog.Cancel
        contentItem: ColumnLayout {
            Secondary {
                text: root.tr("Select exact targets (up to 50). Each target is checked again.", "Konkrete Ziele auswählen (bis zu 50). Jedes Ziel wird erneut geprüft.")
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(root.height * 0.48, 380)
                clip: true
                Column {
                    width: parent.width
                    Repeater {
                        model: packageBatchDialog.choices
                        delegate: CheckBox {
                            required property var modelData
                            width: parent.width
                            text: modelData.label
                            checked: packageBatchDialog.selected.includes(modelData.index)
                            onToggled: {
                                const i = modelData.index
                                let values = packageBatchDialog.selected.filter(v => v !== i)
                                if (checked && values.length < 50) values.push(i)
                                packageBatchDialog.selected = values
                            }
                        }
                    }
                }
            }
            ActionButton {
                text: root.tr("Submit selected targets", "Ausgewählte aktualisieren") + " (" + packageBatchDialog.selected.length + ")"
                primaryAction: true
                enabled: packageBatchDialog.selected.length > 0
                onClicked: {
                    if (remote.runPackageBatch(packageBatchDialog.selected, packageBatchDialog.revision))
                        packageBatchDialog.close()
                }
            }
        }
    }

    Dialog {
        id: packageMapping
        objectName: "packageMappingDialog"
        property int rowIndex: -1
        property int revision: -1
        title: root.tr("Launchpad mapping", "Launchpad-Zuordnung")
        modal: true
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - 32, 500)
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: ColumnLayout {
            Label {
                visible: packageMapping.rowIndex === -1
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: root.tr("Enter the Launchpad Git repository path. The import source will be checked; leave empty to forget the local mapping and search again.",
                              "Launchpad-Git-Repository-Pfad eingeben. Die Importquelle wird geprüft; leer lassen, um die lokale Zuordnung zu vergessen und neu zu suchen.")
            }
            TextField {
                id: packagePath
                objectName: "packageMappingPath"
                Layout.fillWidth: true
                placeholderText: "~owner/project/+git/name"
            }
        }
        onAccepted: {
            if (rowIndex === -1) {
                if (remote.reviewRepositoryMapping(packagePath.text, revision)) {
                    root.remoteSearch = ""
                    Qt.callLater(root.resetScroll)
                }
            } else {
                remote.comparePackage(rowIndex, revision, packagePath.text)
            }
        }
    }

    Dialog {
        id: debianDiffDialog
        objectName: "debianLocalDiffDialog"
        property string preview: ""
        title: root.tr("Local diff preview – not reviewed", "Lokale Diff-Vorschau – noch ungeprüft")
        modal: true
        anchors.centerIn: parent
        width: Math.min(root.width - 32, 800)
        height: Math.min(root.height - 80, 650)
        standardButtons: Dialog.Close
        onClosed: preview = ""
        contentItem: ScrollView {
            clip: true
            TextArea {
                text: debianDiffDialog.preview
                readOnly: true
                textFormat: TextEdit.PlainText
                wrapMode: TextEdit.WrapAnywhere
                font.family: "monospace"
            }
        }
    }

    Dialog {
        id: commandDialog
        objectName: "packageCommandDialog"
        property int rowIndex: -1
        property int revision: -1
        property string action: ""
        property string targetText: ""
        property string initialDescription: ""
        property var formFields: []
        property var formValues: ({})
        function setValue(key, value) {
            let copy = Object.assign({}, formValues)
            copy[key] = value
            formValues = copy
        }
        title: root.actionTitle(action)
        modal: true
        anchors.centerIn: parent
        width: Math.min(root.width - 32, 500)
        standardButtons: Dialog.Cancel
        Component.onCompleted: standardButton(Dialog.Cancel).text = root.tr("Cancel", "Abbrechen")
        onAboutToShow: standardButton(Dialog.Cancel).text = root.tr("Cancel", "Abbrechen")
        onOpened: {
            workflowRef.text = ""
            workflowInputs.text = ""
            descriptionField.text = initialDescription
            repositoryName.text = ""
            privateRepo.checked = true
            initRepo.checked = false
            consequences.checked = false
            typedName.text = ""
            formFields = remote.commandFields(rowIndex, action, revision)
            let values = ({})
            for (const f of formFields) values[f.key] = f.value
            formValues = values
            const recipeField = formFields.find(f => f.key === "text")
            templateBranch.text = recipeField && recipeField.templateBranch ? recipeField.templateBranch : ""
            templateVersion.text = "{debupstream}-0~{revtime}"
            templateSource.text = ""
            templateRef.text = ""
            templateError.text = ""
        }
        contentItem: ColumnLayout {
            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(commandTargetLabel.implicitHeight + 8, root.height * 0.46)
                contentWidth: availableWidth
                Label {
                    id: commandTargetLabel
                    width: parent.width
                    text: commandDialog.targetText
                    textFormat: Text.PlainText
                    wrapMode: Text.WrapAnywhere
                }
            }
            TextField {
                id: workflowRef
                visible: commandDialog.action === "dispatch"
                Layout.fillWidth: true
                placeholderText: root.tr("Branch or tag", "Branch oder Tag")
            }
            TextArea {
                id: workflowInputs
                visible: commandDialog.action === "dispatch"
                Layout.fillWidth: true
                placeholderText: root.tr("Optional inputs as JSON object", "Optionale Eingaben als JSON-Objekt")
            }
            TextField {
                id: repositoryName
                Layout.fillWidth: true
                visible: commandDialog.action === "create_repo"
                placeholderText: root.tr("Repository name", "Repository-Name")
            }
            TextArea {
                id: descriptionField
                Layout.fillWidth: true
                visible: commandDialog.action === "create_repo" || commandDialog.action === "edit_description"
                placeholderText: root.tr("Description", "Beschreibung")
            }
            CheckBox {
                id: privateRepo
                visible: commandDialog.action === "create_repo"
                text: root.tr("Private repository", "Privates Repository")
            }
            CheckBox {
                id: initRepo
                visible: commandDialog.action === "create_repo"
                text: root.tr("Initialize with README", "Mit README initialisieren")
            }
            Label {
                visible: commandDialog.action === "delete_repo"
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: root.tr("Source, branches, issues or connected import data may be permanently lost.", "Quellcode, Branches, Issues oder verbundene Importdaten können unwiederbringlich verloren gehen.")
            }
            CheckBox {
                id: consequences
                visible: commandDialog.action === "delete_repo"
                text: root.tr("I understand the consequences", "Ich habe die Konsequenzen verstanden")
            }
            TextField {
                id: typedName
                visible: commandDialog.action === "delete_repo"
                Layout.fillWidth: true
                placeholderText: root.tr("Enter full repository name", "Vollständigen Repository-Namen eingeben")
            }
            ScrollView {
                visible: commandDialog.formFields.length > 0
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(formBody.implicitHeight, root.height * 0.48)
                contentWidth: availableWidth
                ColumnLayout {
                    id: formBody
                    width: parent.width
                    ColumnLayout {
                        visible: commandDialog.action === "assistant_recipe"
                        Layout.fillWidth: true
                        Secondary { text: root.tr("Generate an optional recipe template; review and edit the result below.", "Optionale Rezeptvorlage erzeugen; Ergebnis darunter prüfen und bearbeiten.") }
                        TextField {
                            id: templateBranch
                            Layout.fillWidth: true
                            placeholderText: root.tr("Source branch / ref", "Quellbranch / Ref")
                        }
                        TextField {
                            id: templateVersion
                            Layout.fillWidth: true
                            placeholderText: root.tr("Version pattern", "Versionsmuster")
                        }
                        TextField {
                            id: templateSource
                            Layout.fillWidth: true
                            placeholderText: root.tr("Packaging repository (optional)", "Packaging-Repository (optional)")
                        }
                        TextField {
                            id: templateRef
                            Layout.fillWidth: true
                            placeholderText: root.tr("Packaging branch / ref (optional)", "Packaging-Branch / Ref (optional)")
                        }
                        ActionButton {
                            text: root.tr("Replace text with template", "Text durch Vorlage ersetzen")
                            onClicked: {
                                const generated = remote.recipeTemplate(commandDialog.rowIndex, commandDialog.revision,
                                    templateBranch.text, templateVersion.text, templateSource.text, templateRef.text)
                                const index = commandDialog.formFields.findIndex(f => f.key === "text")
                                const item = index >= 0 ? formRepeater.itemAt(index) : null
                                if (generated !== "" && item) {
                                    item.editor.text = generated
                                    commandDialog.setValue("text", generated)
                                    templateError.text = ""
                                } else {
                                    templateError.text = root.tr("Invalid template fields or outdated review.", "Ungültige Vorlagenfelder oder veralteter Prüfstand.")
                                }
                            }
                        }
                        Secondary { id: templateError; visible: text !== ""; color: root.dangerColor }
                    }
                    Repeater {
                        id: formRepeater
                        model: commandDialog.formFields
                        delegate: ColumnLayout {
                            id: formItem
                            required property var modelData
                            property var spec: modelData
                            property alias editor: multilineValue
                            Layout.fillWidth: true
                            Label {
                                visible: formItem.spec.kind !== "bool"
                                Layout.fillWidth: true
                                text: root.tr(formItem.spec.en, formItem.spec.de)
                                wrapMode: Text.Wrap
                            }
                            TextField {
                                visible: formItem.spec.kind === "text"
                                Layout.fillWidth: true
                                text: formItem.spec.value || ""
                                onTextEdited: commandDialog.setValue(formItem.spec.key, text)
                            }
                            TextArea {
                                id: multilineValue
                                visible: formItem.spec.kind === "multiline"
                                Layout.fillWidth: true
                                Layout.preferredHeight: 100
                                text: formItem.spec.value || ""
                                wrapMode: TextEdit.WrapAnywhere
                                onTextChanged: if (visible) commandDialog.setValue(formItem.spec.key, text)
                            }
                            CheckBox {
                                visible: formItem.spec.kind === "bool"
                                text: root.tr(formItem.spec.en, formItem.spec.de)
                                checked: formItem.spec.value === true
                                onToggled: commandDialog.setValue(formItem.spec.key, checked)
                            }
                            ComboBox {
                                visible: formItem.spec.kind === "select"
                                Layout.fillWidth: true
                                model: formItem.spec.choices.map(c => ({value: c.value, label: remote.displayChoice(c.label, root.german)}))
                                textRole: "label"
                                valueRole: "value"
                                currentIndex: formItem.spec.choices.findIndex(x => x.value === formItem.spec.value)
                                onActivated: commandDialog.setValue(formItem.spec.key, currentValue)
                            }
                            Repeater {
                                model: formItem.spec.kind === "multi" ? formItem.spec.choices : []
                                delegate: CheckBox {
                                    required property var modelData
                                    Layout.fillWidth: true
                                    text: remote.displayChoice(modelData.label, root.german)
                                    checked: (formItem.spec.value || []).includes(modelData.value)
                                    onToggled: {
                                        let selected = (commandDialog.formValues[formItem.spec.key] || []).slice()
                                        if (checked && !selected.includes(modelData.value)) selected.push(modelData.value)
                                        if (!checked) selected = selected.filter(x => x !== modelData.value)
                                        commandDialog.setValue(formItem.spec.key, selected)
                                    }
                                }
                            }
                        }
                    }
                }
            }
            ActionButton {
                Layout.fillWidth: true
                text: commandDialog.action === "copy_batch"
                    ? (commandDialog.formValues.packages || []).length + " · " + root.tr("Submit copy orders", "Kopieraufträge senden")
                    : commandDialog.action === "assistant_edit_adoption" ? root.tr("Review edited Quilt file", "Geänderte Quilt-Datei prüfen")
                    : ["assistant_edit_sync", "debian_edit_file", "debian_quilt_change", "debian_quilt_add", "debian_quilt_new"].includes(commandDialog.action) ? root.tr("Keep local draft", "Eigenen Entwurf übernehmen")
                    : commandDialog.action === "debian_review" ? root.tr("Review changes", "Änderungen prüfen")
                    : ["inspect_project", "assistant_setup_review", "assistant_adopt_template", "assistant_compare_adoption", "assistant_prepare_sync"].includes(commandDialog.action) ? root.tr("Check configuration", "Konfiguration prüfen")
                    : root.tr("Confirm command", "Auftrag bestätigen")
                enabled: !remote.commandBusy
                         && (commandDialog.action !== "copy_batch" ||
                             ((commandDialog.formValues.packages || []).length > 0 &&
                              !!commandDialog.formValues.archive && !!commandDialog.formValues.series))
                         && (commandDialog.action !== "dispatch" || workflowRef.text.trim() !== "")
                         && (commandDialog.action !== "create_repo" || repositoryName.text.trim() !== "")
                         && (!["pull_create", "pull_create_upstream"].includes(commandDialog.action) ||
                             (!!String(commandDialog.formValues.head || "").trim() && !!String(commandDialog.formValues.base || "").trim()
                              && !!String(commandDialog.formValues.title || "").trim()))
                         && (!["issue_create", "issue_edit"].includes(commandDialog.action) ||
                             String(commandDialog.formValues.title || "").trim() !== "")
                         && (!["catalog_create", "catalog_edit"].includes(commandDialog.action) ||
                             String(commandDialog.formValues.name || "").trim() !== "")
                         && (commandDialog.action !== "lp_bug_create" || (String(commandDialog.formValues.title || "").trim() !== "" && String(commandDialog.formValues.body || "").trim() !== ""))
                         && (!["issue_comment", "pull_comment", "pull_inline_comment"].includes(commandDialog.action) ||
                             String(commandDialog.formValues.body || "").trim() !== "")
                         && (commandDialog.action !== "pull_review" || commandDialog.formValues.event === "APPROVE" ||
                             String(commandDialog.formValues.body || "").trim() !== "")
                         && (commandDialog.action !== "delete_repo" || (consequences.checked && typedName.text === commandDialog.targetText))
                onClicked: {
                    if (commandDialog.action === "delete_repo") {
                        finalDelete.rowIndex = commandDialog.rowIndex
                        finalDelete.revision = commandDialog.revision
                        finalDelete.fullName = typedName.text
                        commandDialog.close()
                        finalDelete.open()
                        return
                    }
                    const ref = commandDialog.action === "create_repo" ? repositoryName.text :
                                commandDialog.action === "edit_description" ? descriptionField.text : workflowRef.text
                    const inputs = commandDialog.formFields.length > 0 ? JSON.stringify(commandDialog.formValues)
                        : commandDialog.action === "create_repo"
                        ? JSON.stringify({description: descriptionField.text, private: privateRepo.checked, auto_init: initRepo.checked})
                        : workflowInputs.text
                    if (remote.runCommand(commandDialog.rowIndex, commandDialog.action, commandDialog.revision, ref, inputs))
                        commandDialog.close()
                }
            }
        }
    }

    Dialog {
        id: finalDelete
        property int rowIndex: -1
        property int revision: -1
        property string fullName: ""
        title: root.tr("Permanently delete?", "Endgültig löschen?")
        modal: true
        anchors.centerIn: parent
        width: Math.min(root.width - 32, 500)
        standardButtons: Dialog.Yes | Dialog.No
        onAboutToShow: {
            standardButton(Dialog.Yes).text = root.tr("Yes", "Ja")
            standardButton(Dialog.No).text = root.tr("No", "Nein")
        }
        contentItem: Label {
            text: finalDelete.fullName + "\n" + root.tr("Actually delete this repository now?", "Dieses Repository jetzt tatsächlich löschen?")
            textFormat: Text.PlainText
            wrapMode: Text.Wrap
        }
        onAccepted: remote.runCommand(rowIndex, "delete_repo", revision, fullName, "confirmed")
    }

    Dialog {
        id: ownerEditor
        title: root.tr("Team workspace", "Team-Arbeitsbereich")
        modal: true
        anchors.centerIn: parent
        width: Math.min(root.width - 32, 500)
        standardButtons: Dialog.Cancel
        onOpened: {
            ownerName.text = workspace.ownerContext.name || ""
            ownerGithub.text = workspace.ownerContext.github || ""
            ownerLaunchpad.text = workspace.ownerContext.launchpad || ""
        }
        contentItem: ColumnLayout {
            Secondary { text: root.tr("Enter the actual organization and team names. They need not be identical.", "Tatsächliche GitHub-Organisation und Launchpad-Team eintragen. Die Namen dürfen unterschiedlich sein.") }
            TextField { id: ownerName; Layout.fillWidth: true; placeholderText: root.tr("Workspace name", "Arbeitsbereichsname") }
            ComboBox {
                Layout.fillWidth: true
                textRole: "label"
                model: [{owner: "", label: root.tr("Detected GitHub organizations", "Erkannte GitHub-Organisationen")}].concat(remote.membershipChoices.filter(item => item.provider === "github"))
                onActivated: { if (model[currentIndex].owner) ownerGithub.text = model[currentIndex].owner }
            }
            TextField { id: ownerGithub; Layout.fillWidth: true; placeholderText: root.tr("GitHub organization", "GitHub-Organisation") }
            ComboBox {
                Layout.fillWidth: true
                textRole: "label"
                model: [{owner: "", label: root.tr("Detected Launchpad teams", "Erkannte Launchpad-Teams")}].concat(remote.membershipChoices.filter(item => item.provider === "launchpad"))
                onActivated: { if (model[currentIndex].owner) ownerLaunchpad.text = model[currentIndex].owner }
            }
            TextField { id: ownerLaunchpad; Layout.fillWidth: true; placeholderText: root.tr("Launchpad team", "Launchpad-Team") }
            Secondary { visible: workspace.error !== ""; text: root.tr("Check the team names.", "Teamnamen prüfen."); color: root.dangerColor }
            ActionButton {
                text: root.tr("Save and select", "Speichern und auswählen")
                primaryAction: true
                enabled: ownerGithub.text.trim() !== "" || ownerLaunchpad.text.trim() !== ""
                onClicked: {
                    if (workspace.selectOwnerContext(ownerName.text, ownerGithub.text, ownerLaunchpad.text, true))
                        ownerEditor.close()
                }
            }
        }
    }

    Dialog {
        id: repositoryTargets
        objectName: "repositoryTargetsDialog"
        title: root.tr("Packaging targets", "Paketierungsziele")
        modal: true
        anchors.centerIn: parent
        width: Math.min(root.width - 32, 500)
        height: Math.min(root.height - 32, 720)
        standardButtons: Dialog.Cancel
        property int openedRevision: -1
        property string repository: ""
        property string seedBranch: ""
        property var projects: []
        property bool dirty: false
        property string errorText: ""
        ListModel { id: repositoryTargetRows }
        function loadProject(index) {
            repositoryTargetRows.clear()
            if (index >= 0 && index < projects.length) {
                for (const rule of projects[index].rules)
                    repositoryTargetRows.append({targetMode: rule.mode, recipeName: rule.recipe,
                        archiveName: rule.ppa, seriesName: rule.series, branchName: rule.branch})
            }
            dirty = false
            errorText = ""
        }
        onOpened: {
            targetProject.currentIndex = projects.length ? 0 : -1
            loadProject(targetProject.currentIndex)
        }
        contentItem: ScrollView {
            clip: true
            contentWidth: availableWidth
            ColumnLayout {
                width: repositoryTargets.availableWidth
                spacing: 8
                SectionTitle { text: repositoryTargets.repository; textFormat: Text.PlainText; font.pixelSize: 17 }
                Secondary {
                    objectName: "repositoryTargetBranch"
                    visible: repositoryTargets.seedBranch !== ""
                    text: root.tr("Selected branch: ", "Ausgewählter Branch: ") + repositoryTargets.seedBranch
                    textFormat: Text.PlainText
                }
                Secondary {
                    text: root.tr("Desired local targets, one row per Ubuntu series. No Launchpad change or build is requested.",
                                  "Lokal gewünschte Ziele, eine Zeile pro Ubuntu-Serie. Keine Änderung auf Launchpad und kein Build.")
                }
                Secondary {
                    visible: !repositoryTargets.projects.length
                    text: root.tr("This repository is not in a local project yet. Add it to a project first.",
                                  "Dieses Repository gehört noch zu keinem lokalen Projekt. Ordne es zuerst einem Projekt zu.")
                }
                ActionButton {
                    visible: !repositoryTargets.projects.length
                    text: root.tr("New local project", "Neues lokales Projekt")
                    onClicked: {
                        editor.editingId = ""
                        editor.seedRepository = repositoryTargets.repository
                        repositoryTargets.close()
                        editor.open()
                    }
                }
                ActionButton {
                    visible: !repositoryTargets.projects.length
                    text: root.tr("Manage local projects", "Lokale Projekte verwalten")
                    onClicked: { repositoryTargets.close(); root.navigateMain("projects") }
                }
                ComboBox {
                    id: targetProject
                    Layout.fillWidth: true
                    visible: repositoryTargets.projects.length > 0
                    enabled: !repositoryTargets.dirty
                    model: repositoryTargets.projects
                    textRole: "name"
                    onActivated: repositoryTargets.loadProject(currentIndex)
                }
                Repeater {
                    model: repositoryTargetRows
                    delegate: Panel {
                        id: targetCard
                        required property int index
                        required property string targetMode
                        required property string recipeName
                        required property string archiveName
                        required property string seriesName
                        required property string branchName
                        contentItem: ColumnLayout {
                            spacing: 6
                            ComboBox {
                                Layout.fillWidth: true
                                textRole: "label"
                                valueRole: "key"
                                model: [{key:"package", label:root.tr("Package expected", "Paket erwartet")},
                                        {key:"github_only", label:root.tr("GitHub only", "Nur GitHub")}]
                                currentIndex: indexOfValue(targetCard.targetMode)
                                onActivated: { repositoryTargetRows.setProperty(targetCard.index, "targetMode", currentValue); repositoryTargets.dirty = true }
                            }
                            TextField {
                                Layout.fillWidth: true
                                visible: targetCard.targetMode === "package"
                                placeholderText: root.tr("Recipe name", "Rezeptname")
                                text: targetCard.recipeName
                                onTextEdited: { repositoryTargetRows.setProperty(targetCard.index, "recipeName", text); repositoryTargets.dirty = true }
                            }
                            TextField {
                                Layout.fillWidth: true
                                visible: targetCard.targetMode === "package"
                                placeholderText: "PPA: owner/name"
                                text: targetCard.archiveName
                                onTextEdited: { repositoryTargetRows.setProperty(targetCard.index, "archiveName", text); repositoryTargets.dirty = true }
                            }
                            TextField {
                                Layout.fillWidth: true
                                visible: targetCard.targetMode === "package"
                                placeholderText: root.tr("Ubuntu series", "Ubuntu-Serie")
                                text: targetCard.seriesName
                                onTextEdited: { repositoryTargetRows.setProperty(targetCard.index, "seriesName", text); repositoryTargets.dirty = true }
                            }
                            TextField {
                                Layout.fillWidth: true
                                visible: targetCard.targetMode === "package"
                                objectName: "repositoryTargetBranchField_" + targetCard.index
                                placeholderText: root.tr("Branch (optional)", "Branch (optional)")
                                text: targetCard.branchName
                                onTextEdited: { repositoryTargetRows.setProperty(targetCard.index, "branchName", text); repositoryTargets.dirty = true }
                            }
                            ToolButton {
                                text: root.tr("Remove target", "Ziel entfernen")
                                onClicked: { repositoryTargetRows.remove(targetCard.index); repositoryTargets.dirty = true }
                            }
                        }
                    }
                }
                ActionButton {
                    objectName: "repositoryTargetAdd"
                    visible: targetProject.currentIndex >= 0
                    text: root.tr("+ Target", "+ Ziel")
                    onClicked: {
                        const project = repositoryTargets.projects[targetProject.currentIndex]
                        repositoryTargetRows.append({targetMode:"package", recipeName:"",
                            archiveName: project.ppas.length === 1 ? project.ppas[0] : "", seriesName:"", branchName:repositoryTargets.seedBranch})
                        repositoryTargets.dirty = true
                    }
                }
                Secondary {
                    visible: repositoryTargets.errorText !== ""
                    color: root.dangerColor
                    text: repositoryTargets.errorText
                    textFormat: Text.PlainText
                }
                ActionButton {
                    objectName: "repositoryTargetSave"
                    visible: targetProject.currentIndex >= 0
                    enabled: repositoryTargets.openedRevision === remote.revision && !remote.busy && !remote.commandBusy
                    text: root.tr("Save targets", "Ziele speichern")
                    primaryAction: true
                    onClicked: {
                        const values = []
                        for (let i=0; i<repositoryTargetRows.count; ++i) {
                            const row = repositoryTargetRows.get(i)
                            values.push({mode:row.targetMode, recipe:row.recipeName, ppa:row.archiveName, series:row.seriesName, branch:row.branchName})
                        }
                        repositoryTargets.errorText = remote.saveRepositoryTargets(
                            repositoryTargets.projects[targetProject.currentIndex].id, values, repositoryTargets.openedRevision)
                        if (!repositoryTargets.errorText) repositoryTargets.close()
                    }
                }
            }
        }
    }

    Dialog {
        id: editor
        property string seedRepository: ""
        property string editingId: ""
        property string targetAccount: ""
        property url pendingLogo: ""
        property bool clearLogo: false
        property string originalLogo: ""
        title: editingId ? root.tr("Edit project", "Projekt bearbeiten") : root.tr("New project", "Neues Projekt")
        modal: true
        anchors.centerIn: parent
        width: Math.min(root.width - 32, 500)
        standardButtons: Dialog.Cancel
        Component.onCompleted: standardButton(Dialog.Cancel).text = root.tr("Cancel", "Abbrechen")
        onAboutToShow: standardButton(Dialog.Cancel).text = root.tr("Cancel", "Abbrechen")
        onOpened: {
            targetAccount = workspace.account
            const p = editingId ? workspace.selectedProject : {}
            pendingLogo = ""
            clearLogo = false
            originalLogo = p.logo || ""
            projectName.text = p.name || (seedRepository ? seedRepository.split("/").pop() : "")
            repos.text = p.repositories || seedRepository
            seedRepository = ""
            lpProjects.text = p.projects || ""
            ppas.text = p.ppas || ""
            recipeRefs.text = p.recipes || ""
        }
        height: Math.min(root.height - 32, 800)
        contentItem: ScrollView {
            clip: true
            contentWidth: availableWidth
            ColumnLayout {
                width: editor.availableWidth
            TextField {
                id: projectName
                Layout.fillWidth: true
                placeholderText: root.tr("Project name", "Projektname")
            }
            RowLayout {
                Layout.fillWidth: true
                Image {
                    source: editor.pendingLogo.toString() !== "" ? editor.pendingLogo : editor.clearLogo ? "" : editor.originalLogo
                    visible: source.toString() !== ""
                    Layout.preferredWidth: 48
                    Layout.preferredHeight: 48
                    sourceSize.width: 128
                    sourceSize.height: 128
                    fillMode: Image.PreserveAspectFit
                }
                ActionButton {
                    text: root.tr("Choose logo", "Logo auswählen")
                    onClicked: logoPicker.open()
                }
                ActionButton {
                    text: root.tr("Remove logo", "Logo entfernen")
                    onClicked: { editor.pendingLogo = ""; editor.clearLogo = true }
                }
            }
            TextField {
                id: repoSearch
                Layout.fillWidth: true
                placeholderText: root.tr("Search loaded GitHub repositories", "Geladene GitHub-Repositories suchen")
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: 140
                clip: true
                ColumnLayout {
                    width: parent.width
                    Repeater {
                        model: {
                            const group = remote.personalResources.find(g => g.provider === "github")
                            return group ? group.entries.filter(e => e.key.toLowerCase().includes(repoSearch.text.toLowerCase())) : []
                        }
                        delegate: CheckBox {
                            required property var modelData
                            text: modelData.key
                            checked: repos.text.split("\n").some(v => v.toLowerCase() === modelData.key.toLowerCase())
                            onToggled: {
                                let refs = repos.text.split("\n").filter(v => v && v.toLowerCase() !== modelData.key.toLowerCase())
                                if (checked) refs.push(modelData.key)
                                repos.text = refs.join("\n")
                            }
                        }
                    }
                }
            }
            ActionButton {
                Layout.fillWidth: true
                property var group: remote.personalResources.find(g => g.provider === "github")
                enabled: !!group && !group.busy
                text: group && group.busy ? root.tr("Loading repositories…", "Repositories werden geladen …") : root.tr("Load all my GitHub repositories", "Alle eigenen GitHub-Repositories laden")
                onClicked: remote.loadGithubInventory()
            }
            Secondary {
                property var group: remote.personalResources.find(g => g.provider === "github")
                visible: !!group && (group.morePages || !!group.error)
                text: group && group.error ? remote.displayError(group.error, root.german) : root.tr("More repositories available", "Weitere Repositories verfügbar")
                wrapMode: Text.Wrap
            }
            Label { text: root.tr("Additional resources (one per line)", "Weitere Ressourcen (eine pro Zeile)") }
            TextArea {
                id: repos
                Layout.fillWidth: true
                Layout.preferredHeight: 64
                placeholderText: root.tr("GitHub: owner/repo", "GitHub: eigentümer/repo")
            }
            ActionButton {
                Layout.fillWidth: true
                enabled: !remote.personalSummary.busy
                text: root.tr("Load Launchpad recipes", "Launchpad-Rezepte laden")
                onClicked: remote.loadPersonalInventory()
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: 105
                clip: true
                ColumnLayout {
                    width: parent.width
                    Repeater {
                        model: remote.projectRecipeChoices
                        delegate: CheckBox {
                            required property var modelData
                            text: modelData.name + " · " + (modelData.ppa || "—")
                            checked: recipeRefs.text.split("\n").includes(modelData.key)
                            onToggled: {
                                let refs = recipeRefs.text.split("\n").filter(v => v && v !== modelData.key)
                                if (checked) refs.push(modelData.key)
                                recipeRefs.text = refs.join("\n")
                            }
                        }
                    }
                }
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: 72
                clip: true
                ColumnLayout {
                    width: parent.width
                    Repeater {
                        model: [...new Set(remote.projectRecipeChoices.map(r => r.ppa).filter(v => !!v))]
                        delegate: CheckBox {
                            required property string modelData
                            text: modelData
                            checked: ppas.text.split("\n").includes(modelData)
                            onToggled: {
                                let refs = ppas.text.split("\n").filter(v => v && v !== modelData)
                                if (checked) refs.push(modelData)
                                ppas.text = refs.join("\n")
                            }
                        }
                    }
                }
            }
            TextArea { id: recipeRefs; Layout.fillWidth: true; Layout.preferredHeight: 52; placeholderText: root.tr("Selected recipe references", "Ausgewählte Rezeptreferenzen") }
            TextArea {
                id: lpProjects
                Layout.fillWidth: true
                Layout.preferredHeight: 64
                placeholderText: root.tr("Launchpad: project-name", "Launchpad: projektname")
            }
            TextArea {
                id: ppas
                Layout.fillWidth: true
                Layout.preferredHeight: 64
                placeholderText: root.tr("PPA: owner/ppa", "PPA: eigentümer/ppa")
            }
            Label {
                visible: workspace.error !== ""
                text: root.tr("Check name and resource formats.", "Name und Ressourcenformate prüfen.")
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            ActionButton {
                Layout.fillWidth: true
                text: root.tr("Save project", "Projekt speichern")
                onClicked: {
                    if (editor.targetAccount !== workspace.account) { editor.close(); return }
                    const ok = editor.editingId
                        ? workspace.editProject(editor.editingId, projectName.text, repos.text, lpProjects.text, ppas.text, editor.pendingLogo, editor.clearLogo, recipeRefs.text)
                        : workspace.addProject(projectName.text, repos.text, lpProjects.text, ppas.text, editor.pendingLogo, recipeRefs.text)
                    if (ok) { editor.close(); root.openProjectPackages(workspace.selectedProject.id) }
                }
            }
            }
        }
    }
    FileDialog {
        id: artifactSaveDialog
        property int rowIndex: -1
        property int revision: -1
        title: root.tr("Save ZIP artifact", "ZIP-Artefakt speichern")
        fileMode: FileDialog.SaveFile
        defaultSuffix: "zip"
        nameFilters: ["ZIP (*.zip)"]
        onAccepted: remote.exportArtifact(rowIndex, revision, selectedFile)
    }
    FileDialog {
        id: logSaveDialog
        property int revision: -1
        title: root.tr("Save complete log", "Vollständigen Log speichern")
        fileMode: FileDialog.SaveFile
        defaultSuffix: "txt"
        nameFilters: [root.tr("Text files (*.txt)", "Textdateien (*.txt)"), root.tr("All files (*)", "Alle Dateien (*)")]
        onAccepted: if (!remote.exportLog(revision, selectedFile) && revision === remote.revision)
            root.logFeedbackText = root.tr("Export unavailable; reopen the log.", "Export nicht verfügbar; Log erneut öffnen.")
    }
    FileDialog {
        id: logoPicker
        title: root.tr("Choose project logo", "Projektlogo auswählen")
        fileMode: FileDialog.OpenFile
        nameFilters: [root.tr("Images", "Bilder") + " (*.png *.jpg *.jpeg *.webp *.ico)"]
        onAccepted: { editor.pendingLogo = selectedFile; editor.clearLogo = false }
    }
    Dialog {
        id: removeDialog
        property string targetId: ""
        property string targetName: ""
        property string targetAccount: ""
        title: root.tr("Remove local project", "Lokales Projekt entfernen")
        modal: true
        anchors.centerIn: parent
        width: Math.min(root.width - 32, 500)
        standardButtons: Dialog.Yes | Dialog.No
        onAboutToShow: {
            standardButton(Dialog.Yes).text = root.tr("Yes", "Ja")
            standardButton(Dialog.No).text = root.tr("No", "Nein")
        }
        contentItem: Label {
            text: removeDialog.targetName + "\n" +
                  root.tr("Only the local bookmark is removed. No remote resource is deleted.",
                          "Nur das lokale Projektprofil wird entfernt. Keine Remote-Ressource wird gelöscht.")
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
        }
        onAccepted: {
            if (workspace.account === targetAccount && workspace.removeProject(targetId))
                root.page = 0
        }
    }

    Shortcut {
        sequence: "Back"
        enabled: root.canNavigateBack
        onActivated: root.navigateBack()
    }
}
