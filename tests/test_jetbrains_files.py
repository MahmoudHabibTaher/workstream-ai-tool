"""The JetBrains plugin in ui/jetbrains: its code names no project or agent and makes no markup
from repo text, its build targets platform 262, and the real CLI accepts every argv Cli.kt builds.

`make test-jetbrains` runs its Gradle tests, which need a JVM and the 262 platform, so they stay
local. These need neither, and they're what would notice a command the plugin calls changing shape.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from tests.helpers import WsTestCase, task
from workstream.snapshot import LAUNCH_PROMPTS

REPO = Path(__file__).resolve().parent.parent
PACKAGE = REPO / "ui" / "jetbrains"
SRC = PACKAGE / "src"
KOTLIN = SRC / "main" / "kotlin" / "dev" / "workstream" / "jetbrains"
CLI = KOTLIN / "Cli.kt"
TEXT = KOTLIN / "Text.kt"
FORBIDDEN = re.compile(
    r"\b(develop|subsonic|cargo|gradle|npm|manage_workstreams|python3"
    r"|dispatch-tasks|coordinate-workstream|claude|copilot|anthropic|openai|codex)\b"
    r"|\bworkstreams/", re.IGNORECASE)
# Swing reads `<html>` as markup and a notification's content is always HTML (plan T2): each of
# these takes text only through Text.kt's escaping helpers.
SINK = re.compile(
    r"<html>|wrapWith\(|HtmlChunk\.raw|HtmlBuilder|XmlStringUtil\.wrapInHtml|createNotification\("
    r"|Messages\.show|toolTipText\s*=|setToolTipText\(|\.comment\(|JEditorPane|HTMLEditorKit|JBCef"
    r"|text/html|getTooltipText\(\)|\.tooltip\s*=|setTooltip\(")
ESCAPED = re.compile(r"Text\.(html|escaped|tip)\(")
# The places that draw repo text: a tree, list or table cell goes through a Colored*CellRenderer's
# append, which never reads markup, and a tooltip through Text.tip.
WORKSTREAMS = KOTLIN / "WorkstreamsView.kt"
REVIEW = KOTLIN / "ReviewView.kt"
HEALTH = KOTLIN / "HealthView.kt"
STATUS = KOTLIN / "StatusWidget.kt"
LAUNCH = KOTLIN / "Launch.kt"
# The chat targets name their plugins' classes, so this is the one file allowed an agent's name (plan T1).
CHAT = KOTLIN / "ChatTargets.kt"
# createNewSession starts the agent as a Terminal tab's process (plan T7).
PROCESS = re.compile(r"GeneralCommandLine|ProcessBuilder|Runtime\.getRuntime|CapturingProcessHandler|OSProcessHandler"
                     r"|createNewSession|ProcessHandler|PtyProcess")


def sources() -> list[Path]:
    return sorted(p for p in SRC.rglob("*") if p.suffix in (".kt", ".xml"))


def lines(paths: list[Path]):
    for path in paths:
        for n, line in enumerate(path.read_text().splitlines(), 1):
            yield path, n, line


class NamesNoProjectTests(unittest.TestCase):
    def test_finds_the_sources(self) -> None:
        found = sources()
        self.assertNotIn(KOTLIN / "RegistryView.kt", found)
        for path in (CLI, TEXT, WORKSTREAMS, STATUS, KOTLIN / "logic" / "Model.kt", KOTLIN / "logic" / "Format.kt",
                     KOTLIN / "logic" / "Registry.kt", KOTLIN / "logic" / "Actions.kt", KOTLIN / "logic" / "Review.kt",
                     KOTLIN / "logic" / "Health.kt", HEALTH,
                     REVIEW, KOTLIN / "Reviews.kt", LAUNCH, CHAT, KOTLIN / "LaunchDialog.kt", KOTLIN / "WsActions.kt", SRC / "main" / "resources" / "META-INF" / "plugin.xml",
                     SRC / "test" / "kotlin" / "dev" / "workstream" / "jetbrains" / "OpenTest.kt"):
            self.assertIn(path, found)

    def test_the_plugins_code_is_generic(self) -> None:
        found = [f"{p.relative_to(PACKAGE)}:{n}: {line.strip()}" for p, n, line in lines(sources())
                 if p != CHAT and FORBIDDEN.search(line)]
        self.assertEqual(found, [])

    def test_only_chat_targets_names_an_agent(self) -> None:
        """The allowance is for ChatTargets.kt alone: no other file of that name, and no xml or
        test, gets it. The file does use it, so the allowance isn't a dead letter."""
        self.assertEqual([p for p in sources() if p.name == CHAT.name], [CHAT])
        self.assertRegex(CHAT.read_text(), FORBIDDEN)
        chat = CHAT.read_text()
        self.assertIn('class ChatSessionTarget : ChatTarget()', chat)
        self.assertIn('class PromptPopupTarget : ChatTarget()', chat)
        # Their classes load through an action's classloader, never ours (plan T5).
        self.assertIn("actions.getAction(it)?.javaClass?.classLoader", chat)
        self.assertNotIn("Class.forName", chat)

    def test_no_unescaped_markup_sink(self) -> None:
        """Outside Text.kt, a markup sink in the plugin only ever takes Text.html, Text.escaped or
        Text.tip. The tests' own expected strings hold markup on purpose, so they aren't scanned."""
        main = [p for p in sources() if p.relative_to(SRC).parts[0] == "main"]
        found = [f"{p.relative_to(PACKAGE)}:{n}: {line.strip()}" for p, n, line in lines(main)
                 if p != TEXT and SINK.search(line) and not ESCAPED.search(line)]
        self.assertEqual(found, [])

    def test_the_workstreams_tab_draws_repo_text_as_text(self) -> None:
        """The list and the table draw through Colored*CellRenderer.append; the task pane puts a
        line in a read-only JBTextArea, which never reads markup, a link's text through Text.html,
        and a heading (the plugin's constant) through SimpleColoredComponent.append (plan T6). The
        Graph tab's tree draws through ColoredTreeCellRenderer.append, and the Overview is a pane."""
        view = WORKSTREAMS.read_text()
        self.assertIn("class WorkstreamsRenderer : ColoredListCellRenderer<WorkstreamNode>()", view)
        self.assertIn("class TaskCellRenderer : ColoredTableCellRenderer()", view)
        self.assertIn("class GraphRenderer : ColoredTreeCellRenderer()", view)
        self.assertEqual(view.count("toolTipText = Text.tip(shown(node).tip)"), 2)
        self.assertEqual(view.count("toolTipText = Text.tip(shown(node.task).tip)"), 1)
        self.assertEqual(re.findall(r"\bappend\(([^,]*),", view),
                         ["node.row.id", '"  ${details.joinToString(" · ")}"', 'value as? String ?: ""',
                          "label.id", '"  ${label.title}"', '"  ${label.detail}"', "heading",
                          'node.row.title?.let { "${node.row.id}: $it" } ?: node.row.id', '"  $line"', '"  ${it.error}"'])
        self.assertEqual(re.findall(r"\bActionLink\(([^)]*\)?)", view),
                         ["Text.html(item.label)", "Text.html(item.label)", "Text.html(label)"])
        self.assertIn("val overviewPane = TaskPane(::selectTask, ::openFile)", view)
        self.assertIn("cell(JBTextArea(item.text).apply {", view)
        self.assertIn("isEditable = false", view)
        # StatusText draws through SimpleColoredComponent too, so the list's empty text may be set.
        self.assertEqual(re.findall(r"\bJ(?:B)?Label\(|\blabel\(|(?<!emptyText)\.setText\(|\.text\s*=|JEditorPane|\bcomment\(", view), [])
        # The table's cells all go through the one renderer, never JTable's default JLabel one.
        self.assertIn("override fun getRenderer(item: TaskNode?): TableCellRenderer = CELL_RENDERER", view)
        # A view is read off the EDT; a write keeps the node's own revisions (plan T7).
        self.assertIn("executeOnPooledThread {", view)
        self.assertIn("selected()?.let { sink[WS_NODE] = it }", view)
        status = STATUS.read_text()
        self.assertIn("override fun getTooltipText(): String? = active()?.let { Text.tip(shown(it).tip) }", status)

    def test_the_review_draws_repo_text_as_text_and_diffs_only_what_show_printed(self) -> None:
        review = REVIEW.read_text()
        self.assertIn("class ReviewRenderer : ColoredTreeCellRenderer()", review)
        self.assertIn("toolTipText = Text.tip(s.tip)", review)
        self.assertEqual(re.findall(r"\bappend\(([^,]*),", review), ["s.label", '"  ${s.description}"'])
        self.assertNotRegex(review, r"\bJLabel\(|\.setText\(|\.text\s*=")
        # Both sides come from `ws review --show` (Workstreams.show), never from git or the disk.
        self.assertIn("ws.show(node.ws, node.task, path, Side.OLD), ws.show(node.ws, node.task, path, Side.NEW)", review)
        self.assertIn("factory.create(project, old.text ?: \"\", type), factory.create(project, new.text ?: \"\", type)", review)
        self.assertIn("Text.notify(project, got.text,", review)
        self.assertIn('LightVirtualFile("${node.task}.md", node.text).apply { isWritable = false }', review)
        self.assertNotRegex(review, r"\"git\"|VcsUtil|GitRepository")
        self.assertIn('addTab(toolWindow, ReviewPanel(project, review), "Review", review)', WORKSTREAMS.read_text())

    def test_health_and_budget_draw_repo_text_as_text_and_notify_through_text_kt(self) -> None:
        health = HEALTH.read_text()
        for renderer in ("class HealthRenderer : ColoredTreeCellRenderer()", "class BudgetRenderer : ColoredTreeCellRenderer()"):
            self.assertIn(renderer, health)
        self.assertEqual(health.count("toolTipText = Text.tip(s.tip)"), 2)
        self.assertEqual(re.findall(r"\bappend\(([^,]*),", health), ["s.label", '"  ${s.description}"'] * 2)
        self.assertNotRegex(health, r"\bJLabel\(|\.setText\(|\.text\s*=|Text\.notify")
        # A finding's writes are the Registry's own actions, so the same confirm and ws act.
        self.assertIn('PopupHandler.installPopupMenu(tree, POPUP_GROUP, "WorkstreamsHealthPopup")', health)
        self.assertIn("(selected() as? FindingNode)?.let { sink[WS_NODE] = it }", health)
        # The health notification's body goes through Text.notify, so it is escaped (plan T2, T12).
        service = (KOTLIN / "Workstreams.kt").read_text()
        self.assertIn("Text.notify(project, line, NotificationType.ERROR, HEALTH_NOTICE, listOf(ShowHealthAction()))", service)
        registry = WORKSTREAMS.read_text()
        self.assertIn("addTab(toolWindow, HealthPanel(project, health), HEALTH_TAB, health)", registry)
        self.assertIn("budgetPanel.setShowing(manager.isSelected(budgetTab))", registry)

    def test_text_tip_escapes_every_line(self) -> None:
        text = TEXT.read_text()
        body = text[text.index("fun tip("):text.index("fun lines(")]
        # HtmlBuilder.append(String) escapes; headings are the plugin's constants, escaped too.
        self.assertEqual(body.count("out.append("), 2)
        self.assertIn("section.heading?.let { out.append(HtmlChunk.text(it).bold()).br() }", body)
        self.assertIn("out.append(line)", body)
        self.assertIn('return out.wrapWith("html").toString()', body)
        # A dialog's message is HTML too: each line escaped, and the question through html().
        dialogs = text[text.index("fun lines("):text.index("fun notify(")]
        self.assertEqual(dialogs.count("out.append("), 1)
        self.assertIn("out.append(line)", dialogs)
        self.assertIn("Messages.showOkCancelDialog(project, lines(text.lines), text.title,", dialogs)
        self.assertIn("Messages.showInputDialog(project, html(question), title,", dialogs)

    def test_text_kt_escapes_what_it_is_given(self) -> None:
        text = TEXT.read_text()
        self.assertIn("fun escaped(text: String): String = HtmlChunk.text(text).toString()", text)
        self.assertIn('fun html(text: String): String = HtmlChunk.text(text).wrapWith("html").toString()', text)
        self.assertEqual(re.findall(r"createNotification\(([^,]*),", text), ["escaped(text)"])
        self.assertNotRegex(text, r'HtmlChunk\.raw|"<html>')

    def test_only_cli_kt_and_launch_kt_run_processes_and_logic_never_imports_the_platform(self) -> None:
        main = [p for p in sources() if "main" in p.relative_to(SRC).parts[:1]]
        runs = sorted({p.name for p, _, line in lines(main) if PROCESS.search(line)})
        self.assertEqual(runs, ["Cli.kt", "Launch.kt"])
        launch = LAUNCH.read_text()
        self.assertIn("TerminalToolWindowManager.getInstance(project).createNewSession(LocalTerminalDirectRunner.createTerminalRunner(project), state)", launch)
        self.assertIn('myShellCommand = shellArgv(System.getenv("SHELL"), argv)', launch)
        self.assertNotRegex(launch, r"sendText|createShellWidget|createLocalShellWidget")
        for path in (KOTLIN / "logic").rglob("*.kt"):
            self.assertNotIn("com.intellij", path.read_text(), path.name)
        cli = CLI.read_text()
        self.assertIn(".withParentEnvironmentType(GeneralCommandLine.ParentEnvironmentType.CONSOLE)", cli)
        self.assertIn('.withEnvironment("GIT_OPTIONAL_LOCKS", "0")', cli)
        self.assertIn("isDispatchThread != true", cli)
        self.assertIn("const val TIMEOUT_MS = 60_000L", (KOTLIN / "logic" / "Model.kt").read_text())


