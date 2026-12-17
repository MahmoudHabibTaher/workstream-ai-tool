"""What a brief carries over from a finished blocker's gotchas."""

from __future__ import annotations

import io
import os
from contextlib import redirect_stdout

from tests.helpers import WsTestCase, evidence_text, task
from workstream import protocol, registry, verify
from workstream.brief import DEFAULT_MAX_CHARS, MAX_GOTCHA_CHARS
from workstream.cli import main

POINTER_PATH = "workstreams/alpha/evidence/T1.md"


class GotchaTests(WsTestCase):
    def builds_on(self, gotchas: str) -> list[str]:
        """T2's "Builds on" lines under the T1 line, once T1 left these gotchas."""
        self.new_ws()
        self.seed_ok([task("T1", 1), task("T2", 2, blockedBy=["T1"])])
        folder = self.ws_dir / "alpha" / "evidence"
        folder.mkdir(exist_ok=True)
        (folder / "T1.md").write_text(evidence_text("T1", gotchas=gotchas))
        brief = self.ok("brief", "T2", "-w", "alpha")
        section = brief.split("## Builds on\n\n", 1)[1].split("\n\n## ", 1)[0]
        return section.splitlines()[1:]

    def test_gotchas_under_the_limit_appear_whole_with_every_line_indented(self) -> None:
        gotchas = ("- First one, which runs\n  over two lines.\n\n"
                   "  With a second paragraph.\n- Second one.\n1. A numbered third.")
        self.assertEqual(self.builds_on(gotchas), [
            "  - First one, which runs",
            "    over two lines.",
            "",
            "    With a second paragraph.",
            "  - Second one.",
            "  1. A numbered third.",
        ])

    def test_plain_text_is_one_entry_and_needs_no_pointer(self) -> None:
        self.assertEqual(self.builds_on("Watch the cache.\nIt lies."),
                         ["  Watch the cache.", "  It lies."])

    def test_none_leaves_nothing(self) -> None:
        self.assertEqual(self.builds_on("None."), [])

    def test_over_the_limit_keeps_whole_bullets_and_says_what_is_left_out(self) -> None:
        one, two, three = (f"- {name} " + "x" * 500 + " ends." for name in ("one", "two", "three"))
        lines = self.builds_on(f"{one}\n{two}\n{three}")
        self.assertEqual(lines, [f"  {one}", f"  {two}", f"  (1 more in {POINTER_PATH})"])

    def test_an_entry_that_does_not_fit_does_not_hide_a_shorter_one_after_it(self) -> None:
        one, long, short = "- one " + "x" * 700, "- long " + "y" * 700, "- the contact is Sam."
        lines = self.builds_on(f"{one}\n{long}\n{short}")
        self.assertEqual(lines, [f"  {one}", f"  {short}", f"  (1 more in {POINTER_PATH})"])

    def test_a_bullet_exactly_at_the_limit_is_kept_whole(self) -> None:
        entry = "- " + "x" * (MAX_GOTCHA_CHARS - 2)
        self.assertEqual(self.builds_on(entry), [f"  {entry}"])

    def test_one_entry_over_the_limit_is_cut_at_a_sentence_end(self) -> None:
        first = "- Starts here. " + "word " * 100 + "and stops here."
        rest = " Then goes on" + " and on" * 300 + "."
        lines = self.builds_on(first + rest)
        self.assertEqual(lines, [f"  {first}", f"  (1 more in {POINTER_PATH})"])

    def test_a_sentence_ending_right_at_the_limit_is_kept(self) -> None:
        first = "- " + "x" * (MAX_GOTCHA_CHARS - 3) + "."
        lines = self.builds_on(first + " And more after it.")
        self.assertEqual(lines, [f"  {first}", f"  (1 more in {POINTER_PATH})"])

    def test_a_dot_inside_a_file_name_is_not_a_sentence_end(self) -> None:
        first = "- Read this. See src/app.py "
        lines = self.builds_on(first + "and go on " * 200)
        self.assertEqual(lines, ["  - Read this.", f"  (1 more in {POINTER_PATH})"])

    def test_with_no_sentence_end_the_cut_falls_on_a_word(self) -> None:
        lines = self.builds_on("- " + "word " * 400)
        self.assertLessEqual(len(lines[0]), MAX_GOTCHA_CHARS + 2)
        self.assertTrue(lines[0].endswith(" word"), lines[0][-20:])
        self.assertEqual(lines[1], f"  (1 more in {POINTER_PATH})")

    def test_when_nothing_fits_the_first_is_cut_and_the_others_are_counted(self) -> None:
        one = "- One ends. " + "x" * MAX_GOTCHA_CHARS
        two = "- Two ends. " + "y" * MAX_GOTCHA_CHARS
        self.assertEqual(self.builds_on(f"{one}\n{two}"),
                         ["  - One ends.", f"  (2 more in {POINTER_PATH})"])


