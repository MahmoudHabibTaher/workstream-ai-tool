"""The pane in ui/mod: it names no project, and the real CLI answers what it asks.

The mod's own tests stub `ws`, and need the agent's CLI to run, so they stay in `make test-mod`.
These run everywhere, and they're what would notice a command the mod calls changing shape.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from tests.helpers import WsTestCase, task
from workstream.snapshot import LAUNCH_PROMPTS

MOD = Path(__file__).resolve().parent.parent / "ui" / "mod"
FORBIDDEN = re.compile(r"\b(develop|subsonic|cargo|gradle|manage_workstreams|python3"
                       r"|dispatch-tasks|coordinate-workstream)\b|\bworkstreams/", re.IGNORECASE)


class NamesNoProjectTests(WsTestCase):
    def test_the_mods_code_is_generic(self) -> None:
        found = [f"{p.relative_to(MOD)}:{n}: {line.strip()}"
                 for folder in ("hooks", "types") for p in sorted((MOD / folder).rglob("*.ts*"))
                 for n, line in enumerate(p.read_text().splitlines(), 1) if FORBIDDEN.search(line)]
        self.assertEqual(found, [])

    def test_no_file_holds_a_launch_prompt(self) -> None:
        # The CLI owns these texts and the pane reads them from each row's launches. Each
        # prompt's words up to its first placeholder must appear nowhere under ui/mod.
        stems = [text.split("{", 1)[0].strip() for text in LAUNCH_PROMPTS.values()]
        self.assertTrue(all(len(stem) > 10 for stem in stems), stems)
        found = [f"{p.relative_to(MOD)}: {stem}" for p in sorted(MOD.rglob("*"))
                 if p.is_file() and "node_modules" not in p.parts
                 for stem in stems if stem in p.read_text(errors="ignore")]
        self.assertEqual(found, [])


class TheCliAnswersThePaneTests(WsTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.new_ws()
        self.set_commands(test="true")
        self.seed_ok([task("T1", 10, verify=["test"], acceptance=["works"], files=[])])
        self.commit_all("seeded")

    def test_the_commands_data_ts_runs(self) -> None:
        source = (MOD / "hooks" / "data.ts").read_text()
        for line in ("[WS, 'root']", "[WS, 'act', confirm.action, '-w', ws]",
                     "[WS, 'review', task, '-w', ws,", "[WS, 'snapshot', ...(id ? ['-w', id] : [])]"):
            self.assertIn(line, source)
        self.assertEqual(self.ok("root").strip(), str(self.root))
        whole = json.loads(self.ok("snapshot"))
        snap = json.loads(self.ok("snapshot", "-w", "alpha"))
        self.assertEqual(whole["snapshotVersion"], 1)
        self.assertTrue(snap["watch"] and snap["integrationBranch"] and snap["revisions"]["registry"])
        found = snap["tasks"][0]
        self.assertEqual((found["verifyCommands"][0]["command"], found["acceptanceText"]), ("true", ["works"]))
        review = json.loads(self.ok("review", "T1", "-w", "alpha"))
        self.assertEqual((review["task"], review["range"]["kind"]), ("T1", "none"))
        out = self.ok("act", "pause", "-w", "alpha", "--expect-registry", snap["revisions"]["registry"],
                      "--expect-tasks", snap["revisions"]["tasks"]["alpha"])
        self.assertIn("alpha: pause", out)

    def test_launch_check_and_the_task_prompt_answer_the_pane(self) -> None:
        # data.ts's pre-flight and run-task argv, sent as the pane sends them, to the real CLI.
        source = (MOD / "hooks" / "data.ts").read_text()
        for line in ("[WS, 'launch', 'check', '-w', ws, '--kind', kind, ...(task ? ['--task', task] : []), '--json']",
                     "[WS, 'launch', 'argv', '-w', ws, '--agent', PROMPT_AGENT, '--prompt-kind', 'run-task', "
                     "'--task', task, '--json']",
                     "export const PROMPT_AGENT = 'claude-code'"):
            self.assertIn(line, source)
        snap = json.loads(self.ok("snapshot", "-w", "alpha"))
        kinds = [launch["kind"] for launch in snap["registry"][0]["launches"]]
        self.assertEqual(kinds, ["run", "coordinate", "close", "abandon"])
        for kind in kinds:
            checks = json.loads(self.ok("launch", "check", "-w", "alpha", "--kind", kind, "--json"))["checks"]
            self.assertTrue(checks, kind)
            for check in checks:
                self.assertEqual(set(check), {"id", "ok", "blocking", "message"}, kind)
        pinned = json.loads(self.ok("launch", "check", "-w", "alpha", "--kind", "run-task", "--task", "T1", "--json"))
        self.assertIn("validate", [c["id"] for c in pinned["checks"]])
        built = json.loads(self.ok("launch", "argv", "-w", "alpha", "--agent", "claude-code",
                                   "--prompt-kind", "run-task", "--task", "T1", "--json"))["argv"]
        self.assertEqual(built[-1], LAUNCH_PROMPTS["run-task"].format(ws="alpha", task="T1"))
        # A task the queue doesn't hold is a refusal, which the pane draws as its stderr line.
        code, _, err = self.ws("launch", "check", "-w", "alpha", "--kind", "run-task", "--task", "T9", "--json")
        self.assertEqual(code, 1)
        self.assertIn("T9", err)


    def test_the_epic_writes_data_ts_sends_answer_the_cli(self) -> None:
        # epicArgv's literals, then the same argv shapes against the real CLI: each value joined
        # to its flag (a title may start with a dash), both revisions every time.
        source = (MOD / "hooks" / "data.ts").read_text()
        for line in ("const argv = [WS, 'act', confirm.action]",
                     "if (confirm.workstream) argv.push('-w', confirm.workstream)",
                     "argv.push(`--ref=${confirm.ref}`)",
                     "if (confirm.title !== null) argv.push(`--title=${confirm.title}`)",
                     "if (confirm.summary !== null) argv.push(`--summary=${confirm.summary}`)",
                     "if (confirm.status !== null) argv.push(`--status=${confirm.status}`)",
                     "argv.push(`--expect-registry=${confirm.revisions.registry}`, "
                     "`--expect-epics=${confirm.revisions.epics}`)"):
            self.assertIn(line, source)

        def pinned() -> list[str]:
            revisions = json.loads(self.ok("snapshot"))["revisions"]
            return [f"--expect-registry={revisions['registry']}", f"--expect-epics={revisions['epics']}"]

        self.assertIn("epic views: epic-new", self.ok("act", "epic-new", "--ref=views", "--title=-Views",
                                                      "--summary=every surface", *pinned()))
        self.assertIn("epic views/tree: epic-new", self.ok("act", "epic-new", "--ref=views/tree", "--title=Tree",
                                                           "--summary=the tree", *pinned()))
        feature = json.loads(self.ok("snapshot"))["epics"][0]["features"][0]
        self.assertEqual((feature["ref"], feature["title"], feature["linkable"]), ("views/tree", "Tree", ["alpha"]))
        self.assertIn("epic views/tree: link alpha", self.ok("act", "link", "-w", "alpha", "--ref=views/tree", *pinned()))
        self.assertIn("epic views: epic-status dropped",
                      self.ok("act", "epic-status", "--ref=views", "--status=dropped", *pinned()))
        stale = pinned()
        self.ok("act", "unlink", "-w", "alpha", "--ref=views/tree", *stale)
        code, _, err = self.ws("act", "link", "-w", "alpha", "--ref=views/tree", *stale)
        self.assertEqual(code, 1)
        self.assertIn("refused", err)


CLAUDE = shutil.which("claude")


@unittest.skipUnless(CLAUDE, "needs the claude CLI, as make test-mod does")
class EpicsCaseTests(unittest.TestCase):
    """epic_views EV-05's cases, each a group of `C<n>: ...` tests in ui/mod/tests/epics.test.tsx.
    `claude plugin test` has no name filter, so one run takes them all, and each case needs its
    own tests to have run and passed: none of its lines may fail, and at least one must pass."""

    out = ""

    @classmethod
    def setUpClass(cls) -> None:
        ran = subprocess.run([CLAUDE or "claude", "plugin", "test", str(MOD)], capture_output=True, text=True)
        cls.out = ran.stdout + ran.stderr

    def run_case(self, case: str) -> None:
        passed = re.findall(rf"(?m)^\(pass\) {case}: ", self.out)
        failed = re.findall(rf"(?m)^\(fail\) {case}: ", self.out)
        self.assertTrue(passed, self.out[-3000:])
        self.assertEqual(failed, [], self.out[-3000:])

    def test_c1_the_epics_button_opens_the_tree(self) -> None:
        self.run_case("C1")

    def test_c2_a_feature_page_shows_its_spec_and_implemented_by(self) -> None:
        self.run_case("C2")

    def test_c3_three_asks_send_one_pinned_epic_new(self) -> None:
        self.run_case("C3")

    def test_c4_link_lists_only_linkable_workstreams(self) -> None:
        self.run_case("C4")

    def test_c5_a_refusal_shows_and_the_screen_redraws(self) -> None:
        self.run_case("C5")


@unittest.skipUnless(CLAUDE, "needs the claude CLI, as make test-mod does")
class PinnedConfirmCaseTests(unittest.TestCase):
    """epic_followups EF-03's cases, each a group of `EF03-C<n>: ...` tests in
    ui/mod/tests/confirm.test.tsx. The task-scoped prefix keeps them apart from EV-05's bare
    `C<n>:` names in the same run (T2), in both directions."""

    out = ""

    @classmethod
    def setUpClass(cls) -> None:
        ran = subprocess.run([CLAUDE or "claude", "plugin", "test", str(MOD)], capture_output=True, text=True)
        cls.out = ran.stdout + ran.stderr

    def run_case(self, case: str) -> None:
        passed = re.findall(rf"(?m)^\(pass\) EF03-{case}: ", self.out)
        failed = re.findall(rf"(?m)^\(fail\) EF03-{case}: ", self.out)
        self.assertTrue(passed, self.out[-3000:])
        self.assertEqual(failed, [], self.out[-3000:])

    def test_c1_pause_sends_the_drawn_hashes(self) -> None:
        self.run_case("C1")

    def test_c2_a_registry_change_shows_and_confirm_sends_the_old_hashes(self) -> None:
        self.run_case("C2")

    def test_c3_a_queue_change_keeps_the_old_expect_tasks(self) -> None:
        self.run_case("C3")

    def test_c4_cancel_sends_nothing_and_the_next_confirm_pins_afresh(self) -> None:
        self.run_case("C4")



@unittest.skipUnless(CLAUDE, "needs the claude CLI, as make test-mod does")
class IdRuleAndWarningCaseTests(unittest.TestCase):
    """epic_followups EF-04's cases, each a group of `EF04-C<n>: ...` tests in
    ui/mod/tests/epics.test.tsx, matched by their own prefix so EV-05's bare `C<n>:` names in
    the same file stay apart (T2)."""

    out = ""

    @classmethod
    def setUpClass(cls) -> None:
        ran = subprocess.run([CLAUDE or "claude", "plugin", "test", str(MOD)], capture_output=True, text=True)
        cls.out = ran.stdout + ran.stderr

    def run_case(self, case: str) -> None:
        passed = re.findall(rf"(?m)^\(pass\) EF04-{case}: ", self.out)
        failed = re.findall(rf"(?m)^\(fail\) EF04-{case}: ", self.out)
        self.assertTrue(passed, self.out[-3000:])
        self.assertEqual(failed, [], self.out[-3000:])

    def test_c1_the_id_question_states_the_rule(self) -> None:
        self.run_case("C1")

    def test_c2_a_bad_id_is_asked_again_before_the_title(self) -> None:
        self.run_case("C2")

    def test_c3_no_id_rule_asks_as_before(self) -> None:
        self.run_case("C3")

    def test_c4_a_success_keeps_its_warning_on_screen(self) -> None:
        self.run_case("C4")
