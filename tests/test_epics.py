"""Epics and features through the CLI: ws epic new, list, show and status, and ws validate
checking the index against the spec files."""

from __future__ import annotations

import json
import re
import unittest

from tests.helpers import WsTestCase
from workstream import epics, registry

FILLED = """# Login

## Description

Signing in.

## Requirements

### R1: a password signs you in

## Acceptance criteria

### AC1: a right password opens the app

## Rules

### RULE1: never log a password
"""


class EpicCase(WsTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.epics_dir = self.root / "epics"
        self.index_path = self.epics_dir / "epics.json"

    def new(self, ref: str, title: str = "T") -> str:
        return self.ok("epic", "new", ref, "--title", title, "--summary", "s")

    def index(self) -> dict:
        return json.loads(self.index_path.read_text())

    def tree(self) -> list[str]:
        return sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*")
                      if ".git" not in p.parts)


class NewTests(EpicCase):
    def test_c1_an_epic_gets_a_spec_and_lists_as_proposed(self) -> None:
        self.new("core", "Core")
        text = (self.epics_dir / "core" / "EPIC.md").read_text()
        for item in ("### AC1", "### RULE1"):
            self.assertIn(item, text)
        self.assertIn("# Core\n", text)
        self.assertNotIn("{{TITLE}}", text)
        row = self.index()["epics"][0]
        self.assertEqual((row["id"], row["title"], row["summary"], row["status"], row["features"]),
                         ("core", "Core", "s", "proposed", []))
        out = self.ok("epic", "list")
        self.assertRegex(out, r"(?m)^core\s+proposed\s+Core$")

    def test_c2_a_feature_gets_its_spec_and_shows_under_its_epic(self) -> None:
        self.new("core", "Core")
        self.new("core/login", "Login")
        text = (self.epics_dir / "core" / "login.md").read_text()
        self.assertIn("Feature `core/login` of epic `core`", text)
        self.assertEqual(self.index()["epics"][0]["features"][0]["id"], "login")
        out = self.ok("epic", "show", "core")
        self.assertIn("core: Core (proposed)", out)
        self.assertRegex(out, r"(?m)^  features:\n    login\s+proposed\s+Login$")
        self.assertRegex(self.ok("epic", "list"), r"(?m)^  core/login\s+proposed\s+Login$")
        out = self.ok("epic", "show", "core/login")
        self.assertIn("core/login: Login (proposed)", out)
        self.assertIn("spec: epics/core/login.md", out)

    def test_c3_a_feature_of_an_unknown_epic_names_it_and_writes_nothing(self) -> None:
        before = self.tree()
        out = self.fails("epic", "new", "nope/login", "--title", "L", "--summary", "s")
        self.assertIn("'nope'", out)
        self.assertEqual(self.tree(), before)
        self.new("core")
        before = self.tree()
        index = self.index_path.read_text()
        out = self.fails("epic", "new", "nope/login", "--title", "L", "--summary", "s")
        self.assertIn("'nope'", out)
        self.assertEqual((self.tree(), self.index_path.read_text()), (before, index))

    def test_a_second_epic_or_feature_with_the_same_id_is_refused(self) -> None:
        self.new("core")
        self.new("core/login")
        self.assertIn("already exists", self.fails("epic", "new", "core", "--title", "T",
                                                   "--summary", "s"))
        self.assertIn("already exists", self.fails("epic", "new", "core/login", "--title", "T",
                                                   "--summary", "s"))
        self.assertEqual(len(self.index()["epics"][0]["features"]), 1)

    def test_a_bad_ref_is_refused(self) -> None:
        for ref in ("Core", "core/login/x", "core/", "/login", "1core"):
            with self.subTest(ref=ref):
                self.assertIn("is not an epic or epic/feature ref",
                              self.fails("epic", "new", ref, "--title", "T", "--summary", "s"))
        self.assertFalse(self.epics_dir.exists())

    def test_a_title_for_an_id_is_refused_with_0025s_words(self) -> None:
        # The words are written out, not taken from epics.ID_RULE, so a drift in either fails.
        quoted = ("ids are lower-case letters, digits, - or _, starting with a letter")
        out = self.fails("epic", "new", "views/My feature", "--title", "T", "--summary", "s")
        self.assertIn(f"'views/My feature' is not an epic or epic/feature ref: {quoted}\n", out)
        self.assertEqual(epics.ID_RULE, quoted)
        self.assertFalse(self.epics_dir.exists())

    def test_a_feature_named_like_the_epic_spec_is_refused(self) -> None:
        self.new("core")
        self.assertIn("EPIC.md", self.fails("epic", "new", "core/epic", "--title", "T",
                                            "--summary", "s"))

    def test_the_index_matches_the_code_and_the_dir_follows_the_config(self) -> None:
        self.append_config('[epics]\ndir = "specs/epics"\n')
        self.new("core")
        self.assertTrue((self.root / "specs/epics/core/EPIC.md").exists())
        self.assertEqual(self.index_path.exists(), False)
        data = json.loads((self.root / "specs/epics/epics.json").read_text())
        self.assertEqual(data["schemaVersion"], epics.SCHEMA_VERSION)
        self.ok("validate")


