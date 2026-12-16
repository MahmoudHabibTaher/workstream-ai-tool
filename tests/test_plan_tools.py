"""Plan sections, `seed --from-plan`, the decisions log and evidence files."""

from __future__ import annotations

import json
import unittest

from tests.helpers import WsTestCase, evidence_text, task
from workstream import decisions, evidence, plan
from workstream.errors import WsError

PLAN = """# Thing: plan

## Requirements

### R1: it works
It does.

## Traps

### T1: the cache lies
Don't trust it.

### T10: another
Other text.

## Design

```text
## not a heading
```

### D-API: the shape
It is round.

```json ws-tasks
[{"id": "X-01", "phase": 1, "priority": 10, "title": "first", "findings": ["R1", "T1"]}]
```

```text ws-decisions
The user ruled out caching.
```
"""


class SectionTests(unittest.TestCase):
    def test_finds_a_section_by_the_id_it_starts_with(self) -> None:
        self.assertIn("Don't trust it", plan.find_section(PLAN, "T1").text)
        self.assertNotIn("Other text", plan.find_section(PLAN, "T1").text)
        self.assertIn("It is round", plan.find_section(PLAN, "D-API").text)

    def test_an_id_must_match_whole(self) -> None:
        self.assertEqual(plan.find_section(PLAN, "T10").title, "T10: another")
        self.assertIsNone(plan.find_section(PLAN, "T"))

    def test_a_section_stops_at_the_next_heading_at_its_level(self) -> None:
        traps = plan.find_section(PLAN, "Traps").text
        self.assertIn("Other text", traps)
        self.assertNotIn("the shape", traps)

    def test_a_heading_inside_a_fence_is_not_one(self) -> None:
        self.assertIsNone(plan.find_section(PLAN, "not"))

    def test_a_table_row_is_found_by_its_first_cell(self) -> None:
        text = "# Plan\n\n| Id | What |\n|---|---|\n| G70 | wrong |\n| G7 | right |\n"
        found = plan.find_section(text, "G7")
        self.assertEqual(found.text, "| G7 | right |")
        self.assertEqual(found.title, "G7")
        self.assertEqual(plan.find_section(text, "G70").text, "| G70 | wrong |")

    def test_a_table_row_can_start_with_the_ref_and_go_on(self) -> None:
        text = "| G7: the cache | high |\n"
        self.assertEqual(plan.find_section(text, "G7").text, "| G7: the cache | high |")

    def test_a_table_row_only_counts_on_its_first_cell_and_as_a_whole_word(self) -> None:
        text = "| G70 | wrong |\n| other | G7 |\n"
        self.assertIsNone(plan.find_section(text, "G7"))
        self.assertIsNone(plan.find_section(text, "G"))

    def test_a_table_row_inside_a_fence_is_not_one(self) -> None:
        self.assertIsNone(plan.find_section("```\n| G7 | fenced |\n```\n", "G7"))

    def test_a_heading_wins_over_a_table_row(self) -> None:
        text = "| G7 | the row comes first |\n\n### G7: the heading\nBody.\n"
        found = plan.find_section(text, "G7")
        self.assertEqual(found.title, "G7: the heading")
        self.assertIn("Body.", found.text)


class SectionIdTests(unittest.TestCase):
    TEXT = ("# Plan\n\n### R1: one\n\n### R10 two\n\n### R1x not one\n\n```text\n### R3: fenced\n```\n\n"
            "| Task | What |\n|---|---|\n| D-1 | a task |\n| R-01 | a task |\n| R2 | a row |\n"
            "| D-FILES | a design row |\n\n### D-API: shape\n\n### T1: trap\n")

    def test_reads_ids_from_headings_and_first_cells_in_order(self) -> None:
        self.assertEqual(plan.section_ids(self.TEXT, plan.REQUIREMENT_ID), ["R1", "R10", "R2"])
        self.assertEqual(plan.section_ids(self.TEXT, plan.DESIGN_ID), ["D-FILES", "D-API"])
        self.assertEqual(plan.section_ids(self.TEXT, plan.TRAP_ID), ["T1"])

    def test_task_ids_are_never_section_ids(self) -> None:
        found = plan.section_ids(self.TEXT, plan.REQUIREMENT_ID) \
            + plan.section_ids(self.TEXT, plan.DESIGN_ID)
        self.assertNotIn("D-1", found)
        self.assertNotIn("R-01", found)
        self.assertNotIn("D", found)

    def test_a_task_table_adds_nothing_to_cover(self) -> None:
        text = "### R1: one\n\n| Task | What |\n|---|---|\n| D-1 | a |\n| R-01 | b |\n"
        rows = [{"id": "D-1", "findings": ["R1"]}, {"id": "R-01"}]
        self.assertEqual(plan.coverage_problems(text, rows, "standard"), ([], []))