class NoPromptTextTests(unittest.TestCase):
    """The snapshot owns the launch prompts (D-LAUNCHES): no Kotlin file, shipped or test, holds
    any piece of one, so a launch can only send what a row's `launches` carries."""

    def test_no_kotlin_file_holds_a_prompt_text(self) -> None:
        pieces = {piece.strip() for text in LAUNCH_PROMPTS.values() for piece in text.split("{ws}")}
        pieces = {p for p in pieces if len(p) >= 8}
        self.assertTrue(pieces)
        words = re.compile(r"\bskill\b|ws-run|ws-coordinate", re.IGNORECASE)
        kotlin = [p for p in sources() if p.suffix == ".kt"]
        found = [f"{p.relative_to(PACKAGE)}:{n}: {line.strip()}" for p, n, line in lines(kotlin)
                 if words.search(line) or any(piece in line for piece in pieces)]
        self.assertEqual(found, [])

    def test_launches_come_from_the_row(self) -> None:
        actions = (KOTLIN / "logic" / "Actions.kt").read_text()
        self.assertIn("(node as? WorkstreamNode)?.row?.launches?.firstOrNull { it.kind == kind }", actions)
        self.assertIn('fun promptOf(offer: LaunchOffer, answer: String?): String = if (offer.ask != null) offer.prompt + (answer ?: "") else offer.prompt', actions)
        terminal = (SRC / "main" / "resources" / "META-INF" / "workstreams-terminal.xml").read_text()
        self.assertIn('<launchTarget implementation="dev.workstream.jetbrains.TerminalTarget"/>', terminal)
        self.assertNotIn("org.jetbrains.plugins.terminal", (KOTLIN / "WsActions.kt").read_text())


