"""The published JSON Schemas match what the CLI writes and what the code validates. Any tool
building on `ws` trusts these files, so a drift between them and the code is a broken contract.

The checker below covers the subset of JSON Schema those files use, so the suite stays stdlib
only."""

from __future__ import annotations

import argparse
import json
import unittest
from pathlib import Path

from tests.helpers import WsTestCase, evidence_text, task
from workstream import audit, cli, epics, graph, registry, snapshot, tasks

SCHEMA_DIR = Path(__file__).resolve().parent.parent / "schema"
JSON_TYPES = {"string": str, "integer": int, "boolean": bool, "array": list, "object": dict,
              "null": type(None)}


def load_schema(name: str) -> dict:
    return json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text())


def problems(value: object, schema: dict, root: dict, where: str = "$") -> list[str]:
    if "$ref" in schema:
        file, _, pointer = schema["$ref"].partition("#")
        if file:  # another schema in this folder, e.g. tasks.schema.json#/$defs/task
            root = json.loads((SCHEMA_DIR / file).read_text())
        target = root
        for part in filter(None, pointer.split("/")):
            target = target[part]
        return problems(value, target, root, where)
    if "const" in schema and value != schema["const"]:
        return [f"{where}: {value!r} is not {schema['const']!r}"]
    if "enum" in schema and value not in schema["enum"]:
        return [f"{where}: {value!r} not in {schema['enum']}"]
    if "oneOf" in schema:
        if sum(not problems(value, s, root, where) for s in schema["oneOf"]) != 1:
            return [f"{where}: matches no single oneOf branch: {value!r}"]
        return []
    out: list[str] = []
    if "type" in schema:
        kinds = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_is(value, k) for k in kinds):
            return [f"{where}: {value!r} is not {kinds}"]
    if isinstance(value, dict):
        out += [f"{where}: missing {k}" for k in schema.get("required", []) if k not in value]
        props = schema.get("properties", {})
        for key, item in value.items():
            if key in props:
                out += problems(item, props[key], root, f"{where}.{key}")
            elif schema.get("additionalProperties") is False:
                out.append(f"{where}: unexpected key {key}")
    if isinstance(value, list) and "items" in schema:
        for n, item in enumerate(value):
            out += problems(item, schema["items"], root, f"{where}[{n}]")
    return out


def _is(value: object, kind: str) -> bool:
    if kind in ("integer", "number") and isinstance(value, bool):
        return False
    if kind == "number":
        return isinstance(value, (int, float))
    return isinstance(value, JSON_TYPES[kind])


class SchemaAgainstCodeTests(unittest.TestCase):
    def test_the_task_schema_names_every_field_the_code_knows(self) -> None:
        props = load_schema("tasks")["$defs"]["task"]["properties"]
        self.assertEqual(set(props), set(tasks.FIELD_TYPES))

    def test_enums_match_the_code(self) -> None:
        schema = load_schema("tasks")
        props = schema["$defs"]["task"]["properties"]
        self.assertEqual(props["status"]["enum"], list(tasks.STATUS_VALUES))
        self.assertEqual(props["mode"]["enum"], list(tasks.MODE_VALUES))
        self.assertEqual(props["releaseImpact"]["enum"][:-1], list(tasks.RELEASE_IMPACT_VALUES))
        self.assertEqual(schema["properties"]["tier"]["enum"], list(tasks.TIERS))
        self.assertEqual(schema["properties"]["schemaVersion"]["const"], tasks.SCHEMA_VERSION)
        reg = load_schema("registry")
        self.assertEqual(reg["$defs"]["workstream"]["properties"]["status"]["enum"],
                         list(registry.STATUS_VALUES))
        snap = load_schema("snapshot")
        self.assertEqual(snap["properties"]["snapshotVersion"]["const"],
                         snapshot.SNAPSHOT_VERSION)
        row = snap["properties"]["registry"]["items"]
        self.assertEqual(row["properties"]["actions"]["items"]["enum"],
                         [*snapshot.ROW_ACTIONS, "sync"])
        self.assertIn("actions", row["required"])
        launch = row["properties"]["launches"]["items"]
        self.assertEqual(launch["properties"]["kind"]["enum"], list(snapshot.LAUNCH_PROMPTS))
        self.assertIn("run-task", launch["properties"]["kind"]["enum"])
        self.assertEqual(launch["properties"]["ask"]["enum"],
                         sorted(set(snapshot.LAUNCH_ASKS.values())))
        self.assertIn("launches", row["required"])
        self.assertEqual(set(snap["properties"]["refresh"]["items"]["properties"]),
                         {"path", "recursive"})
        self.assertIn("refresh", snap["required"])

    def test_status_choices_names_the_act_action(self) -> None:
        described = load_schema("snapshot")["$defs"]["statusChoices"]["description"]
        self.assertIn("ws act epic-status", described)

    def test_the_id_rule_is_described_and_optional(self) -> None:
        snap = load_schema("snapshot")
        # Optional: a snapshot from before it still validates, and a surface then asks as before.
        self.assertNotIn("idRule", snap["required"])
        rule = snap["properties"]["idRule"]
        self.assertEqual(rule["required"], ["pattern", "text"])
        self.assertFalse(rule["additionalProperties"])
        self.assertTrue(rule["description"])


