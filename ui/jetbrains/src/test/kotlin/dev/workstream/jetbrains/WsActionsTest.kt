// The Registry's writes and launches in a headless IDE, on a sample project: a confirmed pause is
// the ws act commit, a stale one is act's refusal with HEAD unchanged, each action is enabled only
// where the node offers it, and a launch builds the Terminal argv or copies the prompt.
package dev.workstream.jetbrains

import com.intellij.notification.NotificationType
import com.google.gson.GsonBuilder
import com.google.gson.JsonParser
import com.intellij.openapi.actionSystem.ActionGroup
import com.intellij.openapi.actionSystem.ActionManager
import com.intellij.openapi.actionSystem.Separator
import com.intellij.openapi.actionSystem.AnAction
import com.intellij.openapi.actionSystem.CommonDataKeys
import com.intellij.openapi.actionSystem.impl.SimpleDataContext
import com.intellij.openapi.application.ApplicationManager
import com.intellij.openapi.ide.CopyPasteManager
import com.intellij.openapi.project.Project
import com.intellij.openapi.ui.Messages
import com.intellij.openapi.ui.TestDialog
import com.intellij.openapi.ui.TestDialogManager
import com.intellij.openapi.ui.TestInputDialog
import com.intellij.openapi.util.Disposer
import com.intellij.testFramework.PlatformTestUtil
import com.intellij.testFramework.TestActionEvent
import dev.workstream.jetbrains.logic.AGENT_SETTING
import dev.workstream.jetbrains.logic.Acted
import dev.workstream.jetbrains.logic.Confirm
import dev.workstream.jetbrains.logic.Feature
import dev.workstream.jetbrains.logic.Node
import dev.workstream.jetbrains.logic.TaskNode
import dev.workstream.jetbrains.logic.WorkstreamNode
import dev.workstream.jetbrains.logic.WsView
import kotlinx.coroutines.runBlocking
import java.awt.datatransfer.DataFlavor
import java.io.File
import java.time.Instant
import java.time.temporal.ChronoUnit
import java.util.concurrent.CopyOnWriteArrayList

class WsActionsTest : SampleTestCase() {
    private lateinit var panel: WorkstreamsPanel
    private val asked = CopyOnWriteArrayList<String>()
    private val opened = CopyOnWriteArrayList<List<String>>()
    private lateinit var savedAgent: List<String>

    private val writes = listOf("Pause", "Resume", "Sync", "Unclaim")
    private val launches = listOf("Run", "Coordinate", "Close", "Abandon")
    private val opens = listOf("OpenPlan", "OpenProgress", "OpenDecisions", "OpenHandoff", "OpenTasks")
    private val epicWrites = listOf("NewEpic", "NewFeature", "SetEpicStatus", "Link", "Unlink")

    /** The choice lists the Epic group offered, and what the person picks from one (null: closed it). */
    private val chosen = CopyOnWriteArrayList<List<String>>()
    @Volatile
    private var pick: (List<String>) -> String? = { null }

    /** Each toolbar group's actions, in menu order (D-MENUS). */
    private val groups = mapOf(
        "Workstreams.RunGroup" to launches,
        "Workstreams.WorkstreamGroup" to listOf("Pause", "Resume", "Sync"),
        "Workstreams.TaskGroup" to listOf("Unclaim"),
        "Workstreams.OpenGroup" to opens,
    )

    override fun setUp() {
        super.setUp()
        panel = WorkstreamsPanel(project, Disposer.newDisposable(testRootDisposable, "workstreams"))
        savedAgent = WsSettings.getInstance().agentCommand
        TestDialogManager.setTestDialog(TestDialog { message -> asked += message; Messages.OK }, testRootDisposable)
        TerminalTarget.opener = TerminalOpener { _: Project, cwd, tab, argv -> opened += listOf(cwd, tab) + argv }
        savedLast = WsSettings.getInstance().lastLaunch
        EpicChooser.choose = { _, _, choices, done -> chosen += choices; pick(choices)?.let(done) }
    }

