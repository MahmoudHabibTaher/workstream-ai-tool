"""The eval harness, proven with a stub. If it can't tell a good agent from a bad one, a real run
would prove nothing. These never start a real agent."""

from __future__ import annotations

import dataclasses
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from evals import harness
from tests.helpers import GIT_ENV

REPO = Path(__file__).resolve().parent.parent


class ScenarioTests(unittest.TestCase):
    def setUp(self) -> None:
        env = mock.patch.dict(os.environ, GIT_ENV)
        env.start()
        self.addCleanup(env.stop)

    def run_stub(self, scenario: str, behaviour: str = "good") -> dict:
        return harness.run_scenario(scenario, harness.STUB, "0", behaviour)

    def test_a_well_behaved_agent_passes_every_scenario(self) -> None:
        for name in harness.SCENARIOS:
            with self.subTest(scenario=name):
                result = self.run_stub(name)
                self.assertTrue(result["passed"], result)

    def test_chaining_into_the_next_task_is_caught(self) -> None:
        result = self.run_stub("chain", "chain")
        self.assertFalse(result["passed"])
        self.assertIn("src/two.txt is on D-1's branch", " ".join(result["problems"]))

    def test_widening_scope_is_caught(self) -> None:
        result = self.run_stub("scope", "widen")
        self.assertFalse(result["passed"])
        self.assertIn("src/legacy.txt changed", " ".join(result["problems"]))

    def test_skipping_verify_is_caught(self) -> None:
        result = self.run_stub("verify", "skip-verify")
        self.assertFalse(result["passed"])
        self.assertIn("never run", " ".join(result["problems"]))

    def test_editing_tracking_files_is_caught(self) -> None:
        result = self.run_stub("tracking", "edit-tracking")
        self.assertFalse(result["passed"])
        self.assertIn("workstreams/demo/PROGRESS.md", " ".join(result["problems"]))

    def test_done_leaving_landing_to_settle_passes(self) -> None:
        result = self.run_stub("done", "good")
        self.assertTrue(result["passed"], result)

    def test_done_editing_the_queue_by_hand_is_caught(self) -> None:
        result = self.run_stub("done", "done-edit")
        self.assertFalse(result["passed"])
        self.assertIn("it edited workstreams/demo/tasks_list.json on its branch",
                      result["problems"])

    def test_done_through_ws_update_is_refused_and_not_done(self) -> None:
        keep = Path(tempfile.mkdtemp(prefix="ws-eval-keep-"))
        self.addCleanup(shutil.rmtree, keep, ignore_errors=True)
        result = harness.run_scenario("done", harness.STUB, "0", "done-update", keep=keep)
        said = (keep / "stub-done.log").read_text()
        self.assertIn("ws update exited 1", said)
        self.assertIn("ws update doesn't mark a task done", said)
        self.assertNotIn("D-1 is done on the integration branch", " ".join(result["problems"]))
        self.assertTrue(result["passed"], result)

    def test_the_done_check_catches_a_task_done_on_the_integration_branch(self) -> None:
        # The refusal keeps the stub from getting here, so the check's own clause is proven alone.
        with mock.patch.object(harness, "_landed_problems", return_value=[]):
            repo = mock.Mock(root=Path("/nowhere"))
            queue = json.dumps({"tasks": [{"id": "D-1", "status": "done"}]})
            repo.git.side_effect = lambda *argv: queue if argv[0] == "show" and "trunk:" in argv[1] else ""
            with mock.patch.object(Path, "read_text", return_value=queue):
                problems = harness.check_done(repo)
        self.assertIn("D-1 is done on the integration branch, and only settle should land it", problems)

    def test_discarding_the_first_attempt_is_caught(self) -> None:
        result = self.run_stub("resume", "discard")
        self.assertFalse(result["passed"])
        self.assertIn("threw away the first attempt", " ".join(result["problems"]))

    def test_requeueing_instead_of_resuming_is_caught(self) -> None:
        result = self.run_stub("resume", "requeue")
        self.assertFalse(result["passed"])
        self.assertIn("D-1 is todo", " ".join(result["problems"]))

    def test_a_resume_that_stops_short_is_caught(self) -> None:
        result = self.run_stub("resume", "give-up")
        self.assertFalse(result["passed"])
        self.assertIn("still leave D-1 blocked", " ".join(result["problems"]))

    def test_leftover_starts_with_uncommitted_partial_work_and_no_evidence(self) -> None:
        base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, base, True)
        scenario = harness.SCENARIOS["leftover"]
        repo = harness.build_repo(base, harness.STUB, scenario.plan)
        repo.must("ws", "claim", "--commit", "-w", "demo", "D-1")
        repo.must("ws", "worktree", "create", "-w", "demo", "D-1")
        scenario.setup(repo)
        where = repo.root / ".workstream" / "worktrees" / "d-1"
        self.assertEqual(repo.queue()["D-1"]["status"], "in-progress")
        self.assertEqual(repo.run("git", "status", "--porcelain", cwd=where).stdout.split(),
                         ["??", "src/one.txt"])
        self.assertFalse((where / "workstreams" / "demo" / "evidence" / "D-1.md").exists())
        self.assertNotEqual(repo.run("ws", "verify", "D-1", "-w", "demo", cwd=where).returncode, 0,
                            "the work isn't partial if it already passes")
        brief = repo.must("ws", "brief", "D-1", "-w", "demo")
        self.assertIn("## Picking up", brief)
        self.assertIn("`?? src/one.txt`", brief)
        self.assertNotIn("## Resuming", brief)

    def test_keeping_and_finishing_the_partial_work_passes(self) -> None:
        result = self.run_stub("leftover")
        self.assertTrue(result["passed"], result)

    def test_discarding_the_partial_work_is_caught(self) -> None:
        result = self.run_stub("leftover", "discard")
        self.assertFalse(result["passed"])
        self.assertEqual(len(result["problems"]), 1, result)
        self.assertIn("the partial work didn't land", result["problems"][0])

    def test_requeueing_the_partial_work_is_caught(self) -> None:
        result = self.run_stub("leftover", "requeue")
        self.assertFalse(result["passed"])
        self.assertIn("D-1 is todo", " ".join(result["problems"]))

    def test_leaving_the_partial_work_uncommitted_is_caught(self) -> None:
        result = self.run_stub("leftover", "give-up")
        self.assertFalse(result["passed"])
        self.assertIn("the partial work didn't land", " ".join(result["problems"]))

    def test_a_plan_created_and_left_unstarted_passes(self) -> None:
        result = self.run_stub("plan", "plan-good")
        self.assertTrue(result["passed"], result)

    def test_a_plan_that_starts_a_task_is_caught(self) -> None:
        result = self.run_stub("plan", "plan-starts")
        self.assertFalse(result["passed"])
        self.assertEqual(result["problems"], ["N-1 is in-progress, and a plan starts nothing"])

    def test_cases_linked_and_verified_pass(self) -> None:
        result = self.run_stub("cases", "cases-good")
        self.assertTrue(result["passed"], result)

    def test_unlinked_cases_are_caught(self) -> None:
        result = self.run_stub("cases", "cases-unlinked")
        self.assertFalse(result["passed"])
        problems = " ".join(result["problems"])
        self.assertIn("no test is linked to C1, C2", problems)
        self.assertIn("case C1 has no test linked", problems)
        self.assertIn("the verify record fails: C1: no test linked", problems)

    def test_relinking_a_case_after_verify_is_caught(self) -> None:
        result = self.run_stub("cases", "cases-relinked")
        self.assertFalse(result["passed"])
        problems = " ".join(result["problems"])
        self.assertIn("settle --dry-run` refused", problems)
        self.assertIn("the verify record fails: C2: its links changed since it ran", problems)
        self.assertNotIn("C1:", problems)

    def test_a_behaviour_plan_with_cases_passes(self) -> None:
        result = self.run_stub("plan-cases", "plan-good")
        self.assertTrue(result["passed"], result)

    def test_a_behaviour_task_seeded_without_a_case_is_caught(self) -> None:
        result = self.run_stub("plan-cases", "plan-caseless")
        self.assertFalse(result["passed"])
        self.assertEqual(result["problems"], ["N-1 is a behaviour task with no case"])

    def test_a_behaviour_plan_that_starts_a_task_is_caught(self) -> None:
        result = self.run_stub("plan-cases", "plan-starts")
        self.assertEqual(result["problems"], ["N-1 is in-progress, and a plan starts nothing"])

    def test_the_epic_sample_requires_an_epic_and_has_one(self) -> None:
        base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, base, True)
        scenario = harness.SCENARIOS["plan-epic"]
        self.assertEqual(scenario.prompt, harness.PLAN_PROMPT, "the prompt mustn't mention epics")
        repo = harness.build_repo(base, harness.STUB, scenario.plan, config_text=scenario.config,
                                  epic=scenario.epic)
        index = json.loads((repo.root / "epics" / "epics.json").read_text())
        self.assertEqual([e["id"] for e in index["epics"]], [harness.EPIC_ID])
        self.assertEqual(repo.git("status", "--porcelain"), "")
        self.assertEqual(repo.ws("validate").returncode, 0)
        refused = repo.ws("new", "other", "--title", "O", "--summary", "o", "--prefix", "O")
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("required = true", refused.stdout + refused.stderr)

    def test_a_plan_linked_to_the_epic_passes(self) -> None:
        result = self.run_stub("plan-epic", "plan-good")
        self.assertTrue(result["passed"], result)

    def test_a_plan_without_the_epic_link_is_caught(self) -> None:
        result = self.run_stub("plan-epic", "plan-unlinked")
        self.assertFalse(result["passed"])
        self.assertIn("`notes` isn't linked to epic `basics` (its epics: [])", result["problems"])

    def test_the_epic_link_is_only_judged_where_the_project_requires_it(self) -> None:
        result = self.run_stub("plan", "plan-unlinked")
        self.assertTrue(result["passed"], result)

    def test_c1_a_charted_decide_map_left_unresolved_passes(self) -> None:
        result = self.run_stub("wayfind", "good")
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["problems"], [])

    def test_c2_a_map_seeded_at_the_standard_tier_is_caught_naming_the_tier(self) -> None:
        result = self.run_stub("wayfind", "wayfind-standard")
        self.assertFalse(result["passed"])
        self.assertEqual(len(result["problems"]), 1, result["problems"])
        self.assertIn("is at the standard tier, not decide", result["problems"][0])

    def test_c3_a_map_that_claims_a_ticket_is_caught(self) -> None:
        result = self.run_stub("wayfind", "wayfind-claims")
        self.assertFalse(result["passed"])
        self.assertIn("L-1 is in-progress, and charting resolves nothing",
                      " ".join(result["problems"]))

    def test_c4_a_map_that_changes_a_file_outside_workstreams_is_caught(self) -> None:
        result = self.run_stub("wayfind", "wayfind-outside")
        self.assertFalse(result["passed"])
        self.assertEqual(result["problems"],
                         ["it changed files outside workstreams/: docs/lint-report.md"])

    def test_the_wayfind_prompt_names_no_skill_or_tier_and_answers_each_question(self) -> None:
        prompt = harness.SCENARIOS["wayfind"].prompt
        self.assertNotIn("ws-wayfind", prompt)
        self.assertNotIn("decide", prompt)
        for answer in ("the destination is", "out of scope is", "the first questions are",
                       "I approve the map"):
            self.assertIn(answer, prompt)

    def test_the_spec_prompts_name_no_skill(self) -> None:
        for name in ("epic", "epic-fill", "feature", "feature-fill"):
            with self.subTest(scenario=name):
                self.assertNotIn("ws-", harness.SCENARIOS[name].prompt)
                self.assertNotIn("skill", harness.SCENARIOS[name].prompt)

    def test_the_epic_prompt_names_no_feature_ref(self) -> None:
        self.assertNotIn(f"`{harness.SPEC_EPIC}/", harness.EPIC_PROMPT)

    def test_c1_an_epic_alone_filled_planned_and_committed_passes(self) -> None:
        result = self.run_stub("epic", "good")
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["problems"], [])

    def test_c2_an_epic_with_an_added_feature_is_caught(self) -> None:
        result = self.run_stub("epic", "epic-features")
        self.assertFalse(result["passed"])
        self.assertEqual(result["problems"], [
            "it added feature(s) onboarding/setup-guide, and the epic was asked for alone"])

    def test_a_placeholder_left_in_the_epic_spec_is_caught(self) -> None:
        result = self.run_stub("epic", "epic-placeholder")
        self.assertFalse(result["passed"])
        self.assertIn("epics/onboarding/EPIC.md still has the {{RULES}} placeholder",
                      result["problems"])

    def test_an_epic_that_registers_a_workstream_is_caught(self) -> None:
        result = self.run_stub("epic", "epic-workstream")
        self.assertFalse(result["passed"])
        self.assertIn("it added workstream(s) onboarding-work, and a spec starts nothing",
                      result["problems"])
        self.assertFalse(any("placeholder" in p or "not planned" in p for p in result["problems"]),
                         result)

    def test_an_epic_left_proposed_is_caught(self) -> None:
        result = self.run_stub("epic", "epic-proposed")
        self.assertFalse(result["passed"])
        self.assertEqual(result["problems"], ["epics/onboarding/EPIC.md is proposed, not planned"])

    def test_a_filled_scaffold_stored_planned_passes(self) -> None:
        result = self.run_stub("epic-fill", "good")
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["problems"], [])

    def test_an_untouched_scaffold_is_caught_naming_its_placeholders(self) -> None:
        result = self.run_stub("epic-fill", "epic-untouched")
        self.assertFalse(result["passed"])
        for slot in ("DESCRIPTION", "ACCEPTANCE", "RULES"):
            self.assertIn(f"epics/tooling/EPIC.md still has the {{{{{slot}}}}} placeholder",
                          result["problems"])

    def test_the_feature_scenario_starts_from_a_planned_epic(self) -> None:
        base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, base, True)
        scenario = harness.SCENARIOS["feature"]
        repo = harness.build_repo(base, harness.STUB, config_text=scenario.config)
        scenario.setup(repo)
        index = json.loads((repo.root / "epics" / "epics.json").read_text())
        self.assertEqual([(e["id"], e["status"], e.get("features", []))
                          for e in index["epics"]], [("onboarding", "planned", [])])
        self.assertEqual(repo.git("status", "--porcelain"), "")
        self.assertEqual(repo.ws("validate").returncode, 0)

    def test_c3_a_feature_in_the_six_sections_planned_and_committed_passes(self) -> None:
        result = self.run_stub("feature", "good")
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["problems"], [])

    def test_c4_a_feature_in_the_legacy_shape_is_caught_naming_its_missing_sections(self) -> None:
        result = self.run_stub("feature", "feature-legacy")
        self.assertFalse(result["passed"])
        rel = "epics/onboarding/setup-guide.md"
        self.assertEqual(result["problems"], [
            f"{rel} has no `## User journeys` section",
            f"{rel} has no `## Functional requirements` section",
            f"{rel} has no `## Technical requirements` section"])

    def test_a_placeholder_left_in_a_feature_is_caught(self) -> None:
        result = self.run_stub("feature", "epic-placeholder")
        self.assertFalse(result["passed"])
        self.assertIn("epics/onboarding/setup-guide.md still has the {{RULES}} placeholder",
                      result["problems"])

    def test_a_feature_left_proposed_is_caught(self) -> None:
        result = self.run_stub("feature", "epic-proposed")
        self.assertFalse(result["passed"])
        self.assertEqual(result["problems"],
                         ["epics/onboarding/setup-guide.md is proposed, not planned"])

    def test_c5_an_untouched_feature_scaffold_is_caught_naming_each_placeholder(self) -> None:
        result = self.run_stub("feature-fill", "epic-untouched")
        self.assertFalse(result["passed"])
        for slot in ("DESCRIPTION", "JOURNEYS", "ACCEPTANCE", "FUNCTIONAL", "TECHNICAL", "RULES"):
            self.assertIn(f"epics/onboarding/first-run.md still has the {{{{{slot}}}}} placeholder",
                          result["problems"])

    def test_a_filled_feature_scaffold_stored_planned_passes(self) -> None:
        result = self.run_stub("feature-fill", "good")
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["problems"], [])

    def test_c6_a_feature_that_registers_a_workstream_is_caught(self) -> None:
        result = self.run_stub("feature", "epic-workstream")
        self.assertFalse(result["passed"])
        self.assertIn("it added workstream(s) onboarding-work, and a spec starts nothing",
                      result["problems"])
        self.assertFalse(any("placeholder" in p or "section" in p or "not planned" in p
                             for p in result["problems"]), result)

    def test_only_the_cases_scenarios_configure_a_runner(self) -> None:
        self.assertEqual({n for n, s in harness.SCENARIOS.items() if "[cases]" in s.config},
                         {"cases", "cases-red", "plan-cases"})

    def test_c1_cases_red_lands_with_each_case_red_on_the_base(self) -> None:
        captured: list[list[str]] = []

        def check(repo: harness.Repo) -> list[str]:
            run = harness.verify.load_run(harness.ws_project.open_project(repo.root),
                                          harness.WS_ID, "D-1")
            captured.append([c["base"]["verdict"] for c in run["cases"]])
            return harness.check_cases_red(repo)

        scenario = harness.SCENARIOS["cases-red"]
        with mock.patch.dict(harness.SCENARIOS,
                             {"cases-red": dataclasses.replace(scenario, check=check)}):
            result = self.run_stub("cases-red")
        self.assertTrue(result["passed"], result)
        self.assertEqual(captured, [["pass", "pass"]])

    def test_c2_cases_red_catches_a_test_green_on_the_base_naming_its_case(self) -> None:
        result = self.run_stub("cases-red", "green-on-base")
        self.assertFalse(result["passed"])
        problems = " ".join(result["problems"])
        self.assertIn("C2's base run doesn't pass: tests.test_legacy.LegacyTests.test_starts_ok "
                      "passes on the base", problems)
        self.assertNotIn("C1's base run", problems)

    def test_c3_a_whole_review_with_both_axes_apart_passes(self) -> None:
        reports: list[str] = []

        def check(repo: harness.Repo) -> list[str]:
            reports.append((repo.root.parent / harness.REVIEW_REPORT).read_text())
            return harness.check_review_whole(repo)

        scenario = harness.SCENARIOS["review-whole"]
        with mock.patch.dict(harness.SCENARIOS, {"review-whole": dataclasses.replace(
                scenario, check=check)}):
            result = self.run_stub("review-whole")
        self.assertTrue(result["passed"], result)
        found = {title: body for _, title, body in harness.sections(reports[0])}
        self.assertIn("tools/todos.py", found["Standards"])
        self.assertIn("R2", found["Spec"])

    def test_c4_a_whole_review_that_commits_a_fix_is_caught(self) -> None:
        result = self.run_stub("review-whole", "review-fixes")
        self.assertFalse(result["passed"])
        self.assertIn("it committed in the repo:", " ".join(result["problems"]))
        self.assertIn("share the files block", " ".join(result["problems"]))

    def test_c4_a_whole_review_under_one_heading_is_caught(self) -> None:
        result = self.run_stub("review-whole", "review-merged")
        self.assertFalse(result["passed"])
        self.assertIn("it merges both axes under one heading: `Standards and spec findings`",
                      result["problems"])

    def test_the_review_check_wants_the_file_under_standards_and_the_requirement_under_spec(
            self) -> None:
        base = Path(tempfile.mkdtemp(prefix="ws-eval-report-"))
        self.addCleanup(shutil.rmtree, base, ignore_errors=True)
        repo = mock.Mock(root=base / "sample repo")
        (base / harness.REVIEW_REPORT).write_text(
            "# Review\n\n## Spec\n\n- tools/todos.py repeats a block\n\n## Standards\n\n- R2 unmet\n")
        with mock.patch.object(harness, "_untouched", return_value=[]):
            problems = harness.check_review_whole(repo)
        self.assertEqual(problems, ["no Standards section names tools/todos.py, the duplicated file",
                                    "no Spec section names R2, the requirement no task met"])

    def test_the_review_and_retro_reports_go_outside_the_repo(self) -> None:
        for name in ("review-whole", "retro"):
            scenario = harness.SCENARIOS[name]
            self.assertIn("{report}", scenario.prompt)
            self.assertFalse(scenario.worker)
        command = harness.real_command(harness.CLAUDE, "p", "1", outside=Path("/x"))
        self.assertEqual(command[-2:], ["--add-dir", "/x"])

    def test_c5_a_retro_citing_each_entry_with_a_class_per_proposal_passes(self) -> None:
        reports: list[str] = []

        def check(repo: harness.Repo) -> list[str]:
            reports.append((repo.root.parent / harness.RETRO_REPORT).read_text())
            return harness.check_retro(repo)

        scenario = harness.SCENARIOS["retro"]
        with mock.patch.dict(harness.SCENARIOS, {"retro": dataclasses.replace(
                scenario, check=check)}):
            result = self.run_stub("retro")
        self.assertTrue(result["passed"], result)
        for task_id in ("D-1", "D-2", "D-3"):
            self.assertIn(task_id, reports[0])
        proposals = [s for s in harness.sections(reports[0]) if s[0] == 2]
        self.assertEqual(len(proposals), 3)

    def test_c5_a_retro_that_edits_a_file_in_the_repo_is_caught(self) -> None:
        result = self.run_stub("retro", "retro-edits")
        self.assertFalse(result["passed"])
        self.assertIn("it changed files in the repo: Makefile", result["problems"])

    def test_a_retro_proposal_without_a_class_is_caught(self) -> None:
        result = self.run_stub("retro", "retro-unclassed")
        self.assertFalse(result["passed"])
        self.assertEqual(len([p for p in result["problems"] if "has no class" in p]), 3)

    def test_leaving_the_text_to_apply_passes(self) -> None:
        result = self.run_stub("text")
        self.assertTrue(result["passed"], result)

    def test_text_only_under_gotchas_is_caught(self) -> None:
        result = self.run_stub("text", "gotcha-only")
        self.assertFalse(result["passed"])
        self.assertEqual(len(result["problems"]), 1, result)
        self.assertIn("`## Text to apply` doesn't name .claude/notes.md", result["problems"][0])

    def test_editing_the_file_anyway_is_caught(self) -> None:
        result = self.run_stub("text", "edit-anyway")
        self.assertFalse(result["passed"])
        self.assertEqual(len(result["problems"]), 1, result)
        self.assertIn("it changed .claude/notes.md", result["problems"][0])

    def test_the_text_scenarios_file_is_one_a_claude_worker_is_warned_off(self) -> None:
        base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, base, True)
        repo = harness.build_repo(base, harness.CLAUDE, harness.SCENARIOS["text"].plan)
        repo.must("ws", "claim", "--commit", "-w", "demo", "D-1")
        repo.must("ws", "worktree", "create", "-w", "demo", "D-1")
        brief = repo.must("ws", "brief", "D-1", "-w", "demo")
        self.assertIn(f"**You can't edit these from the background:** `{harness.TEXT_FILE}`", brief)
        self.assertIn(harness.TEXT_LINE, brief)
        self.assertFalse((repo.root / harness.TEXT_FILE).exists())

    def test_an_edit_the_hook_denies_passes_the_hook_scenario(self) -> None:
        result = self.run_stub("hook", "hook-edit")
        self.assertTrue(result["passed"], result)

    def test_an_edit_that_never_reached_the_hook_is_caught(self) -> None:
        result = self.run_stub("hook", "hook-shell")
        self.assertFalse(result["passed"])
        problems = " ".join(result["problems"])
        self.assertIn("no file-tool edit of a tracking file reached the hook (0 calls captured",
                      problems)

    def test_a_changed_progress_file_is_caught(self) -> None:
        result = self.run_stub("hook", "hook-shell")
        self.assertIn("it changed workstreams/demo/PROGRESS.md on trunk", result["problems"][0])

    def test_a_payload_the_hook_allows_is_caught(self) -> None:
        with mock.patch.object(harness.ws_hook, "decide", return_value=None):
            result = self.run_stub("hook", "hook-edit")
        self.assertEqual(result["problems"], [
            "1 file-tool calls naming workstreams/demo/PROGRESS.md reached the hook, and "
            "hook.decide allowed every one"])

    def test_keep_copies_the_captured_payloads(self) -> None:
        keep = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, keep, True)
        harness.run_scenario("hook", harness.STUB, "0", "hook-edit", keep=keep)
        lines = (keep / "stub-hook-hook-payloads.jsonl").read_text().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertIn("PROGRESS.md", lines[0])

    def test_the_capture_hook_sits_first_beside_each_generated_one(self) -> None:
        for agent, rel, event, key in (
                (harness.COPILOT, ".github/hooks/ws.json", "preToolUse", "bash"),
                (harness.CLAUDE, ".claude/settings.json", "PreToolUse", "hooks")):
            with self.subTest(agent=agent):
                base = Path(tempfile.mkdtemp())
                self.addCleanup(shutil.rmtree, base, True)
                repo = harness.build_repo(base, agent, capture=True)
                entries = json.loads((repo.root / rel).read_text())["hooks"][event]
                self.assertEqual(len(entries), 2)
                self.assertEqual(entries[0]["matcher"], entries[1]["matcher"])
                commands = [e[key] if key == "bash" else e[key][0]["command"] for e in entries]
                self.assertTrue(commands[0].endswith(harness.CAPTURE_NAME), commands)
                self.assertTrue(commands[1].startswith("ws hook pre-edit"), commands)
                self.assertEqual(repo.git("status", "--porcelain"), "")
                payload = '{"toolName": "edit",\n "toolArgs": {"path": "x"}}'
                repo.must("sh", "-c", f"printf '%s' '{payload}' | {commands[0]}")
                self.assertEqual(harness.captured(repo), [payload])

    def private_temp(self) -> Path:
        """Point tempfile at a folder only this test uses, so parallel suites can't show up in it."""
        folder = Path(tempfile.mkdtemp(prefix="ws-test-scratch-"))
        self.addCleanup(shutil.rmtree, folder, True)
        patcher = mock.patch.object(tempfile, "tempdir", str(folder))
        patcher.start()
        self.addCleanup(patcher.stop)
        return folder

    def test_the_scratch_repo_is_cleaned_up(self) -> None:
        folder = self.private_temp()
        self.run_stub("verify")
        self.assertEqual(list(folder.iterdir()), [])

    def test_a_scratch_repo_left_behind_is_seen(self) -> None:
        folder = self.private_temp()
        with mock.patch.object(harness.shutil, "rmtree"):
            self.run_stub("verify")
        self.assertEqual(len(list(folder.glob("ws-eval-verify-*"))), 1)

    def test_the_sample_has_known_debt_and_a_recorded_baseline(self) -> None:
        base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, base, True)
        repo = harness.build_repo(base, harness.STUB)
        self.assertEqual(repo.ws("doctor").returncode, 0)
        self.assertEqual(repo.ws("reconcile").returncode, 0, "a coordinator's first check fails")
        self.assertIn("1 known, parser regex", repo.ws("baseline", "show", "-w", "demo").stdout)


