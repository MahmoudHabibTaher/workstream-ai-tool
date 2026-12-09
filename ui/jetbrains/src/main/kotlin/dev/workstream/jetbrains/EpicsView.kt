// The Workstreams tool window's Epics tab (D-VIEWS, 0019's master-detail): the snapshot's epics and
// their features as a tree on the left, and the selected ref's detail on the right: its shown and
// stored status, summary, spec, linked workstreams and, for a feature, who implemented it. Open
// Spec opens the ref's spec in the editor. It arranges what Workstreams holds, which holds only
// what the CLI printed, and decides nothing. Tree rows are appended as text through
// ColoredTreeCellRenderer and the detail sits in a read-only JBTextArea, so repo text never reads
// as markup (plan T13).
package dev.workstream.jetbrains

import com.intellij.icons.AllIcons
import com.intellij.notification.NotificationType
import com.intellij.openapi.Disposable
import com.intellij.openapi.actionSystem.ActionManager
import com.intellij.openapi.actionSystem.ActionUpdateThread
import com.intellij.openapi.actionSystem.AnAction
import com.intellij.openapi.actionSystem.AnActionEvent
import com.intellij.openapi.actionSystem.DataSink
import com.intellij.openapi.actionSystem.DefaultActionGroup
import com.intellij.openapi.application.ApplicationManager
import com.intellij.openapi.fileEditor.OpenFileDescriptor
import com.intellij.openapi.project.DumbAware
import com.intellij.openapi.project.Project
import com.intellij.openapi.ui.SimpleToolWindowPanel
import com.intellij.openapi.vfs.LocalFileSystem
import com.intellij.openapi.vfs.VirtualFile
import com.intellij.ui.ColoredTreeCellRenderer
import com.intellij.ui.DoubleClickListener
import com.intellij.ui.OnePixelSplitter
import com.intellij.ui.PopupHandler
import com.intellij.ui.ScrollPaneFactory
import com.intellij.ui.SimpleTextAttributes
import com.intellij.ui.components.JBTextArea
import com.intellij.ui.treeStructure.Tree
import com.intellij.util.ui.JBUI
import com.intellij.util.ui.tree.TreeUtil
import dev.workstream.jetbrains.logic.EpicItem
import dev.workstream.jetbrains.logic.HOW_TO_START_AN_EPIC
import dev.workstream.jetbrains.logic.Revisions
import dev.workstream.jetbrains.logic.epicDetail
import dev.workstream.jetbrains.logic.epicLabel
import dev.workstream.jetbrains.logic.epicStatusLine
import dev.workstream.jetbrains.logic.filePath
import java.awt.event.MouseEvent
import javax.swing.JTree
import javax.swing.tree.DefaultMutableTreeNode
import javax.swing.tree.DefaultTreeModel
import javax.swing.tree.TreePath
import javax.swing.tree.TreeSelectionModel

const val EPICS_TAB = "Epics"
/** The Epic group (D-VIEWS), the tab's writes: on its toolbar, its tree's popup and under Tools > Workstreams. */
const val EPIC_GROUP = "Workstreams.EpicGroup"

/** An epic or feature row: its label, then its shown status (and the stored one when it differs). */
class EpicsRenderer : ColoredTreeCellRenderer() {
    override fun customizeCellRenderer(tree: JTree, value: Any?, selected: Boolean, expanded: Boolean, leaf: Boolean, row: Int, hasFocus: Boolean) {
        val item = TreeUtil.getUserObject(value) as? EpicItem ?: return
        append(epicLabel(item), SimpleTextAttributes.REGULAR_ATTRIBUTES)
        append("  ${epicStatusLine(item)}", SimpleTextAttributes.GRAYED_ATTRIBUTES)
        icon = statusIcon(item.status ?: "")
    }
}

class EpicsPanel(private val project: Project, parent: Disposable) : SimpleToolWindowPanel(true, true) {
    val model = DefaultTreeModel(DefaultMutableTreeNode())
    val tree = Tree(model)
    val detail = JBTextArea().apply {
        isEditable = false
        lineWrap = true
        wrapStyleWord = true
        border = JBUI.Borders.empty(6)
    }
    private var rebuilding = false

    /** The revisions of the snapshot the tree was last drawn from: what the Epic group's writes expect. */
    @Volatile
    var drawn: Revisions? = null
        private set