    private lateinit var savedLast: WsSettings.LastLaunch

    /** The dialogs the launches opened, each driven by `drive` and then OK'd if OK is enabled. */
    private val dialogs = CopyOnWriteArrayList<LaunchDialog>()

    private fun driveDialogs(drive: (LaunchDialog) -> Unit) {
        LaunchDialog.show = { d ->
            dialogs += d
            assertTrue("the dialog loads", waitFor(30_000) { d.idle })
            drive(d)
            assertTrue("the dialog reloads", waitFor(30_000) { d.idle })
            d.isOKActionEnabled
        }
    }

    override fun tearDown() {
        try {
            TestDialogManager.setTestInputDialog(TestInputDialog.DEFAULT)
            TerminalTarget.reset()
            LaunchDialog.reset()
            EpicChooser.reset()
            WsSettings.getInstance().agentCommand = savedAgent
            WsSettings.getInstance().lastLaunch = savedLast
        } finally {
            super.tearDown()
        }
    }

    private fun openSample(filled: Boolean = false): File {
        val root = sampleProject(closed = true, filled = filled)
        WsSettings.getInstance().wsCommand = branchCli
        open(root)
        Workstreams.of(project).showDone = true
        assertTrue(waitFor(30_000) { panel.idle && panel.view != null && panel.listModel.size == 2 })
        return root
    }

    /** The list's rows, then the selected workstream's table rows: what the writes act on. */
    private fun nodes(): List<Node> = panel.listModel.items + panel.tableModel.items

    private fun row(id: String): WorkstreamNode = panel.listModel.items.single { it.row.id == id }

    private fun action(name: String): AnAction = ActionManager.getInstance().getAction("Workstreams.$name")!!

    private fun context(node: Node?, view: WsView? = null) = SimpleDataContext.builder().add(CommonDataKeys.PROJECT, project)
        .apply { if (node != null) add(WS_NODE, node) }.apply { if (view != null) add(WS_VIEW, view) }.build()

    private fun event(name: String, node: Node?, view: WsView? = null) = TestActionEvent.createTestEvent(action(name), context(node, view))

    private fun enabled(node: Node?, view: WsView? = null): List<String> = (writes + launches + opens).filter { name ->
        event(name, node, view).also { action(name).update(it) }.presentation.let { it.isEnabled && it.isVisible }
    }

    /** What the panel hands the actions now: its selected node and the view it drew. */
    private fun enabledInPanel(): List<String> = enabled(panel.selected() as Node?, panel.shownView())

    /** The ids of a group's children, as registered. */
    private fun children(id: String): List<String> = (ActionManager.getInstance().getAction(id) as ActionGroup)
        .getChildren(null).filter { it !is Separator }.map { ActionManager.getInstance().getId(it)!! }

    /** Whether the group shows for this data: it hides when none of its actions is offered. */
    private fun groupShown(id: String, node: Node?, view: WsView? = null): Boolean {
        val group = ActionManager.getInstance().getAction(id) as ActionGroup
        assertTrue(group.templatePresentation.isHideGroupIfEmpty)
        return group.getChildren(null).any { child ->
            TestActionEvent.createTestEvent(child, context(node, view)).also { child.update(it) }.presentation.let { it.isEnabled && it.isVisible }
        }
    }

    private fun queueOf(root: File): File = root.resolve("workstreams").resolve("alpha").resolve("tasks_list.json")

    /** Claims A-1 for agent-1 two days ago, as a stale claim, and commits it. */
    private fun staleClaim(root: File) {
        ws(root, "claim", "A-1", "-w", "alpha", "--by", "agent-1")
        sh(root, "git", "commit", "-qam", "claim A-1")
        val file = queueOf(root)
        val data = JsonParser.parseString(file.readText()).asJsonObject
        data.getAsJsonArray("tasks").map { it.asJsonObject }.single { it.get("id").asString == "A-1" }
            .addProperty("startedAt", Instant.now().minus(48, ChronoUnit.HOURS).truncatedTo(ChronoUnit.SECONDS).toString())
        file.writeText(GsonBuilder().setPrettyPrinting().create().toJson(data) + "\n")
        sh(root, "git", "commit", "-qam", "an old claim")
    }