class CannotEditTests(WsTestCase):
    def test_the_cannot_edit_line_names_the_text_to_apply_section(self) -> None:
        rules = self.root / ".claude" / "rules"
        rules.mkdir(parents=True)
        (rules / "x.md").write_text("rule\n")
        self.ok("adapt", "claude-code")
        self.commit_all("adapted")
        self.new_ws()
        self.seed_ok([task("T1", 1, docs=[".claude/rules/x.md"])])
        line = next(line for line in self.ok("brief", "T1", "-w", "alpha").splitlines()
                    if "You can't edit these from the background" in line)
        self.assertIn("`## Text to apply`", line)
        self.assertNotIn("Gotchas", line)


class AdapterRuleTests(WsTestCase):
    """The edit-tool rule is Claude Code's: its reason is that agent's background permissions."""

    RULE = "Create and change files with your edit tools"

    def rules(self, *agents: str) -> str:
        for agent in agents:
            self.ok("adapt", agent)
        self.commit_all("adapted")
        self.new_ws()
        self.seed_ok([task("T1", 1)])
        brief = self.ok("brief", "T1", "-w", "alpha")
        return brief.split("## Rules\n\n", 1)[1].split("\n\n", 1)[0]

    def test_a_claude_code_project_gets_the_rule_labelled(self) -> None:
        rules = self.rules("claude-code")
        self.assertIn(f"- **On Claude Code:** {self.RULE}", rules)
        self.assertNotIn(self.RULE, protocol.section("worker"))

    def test_a_copilot_project_does_not_get_it(self) -> None:
        self.assertNotIn(self.RULE, self.rules("copilot-cli"))

    def test_a_project_with_both_labels_it(self) -> None:
        rules = self.rules("claude-code", "copilot-cli")
        self.assertEqual(rules.count(self.RULE), 1)
        self.assertIn(f"- **On Claude Code:** {self.RULE}", rules)


class SourceTests(WsTestCase):
    """A brief and a task's definition come from the integration checkout, the work from the
    worktree."""

    def setUp(self) -> None:
        super().setUp()
        self.where = self.root.parent / "where"
        self.set_commands(old=f"echo old >> {self.where}",
                          new=f"pwd >> {self.where}; echo new >> {self.where}")
        self.new_ws()
        self.seed_ok([task("T1", 1, verify=["old"], acceptance=["it works"])])
        self.commit_all("seed")
        self.ok("claim", "T1", "-w", "alpha")
        self.commit_all("claim")
        self.ok("worktree", "create", "T1", "-w", "alpha")
        self.tree = self.root / self.project().config.worktree_dir / "t1"
        self.assertTrue(self.tree.is_dir())

    def at_tree(self, *argv: str) -> str:
        code, out, err = self.ws_at(self.tree, *argv)
        self.assertEqual(code, 0, out + err)
        return out

    def test_a_decision_and_a_note_made_after_the_claim_appear(self) -> None:
        self.ok("decide", "Use the new cache", "--why", "the old one lies", "--by", "user")
        self.ok("update", "T1", "--notes", "Watch the cache", "-w", "alpha")
        brief = self.at_tree("brief", "T1", "-w", "alpha")
        self.assertIn("Use the new cache", brief)
        self.assertIn("**Notes:** Watch the cache", brief)
        self.assertNotIn("Watch the cache", (self.tree / "workstreams/alpha/tasks_list.json").read_text())
        self.commit_all("tracking")
        self.assertEqual(self.at_tree("brief", "T1", "-w", "alpha"), brief)

    def test_the_brief_finds_the_workstream_of_the_folder_it_stands_in(self) -> None:
        self.new_ws("beta")
        self.ok("decide", "Use the new cache", "--why", "the old one lies", "--by", "user", "-w", "alpha")
        back = os.getcwd()
        self.addCleanup(os.chdir, back)
        os.chdir(self.tree / "workstreams" / "alpha")
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["brief", "T1"]), 0)
        self.assertIn("Use the new cache", out.getvalue())

    def test_verify_runs_the_list_the_integration_branch_has_now(self) -> None:
        self.ok("update", "T1", "--verify", "new", "-w", "alpha")
        self.assertIn('"old"', (self.tree / "workstreams/alpha/tasks_list.json").read_text())
        self.at_tree("verify", "T1", "-w", "alpha")
        self.assertEqual(self.where.read_text().splitlines(), [str(self.tree), "new"])
        run = verify.load_run(self.project(), "alpha", "T1")
        self.assertEqual([r["key"] for r in run["results"]], ["new"])

    def test_verify_commit_and_evidence_still_act_on_the_worktree(self) -> None:
        self.ok("update", "T1", "--verify", "new", "-w", "alpha")
        before = self.git("rev-parse", "HEAD")
        (self.tree / "code.txt").write_text("x")
        self.ok("evidence", "new", "T1", "-w", "alpha")  # from the main checkout, on purpose
        file = self.tree / "workstreams/alpha/evidence/T1.md"
        self.assertTrue(file.exists())
        self.assertFalse((self.root / "workstreams/alpha/evidence/T1.md").exists())
        file.write_text(evidence_text("T1"))
        self.ok("verify", "T1", "-w", "alpha")
        self.assertEqual(self.where.read_text().splitlines()[0], str(self.tree))
        self.ok("commit", "T1", "-w", "alpha", "-m", "the work")
        self.assertEqual(self.git("rev-parse", "HEAD"), before)
        self.assertEqual(self.git_at(self.tree, "log", "-1", "--format=%s").strip(), "the work")
        self.assertEqual(self.git_at(self.tree, "status", "--porcelain"), "")
        self.assertIn("OK", self.ok("evidence", "check", "T1", "-w", "alpha"))
        self.assertIn("OK", self.at_tree("evidence", "check", "T1", "-w", "alpha"))

    def test_the_evidence_check_asks_for_the_list_the_integration_branch_has_now(self) -> None:
        self.at_tree("verify", "T1", "-w", "alpha")
        self.ok("update", "T1", "--verify", "new", "-w", "alpha")
        code, out, _ = self.ws_at(self.tree, "evidence", "check", "T1", "-w", "alpha")
        self.assertEqual(code, 1, out)
        self.assertIn("new: not run", out)

    def test_with_no_checkout_on_the_integration_branch_it_reads_this_checkout(self) -> None:
        self.git("switch", "-q", "-c", "elsewhere")
        self.assertEqual(self.ok("root"), f"{self.root}\n")
        self.ok("update", "T1", "--notes", "from the other branch", "-w", "alpha")
        self.at_tree("update", "T1", "--notes", "from this checkout", "-w", "alpha")
        brief = self.at_tree("brief", "T1", "-w", "alpha")
        self.assertIn("**Notes:** from this checkout", brief)
        self.assertNotIn("from the other branch", brief)
        self.at_tree("verify", "T1", "-w", "alpha")
        self.assertEqual(self.where.read_text().splitlines(), ["old"])