class SplitTests(unittest.TestCase):
    def test_splits_the_blocks_out(self) -> None:
        body, new_tasks, scope, _, questions = plan.parse_plan(PLAN)
        self.assertNotIn("ws-tasks", body)
        self.assertNotIn("ws-decisions", body)
        self.assertIn("## not a heading", body)
        self.assertEqual(new_tasks[0]["id"], "X-01")
        self.assertEqual(scope, "The user ruled out caching.")
        self.assertEqual(questions, [])

    def test_reads_open_questions(self) -> None:
        text = PLAN + "\n```text ws-open\nQ1: which cache?\n\nQ2:  how big?\n```\n"
        body, _, _, _, questions = plan.parse_plan(text)
        self.assertNotIn("ws-open", body)
        self.assertEqual(questions, [("Q1", "which cache?"), ("Q2", "how big?")])

    def test_refusals(self) -> None:
        cases = {"# no blocks\n": "no ```json ws-tasks",
                 "```json ws-tasks\nnot json\n```\n": "not valid JSON",
                 "```json ws-tasks\n[]\n```\n": "non-empty array",
                 "```json ws-tasks\n[]\n": "never closed",
                 "```json ws-tasks\n[{}]\n```\n```json ws-tasks\n[{}]\n```\n": "two ws-tasks",
                 "```text ws-other\nx\n```\n": "unknown plan block",
                 "```json ws-tasks\n[{}]\n```\n```text ws-open\nwhich?\n```\n":
                     "lines must read `Q1: question`, not 'which\\?'",
                 "```json ws-tasks\n[{}]\n```\n```text ws-open\nQ1: a\nQ1: b\n```\n":
                     "asks Q1 twice"}
        for text, expected in cases.items():
            with self.assertRaisesRegex(WsError, expected):
                plan.parse_plan(text)

    def test_a_block_named_inside_another_fence_stays_text(self) -> None:
        text = "````md\n```json ws-tasks\n[]\n```\n````\n```json ws-tasks\n[{\"id\": \"A\"}]\n```\n"
        body, new_tasks, _, _, _ = plan.parse_plan(text)
        self.assertIn("````md", body)
        self.assertEqual(new_tasks, [{"id": "A"}])