class PackageTests(unittest.TestCase):
    def test_the_plugin_xml(self) -> None:
        xml = (SRC / "main" / "resources" / "META-INF" / "plugin.xml").read_text()
        depends = re.findall(r"<depends([^>]*)>([^<]+)</depends>", xml)
        self.assertEqual(depends, [("", "com.intellij.modules.platform"),
                                   (' optional="true" config-file="workstreams-terminal.xml"', "org.jetbrains.plugins.terminal")])
        self.assertTrue((SRC / "main" / "resources" / "META-INF" / "workstreams-terminal.xml").is_file())
        self.assertNotIn("com.intellij.modules.java", xml)
        self.assertIn('<applicationConfigurable parentId="tools"', xml)
        self.assertIn('<toolWindow id="Workstreams"', xml)
        self.assertIn('factoryClass="dev.workstream.jetbrains.WorkstreamsToolWindow"', xml)
        self.assertIn('implementation="dev.workstream.jetbrains.StatusWidgetFactory"', xml)
        self.assertIn('<extensionPoint qualifiedName="dev.workstream.jetbrains.launchTarget"', xml)
        self.assertEqual(re.findall(r'<launchTarget implementation="([\w.]+)" order="last"/>', xml),
                         ["dev.workstream.jetbrains.ChatSessionTarget", "dev.workstream.jetbrains.PromptPopupTarget"])
        self.assertEqual(re.findall(r'<action id="Workstreams\.(\w+)"', xml),
                         ["Run", "Coordinate", "Close", "Abandon", "Pause", "Resume", "Sync", "Unclaim",
                          "OpenPlan", "OpenProgress", "OpenDecisions", "OpenHandoff", "OpenTasks",
                          "NewEpic", "NewFeature", "SetEpicStatus", "Link", "Unlink"])
        # The four groups (D-MENUS) and the Epics tab's fifth, Epic (D-VIEWS), hide when empty, and
        # go under Tools > Workstreams; a workstream's own popup holds only the four.
        self.assertEqual(re.findall(r'<group id="Workstreams\.(\w+)" class="dev\.workstream\.jetbrains\.WsGroup" popup="true"', xml),
                         ["RunGroup", "WorkstreamGroup", "TaskGroup", "OpenGroup", "EpicGroup"])
        self.assertIn('<add-to-group group-id="ToolsMenu" anchor="last"/>', xml)
        popups = re.findall(r'<group id="Workstreams\.(Registry\.Popup|Menu)"[^>]*>(.*?)</group>', xml, re.S)
        self.assertEqual([(name, re.findall(r'<reference ref="Workstreams\.(\w+)"/>', body)) for name, body in popups],
                         [("Registry.Popup", ["RunGroup", "WorkstreamGroup", "TaskGroup", "OpenGroup"]),
                          ("Menu", ["RunGroup", "WorkstreamGroup", "TaskGroup", "OpenGroup", "EpicGroup"])])

    def test_the_build_targets_262(self) -> None:
        build = (PACKAGE / "build.gradle.kts").read_text()
        self.assertRegex(build, r'val platformVersion = "2026\.2(\.\d+)*"')
        self.assertIn("intellijIdea(platformVersion)", build)
        self.assertIn('sinceBuild = "262"', build)
        self.assertIn("untilBuild = provider { null }", build)
        self.assertIn("languageVersion = JavaLanguageVersion.of(25)", build)
        self.assertIn("vendor = JvmVendorSpec.JETBRAINS", build)
        self.assertIn("local(file(localIdea.get()))", build)
        self.assertIn("local(file(localStudio.get()))", build)
        self.assertIn('environment("PYTHONPATH", checkout.resolve("src").path)', build)
        self.assertIn("kotlin.stdlib.default.dependency=false", (PACKAGE / "gradle.properties").read_text())

    def test_the_wrapper_is_committed_and_cached(self) -> None:
        self.assertTrue((PACKAGE / "gradle" / "wrapper" / "gradle-wrapper.jar").is_file())
        self.assertTrue((PACKAGE / "gradlew").is_file())
        props = (PACKAGE / "gradle" / "wrapper" / "gradle-wrapper.properties").read_text()
        self.assertIn("gradle-9.7.1-bin.zip", props)

    def test_build_outputs_are_ignored(self) -> None:
        ignored = (REPO / ".gitignore").read_text().splitlines()
        for path in ("ui/jetbrains/build/", "ui/jetbrains/.gradle/", "ui/jetbrains/.intellijPlatform/",
                     "ui/jetbrains/.kotlin/"):
            self.assertIn(path, ignored)

    def test_the_make_targets(self) -> None:
        make = (REPO / "Makefile").read_text()
        self.assertIn("test-jetbrains:", make)
        self.assertIn("\tcd ui/jetbrains && ./gradlew test\n", make)
        self.assertIn("\tcd ui/jetbrains && ./gradlew buildPlugin\n", make)
        self.assertIn("\tcd ui/jetbrains && ./gradlew verifyPlugin\n", make)


