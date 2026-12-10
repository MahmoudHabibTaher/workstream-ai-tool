// Which writes and launches a node offers, and what the confirm and the launch say, ported from
// ui/vscode/src/logic/actions.ts and launch.ts. The snapshot decides what is offered: a row's
// `actions`, a finding's `actions` and a row's `launches`. Nothing here holds act's status rule or
// a prompt's text, and `ws act` still decides when a write runs.
package dev.workstream.jetbrains.logic

const val AGENT_SETTING = "Settings | Tools | Workstreams | Agent command"

/** The writes the plugin can ask `ws act` for, in the order a menu shows them. */
val WRITES = listOf("pause", "resume", "sync", "unclaim")

/** One write a finding offers, for a workstream and maybe one of its tasks. */
data class Offer(val action: String, val workstream: String, val task: String? = null)

/** One launch a row offers: its kind, its finished prompt and what it asks the person first. */
data class LaunchOffer(val kind: String, val prompt: String, val ask: String? = null)

private fun offered(found: List<String>): List<String> = WRITES.filter { it in found }

/** A row's writes: its own `actions`, and any a finding offers for the whole row. */
fun rowWrites(row: Row, health: List<Finding>): List<String> =
    offered(row.actions + health.flatMap { it.actions }.filter { it.workstream == row.id && it.task == null }.map { it.action })

/** A task's writes: only what a finding offers for that task, `unclaim` on a stale claim today. */
fun taskWrites(health: List<Finding>, ws: String, task: String): List<String> =
    offered(health.flatMap { it.actions }.filter { it.workstream == ws && it.task == task }.map { it.action })

/** The writes a node offers; only workstream, task and finding nodes offer any. */
fun writesOf(node: Any?): List<String> = when (node) {
    is WorkstreamNode -> node.writes
    is TaskNode -> node.writes
    is FindingNode -> node.writes
    else -> listOf()
}

/** The launch of `kind` a node offers: only a workstream's row offers launches. */
fun launchOf(node: Any?, kind: String): LaunchOffer? = (node as? WorkstreamNode)?.row?.launches?.firstOrNull { it.kind == kind }

/** The workstream a write on this node is for, and the confirm it sends; null where none is offered. */
fun targetOf(node: Any?, action: String): Pair<String, Confirm>? {
    if (action !in writesOf(node)) return null
    return when (node) {
        is WorkstreamNode -> node.row.id to Confirm(action)
        is TaskNode -> node.ws to Confirm(action, node.task.id)
        is FindingNode -> offerOf(node.finding, action)?.let { it.workstream to Confirm(action, it.task) }
        else -> null
    }
}

/** The revisions of the snapshot a node was drawn from: what its write expects. */
fun pinnedOf(node: Any?): Revisions? = when (node) {
    is WorkstreamNode -> node.revisions
    is TaskNode -> node.revisions
    is FindingNode -> node.revisions
    else -> null
}

fun commitLine(ws: String, action: String, task: String?): String = "$ws: $action${if (task != null) " $task" else ""}"

/**
 * Whether what the person saw is behind the latest snapshot the plugin holds: the write will then
 * be refused, and the confirm says so before they answer.
 */
fun moved(pinned: Revisions, latest: Revisions?, ws: String): Boolean {
    if (latest == null) return false
    return latest.registry != pinned.registry || latest.tasks[ws] != pinned.tasks[ws]
}

data class ConfirmText(val title: String, val lines: List<String>)

fun confirmText(ws: String, action: String, task: String?, branch: String, behind: Boolean): ConfirmText {
    val lines = mutableListOf("This commits \"${commitLine(ws, action, task)}\" on $branch.")
    if (behind) lines += "This has changed since the tree drew it, so the write will be refused."
    return ConfirmText("${action.replaceFirstChar { it.uppercase() }} ${task ?: ws}?", lines)
}

// --- the Epic group (D-VIEWS): its own targeting, a ref and text, never in WRITES (plan T11) ---

/** The Epic group's writes, in menu order. */
const val NEW_EPIC = "new-epic"
const val NEW_FEATURE = "new-feature"
const val SET_STATUS = "epic-status"
const val LINK = "link"
const val UNLINK = "unlink"
val EPIC_WRITES = listOf(NEW_EPIC, NEW_FEATURE, SET_STATUS, LINK, UNLINK)

/** The choices a write offers on this item, exactly as its row printed them; null for a write that takes text. */
fun epicChoices(item: EpicItem?, write: String): List<String>? = when (write) {
    SET_STATUS -> item?.statusChoices ?: listOf()
    LINK -> item?.linkable ?: listOf()
    UNLINK -> item?.unlinkable ?: listOf()
    else -> null
}

/**
 * Whether the Epics tab, drawn from a snapshot with these revisions, offers this write on the
 * selected item. The snapshot carries no offer for a new ref, so New Epic is on wherever the tab
 * is and New Feature on any epic, and `ws act` decides; the others need a choice the row printed.
 */
fun epicOffered(item: EpicItem?, drawn: Revisions?, write: String): Boolean {
    if (drawn == null) return false
    return when (write) {
        NEW_EPIC -> true
        NEW_FEATURE -> item is Epic
        else -> !epicChoices(item, write).isNullOrEmpty()
    }
}

/** What act commits, without its ` (ws act)` tail, as commitLine is for a workstream's write. */
fun epicCommitLine(confirm: EpicConfirm): String {
    val detail = if (confirm.action == SET_STATUS) confirm.status else confirm.ws
    return "epic ${confirm.ref}: ${confirm.action}${if (detail != null) " $detail" else ""}"
}

