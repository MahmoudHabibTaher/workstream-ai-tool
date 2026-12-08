"""The registry through the CLI: new, sync, validate, set-status, reconcile, close."""

from __future__ import annotations

import json
import unittest
from unittest import mock

from tests.helpers import WsTestCase, task
from tests.test_epics import FILLED
from workstream import fsutil, registry, tasks


class NewTests(WsTestCase):
    def new(self, ws_id: str = "alpha", prefix: str = "AL", *extra: str) -> tuple[int, str, str]:
        return self.ws("new", ws_id, "--title", f"{ws_id} title", "--summary", "s",
                       "--prefix", prefix, "--base", "abc1234", *extra)

    def test_scaffolds_the_folder_and_registers_it_as_planned(self) -> None:
        code, _, err = self.new()
        self.assertEqual(code, 0, err)
        folder = self.ws_dir / "alpha"
        for name in registry.REQUIRED_FILES["standard"]:
            self.assertTrue((folder / name).exists(), name)
        plan = (folder / "PLAN.md").read_text()
        self.assertIn("# alpha title", plan)
        self.assertIn(f"Written {fsutil.today()} against `main` at `abc1234`", plan)
        self.assertNotIn("{{TITLE}}", plan)
        queue = self.queue()
        self.assertEqual((queue["source"], queue["tasks"]), ("workstreams/alpha/PLAN.md", []))
        self.assertEqual((queue["tier"], queue["protocolVersion"]),
                         ("standard", tasks.PROTOCOL_VERSION))
        ws = self.entry()
        self.assertEqual((ws["status"], ws["taskPrefix"], ws["baseCommit"], ws["path"]),
                         ("planned", "AL", "abc1234", "workstreams/alpha"))
        self.assertEqual(ws["progress"]["total"], 0)

    def test_without_base_reads_the_integration_branch(self) -> None:
        expected = self.git("rev-parse", "--short", "main").strip()
        self.ok("new", "alpha", "--title", "t", "--summary", "s")
        self.assertEqual(self.entry()["baseCommit"], expected)

    def test_base_is_empty_when_the_branch_does_not_resolve(self) -> None:
        self.edit_config('integration = "main"', 'integration = "trunk"')
        self.ok("new", "alpha", "--title", "t", "--summary", "s")
        self.assertEqual(self.entry()["baseCommit"], "")

    def test_the_prefix_is_optional(self) -> None:
        self.ok("new", "alpha", "--title", "t", "--summary", "s", "--base", "abc")
        self.assertIsNone(self.entry()["taskPrefix"])

    def test_a_lite_workstream_is_a_plan_and_a_queue(self) -> None:
        self.ok("new", "alpha", "--title", "t", "--summary", "s", "--tier", "lite")
        self.assertEqual(sorted(p.name for p in (self.ws_dir / "alpha").iterdir()),
                         ["PLAN.md", "tasks_list.json"])
        self.assertEqual(self.entry()["tier"], "lite")

    def test_under_places_it_inside_a_module(self) -> None:
        self.ok("new", "alpha", "--title", "t", "--summary", "s", "--under", "lib/core")
        self.assertEqual(self.entry()["path"], "lib/core/workstreams/alpha")
        self.assertTrue((self.root / "lib/core/workstreams/alpha/PLAN.md").exists())

    def test_rejects_bad_ids_prefixes_and_dependencies(self) -> None:
        self.new()
        cases = [
            (("Bad-Id", "BD"), "lower-case"),
            (("beta", "bd"), "upper-case"),
            (("alpha", "BE"), "already registered"),
            (("beta", "A"), "overlaps the task prefix of ['alpha']"),
            (("beta", "ALX"), "overlaps the task prefix of ['alpha']"),
            (("beta", "BE", "--depends-on", "nope"), "no workstream with id 'nope'"),
        ]
        for argv, message in cases:
            with self.subTest(argv=argv):
                code, _, err = self.new(*argv)
                self.assertEqual(code, 1)
                self.assertIn(message, err)
        self.assertFalse((self.ws_dir / "beta").exists())

    def test_rejects_an_existing_folder(self) -> None:
        (self.ws_dir / "beta").mkdir()
        code, _, err = self.new("beta", "BE")
        self.assertEqual(code, 1)
        self.assertIn("workstreams/beta already exists", err)


class SyncTests(WsTestCase):
    def seed_statuses(self, *statuses: str) -> None:
        self.write_queue([
            task(f"AL-{n + 1:02d}", (n + 1) * 10, status=s,
                 **({"commit": "abc"} if s == "done" else {}))
            for n, s in enumerate(statuses)
        ])

    def setUp(self) -> None:
        super().setUp()
        self.new_ws("alpha", "AL")

    def test_a_started_task_moves_planned_to_active_and_counts_progress(self) -> None:
        self.seed_statuses("done", "in-progress", "todo")
        self.assertIn("alpha: planned -> active", self.ok("sync"))
        ws = self.entry()
        self.assertEqual(ws["status"], "active")
        self.assertEqual(ws["startedAt"], fsutil.today())
        self.assertEqual(ws["progress"], {"total": 3, "todo": 1, "in-progress": 1, "blocked": 0,
                                          "done": 1, "deferred": 0})

    def test_a_claim_moves_planned_to_active(self) -> None:
        self.seed_statuses("todo", "todo")
        self.ok("sync")
        self.assertEqual(self.entry()["status"], "planned")
        self.ok("claim", "-w", "alpha", "--base", "abc1234", "--by", "batch-1", "AL-01", "AL-02")
        self.assertIn("alpha: planned -> active", self.ok("sync"))
        self.assertEqual(self.entry()["status"], "active")
        self.assertEqual(self.entry()["progress"]["in-progress"], 2)

    def test_an_empty_queue_suggests_closing_but_never_closes(self) -> None:
        self.seed_statuses("done", "deferred")
        self.assertIn("alpha: queue is empty", self.ok("sync"))
        self.assertEqual(self.entry()["status"], "active")