    private fun perform(name: String, node: Node, view: WsView? = null) {
        val e = event(name, node, view)
        action(name).update(e)
        assertTrue("$name is offered", e.presentation.isEnabled)
        action(name).actionPerformed(e)
    }

    private fun head(root: File): String = sh(root, "git", "rev-parse", "HEAD").trim()

    private fun subject(root: File): String = sh(root, "git", "log", "-1", "--format=%s").trim()

    fun testAConfirmedPauseIsTheActCommit() {
        val root = openSample()
        val before = head(root)
        perform("Pause", row("alpha"))
        assertEquals(listOf(Text.lines(listOf("This commits \"alpha: pause\" on main."))), asked.toList())
        assertTrue("no act notification", waitFor(30_000) { notes.isNotEmpty() })
        assertEquals(listOf(NotificationType.INFORMATION), notes.map { it.type })
        assertEquals("alpha: pause (ws act)", subject(root))
        assertTrue(notes.single().content.contains("alpha: pause"))
        assertEquals(before, sh(root, "git", "rev-parse", "HEAD~1").trim())
        assertTrue("the tree reloads", waitFor(10_000) { reloaded("alpha", "paused") })
    }

    private fun reloaded(id: String, status: String): Boolean =
        Workstreams.of(project).snapshot?.let { Snapshots.rows(it).single { r -> r.id == id }.status == status } ?: false

    fun testAPauseAfterAnOutsideRegistryChangeShowsTheRefusalAndLeavesHeadAlone() {
        val root = openSample()
        val drawn = row("alpha")
        // Another hand changes the registry after the tree drew alpha.
        ws(root, "new", "beta", "--title", "Beta", "--summary", "later", "--base", head(root))
        sh(root, "git", "add", "-A")
        sh(root, "git", "commit", "-qm", "beta")
        val before = head(root)
        perform("Pause", drawn)
        assertEquals(1, asked.size)
        assertTrue("no act notification", waitFor(30_000) { notes.isNotEmpty() })
        val note = notes.single()
        assertEquals(NotificationType.ERROR, note.type)
        assertEquals(before, head(root))
        assertEquals("beta", subject(root))
        // The refusal is act's own stderr as given, escaped: the same call again says the same.
        val again = ApplicationManager.getApplication().executeOnPooledThread<Acted> {
            Cli(branchCli).runAct(root.path, "alpha", Confirm("pause"), drawn.revisions!!)
        }.get()
        assertTrue(again.refused)
        assertTrue(again.line, again.line.contains("registry"))
        assertEquals(Text.escaped(again.line), note.content)
        assertEquals(before, head(root))
    }

    /**
     * The panel hands the actions the selected list row, or the task when the table was used last,
     * each pinned to the snapshot it was drawn from: a reload draws new nodes, and a node held from
     * before keeps its revisions, so its write is refused rather than re-pinned (plan T7).
     */
    fun testTheSelectedRowOrTaskIsWhatActsPinnedToTheSnapshotItWasDrawnFrom() {
        val root = openSample()
        val ws = Workstreams.of(project)
        val drawn = panel.selected() as WorkstreamNode
        assertEquals("alpha", drawn.row.id)
        assertEquals(Snapshots.revisions(ws.snapshot!!), drawn.revisions)
        assertTrue(panel.selectTask("A-1"))
        val task = panel.selected() as TaskNode
        assertEquals("A-1", task.task.id)
        assertEquals((panel.view as dev.workstream.jetbrains.logic.Loaded.Value).value.revisions, task.revisions)

        ws(root, "new", "beta", "--title", "Beta", "--summary", "later", "--base", head(root))
        sh(root, "git", "add", "-A")
        sh(root, "git", "commit", "-qm", "beta")
        runBlocking { ws.refresh().join() }
        assertTrue(waitFor(30_000) { panel.idle && panel.listModel.size == 3 })
        val redrawn = row("alpha")
        assertNotSame(drawn, redrawn)
        assertFalse(drawn.revisions == redrawn.revisions)
        assertEquals(Snapshots.revisions(ws.snapshot!!), redrawn.revisions)

        val before = head(root)
        perform("Pause", drawn)
        assertTrue(asked.single(), asked.single().contains(Text.escaped("This has changed since the tree drew it")))
        assertTrue("no act notification", waitFor(30_000) { notes.isNotEmpty() })
        assertEquals(NotificationType.ERROR, notes.single().type)
        assertEquals(before, head(root))
    }

