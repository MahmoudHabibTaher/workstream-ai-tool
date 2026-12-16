"""The project config: defaults, and that a typo is an error rather than a silent no-op."""

from __future__ import annotations

import tomllib
import unittest

from tests.helpers import WsTestCase
from workstream.config import Config, load_config, parse_config, render_default
from workstream.errors import WsError


class ParseTests(unittest.TestCase):
    def test_an_empty_file_reads_as_the_defaults(self) -> None:
        self.assertEqual(parse_config({}), Config())

    def test_production_defaults_to_the_integration_branch(self) -> None:
        config = parse_config({"branches": {"integration": "trunk"}})
        self.assertEqual((config.integration, config.production), ("trunk", "trunk"))

    def test_reads_every_section(self) -> None:
        config = parse_config({
            "schema": 1,
            "paths": {"workstreams": "plans"},
            "branches": {"integration": "develop", "production": "main",
                         "task": "wip/{slug}", "merge": "squash"},
            "commands": {"test": "make test"},
            "adequacy": {"behaviour": ["test"]},
            "requires": {"values": ["gpu", "user"], "foreground": ["user"]},
            "worktree": {"setup": ["make deps"]},
            "cases": {"command": "run {test}", "kinds": ["behaviour"]},
            "parallel": {"max_workers": 5},
            "release": {"mode": "runbook", "runbook": "docs/release.md"},
            "baseline": {"lint": {"parser": "sarif", "report": "lint.sarif"}},
        })
        self.assertEqual(config.workstreams_dir, "plans")
        self.assertEqual((config.integration, config.production, config.merge),
                         ("develop", "main", "squash"))
        self.assertEqual(config.commands, {"test": "make test"})
        self.assertEqual(config.adequacy, {"behaviour": ["test"]})
        self.assertEqual(config.requires_values, ("gpu", "user"))
        self.assertEqual(config.worktree_setup, ("make deps",))
        self.assertEqual((config.case_command, config.case_kinds), ("run {test}", ("behaviour",)))
        self.assertEqual(config.max_workers, 5)
        self.assertEqual((config.release_mode, config.release_runbook),
                         ("runbook", "docs/release.md"))
        self.assertEqual(config.baseline_parsers, {"lint": {"parser": "sarif", "report": "lint.sarif"}})

    def test_branch_for_follows_the_pattern(self) -> None:
        config = parse_config({"branches": {"task": "wip/{slug}"}})
        self.assertEqual(config.branch_for("SP-01"), "wip/sp-01")
        self.assertEqual(config.task_branch_glob(), "wip/*")

    def test_refuses_what_would_silently_turn_a_rule_off(self) -> None:
        cases = [
            ({"comands": {}}, "unknown key(s): comands"),
            ({"schema": 2}, "schema 2 is not supported"),
            ({"branches": "main"}, "[branches] must be a table"),
            ({"branches": {"integration": 1}}, "branches.integration must be a string"),
            ({"branches": {"task": "task"}}, "branches.task must contain {slug}"),
            ({"branches": {"merge": "rebase"}}, "branches.merge must be one of"),
            ({"commands": {"test": ""}}, "commands.test must be a non-empty string"),
            ({"commands": {"test": 1}}, "commands.test must be a non-empty string"),
            ({"adequacy": {"behaviour": "test"}}, "adequacy.behaviour must be a list of strings"),
            ({"requires": {"values": ["a"], "foreground": ["b"]}},
             "requires.foreground names unknown value(s): b"),
            ({"parallel": {"max_workers": 0}}, "parallel.max_workers must be a positive integer"),
            ({"parallel": {"max_workers": True}}, "parallel.max_workers must be a positive integer"),
            ({"release": {"mode": "always"}}, "release.mode must be one of"),
            ({"baseline": {"lint": {"parser": "xml"}}}, "baseline.lint.parser must be one of"),
            ({"cases": {"command": "run tests"}}, "cases.command must contain {test}"),
            ({"cases": {"command": " "}}, "cases.command must contain {test}"),
            ({"cases": {"kinds": ["behaviour"]}}, "cases.kinds needs cases.command"),
            ({"cases": {"command": 1}}, "cases.command must be a string"),
            ({"cases": {"command": "run {test}", "kinds": "behaviour"}},
             "cases.kinds must be a list of strings"),
            ({"baseline": {"lint": "regex"}}, "baseline.lint must be a table"),
            ({"gates": {"verify": "strict"}}, "gates.verify must be one of warn, block"),
            ({"gates": {"scope": True}}, "gates.scope must be a string"),
            ({"gates": {"scop": "block"}}, "gates: unknown key(s): scop"),
            ({"gates": "block"}, "[gates] must be a table"),
            ({"epics": {"requird": True}}, "epics: unknown key(s): requird"),
            ({"epics": {"required": "yes"}}, "epics.required must be true or false"),
            ({"epics": {"dir": 1}}, "epics.dir must be a string"),
            ({"epics": {"dir": "../specs"}}, "epics.dir must be a folder inside the project"),
            ({"epics": {"dir": "/specs"}}, "epics.dir must be a folder inside the project"),
            ({"epics": {"dir": ""}}, "epics.dir must be a folder inside the project"),
            ({"epics": "epics"}, "[epics] must be a table"),
        ]
        for raw, message in cases:
            with self.subTest(raw=raw):
                with self.assertRaises(WsError) as caught:
                    parse_config(raw)
                self.assertIn(message, str(caught.exception))

    def test_gates_warn_unless_the_project_says_block(self) -> None:
        self.assertEqual((Config().scope_gate, Config().verify_gate), ("warn", "warn"))
        config = parse_config({"gates": {"scope": "block"}})
        self.assertEqual((config.scope_gate, config.verify_gate), ("block", "warn"))
        config = parse_config({"gates": {"scope": "warn", "verify": "block"}})
        self.assertEqual((config.scope_gate, config.verify_gate), ("warn", "block"))

    def test_the_default_files_gates_example_is_commented_and_valid(self) -> None:
        text = render_default("trunk")
        config = parse_config(tomllib.loads(text))
        self.assertEqual((config.scope_gate, config.verify_gate), ("warn", "warn"))
        example = text[text.index("# [gates]"):].split("\n\n", 1)[0]
        raw = tomllib.loads(example.replace("# ", "").replace("#", ""))
        config = parse_config(raw)
        self.assertEqual((config.scope_gate, config.verify_gate), ("block", "block"))

    def test_epics_default_to_an_epics_folder_not_required(self) -> None:
        self.assertEqual((Config().epics_dir, Config().epics_required), ("epics", False))
        config = parse_config({"epics": {"dir": "specs/epics/", "required": True}})
        self.assertEqual((config.epics_dir, config.epics_required), ("specs/epics", True))

    def test_the_default_files_epics_example_is_commented_and_valid(self) -> None:
        text = render_default("trunk")
        self.assertNotIn("\n[epics]", text)
        self.assertEqual(parse_config(tomllib.loads(text)).epics_required, False)
        example = text[text.index("# [epics]"):].split("\n\n", 1)[0]
        config = parse_config(tomllib.loads(example.replace("# ", "").replace("#", "")))
        self.assertEqual((config.epics_dir, config.epics_required), ("epics", True))

    def test_the_default_file_parses(self) -> None:
        config = parse_config(tomllib.loads(render_default("trunk")))
        self.assertEqual((config.integration, config.production), ("trunk", "trunk"))
        self.assertEqual(config.commands, {})

    def test_the_default_files_cases_example_is_commented_and_valid(self) -> None:
        text = render_default("trunk")
        self.assertEqual(parse_config(tomllib.loads(text)).case_command, "")
        example = text[text.index("# [cases]"):].split("\n\n", 1)[0]
        raw = tomllib.loads(example.replace("# ", "").replace("#", ""))
        self.assertIn("{test}", parse_config(raw).case_command)
        self.assertEqual(parse_config(raw).case_kinds, ("behaviour",))
        self.assertEqual((parse_config(raw).case_tests, parse_config(raw).case_setup),
                         (("tests/**",), ()))

    def test_the_default_files_review_example_is_commented_and_valid(self) -> None:
        text = render_default("trunk")
        self.assertNotIn("\n[review]", text)
        self.assertEqual(parse_config(tomllib.loads(text)).review_standards, ())
        example = text[text.index("# [review]"):].split("\n\n", 1)[0]
        config = parse_config(tomllib.loads(example.replace("# ", "").replace("#", "")))
        self.assertEqual(config.review_standards, ("docs/standards.md",))

    def test_the_new_keys_default_to_off(self) -> None:
        config = parse_config({"cases": {"command": "run {test}"}})
        self.assertEqual((config.case_tests, config.case_setup, config.review_standards),
                         ((), (), ()))

    def test_c1_cases_tests_and_setup_load(self) -> None:
        config = parse_config(tomllib.loads(
            '[cases]\ncommand = "run {test}"\ntests = ["tests/*.py"]\nsetup = ["true"]\n'))
        self.assertEqual(config.case_tests, ("tests/*.py",))
        self.assertEqual(config.case_setup, ("true",))

    def test_c2_a_typo_under_cases_fails_naming_the_key(self) -> None:
        with self.assertRaises(WsError) as caught:
            parse_config(tomllib.loads('[cases]\ncommand = "run {test}"\ntest = ["tests/*.py"]\n'))
        self.assertIn("cases: unknown key(s): test", str(caught.exception))

    def test_c3_tests_or_setup_without_a_command_fails(self) -> None:
        for raw, message in (({"cases": {"tests": ["tests/*.py"]}},
                              "cases.tests needs cases.command"),
                             ({"cases": {"setup": ["true"]}}, "cases.setup needs cases.command")):
            with self.subTest(raw=raw):
                with self.assertRaises(WsError) as caught:
                    parse_config(raw)
                self.assertIn(message, str(caught.exception))
        for raw, message in (({"cases": {"command": "run {test}", "tests": "tests/*.py"}},
                              "cases.tests must be a list of strings"),
                             ({"cases": {"command": "run {test}", "setup": [1]}},
                              "cases.setup must be a list of strings")):
            with self.subTest(raw=raw):
                with self.assertRaises(WsError) as caught:
                    parse_config(raw)
                self.assertIn(message, str(caught.exception))

    def test_c4_review_standards_load_and_a_stray_review_key_fails(self) -> None:
        config = parse_config(tomllib.loads('[review]\nstandards = ["CLAUDE.md"]\n'))
        self.assertEqual(config.review_standards, ("CLAUDE.md",))
        with self.assertRaises(WsError) as caught:
            parse_config(tomllib.loads("[review]\nsources = []\n"))
        self.assertIn("review: unknown key(s): sources", str(caught.exception))
        for raw, message in (({"review": {"standards": "CLAUDE.md"}},
                              "review.standards must be a list of strings"),
                             ({"review": "CLAUDE.md"}, "[review] must be a table")):
            with self.subTest(raw=raw):
                with self.assertRaises(WsError) as caught:
                    parse_config(raw)
                self.assertIn(message, str(caught.exception))