class CasesSchemaTests(WsTestCase):
    def test_a_queue_with_cases_matches(self) -> None:
        self.new_ws()
        self.append_config('[cases]\ncommand = "echo {test}"')
        item = {"text": "works", "cases": [{"id": "C1", "case": "no input, prints nothing"}]}
        self.seed_ok([task("X-01", 10, verify=["make test"], acceptance=[item, "plain"])])
        schema = load_schema("tasks")
        self.assertEqual(self.by_id("X-01")["acceptance"], [item, "plain"])
        self.assertEqual(problems(self.queue(), schema, schema), [])

    def test_bad_cases_do_not(self) -> None:
        schema = load_schema("tasks")
        case = {"id": "C1", "case": "x"}
        for item in ({"text": "t", "kind": "manual", "cases": [case]},
                     {"text": "t", "cases": "C1"},
                     {"text": "t", "cases": [{"id": "C1"}]},
                     {"text": "t", "cases": [{**case, "extra": 1}]}):
            with self.subTest(item=item):
                queue = {"schemaVersion": 3, "tasks": [
                    task("X-01", 10, status="todo", acceptance=[item])]}
                self.assertTrue(problems(queue, schema, schema))

    def test_c5_a_held_case_matches_and_a_non_boolean_holds_does_not(self) -> None:
        self.new_ws()
        self.append_config('[cases]\ncommand = "echo {test}"')
        item = {"text": "works", "cases": [{"id": "C1", "case": "old rows load", "holds": True}]}
        self.seed_ok([task("X-01", 10, verify=["make test"], acceptance=[item])])
        schema = load_schema("tasks")
        self.assertEqual(self.by_id("X-01")["acceptance"], [item])
        self.assertEqual(problems(self.queue(), schema, schema), [])
        bad = {"text": "t", "cases": [{"id": "C1", "case": "x", "holds": "yes"}]}
        queue = {"schemaVersion": 3, "tasks": [task("X-01", 10, status="todo", acceptance=[bad])]}
        self.assertTrue(problems(queue, schema, schema))

    def test_the_id_pattern_matches_the_code(self) -> None:
        case = load_schema("tasks")["$defs"]["case"]["properties"]
        self.assertEqual(case["id"]["pattern"], tasks.CASE_ID_RE.pattern)


    def test_a_settled_task_keeps_its_case_results(self) -> None:
        schema = load_schema("tasks")
        kept = {"id": "C1", "tests": ["t.one"], "verdict": "pass"}
        for case, good in ((kept, True), ({**kept, "verdict": "known-only"}, False),
                           ({**kept, "log": "x"}, False), ({"id": "C1"}, False)):
            with self.subTest(case=case):
                queue = {"schemaVersion": 3, "tasks": [task(
                    "X-01", 10, status="todo",
                    verification={"tree": "", "at": "", "results": [], "cases": [case]})]}
                self.assertEqual(not problems(queue, schema, schema), good)


