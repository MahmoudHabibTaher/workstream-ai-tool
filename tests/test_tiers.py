"""What each tier asks for. Small work should stay cheap, and only work that ships should have to
say what it does to a release."""

from __future__ import annotations

from tests.helpers import WsTestCase, evidence_text, task

RUNBOOK = '[release]\nmode = "runbook"\nrunbook = "docs/release.md"'


class TierCase(WsTestCase):
    def releasing(self) -> None:
        self.edit_config('[release]\nmode = "none"', RUNBOOK)

    def make(self, tier: str, ws_id: str = "w") -> None:
        self.ok("new", ws_id, "--title", "T", "--summary", "s", "--tier", tier, "--base", "abc")
        for path in (self.ws_dir / ws_id).glob("*.md"):
            path.write_text(f"# {path.name}\n")


class LiteTests(TierCase):
    def test_a_lite_workstream_is_a_plan_and_a_queue(self) -> None:
        self.ok("new", "w", "--title", "T", "--summary", "s", "--tier", "lite")
        names = sorted(p.name for p in (self.ws_dir / "w").iterdir())
        self.assertEqual(names, ["PLAN.md", "tasks_list.json"])

    def test_its_plan_template_is_short(self) -> None:
        self.ok("new", "w", "--title", "T", "--summary", "s", "--tier", "lite")
        plan = (self.ws_dir / "w" / "PLAN.md").read_text()
        self.assertLess(len(plan.splitlines()), 12)
        self.assertNotIn("## 3. Design", plan)
        self.assertIn("Immutable", plan)

    def test_an_unfilled_plan_is_still_flagged(self) -> None:
        self.ok("new", "w", "--title", "T", "--summary", "s", "--tier", "lite")
        self.assertIn("placeholder", self.fails("validate", "-w", "w"))

    def test_it_runs_to_close(self) -> None:
        self.set_commands(test="true")
        self.make("lite")
        self.seed_ok([task("L1", 10, verify=["test"], acceptance=["works"])], "w")
        self.commit_all("planned")
        self.ok("claim", "--commit", "L1", "-w", "w")
        self.ok("worktree", "create", "L1", "-w", "w")
        where = self.root / ".workstream" / "worktrees" / "l1"
        (where / "a.txt").write_text("x")
        code, out, err = self.ws_at(where, "verify", "L1", "-w", "w")
        self.assertEqual(code, 0, out + err)
        evidence = where / "workstreams" / "w" / "evidence"
        evidence.mkdir()
        (evidence / "L1.md").write_text(evidence_text("L1"))
        self.git_at(where, "add", "-A")
        self.git_at(where, "commit", "-q", "-m", "work")
        self.ok("settle", "L1", "-w", "w")
        self.ok("close", "-w", "w")
        self.assertEqual(self.entry("w")["status"], "done")

    def test_it_does_not_ask_for_a_release_impact_in_a_releasing_project(self) -> None:
        self.releasing()
        self.make("lite")
        self.seed_ok([task("L1", 10)], "w")
        self.ok("validate", "-w", "w")
        self.assertNotIn("release:", self.ok("status", "-w", "w"))


class TierViewTests(TierCase):
    """A coordinator tells a decide map from a buildable plan by `ws list` and `ws status`."""

    def test_list_shows_each_workstreams_tier(self) -> None:
        self.releasing()
        for tier in ("lite", "standard", "full", "decide"):
            self.ok("new", tier, "--title", f"T {tier}", "--summary", "s", "--tier", tier)
        rows = {line.split()[0]: line.split()[2] for line in self.ok("list").splitlines()}
        for tier in ("lite", "standard", "full", "decide"):
            self.assertEqual(rows[tier], tier)

    def test_status_names_the_tier(self) -> None:
        for tier in ("lite", "decide"):
            self.ok("new", tier, "--title", "T", "--summary", "s", "--tier", tier)
            first = self.ok("status", "-w", tier).splitlines()[0]
            self.assertEqual(first, f"{tier}  planned  {tier} tier  T")


BLOCKING_GATES = '[gates]\nscope = "block"\nverify = "block"\n'