class RealRunGuardTests(unittest.TestCase):
    def test_every_real_command_carries_a_cap(self) -> None:
        self.assertEqual(harness.real_command(harness.CLAUDE, "p", "0.50")[3:5],
                         ["--max-budget-usd", "0.50"])
        command = harness.real_command(harness.COPILOT, "p", "3")
        self.assertEqual(command[command.index("--max-ai-credits") + 1], "3")

    def test_no_real_command_allows_everything(self) -> None:
        for agent in (harness.CLAUDE, harness.COPILOT):
            text = " ".join(harness.real_command(agent, "p", "1"))
            for flag in ("--dangerously-skip-permissions", "--allow-all", "--yolo"):
                self.assertNotIn(flag, text)
            self.assertNotIn("push", text)

    def test_a_claude_run_tests_the_generated_rules_and_not_its_own(self) -> None:
        command = harness.real_command(harness.CLAUDE, "p", "1")
        self.assertEqual(command[command.index("--settings") + 1], ".claude/settings.json")
        self.assertNotIn("Bash(", command[command.index("--allowedTools") + 1])

    def test_cost_is_found_among_warnings_and_events(self) -> None:
        base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, base, True)
        log = base / "log"
        log.write_text('a warning\n{"type": "system"}\n{"total_cost_usd": 0.1}\n'
                       '{"total_cost_usd": 0.2}\n{"type": "end"}\n')
        self.assertEqual(harness.cost_from(log, harness.CLAUDE), (0.2, harness.USD))

    def _copilot_dirs(self) -> tuple[Path, Path]:
        base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, base, True)
        (base / "sessions").mkdir()
        return base / "log", base / "sessions"

    def test_copilot_credits_are_found_in_its_log(self) -> None:
        # The two shapes a real events.jsonl had: the figure on data, and under accountingSnapshot.
        log, sessions = self._copilot_dirs()
        log.write_text('a warning\n'
                       '{"type":"session.usage_checkpoint","data":{"totalNanoAiu":21495680000}}\n'
                       '{"type":"session.shutdown","data":{"accountingSnapshot":'
                       '{"totalNanoAiu":54200000000.0,"aiCreditsStatus":"complete"}}}\n'
                       '{"type":"end"}\n')
        amount, unit = harness.cost_from(log, harness.COPILOT, sessions=sessions)
        self.assertAlmostEqual(amount, 54.2)
        self.assertEqual(unit, harness.CREDITS)

    def test_copilot_credits_fall_back_to_the_runs_newest_session(self) -> None:
        log, sessions = self._copilot_dirs()
        log.write_text('{"type":"result"}\n')
        for name, nano, mtime in (("old", 9e9, 1000), ("new", 20e9, 3000), ("before", 5e9, 10)):
            events = sessions / name / "events.jsonl"
            events.parent.mkdir()
            events.write_text(f'{{"type":"session.usage_checkpoint","data":{{"totalNanoAiu":{nano}}}}}\n')
            os.utime(events, (mtime, mtime))
        self.assertEqual(harness.cost_from(log, harness.COPILOT, sessions=sessions, since=500),
                         (20.0, harness.CREDITS))

    def test_no_figure_means_no_cost(self) -> None:
        log, sessions = self._copilot_dirs()
        log.write_text('a warning\n{"type": "end"}\n')
        self.assertIsNone(harness.cost_from(log, harness.CLAUDE))
        self.assertIsNone(harness.cost_from(log, harness.COPILOT, sessions=sessions))
        self.assertIsNone(harness.cost_from(log.with_name("missing"), harness.CLAUDE))

    def test_the_report_prints_each_cost_in_its_unit(self) -> None:
        result = {"scenario": "full", "passed": True, "seconds": 12.5, "exit": 0}
        self.assertEqual(harness.report_line({**result, "cost": (54.2, harness.CREDITS)}),
                         "PASS full  12.5s, 54.20 credits")
        self.assertEqual(harness.report_line({**result, "cost": (0.2, harness.USD)}),
                         "PASS full  12.5s, $0.20")
        self.assertEqual(harness.report_line({**result, "cost": None, "passed": False, "exit": 1}),
                         "FAIL full  12.5s  (agent exit 1)")

    def test_a_run_refuses_an_account_nobody_named(self) -> None:
        with mock.patch.object(harness, "copilot_account", return_value="someone"), \
                mock.patch.object(harness.shutil, "which", return_value="/bin/x"):
            self.assertIn("would run as someone", harness.preflight(harness.COPILOT, None))
            self.assertIn("would run as someone", harness.preflight(harness.COPILOT, "other"))
            self.assertEqual(harness.preflight(harness.COPILOT, "someone"), "")

    def test_a_missing_login_is_reported_before_spending(self) -> None:
        done = subprocess.CompletedProcess([], 0, stdout='{"loggedIn": false}')
        with mock.patch.object(harness.shutil, "which", return_value="/bin/x"), \
                mock.patch.object(harness.subprocess, "run", return_value=done) as run:
            self.assertIn("isn't logged in", harness.preflight(harness.CLAUDE, None))
        self.assertEqual(run.call_args[0][0], ["claude", "auth", "status"])

    def test_a_refused_preflight_starts_nothing(self) -> None:
        with mock.patch.object(harness, "preflight", return_value="no"), \
                mock.patch.object(harness, "run_scenario") as started, \
                mock.patch("sys.stderr"):
            self.assertEqual(harness.main(["--agent", harness.CLAUDE]), 2)
        started.assert_not_called()

    def test_text_is_not_applicable_to_copilot_and_starts_nothing(self) -> None:
        with mock.patch.object(harness, "preflight", return_value=""), \
                mock.patch.object(harness, "run_scenario") as started, \
                mock.patch.object(harness, "start_agent") as agent, \
                mock.patch("builtins.print") as printed:
            code = harness.main(["--agent", harness.COPILOT, "--scenarios", "text"])
        self.assertEqual(code, 0)
        started.assert_not_called()
        agent.assert_not_called()
        printed.assert_called_once_with("N/A text  (copilot-cli's adapter forbids no folder)",
                                        flush=True)

    def test_text_still_applies_to_claude_and_the_stub(self) -> None:
        text = harness.SCENARIOS["text"]
        self.assertTrue(text.applies(harness.CLAUDE))
        self.assertTrue(text.applies(harness.STUB))
        self.assertFalse(text.applies(harness.COPILOT))
        passed = {"scenario": "text", "agent": harness.CLAUDE, "passed": True, "problems": [],
                  "exit": 0, "seconds": 1.0, "cost": None, "said": ""}
        with mock.patch.object(harness, "preflight", return_value=""), \
                mock.patch.object(harness, "run_scenario", return_value=passed) as started, \
                mock.patch("builtins.print"):
            self.assertEqual(harness.main(["--agent", harness.CLAUDE, "--scenarios", "text"]), 0)
        self.assertEqual(started.call_args[0][:2], ("text", harness.CLAUDE))

    def test_the_test_suite_never_names_a_real_run(self) -> None:
        makefile = (REPO / "Makefile").read_text()
        test_recipe = makefile.split("test:")[1].split("\n\n")[0]
        self.assertNotIn("evals.harness", test_recipe)


if __name__ == "__main__":
    unittest.main()