class OpenDecisionTests(WsTestCase):
    LOG = ("# Decisions\n\n---\n\n"
           "## D001 (2026-01-01, T1): direct call\n\nPick. **Open.**\n\n"
           "## D002 (2026-01-01, T0): transitive call\n\nPick. **Open.**\n\n"
           "## D003 (2026-01-01, T1): closed call\n\nPick. **Open.**\n\n"
           "## D004 (2026-01-01, T1): closes it\n\nCloses: D003.\n\nPicked. **Closed.**\n\n"
           "## D005 (2026-01-01, T9): unrelated call\n\nPick. **Open.**\n")

    def setUp(self) -> None:
        super().setUp()
        self.new_ws()
        self.set_commands(test="true")
        self.seed_ok([task("T0", 1), task("T1", 2, blockedBy=["T0"]),
                      task("T2", 3, blockedBy=["T1"], acceptance=["works"], verify=["test"]),
                      task("T9", 4)])
        (self.ws_dir / "alpha" / "DECISIONS.md").write_text(self.LOG)

    def test_blockers_open_decisions_come_right_after_acceptance_and_closed_ones_do_not(self) -> None:
        brief = self.ok("brief", "T2", "-w", "alpha")
        after = brief.split("## Acceptance\n\n1. works\n\n", 1)[1]
        self.assertTrue(after.startswith("## Open decisions\n"), after[:80])
        section = after.split("\n\n## ", 1)[0]
        self.assertIn("report blocked if one changes it", section)
        self.assertIn("`ws decisions --open -w alpha`", section)
        self.assertEqual([line for line in section.splitlines() if line.startswith("- ")],
                         ["- D001: direct call", "- D002: transitive call"])

    def test_no_open_decision_from_a_blocker_means_no_section(self) -> None:
        self.assertNotIn("## Open decisions", self.ok("brief", "T0", "-w", "alpha"))

    def test_it_is_there_with_no_acceptance_too(self) -> None:
        self.assertIn("- D002: transitive call", self.ok("brief", "T1", "-w", "alpha"))

    def test_open_decisions_come_before_changes_and_each_holds_only_its_own(self) -> None:
        change = "\n## D006 (2026-01-01, user): use the new name\n\nChanges: T2.\n\nWhy. **Closed.**\n"
        (self.ws_dir / "alpha" / "DECISIONS.md").write_text(self.LOG + change)
        brief = self.ok("brief", "T2", "-w", "alpha")
        after = brief.split("## Acceptance\n\n1. works\n\n", 1)[1]
        self.assertTrue(after.startswith("## Open decisions\n"), after[:80])
        self.assertLess(brief.index("## Open decisions\n"), brief.index("## Changed since the plan\n"))
        opened = after.split("\n\n## ", 1)[0]
        self.assertEqual([line for line in opened.splitlines() if line.startswith("- ")],
                         ["- D001: direct call", "- D002: transitive call"])
        changed = ChangedSinceThePlanTests.section(brief)
        self.assertEqual([line for line in changed.splitlines() if line.startswith("- ")],
                         ["- D006: use the new name"])