    fun testActionsAreEnabledOnlyWhereTheRowOrFindingOffersThem() {
        openSample()
        val alpha = row("alpha")
        val old = row("old")
        val task = nodes().filterIsInstance<TaskNode>().firstOrNull { it.task.id == "A-1" }
        assertNotNull(nodes().toString(), task)
        assertEquals(listOf("pause"), alpha.writes)
        assertEquals(listOf("Pause") + launches, enabled(alpha))
        assertEquals(listOf<String>(), old.writes)
        assertEquals(listOf<String>(), old.row.launches)
        assertEquals(listOf<String>(), enabled(old))
        assertEquals(listOf<String>(), enabled(task))
        assertEquals(listOf<String>(), enabled(null))
        // No epic write is offered from a workstream's own screens.
        assertEquals(listOf<String>(), epicWrites.filter { name ->
            event(name, alpha).also { action(name).update(it) }.presentation.let { it.isEnabled && it.isVisible }
        })
        // A write the node doesn't offer never reaches act, even when called directly.
        action("Resume").actionPerformed(event("Resume", alpha))
        assertEquals(listOf<String>(), asked.toList())
        assertEquals(listOf(Text.escaped("resume isn't offered here.")), notes.map { it.content })
    }

    fun testRunAndAbandonBuildTheTerminalArgvAndNoAgentCommandCopiesThePrompt() {
        val root = openSample(filled = true)
        val alpha = row("alpha")
        val prompts = alpha.row.launches.associate { it.kind to it.prompt }
        WsSettings.getInstance().agentCommand = listOf("agent", "--flag")
        driveDialogs { it.pick(target = TERMINAL, agent = LaunchDialog.COMMAND) }
        perform("Run", alpha)
        assertEquals(listOf(listOf(root.path, "Workstreams: Run alpha", "agent", "--flag", prompts.getValue("run"))), opened.toList())

        val questions = CopyOnWriteArrayList<String>()
        TestDialogManager.setTestInputDialog(TestInputDialog { q -> questions += q; "  no longer needed " })
        perform("Abandon", alpha)
        assertEquals(1, questions.size)
        assertEquals(listOf(root.path, "Workstreams: Abandon alpha", "agent", "--flag", prompts.getValue("abandon") + "no longer needed"),
                     opened.last())
        assertEquals("reason", alpha.row.launches.single { it.kind == "abandon" }.ask)

        // The Clipboard target copies the prompt as it is.
        WsSettings.getInstance().agentCommand = listOf()
        WsSettings.getInstance().lastLaunch = WsSettings.LastLaunch(null, null, null, null)
        notes.clear()
        driveDialogs { it.pick(target = CLIPBOARD) }
        perform("Run", alpha)
        assertEquals(2, opened.size)
        assertEquals(prompts.getValue("run"), CopyPasteManager.getInstance().getContents<String>(DataFlavor.stringFlavor))
        assertTrue(notes.single().content, notes.single().content.contains("Copied the Run alpha prompt to the clipboard."))
        // The Launcher's own fallback: a Terminal that can't take the launch copies the prompt and says why.
        notes.clear()
        val started = Launcher.launch(project, LaunchRequest("Run alpha", prompts.getValue("run"), root.path), TERMINAL)
        assertEquals(CLIPBOARD, started.target)
        assertTrue(started.said, started.said.contains(AGENT_SETTING))
        assertTrue(started.said.contains("no agent command is set"))
        assertEquals(2, opened.size)
    }

