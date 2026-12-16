"""The scope warning, as both `ws settle` and a worker's own check reach it."""

from __future__ import annotations

from pathlib import Path

from tests.helpers import evidence_text, task as a_task
from tests.test_settle import SettleTestCase, case_evidence, case_item
from workstream import evidence, gates, registry, snapshot, tasks, verify
from workstream.project import open_project

SCOPE_GATE = "the diff stays within the task's files"
EDITED = "a different size from the original\n"


class ScopeGateTests(SettleTestCase):
    def worked(self, changes: dict, **fields) -> Path:
        """T1 finished on its branch, with a doc in the tree for `docs` to name."""
        (self.root / "guide.md").write_text("old\n")
        self.commit_all("a doc")
        self.arrange(self.t("T1", **fields))
        return self.work(files=changes)

    def scope_gates(self, where: Path) -> dict:
        """The scope gate from settle_gates, seen from the main checkout, and from ready_gates,
        seen from the worktree: where each one really runs."""
        found = {}
        project = self.project()
        rows = registry.load(project)["workstreams"]
        folders = list(snapshot.folders_by_id(project, rows).values())
        ws = next(w for w in rows if w["id"] == "alpha")
        task = tasks.find_task(tasks.load(project.tasks_path(ws), project.config), "T1")
        rev = project.config.branch_for("T1")
        text = evidence.read_at(project, ws, "T1", rev)
        settled = gates.settle_gates(project, ws, task, rev, text=text, merged=False,
                                     folders=folders)
        found["settle"] = next(g for g in settled if g["name"] == SCOPE_GATE)
        at_tree = open_project(where)
        task = tasks.find_task(tasks.load(at_tree.tasks_path(ws), at_tree.config), "T1")
        ready = gates.ready_gates(at_tree, ws, task, folders)
        found["ready"] = next(g for g in ready if g["name"] == SCOPE_GATE)
        return found

    def test_a_changed_doc_the_task_names_gives_no_warning(self) -> None:
        where = self.worked({"a.txt": "x\n", "guide.md": EDITED},
                            files=["a.txt"], docs=["guide.md"])
        for name, found in self.scope_gates(where).items():
            with self.subTest(name):
                self.assertTrue(found["ok"], found["detail"])

    def test_a_path_in_neither_list_still_warns(self) -> None:
        where = self.worked({"a.txt": "x\n", "guide.md": EDITED, "b.txt": "y\n"},
                            files=["a.txt"], docs=["guide.md"])
        for name, found in self.scope_gates(where).items():
            with self.subTest(name):
                self.assertFalse(found["ok"])
                self.assertFalse(found["blocking"])
                self.assertEqual(found["detail"], "files outside the task's list: b.txt")

    def test_empty_files_with_docs_still_gets_no_check(self) -> None:
        where = self.worked({"b.txt": "y\n"}, docs=["guide.md"])
        for name, found in self.scope_gates(where).items():
            with self.subTest(name):
                self.assertTrue(found["ok"], found["detail"])

    def blocking(self) -> None:
        self.append_config('[gates]\nscope = "block"\n')
        self.commit_all("scope blocks")

    def test_under_scope_block_both_gates_stop_a_path_outside_files(self) -> None:
        self.blocking()
        where = self.worked({"a.txt": "x\n", "b.txt": "y\n"}, files=["a.txt"])
        for name, found in self.scope_gates(where).items():
            with self.subTest(name):
                self.assertFalse(found["ok"])
                self.assertTrue(found["blocking"])
                self.assertEqual(found["detail"], "files outside the task's list: b.txt")

    def test_under_scope_block_empty_files_fails_both_gates(self) -> None:
        where = self.worked({"b.txt": "y\n"}, docs=["guide.md"])
        self.blocking()
        self.git_at(where, "merge", "-q", "main")
        for name, found in self.scope_gates(where).items():
            with self.subTest(name):
                self.assertFalse(found["ok"])
                self.assertTrue(found["blocking"])
                self.assertIn("lists no files", found["detail"])

    def test_under_scope_block_a_diff_within_files_passes(self) -> None:
        self.blocking()
        where = self.worked({"a.txt": "x\n"}, files=["a.txt"])
        for name, found in self.scope_gates(where).items():
            with self.subTest(name):
                self.assertTrue(found["ok"], found["detail"])

    def test_the_settle_output_stays_quiet_about_a_named_doc(self) -> None:
        self.worked({"a.txt": "x\n", "guide.md": EDITED}, files=["a.txt"], docs=["guide.md"])
        self.assertNotIn("the diff stays within", self.ok("settle", "T1"))

    def test_the_shared_printer_keeps_the_name_before_the_detail(self) -> None:
        self.worked({"a.txt": "x\n", "b.txt": "y\n"}, files=["a.txt"])
        self.assertIn("  warn the diff stays within the task's files: "
                      "files outside the task's list: b.txt",
                      self.ok("settle", "T1", "--dry-run"))

    def test_the_doctor_still_prints_warn_name_detail(self) -> None:
        self.edit_config('test = "true"', 'test = "no-such-tool-here"')
        self.assertIn("  warn each command's tool is here: test: ", self.ok("doctor"))