class ListShowTests(EpicCase):
    def test_list_hides_done_and_dropped_unless_all(self) -> None:
        self.new("core")
        self.new("core/login", "Login")
        self.new("core/logout", "Logout")
        self.new("old", "Old")
        self.ok("epic", "status", "core/logout", "dropped")
        self.ok("epic", "status", "old", "done")
        out = self.ok("epic", "list")
        self.assertIn("core/login", out)
        self.assertNotIn("core/logout", out)
        self.assertNotIn("Old", out)
        out = self.ok("epic", "list", "--all")
        self.assertIn("core/logout", out)
        self.assertRegex(out, r"(?m)^old\s+done\s+Old$")

    def test_an_empty_list_says_how_to_make_one(self) -> None:
        self.assertIn("ws epic new", self.ok("epic", "list"))

    def test_show_names_linked_workstreams(self) -> None:
        self.new("core")
        self.new("core/login")
        self.new_ws("alpha")
        data = registry.load(self.project())
        data["workstreams"][0].update(epics=["core"], features=["core/login"])
        registry.save(self.project(), data)
        self.assertIn("workstreams: alpha", self.ok("epic", "show", "core"))
        self.assertIn("workstreams: alpha", self.ok("epic", "show", "core/login"))
        self.assertRegex(self.ok("epic", "list"), r"(?m)^  core/login .*\[alpha\]$")

    def test_show_of_an_unknown_ref_fails(self) -> None:
        self.new("core")
        self.assertIn("no epic 'nope'", self.fails("epic", "show", "nope"))
        self.assertIn("no feature 'x'", self.fails("epic", "show", "core/x"))


class StatusTests(EpicCase):
    def test_c4_a_feature_takes_planned_but_not_done(self) -> None:
        self.new("core")
        self.new("core/login")
        self.ok("epic", "status", "core/login", "planned")
        self.assertEqual(self.index()["epics"][0]["features"][0]["status"], "planned")
        out = self.fails("epic", "status", "core/login", "done")
        self.assertIn("only ws close marks a feature done", out)
        self.assertEqual(self.index()["epics"][0]["features"][0]["status"], "planned")

    def test_an_epic_takes_done_only_with_no_features(self) -> None:
        self.new("solo")
        self.ok("epic", "status", "solo", "done")
        self.assertEqual(self.index()["epics"][0]["status"], "done")
        self.new("core")
        self.new("core/login")
        self.assertIn("an epic with features", self.fails("epic", "status", "core", "done"))
        self.assertEqual(self.index()["epics"][1]["status"], "proposed")

    def test_planned_with_placeholders_left_warns(self) -> None:
        self.new("core")
        self.assertIn("placeholder", self.ok("epic", "status", "core", "planned"))
        (self.epics_dir / "core" / "EPIC.md").write_text(FILLED)
        self.assertNotIn("placeholder", self.ok("epic", "status", "core", "planned"))

    def test_an_unknown_status_is_refused_by_the_parser(self) -> None:
        self.new("core")
        code, _, _ = self.ws("epic", "status", "core", "active")
        self.assertEqual(code, 2)