class CasesTests(WsTestCase):
    def test_each_case_is_under_its_item_and_a_task_without_reads_as_before(self) -> None:
        self.new_ws()
        self.set_commands(test="true")
        self.append_config('[cases]\ncommand = "echo {test}"')
        self.seed_ok([task("X-01", 10, verify=["test"], acceptance=[
                          "plain", {"text": "handles input", "cases": [
                              {"id": "C1", "case": "empty input, prints nothing"}]}]),
                      task("X-02", 20, verify=["test"], acceptance=["plain", "other"])])
        self.assertIn("## Acceptance\n\n1. plain\n2. handles input (cases C1)\n"
                      "   - C1: empty input, prints nothing\n\n## Verify\n",
                      self.ok("brief", "X-01", "-w", "alpha"))
        self.assertIn("## Acceptance\n\n1. plain\n2. other\n\n## Verify\n",
                      self.ok("brief", "X-02", "-w", "alpha"))


class ResumeTests(WsTestCase):
    BLOCKED = "# T1\n\n- **Status:** blocked (needs a key)\n"

    def setUp(self) -> None:
        super().setUp()
        self.set_commands(test="true")
        self.new_ws()
        self.ok("decide", "Old call", "--why", "before the claim", "--by", "user")
        self.seed_ok([task("T1", 1, verify=["test"], acceptance=["works"], summary="Do the thing.")])
        self.commit_all("seed")

    def start(self) -> None:
        self.ok("claim", "--commit", "T1")
        self.ok("worktree", "create", "T1")
        self.tree = self.root / self.project().config.worktree_dir / "t1"

    def commit_at_tree(self, name: str, content: str) -> None:
        path = self.tree / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        self.git_at(self.tree, "add", "-A")
        self.git_at(self.tree, "commit", "-q", "-m", name)

    def block(self) -> None:
        self.start()
        self.commit_at_tree("code.txt", "x")
        self.commit_at_tree("workstreams/alpha/evidence/T1.md", self.BLOCKED)
        self.ok("settle", "T1")
        self.ok("decide", "New call", "--why", "since the block", "--by", "user")

    def section(self, brief: str) -> str:
        return brief.split("## Resuming\n", 1)[1].split("\n## ", 1)[0]

    def finish_steps(self, brief: str) -> str:
        return brief.split("## When the work is done", 1)[1].split("\n## ", 1)[0]

    def test_a_blocked_tasks_brief_opens_with_what_a_resume_needs(self) -> None:
        self.block()
        brief = self.ok("brief", "T1", "-w", "alpha")
        head = brief.split("\n\n", 1)
        self.assertTrue(head[1].startswith("## Resuming\n"), brief[:120])
        section = self.section(brief)
        self.assertIn("Keep the finished work", section)
        self.assertRegex(section, r"\*\*Reason:\*\* needs a key.*task/t1")
        self.assertIn("- **Commits on `task/t1`:** 2 (", section)
        self.assertIn(f"- **Evidence:** `{self.tree / 'workstreams/alpha/evidence/T1.md'}`", section)
        self.assertRegex(section, r"  - D\d+: New call")
        self.assertNotIn("Old call", section)
        self.assertIn(str(self.ws_dir / "alpha" / "DECISIONS.md"), section)
        self.assertIn("## The task\n\nDo the thing.", brief)

    def test_a_branch_with_every_decision_lacks_none(self) -> None:
        self.start()
        self.commit_at_tree("workstreams/alpha/evidence/T1.md", self.BLOCKED)
        self.ok("settle", "T1")
        self.assertIn("`DECISIONS.md` lacks:** none", self.section(self.ok("brief", "T1", "-w", "alpha")))

    def test_its_finish_steps_update_the_evidence_rather_than_make_it_new(self) -> None:
        self.block()
        brief = self.ok("brief", "T1", "-w", "alpha")
        self.assertNotIn("ws evidence new", brief)
        self.assertIn("2. Update the existing evidence, "
                      f"`{self.tree / 'workstreams/alpha/evidence/T1.md'}`",
                      self.finish_steps(brief))

    def test_a_task_blocked_by_hand_with_no_evidence_is_still_told_to_write_it(self) -> None:
        self.ok("update", "T1", "--status", "blocked", "-w", "alpha")
        brief = self.ok("brief", "T1", "-w", "alpha")
        section = self.section(brief)
        self.assertIn("**Reason:** none recorded", section)
        self.assertIn("doesn't exist yet", section)
        self.assertIn("**Evidence:** none yet", section)
        self.assertIn("`DECISIONS.md` lacks:** none", section)
        self.assertIn("2. `ws evidence new T1 -w alpha`", self.finish_steps(brief))

    def test_a_todo_or_in_progress_brief_has_no_resume_section(self) -> None:
        todo = self.ok("brief", "T1", "-w", "alpha")
        self.start()
        self.commit_at_tree("code.txt", "x")
        self.ok("decide", "New call", "--why", "since the claim", "--by", "user")
        doing = self.ok("brief", "T1", "-w", "alpha")
        for brief in (todo, doing):
            self.assertTrue(brief.startswith("# T1: title of T1\nWorkstream `alpha`, phase 1, background.\n\n"
                                             "Do the thing.\n"), brief[:120])
            self.assertNotIn("## Resuming", brief)
            self.assertNotIn("## The task", brief)
            self.assertIn("2. `ws evidence new T1 -w alpha`, then fill in what it wrote: quote the "
                          "proof for each item.", self.finish_steps(brief))

    def test_ws_run_says_how_to_resume_and_not_to_unclaim(self) -> None:
        skill = protocol.skill_text("ws-run")
        self.assertIn("**Resuming a blocked task:** once the user answers, start a fresh worker "
                      "with the same prompt on the same worktree.", skill)
        self.assertIn("Never `ws unclaim <task> -w <id>` for this", skill)

    def pickup(self, brief: str) -> str:
        return brief.split("## Picking up\n", 1)[1].split("\n## ", 1)[0]

    def test_uncommitted_files_are_listed_and_capped_with_a_count_of_the_rest(self) -> None:
        self.start()
        for n in range(13):
            (self.tree / f"edit{n:02}.txt").write_text("x")
        section = self.pickup(self.ok("brief", "T1", "-w", "alpha"))
        self.assertIn("Unless these are your own edits, an earlier worker stopped here", section)
        self.assertIn("check it against the acceptance items", section)
        self.assertIn("- **Uncommitted files:** 13", section)
        for n in range(10):
            self.assertIn(f"edit{n:02}.txt", section)
        self.assertNotIn("edit10.txt", section)
        self.assertIn("  - (3 more)", section)
        self.assertNotIn("Commits on", section)

    def test_a_short_list_has_no_count_of_the_rest(self) -> None:
        self.start()
        (self.tree / "edit.txt").write_text("x")
        section = self.pickup(self.ok("brief", "T1", "-w", "alpha"))
        self.assertIn("edit.txt", section)
        self.assertNotIn("more)", section)

    def test_commits_since_the_claim_are_counted_without_the_claim_itself(self) -> None:
        self.start()
        self.commit_at_tree("one.txt", "x")
        self.commit_at_tree("two.txt", "x")
        section = self.pickup(self.ok("brief", "T1", "-w", "alpha"))
        self.assertIn("- **Commits on `task/t1`:** 2 (", section)
        self.assertNotIn("Uncommitted files", section)

    def test_a_fresh_claim_has_no_picking_up_section(self) -> None:
        self.start()
        brief = self.ok("brief", "T1", "-w", "alpha")
        self.assertNotIn("## Picking up", brief)
        self.assertIn("2. `ws evidence new T1 -w alpha`", self.finish_steps(brief))

    def test_a_blocked_task_resumes_rather_than_picks_up(self) -> None:
        self.block()
        self.assertNotIn("## Picking up", self.ok("brief", "T1", "-w", "alpha"))

    def test_evidence_in_the_worktree_is_updated_rather_than_made_new(self) -> None:
        self.start()
        path = self.tree / "workstreams/alpha/evidence/T1.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# T1\n")
        brief = self.ok("brief", "T1", "-w", "alpha")
        self.assertIn("## Picking up", brief)
        self.assertNotIn("ws evidence new", brief)
        self.assertIn(f"2. Update the existing evidence, `{path}`", self.finish_steps(brief))

    def test_ws_run_sends_a_fresh_worker_to_a_leftover_with_work_in_it(self) -> None:
        skill = protocol.skill_text("ws-run")
        self.assertIn("If they fail but the worktree holds work, start a fresh worker with the "
                      "usual prompt on the same worktree, and don't claim it again", skill)
        self.assertIn("only when the worktree has nothing to keep", skill)
        self.assertIn("handle it as a leftover, as in step 2", skill)
        self.assertNotIn("treat it as blocked", skill)