    fun testTheFourGroupsHoldTheirActionsAndAreOnTheToolbarToolsMenuAndPopups() {
        for ((id, names) in groups) assertEquals(id, names.map { "Workstreams.$it" }, children(id))
        assertEquals(TOOLBAR_GROUPS, groups.keys.toList())
        // The fifth group, Epic, is the Epics tab's: under Tools > Workstreams, never on a workstream's screens.
        assertEquals(epicWrites.map { "Workstreams.$it" }, children(EPIC_GROUP))
        assertEquals(TOOLBAR_GROUPS + EPIC_GROUP, children("Workstreams.Menu"))
        assertEquals(TOOLBAR_GROUPS, children(POPUP_GROUP))
        val tools = ActionManager.getInstance().getAction("ToolsMenu") as ActionGroup
        assertTrue(tools.getChildren(null).any { ActionManager.getInstance().getId(it) == "Workstreams.Menu" })
    }

    /**
     * Each group's actions are enabled only where the snapshot offers them: the row's `actions`
     * and `launches`, a finding's offer on a task, and the documents the workstream's own snapshot
     * names. A group with none of them hides.
     */
    fun testEachGroupIsOfferedOnlyWhereTheSnapshotOffersItsActions() {
        openSample()
        val alpha = row("alpha")
        val view = panel.shownView()
        assertNotNull(view)
        assertEquals(alpha, panel.selected())
        val docs = opens.filter { docPath(view, mapOf("OpenPlan" to "plan", "OpenProgress" to "progress", "OpenDecisions" to "decisions",
                                                     "OpenHandoff" to "handoff", "OpenTasks" to TASKS_DOC).getValue(it)) != null }
        assertTrue(docs.toString(), docs.containsAll(listOf("OpenPlan", "OpenTasks")))
        assertEquals(listOf("Pause") + launches + docs, enabledInPanel())
        assertEquals(mapOf("Workstreams.RunGroup" to true, "Workstreams.WorkstreamGroup" to true, "Workstreams.TaskGroup" to false,
                           "Workstreams.OpenGroup" to true), TOOLBAR_GROUPS.associateWith { groupShown(it, alpha, view) })
        // The closed row offers no write and no launch; with no view drawn, nothing to open either.
        assertEquals(listOf<String>(), enabled(row("old")))
        assertEquals(listOf(false, false, false, false), TOOLBAR_GROUPS.map { groupShown(it, row("old")) })
        // A task with no stale claim offers no write; its workstream's files still open.
        assertTrue(panel.selectTask("A-1"))
        assertEquals(docs, enabledInPanel())
        // The tasks file opens at the selected task's id.
        perform("OpenTasks", panel.selected() as Node, view)
        val opened = com.intellij.openapi.fileEditor.FileEditorManager.getInstance(project).selectedTextEditor
        assertEquals(view!!.tasksFile, opened?.virtualFile?.path)
        assertTrue(opened!!.document.text.substring(opened.caretModel.offset).startsWith("\"id\": \"A-1\""))
        com.intellij.openapi.fileEditor.ex.FileEditorManagerEx.getInstanceEx(project).closeAllFiles()
    }