class LandedDiffGateTests(SettleTestCase):
    """Work merged by hand meets the tracking and scope gates on the change it brought."""

    def merged_by_hand(self, changes: dict, **fields) -> str:
        """T1 verified on its branch, main moved on, then a hand merge. Returns the merge."""
        self.arrange(self.t("T1", **fields))
        self.work(files=changes)
        (self.root / "other.txt").write_text("main's own\n")
        self.commit_all("main moves on")
        self.git("merge", "-q", "--no-ff", "-m", "by hand", "task/t1")
        return self.git("rev-parse", "HEAD").strip()

    def test_c5_a_hand_merge_editing_another_workstreams_queue_stops(self) -> None:
        queue = self.new_ws("beta")
        self.commit_all("beta")
        self.arrange(self.t("T1"))
        self.ok("claim", "--commit", "T1", "-w", "alpha")
        self.ok("worktree", "create", "T1", "-w", "alpha")
        where = self.root / ".workstream" / "worktrees" / "t1"
        self.finish(where, "T1", files={"a.txt": "x\n",
                                        "workstreams/beta/tasks_list.json":
                                        queue.read_text() + "\n"})
        (self.root / "other.txt").write_text("main's own\n")
        self.commit_all("main moves on")
        self.git("merge", "-q", "--no-ff", "-m", "by hand", "task/t1")
        merge = self.git("rev-parse", "HEAD").strip()
        out = self.fails("settle", "T1", "--commit", merge, "-w", "alpha")
        self.assertIn("FAIL the branch leaves tracking files alone: "
                      "workstreams/beta/tasks_list.json", out)
        self.assertEqual(self.by_id("T1")["status"], "in-progress")

    def test_c6_a_hand_merge_outside_the_tasks_files_warns_and_settles(self) -> None:
        merge = self.merged_by_hand({"a.txt": "x\n", "b.txt": "y\n"}, files=["a.txt"])
        out = self.ok("settle", "T1", "--commit", merge)
        self.assertIn("T1: warning: files outside the task's list: b.txt", out)
        self.assertNotIn("other.txt", out)
        self.assertEqual(self.by_id("T1")["status"], "done")

    def test_a_merge_counts_only_the_branchs_side(self) -> None:
        merge = self.merged_by_hand({"a.txt": "x\n"})
        paths, note = gates.landed_paths(self.project(), merge)
        self.assertEqual(sorted(paths), ["a.txt", "workstreams/alpha/evidence/T1.md"])
        self.assertEqual(note, "")

    def test_a_single_commit_counts_its_own_diff_and_says_what_it_cannot_see(self) -> None:
        self.arrange(self.t("T1", files=["a.txt"]))
        self.ok("claim", "--commit", "T1")
        (self.root / "b.txt").write_text("y\n")
        self.commit_all("an earlier commit of the same fast-forward")
        (self.root / "a.txt").write_text("x\n")
        self.commit_all("the last one")
        paths, note = gates.landed_paths(self.project(), "HEAD")
        self.assertEqual((paths, note), (["a.txt"], gates.FAST_FORWARD_NOTE))