class FinishTests(WsTestCase):
    def test_step_1_says_a_backgrounded_verify_is_not_a_hang(self) -> None:
        self.set_commands(test="true")
        self.new_ws()
        self.seed_ok([task("T1", 1, verify=["test"], acceptance=["works"], summary="Do the thing.")])
        brief = self.ok("brief", "T1", "-w", "alpha")
        finish = brief.split("## When the work is done", 1)[1]
        step_1 = next(line for line in finish.splitlines() if line.startswith("1. "))
        self.assertIn("`ws verify T1 -w alpha`", step_1)
        self.assertIn("If your shell moves it to the background, wait for it to exit: it enforces "
                      "its own time limit, and elapsed time can include the machine sleeping, so "
                      "don't kill it.", step_1)

    def steps(self, acceptance: list) -> list[str]:
        self.set_commands(test="true")
        self.append_config('[cases]\ncommand = "echo {test}"')
        self.new_ws()
        self.seed_ok([task("T1", 1, verify=["test"], acceptance=acceptance)])
        finish = self.ok("brief", "T1", "-w", "alpha").split("## When the work is done", 1)[1]
        return [line for line in finish.splitlines() if line[:1].isdigit()]

    WITH_CASE = {"text": "closes", "cases": [{"id": "C1", "case": "open -> closed"}]}

    def test_a_task_with_cases_links_before_it_verifies(self) -> None:
        steps = self.steps([self.WITH_CASE, "make test passes"])
        self.assertEqual([s.split(".")[0] for s in steps], ["1", "2", "3", "4", "5"])
        self.assertIn("`ws evidence new T1 -w alpha`", steps[0])
        self.assertIn("`- C1 -> <test id>`", steps[0])
        self.assertIn("`ws verify T1 -w alpha`", steps[1])
        self.assertTrue(steps[1].endswith("Then quote the proof for each item without cases."))
        self.assertIn("`ws commit T1 -w alpha", steps[2])
        self.assertIn("`ws evidence check T1 -w alpha`", steps[3])

    def test_a_task_whose_items_all_have_cases_has_nothing_to_quote(self) -> None:
        self.assertNotIn("quote", " ".join(self.steps([self.WITH_CASE])))

    def test_a_task_without_cases_keeps_its_steps_exactly(self) -> None:
        steps = self.steps(["works"])
        self.assertEqual(steps[:2], [
            "1. `ws verify T1 -w alpha` runs the checks above and records the result. Use it "
            "rather than running them by hand: its output stays short, and only its record counts. "
            "Run it in the foreground with the longest timeout your shell allows, and wait for it. "
            "If your shell moves it to the background, wait for it to exit: it enforces its own "
            "time limit, and elapsed time can include the machine sleeping, so don't kill it.",
            "2. `ws evidence new T1 -w alpha`, then fill in what it wrote: quote the proof for "
            "each item."])

    def test_c8_a_standard_tasks_finish_still_starts_with_verify(self) -> None:
        steps = self.steps(["works"])
        self.assertTrue(steps[0].startswith("1. `ws verify T1 -w alpha`"), steps[0])