    /**
     * A stale claim's task offers the Task group's Unclaim from the table, and the status bar names
     * it with its age. An Unclaim on the task as drawn before an outside change is refused, as the
     * drawn revisions say; one on the redrawn task lands (plan T7).
     */
    fun testAStaleClaimOffersUnclaimOnTheTaskNamesItInTheStatusBarAndUnclaimKeepsTheDrawnRevisions() {
        val root = sampleProject(closed = true)
        staleClaim(root)
        WsSettings.getInstance().wsCommand = branchCli
        open(root)
        Workstreams.of(project).showDone = true
        assertTrue(waitFor(30_000) { panel.idle && panel.view != null && panel.listModel.size == 2 })

        val widget = StatusWidget(project)
        try {
            val errors = row("alpha").errors
            assertEquals("● alpha · A-1 · 2d" + (if (errors > 0) " · $errors errors" else ""), widget.getText())
        } finally {
            Disposer.dispose(widget)
        }

        assertTrue(panel.selectTask("A-1"))
        val drawn = panel.selected() as TaskNode
        assertEquals(listOf("unclaim"), drawn.writes)
        assertTrue(enabledInPanel().contains("Unclaim"))
        assertEquals(listOf("Unclaim"), enabled(drawn))
        assertTrue(groupShown("Workstreams.TaskGroup", drawn))
        assertFalse(groupShown("Workstreams.WorkstreamGroup", drawn))
        assertFalse(groupShown("Workstreams.RunGroup", drawn))
        // The workstream row offers no Unclaim: it is the task's.
        assertFalse(enabled(row("alpha")).contains("Unclaim"))

        ws(root, "new", "beta", "--title", "Beta", "--summary", "later", "--base", head(root))
        sh(root, "git", "add", "-A")
        sh(root, "git", "commit", "-qm", "beta")
        runBlocking { Workstreams.of(project).refresh().join() }
        assertTrue(waitFor(30_000) { panel.idle && panel.listModel.size == 3 && panel.view != null })
        val before = head(root)
        perform("Unclaim", drawn)
        assertTrue(asked.single(), asked.single().contains(Text.escaped("This has changed since the tree drew it")))
        assertTrue("no act notification", waitFor(30_000) { notes.isNotEmpty() })
        assertEquals(NotificationType.ERROR, notes.single().type)
        assertEquals(before, head(root))

        assertTrue(waitFor(30_000) { panel.idle && panel.selectTask("A-1") && (panel.selected() as? TaskNode)?.let { it.revisions != drawn.revisions } == true })
        val redrawn = panel.selected() as TaskNode
        assertEquals(Snapshots.revisions(Workstreams.of(project).snapshot!!)?.registry, redrawn.revisions?.registry)
        notes.clear()
        perform("Unclaim", redrawn)
        assertTrue("no act notification", waitFor(30_000) { notes.isNotEmpty() })
        assertEquals(NotificationType.INFORMATION, notes.single().type)
        assertEquals("alpha: unclaim A-1 (ws act)", subject(root))
        assertEquals(before, sh(root, "git", "rev-parse", "HEAD~1").trim())
    }

    // --- the Epic group (epic_views EV-09) ---

    /**
     * The sample with an abandoned `old`, plus epic `core` with features `login` and `other`, and
     * `beta`, linked to core/login and closed with it done, all committed; then the Epics tab.
     */
    private fun epicSample(): Pair<File, EpicsPanel> {
        val root = sampleProject(closed = true)
        ws(root, "epic", "new", "core", "--title", "Core", "--summary", "The core")
        ws(root, "epic", "new", "core/login", "--title", "Login", "--summary", "Log in")
        ws(root, "epic", "new", "core/other", "--title", "Other", "--summary", "Another")
        sh(root, "git", "add", "-A")
        sh(root, "git", "commit", "-qm", "epics")
        ws(root, "new", "beta", "--title", "Beta", "--summary", "s", "--base", head(root), "--feature", "core/login")
        sh(root, "git", "add", "-A")
        sh(root, "git", "commit", "-qm", "beta")
        ws(root, "close", "-w", "beta", "--done", "core/login", "-y")
        sh(root, "git", "add", "-A")
        sh(root, "git", "commit", "-qm", "close beta")
        WsSettings.getInstance().wsCommand = branchCli
        open(root)
        val epics = EpicsPanel(project, Disposer.newDisposable(testRootDisposable, "epics"))
        assertTrue(waitFor(30_000) { epics.drawn != null && epics.selectRef("core/other") })
        return root to epics
    }