class DecideTests(TierCase):
    """A decide map: typed tickets, resolved by decisions, with no verify or files."""

    def test_c1_new_decide_scaffolds_a_map(self) -> None:
        self.ok("new", "m", "--title", "M", "--summary", "s", "--tier", "decide")
        folder = self.ws_dir / "m"
        names = {p.name for p in folder.iterdir()}
        self.assertLessEqual({"PLAN.md", "DECISIONS.md", "PROGRESS.md", "session_handoff.md",
                              "tasks_list.json"}, names)
        plan = (folder / "PLAN.md").read_text()
        for heading in ("## Destination", "## Notes", "## Not yet specified",
                        "## Out of scope", "## Tickets"):
            self.assertIn(heading, plan)
        self.assertNotIn("## 2. Requirements", plan)
        self.assertEqual(self.entry("m")["tier"], "decide")

    def test_c2_a_ticket_needs_no_verify_or_files_under_blocking_gates(self) -> None:
        self.append_config(BLOCKING_GATES)
        self.make("decide")
        self.seed_ok([task("W1", 10, kind="research")], "w")
        out = self.ok("validate", "-w", "w")
        self.assertNotIn("[gates]", out)

    def test_c3_a_kind_outside_the_ticket_types_is_refused(self) -> None:
        self.make("decide")
        self.place([task("W1", 10, kind="behaviour")], "w")
        out = self.fails("validate", "-w", "w")
        self.assertIn("'behaviour'", out)
        for kind in ("research", "prototype", "grilling", "task"):
            self.assertIn(kind, out.split("'behaviour'", 1)[1])

    def test_c4_a_grilling_ticket_needs_the_user(self) -> None:
        self.make("decide")
        self.place([task("W1", 10, kind="grilling")], "w")
        out = self.fails("validate", "-w", "w")
        self.assertIn("W1: a grilling ticket needs the user", out)
        self.assertIn("requires ['user']", out)
        self.write_queue([], "w")
        self.place([task("W1", 10, kind="grilling", requires=["user"])], "w")
        self.ok("validate", "-w", "w")
        self.assertIn("foreground", self.ok("show", "W1", "-w", "w"))

    def test_a_prototype_ticket_needs_the_user_too(self) -> None:
        self.make("decide")
        self.place([task("W1", 10, kind="prototype")], "w")
        self.assertIn("a prototype ticket needs the user", self.fails("validate", "-w", "w"))

    def test_a_project_that_does_not_allow_user_is_told_why(self) -> None:
        self.append_config('[requires]\nvalues = ["browser"]\nforeground = ["browser"]\n')
        self.make("decide")
        self.place([task("W1", 10, kind="grilling")], "w")
        out = self.fails("validate", "-w", "w")
        self.assertIn("[requires] doesn't allow 'user'", out)

    def test_c5_a_standard_task_still_needs_verify_under_the_gate(self) -> None:
        self.append_config('[gates]\nverify = "block"\n')
        self.make("standard")
        self.place([task("S1", 10, files=["a.txt"])], "w")
        out = self.fails("validate", "-w", "w")
        self.assertIn('S1: has no verify commands, which [gates] verify = "block" needs', out)

    def test_other_tiers_ignore_ticket_kinds(self) -> None:
        self.make("standard")
        self.place([task("S1", 10, kind="grilling")], "w")
        self.assertNotIn("ticket", self.ok("validate", "-w", "w"))


class StandardTests(TierCase):
    def test_a_standard_workstream_keeps_the_log_files(self) -> None:
        self.ok("new", "w", "--title", "T", "--summary", "s")
        names = {p.name for p in (self.ws_dir / "w").iterdir()}
        self.assertLessEqual({"DECISIONS.md", "PROGRESS.md", "session_handoff.md"}, names)

    def test_it_does_not_ask_for_a_release_impact_either(self) -> None:
        self.releasing()
        self.make("standard")
        self.seed_ok([task("S1", 10)], "w")
        self.ok("validate", "-w", "w")


class FullTests(TierCase):
    def test_it_needs_a_runbook(self) -> None:
        out = self.fails("new", "w", "--title", "T", "--summary", "s", "--tier", "full")
        self.assertIn("no runbook", out)
        self.assertFalse((self.ws_dir / "w").exists())

    def test_it_requires_a_release_impact(self) -> None:
        self.releasing()
        self.make("full")
        code, _, err = self.seed([task("F1", 10)], "w")
        self.assertEqual(code, 1)
        self.assertIn("F1: open task has no releaseImpact", err)
        self.place([task("F1", 10)], "w")
        self.assertIn("open task has no releaseImpact", self.fails("validate", "-w", "w"))
        self.ok("update", "F1", "-w", "w", "--release-impact", "patch")
        self.ok("validate", "-w", "w")

    def test_a_runbook_removed_later_is_flagged(self) -> None:
        self.releasing()
        self.make("full")
        self.edit_config(RUNBOOK, '[release]\nmode = "none"')
        self.assertIn("needs [release]", self.fails("validate", "-w", "w"))

    def done_queue(self) -> None:
        head = self.git("rev-parse", "HEAD").strip()
        self.write_queue([task("F1", 10, status="done", commit=head, releaseImpact="minor"),
                          task("F2", 20, status="done", commit=head, releaseImpact="patch"),
                          task("F3", 30, status="done", commit=head)], "w")

    def test_status_reports_the_bump_and_the_runbook(self) -> None:
        self.releasing()
        self.make("full")
        self.done_queue()
        out = self.ok("status", "-w", "w")
        self.assertIn("release: minor, runbook docs/release.md", out)
        self.assertIn("done without a releaseImpact: F3", out)

    def test_close_reports_it_too(self) -> None:
        self.releasing()
        self.make("full")
        self.done_queue()
        self.assertIn("release: minor", self.ok("close", "-w", "w"))

    def test_status_and_close_say_nothing_on_other_tiers(self) -> None:
        self.releasing()
        self.make("standard")
        head = self.git("rev-parse", "HEAD").strip()
        self.write_queue([task("S1", 10, status="done", commit=head, releaseImpact="major")], "w")
        self.assertNotIn("release:", self.ok("status", "-w", "w"))
        self.assertNotIn("release:", self.ok("close", "-w", "w"))