class CaseGateTests(SettleTestCase):
    GATE = "every acceptance case has a passing test"

    def case_gate(self, *ids: str, run_links: tuple = (), links: tuple = ()) -> dict:
        """The gate on a task with these cases, for `links` in the evidence, when the record was
        taken with `run_links` on a task with C1 and C2."""
        self.append_config('[cases]\ncommand = "test -f {test}"')
        (self.root / "a.txt").write_text("x\n")
        self.commit_all("cases")
        self.arrange(a_task("T1", 10, verify=["test"], acceptance=[case_item("C1", "C2")]))
        path = self.ws_dir / "alpha" / "evidence" / "T1.md"
        path.parent.mkdir()
        path.write_text(case_evidence(*run_links))
        self.ws("verify", "T1")
        project = self.project()
        ws = registry.find(registry.load(project), "alpha")
        task = a_task("T1", 10, verify=["test"], acceptance=[case_item(*ids)])
        found = gates.verification_gates(project, ws, task, {verify.code_tree(project)},
                                         case_evidence(*links))
        return next(g for g in found if g["name"] == self.GATE)

    def test_the_same_links_passing_is_ok(self) -> None:
        links = ("C1 -> a.txt", "C2 -> a.txt")
        self.assertTrue(self.case_gate("C1", "C2", run_links=links, links=links)["ok"])

    def test_a_case_the_record_lacks(self) -> None:
        links = ("C1 -> a.txt", "C2 -> a.txt", "C3 -> a.txt")
        found = self.case_gate("C1", "C2", "C3", run_links=links, links=links)
        self.assertEqual((found["ok"], found["blocking"]), (False, True))
        self.assertIn("C3: not run", found["detail"])

    def test_a_failed_case(self) -> None:
        links = ("C1 -> a.txt", "C2 -> gone.txt")
        found = self.case_gate("C1", "C2", run_links=links, links=links)
        self.assertFalse(found["ok"])
        self.assertIn("C2: gone.txt: exit 1", found["detail"])

    def test_links_that_differ(self) -> None:
        found = self.case_gate("C1", "C2", run_links=("C1 -> a.txt", "C2 -> a.txt"),
                               links=("C1 -> a.txt", "C2 -> a.txt", "C2 -> b.txt"))
        self.assertFalse(found["ok"])
        self.assertIn("C2: its links changed", found["detail"])

    def test_the_evidence_check_asks_too(self) -> None:
        self.append_config('[cases]\ncommand = "test -f {test}"')
        (self.root / "a.txt").write_text("x\n")
        self.commit_all("cases")
        self.arrange(a_task("T1", 10, verify=["test"], acceptance=[case_item("C1")]))
        where = self.work(evidence=case_evidence("C1 -> a.txt"), run_verify=False)
        self.assertEqual(self.ws_at(where, "verify", "T1", "-w", "alpha")[0], 0)
        code, out, err = self.ws_at(where, "evidence", "check", "T1", "-w", "alpha")
        self.assertEqual(code, 0, out + err)
        path = where / "workstreams" / "alpha" / "evidence" / "T1.md"
        path.write_text(case_evidence("C1 -> T1.txt"))
        self.git_at(where, "commit", "-q", "-am", "relinked")
        code, out, err = self.ws_at(where, "evidence", "check", "T1", "-w", "alpha")
        self.assertEqual(code, 1, out + err)
        self.assertIn("C1: its links changed since it ran", out + err)

    def test_a_task_without_cases_has_no_such_gate(self) -> None:
        self.arrange(self.t("T1"))
        self.work()
        self.assertNotIn(self.GATE, self.ok("settle", "T1", "--dry-run"))