class LaunchesSchemaTests(unittest.TestCase):
    def snapshot_with(self, launches: list[dict]) -> dict:
        return {"snapshotVersion": snapshot.SNAPSHOT_VERSION, "repoRoot": "/r",
                "integrationBranch": "main",
                "registry": [{"id": "alpha", "status": "active", "progress": {},
                              "progressStale": False, "actions": ["pause"],
                              "launches": launches}],
                "epics": [], "revisions": {"registry": "x", "tasks": {}, "epics": ""},
                "watch": [], "refresh": [],
                "health": [], "git": {}}

    def test_a_snapshot_with_launches_passes(self) -> None:
        schema = load_schema("snapshot")
        data = self.snapshot_with(snapshot.row_launches("alpha", "active"))
        self.assertEqual(len(data["registry"][0]["launches"]), 4)
        self.assertEqual(problems(data, schema, schema), [])
        self.assertEqual(problems(self.snapshot_with([]), schema, schema), [])

    def test_a_run_task_launch_passes(self) -> None:
        schema = load_schema("snapshot")
        prompt = snapshot.LAUNCH_PROMPTS["run-task"].format(ws="alpha", task="AL-01")
        found = problems(self.snapshot_with([{"kind": "run-task", "prompt": prompt}]),
                         schema, schema)
        self.assertEqual(found, [])

    def test_an_unknown_launch_kind_is_rejected(self) -> None:
        schema = load_schema("snapshot")
        found = problems(self.snapshot_with([{"kind": "chat", "prompt": "hi"}]), schema, schema)
        self.assertTrue(any("'chat' not in" in p for p in found), found)

    def test_a_launch_with_an_extra_key_or_no_prompt_is_rejected(self) -> None:
        schema = load_schema("snapshot")
        self.assertTrue(problems(self.snapshot_with([{"kind": "run", "prompt": "p", "x": 1}]),
                                 schema, schema))
        self.assertTrue(problems(self.snapshot_with([{"kind": "run"}]), schema, schema))


class DetailFactsSchemaTests(unittest.TestCase):
    """unblocks and waitingOn on each task, and scope and baseline under -w."""

    def snapshot_with(self, **extra) -> dict:
        return {"snapshotVersion": snapshot.SNAPSHOT_VERSION, "repoRoot": "/r",
                "integrationBranch": "main", "registry": [], "epics": [],
                "revisions": {"registry": "x", "tasks": {}, "epics": ""},
                "watch": [], "refresh": [],
                "health": [], "git": {}, **extra}

    @staticmethod
    def a_task(**fields) -> dict:
        return {"id": "AL-01", "phase": 1, "priority": 10, "title": "t", "status": "todo",
                "mode": "background", "unblocks": ["AL-02"], "waitingOn": [], **fields}

    @staticmethod
    def a_key(**fields) -> dict:
        return {"key": "lint", "source": "project", "parser": "regex", "command": "ruff",
                "exit": 1, "findings": 2, "recordedAt": "2026-10-01T00:00:00Z",
                "commit": "c0", **fields}

    def check(self, **extra) -> list[str]:
        schema = load_schema("snapshot")
        return problems(self.snapshot_with(**extra), schema, schema)

    def test_the_new_fields_pass(self) -> None:
        self.assertEqual(self.check(
            tasks=[self.a_task()],
            scope={"inScope": ["src/"], "outOfScope": [], "rule": "r"},
            baseline={"keys": [self.a_key(), self.a_key(key="test", source="workstream",
                                                       exit=None, parser=None)],
                      "errors": []}), [])
        self.assertEqual(self.check(scope=None, baseline={"keys": [], "errors": ["bad"]}), [])

    def test_a_task_needs_both_graph_facts_as_id_lists(self) -> None:
        task_ = self.a_task()
        del task_["waitingOn"]
        self.assertTrue(any("missing waitingOn" in p for p in self.check(tasks=[task_])))
        self.assertTrue(self.check(tasks=[self.a_task(unblocks="AL-02")]))
        self.assertTrue(self.check(tasks=[self.a_task(waitingOn=[1])]))

    def test_scope_and_baseline_are_closed(self) -> None:
        self.assertTrue(self.check(scope={"inScope": [], "extra": 1}))
        self.assertTrue(self.check(scope="src/"))
        self.assertTrue(self.check(baseline={"keys": []}))
        self.assertTrue(self.check(baseline={"keys": [self.a_key(x=1)], "errors": []}))
        self.assertTrue(self.check(baseline={"keys": [self.a_key(source="elsewhere")],
                                             "errors": []}))
        self.assertTrue(self.check(baseline={"keys": [self.a_key(findings=["a"])],
                                             "errors": []}))

    def test_the_schema_requires_what_the_code_always_writes(self) -> None:
        snap = load_schema("snapshot")["properties"]
        self.assertTrue({"unblocks", "waitingOn"} <= set(snap["tasks"]["items"]["required"]))
        self.assertEqual(snap["baseline"]["required"], ["keys", "errors"])
        key = snapshot._baseline_key("lint", {}, "project", {})
        self.assertEqual(set(snap["baseline"]["properties"]["keys"]["items"]["required"]),
                         set(key))