class SeedFromPlanTests(WsTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.ok("new", "alpha", "--title", "A", "--summary", "s", "--prefix", "X")
        self.folder = self.ws_dir / "alpha"
        self.plan_file = self.root.parent / "plan.md"
        self.plan_file.write_text(PLAN)

    def test_writes_every_file_and_leaves_validate_with_nothing_to_say(self) -> None:
        self.ok("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann")
        self.assertIn("the cache lies", (self.folder / "PLAN.md").read_text())
        self.assertNotIn("ws-tasks", (self.folder / "PLAN.md").read_text())
        self.assertEqual(self.by_id("X-01")["title"], "first")
        self.assertIn("ruled out caching", (self.folder / "DECISIONS.md").read_text())
        self.assertIn("X-01", (self.folder / "session_handoff.md").read_text())
        self.ok("validate")

    def _seed_citing(self, *rows: dict) -> None:
        start = PLAN.index('[{"id"')
        end = PLAN.index("]\n```\n\n```text") + 1
        self.plan_file.write_text(PLAN[:start] + json.dumps(list(rows)) + PLAN[end:])

    def test_validate_warns_once_for_a_workstream_listing_what_open_tasks_cite(self) -> None:
        self._seed_citing(task("X-01", 10, findings=["R1", "T1", "G7"]),
                          task("X-02", 20, findings=["G7", "G8"]))
        self.ok("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann")
        lines = [line for line in self.ok("validate").splitlines() if "PLAN.md" in line]
        self.assertEqual(lines, ["  - alpha: open tasks cite what PLAN.md doesn't have: G7, G8"])

    def test_seed_prints_the_same_warning(self) -> None:
        self._seed_citing(task("X-01", 10, findings=["R1", "T1", "G7"]),
                          task("X-02", 20, findings=["G7", "G8"]))
        out = self.ok("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann")
        lines = [line for line in out.splitlines() if "PLAN.md" in line and line.startswith("warning")]
        self.assertEqual(lines, ["warning: alpha: open tasks cite what PLAN.md doesn't have: G7, G8"])

    def test_a_ref_in_a_table_row_gets_no_warning(self) -> None:
        self._seed_citing(task("X-01", 10, findings=["R1", "G7"]))
        self.plan_file.write_text(self.plan_file.read_text() + "\n| G7 | a finding |\n")
        self.assertNotIn("PLAN.md doesn't", self.ok("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann"))
        self.assertNotIn("PLAN.md doesn't", self.ok("validate"))

    def test_a_done_task_citation_gets_no_warning(self) -> None:
        self._seed_citing(task("X-01", 10, findings=["G7"]), task("X-02", 20, findings=["R1", "T1"]))
        self.assertIn("G7", self.ok("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann"))
        queue = self.queue()
        queue["tasks"][0]["status"] = "done"
        (self.folder / "tasks_list.json").write_text(json.dumps(queue))
        self.assertNotIn("PLAN.md doesn't", self.ws("validate")[1])

    def test_a_workstream_with_no_written_plan_gets_no_warning(self) -> None:
        self.ok("seed", str(self._seed_file()))
        plan_path = self.folder / "PLAN.md"
        self.assertIn("{{", plan_path.read_text())
        self.assertNotIn("PLAN.md doesn't", self.ws("validate")[1])
        plan_path.unlink()
        self.assertNotIn("PLAN.md doesn't", self.ws("validate")[1])

    def _seed_file(self):
        seed = self.root.parent / "seed.json"
        seed.write_text(json.dumps([task("X-01", 10, findings=["G7"])]))
        return seed

    def test_it_does_not_warn_about_files_tasks_will_create(self) -> None:
        self.plan_file.write_text(PLAN.replace('"findings": ["R1", "T1"]',
                                               '"findings": ["R1", "T1"], "files": ["later.py"]'))
        self.assertNotIn("does not exist", self.ok("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann"))

    def test_it_still_passes_on_other_warnings(self) -> None:
        two = ('[{"id": "X-01", "phase": 1, "priority": 10, "title": "a", "files": ["README"], "findings": ["R1"]},'
               ' {"id": "X-02", "phase": 1, "priority": 20, "title": "b", "files": ["README"]}]')
        start = PLAN.index('[{"id"')
        end = PLAN.index("]\n```\n\n```text") + 1
        self.plan_file.write_text(PLAN[:start] + two + PLAN[end:])
        (self.root / "README").write_text("x")
        self.assertIn("warning:", self.ok("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann"))

    def test_a_task_with_problems_changes_nothing(self) -> None:
        self.plan_file.write_text(PLAN.replace('"X-01"', '"WRONG-01"'))
        self.assertIn("lacks the prefix", self.fails("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann"))
        self.assertIn("{{", (self.folder / "PLAN.md").read_text())
        self.assertEqual(self.queue()["tasks"], [])

    def test_an_approved_plan_is_not_overwritten(self) -> None:
        self.ok("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann")
        self.assertIn("immutable", self.fails("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann"))

    def test_a_plan_with_a_placeholder_is_refused(self) -> None:
        self.plan_file.write_text(PLAN + "\n{{TODO}}\n")
        self.assertIn("placeholder", self.fails("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann"))

    def test_lite_tier_only_gets_decisions_when_there_are_some(self) -> None:
        self.ok("new", "lite", "--title", "L", "--summary", "s", "--tier", "lite")
        self.ok("seed", "-w", "lite", "--from-plan", str(self.plan_file), "--approved-by", "Ann")
        self.assertIn("D001", (self.ws_dir / "lite" / "DECISIONS.md").read_text())

    def test_a_standard_plan_without_requirements_is_refused(self) -> None:
        self.plan_file.write_text(PLAN.replace("### R1: it works\nIt does.\n", ""))
        out = self.fails("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann")
        self.assertIn("the plan's tasks have problems:\n  - the plan states no requirements "
                      "(### R1: ...); a standard plan needs them, each cited by a task's findings",
                      out)
        self.assertIn("{{", (self.folder / "PLAN.md").read_text())
        self.assertEqual(self.queue()["tasks"], [])

    def test_an_uncited_requirement_is_refused_by_name(self) -> None:
        self.plan_file.write_text(PLAN.replace("It does.\n", "It does.\n\n### R2: it is fast\n"))
        out = self.fails("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann")
        self.assertIn("  - no task cites requirement R2 in its findings", out)
        self.assertNotIn("R1", out)
        self.assertEqual(self.queue()["tasks"], [])

    def test_uncited_traps_and_designs_only_warn(self) -> None:
        text = (PLAN.replace('"findings": ["R1", "T1"]', '"findings": ["R1", "T10", "D-API"]')
                .replace("## Design\n", "## Design\n\n### D-FILES: where it goes\nHere.\n"))
        self.plan_file.write_text(text)
        out = self.ok("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann")
        self.assertIn("warning: alpha: no task cites trap T1 in its findings", out)
        self.assertIn("warning: alpha: no task cites design D-FILES in its findings", out)
        self.assertEqual(self.by_id("X-01")["title"], "first")

    def test_a_lite_plan_may_leave_requirements_out(self) -> None:
        self.ok("new", "lite", "--title", "L", "--summary", "s", "--tier", "lite")
        self.plan_file.write_text(PLAN.replace("### R1: it works\nIt does.\n", ""))
        out = self.ok("seed", "-w", "lite", "--from-plan", str(self.plan_file), "--approved-by", "Ann")
        self.assertNotIn("requirement", out)
        self.assertIn("the cache lies", (self.ws_dir / "lite" / "PLAN.md").read_text())

    def _plan_of(self, kind: str, **fields) -> None:
        self.set_commands(test="true")
        self._seed_citing(task("X-01", 10, kind=kind, findings=["R1"], **fields))

    def _require_cases(self) -> None:
        self.append_config('[cases]\ncommand = "echo {test}"\nkinds = ["behaviour"]')

    def _seed_plan(self, ws_id: str) -> tuple[int, str, str]:
        return self.ws("seed", "-w", ws_id, "--from-plan", str(self.plan_file),
                       "--approved-by", "Ann")

    def test_a_listed_kind_without_a_case_is_refused_by_name(self) -> None:
        self._require_cases()
        self._plan_of("behaviour", acceptance=["plain"])
        self.edit_config('[release]\nmode = "none"',
                         '[release]\nmode = "runbook"\nrunbook = "docs/release.md"')
        self.ok("new", "full", "--title", "F", "--summary", "s", "--tier", "full")
        for ws_id in ("alpha", "full"):
            with self.subTest(ws_id):
                code, out, err = self._seed_plan(ws_id)
                self.assertNotEqual(code, 0, out)
                self.assertIn("  - X-01: kind 'behaviour' must state a case on an acceptance "
                              "item ([cases] kinds)", err)
                self.assertEqual(self.queue(ws_id)["tasks"], [])

    def test_a_listed_kind_with_a_case_seeds(self) -> None:
        self._require_cases()
        self._plan_of("behaviour", verify=["test"], acceptance=[
            {"text": "handles input", "cases": [{"id": "C1", "case": "empty, prints nothing"}]}])
        code, out, err = self._seed_plan("alpha")
        self.assertEqual(code, 0, err)
        self.assertNotIn("must state a case", out + err)

    def test_lite_an_unlisted_kind_and_no_cases_section_seed_as_before(self) -> None:
        self.ok("new", "lite", "--title", "L", "--summary", "s", "--tier", "lite")
        self.ok("new", "bare", "--title", "B", "--summary", "s")
        self._plan_of("behaviour", acceptance=["plain"])
        seeded = {"bare": self._seed_plan("bare")}
        self._require_cases()
        seeded["lite"] = self._seed_plan("lite")
        self._seed_citing(task("X-01", 10, kind="docs", findings=["R1"], acceptance=["plain"]))
        seeded["alpha"] = self._seed_plan("alpha")
        for ws_id, (code, out, err) in seeded.items():
            with self.subTest(ws_id):
                self.assertEqual(code, 0, err)
                self.assertNotIn("must state a case", out + err)

    def test_a_plan_without_an_approver_is_refused_with_nothing_written(self) -> None:
        before = {p.name: p.read_text() for p in self.folder.iterdir() if p.is_file()}
        out = self.fails("seed", "--from-plan", str(self.plan_file))
        self.assertIn("seeding from a plan needs --approved-by WHO", out)
        self.assertIn("seeding from a plan needs --approved-by WHO",
                      self.fails("seed", "--from-plan", str(self.plan_file), "--approved-by", " "))
        self.assertEqual({p.name: p.read_text() for p in self.folder.iterdir() if p.is_file()},
                         before)
        self.assertEqual(self.queue()["tasks"], [])
        self.assertNotIn("plan", self.queue())

    def test_the_queue_and_d001_record_the_approval(self) -> None:
        self.ok("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann")
        record = self.queue()["plan"]
        written = (self.folder / "PLAN.md").read_text()
        self.assertEqual(record, {"approvedBy": "Ann", "approvedAt": record["approvedAt"],
                                  "sha256": plan.plan_hash(written)})
        self.assertRegex(record["approvedAt"], r"^\d{4}-\d{2}-\d{2}$")
        entry = decisions.parse((self.folder / "DECISIONS.md").read_text())[0]
        self.assertEqual(entry["id"], "D001")
        self.assertTrue(entry["text"].endswith(
            f"Approved by Ann on {record['approvedAt']}. **Closed.**"), entry["text"])
        self.assertIn("ruled out caching", entry["text"])

    def test_a_lite_queue_and_d001_record_the_approval_too(self) -> None:
        self.ok("new", "lite", "--title", "L", "--summary", "s", "--tier", "lite")
        self.ok("seed", "-w", "lite", "--from-plan", str(self.plan_file), "--approved-by", "Bo")
        record = self.queue("lite")["plan"]
        self.assertEqual(record["approvedBy"], "Bo")
        self.assertEqual(record["sha256"],
                         plan.plan_hash((self.ws_dir / "lite" / "PLAN.md").read_text()))
        self.assertIn(f"Approved by Bo on {record['approvedAt']}. **Closed.**",
                      (self.ws_dir / "lite" / "DECISIONS.md").read_text())

    def test_validate_warns_when_plan_md_is_edited_after_approval(self) -> None:
        self.ok("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann")
        self.assertNotIn("approved", self.ok("validate"))
        plan_path = self.folder / "PLAN.md"
        plan_path.write_text(plan_path.read_text() + "\nA typo fix.\n")
        lines = [line for line in self.ok("validate").splitlines() if "approved" in line]
        self.assertEqual(lines, ["  - alpha: PLAN.md changed since it was approved"])

    def test_a_queue_with_no_plan_record_gets_no_approval_warning(self) -> None:
        self.ok("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann")
        queue = self.queue()
        del queue["plan"]
        (self.folder / "tasks_list.json").write_text(json.dumps(queue))
        plan_path = self.folder / "PLAN.md"
        plan_path.write_text(plan_path.read_text() + "\nA typo fix.\n")
        self.assertNotIn("approved", self.ws("validate")[1])

    def _seed_open(self, rows: list[dict], questions: str = "Q1: which cache?\n",
                   ws_id: str = "alpha", base: str = PLAN) -> tuple[int, str, str]:
        start = base.index('[{"id"')
        end = base.index("]\n```\n") + 1
        self.plan_file.write_text(base[:start] + json.dumps(rows) + base[end:]
                                  + f"\n```text ws-open\n{questions}```\n")
        return self.ws("seed", "-w", ws_id, "--from-plan", str(self.plan_file),
                       "--approved-by", "Ann")

    WAITING = [{"id": "X-01", "phase": 1, "priority": 10, "title": "first", "findings": ["R1", "T1"]},
               {"id": "X-02", "phase": 1, "priority": 20, "title": "second", "awaits": ["Q1"]}]

    def test_an_open_question_becomes_an_open_decision_the_task_awaits(self) -> None:
        code, out, err = self._seed_open(self.WAITING)
        self.assertEqual(code, 0, out + err)
        log = decisions.parse((self.folder / "DECISIONS.md").read_text())
        self.assertEqual([e["id"] for e in log], ["D001", "D002"])
        self.assertEqual([e["id"] for e in decisions.open_entries(log)], ["D002"])
        self.assertEqual(log[1]["who"], "planner")
        self.assertEqual(log[1]["title"], "which cache?")
        self.assertTrue(log[1]["text"].endswith("Asked in the plan as Q1. **Open.**"))
        waiting = self.by_id("X-02")
        self.assertEqual(waiting["awaits"], ["D002"])
        self.assertIs(waiting["needsUserDecision"], True)
        self.assertEqual(self.by_id("X-01")["awaits"], [])
        self.assertIs(self.by_id("X-01")["needsUserDecision"], False)
        self.assertNotIn("awaits", self.ok("validate"))

    def test_wave_leaves_the_awaiting_task_out(self) -> None:
        self.assertEqual(self._seed_open(self.WAITING)[0], 0)
        _, out, _ = self.ws("wave", "-w", "alpha")
        self.assertIn("X-01", out)
        self.assertNotIn("X-02", out)

    def test_seed_refuses_each_open_question_mistake_with_nothing_written(self) -> None:
        first = dict(self.WAITING[0])
        cases = [
            ([first], "Q1: which cache?\n", "  - no task awaits open question Q1"),
            ([first, {**self.WAITING[1], "awaits": ["Q9"]}], "Q1: which cache?\n",
             "  - X-02: awaits Q9, which the ws-open block doesn't ask"),
            ([first, {**self.WAITING[1], "awaits": [], "needsUserDecision": True}], "",
             "  - X-02: needsUserDecision with nothing in awaits; name the ws-open question "
             "it waits on"),
        ]
        for rows, questions, expected in cases:
            with self.subTest(expected=expected):
                code, out, err = self._seed_open(rows, questions)
                self.assertEqual(code, 1, out + err)
                self.assertIn(expected, out + err)
                self.assertIn("{{", (self.folder / "PLAN.md").read_text())
                self.assertEqual(self.queue()["tasks"], [])
                self.assertNotIn("D002", (self.folder / "DECISIONS.md").read_text())

    def test_a_lite_plan_with_a_question_gets_a_decisions_log(self) -> None:
        self.ok("new", "lite", "--title", "L", "--summary", "s", "--tier", "lite")
        no_decisions = PLAN.replace("\n```text ws-decisions\nThe user ruled out caching.\n```\n", "")
        self.assertNotIn("ws-decisions", no_decisions)
        code, out, err = self._seed_open(self.WAITING, ws_id="lite", base=no_decisions)
        self.assertEqual(code, 0, out + err)
        text = (self.ws_dir / "lite" / "DECISIONS.md").read_text()
        log = decisions.parse(text)
        self.assertEqual([e["id"] for e in log], ["D001", "D002"])
        self.assertIn(plan.NO_SCOPE_DECISIONS, log[0]["text"])
        self.assertIn("Approved by Ann on", log[0]["text"])
        self.assertEqual([e["id"] for e in decisions.open_entries(log)], ["D002"])
        self.assertEqual(self.by_id("X-02", "lite")["awaits"], ["D002"])

    def test_takes_a_file_or_a_plan_not_both(self) -> None:
        self.assertIn("one of them", self.fails("seed"))
        self.assertIn("one of them", self.fails("seed", "x.json", "--from-plan", "y.md"))

    def test_plain_seed_still_works(self) -> None:
        path = self.root.parent / "seed.json"
        path.write_text(json.dumps([task("X-09", 90)]))
        self.ok("seed", str(path))
        self.assertEqual(self.by_id("X-09")["priority"], 90)


SPEC = """# A spec

## Description

What it is.

## Requirements

### %s

## Acceptance criteria

### AC1: it works

## Rules

### %s
"""


MAP = """# Map: map

## Destination

A spec for the thing, handed to ws-plan.

## Notes

Known so far.

## Not yet specified

### F1: how it is stored

## Out of scope

Building it.

## Tickets

```json ws-tasks
[{"id": "M-01", "phase": 1, "priority": 10, "title": "look", "kind": "research"},
 {"id": "M-02", "phase": 1, "priority": 20, "title": "ask", "kind": "grilling",
  "requires": ["user"]}]
```

```text ws-decisions
The user wants a map first.
```
"""


class DecideSeedFromPlanTests(WsTestCase):
    """A decide map's plan: no requirements, tickets without verify, and a Destination."""

    def setUp(self) -> None:
        super().setUp()
        self.append_config('[gates]\nscope = "block"\nverify = "block"\n')
        self.ok("new", "m", "--title", "M", "--summary", "s", "--prefix", "M", "--tier",
                "decide")
        self.folder = self.ws_dir / "m"
        self.plan_file = self.root.parent / "map.md"
        self.plan_file.write_text(MAP)

    def test_c6_seeds_a_map_with_no_requirements_or_verify(self) -> None:
        self.ok("seed", "--from-plan", str(self.plan_file), "--approved-by", "user", "-w", "m")
        rows = self.queue("m")["tasks"]
        self.assertEqual([t["id"] for t in rows], ["M-01", "M-02"])
        self.assertEqual({t["status"] for t in rows}, {"todo"})
        self.assertEqual(self.by_id("M-02", "m")["mode"], "foreground")
        self.ok("validate", "-w", "m")

    def test_c7_a_map_without_a_destination_is_refused_and_nothing_written(self) -> None:
        self.plan_file.write_text(MAP.replace("## Destination", "## Where"))
        before = {p.name: p.read_text() for p in self.folder.iterdir()}
        code, out, err = self.ws("seed", "--from-plan", str(self.plan_file),
                                 "--approved-by", "user", "-w", "m")
        self.assertNotEqual(code, 0)
        self.assertIn("Destination", out + err)
        self.assertEqual({p.name: p.read_text() for p in self.folder.iterdir()}, before)
        self.assertEqual(self.queue("m")["tasks"], [])

    def test_a_destination_must_be_its_own_section(self) -> None:
        self.assertTrue(plan.has_destination(MAP))
        self.assertFalse(plan.has_destination("# x\n\n### Destination\n"))
        self.assertFalse(plan.has_destination("```md\n## Destination\n```\n"))

    def test_c8_fog_graduates_only_by_a_logged_decision(self) -> None:
        self.ok("seed", "--from-plan", str(self.plan_file), "--approved-by", "user", "-w", "m")
        argv = ("add", "-w", "m", "--id", "M-03", "--phase", "1", "--priority", "30",
                "--title", "store", "--kind", "research", "--findings", "F1")
        out = self.fails(*argv)
        self.assertIn("--because <Dnnn>", out)
        self.assertNotIn("M-03", json.dumps(self.queue("m")))
        self.assertIn("no decision D099", self.fails(*argv, "--because", "D099"))
        self.ok(*argv, "--because", "D001")
        self.assertEqual(self.by_id("M-03", "m")["addedBy"], "D001")

    def test_a_standard_plan_still_needs_requirements_and_no_destination(self) -> None:
        self.ok("new", "s", "--title", "S", "--summary", "s")
        self.plan_file.write_text(MAP)
        out = self.fails("seed", "--from-plan", str(self.plan_file), "--approved-by", "user",
                         "-w", "s")
        self.assertIn("states no requirements", out)
        self.assertNotIn("Destination", out)


class SpecRefTests(WsTestCase):
    """`E/f#Rn` refs in a plan, checked against the specs and the workstream's links."""

    def setUp(self) -> None:
        super().setUp()
        for ref in ("core", "core/login", "core/signup"):
            self.ok("epic", "new", ref, "--title", "T", "--summary", "s")
        (self.root / "epics" / "core" / "login.md").write_text(
            SPEC % ("R1: a password signs you in", "RULE1: never log tokens"))
        self.plan_file = self.root.parent / "plan.md"

    def seed(self, cites: str, *links: str) -> str:
        self.ok("new", "alpha", "--title", "A", "--summary", "s", "--prefix", "X", *links)
        self.plan_file.write_text(PLAN.replace("It does.", f"It does, as {cites} says."))
        return self.ok("seed", "--from-plan", str(self.plan_file), "--approved-by", "Ann")

    @staticmethod
    def spec_lines(out: str) -> list[str]:
        return [line for line in out.splitlines() if "the plan cites" in line]

    def test_c4_a_ref_the_spec_does_not_have_seeds_and_warns_naming_it(self) -> None:
        out = self.seed("`core/login#R9`", "--feature", "core/login")
        self.assertIn("seeded 1 task(s)", out)
        self.assertEqual(self.spec_lines(out), [
            "warning: alpha: the plan cites core/login#R9, which doesn't resolve: "
            "epics/core/login.md has no R9"])
        self.assertTrue((self.ws_dir / "alpha" / "PLAN.md").read_text().count("core/login#R9"))

    def test_c5_a_ref_to_a_feature_the_workstream_is_not_linked_to_warns_at_validate(self) -> None:
        self.seed("core/signup#R1 and core/login#R1", "--feature", "core/login")
        (self.root / "epics" / "core" / "signup.md").write_text(
            SPEC % ("R1: an email signs you up", "RULE1: confirm the email"))
        lines = self.spec_lines(self.ok("validate"))
        self.assertEqual(lines, [
            "  - alpha: the plan cites core/signup#R1, but alpha isn't linked to core/signup "
            "(`ws link -w alpha --feature core/signup`)"])

    def test_a_resolving_linked_ref_and_refs_in_fences_or_paths_get_no_warning(self) -> None:
        out = self.seed("core/login#R1, core/login#RULE1, docs/core/login#R9 and "
                        "https://x.org/core#R9", "--feature", "core/login")
        self.assertEqual(self.spec_lines(out), [])
        self.assertEqual(self.spec_lines(self.ok("validate")), [])

    def test_an_unknown_feature_or_an_epic_ref_without_the_link(self) -> None:
        out = self.seed("core/nope#R1 and core#R1", "--feature", "core/login")
        lines = self.spec_lines(out)
        self.assertEqual(len(lines), 2, lines)
        self.assertIn("core/nope#R1, which doesn't resolve: epic 'core' has no feature 'nope'",
                      lines[0])
        self.assertIn("core#R1, which doesn't resolve: epics/core/EPIC.md has no R1", lines[1])

    def test_fs01_c6_a_tr_ref_resolves_or_warns_naming_it(self) -> None:
        (self.root / "epics" / "core" / "login.md").write_text(
            SPEC.replace("## Rules", "### TR2: passwords are hashed\n\n### J1: sign in\n\n"
                         "## Rules") % ("R1: a password signs you in", "RULE1: never log"))
        out = self.seed("core/login#TR2, core/login#J1 and core/login#TR9",
                        "--feature", "core/login")
        self.assertEqual(self.spec_lines(out), [
            "warning: alpha: the plan cites core/login#TR9, which doesn't resolve: "
            "epics/core/login.md has no TR9"])

    def test_fs01_spec_refs_read_tr_and_j_ids(self) -> None:
        self.assertEqual(plan.spec_refs("core/login#TR2 core#J1 core/login#R3"),
                         [("core/login#TR2", "core/login", "TR2"), ("core#J1", "core", "J1"),
                          ("core/login#R3", "core/login", "R3")])

    def test_spec_refs_skip_code_fences(self) -> None:
        text = "a core/login#R1\n```\ncore/signup#R2\n```\nb core/login#R1 core#AC3\n"
        self.assertEqual(plan.spec_refs(text), [("core/login#R1", "core/login", "R1"),
                                                ("core#AC3", "core", "AC3")])


LOG = """# Decisions

## D001 (2026-01-01, user): scope
Only the API.

## D002 (2026-01-02, T-01): use a queue
Touches `src/q.py`. **Closed.**

## D003 (2026-01-03, T-02): retries
See T7 for why.

## D004 (2026-01-04, T-09): unrelated
Nothing here.
"""


class DecisionTests(unittest.TestCase):
    def test_parses_entries(self) -> None:
        entries = decisions.parse(LOG)
        self.assertEqual([e["id"] for e in entries], ["D001", "D002", "D003", "D004"])
        self.assertEqual((entries[1]["who"], entries[1]["title"]), ("T-01", "use a queue"))
        self.assertTrue(entries[0]["text"].endswith("Only the API."))

    def test_next_number(self) -> None:
        self.assertEqual(decisions.next_number(decisions.parse(LOG)), 5)
        self.assertEqual(decisions.next_number([]), 1)

    def relevant(self, **fields) -> list[str]:
        t = {"id": "T-50", **fields}
        return [e["id"] for e in decisions.relevant(decisions.parse(LOG), t)]

    def test_the_users_calls_always_apply(self) -> None:
        self.assertEqual(self.relevant(), ["D001"])

    def test_filters_by_blocker_file_and_finding(self) -> None:
        self.assertIn("D002", self.relevant(blockedBy=["T-01"]))
        self.assertIn("D002", self.relevant(files=["src/q.py"]))
        self.assertIn("D003", self.relevant(findings=["T7"]))
        self.assertNotIn("D003", self.relevant(findings=["T70"]))
        self.assertNotIn("D004", self.relevant(files=["src/q.py"], findings=["T7"]))


    def test_an_unfilled_template_entry_is_not_a_decision(self) -> None:
        entries = decisions.parse("## D001 (2026-01-01, user): scope\n\n{{SCOPE_DECISIONS: x}}\n")
        self.assertEqual(decisions.relevant(entries, {"id": "T-50"}), [])


class EvidenceTests(unittest.TestCase):
    TASK = {"id": "T-01", "acceptance": ["one", {"text": "two", "kind": "manual"}]}

    def test_a_good_file_has_no_problems(self) -> None:
        self.assertEqual(evidence.problems(evidence_text("T-01", 2), self.TASK), [])

    def test_the_skeleton_fails_until_filled(self) -> None:
        text = evidence.skeleton(self.TASK)
        self.assertIn("1. one ->", text)
        self.assertIn("2. two (manual) ->", text)
        self.assertIn("placeholder", evidence.problems(text, self.TASK)[0])

    def test_problems(self) -> None:
        self.assertIn("no evidence/T-01.md", evidence.problems(None, self.TASK)[0])
        self.assertIn("Status", evidence.problems("nothing", self.TASK)[0])
        self.assertIn("item 2 is missing", evidence.problems(evidence_text("T-01", 1), self.TASK)[0])

    def test_an_item_with_no_proof_fails(self) -> None:
        text = evidence_text("T-01", 2).replace("item 2 -> ran it: `ok`", "item 2")
        self.assertIn("item 2 has nothing quoted", evidence.problems(text, self.TASK)[0])

    def test_proof_may_be_on_the_lines_below(self) -> None:
        text = evidence_text("T-01", 2).replace("item 2 -> ran it: `ok`", "item 2\n   ```\n   ok\n   ```")
        self.assertEqual(evidence.problems(text, self.TASK), [])

    def test_blocked_needs_a_reason_and_nothing_else(self) -> None:
        self.assertEqual(evidence.problems("- **Status:** blocked (no key)\n", self.TASK), [])
        self.assertIn("without a reason", evidence.problems("- **Status:** blocked\n", self.TASK)[0])
        parsed = evidence.parse("- **Status:** blocked (no key)\n")
        self.assertEqual((parsed["status"], parsed["reason"]), ("blocked", "no key"))

    def test_proposals(self) -> None:
        text = evidence_text("T-01", 2, proposals="### P1: a call\nWhy. Rejected: b.\n\n"
                                                    "### P2: c\nD. Rejected: e.")
        parsed = evidence.parse(text)
        self.assertEqual([p["id"] for p in parsed["proposals"]], ["P1", "P2"])
        self.assertEqual(parsed["proposals"][0]["body"], "Why. Rejected: b.")
        self.assertEqual(evidence.problems(text, self.TASK), [])

    def test_a_proposal_without_a_reason_fails(self) -> None:
        text = evidence_text("T-01", 2, proposals="### P1: a call\n")
        self.assertIn("P1 has no reason", evidence.problems(text, self.TASK)[0])

    def test_rewriting_ids_is_whole_word(self) -> None:
        self.assertEqual(evidence.rewrite_ids("P1 and P10; see P1.", {"P1": "D007"}),
                         "D007 and P10; see D007.")

    def test_the_skeletons_help_text_proposes_nothing(self) -> None:
        self.assertEqual(evidence.parse(evidence.skeleton(self.TASK))["proposals"], [])

    def with_texts(self, body: str) -> str:
        return evidence_text("T-01", 2) + f"\n## Text to apply\n\n{body}\n"

    def test_text_to_apply_comes_back_whole_for_each_file(self) -> None:
        first = "# A rule\n\n## Acceptance\n\n1. not an item\n\n### Not a file\n\n  indented {{x}} P1\n"
        second = "## Gotchas\n\nnot a gotcha"
        text = self.with_texts(f"### `.claude/rules/a.md`\n{first}\n### `b.md`\n{second}")
        parsed = evidence.parse(text)
        self.assertEqual(parsed["texts"], [{"path": ".claude/rules/a.md", "text": first.rstrip("\n")},
                                           {"path": "b.md", "text": second}])
        self.assertEqual(sorted(parsed["items"]), [1, 2])
        self.assertEqual(parsed["gotchas"], "None.")
        self.assertEqual(evidence.problems(text, self.TASK), [])

    def test_the_skeletons_text_to_apply_is_empty_and_comes_last(self) -> None:
        text = evidence.skeleton(self.TASK)
        self.assertEqual(evidence.parse(text)["texts"], [])
        self.assertEqual(text.rsplit("\n## ", 1)[1].splitlines()[0], "Text to apply")
        filled = text.replace("{{done, or blocked (the reason)}}", "done").replace(
            "{{command and quoted output}}", "ran it")
        self.assertEqual(evidence.problems(filled, self.TASK), [])

    def test_evidence_with_no_text_to_apply_still_parses(self) -> None:
        text = evidence_text("T-01", 2)
        self.assertEqual(evidence.parse(text)["texts"], [])
        self.assertEqual(evidence.problems(text, self.TASK), [])

    def test_text_to_apply_shape_problems(self) -> None:
        cases = {"loose text": "no file", "### not a path\ntext": "no file",
                 "### `a.md`\n\n### `b.md`\nx": "no text for a.md",
                 "### `/etc/a.md`\nx": "absolute path: /etc/a.md",
                 "### `C:\\a.md`\nx": "absolute path",
                 "### `../a.md`\nx": "path with `..`: ../a.md",
                 "### `src/../../a.md`\nx": "path with `..`"}
        for body, expected in cases.items():
            with self.subTest(body):
                found = evidence.problems(self.with_texts(body), self.TASK)
                self.assertEqual(len(found), 1, found)
                self.assertIn(expected, found[0])

    def test_a_name_merely_starting_with_two_dots_is_fine(self) -> None:
        self.assertEqual(evidence.problems(self.with_texts("### `a/..b.md`\nx"), self.TASK), [])

    def test_settling_ids_leaves_text_to_apply_alone(self) -> None:
        text = "See P1.\n\n## Text to apply\n\n### `a.md`\nP1 stays.\n"
        self.assertEqual(evidence.rewrite_ids(text, {"P1": "D007"}),
                         "See D007.\n\n## Text to apply\n\n### `a.md`\nP1 stays.\n")


if __name__ == "__main__":
    unittest.main()