def _local_ide() -> Path | None:
    """The IDE the plugin's Gradle tests run on, as build.gradle.kts finds it: the `localIdea`
    property in ~/.gradle/gradle.properties, else ~/Applications/IntelliJ IDEA.app."""
    props = Path.home() / ".gradle" / "gradle.properties"
    found = re.search(r"(?m)^localIdea\s*=\s*(.+)$", props.read_text()) if props.is_file() else None
    ide = Path(found.group(1).strip()) if found else Path.home() / "Applications" / "IntelliJ IDEA.app"
    return ide if ide.exists() else None


def _has_jdk() -> bool:
    if os.environ.get("JAVA_HOME"):
        return True
    helper = Path("/usr/libexec/java_home")
    return helper.is_file() and subprocess.run([str(helper)], capture_output=True).returncode == 0


# epic_views EV-08's cases, each one Gradle test of the plugin's (class, method).
EPIC_CASES = {
    "C1": ("SnapshotsTest", "anEpicWithTwoFeaturesParsesWithTheirStatusesSpecsAndOffers"),
    "C2": ("EpicsViewTest", "testSelectingADoneFeatureShowsItsDetailWithImplementedBy"),
    "C3": ("EpicsViewTest", "testOpenSpecOnAFeatureOpensItsSpecInTheEditor"),
    "C4": ("EpicsViewTest", "testASnapshotWithNoEpicsShowsTheEmptyState"),
}
# epic_views EV-09's cases, the Epic group's writes.
EPIC_WRITE_CASES = {
    "C1": ("WsActionsTest", "testSetStatusIsOffOnADoneFeatureAndOffersExactlyTheRowsChoicesOnAProposedOne"),
    "C2": ("WsActionsTest", "testAConfirmedNewFeatureIsOneEpicNewCommitAndTheTabShowsItProposed"),
    "C3": ("WsActionsTest", "testCancellingAnInputDialogOrAChoiceRunsNothing"),
    "C4": ("WsActionsTest", "testALinkConfirmedAfterTheEpicsIndexChangedFromAShellIsRefusedAsStale"),
}
# epic_followups EF-07's cases: the id rule and a successful act's warnings.
ID_RULE_CASES = {
    "C1": ("EpicsViewTest", "testTheIdQuestionStatesTheRuleAndRefusesABadIdBeforeTheTitle"),
    "C2": ("EpicsViewTest", "testASnapshotWithoutAnIdRuleTakesAnyNonEmptyId"),
    "C3": ("EpicsViewTest", "testATwoLineActIsAnInformationThenAWarningNotification"),
}
REPORTS = PACKAGE / "build" / "test-results" / "test"
_GRADLE: list[subprocess.CompletedProcess[str]] = []