class OffersMatchTheWritesTests(EpicCase):
    """EV-01: ws epic status and ws link --remove accept exactly what the snapshot offers."""

    def row(self, ref: str) -> dict:
        data = json.loads(self.ok("snapshot", "--stale-hours", "100000"))
        epic_id, _, feature_id = ref.partition("/")
        epic = next(e for e in data["epics"] if e["id"] == epic_id)
        return next(f for f in epic["features"] if f["id"] == feature_id) if feature_id else epic

    def store(self, ref: str, status: str) -> None:
        data = self.index()
        epic_id, _, feature_id = ref.partition("/")
        epic = next(e for e in data["epics"] if e["id"] == epic_id)
        row = next(f for f in epic["features"] if f["id"] == feature_id) if feature_id else epic
        row["status"] = status
        self.index_path.write_text(json.dumps(data))

    def test_ev01_c5_epic_status_accepts_exactly_the_offered_choices(self) -> None:
        self.new("core")
        self.new("core/login")
        self.new("solo")
        self.new("busy")
        self.new_ws("w1", None, "--epic", "busy")
        data = registry.load(self.project())
        data["workstreams"][0]["status"] = "active"
        registry.save(self.project(), data)
        refs = ("core/login", "core", "solo", "busy")
        offered_any = set()
        for ref in refs:
            for current in epics.STATUS_VALUES:
                self.store(ref, current)
                saved = self.index_path.read_bytes()
                choices = self.row(ref)["statusChoices"]
                self.assertNotIn(current, choices)
                for status in epics.STATUS_VALUES:
                    if status == current:
                        continue
                    with self.subTest(ref=ref, current=current, status=status):
                        code, out, err = self.ws("epic", "status", ref, status)
                        self.assertEqual(code == 0, status in choices, out + err)
                        if status in choices:
                            offered_any.add((ref, status))
                    self.index_path.write_bytes(saved)
        # The loop isn't vacuous: done is offered where set_status takes it, and only there.
        self.assertIn(("solo", "done"), offered_any)
        self.assertNotIn(("core", "done"), offered_any)
        self.assertNotIn(("busy", "done"), offered_any)
        self.assertNotIn(("core/login", "done"), offered_any)
        self.assertIn(("core/login", "planned"), offered_any)

    def test_ev01_c6_link_remove_accepts_exactly_the_offered_unlinks(self) -> None:
        self.append_config("[epics]\nrequired = true")
        self.new("core")
        self.new("core/login")
        self.new("docs")
        self.new_ws("w1", None, "--epic", "core")
        self.new_ws("w2", None, "--epic", "core", "--epic", "docs")
        self.new_ws("w3", None, "--feature", "core/login")
        saved = self.project().registry_path.read_bytes()
        seen = {True: 0, False: 0}
        for ref, flag in (("core", "--epic"), ("docs", "--epic"), ("core/login", "--feature")):
            row = self.row(ref)
            for ws_id in row["workstreams"]:
                with self.subTest(ref=ref, ws=ws_id):
                    code, out, err = self.ws("link", "-w", ws_id, flag, ref, "--remove")
                    offered = ws_id in row["unlinkable"]
                    self.assertEqual(code == 0, offered, out + err)
                    seen[offered] += 1
                self.project().registry_path.write_bytes(saved)
        self.assertEqual(seen, {True: 3, False: 2})