class SnapshotEpicsSchemaTests(unittest.TestCase):
    """The snapshot's epics key and revisions.epics (EP-05)."""

    @staticmethod
    def a_feature(**fields) -> dict:
        return {"id": "login", "ref": "core/login", "title": "Login", "summary": "s",
                "created": "2026-12-08", "status": "active", "storedStatus": "planned",
                "workstreams": ["w1"], "spec": "epics/core/login.md",
                "statusChoices": ["proposed", "dropped"], "linkable": ["w2"],
                "unlinkable": ["w1"], "implementedBy": [], **fields}

    def an_epic(self, **fields) -> dict:
        return {"id": "core", "title": "Core", "summary": "s", "created": "2026-12-08",
                "status": "active", "storedStatus": "proposed", "workstreams": ["w1"],
                "features": [self.a_feature()], "spec": "epics/core/EPIC.md",
                "statusChoices": ["planned", "dropped"], "linkable": ["w2"],
                "unlinkable": ["w1"], **fields}

    def check(self, epics_: object, revisions: object | None = None) -> list[str]:
        schema = load_schema("snapshot")
        data = {"snapshotVersion": snapshot.SNAPSHOT_VERSION, "repoRoot": "/r",
                "integrationBranch": "main", "registry": [], "epics": epics_,
                "revisions": revisions or {"registry": "x", "tasks": {}, "epics": ""},
                "watch": [], "refresh": [], "health": [], "git": {}}
        return problems(data, schema, schema)

    def test_an_epic_tree_passes_and_both_keys_are_required(self) -> None:
        self.assertEqual(self.check([self.an_epic()]), [])
        self.assertEqual(self.check([]), [])
        snap = load_schema("snapshot")
        self.assertIn("epics", snap["required"])
        self.assertEqual(snap["properties"]["revisions"]["required"], ["registry", "tasks", "epics"])
        self.assertIs(snap["properties"]["revisions"]["additionalProperties"], False)
        self.assertIs(snap["additionalProperties"], False)
        self.assertTrue(any("missing epics" in p for p in self.check(
            [], {"registry": "x", "tasks": {}})))

    def test_epic_and_feature_rows_are_closed_and_typed(self) -> None:
        for bad in ([self.an_epic(extra=1)], [self.an_epic(workstreams="w1")],
                    [self.an_epic(features=[self.a_feature(extra=1)])],
                    [self.an_epic(features=[{k: v for k, v in self.a_feature().items()
                                             if k != "ref"}])],
                    [{k: v for k, v in self.an_epic().items() if k != "features"}],
                    [{k: v for k, v in self.an_epic().items() if k != "statusChoices"}],
                    [self.an_epic(linkable="w2")],
                    [self.an_epic(features=[self.a_feature(
                        implementedBy=[{"workstream": "w1"}])])],
                    [self.an_epic(features=[self.a_feature(
                        implementedBy=[{"workstream": "w1", "commit": "c", "x": 1}])])],
                    "core"):
            with self.subTest(bad=bad):
                self.assertTrue(self.check(bad))

    def test_the_rows_name_the_index_keys_the_code_copies(self) -> None:
        defs = load_schema("snapshot")["$defs"]
        added = {"status", "storedStatus", "workstreams"}
        offers = {"spec", "statusChoices", "linkable", "unlinkable"}  # EV-01
        self.assertEqual(set(defs["feature"]["properties"]),
                         set(epics.ROW_KEYS) | added | offers | {"ref", "implementedBy"})
        self.assertEqual(set(defs["epic"]["properties"]),
                         set(epics.ROW_KEYS) | added | offers | {"features"})
        # The CLI always writes every offer key, so each is required (T7 of epic_views).
        self.assertLessEqual(offers | {"implementedBy"}, set(defs["feature"]["required"]))
        self.assertLessEqual(offers, set(defs["epic"]["required"]))
        row = snapshot._epic_row({"id": "x", "title": "t", "summary": "s", "status": "planned",
                                  "created": "2026-12-08", "stray": 1}, "active", ["w1"])
        self.assertEqual(set(row), set(epics.ROW_KEYS) | added)