def _gradle_cases() -> subprocess.CompletedProcess[str]:
    """One Gradle run, for every case class in this module, filtered by name to their Kotlin tests,
    after deleting their reports, so a report found afterwards is this run's."""
    if not _GRADLE:
        named = list(EPIC_CASES.values()) + list(EPIC_WRITE_CASES.values()) + list(ID_RULE_CASES.values())
        for name in {c for c, _ in named}:
            (REPORTS / f"TEST-dev.workstream.jetbrains.{name}.xml").unlink(missing_ok=True)
        filters = [arg for c, m in named for arg in ("--tests", f"dev.workstream.jetbrains.{c}.{m}")]
        _GRADLE.append(subprocess.run([str(PACKAGE / "gradlew"), "test", *filters], cwd=PACKAGE,
                                      capture_output=True, text=True))
    return _GRADLE[0]


class _GradleCases(unittest.TestCase):
    """Cases that are each a Kotlin test, so a case links to a unittest id. One Gradle run takes
    every case by name; each case then needs its own test in the report, run and passed, so a
    filter that matched nothing, a skip or a failure fails it. It holds no tests itself."""

    CASES: dict[str, tuple[str, str]] = {}

    def run_case(self, case: str) -> None:
        name, method = self.CASES[case]
        report = REPORTS / f"TEST-dev.workstream.jetbrains.{name}.xml"
        ran = _gradle_cases()
        self.assertTrue(report.is_file(), ran.stdout[-3000:] + ran.stderr[-2000:])
        cases = [c for c in ET.parse(report).getroot().iter("testcase") if c.get("name") == method]
        self.assertEqual(len(cases), 1, f"{name}.{method} didn't run")
        self.assertEqual([child.tag for child in cases[0]], [], f"{name}.{method} didn't pass")