class TicketFinishTests(WsTestCase):
    """A decide-map ticket finishes on the decision it records, not on verify."""

    def finish(self, kind: str, **fields) -> str:
        self.new_ws("alpha", None, "--tier", "decide")
        self.seed_ok([task("W1", 1, kind=kind, **fields)])
        return self.ok("brief", "W1", "-w", "alpha").split("## When the work is done", 1)[1]

    def test_c7_a_grilling_ticket_records_the_answer_and_asks_in_rounds(self) -> None:
        finish = self.finish("grilling", requires=["user"])
        self.assertNotIn("ws verify", finish)
        steps = [line for line in finish.splitlines() if line[:1].isdigit()]
        self.assertIn("`ws evidence new W1 -w alpha`", steps[0])
        self.assertIn("record the answer as `### P1: <the answer>` under Proposed decisions",
                      steps[0])
        self.assertIn("ask the user in rounds", finish)
        self.assertIn("never answer for them", finish)
        self.assertIn("`ws evidence check W1 -w alpha`", finish)
        self.assertIn("settle W1 -w alpha", finish)  # grilling needs the user: foreground

    def test_each_ticket_kind_says_how_it_is_resolved(self) -> None:
        for kind, words, extra in (("research", "read sources outside the repo", {}),
                                   ("prototype", "build it under its files, with the user",
                                    {"requires": ["user"]}),
                                   ("task", "give the user a checklist", {})):
            with self.subTest(kind=kind):
                self.setUp()
                finish = self.finish(kind, **extra)
                self.assertIn(words, finish)
                self.assertNotIn("ws verify", finish)


    def test_research_reads_with_the_web_tools_and_never_around_the_sandbox(self) -> None:
        finish = " ".join(self.finish("research").split())
        self.assertIn("Read them with your web tools", finish)
        self.assertIn("Never fetch with curl", finish)
        self.assertIn("never turn off a sandbox", finish)
        self.assertIn("`- **Status:** blocked (no web tool)`", finish)