class TaskSchemaTests(SettleTestCase):
    def test_the_protocol_says_docs_may_be_changed(self) -> None:
        out = self.ok("protocol", "task-schema")
        row = next(line for line in out.splitlines() if line.startswith("| `docs` |"))
        self.assertIn("may be changed", row)
        row = next(line for line in out.splitlines() if line.startswith("| `files` |"))
        self.assertIn("not here or in `docs` warns", row)


class EpicsTrackingTests(SettleTestCase):
    """The epics folder is tracking state: no worker branch writes the index or a spec."""

    def test_c1_a_branch_changing_a_spec_stops_settle_naming_it(self) -> None:
        (self.root / "epics" / "core").mkdir(parents=True)
        (self.root / "epics" / "core" / "login.md").write_text("# Login\n")
        self.commit_all("a spec")
        self.arrange(self.t("T1"))
        self.work(files={"T1.txt": "x\n", "epics/core/login.md": "# Login, done\n"})
        out = self.fails("settle", "T1")
        self.assertIn("FAIL the branch leaves tracking files alone: epics/core/login.md", out)
        self.assertEqual(self.by_id("T1")["status"], "in-progress")

    def test_a_worker_sees_it_before_reporting(self) -> None:
        self.arrange(self.t("T1"))
        where = self.work(files={"T1.txt": "x\n", "epics/epics.json": "{}\n"})
        code, out, err = self.ws_at(where, "evidence", "check", "T1", "-w", "alpha")
        self.assertEqual(code, 1, out + err)
        self.assertIn("tracking files are untouched", out + err)
        self.assertIn("epics/epics.json", out + err)

    def test_the_configured_folder_is_the_one_guarded(self) -> None:
        paths = ["specs/epics/epics.json", "epics/epics.json", "specs/epicsx.md"]
        self.assertEqual(gates.tracking_violations(paths, "workstreams/workstreams.json", [],
                                                   "", "specs/epics"),
                         ["specs/epics/epics.json"])
        self.assertEqual(gates.tracking_violations(paths, "workstreams/workstreams.json", [], ""),
                         [])
        self.append_config('[epics]\ndir = "specs/epics/"\n')
        self.assertEqual(gates.epics_rel(self.project()), "specs/epics")


class TicketGateTests(SettleTestCase):
    """The pieces a decide-map ticket lands on, without a repository to land in."""

    EV = "workstreams/m/evidence/W1.md"

    def test_empty_files_on_a_ticket_means_evidence_only(self) -> None:
        self.assertEqual(gates.out_of_scope([self.EV, "src/x.py"], [], [], self.EV,
                                            evidence_only=True), ["src/x.py"])
        self.assertEqual(gates.out_of_scope([self.EV, "src/x.py"], [], [], self.EV), [])

    def test_docs_never_widen_a_tickets_files(self) -> None:
        self.assertEqual(gates.out_of_scope(["guide.md", "p/a.html"], ["p/"], ["guide.md"],
                                            self.EV, evidence_only=True), ["guide.md"])

    def test_a_decision_needs_a_proposal_that_is_not_open(self) -> None:
        def ok(proposals: str) -> bool:
            return gates.decision_gate(evidence_text("W1", 0, proposals=proposals))["ok"]
        self.assertTrue(ok("### P1: a call\nWhy. Rejected: b."))
        self.assertFalse(ok("None."))
        self.assertFalse(ok("### P1: a call\nWho decides? **Open.**"))
        self.assertTrue(ok("### P1: a\nOpen one. **Open.**\n\n### P2: b\nWhy. Rejected: c."))
        self.assertFalse(gates.decision_gate(None)["ok"])

    def test_verify_never_applies_to_a_ticket_even_under_the_block(self) -> None:
        self.append_config('[gates]\nverify = "block"\n')
        project = open_project(self.root)
        found = gates.verification_gates(project, {"id": "m", "tier": "decide"},
                                         a_task("W1", 1, kind="research"), set(), None)
        self.assertEqual([(g["ok"], g["detail"]) for g in found],
                         [(True, "a ticket has no verify commands")])
