// The Epics tab in a headless IDE, on a sample project the branch's CLI builds: the tree of epics
// and features, a done feature's detail naming its implementer, Open Spec opening the spec, and
// the empty state when the snapshot lists no epics (EV-08 C2, C3, C4); New Feature's id question
// with the snapshot's id rule, and a two-line act's warning (EF-07 C1, C2, C3).
package dev.workstream.jetbrains

import com.google.gson.JsonParser
import com.intellij.notification.NotificationType
import com.intellij.openapi.actionSystem.ActionManager
import com.intellij.openapi.actionSystem.CommonDataKeys
import com.intellij.openapi.actionSystem.impl.SimpleDataContext
import com.intellij.openapi.fileEditor.FileEditorManager
import com.intellij.openapi.fileEditor.ex.FileEditorManagerEx
import com.intellij.openapi.ui.InputValidator
import com.intellij.openapi.ui.Messages
import com.intellij.openapi.ui.TestDialog
import com.intellij.openapi.ui.TestDialogManager
import com.intellij.openapi.ui.TestInputDialog
import com.intellij.openapi.util.Disposer
import com.intellij.testFramework.PlatformTestUtil
import com.intellij.testFramework.TestActionEvent
import com.intellij.ui.SimpleColoredComponent
import dev.workstream.jetbrains.logic.EpicItem
import dev.workstream.jetbrains.logic.Feature
import dev.workstream.jetbrains.logic.HOW_TO_START_AN_EPIC
import dev.workstream.jetbrains.logic.IdRule
import dev.workstream.jetbrains.logic.Ran
import dev.workstream.jetbrains.logic.Run
import java.io.File
import java.util.concurrent.CopyOnWriteArrayList

class EpicsViewTest : SampleTestCase() {
    override fun tearDown() {
        try {
            TestDialogManager.setTestInputDialog(TestInputDialog.DEFAULT)
            FileEditorManagerEx.getInstanceEx(project).closeAllFiles()
        } finally {
            super.tearDown()
        }
    }

    private fun panel(): EpicsPanel = EpicsPanel(project, Disposer.newDisposable(testRootDisposable, "epics"))

    /**
     * The sample, plus epic `core` with features `login` and `other`, and `beta`, linked to
     * core/login and closed with it done. Returns the root and the close record's commit.
     */
    private fun epicProject(): Pair<File, String> {
        val root = sampleProject()
        ws(root, "epic", "new", "core", "--title", "Core", "--summary", "The core")
        ws(root, "epic", "new", "core/login", "--title", "Login", "--summary", "Log in")
        ws(root, "epic", "new", "core/other", "--title", "Other", "--summary", "Another")
        sh(root, "git", "add", "-A")
        sh(root, "git", "commit", "-qm", "epics")
        val base = sh(root, "git", "rev-parse", "--short", "HEAD").trim()
        ws(root, "new", "beta", "--title", "Beta", "--summary", "s", "--base", base, "--feature", "core/login")
        sh(root, "git", "add", "-A")
        sh(root, "git", "commit", "-qm", "beta")
        val commit = sh(root, "git", "rev-parse", "HEAD").trim()
        ws(root, "close", "-w", "beta", "--done", "core/login", "-y")
        sh(root, "git", "add", "-A")
        sh(root, "git", "commit", "-qm", "close beta")
        WsSettings.getInstance().wsCommand = branchCli
        open(root)
        return root to commit
    }

    private fun drawn(panel: EpicsPanel): List<String> = (0 until panel.tree.rowCount).map { i ->
        val value = panel.tree.getPathForRow(i).lastPathComponent
        val r = panel.tree.cellRenderer.getTreeCellRendererComponent(panel.tree, value, false, true, panel.tree.model.isLeaf(value), i, false) as EpicsRenderer
        "  ".repeat(panel.tree.getPathForRow(i).pathCount - 2) + r.getCharSequence(false).toString()
    }

    fun testSelectingADoneFeatureShowsItsDetailWithImplementedBy() {
        val (_, commit) = epicProject()
        val panel = panel()
        assertEquals(listOf("core: Core  proposed", "  login: Login  done", "  other: Other  proposed"), drawn(panel))
        assertTrue(panel.selectRef("core/login"))
        val item = panel.selected() as Feature
        assertEquals("core/login", item.ref)
        val lines = panel.detail.text.lines()
        println("epic detail: $lines")
        assertEquals(listOf(
            "core/login: Login",
            "Status: done · stored done",
            "Log in",
            "Spec: epics/core/login.md",
            "Workstreams: beta",
            "Implemented by beta ($commit)",
        ), lines)
        // A feature with no implementer says nothing of one.
        assertTrue(panel.selectRef("core/other"))
        assertFalse(panel.detail.text.contains("Implemented by"))
        // The selection is kept by ref across a reload.
        panel.reload()
        assertEquals("core/other", panel.selected()?.ref)
    }

    fun testOpenSpecOnAFeatureOpensItsSpecInTheEditor() {
        val (root, _) = epicProject()
        val panel = panel()
        assertTrue(panel.selectRef("core/login"))
        val action = panel.OpenSpecAction()
        val e = TestActionEvent.createTestEvent(action, SimpleDataContext.getProjectContext(project))
        action.update(e)
        assertTrue(e.presentation.isEnabled)
        action.actionPerformed(e)
        assertEquals(listOf(root.resolve("epics").resolve("core").resolve("login.md").path),
                     FileEditorManager.getInstance(project).selectedFiles.map { it.path })
        // Nothing selected, nothing to open.
        panel.tree.clearSelection()
        val none = TestActionEvent.createTestEvent(action, SimpleDataContext.getProjectContext(project))
        action.update(none)
        assertFalse(none.presentation.isEnabled)
    }