class SnapshotWithEpicsSchemaTests(WsTestCase):
    def test_ev01_a_snapshot_of_a_project_with_epics_validates_at_version_1(self) -> None:
        for ref in ("core", "core/login", "core/signup", "solo"):
            self.ok("epic", "new", ref, "--title", ref, "--summary", "s")
        self.new_ws("w1", None, "--feature", "core/login")
        self.new_ws("w2", None, "--epic", "solo")
        data = registry.load(self.project())
        data["workstreams"][0].update(status="done", closed={
            "commit": "abc1234", "pruned": False, "features": {"done": ["core/login"]}})
        registry.save(self.project(), data)
        epics.mark_done(self.project(), ["core/login"])
        snap = json.loads(self.ok("snapshot", "--stale-hours", "100000"))
        self.assertEqual(snap["snapshotVersion"], 1)
        login = snap["epics"][0]["features"][0]
        self.assertEqual(login["implementedBy"], [{"workstream": "w1", "commit": "abc1234"}])
        schema = load_schema("snapshot")
        self.assertEqual(problems(snap, schema, schema), [])


class EpicsSchemaTests(WsTestCase):
    def assert_index_valid(self) -> None:
        schema = load_schema("epics")
        index = json.loads((self.root / "epics" / "epics.json").read_text())
        self.assertEqual(problems(index, schema, schema), [], json.dumps(index, indent=1)[:600])

    def test_the_index_ws_epic_writes_matches_at_every_step(self) -> None:
        self.ok("epic", "new", "core", "--title", "Core", "--summary", "s")
        self.assert_index_valid()
        self.ok("epic", "new", "core/login", "--title", "Login", "--summary", "s")
        self.ok("epic", "status", "core/login", "planned")
        self.ok("epic", "new", "solo", "--title", "Solo", "--summary", "s")
        self.ok("epic", "status", "solo", "done")
        self.assert_index_valid()

    def test_the_schema_matches_the_code(self) -> None:
        schema = load_schema("epics")
        self.assertEqual(schema["properties"]["schemaVersion"]["const"], epics.SCHEMA_VERSION)
        self.assertEqual(schema["$defs"]["status"]["enum"], list(epics.STATUS_VALUES))
        self.assertEqual(schema["$defs"]["id"]["pattern"], registry.ID_RE.pattern)
        self.assertEqual(set(schema["$defs"]["feature"]["required"]), set(epics.ROW_KEYS))
        self.assertEqual(set(schema["$defs"]["epic"]["required"]),
                         set(epics.ROW_KEYS) | {"features"})

    def test_bad_rows_do_not_match(self) -> None:
        schema = load_schema("epics")
        row = {"id": "core", "title": "t", "summary": "s", "status": "proposed",
               "created": "2026-01-01", "features": []}
        for bad in ({**row, "status": "active"}, {**row, "extra": 1},
                    {k: v for k, v in row.items() if k != "features"},
                    {**row, "features": [{"id": "x"}]}):
            with self.subTest(bad=bad):
                index = {"schemaVersion": 1, "epics": [bad]}
                self.assertTrue(problems(index, schema, schema))


class RegistryLinksSchemaTests(WsTestCase):
    def test_a_registry_with_links_matches_and_the_fields_are_typed(self) -> None:
        self.ok("epic", "new", "core", "--title", "Core", "--summary", "s")
        self.ok("epic", "new", "core/login", "--title", "Login", "--summary", "s")
        self.new_ws("alpha", None, "--feature", "core/login")
        self.ok("new", "beta", "--title", "t", "--summary", "s")
        folder = self.root / "lib" / "workstreams" / "found"
        folder.mkdir(parents=True)
        tasks.save(folder / "tasks_list.json", tasks.new_envelope("x"))
        self.ok("reconcile")
        schema = load_schema("registry")
        data = json.loads(self.registry.read_text())
        self.assertEqual([(w["epics"], w["features"]) for w in data["workstreams"]],
                         [(["core"], ["core/login"]), ([], []), ([], [])])
        self.assertEqual(problems(data, schema, schema), [])
        row = data["workstreams"][0]
        for bad in ({**row, "epics": "core"}, {**row, "features": [1]},
                    {**row, "epics": None}):
            with self.subTest(bad=bad):
                self.assertTrue(problems({**data, "workstreams": [bad]}, schema, schema))

    def test_the_ref_patterns_match_the_code(self) -> None:
        props = load_schema("registry")["$defs"]["workstream"]["properties"]
        self.assertEqual(props["epics"]["items"]["pattern"], registry.ID_RE.pattern)
        bare = registry.ID_RE.pattern.strip("^$")
        self.assertEqual(props["features"]["items"]["pattern"], f"^{bare}/{bare}$")