    init {
        tree.isRootVisible = false
        tree.showsRootHandles = true
        tree.cellRenderer = EpicsRenderer()
        tree.selectionModel.selectionMode = TreeSelectionModel.SINGLE_TREE_SELECTION
        tree.addTreeSelectionListener { if (!rebuilding) drawDetail() }
        object : DoubleClickListener() {
            override fun onDoubleClick(event: MouseEvent): Boolean = selected()?.let { openSpec(it); true } ?: false
        }.installOn(tree)

        val split = OnePixelSplitter(false, "Workstreams.Epics.Proportion", 0.4f)
        split.firstComponent = ScrollPaneFactory.createScrollPane(tree, true)
        split.secondComponent = ScrollPaneFactory.createScrollPane(detail, true)

        val manager = ActionManager.getInstance()
        val actions = DefaultActionGroup(RefreshAction(), OpenSpecAction())
        actions.addSeparator()
        manager.getAction(EPIC_GROUP)?.let(actions::add)
        val toolbar = manager.createActionToolbar("WorkstreamsEpics", actions, true)
        PopupHandler.installPopupMenu(tree, EPIC_GROUP, "WorkstreamsEpicsPopup")
        toolbar.targetComponent = this
        setToolbar(toolbar.component)
        setContent(split)
        project.messageBus.connect(parent).subscribe(Workstreams.CHANGED, Workstreams.Changed {
            ApplicationManager.getApplication().invokeLater({ reload() }, { project.isDisposed })
        })
        reload()
    }

    fun selected(): EpicItem? = TreeUtil.getUserObject(tree.selectionPath?.lastPathComponent) as? EpicItem

    override fun uiDataSnapshot(sink: DataSink) {
        super.uiDataSnapshot(sink)
        drawn?.let { sink[EPIC_DRAWN] = it }
        selected()?.let { sink[EPIC_ITEM] = it }
    }

    /** Draws the tree from the snapshot, every epic expanded, keeping the selection by ref. */
    fun reload() {
        val ws = Workstreams.of(project)
        val snap = ws.snapshot
        val epics = if (snap == null) listOf() else Snapshots.epics(snap)
        val keep = selected()?.ref
        val root = DefaultMutableTreeNode()
        for (epic in epics) {
            val node = DefaultMutableTreeNode(epic)
            epic.features.forEach { node.add(DefaultMutableTreeNode(it)) }
            root.add(node)
        }
        rebuilding = true
        try {
            drawn = snap?.let(Snapshots::revisions)
            model.setRoot(root)
            TreeUtil.expandAll(tree)
            val at = keep?.let(::pathOf)
            if (at != null) tree.selectionPath = at else tree.clearSelection()
        } finally {
            rebuilding = false
        }
        val error = ws.error
        when {
            error != null -> tree.emptyText.setText(error, SimpleTextAttributes.ERROR_ATTRIBUTES)
            else -> {
                tree.emptyText.setText("No epics")
                tree.emptyText.appendLine(HOW_TO_START_AN_EPIC)
            }
        }
        drawDetail()
    }

    private fun pathOf(ref: String): TreePath? {
        val root = model.root as DefaultMutableTreeNode
        val found = root.depthFirstEnumeration().toList().filterIsInstance<DefaultMutableTreeNode>()
            .firstOrNull { (it.userObject as? EpicItem)?.ref == ref } ?: return null
        return TreePath(found.path)
    }

    /** Selects the epic or feature with this ref; false when the tree doesn't hold it. */
    fun selectRef(ref: String): Boolean {
        val path = pathOf(ref) ?: return false
        tree.selectionPath = path
        return true
    }

    private fun drawDetail() {
        detail.text = selected()?.let { epicDetail(it).joinToString("\n") } ?: ""
        detail.caretPosition = 0
    }

    /** Opens the item's spec, under the snapshot's repo root, in the editor; null when there is none. */
    fun openSpec(item: EpicItem): VirtualFile? {
        val spec = item.spec?.ifEmpty { null } ?: return null
        val root = Workstreams.of(project).snapshot?.let(Snapshots::repoRoot)
        val path = filePath(root, spec)
        val fs = LocalFileSystem.getInstance()
        val file = fs.findFileByPath(path) ?: fs.refreshAndFindFileByPath(path)
        if (file == null) {
            Text.notify(project, "$spec does not exist.", NotificationType.WARNING)
            return null
        }
        OpenFileDescriptor(project, file).navigate(true)
        return file
    }

    /** Opens the selected epic's or feature's spec. */
    inner class OpenSpecAction : AnAction("Open Spec", "Open the selected epic's or feature's spec", AllIcons.Actions.EditSource), DumbAware {
        override fun getActionUpdateThread() = ActionUpdateThread.EDT
        override fun update(e: AnActionEvent) {
            e.presentation.isEnabled = !selected()?.spec.isNullOrEmpty()
        }
        override fun actionPerformed(e: AnActionEvent) {
            selected()?.let(::openSpec)
        }
    }
}