@unittest.skipUnless(_has_jdk() and _local_ide(), "no JDK or local IDE here; the plugin's tests run where there are both")
class EpicsCaseTests(_GradleCases):
    """epic_views EV-08's cases."""

    CASES = EPIC_CASES

    def test_c1_an_epic_with_two_features_parses(self) -> None:
        self.run_case("C1")

    def test_c2_a_done_feature_shows_implemented_by(self) -> None:
        self.run_case("C2")

    def test_c3_open_spec_opens_the_features_spec(self) -> None:
        self.run_case("C3")

    def test_c4_no_epics_shows_the_empty_state(self) -> None:
        self.run_case("C4")


@unittest.skipUnless(_has_jdk() and _local_ide(), "no JDK or local IDE here; the plugin's tests run where there are both")
class EpicWriteCaseTests(_GradleCases):
    """epic_views EV-09's cases, the Epic group's writes, run the same way, in the same Gradle run."""

    CASES = EPIC_WRITE_CASES

    def test_c1_set_status_is_off_on_a_done_feature(self) -> None:
        self.run_case("C1")

    def test_c2_a_new_feature_is_one_epic_new_commit(self) -> None:
        self.run_case("C2")

    def test_c3_cancelling_runs_nothing(self) -> None:
        self.run_case("C3")

    def test_c4_a_stale_link_is_refused(self) -> None:
        self.run_case("C4")