class FileTests(WsTestCase):
    def test_a_syntax_error_is_an_error_not_a_traceback(self) -> None:
        (self.root / ".workstream/config.toml").write_text("not = = toml")
        self.assertIn(".workstream/config.toml", self.fails("list"))

    def test_c5_a_gate_value_other_than_warn_or_block_fails_every_command(self) -> None:
        self.new_ws()
        self.append_config('\n[gates]\nscope = "strict"\n')
        for argv in (["list"], ["validate"], ["status"], ["next", "-w", "alpha"],
                     ["settle", "T1", "-w", "alpha"], ["doctor"]):
            with self.subTest(argv=argv):
                out = self.fails(*argv)
                self.assertIn(".workstream/config.toml: gates.scope must be one of warn, block, "
                              "got 'strict'", out)

    def test_c8_an_unknown_epics_key_fails_every_command(self) -> None:
        self.new_ws()
        self.append_config("[epics]\nrequird = true\n")
        for argv in (["list"], ["validate"], ["status"], ["epic", "list"],
                     ["next", "-w", "alpha"], ["doctor"]):
            with self.subTest(argv=argv):
                out = self.fails(*argv)
                self.assertIn(".workstream/config.toml: epics: unknown key(s): requird", out)

    def test_c1_the_projects_config_reports_case_tests_and_setup(self) -> None:
        self.append_config('\n[cases]\ncommand = "run {test}"\ntests = ["tests/*.py"]\n'
                           'setup = ["true"]\n')
        config = load_config(self.root / ".workstream/config.toml")
        self.assertEqual((config.case_tests, config.case_setup), (("tests/*.py",), ("true",)))
        self.ok("list")

    def test_c2_a_cases_typo_fails_every_command(self) -> None:
        self.new_ws()
        self.append_config('\n[cases]\ncommand = "run {test}"\ntest = ["tests/*.py"]\n')
        for argv in (["list"], ["validate"], ["status"]):
            with self.subTest(argv=argv):
                self.assertIn(".workstream/config.toml: cases: unknown key(s): test",
                              self.fails(*argv))


if __name__ == "__main__":
    unittest.main()