    fun testASnapshotWithNoEpicsShowsTheEmptyState() {
        val root = sampleProject()
        WsSettings.getInstance().wsCommand = branchCli
        open(root)
        assertNotNull(Workstreams.of(project).snapshot)
        assertEquals(listOf<EpicItem>(), Snapshots.epics(Workstreams.of(project).snapshot!!))
        val panel = panel()
        assertEquals(0, panel.tree.rowCount)
        val empty = panel.tree.emptyText.wrappedFragmentsIterable
            .map { (it as SimpleColoredComponent).getCharSequence(false).toString() }.filter { it.isNotEmpty() }
        assertEquals(listOf("No epics", HOW_TO_START_AN_EPIC), empty)
        assertEquals("", panel.detail.text)
    }

    /** The questions New Feature asked, and whether each dialog's own validator took its answer. */
    private val questions = CopyOnWriteArrayList<String>()
    private val valid = CopyOnWriteArrayList<Boolean>()

    /**
     * Answers each question in turn, as a person would: the dialog's validator judges the answer,
     * and one it refuses can't be confirmed, so the person cancels (null). Unlike
     * TestInputDialog.DEFAULT, this runs the validator the plugin passed.
     */
    private fun answering(vararg answers: String?) {
        val queue = ArrayDeque(answers.toList())
        TestDialogManager.setTestInputDialog(object : TestInputDialog {
            override fun show(message: String): String? = show(message, null)
            override fun show(message: String, validator: InputValidator?): String? {
                questions += message
                val answer = queue.removeFirstOrNull() ?: return null
                val ok = validator?.checkInput(answer) ?: true
                valid += ok
                return if (ok && validator?.canClose(answer) != false) answer else null
            }
        })
    }

    /** New Feature on epic `core`, from the Epics tab's selection and drawn revisions. */
    private fun newFeature(panel: EpicsPanel) {
        assertTrue(panel.selectRef("core"))
        val action = ActionManager.getInstance().getAction("Workstreams.NewFeature")!!
        val context = SimpleDataContext.builder().add(CommonDataKeys.PROJECT, project)
            .add(EPIC_ITEM, panel.selected()!!).add(EPIC_DRAWN, panel.drawn!!).build()
        val e = TestActionEvent.createTestEvent(action, context)
        action.update(e)
        assertTrue("New Feature is offered", e.presentation.isEnabled)
        action.actionPerformed(e)
    }

    private fun acted(): Boolean = calls.any { it.contains("act") }

    /** EF-07 C1: the id question states the snapshot's rule, and 'My feature' is refused before the title. */
    fun testTheIdQuestionStatesTheRuleAndRefusesABadIdBeforeTheTitle() {
        epicProject()
        val rule = Snapshots.idRule(Workstreams.of(project).snapshot!!)
        assertEquals(IdRule("^[a-z][a-z0-9_-]*$", "ids are lower-case letters, digits, - or _, starting with a letter"), rule)
        val panel = panel()
        answering("My feature", "Title", "Summary")
        newFeature(panel)
        println("id question: $questions")
        assertEquals(1, questions.size)
        assertTrue(questions[0], questions[0].contains(Text.escaped(rule!!.text)))
        assertEquals(listOf(false), valid.toList())
        // A good id the same dialog takes, with spaces around it trimmed, goes on to the title.
        questions.clear()
        valid.clear()
        answering("  my-feature ", null)
        newFeature(panel)
        assertEquals(2, questions.size)
        assertEquals(listOf(true), valid.toList())
        assertFalse(calls.toString(), acted())
    }

    /** EF-07 C2: a snapshot without idRule asks as before, and any non-empty id is taken. */
    fun testASnapshotWithoutAnIdRuleTakesAnyNonEmptyId() {
        Workstreams.of(project).run = Run { argv, cwd ->
            calls += argv
            val ran = ProcessRun.run(argv, cwd)
            if ("snapshot" !in argv || ran.exitCode != 0) ran
            else ran.copy(stdout = JsonParser.parseString(ran.stdout).asJsonObject.apply { remove("idRule") }.toString())
        }
        epicProject()
        assertNull(Snapshots.idRule(Workstreams.of(project).snapshot!!))
        val panel = panel()
        answering("My feature", null)
        newFeature(panel)
        assertEquals(2, questions.size)
        assertEquals(Text.html("The new feature of core's id; its ref is core/<id>."), questions[0])
        assertEquals(listOf(true), valid.toList())
        assertFalse(calls.toString(), acted())
    }

    /** EF-07 C3: an act answering two lines is an INFORMATION notification, then a WARNING one. */
    fun testATwoLineActIsAnInformationThenAWarningNotification() {
        Workstreams.of(project).run = Run { argv, cwd ->
            calls += argv
            if ("act" in argv) Ran(0, "epic core/api: epic-new\nwarning: core/api's spec still has placeholders\n", "")
            else ProcessRun.run(argv, cwd)
        }
        epicProject()
        val panel = panel()
        TestDialogManager.setTestDialog(TestDialog { Messages.OK }, testRootDisposable)
        answering("api", "API", "Serves the core")
        newFeature(panel)
        assertTrue("no act notifications", waitFor(30_000) { notes.size >= 2 })
        PlatformTestUtil.dispatchAllEventsInIdeEventQueue()
        assertTrue(calls.toString(), acted())
        assertEquals(listOf(NotificationType.INFORMATION to Text.escaped("epic core/api: epic-new"),
                            NotificationType.WARNING to Text.escaped("warning: core/api's spec still has placeholders")),
                     notes.map { it.type to it.content })
    }
}