@unittest.skipUnless(_has_jdk() and _local_ide(), "no JDK or local IDE here; the plugin's tests run where there are both")
class IdRuleAndWarningCaseTests(_GradleCases):
    """epic_followups EF-07's cases, run the same way, in the same Gradle run."""

    CASES = ID_RULE_CASES

    def test_c1_the_id_question_states_the_rule_and_refuses_a_bad_id(self) -> None:
        self.run_case("C1")

    def test_c2_no_id_rule_takes_any_non_empty_id(self) -> None:
        self.run_case("C2")

    def test_c3_a_two_line_act_is_information_then_warning(self) -> None:
        self.run_case("C3")


class TheCliAnswersThePluginTests(WsTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.new_ws()
        self.set_commands(test="true")
        self.seed_ok([task("T1", 10, verify=["test"], acceptance=["works"], files=[])])
        self.commit_all("seeded")

    def accepted(self, *argv: str) -> None:
        """argparse took the argv: whatever the CLI then decided, it didn't print usage."""
        code, out, err = self.ws(*argv)
        self.assertNotEqual(code, 2, err)
        self.assertNotIn("usage:", err)

    def test_every_argv_cli_kt_builds(self) -> None:
        source = CLI.read_text()
        for line in ('listOf("root")', 'listOf("snapshot") + (if (id != null) listOf("-w", id) else listOf())',
                     'listOf("review", task, "-w", wsId) + (if (checks) listOf("--checks") else listOf()) + (if (file != null) listOf("--file", file) else listOf())',
                     'listOf("review", task, "-w", wsId, "--show", path, "--side", side.word)',
                     'listOf("review", "--queue")', 'listOf("audit", "context", "--json")',
                     'mutableListOf("act", confirm.action, "-w", wsId)', 'args.addAll(listOf("--task", confirm.task))',
                     'args.addAll(listOf("--expect-registry", revisions.registry))',
                     'args.addAll(listOf("--expect-tasks", tasks))',
                     'listOf("launch", "check", "-w", wsId, "--kind", kind, "--json") + (if (task != null) listOf("--task", task) else listOf()) + (if (agent != null) listOf("--agent", agent) else listOf())',
                     'listOf("launch", "agents", "--json")',
                     'mutableListOf("launch", "argv", "-w", wsId, "--agent", agent, "--prompt-kind", kind, "--json")',
                     'args.addAll(listOf("--task", task))', 'args.addAll(listOf("--effort", effort))',
                     'args.addAll(listOf("--permissions", permissions))', 'args.add("--prompt=$prompt")',
                     'mutableListOf("act", confirm.action, "--ref", confirm.ref)',
                     'args.addAll(listOf("-w", confirm.ws))', 'args.add("--title=${confirm.title}")',
                     'args.add("--summary=${confirm.summary}")', 'args.addAll(listOf("--status", confirm.status))',
                     'args.addAll(listOf("--expect-epics", revisions.epics))'):
            self.assertIn(line, source)
        # Eleven calls, one per line above that starts an argv: none goes around this test.
        self.assertEqual(len(re.findall(r"(?<!fun )\bws\(", source)), 11)
        self.assertIn('OLD("old"), NEW("new")', (KOTLIN / "logic" / "Model.kt").read_text())
        self.assertEqual(self.ok("root").strip(), str(self.root))
        self.assertEqual(json.loads(self.ok("snapshot"))["snapshotVersion"], 1)
        snap = json.loads(self.ok("snapshot", "-w", "alpha"))
        self.assertEqual(snap["snapshotVersion"], 1)
        self.assertEqual(json.loads(self.ok("review", "T1", "-w", "alpha"))["task"], "T1")
        self.assertEqual(json.loads(self.ok("review", "T1", "-w", "alpha", "--checks"))["task"], "T1")
        self.accepted("review", "T1", "-w", "alpha", "--file", "a.txt")
        self.accepted("review", "T1", "-w", "alpha", "--checks", "--file", "a.txt")
        for side in ("old", "new"):
            self.accepted("review", "T1", "-w", "alpha", "--show", "a.txt", "--side", side)
        self.assertIsInstance(json.loads(self.ok("review", "--queue")), (dict, list))
        self.assertIsInstance(json.loads(self.ok("audit", "context", "--json")), list)
        registry, tasks = snap["revisions"]["registry"], snap["revisions"]["tasks"]["alpha"]
        self.accepted("act", "unclaim", "-w", "alpha", "--task", "T1", "--expect-registry", registry,
                      "--expect-tasks", tasks)
        self.assertIn("alpha: pause", self.ok("act", "pause", "-w", "alpha", "--expect-registry", registry,
                                              "--expect-tasks", tasks))

    def test_the_epic_argvs_cli_kt_builds(self) -> None:
        """runActEpic's argv for each epic write, as Cli.kt builds it: the ref, `-w` for a link,
        the title and summary as `--title=`/`--summary=` (a `-` kept), the status, and both
        revisions of the snapshot, `revisions.epics` "" before there is an index."""
        def revisions() -> tuple[str, str]:
            got = json.loads(self.ok("snapshot"))["revisions"]
            return got["registry"], got["epics"]

        def act(*argv: str) -> str:
            registry, epics = revisions()
            return self.ok("act", *argv, "--expect-registry", registry, "--expect-epics", epics)

        self.assertEqual(revisions()[1], "")
        self.assertIn("epic core: epic-new (ws act)", act("epic-new", "--ref", "core", "--title=Core", "--summary=-The core"))
        self.assertIn("epic core/api: epic-new (ws act)", act("epic-new", "--ref", "core/api", "--title=API", "--summary=Serves"))
        feature = next(f for e in json.loads(self.ok("snapshot"))["epics"] for f in e["features"] if f["ref"] == "core/api")
        self.assertEqual(feature["summary"], "Serves")
        self.assertIn("planned", feature["statusChoices"])
        self.assertIn("alpha", feature["linkable"])
        self.assertIn("epic core/api: epic-status planned (ws act)", act("epic-status", "--ref", "core/api", "--status", "planned"))
        self.assertIn("epic core/api: link alpha (ws act)", act("link", "--ref", "core/api", "-w", "alpha"))
        self.assertIn("epic core/api: unlink alpha (ws act)", act("unlink", "--ref", "core/api", "-w", "alpha"))
        epic = next(e for e in json.loads(self.ok("snapshot"))["epics"] if e["id"] == "core")
        self.assertEqual(epic["summary"], "-The core")

    def test_the_launch_argvs_cli_kt_builds(self) -> None:
        """The launch dialog's three calls (D-DIALOG): the checks, the presets and the argv, with
        every optional part, and an edited prompt given as `--prompt=` even when it starts with `-`."""
        checks = json.loads(self.ok("launch", "check", "-w", "alpha", "--kind", "run", "--json"))["checks"]
        self.assertTrue(all({"id", "ok", "blocking", "message"} <= set(c) for c in checks))
        pinned = json.loads(self.ok("launch", "check", "-w", "alpha", "--kind", "run-task", "--json", "--task", "T1",
                                    "--agent", "claude-code"))["checks"]
        self.assertIn("skills", [c["id"] for c in pinned])
        agents = json.loads(self.ok("launch", "agents", "--json"))["agents"]
        preset = next(a for a in agents if a["agent"] == "claude-code")
        self.assertTrue({"agent", "label", "effortLevels", "permissionChoices"} <= set(preset))
        effort, permissions = preset["effortLevels"][0], preset["permissionChoices"][0]
        built = json.loads(self.ok("launch", "argv", "-w", "alpha", "--agent", "claude-code", "--prompt-kind", "run-task",
                                   "--json", "--task", "T1", "--effort", effort, "--permissions", permissions,
                                   "--prompt=-edited"))
        self.assertEqual(built["argv"][-1], "-edited")
        self.assertIn(effort, built["argv"])
        own = json.loads(self.ok("launch", "argv", "-w", "alpha", "--agent", "claude-code", "--prompt-kind", "run-task",
                                 "--json", "--task", "T1"))
        self.assertEqual(own["argv"][-1], LAUNCH_PROMPTS["run-task"].format(ws="alpha", task="T1"))


if __name__ == "__main__":
    unittest.main()