class ValidateTests(WsTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.new_ws("alpha", "AL")

    def test_ok_on_a_fresh_workstream(self) -> None:
        self.assertIn("OK: 1 workstream(s)", self.ok("validate"))

    def test_a_new_workstream_fails_until_its_templates_are_filled(self) -> None:
        self.ok("new", "beta", "--title", "t", "--summary", "s", "--base", "abc")
        out = self.fails("validate")
        self.assertIn("beta: PLAN.md still has the {{CONTEXT}} placeholder", out)
        self.assertIn("beta: session_handoff.md still has the {{NEXT}} placeholder", out)

    def test_fails_on_an_unregistered_workstream(self) -> None:
        stray = self.ws_dir / "stray"
        stray.mkdir()
        (stray / "tasks_list.json").write_text(json.dumps({"tasks": []}))
        self.assertIn("unregistered workstream: workstreams/stray", self.fails("validate"))

    def test_a_folder_with_no_queue_is_not_a_workstream(self) -> None:
        (self.ws_dir / "tools").mkdir()
        self.ok("validate")

    def test_fails_on_a_missing_required_file(self) -> None:
        (self.ws_dir / "alpha" / "DECISIONS.md").unlink()
        self.assertIn("alpha: DECISIONS.md missing", self.fails("validate"))

    def test_fails_on_a_missing_folder(self) -> None:
        import shutil

        shutil.rmtree(self.ws_dir / "alpha")
        self.assertIn("alpha: folder workstreams/alpha missing", self.fails("validate"))

    def test_fails_on_task_prefix_and_blocked_by_problems(self) -> None:
        self.write_queue([task("ZZ-01", 10, status="todo"),
                          task("AL-02", 20, status="todo", blockedBy=["AL-99"])])
        out = self.fails("validate")
        self.assertIn("alpha: task ZZ-01 lacks prefix 'AL'", out)
        self.assertIn("alpha: AL-02: blockedBy references unknown id 'AL-99'", out)

    def test_fails_on_overlapping_prefixes_and_unknown_dependencies(self) -> None:
        self.new_ws("beta", "BE")
        data = json.loads(self.registry.read_text())
        data["workstreams"][1]["taskPrefix"] = "ALB"
        data["workstreams"][1]["dependsOn"] = ["gamma"]
        self.registry.write_text(json.dumps(data))
        out = self.fails("validate")
        self.assertIn("task prefix 'AL' (alpha) overlaps 'ALB' (beta)", out)
        self.assertIn("beta: dependsOn unknown workstream 'gamma'", out)

    def test_runs_the_shared_task_validator_against_the_repo_root(self) -> None:
        with mock.patch.object(tasks, "validate_tasks", wraps=tasks.validate_tasks) as shared:
            self.ok("validate")
        shared.assert_called_once()
        self.assertEqual(shared.call_args.args[1], self.root)

    def test_fails_on_task_rules_only_the_shared_validator_knows(self) -> None:
        self.write_queue([
            task("AL-01", 10, status="todo", blockedBy=["AL-02"]),
            task("AL-02", 20, status="todo", blockedBy=["AL-01"], docs=["docs/gone.md"]),
            task("AL-03", 30, status="done"),
        ])
        out = self.fails("validate")
        self.assertIn("alpha: blockedBy cycle: AL-01 -> AL-02 -> AL-01", out)
        self.assertIn("alpha: AL-02: docs path 'docs/gone.md' does not exist", out)
        self.assertIn("alpha: AL-03: done without a commit", out)

    def test_docs_paths_resolve_against_the_repo_root(self) -> None:
        (self.root / "docs").mkdir()
        (self.root / "docs" / "here.md").write_text("x")
        self.write_queue([task("AL-01", 10, status="todo", docs=["docs/here.md"])])
        self.ok("validate")

    def done(self, commit: str) -> None:
        self.write_queue([task("AL-01", 10, status="done", commit=commit)])

    def test_a_commit_field_holding_a_real_hash_in_a_sentence_is_quiet(self) -> None:
        head = self.git("rev-parse", "--short", "HEAD").strip()
        self.done(f"{head} (merge), abc1234 (implementation)")
        self.assertNotIn("isn't in this repository", self.ok("validate"))

    def test_a_marker_with_no_hash_is_quiet(self) -> None:
        self.done("imported-without-a-commit")
        self.assertNotIn("isn't in this repository", self.ok("validate"))

    def test_a_hash_not_in_the_repository_still_warns(self) -> None:
        self.done("abc1234")
        self.assertIn("commit abc1234 isn't in this repository", self.ok("validate"))

    def test_a_long_list_of_files_to_come_collapses(self) -> None:
        names = [f"src/new{n}.rs" for n in range(4)]
        self.write_queue([task("AL-01", 10, status="todo", files=names)])
        out = self.ok("validate")
        self.assertIn("alpha: 4 paths in `files` don't exist yet", out)
        self.assertIn("(first: 'src/new0.rs')", out)
        self.assertNotIn("src/new1.rs", out)

    def test_a_short_list_of_files_to_come_stays(self) -> None:
        names = [f"src/new{n}.rs" for n in range(3)]
        self.write_queue([task("AL-01", 10, status="todo", files=names)])
        out = self.ok("validate")
        for name in names:
            self.assertIn(f"files path '{name}' does not exist (yet)", out)

    def test_warnings_print_but_exit_zero(self) -> None:
        self.write_queue([task("AL-01", 10, status="todo", files=["src/new.rs"]),
                          task("AL-02", 20, status="todo", files=["src/new.rs"])])
        out = self.ok("validate")
        self.assertIn("warnings:", out)
        self.assertIn("alpha: AL-01: files path 'src/new.rs' does not exist (yet)", out)
        self.assertIn("alpha: AL-01 and AL-02 both list 'src/new.rs' in files", out)
        self.assertIn("OK: 1 workstream(s), no integrity problems (3 warning(s))", out)

    def test_the_approval_hash_warns_only_where_a_queue_has_one(self) -> None:
        from workstream import plan
        path = self.write_queue([task("AL-01", 10, status="todo")])
        plan_md = self.ws_dir / "alpha" / "PLAN.md"
        self.assertNotIn("approved", self.ok("validate"))
        data = json.loads(path.read_text())
        data["plan"] = {"approvedBy": "Ann", "approvedAt": "2026-11-17",
                        "sha256": plan.plan_hash(plan_md.read_text())}
        tasks.save(path, data)
        self.assertNotIn("approved", self.ok("validate"))
        plan_md.write_text(plan_md.read_text() + "edited\n")
        self.assertIn("alpha: PLAN.md changed since it was approved", self.ok("validate"))
        data["plan"] = {"approvedBy": "Ann"}
        tasks.save(path, data)
        self.assertNotIn("approved", self.ok("validate"))

    def test_a_lite_workstream_needs_only_its_plan_and_queue(self) -> None:
        self.ok("new", "beta", "--title", "t", "--summary", "s", "--tier", "lite", "--base", "abc")
        (self.ws_dir / "beta" / "PLAN.md").write_text("# plan\n")
        self.ok("validate")

    def test_a_status_past_planned_needs_tasks(self) -> None:
        self.ok("set-status", "-w", "alpha", "active")
        self.assertIn("alpha: status 'active' but tasks_list.json is empty",
                      self.fails("validate"))


class SetStatusTests(WsTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.new_ws("alpha", "AL")

    def test_abandoning_stamps_completed_at_and_reopening_clears_it(self) -> None:
        self.ok("set-status", "-w", "alpha", "abandoned", "--notes", "dropped")
        ws = self.entry()
        self.assertEqual((ws["status"], ws["completedAt"], ws["notes"]),
                         ("abandoned", fsutil.today(), "dropped"))
        self.ok("set-status", "-w", "alpha", "active")
        ws = self.entry()
        self.assertEqual((ws["status"], ws["completedAt"]), ("active", None))
        self.assertEqual(ws["startedAt"], fsutil.today())

    def test_abandoning_needs_a_reason(self) -> None:
        self.assertIn("needs --notes", self.fails("set-status", "-w", "alpha", "abandoned"))
        self.assertEqual(self.entry()["status"], "planned")

    def test_done_is_not_a_status_you_can_set(self) -> None:
        code, _, err = self.ws("set-status", "-w", "alpha", "done")
        self.assertEqual(code, 2)
        self.assertIn("invalid choice", err)


class ReconcileTests(WsTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.new_ws("alpha", "AL")

    def test_nothing_to_report_on_a_consistent_tree(self) -> None:
        self.assertIn("no differences", self.ok("reconcile"))

    def test_registers_an_unknown_queue_wherever_it_sits(self) -> None:
        folder = self.root / "lib" / "workstreams" / "beta"
        folder.mkdir(parents=True)
        tasks.save(folder / "tasks_list.json", tasks.new_envelope("x"))
        self.assertIn("registered beta", self.ok("reconcile"))
        self.assertEqual(self.entry("beta")["path"], "lib/workstreams/beta")
        self.assertIn("no differences", self.ok("reconcile"))

    def test_reports_but_never_repairs_a_status_that_disagrees(self) -> None:
        self.write_queue([task("AL-01", 10, status="in-progress"),
                          task("AL-02", 20, status="done", commit="abc")])
        before = self.registry.read_text()
        out = self.fails("reconcile")
        self.assertIn("alpha: registry says planned but a task has started", out)
        self.assertIn("alpha: recorded progress differs from the queue", out)
        self.assertEqual(self.registry.read_text(), before)

    def test_reports_done_with_open_tasks_and_a_folder_gone(self) -> None:
        self.write_queue([task("AL-01", 10, status="todo")])
        data = json.loads(self.registry.read_text())
        data["workstreams"][0]["status"] = "done"
        self.registry.write_text(json.dumps(data))
        self.assertIn("registry says done but 1 task(s) are open", self.fails("reconcile"))
        import shutil

        shutil.rmtree(self.ws_dir / "alpha")
        self.assertIn("alpha: folder workstreams/alpha is gone", self.fails("reconcile"))

    def test_a_name_taken_at_another_path_is_reported_not_registered(self) -> None:
        folder = self.root / "lib" / "workstreams" / "alpha"
        folder.mkdir(parents=True)
        tasks.save(folder / "tasks_list.json", tasks.new_envelope("x"))
        self.assertIn("name 'alpha' is already registered", self.fails("reconcile"))
        self.assertEqual(len(json.loads(self.registry.read_text())["workstreams"]), 1)


class UntrustedRegistryTests(WsTestCase):
    """The registry is a file in the repo, so it may have come from someone else's commit."""

    def setUp(self) -> None:
        super().setUp()
        self.new_ws("alpha", "AL")
        self.write_queue([task("AL-01", 10, status="done", commit="abc")])

    def set_path(self, path: str) -> None:
        data = json.loads(self.registry.read_text())
        data["workstreams"][0]["path"] = path
        self.registry.write_text(json.dumps(data))

    def test_purge_refuses_a_path_outside_the_repository(self) -> None:
        victim = self.root.parent / "victim"
        victim.mkdir()
        (victim / "keep.txt").write_text("precious\n")
        for path in ("../victim", str(victim), ".", "workstreams/.."):
            with self.subTest(path=path):
                self.set_path(path)
                self.assertIn("outside the repository",
                              self.fails("close", "-w", "alpha", "--purge", "--yes"))
                self.assertTrue((victim / "keep.txt").exists())
                self.assertTrue((self.root / ".git").exists())

    def test_purge_refuses_a_path_through_a_symlink_out(self) -> None:
        victim = self.root.parent / "victim"
        victim.mkdir()
        (self.root / "link").symlink_to(victim)
        self.set_path("link")
        self.assertIn("outside the repository",
                      self.fails("close", "-w", "alpha", "--purge", "--yes"))
        self.assertTrue(victim.exists())

    def test_purge_and_prune_refuse_the_folder_holding_the_registry(self) -> None:
        self.set_path("workstreams")
        (self.ws_dir / "tasks_list.json").write_text(self.queue_text())
        for flag in ("--purge", "--prune"):
            self.assertIn("holds the registry", self.fails("close", "-w", "alpha", flag, "--yes"))
            self.assertTrue(self.registry.exists())
            self.assertTrue((self.ws_dir / "tasks_list.json").exists())

    def queue_text(self) -> str:
        return (self.ws_dir / "alpha" / "tasks_list.json").read_text()

    def test_under_refuses_to_leave_the_repository(self) -> None:
        self.assertIn("outside the repository",
                      self.fails("new", "beta", "--title", "t", "--summary", "s",
                                 "--under", "../elsewhere"))
        self.assertFalse((self.root.parent / "elsewhere").exists())

    def test_a_row_with_no_id_is_an_error_not_a_traceback(self) -> None:
        data = json.loads(self.registry.read_text())
        data["workstreams"].append({"title": "no id"})
        self.registry.write_text(json.dumps(data))
        for argv in (["list"], ["validate"], ["snapshot"], ["sync"], ["status", "-w", "alpha"]):
            with self.subTest(argv=argv):
                self.assertIn("row 2 has no id", self.fails(*argv))

    def test_a_stray_queue_file_outside_a_workstreams_folder_is_ignored(self) -> None:
        fixtures = self.root / "tests" / "fixtures"
        fixtures.mkdir(parents=True)
        (fixtures / "tasks_list.json").write_text("{}")
        (self.root / "tasks_list.json").write_text("{}")
        self.ok("sync")
        self.ok("validate")
        self.assertIn("no differences", self.ok("reconcile"))


class CloseTests(WsTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.new_ws("alpha", "AL")
        self.write_queue([task("AL-01", 10, status="done", commit="abc")])
        self.folder = self.ws_dir / "alpha"

    def test_refuses_open_tasks(self) -> None:
        self.write_queue([task("AL-01", 10, status="todo")])
        self.assertIn("alpha has open tasks: AL-01", self.fails("close", "-w", "alpha"))
        self.assertEqual(self.entry()["status"], "planned")

    def test_refuses_deferred_tasks_unless_told(self) -> None:
        self.write_queue([task("AL-01", 10, status="deferred")])
        self.assertIn("deferred tasks: AL-01", self.fails("close", "-w", "alpha"))
        self.ok("close", "-w", "alpha", "--allow-deferred")
        self.assertEqual(self.entry()["status"], "done")

    def test_by_default_every_file_stays_so_citations_never_go_stale(self) -> None:
        before = sorted(p.name for p in self.folder.iterdir())
        self.ok("close", "-w", "alpha")
        ws = self.entry()
        self.assertEqual((ws["status"], ws["completedAt"]), ("done", fsutil.today()))
        self.assertEqual(ws["closed"]["pruned"], False)
        self.assertEqual(ws["progress"]["done"], 1)
        self.assertEqual(sorted(p.name for p in self.folder.iterdir()), before)
        self.ok("validate")

    def test_prune_removes_the_queue_and_handoff_and_the_row_keeps_the_record(self) -> None:
        self.ok("close", "-w", "alpha", "--prune", "--yes")
        names = sorted(p.name for p in self.folder.iterdir())
        self.assertEqual(names, ["DECISIONS.md", "PLAN.md", "PROGRESS.md"])
        ws = self.entry()
        self.assertEqual(ws["closed"]["commit"], self.git("rev-parse", "HEAD").strip())
        self.assertEqual(ws["progress"]["done"], 1)
        self.ok("sync")
        self.assertEqual(self.entry()["progress"]["done"], 1)
        self.ok("validate")
        self.assertIn("no differences", self.ok("reconcile"))

    def test_purge_removes_the_folder_and_the_row_survives(self) -> None:
        self.ok("close", "-w", "alpha", "--purge", "--yes")
        self.assertFalse(self.folder.exists())
        self.assertEqual(self.entry()["status"], "done")
        self.ok("validate")
        self.assertIn("no differences", self.ok("reconcile"))
        self.assertIn("1/1", self.ok("list", "--all"))

    def test_a_destructive_close_without_a_terminal_or_yes_refuses(self) -> None:
        self.assertIn("refused", self.fails("close", "-w", "alpha", "--purge"))
        self.assertTrue(self.folder.exists())
        self.assertEqual(self.entry()["status"], "planned")

    def test_a_dry_run_writes_nothing(self) -> None:
        before = self.registry.read_text()
        self.assertIn("the whole folder", self.ok("close", "-w", "alpha", "--purge", "--dry-run"))
        self.assertEqual(self.registry.read_text(), before)
        self.assertTrue(self.folder.exists())

    def test_cannot_close_twice(self) -> None:
        self.ok("close", "-w", "alpha")
        self.assertIn("alpha is done, not open", self.fails("close", "-w", "alpha"))

    def test_a_row_with_no_feature_links_closes_as_before_and_takes_no_names(self) -> None:
        self.ok("epic", "new", "core", "--title", "Core", "--summary", "s")
        self.ok("epic", "new", "core/login", "--title", "Login", "--summary", "s")
        self.ok("link", "-w", "alpha", "--epic", "core")
        out = self.fails("close", "-w", "alpha", "--leave-open", "core/login")
        self.assertIn("core/login", out)
        self.ok("close", "-w", "alpha")
        self.assertEqual(sorted(self.entry()["closed"]), ["commit", "pruned"])


class SettleTests(WsTestCase):
    """ws close settles every feature the row links: --done marks it done, --leave-open
    leaves it, and the row's close record lists both."""

    def setUp(self) -> None:
        super().setUp()
        for ref, title in (("core", "Core"), ("core/login", "Login"), ("core/other", "Other")):
            self.ok("epic", "new", ref, "--title", title, "--summary", "s")
        self.ok("epic", "status", "core/login", "planned")
        self.new_ws("w1", "W1", "--feature", "core/login")
        self.write_queue([task("W1-01", 10, status="done", commit="abc")], "w1")
        self.epics_index = self.root / "epics" / "epics.json"

    def feature_status(self, feature_id: str) -> str:
        data = json.loads(self.epics_index.read_text())
        return next(f for f in data["epics"][0]["features"] if f["id"] == feature_id)["status"]

    def test_c4_an_unsettled_linked_feature_refuses_close_and_the_dry_run(self) -> None:
        before = (self.registry.read_text(), self.epics_index.read_text())
        for extra in ((), ("--dry-run",)):
            with self.subTest(extra=extra):
                out = self.fails("close", "-w", "w1", *extra)
                for word in ("core/login", "--done", "--leave-open"):
                    self.assertIn(word, out)
                self.assertEqual(self.entry("w1")["status"], "planned")
                self.assertEqual((self.registry.read_text(), self.epics_index.read_text()),
                                 before)

    def test_c5_done_closes_marks_the_feature_and_show_names_the_implementer(self) -> None:
        head = self.git("rev-parse", "HEAD").strip()
        self.assertIn("features done: core/login",
                      self.ok("close", "-w", "w1", "--done", "core/login", "--dry-run"))
        self.assertEqual(self.entry("w1")["status"], "planned")
        self.ok("close", "-w", "w1", "--done", "core/login")
        row = self.entry("w1")
        self.assertEqual(row["status"], "done")
        self.assertEqual(row["closed"]["features"], {"done": ["core/login"], "leftOpen": []})
        self.assertEqual(row["closed"]["commit"], head)
        self.assertEqual(self.feature_status("login"), "done")
        out = self.ok("epic", "show", "core/login")
        self.assertIn("core/login: Login (done)", out)
        self.assertIn(f"Implemented by w1 ({head})", out)
        self.assertRegex(self.ok("epic", "show", "core"),
                         rf"(?m)^    login\s+done\s+Login.*\n      Implemented by w1 \({head}\)$")
        for name in ("EPIC.md", "login.md"):  # specs past proposed are written out
            (self.root / "epics" / "core" / name).write_text(FILLED)
        self.ok("validate")

    def test_c6_leave_open_closes_and_the_feature_keeps_its_status(self) -> None:
        self.ok("close", "-w", "w1", "--leave-open", "core/login")
        row = self.entry("w1")
        self.assertEqual(row["status"], "done")
        self.assertEqual(row["closed"]["features"], {"done": [], "leftOpen": ["core/login"]})
        self.assertEqual(self.feature_status("login"), "planned")
        out = self.ok("epic", "show", "core/login")
        self.assertIn("core/login: Login (planned)", out)
        self.assertNotIn("Implemented by", out)

    def test_c7_done_on_a_feature_the_row_isnt_linked_to_is_refused(self) -> None:
        before = (self.registry.read_text(), self.epics_index.read_text())
        for extra in (("--done", "core/other"),
                      ("--done", "core/login", "--done", "core/other"),
                      ("--leave-open", "core/login", "--done", "core/other", "--dry-run")):
            with self.subTest(extra=extra):
                self.assertIn("core/other", self.fails("close", "-w", "w1", *extra))
                self.assertEqual((self.registry.read_text(), self.epics_index.read_text()),
                                 before)
        self.assertEqual(self.feature_status("other"), "proposed")

    def test_c8_after_close_marks_it_done_a_hand_status_change_is_refused(self) -> None:
        self.ok("close", "-w", "w1", "--done", "core/login")
        for status in ("planned", "proposed", "dropped", "done"):
            with self.subTest(status=status):
                self.assertIn("ws close", self.fails("epic", "status", "core/login", status))
                self.assertEqual(self.feature_status("login"), "done")

    def test_a_feature_named_both_ways_is_refused(self) -> None:
        out = self.fails("close", "-w", "w1", "--done", "core/login", "--leave-open",
                         "core/login")
        self.assertIn("both", out)
        self.assertEqual(self.entry("w1")["status"], "planned")

    def test_every_linked_feature_must_be_named(self) -> None:
        self.ok("link", "-w", "w1", "--feature", "core/other")
        out = self.fails("close", "-w", "w1", "--done", "core/login")
        self.assertIn("core/other", out)
        self.ok("close", "-w", "w1", "--done", "core/login", "--leave-open", "core/other")
        self.assertEqual((self.feature_status("login"), self.feature_status("other")),
                         ("done", "proposed"))

    def test_done_on_a_feature_gone_from_the_index_is_refused(self) -> None:
        data = json.loads(self.epics_index.read_text())
        data["epics"][0]["features"] = [f for f in data["epics"][0]["features"]
                                        if f["id"] != "login"]
        self.epics_index.write_text(json.dumps(data))
        self.assertIn("no feature 'login'",
                      self.fails("close", "-w", "w1", "--done", "core/login"))
        self.assertEqual(self.entry("w1")["status"], "planned")
        self.ok("close", "-w", "w1", "--leave-open", "core/login")

    def test_the_close_record_matches_the_registry_schema(self) -> None:
        from tests.test_schema import load_schema, problems
        self.ok("close", "-w", "w1", "--done", "core/login")
        schema = load_schema("registry")
        data = json.loads(self.registry.read_text())
        self.assertEqual(problems(data, schema, schema), [])
        row = data["workstreams"][0]
        for bad in ({"done": "core/login", "leftOpen": []}, {"done": []},
                    {"done": [], "leftOpen": [], "extra": 1}):
            with self.subTest(bad=bad):
                broken = {**row, "closed": {**row["closed"], "features": bad}}
                self.assertTrue(problems({**data, "workstreams": [broken]}, schema, schema))


class RecordTests(WsTestCase):
    """ws close --record settles features linked to a done workstream after it closed (D026),
    and changes nothing on the row but its close record."""

    def setUp(self) -> None:
        super().setUp()
        for ref, title in (("core", "Core"), ("core/login", "Login"), ("core/signup", "Signup")):
            self.ok("epic", "new", ref, "--title", title, "--summary", "s")
        self.ok("epic", "status", "core/signup", "planned")
        self.epics_index = self.root / "epics" / "epics.json"

    def closed_ws(self, ws_id: str, *close_args: str, link: tuple[str, ...] = ()) -> dict:
        """A done workstream, closed with `close_args`, then linked to `link`; HEAD moves on
        after the close, so a rewritten closed.commit would show."""
        self.new_ws(ws_id, ws_id.upper())
        for ref in close_args[1::2]:  # each --done/--leave-open ref is linked before close
            self.ok("link", "-w", ws_id, "--feature", ref)
        self.write_queue([task(f"{ws_id.upper()}-01", 10, status="done", commit="abc")], ws_id)
        self.ok("close", "-w", ws_id, *close_args)
        self.git("commit", "--allow-empty", "-m", "after close")
        for ref in link:
            self.ok("link", "-w", ws_id, "--feature", ref)
        return self.entry(ws_id)

    def feature_status(self, feature_id: str) -> str:
        data = json.loads(self.epics_index.read_text())
        return next(f for f in data["epics"][0]["features"] if f["id"] == feature_id)["status"]

    def unchanged(self, before: dict, after: dict) -> None:
        for key in ("status", "completedAt", "progress"):
            self.assertEqual(after.get(key), before.get(key), key)
        for key in ("commit", "pruned"):
            self.assertEqual(after["closed"][key], before["closed"][key], key)

    def test_c1_record_marks_a_feature_linked_after_close_done(self) -> None:
        before = self.closed_ws("w1", link=("core/login",))
        self.assertNotIn("features", before["closed"])
        self.assertNotIn("Implemented by", self.ok("epic", "show", "core/login"))
        self.assertIn("features done: core/login",
                      self.ok("close", "-w", "w1", "--record", "--done", "core/login",
                              "--dry-run"))
        self.assertEqual(self.entry("w1"), before)
        self.assertEqual(self.feature_status("login"), "proposed")
        self.ok("close", "-w", "w1", "--record", "--done", "core/login")
        after = self.entry("w1")
        self.unchanged(before, after)
        self.assertNotEqual(after["closed"]["commit"], self.git("rev-parse", "HEAD").strip())
        self.assertEqual(after["closed"]["features"], {"done": ["core/login"], "leftOpen": []})
        self.assertEqual(self.feature_status("login"), "done")
        out = self.ok("epic", "show", "core/login")
        self.assertIn("core/login: Login (done)", out)
        self.assertIn(f"Implemented by w1 ({before['closed']['commit']})", out)
        self.assertTrue((self.ws_dir / "w1").is_dir())

    def test_c2_record_leave_open_merges_into_the_existing_close_record(self) -> None:
        before = self.closed_ws("w1", "--done", "core/login", link=("core/signup",))
        self.assertEqual(before["closed"]["features"], {"done": ["core/login"], "leftOpen": []})
        self.ok("close", "-w", "w1", "--record", "--leave-open", "core/signup")
        after = self.entry("w1")
        self.unchanged(before, after)
        self.assertEqual(after["closed"]["features"],
                         {"done": ["core/login"], "leftOpen": ["core/signup"]})
        self.assertEqual((self.feature_status("login"), self.feature_status("signup")),
                         ("done", "planned"))
        self.assertIn("Implemented by w1", self.ok("epic", "show", "core/login"))
        self.assertNotIn("Implemented by", self.ok("epic", "show", "core/signup"))

    def test_c3_an_unnamed_linked_feature_refuses_record_and_the_dry_run(self) -> None:
        self.closed_ws("w1", link=("core/login", "core/signup"))
        before = (self.registry.read_text(), self.epics_index.read_text())
        for extra in (("--done", "core/login"), ("--done", "core/login", "--dry-run"),
                      (), ("--dry-run",)):
            with self.subTest(extra=extra):
                out = self.fails("close", "-w", "w1", "--record", *extra)
                for word in ("core/signup", "--done", "--leave-open"):
                    self.assertIn(word, out)
                self.assertEqual((self.registry.read_text(), self.epics_index.read_text()),
                                 before)
        self.assertEqual(self.feature_status("login"), "proposed")

    def test_c4_record_on_an_open_workstream_is_refused(self) -> None:
        self.new_ws("w2", "W2", "--feature", "core/login")
        before = (self.registry.read_text(), self.epics_index.read_text())
        for extra in ((), ("--dry-run",)):
            with self.subTest(extra=extra):
                out = self.fails("close", "-w", "w2", "--record", "--done", "core/login", *extra)
                self.assertIn("use ws close without --record", out)
                self.assertEqual((self.registry.read_text(), self.epics_index.read_text()),
                                 before)
        self.assertEqual(self.entry("w2")["status"], "planned")
        self.assertEqual(self.feature_status("login"), "proposed")

    def test_c5_a_feature_already_in_the_close_record_is_refused(self) -> None:
        self.closed_ws("w1", "--leave-open", "core/login", link=("core/signup",))
        before = (self.registry.read_text(), self.epics_index.read_text())
        for extra in (("--done", "core/login"),
                      ("--done", "core/login", "--leave-open", "core/signup"),
                      ("--leave-open", "core/login", "--done", "core/signup", "--dry-run")):
            with self.subTest(extra=extra):
                out = self.fails("close", "-w", "w1", "--record", *extra)
                self.assertIn("core/login", out)
                self.assertIn("already lists", out)
                self.assertEqual((self.registry.read_text(), self.epics_index.read_text()),
                                 before)
        self.assertEqual(self.feature_status("login"), "proposed")

    def test_record_checks_match_plain_close(self) -> None:
        self.closed_ws("w1", link=("core/login",))
        before = (self.registry.read_text(), self.epics_index.read_text())
        cases = ((("--done", "core/login", "--leave-open", "core/login"), "both"),
                 (("--done", "core/login", "--done", "core/signup"), "isn't linked"),
                 (("--done", "core/login", "--prune"), "--prune"))
        for extra, words in cases:
            with self.subTest(extra=extra):
                self.assertIn(words, self.fails("close", "-w", "w1", "--record", *extra))
                self.assertEqual((self.registry.read_text(), self.epics_index.read_text()),
                                 before)

    def test_record_with_nothing_linked_since_close_is_refused(self) -> None:
        self.closed_ws("w1", "--done", "core/login")
        self.assertIn("nothing to record", self.fails("close", "-w", "w1", "--record"))

    def test_the_merged_record_matches_the_registry_schema(self) -> None:
        from tests.test_schema import load_schema, problems
        self.closed_ws("w1", "--done", "core/login", link=("core/signup",))
        self.ok("close", "-w", "w1", "--record", "--done", "core/signup")
        self.assertEqual(self.entry("w1")["closed"]["features"],
                         {"done": ["core/login", "core/signup"], "leftOpen": []})
        schema = load_schema("registry")
        self.assertEqual(problems(json.loads(self.registry.read_text()), schema, schema), [])


class LinkTests(WsTestCase):
    """Registry rows link to epics and features; [epics] required makes an epic link mandatory."""

    def setUp(self) -> None:
        super().setUp()
        for ref in ("core", "core/login", "core/signup", "docs"):
            self.ok("epic", "new", ref, "--title", ref, "--summary", "s")

    def require(self) -> None:
        self.append_config("[epics]\nrequired = true")

    def links(self, ws_id: str) -> tuple[list[str], list[str]]:
        row = self.entry(ws_id)
        return row.get("epics"), row.get("features")

    def test_new_registers_its_epics_and_features(self) -> None:  # C1
        self.new_ws("w1", None, "--epic", "core", "--feature", "core/login")
        self.assertEqual(self.links("w1"), (["core"], ["core/login"]))
        self.assertIn("OK: 1 workstream(s)", self.ok("validate"))

    def test_a_feature_alone_links_its_epic(self) -> None:
        self.new_ws("w1", None, "--feature", "core/login")
        self.assertEqual(self.links("w1"), (["core"], ["core/login"]))

    def test_link_adds_and_remove_takes_away_a_feature(self) -> None:  # C2
        self.new_ws("w1", None, "--epic", "core", "--feature", "core/login")
        self.assertIn("w1: linked core/signup", self.ok("link", "-w", "w1", "--feature",
                                                       "core/signup"))
        self.assertEqual(self.links("w1"), (["core"], ["core/login", "core/signup"]))
        self.assertIn("w1: unlinked core/signup", self.ok("link", "-w", "w1", "--feature",
                                                         "core/signup", "--remove"))
        self.assertEqual(self.links("w1"), (["core"], ["core/login"]))

    def test_linking_a_feature_links_its_epic_and_twice_changes_nothing(self) -> None:
        self.new_ws("w1")
        self.ok("link", "-w", "w1", "--feature", "core/signup")
        self.assertEqual(self.links("w1"), (["core"], ["core/signup"]))
        before = self.registry.read_text()
        self.assertIn("nothing changed", self.ok("link", "-w", "w1", "--epic", "core"))
        self.assertEqual(self.registry.read_text(), before)

    def test_removing_an_epic_removes_its_features(self) -> None:
        self.new_ws("w1", None, "--epic", "docs", "--feature", "core/login")
        self.ok("link", "-w", "w1", "--epic", "core", "--remove")
        self.assertEqual(self.links("w1"), (["docs"], []))

    def test_removing_a_link_the_row_does_not_hold_is_refused(self) -> None:
        self.new_ws("w1", None, "--epic", "core")
        self.assertIn("w1 isn't linked to core/signup",
                      self.fails("link", "-w", "w1", "--feature", "core/signup", "--remove"))

    def test_new_refuses_an_unknown_epic_and_registers_nothing(self) -> None:  # C3
        code, out, err = self.ws("new", "w2", "--title", "t", "--summary", "s", "--epic", "nope")
        self.assertNotEqual(code, 0)
        self.assertIn("'nope'", err)
        rows = json.loads(self.registry.read_text())["workstreams"]
        self.assertNotIn("w2", [w["id"] for w in rows])
        self.assertFalse((self.ws_dir / "w2").exists())

    def test_unknown_or_misplaced_refs_are_refused(self) -> None:
        self.new_ws("w1")
        before = self.registry.read_text()
        for argv, said in ((["--feature", "core/nope"], "no feature 'nope'"),
                           (["--feature", "nope/x"], "no epic 'nope'"),
                           (["--epic", "core/login"], "is a feature, not an epic"),
                           (["--feature", "core"], "is an epic, not a feature"),
                           (["--epic", "Bad!"], "not an epic or epic/feature ref"),
                           ([], "name at least one --epic or --feature")):
            with self.subTest(argv=argv):
                self.assertIn(said, self.fails("link", "-w", "w1", *argv))
        self.assertEqual(self.registry.read_text(), before)

    def test_required_refuses_new_without_an_epic(self) -> None:  # C4
        self.require()
        code, out, err = self.ws("new", "w3", "--title", "t", "--summary", "s")
        self.assertNotEqual(code, 0)
        self.assertIn("pass --epic", err)
        self.assertFalse((self.ws_dir / "w3").exists())
        self.assertNotIn("w3", self.registry.read_text())

    def test_required_is_met_by_an_epic_or_a_feature(self) -> None:
        self.require()
        self.new_ws("w3", None, "--epic", "core")
        self.new_ws("w4", None, "--feature", "core/login")
        self.assertIn("OK: 2 workstream(s)", self.ok("validate"))

    def test_required_reports_an_older_row_with_no_epics(self) -> None:  # C5
        self.new_ws("old")
        data = json.loads(self.registry.read_text())
        for key in ("epics", "features"):
            data["workstreams"][0].pop(key)  # as rows written before links existed
        fsutil.write_json(self.registry, data)
        self.assertIn("OK: 1 workstream(s)", self.ok("validate"))
        self.require()
        out = self.fails("validate")
        self.assertIn("old: links to no epic", out)
        self.assertIn("`ws link -w old --epic <epic>`", out)
        self.assertIn("old: links to no epic", self.fails("validate", "-w", "old"))
        self.ok("link", "-w", "old", "--epic", "core")
        self.assertIn("OK: 1 workstream(s)", self.ok("validate"))

    def test_required_keeps_the_last_epic(self) -> None:
        self.new_ws("w1", None, "--epic", "core")
        self.require()
        self.assertIn("must keep an epic", self.fails("link", "-w", "w1", "--epic", "core",
                                                      "--remove"))
        self.assertEqual(self.links("w1"), (["core"], []))

    def test_required_reconcile_still_registers_then_validate_names_it(self) -> None:  # C6
        self.require()
        folder = self.ws_dir / "found"
        folder.mkdir()
        tasks.save(folder / "tasks_list.json", tasks.new_envelope("x"))
        self.assertIn("registered found", self.ok("reconcile"))
        self.assertEqual(self.links("found"), ([], []))
        out = self.fails("validate")
        self.assertIn("found: links to no epic", out)
        self.assertIn("`ws link -w found --epic <epic>`", out)

    def test_without_the_section_new_needs_no_epic(self) -> None:  # C7
        config = (self.root / ".workstream" / "config.toml").read_text()
        self.assertNotIn("\n[epics]", config)
        code, out, err = self.ws("new", "w5", "--title", "t", "--summary", "s", "--base", "abc")
        self.assertEqual(code, 0, err)
        self.assertNotIn("linked", out)
        self.assertEqual(self.links("w5"), ([], []))
        for path in (self.ws_dir / "w5").glob("*.md"):
            path.write_text(f"# {path.name}\n")
        self.assertIn("OK: 1 workstream(s), no integrity problems", self.ok("validate"))

    def test_validate_reports_links_that_no_longer_resolve(self) -> None:
        self.new_ws("w1", None, "--feature", "core/login")
        data = json.loads(self.registry.read_text())
        data["workstreams"][0].update(epics=["gone"], features=["core/login", "core/gone"])
        fsutil.write_json(self.registry, data)
        out = self.fails("validate")
        self.assertIn("w1: epics: no epic 'gone'", out)
        self.assertIn("w1: features: epic 'core' has no feature 'gone'", out)
        self.assertIn("w1: links to feature core/login but not to its epic core", out)
        data["workstreams"][0].update(epics="core", features=[])
        fsutil.write_json(self.registry, data)
        self.assertIn("w1: epics must be a list of refs", self.fails("validate"))


if __name__ == "__main__":
    unittest.main()