class ChecksTheCheckerTests(unittest.TestCase):
    def test_it_catches_what_it_should(self) -> None:
        schema = {"type": "object", "required": ["a"], "additionalProperties": False,
                  "properties": {"a": {"type": "integer"}}}
        self.assertEqual(problems({"a": 1}, schema, schema), [])
        self.assertTrue(problems({"a": True}, schema, schema))
        self.assertTrue(problems({}, schema, schema))
        self.assertTrue(problems({"a": 1, "b": 2}, schema, schema))


class WrittenFilesTests(WsTestCase):
    """A workstream taken through its whole life; every file and document along the way."""

    def setUp(self) -> None:
        super().setUp()
        self.new_ws("alpha", "AL")
        self.seed_ok([
            task("AL-01", 10, files=["a.py"], acceptance=["x", {"text": "y", "kind": "manual"}]),
            task("AL-02", 20, files=["a.py"], requires=["browser"], blockedBy=["AL-01"]),
            task("AL-03", 30, files=["a.py"]),
        ])
        self.commit_all("alpha: create")

    def assert_valid(self, name: str, value: object) -> None:
        schema = load_schema(name)
        self.assertEqual(problems(value, schema, schema), [], json.dumps(value, indent=1)[:600])

    def assert_all_valid(self) -> None:
        self.assert_valid("tasks", self.queue())
        self.assert_valid("registry", json.loads(self.registry.read_text()))
        self.assert_valid("snapshot", json.loads(self.ok("snapshot")))
        self.assert_valid("snapshot", json.loads(self.ok("snapshot", "-w", "alpha")))

    def test_a_queue_seeded_from_a_plan_matches_with_its_approval_record(self) -> None:
        self.new_ws("beta", "BE")
        plan_file = self.root.parent / "plan.md"
        plan_file.write_text('# Plan\n\n### R1: it works\n\n```json ws-tasks\n[{"id": "BE-01", '
                             '"phase": 1, "priority": 10, "title": "t", "findings": ["R1"]}]\n```\n')
        self.ok("seed", "-w", "beta", "--from-plan", str(plan_file), "--approved-by", "Ann",
                "--force")
        queue = self.queue("beta")
        self.assertEqual(set(queue["plan"]), {"approvedBy", "approvedAt", "sha256"})
        self.assert_valid("tasks", queue)
        schema = load_schema("tasks")
        self.assertTrue(problems({**queue, "plan": {**queue["plan"], "extra": 1}}, schema, schema))
        self.assertTrue(problems({**queue, "plan": {"approvedBy": "Ann"}}, schema, schema))

    def test_a_queue_with_awaits_matches_and_awaits_must_be_ids(self) -> None:
        self.new_ws("beta", "BE")
        plan_file = self.root.parent / "plan.md"
        plan_file.write_text('# Plan\n\n### R1: it works\n\n```json ws-tasks\n[{"id": "BE-01", '
                             '"phase": 1, "priority": 10, "title": "t", "findings": ["R1"], '
                             '"awaits": ["Q1"]}]\n```\n\n```text ws-open\nQ1: which?\n```\n')
        self.ok("seed", "-w", "beta", "--from-plan", str(plan_file), "--approved-by", "Ann",
                "--force")
        queue = self.queue("beta")
        self.assertEqual(queue["tasks"][0]["awaits"], ["D002"])
        self.assert_valid("tasks", queue)
        schema = load_schema("tasks")
        bad = {**queue, "tasks": [{**queue["tasks"][0], "awaits": "D002"}]}
        self.assertTrue(problems(bad, schema, schema))

    def test_every_stage_matches_the_published_schemas(self) -> None:
        self.assert_all_valid()
        self.ok("claim", "-w", "alpha", "--by", "me", "AL-01", "AL-03")
        self.ok("sync")
        self.assert_all_valid()
        self.git("branch", "stray-branch")
        self.git("branch", "task/stray")
        self.git("worktree", "add", "-q", str(self.root.parent / "wt"), "task/stray")
        self.assert_all_valid()
        (self.root / "src.txt").write_text("x\n")
        merge = self.commit_all("work")
        self.assert_valid("review", json.loads(self.ok("review", "-w", "alpha", "AL-01")))
        self.assert_valid("review", json.loads(self.ok("review", "-w", "alpha", "AL-01", "--checks")))
        self.assert_valid("review-queue", json.loads(self.ok("review", "--queue")))
        # Marked done the way settle records it; its gates aren't what this test is about.
        for tid in ("AL-01", "AL-02", "AL-03"):
            tasks.update(self.ws_dir / "alpha" / "tasks_list.json", tid, self.project().config,
                         status="done", commit=merge)
        self.ok("sync")
        self.assert_all_valid()
        self.assert_valid("review", json.loads(
            self.ok("review", "-w", "alpha", "AL-01", "--file", "src.txt", "--checks")))
        self.assert_valid("review-queue", json.loads(self.ok("review", "--queue")))
        self.ok("close", "-w", "alpha", "--prune", "--yes")
        self.assert_valid("registry", json.loads(self.registry.read_text()))
        self.assert_valid("snapshot", json.loads(self.ok("snapshot")))

    def test_health_findings_stay_inside_the_kinds_the_schema_lists(self) -> None:
        kinds = load_schema("snapshot")["properties"]["health"]["items"]["properties"]["kind"]
        source = (Path(snapshot.__file__)).read_text()
        for kind in kinds["enum"]:
            self.assertIn(f'"{kind}"', source)

    def test_the_wave_exit_codes_stay_documented(self) -> None:
        self.assertEqual((graph.WAVE_READY, graph.WAVE_FINISHED, graph.WAVE_STUCK), (0, 2, 3))