class DerivedTests(EpicCase):
    """Shown status comes from the stored one and the registry rows; nothing stored changes."""

    def link(self, ws_id: str, status: str, epics_: list[str], features: list[str]) -> None:
        self.new_ws(ws_id)
        data = registry.load(self.project())
        row = next(w for w in data["workstreams"] if w["id"] == ws_id)
        row.update(status=status, epics=epics_, features=features)
        registry.save(self.project(), data)

    def stored(self, epic: int = 0, feature: int | None = None) -> str:
        row = self.index()["epics"][epic]
        return (row if feature is None else row["features"][feature])["status"]

    def test_c1_a_planned_feature_linked_to_an_active_workstream_shows_active(self) -> None:
        self.new("core")
        self.new("core/login", "Login")
        self.ok("epic", "status", "core/login", "planned")
        self.link("w1", "active", ["core"], ["core/login"])
        self.assertIn("core/login: Login (active; stored planned)",
                      self.ok("epic", "show", "core/login"))
        self.assertRegex(self.ok("epic", "show", "core"), r"(?m)^    login\s+active\s+Login")
        self.assertRegex(self.ok("epic", "list"), r"(?m)^  core/login\s+active\s+Login")
        self.assertEqual(self.stored(0, 0), "planned")
        # Once the workstream isn't open, the stored status shows again.
        data = registry.load(self.project())
        data["workstreams"][0]["status"] = "abandoned"
        registry.save(self.project(), data)
        self.assertIn("core/login: Login (planned)\n", self.ok("epic", "show", "core/login"))

    def test_c2_an_epic_with_one_done_and_one_dropped_feature_lists_as_done(self) -> None:
        self.new("core", "Core")
        self.new("core/login")
        self.new("core/logout")
        data = self.index()
        data["epics"][0]["features"][0]["status"] = "done"  # as ws close leaves it
        self.index_path.write_text(json.dumps(data))
        self.ok("epic", "status", "core/logout", "dropped")
        out = self.ok("epic", "list", "--all")
        self.assertRegex(out, r"(?m)^core\s+done\s+Core$")
        self.assertIn("core: Core (done; stored proposed)", self.ok("epic", "show", "core"))
        # Done is hidden from the plain list, like a stored done.
        self.assertNotRegex(self.ok("epic", "list"), r"(?m)^core\s")
        self.assertEqual(self.stored(), "proposed")

    def test_c3_an_epic_with_no_features_cant_be_done_while_a_linked_workstream_is_open(
            self) -> None:
        self.new("solo")
        self.link("w1", "planned", ["solo"], [])
        out = self.fails("epic", "status", "solo", "done")
        self.assertIn("w1", out)
        self.assertEqual(self.stored(), "proposed")
        data = registry.load(self.project())
        data["workstreams"][0]["status"] = "done"
        registry.save(self.project(), data)
        self.ok("epic", "status", "solo", "done")
        self.assertEqual(self.stored(), "done")

    def test_the_derivation_rules(self) -> None:
        index = {"epics": [
            {"id": "a", "status": "planned", "features": [
                {"id": "x", "status": "done"}, {"id": "y", "status": "dropped"}]},
            {"id": "b", "status": "dropped", "features": [{"id": "x", "status": "planned"}]},
            {"id": "c", "status": "planned", "features": [
                {"id": "x", "status": "dropped"}, {"id": "y", "status": "dropped"}]},
            {"id": "d", "status": "planned", "features": [
                {"id": "x", "status": "done"}, {"id": "y", "status": "planned"}]},
            {"id": "e", "status": "proposed", "features": []},
            {"id": "f", "status": "done", "features": []},
        ]}
        rows = [{"id": "w1", "status": "active", "epics": ["b"], "features": ["b/x"]},
                {"id": "w2", "status": "paused", "epics": ["e"], "features": []},
                {"id": "w3", "status": "done", "epics": ["d"], "features": ["d/y"]}]
        self.assertEqual(epics.derived(index, rows), {
            "a/x": "done", "a/y": "dropped", "a": "done",
            "b/x": "active", "b": "dropped",
            "c/x": "dropped", "c/y": "dropped", "c": "planned",
            "d/x": "done", "d/y": "planned", "d": "planned",
            "e": "active", "f": "done",
        })


