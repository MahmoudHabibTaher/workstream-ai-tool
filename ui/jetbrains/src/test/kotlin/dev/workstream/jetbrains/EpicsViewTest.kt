// The Epics tab in a headless IDE, on a sample project the branch's CLI builds: the tree of epics
// and features, a done feature's detail naming its implementer, Open Spec opening the spec, and
// the empty state when the snapshot lists no epics (EV-08 C2, C3, C4).
package dev.workstream.jetbrains

import com.intellij.openapi.actionSystem.impl.SimpleDataContext
import com.intellij.openapi.fileEditor.FileEditorManager
import com.intellij.openapi.fileEditor.ex.FileEditorManagerEx
import com.intellij.openapi.util.Disposer
import com.intellij.testFramework.TestActionEvent
import com.intellij.ui.SimpleColoredComponent
import dev.workstream.jetbrains.logic.EpicItem
import dev.workstream.jetbrains.logic.Feature
import dev.workstream.jetbrains.logic.HOW_TO_START_AN_EPIC
import java.io.File

class EpicsViewTest : SampleTestCase() {
    override fun tearDown() {
        try {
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
}