    /** What the Epics tab hands the Epic group: its selected item and the revisions it drew. */
    private fun epicContext(epics: EpicsPanel) = SimpleDataContext.builder().add(CommonDataKeys.PROJECT, project)
        .apply { epics.selected()?.let { add(EPIC_ITEM, it) } }.apply { epics.drawn?.let { add(EPIC_DRAWN, it) } }.build()

    private fun epicEvent(name: String, epics: EpicsPanel) = TestActionEvent.createTestEvent(action(name), epicContext(epics))

    private fun epicEnabled(epics: EpicsPanel): List<String> = epicWrites.filter { name ->
        epicEvent(name, epics).also { action(name).update(it) }.presentation.let { it.isEnabled && it.isVisible }
    }

    private fun performEpic(name: String, epics: EpicsPanel) {
        val e = epicEvent(name, epics)
        action(name).update(e)
        assertTrue("$name is offered", e.presentation.isEnabled)
        action(name).actionPerformed(e)
    }

    /** Whether any `ws act` ran through the service. */
    private fun acted(): Boolean = calls.any { it.contains("act") }

    /** EV-09 C1: a done feature offers no status; a proposed one offers exactly its row's statusChoices. */
    fun testSetStatusIsOffOnADoneFeatureAndOffersExactlyTheRowsChoicesOnAProposedOne() {
        val (_, epics) = epicSample()
        assertTrue(epics.selectRef("core/login"))
        val done = epics.selected() as Feature
        assertEquals("done", done.status)
        assertEquals(listOf<String>(), done.statusChoices)
        assertFalse(epicEnabled(epics).contains("SetEpicStatus"))
        // Called anyway, it offers nothing and never reaches act.
        action("SetEpicStatus").actionPerformed(epicEvent("SetEpicStatus", epics))
        assertEquals(listOf<List<String>>(), chosen.toList())
        assertEquals(listOf(Text.escaped("epic-status isn't offered here.")), notes.map { it.content })

        assertTrue(epics.selectRef("core/other"))
        val proposed = epics.selected() as Feature
        assertEquals("proposed", proposed.status)
        assertTrue(proposed.statusChoices.toString(), proposed.statusChoices.isNotEmpty() && "done" !in proposed.statusChoices)
        assertTrue(epicEnabled(epics).contains("SetEpicStatus"))
        performEpic("SetEpicStatus", epics)
        assertEquals(listOf(proposed.statusChoices), chosen.toList())
        assertEquals(listOf<String>(), asked.toList())
        assertFalse(acted())
    }

    /** EV-09 C2: a confirmed New Feature is one `ws act epic-new` commit, and the tab shows it as proposed. */
    fun testAConfirmedNewFeatureIsOneEpicNewCommitAndTheTabShowsItProposed() {
        val (root, epics) = epicSample()
        assertTrue(epics.selectRef("core"))
        assertTrue(epicEnabled(epics).containsAll(listOf("NewEpic", "NewFeature")))
        val questions = CopyOnWriteArrayList<String>()
        val answers = ArrayDeque(listOf("api", "API", "-Serves <b>the</b> core"))
        TestDialogManager.setTestInputDialog(TestInputDialog { q -> questions += q; answers.removeFirst() })
        val before = head(root)
        performEpic("NewFeature", epics)
        assertEquals(3, questions.size)
        assertEquals(listOf(Text.lines(listOf("This commits \"epic core/api: epic-new\" on main.", "Title: API",
                                              "Summary: -Serves <b>the</b> core"))), asked.toList())
        assertTrue("no act notification", waitFor(30_000) { notes.isNotEmpty() })
        assertEquals(notes.map { it.content }.toString(), listOf(NotificationType.INFORMATION), notes.map { it.type })
        assertEquals("epic core/api: epic-new (ws act)", subject(root))
        assertEquals(before, sh(root, "git", "rev-parse", "HEAD~1").trim())
        assertEquals("", sh(root, "git", "status", "--porcelain").trim())
        // The argv went as given: the title and summary each one element, the summary's `-` kept.
        val argv = calls.single { it.contains("act") }
        assertTrue(argv.toString(), argv.containsAll(listOf("epic-new", "--ref", "core/api", "--title=API", "--summary=-Serves <b>the</b> core")))
        assertTrue("the tab shows core/api", waitFor(30_000) { epics.selectRef("core/api") })
        val made = epics.selected() as Feature
        assertEquals("proposed", made.status)
        assertEquals("API", made.title)
        assertEquals("-Serves <b>the</b> core", made.summary)
    }