class ValidateTests(EpicCase):
    def setUp(self) -> None:
        super().setUp()
        self.new("core")
        self.new("core/login")

    def test_new_specs_validate(self) -> None:
        self.ok("validate")

    def test_c5_a_feature_whose_spec_was_deleted_fails_naming_the_file(self) -> None:
        (self.epics_dir / "core" / "login.md").unlink()
        out = self.fails("validate")
        self.assertIn("epics/core/login.md: missing", out)

    def test_c6_a_spec_with_two_r1_headings_fails_naming_the_id(self) -> None:
        (self.epics_dir / "core" / "login.md").write_text(
            FILLED.replace("## Acceptance criteria", "### R1: again\n\n## Acceptance criteria"))
        out = self.fails("validate")
        self.assertIn("epics/core/login.md: R1 is used by more than one heading", out)

    def test_duplicate_ac_and_rule_ids_fail_too_and_r10_is_not_r1(self) -> None:
        path = self.epics_dir / "core" / "EPIC.md"
        path.write_text(FILLED + "\n### AC1: twice\n\n### RULE1: twice\n")
        out = self.fails("validate")
        self.assertIn("AC1 is used by more than one heading", out)
        self.assertIn("RULE1 is used by more than one heading", out)
        path.write_text(FILLED.replace("## Acceptance", "### R10: ten\n\n## Acceptance"))
        self.ok("validate")

    def test_a_missing_section_fails(self) -> None:
        (self.epics_dir / "core" / "login.md").write_text(FILLED.replace("## Rules", "## Notes"))
        self.assertIn("epics/core/login.md: no `## Rules` section", self.fails("validate"))

    def test_a_spec_with_no_row_fails(self) -> None:
        (self.epics_dir / "core" / "logout.md").write_text(FILLED)
        (self.epics_dir / "other").mkdir()
        (self.epics_dir / "other" / "EPIC.md").write_text(FILLED)
        out = self.fails("validate")
        self.assertIn("epics/core/logout.md: a spec with no row", out)
        self.assertIn("epics/other/EPIC.md: a spec with no row", out)

    def test_placeholders_fail_only_past_proposed(self) -> None:
        self.ok("epic", "status", "core/login", "dropped")
        self.ok("validate")
        self.ok("epic", "status", "core/login", "planned")
        self.assertIn("epics/core/login.md: planned but still has the {{DESCRIPTION}} "
                      "placeholder", self.fails("validate"))
        (self.epics_dir / "core" / "login.md").write_text(FILLED)
        self.ok("validate")

    def test_a_bad_row_fails(self) -> None:
        data = self.index()
        data["epics"][0]["features"][0]["status"] = "active"
        data["epics"].append(dict(data["epics"][0]))
        self.index_path.write_text(json.dumps(data))
        out = self.fails("validate")
        self.assertIn("epics/epics.json: core/login: status 'active' not in", out)
        self.assertIn("epics/epics.json: duplicate epic id: core", out)

    def test_a_broken_index_is_an_error_not_a_traceback(self) -> None:
        self.index_path.write_text("{")
        self.assertIn("epics/epics.json: not valid JSON", self.fails("validate"))
        self.index_path.write_text('{"epics": [{"title": "x"}]}')
        self.assertIn("epic row 1 has no id", self.fails("validate"))


FEATURE_FILLED = """# Login

## Description

Signing in.

## User journeys

### J1: a user signs in

1. Open the app.
2. Type the password.

## Acceptance criteria

### AC1: a right password opens the app

## Functional requirements

### R1: a password signs you in

## Technical requirements

### TR1: passwords are hashed

## Rules

### RULE1: never log a password
"""


def h2s(text: str) -> list[str]:
    return re.findall(r"(?m)^## (.+)$", text)