def json_commands() -> list[str]:
    """Each subcommand whose parser takes --json, as its words joined by `-`: the name of its
    schema under schema/ (`launch check` -> launch-check.schema.json)."""
    found: list[str] = []

    def walk(parser: argparse.ArgumentParser, path: list[str]) -> None:
        for action in parser._actions:
            if isinstance(action, argparse._SubParsersAction):
                for name, sub in action.choices.items():
                    walk(sub, [*path, name])
            elif "--json" in action.option_strings:
                found.append("-".join(path))

    walk(cli.build_parser(), [])
    return sorted(set(found))


class EveryJsonOutputHasASchemaTests(unittest.TestCase):
    def test_c2_every_command_taking_json_has_a_schema(self) -> None:
        commands = json_commands()
        # The walk itself must see the commands, or an empty list would pass.
        self.assertLessEqual({"retro", "verify", "launch-check"}, set(commands), commands)
        missing = [c for c in commands if not (SCHEMA_DIR / f"{c}.schema.json").is_file()]
        self.assertEqual(missing, [], "no schema under schema/ for: " + ", ".join(
            f"ws {c.replace('-', ' ')} --json (wants schema/{c}.schema.json)" for c in missing))
        for name in commands:
            with self.subTest(name=name):
                self.assertTrue(load_schema(name)["title"])

    def test_a_ref_into_another_schema_resolves(self) -> None:
        schema = load_schema("show")
        good = {"id": "X-01", "phase": 1, "priority": 10, "title": "t", "status": "todo"}
        self.assertTrue(problems({**good, "status": "nope"}, schema, schema))
        self.assertTrue(problems("X-01", schema, schema))