/** Whether the tab is behind the latest snapshot: its registry or epics index moved, so act will refuse. */
fun epicMoved(pinned: Revisions, latest: Revisions?): Boolean {
    if (latest == null) return false
    return latest.registry != pinned.registry || latest.epics != pinned.epics
}

fun epicConfirmText(confirm: EpicConfirm, branch: String, behind: Boolean): ConfirmText {
    val lines = mutableListOf("This commits \"${epicCommitLine(confirm)}\" on $branch.")
    if (confirm.title != null) lines += "Title: ${confirm.title}"
    if (confirm.summary != null) lines += "Summary: ${confirm.summary}"
    if (behind) lines += "This has changed since the tab drew it, so the write will be refused."
    val title = when (confirm.action) {
        "epic-new" -> "Create ${confirm.ref}?"
        SET_STATUS -> "Set ${confirm.ref} to ${confirm.status}?"
        LINK -> "Link ${confirm.ws} to ${confirm.ref}?"
        UNLINK -> "Unlink ${confirm.ws} from ${confirm.ref}?"
        else -> "${confirm.action} ${confirm.ref}?"
    }
    return ConfirmText(title, lines)
}

/** The snapshot's `idRule` (D-IDRULE): the pattern an id must match, and the rule in words. */
data class IdRule(val pattern: String, val text: String)

/**
 * The rule's words when the trimmed `answer` breaks it, else null. No rule, or a pattern this
 * JVM can't read, checks nothing, so `ws act` alone judges as before (plan T5).
 */
fun idRefusal(rule: IdRule?, answer: String): String? {
    if (rule == null) return null
    val re = try { Regex(rule.pattern) } catch (_: IllegalArgumentException) { return null }
    return if (re.containsMatchIn(answer.trim())) null else rule.text
}

/**
 * The questions a new epic or feature asks, in order: its id, title and summary. The id question
 * states the snapshot's rule in its own words when there is one.
 */
fun newRefQuestions(epic: String?, rule: IdRule? = null): List<String> {
    val what = if (epic == null) "epic" else "feature of $epic"
    return listOf(
        "The new $what's id${if (epic == null) "" else "; its ref is $epic/<id>"}.${if (rule == null) "" else " The rule: ${rule.text}."}",
        "The new $what's title.",
        "The new $what's summary: one or two sentences on the outcome.",
    )
}

/**
 * A successful act's stdout split as D-WARN has it: the first line is the result and each later
 * non-blank line is a warning, such as the placeholder warning after a move to planned.
 */
fun actedLines(stdout: String): Pair<String, List<String>> {
    val lines = stdout.trim().lines()
    return lines.first() to lines.drop(1).map { it.trim() }.filter { it.isNotEmpty() }
}

fun launchTitle(kind: String, ws: String): String = "${kind.replaceFirstChar { it.uppercase() }} $ws"

/** The question a launch asks first, by the field its offer names. */
fun askLine(ask: String, title: String): String = "Give the $ask for $title. The prompt ends with it."

/** The prompt to send: the offer's own, with the person's answer appended when it asked one. */
fun promptOf(offer: LaunchOffer, answer: String?): String = if (offer.ask != null) offer.prompt + (answer ?: "") else offer.prompt

/**
 * The agent's argv with the prompt as its last argument, started as the Terminal tab's own
 * process, so no shell parses the prompt. Null when no agent command is set.
 */
fun terminalArgv(agent: List<String>, prompt: String): List<String>? {
    if (agent.isEmpty() || agent[0].isBlank()) return null
    return agent + prompt
}

/** The shells whose `-c 'exec "$@"' name args...` runs args as given; others aren't wrapped. */
private val POSIX_SHELLS = setOf("sh", "bash", "zsh", "ksh", "dash")

/**
 * The process a Terminal tab runs for `argv`: the person's login, interactive shell exec'ing it,
 * so the PATH, version managers and aliases their own Terminal tabs see apply to the agent too
 * (D037: an IDE started from the Dock has no `~/.zshrc` PATH, so a bare agent name wasn't found).
 * The arguments go to the shell as `"$@"`, so no shell parses the prompt. With no shell, or one
 * whose `-c` doesn't take `"$@"` (fish, nu, Windows), `argv` runs as it is.
 */
fun shellArgv(shell: String?, argv: List<String>): List<String> {
    val name = shell?.substringAfterLast('/')?.takeIf { shell.startsWith("/") } ?: return argv
    if (name !in POSIX_SHELLS) return argv
    return listOf(shell, "-l", "-i", "-c", "exec \"\$@\"", "ws-launch") + argv
}

fun terminalLine(argv: List<String>, title: String): String = "Started ${argv[0]} in a Terminal tab: $title"

/** Why a launch went to the clipboard, named so the person knows what to change. */
fun clipboardLine(title: String, prompt: String, terminal: Boolean, agentSet: Boolean): String {
    val why = when {
        !agentSet -> "no agent command is set. Set $AGENT_SETTING to start the agent in a Terminal tab instead."
        !terminal -> "the Terminal plugin is not enabled, so $AGENT_SETTING can't start a tab. Enable it to start the agent instead."
        else -> "the Terminal did not start the agent ($AGENT_SETTING)."
    }
    return "Copied the $title prompt to the clipboard, because $why Prompt: $prompt"
}