    /** EV-09 C3: cancelling a question, a choice or the confirm runs nothing. */
    fun testCancellingAnInputDialogOrAChoiceRunsNothing() {
        val (root, epics) = epicSample()
        val before = head(root)
        // New Epic, cancelled at its first question.
        val questions = CopyOnWriteArrayList<String>()
        TestDialogManager.setTestInputDialog(TestInputDialog { q -> questions += q; null })
        performEpic("NewEpic", epics)
        assertEquals(1, questions.size)
        // New Feature, cancelled at its second.
        assertTrue(epics.selectRef("core"))
        questions.clear()
        TestDialogManager.setTestInputDialog(TestInputDialog { q -> questions += q; if (questions.size == 1) "api" else null })
        performEpic("NewFeature", epics)
        assertEquals(2, questions.size)
        // Link and Set Status, their choice lists closed without a pick.
        assertTrue(epics.selectRef("core/other"))
        pick = { null }
        performEpic("Link", epics)
        performEpic("SetEpicStatus", epics)
        assertEquals(2, chosen.size)
        assertEquals(listOf<String>(), asked.toList())
        // A pick, then Cancel at the confirm.
        pick = { it.first() }
        TestDialogManager.setTestDialog(TestDialog { message -> asked += message; Messages.CANCEL }, testRootDisposable)
        performEpic("Link", epics)
        assertEquals(1, asked.size)
        PlatformTestUtil.dispatchAllEventsInIdeEventQueue()
        Thread.sleep(500)
        assertFalse(calls.toString(), acted())
        assertEquals(listOf<String>(), notes.map { it.content })
        assertEquals(before, head(root))
    }

    /** EV-09 C4: a link confirmed after epics.json changed from a shell is refused as stale, and HEAD stays. */
    fun testALinkConfirmedAfterTheEpicsIndexChangedFromAShellIsRefusedAsStale() {
        val (root, epics) = epicSample()
        val item = epics.selected() as Feature
        assertEquals("core/other", item.ref)
        assertTrue(item.linkable.toString(), "alpha" in item.linkable)
        pick = { "alpha" }
        var before = ""
        // While the confirm is open, another hand adds a feature and commits it.
        TestDialogManager.setTestDialog(TestDialog { message ->
            asked += message
            ws(root, "epic", "new", "core/extra", "--title", "Extra", "--summary", "more")
            sh(root, "git", "add", "-A")
            sh(root, "git", "commit", "-qm", "extra")
            before = head(root)
            Messages.OK
        }, testRootDisposable)
        performEpic("Link", epics)
        assertEquals(listOf(item.linkable), chosen.toList())
        assertEquals(listOf(Text.lines(listOf("This commits \"epic core/other: link alpha\" on main."))), asked.toList())
        assertTrue("no act notification", waitFor(30_000) { notes.isNotEmpty() })
        val note = notes.single()
        assertEquals(NotificationType.ERROR, note.type)
        assertTrue(note.content, note.content.contains(Text.escaped("stale view: the epics index changed")))
        assertEquals(before, head(root))
        assertEquals("extra", subject(root))
        // The tab then redraws from a new snapshot, and the confirm would now say it moved.
        assertTrue(waitFor(30_000) { epics.selectRef("core/extra") })
    }
}