class JsonOutputsValidateTests(WsTestCase):
    """One sample workstream: a landed task with a gotcha and a proposed decision, a task whose
    settle was refused, and one whose brief is over budget. Each --json output is checked.
    (test_settle's helpers import this module, so they're not borrowed from there.)"""

    def setUp(self) -> None:
        super().setUp()
        self.new_ws()
        self.set_commands(test="true")
        self.commit_all("config")
        data = registry.load(self.project())
        data["workstreams"][0]["baseCommit"] = self.git("rev-parse", "HEAD").strip()
        registry.save(self.project(), data)
        long = "word " * (audit.BRIEF_BUDGET * 2)
        self.seed_ok([task(tid, n * 10, verify=["test"], acceptance=[text]) for n, (tid, text)
                      in enumerate((("T1", "works"), ("T2", "works"), ("T3", long.strip())), 1)])
        self.commit_all("seeded")
        self.ok("claim", "--commit", "T1", "T2")
        self.ok("worktree", "create", "T1", "T2")
        one, two = (self.root / ".workstream" / "worktrees" / i for i in ("t1", "t2"))
        self.verified = json.loads(self.finish(one, "T1", evidence_text(
            "T1", gotchas="The fixture leaks a temp dir.",
            proposals="### P1: cache the parse\nFaster. Rejected: reparse."), verify=True))
        self.finish(two, "T2", evidence_text("T2"), verify=False)
        self.ws("settle", "T1", "T2")
        self.assertEqual(self.by_id("T1")["status"], "done")
        self.assertEqual(self.by_id("T2")["status"], "in-progress")

    def finish(self, where: Path, task_id: str, evidence: str, verify: bool) -> str:
        """Code, verify (its --json output), evidence, commit, as a worker does."""
        (where / "src").mkdir(exist_ok=True)
        (where / "src" / f"{task_id}.txt").write_text("x\n")
        out = ""
        if verify:
            code, out, err = self.ws_at(where, "verify", task_id, "-w", "alpha", "--json")
            self.assertEqual(code, 0, out + err)
        folder = where / "workstreams" / "alpha" / "evidence"
        folder.mkdir(exist_ok=True)
        (folder / f"{task_id}.md").write_text(evidence)
        self.git_at(where, "add", "-A")
        self.git_at(where, "commit", "-q", "-m", f"{task_id} work")
        return out

    def assert_valid(self, name: str, value: object) -> None:
        schema = load_schema(name)
        self.assertEqual(problems(value, schema, schema), [], json.dumps(value, indent=1)[:800])

    def test_c1_review_whole_validates(self) -> None:
        whole = json.loads(self.ok("review", "--whole", "-w", "alpha"))
        self.assertNotIn("error", whole)
        self.assertEqual([t["id"] for t in whole["tasks"]], ["T1"])
        self.assertTrue(whole["files"])
        self.assert_valid("review-whole", whole)
        with_hunks = json.loads(self.ok("review", "--whole", "-w", "alpha", "--file",
                                        "src/T1.txt"))
        self.assertIn("hunks", with_hunks)
        self.assert_valid("review-whole", with_hunks)
        schema = load_schema("review-whole")
        for bad in ({**whole, "extra": 1}, {**whole, "tasks": [{"id": "T1"}]},
                    {k: v for k, v in whole.items() if k != "foreign"}):
            with self.subTest(bad=bad):
                self.assertTrue(problems(bad, schema, schema))

    def test_c1_retro_json_validates(self) -> None:
        digest = json.loads(self.ok("retro", "-w", "alpha", "--json"))
        for source in ("gotchas", "decisions", "refusals", "briefs"):
            self.assertTrue(digest[source], source)
        self.assert_valid("retro", digest)
        schema = load_schema("retro")
        for bad in ({**digest, "extra": 1}, {**digest, "gotchas": [{"task": "T1"}]},
                    {**digest, "briefs": [{"task": "T3", "tokens": "many", "budget": 1}]}):
            with self.subTest(bad=bad):
                self.assertTrue(problems(bad, schema, schema))

    def test_the_other_json_outputs_validate(self) -> None:
        self.assert_valid("verify", self.verified)
        self.assert_valid("show", json.loads(self.ok("show", "T1", "-w", "alpha", "--json")))
        self.assert_valid("next", json.loads(self.ok("next", "-w", "alpha", "--json")))
        _, out, _ = self.ws("doctor", "--json")
        self.assert_valid("doctor", json.loads(out))
        _, out, _ = self.ws("audit", "context", "-w", "alpha", "--json")
        self.assert_valid("audit", json.loads(out))
        self.assert_valid("launch-check", json.loads(self.ok(
            "launch", "check", "-w", "alpha", "--kind", "run", "--json")))
        agents = json.loads(self.ok("launch", "agents", "--json"))
        self.assertTrue(agents["agents"])
        self.assert_valid("launch-agents", agents)
        self.assert_valid("launch-argv", json.loads(self.ok(
            "launch", "argv", "-w", "alpha", "--agent", agents["agents"][0]["agent"],
            "--prompt-kind", "run", "--json")))


if __name__ == "__main__":
    unittest.main()