class ShapeTests(EpicCase):
    """FS-01: per-kind spec shapes, the legacy shape, and TR and J ids."""

    def test_fs01_c1_an_epic_scaffolds_without_requirements_or_journeys(self) -> None:
        self.ok("epic", "new", "core", "--title", "Core", "--summary", "s")
        text = (self.epics_dir / "core" / "EPIC.md").read_text()
        self.assertEqual(h2s(text), ["Description", "Acceptance criteria", "Rules"])
        self.assertEqual(list(epics.EPIC_SECTIONS), h2s(text))
        self.assertNotIn("Requirements", text)
        self.assertNotIn("requirements", text)
        self.assertNotIn("journeys", text)

    def test_fs01_c2_a_feature_scaffolds_the_six_sections(self) -> None:
        self.ok("epic", "new", "core", "--title", "Core", "--summary", "s")
        self.ok("epic", "new", "core/login", "--title", "Login", "--summary", "s")
        text = (self.epics_dir / "core" / "login.md").read_text()
        self.assertEqual(h2s(text), ["Description", "User journeys", "Acceptance criteria",
                                     "Functional requirements", "Technical requirements",
                                     "Rules"])
        self.assertEqual(list(epics.FEATURE_SECTIONS), h2s(text))
        for item in ("### J1", "### AC1", "### R1", "### TR1", "### RULE1"):
            self.assertIn(item, text)
        self.ok("validate")

    def planned_login(self, text: str) -> None:
        self.new("core")
        self.new("core/login")
        (self.epics_dir / "core" / "EPIC.md").write_text(FILLED)
        (self.epics_dir / "core" / "login.md").write_text(text)
        self.ok("epic", "status", "core/login", "planned")

    def test_fs01_c3_a_planned_legacy_feature_spec_passes(self) -> None:
        self.planned_login(FILLED)
        self.assertEqual(h2s(FILLED), list(epics.LEGACY_SECTIONS))
        self.ok("validate")

    def test_fs01_c3_a_planned_new_shape_feature_spec_passes(self) -> None:
        self.planned_login(FEATURE_FILLED)
        self.ok("validate")

    def test_fs01_c4_a_feature_without_technical_requirements_fails_naming_it(self) -> None:
        self.planned_login(FEATURE_FILLED)
        path = self.epics_dir / "core" / "login.md"
        path.write_text(FEATURE_FILLED.replace(
            "## Technical requirements\n\n### TR1: passwords are hashed\n\n", ""))
        out = self.fails("validate")
        self.assertIn("epics/core/login.md: no `## Technical requirements` section", out)
        self.assertNotIn("no `## Requirements` section", out)

    def test_fs01_an_epic_in_neither_shape_fails_naming_its_own_shape(self) -> None:
        self.new("core")
        (self.epics_dir / "core" / "EPIC.md").write_text(FILLED.replace("## Rules", "## Notes"))
        out = self.fails("validate")
        self.assertIn("epics/core/EPIC.md: no `## Rules` section", out)
        self.assertNotIn("User journeys", out)

    def test_fs01_c5_two_tr1_headings_fail_naming_tr1(self) -> None:
        self.planned_login(FEATURE_FILLED.replace("## Rules", "### TR1: again\n\n## Rules"))
        out = self.fails("validate")
        self.assertIn("epics/core/login.md: TR1 is used by more than one heading", out)

    def test_fs01_c5_two_j1_headings_fail_but_j1_and_j10_pass(self) -> None:
        self.planned_login(FEATURE_FILLED.replace("## Acceptance", "### J1: again\n\n"
                                                  "## Acceptance"))
        self.assertIn("epics/core/login.md: J1 is used by more than one heading",
                      self.fails("validate"))
        (self.epics_dir / "core" / "login.md").write_text(FEATURE_FILLED.replace(
            "## Acceptance", "### J10: tenth\n\n1. Step.\n\n## Acceptance"))
        self.ok("validate")

    def test_fs01_spec_id_re_reads_tr_and_j(self) -> None:
        for title, want in (("TR1: x", "TR1"), ("J10: x", "J10"), ("R2: x", "R2"),
                            ("RULE3: x", "RULE3"), ("AC4: x", "AC4")):
            with self.subTest(title=title):
                self.assertEqual(epics.SPEC_ID_RE.match(title)[1], want)


class NoEpicsTests(WsTestCase):
    def test_c7_without_the_section_or_folder_validate_prints_what_it_did(self) -> None:
        self.new_ws("alpha")
        config = (self.root / ".workstream/config.toml").read_text()
        self.assertNotIn("\n[epics]", config)
        self.assertFalse((self.root / "epics").exists())
        out = self.ok("validate")
        self.assertEqual(out, "OK: 1 workstream(s), no integrity problems\n")
        # The same report the registry alone gives: epics add nothing to it.
        errors, warnings, count = registry.validate_all(self.project())
        self.assertEqual((errors, warnings, count), ([], [], 1))
        self.assertEqual(epics.validate(self.project()), [])


if __name__ == "__main__":
    unittest.main()