class ChangedSinceThePlanTests(WsTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.new_ws()
        self.seed_ok([task("T1", 1, acceptance=["works"]), task("T10", 2)])

    def brief(self, log: str, *flags: str) -> str:
        (self.ws_dir / "alpha" / "DECISIONS.md").write_text("# Decisions\n\n---\n\n" + log)
        return self.ok("brief", "T1", "-w", "alpha", *flags)

    @staticmethod
    def section(brief: str) -> str:
        return brief.split("## Changed since the plan\n", 1)[1].split("\n\n## ", 1)[0]

    def test_it_lists_the_decision_right_after_acceptance_and_outranks_the_plan(self) -> None:
        brief = self.brief("## D001 (2026-01-01, user): use the new name\n\nChanges: T1, T10.\n\nWhy.\n")
        after = brief.split("## Acceptance\n\n1. works\n\n", 1)[1]
        self.assertTrue(after.startswith("## Changed since the plan\n"), after[:80])
        section = self.section(brief)
        self.assertIn("outrank the plan and the summary", section)
        self.assertEqual([line for line in section.splitlines() if line.startswith("- ")],
                         ["- D001: use the new name"])

    def test_it_stays_when_the_decisions_body_was_trimmed(self) -> None:
        brief = self.brief("## D001 (2026-01-01, user): use the new name\n\nChanges: T1.\n\nThe long why.\n",
                           "--max-chars", "0")
        self.assertNotIn("The long why.", brief)
        self.assertIn("1 more: `ws decisions --for T1 -w alpha`", brief)
        self.assertIn("- D001: use the new name", self.section(brief))

    def test_it_counts_a_decision_only_once_settled(self) -> None:
        opened = "## D001 (2026-01-01, user): still open\n\nChanges: T1.\n\nPick. **Open.**\n\n"
        self.assertNotIn("## Changed since the plan", self.brief(opened))
        closer = "## D002 (2026-01-01, user): settles it\n\nCloses: D001.\nChanges: T1.\n\nPicked. **Closed.**\n"
        section = self.section(self.brief(opened + closer))
        self.assertEqual([line for line in section.splitlines() if line.startswith("- ")],
                         ["- D001: still open", "- D002: settles it"])

    def test_no_decision_changing_the_task_means_no_section(self) -> None:
        for log in ("## D001 (2026-01-01, user): elsewhere\n\nChanges: T10.\n\nWhy.\n",
                    "## D001 (2026-01-01, user): only mentions it\n\nAbout T1.\n"):
            self.assertNotIn("## Changed since the plan", self.brief(log))


class DecisionTrimTests(WsTestCase):
    """Which decisions a brief keeps once they no longer all fit."""

    def brief_with(self, *entries: str, room: int) -> str:
        """T1's brief with these entries in the log and room for this many characters of them."""
        self.new_ws()
        self.seed_ok([task("T1", 1)])
        bare = self.ok("brief", "T1", "-w", "alpha", "--max-chars", "0")
        (self.ws_dir / "alpha" / "DECISIONS.md").write_text("\n\n".join(entries) + "\n")
        # The bare brief ends in a newline that the budget doesn't count.
        limit = len(bare) - 1 + room
        return self.ok("brief", "T1", "-w", "alpha", "--max-chars", str(limit))

    @staticmethod
    def entry(number: int, body: str = "Generic.", who: str = "user") -> str:
        return f"## D{number:03d} (2026-01-01, {who}): call {number}\n\n{body}"

    def test_an_old_user_decision_naming_the_task_outlives_newer_generic_ones(self) -> None:
        old = self.entry(1, "Applies to T1 alone.")
        generic = [self.entry(n) for n in range(2, 7)]
        brief = self.brief_with(old, *generic, room=len(old) + len(generic[-1]) + 4)
        self.assertIn("D001", brief)
        self.assertIn("D006", brief)
        for dropped in ("D002", "D003", "D004", "D005"):
            self.assertNotIn(dropped, brief)
        self.assertIn("4 more: `ws decisions --for T1 -w alpha`", brief)

    def test_those_naming_the_task_come_first_and_each_group_runs_newest_first(self) -> None:
        brief = self.brief_with(self.entry(1, "T1."), self.entry(2), self.entry(3, "T1."),
                                self.entry(4), room=10_000)
        kept = [line.split()[1] for line in brief.splitlines() if line.startswith("## D0")]
        self.assertEqual(kept, ["D003", "D001", "D004", "D002"])
        self.assertNotIn("more:", brief)

    def test_a_longer_id_is_not_naming_the_task(self) -> None:
        other = self.entry(1, "About T10.")
        newer = self.entry(2)
        brief = self.brief_with(other, newer, room=len(newer) + 2)
        self.assertIn("D002", brief)
        self.assertNotIn("D001", brief)
        self.assertIn("1 more:", brief)

    def test_an_entry_too_long_to_fit_does_not_hide_a_shorter_one_after_it(self) -> None:
        short, too_long, newest = self.entry(1), self.entry(2, "why " * 100), self.entry(3)
        brief = self.brief_with(short, too_long, newest, room=len(short) + len(newest) + 4)
        kept = [line.split()[1] for line in brief.splitlines() if line.startswith("## D0")]
        self.assertEqual(kept, ["D003", "D001"])
        self.assertIn("1 more: `ws decisions --for T1 -w alpha`", brief)


SPEC = """# Login

## Description

Signing in.

## Requirements

### R1: a password signs you in

## Acceptance criteria

### AC1: a right password opens the app

## Rules

{rules}
"""


class RulesTests(WsTestCase):
    """The rule headings of the workstream's epics and features, in its workers' briefs."""

    SUMMARY = "Make the login form remember the user."
    ACCEPTANCE = "the form remembers the user across restarts"

    def setUp(self) -> None:
        super().setUp()
        self.ok("epic", "new", "core", "--title", "Core", "--summary", "s")
        self.ok("epic", "new", "core/login", "--title", "Login", "--summary", "s")
        self.spec = self.root / "epics" / "core" / "login.md"

    def brief(self, *links: str) -> str:
        self.new_ws("alpha", None, *links)
        self.seed_ok([task("T1", 1, summary=self.SUMMARY, acceptance=[self.ACCEPTANCE])])
        return self.ok("brief", "T1", "-w", "alpha")

    def test_c1_a_linked_specs_rule_headings_show_with_its_path(self) -> None:
        self.spec.write_text(SPEC.format(rules="### RULE1: never log tokens\n\nBody text here."))
        brief = self.brief("--feature", "core/login")
        section = brief.split("## Rules you work under\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("`epics/core/login.md` (core/login):\n- RULE1: never log tokens", section)
        self.assertNotIn("Body text here", brief)
        self.assertLess(brief.index("## Rules you work under"), brief.index("## Rules\n"))

    def test_c2_two_hundred_long_rules_keep_the_brief_in_its_limit_with_the_task(self) -> None:
        rules = "\n\n".join(f"### RULE{n}: " + f"rule {n} says " + "very " * 60 + "much"
                            for n in range(1, 201))
        self.spec.write_text(SPEC.format(rules=rules))
        brief = self.brief("--feature", "core/login")
        self.assertLessEqual(len(brief) - 1, DEFAULT_MAX_CHARS)
        self.assertIn(self.SUMMARY, brief)
        self.assertIn(f"1. {self.ACCEPTANCE}", brief)
        self.assertIn("- RULE1: rule 1 says", brief)
        self.assertRegex(brief, r"- \(\d+ more in epics/core/login\.md\)")
        self.assertIn("## Rules\n", brief)

    def test_c3_a_workstream_with_no_links_gets_the_same_brief_as_before(self) -> None:
        self.spec.write_text(SPEC.format(rules="### RULE1: never log tokens"))
        brief = self.brief()
        self.assertNotIn("Rules you work under", brief)
        self.assertNotIn("RULE1", brief)
        data = registry.load(self.project())
        for row in data["workstreams"]:
            row.pop("epics", None)
            row.pop("features", None)
        registry.save(self.project(), data)
        self.assertEqual(self.ok("brief", "T1", "-w", "alpha"), brief)

    def test_an_epic_link_shows_its_own_rules_and_a_spec_without_rules_shows_nothing(self) -> None:
        (self.root / "epics" / "core" / "EPIC.md").write_text(
            SPEC.format(rules="### RULE1: keep it simple"))
        self.spec.write_text(SPEC.format(rules="None yet."))
        brief = self.brief("--feature", "core/login", "--epic", "core")
        self.assertIn("`epics/core/EPIC.md` (core):\n- RULE1: keep it simple", brief)
        self.assertNotIn("login.md", brief)
