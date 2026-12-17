"""The protocol, the skills and what they cost: the limits are what stop prompts regrowing."""

from __future__ import annotations

import re
import shlex
import unittest
from unittest import mock

from tests.helpers import WsTestCase, evidence_text, task
from workstream import adapt, audit, gitutil, protocol, tasks
from workstream.cli import build_parser
from workstream.errors import WsError

COMMAND_RE = re.compile(r"`(ws [^`]+)`")
FENCED_RE = re.compile(r"^\s*(ws [a-z-]+.*)$", re.MULTILINE)


def fill_in(command: str) -> list[str]:
    """A command from the docs, with its placeholders given values."""
    text = re.sub(r"<[^>]+>", "x", command).replace("...", "x")
    return shlex.split(text)[1:]


class ProtocolTests(unittest.TestCase):
    def test_the_file_and_the_queue_agree_on_the_version(self) -> None:
        self.assertEqual(protocol.version(), tasks.PROTOCOL_VERSION)

    def test_sections(self) -> None:
        self.assertEqual(set(protocol.sections()),
                         {"worker", "files", "plan-shape", "map-shape", "task-schema",
                          "standards", "stop"})

    def test_standards_gives_sources_binding_rules_the_baseline_and_the_report(self) -> None:
        text = protocol.section("standards")
        for words in ("`[review] standards`", "agent instruction files", "CONTRIBUTING.md",
                      "CODING_STANDARDS.md", "Name what you used",
                      "A documented standard overrides the baseline",
                      "Each smell is a judgement call", "Skip what tooling enforces",
                      "adapted from Martin Fowler's *Refactoring*",
                      "each citing its source and the rule it breaks",
                      'labelled "possible <smell>" and quoting the hunk',
                      "Don't merge or rerank them with the spec findings"):
            self.assertIn(words, text)
        smells = ["Mysterious Name", "Duplicated Code", "Feature Envy", "Data Clumps",
                  "Primitive Obsession", "Repeated Switches", "Shotgun Surgery",
                  "Divergent Change", "Speculative Generality", "Message Chains", "Middle Man",
                  "Refused Bequest"]
        lines = re.findall(r"^- \*\*([^*]+):\*\* (.+)$", text, re.M)
        self.assertEqual([name for name, _ in lines], smells)
        for name, body in lines:
            what, arrow, fix = body.partition(" -> ")
            self.assertTrue(what and arrow and fix, name)

    def test_review_covers_a_whole_workstream_and_a_separate_standards_axis(self) -> None:
        text = protocol.skill_text("ws-review")
        for words in ("`ws review --whole -w <id>`",
                      "Judge it against PLAN.md's requirements and its end-to-end section",
                      "what is missing or partial, what is there unasked-for, and what is "
                      "implemented wrongly",
                      "A separate reviewer, never the spec reviewer",
                      "`ws protocol standards`",
                      "reported each under its own heading and never reranked together",
                      "don't pad it with style notes"):
            self.assertIn(words, text)
        self.assertIn("standards", protocol.referenced_sections(text))
        self.assertIn("1. `ws show <task> -w <id>`", text)

    def test_map_shape_gives_the_decide_plan_the_ticket_types_and_the_fog_test(self) -> None:
        text = protocol.section("map-shape")
        # The sections in order, fog as ### F1 patches.
        order = ["**Destination:**", "**Notes:**", "**Not yet specified:**",
                 "**Out of scope:**", "**Tickets:**"]
        self.assertEqual(sorted(order, key=text.index), order)
        self.assertIn("one `### F1: <one line>` patch each", text)
        self.assertIn("refuses it without a Destination", text)
        # The four types and who drives each.
        for row in ("| `research` | reading sources outside the repo and quoting them | "
                    "AFK: a background worker |",
                    "| `prototype` | building something small under its `files`, with the user | "
                    "HITL: `requires` lists `user`",
                    "| `grilling` | asking the user in rounds, never answering for them | "
                    "HITL: `requires` lists `user` |",
                    "| `task` | doing the work, or giving the user a checklist | "
                    "Either: its `requires` chooses |"):
            self.assertIn(row, text)
        self.assertEqual({k for k in tasks.TICKET_KINDS if f"| `{k}` |" in text},
                         set(tasks.TICKET_KINDS))
        self.assertIn("**Fog or ticket:** can the question be stated precisely now?", text)
        self.assertIn("Graduating a patch into a ticket, or ruling a ticket or a patch out of "
                      "scope, is a decision naming it, recorded with `ws decide`.", text)
        self.assertIn("`ws add --because <Dnnn>` and cites the patch in `findings`", text)
        self.assertIn("`ws update <ticket> --status deferred`", text)

    def test_the_wayfind_skill_charts_works_one_ticket_and_hands_off(self) -> None:
        text = protocol.skill_text("ws-wayfind")
        chart = text[text.index("## Chart a map"):text.index("## Work the map")]
        work = text[text.index("## Work the map"):text.index("## Finish")]
        finish = text[text.index("## Finish"):]
        # Charting: the destination, then the frontier breadth-first.
        self.assertLess(chart.index("**Grill the destination:**"),
                        chart.index("**Grill the frontier breadth-first:**"))
        self.assertIn("Interview in rounds", chart)
        self.assertIn("**If no fog shows, make no map:** say so, and ask the user how to proceed",
                      chart)
        self.assertIn("ws new <id> --tier decide --title", chart)
        # The epic link is conditional, as in ws-plan (D019).
        self.assertIn("If the project has an epics folder, choose the epic its destination serves",
                      chart)
        self.assertIn("pass it to the `new` command below as `--epic <epic>`", chart)
        self.assertIn("ws seed -w <id> --from-plan <plan file>", chart)
        self.assertIn("**Start research workers:** for each ready research ticket", chart)
        self.assertIn("a background worker whose whole prompt is: run `ws brief <ticket> -w <id>`",
                      chart)
        # Working: one ticket, HITL only with the user, settle, graduate by decision.
        self.assertIn("One ticket a session, research excepted", work)
        self.assertIn("Never a second ticket in a session.", work)
        self.assertIn("Resolve a grilling or prototype ticket only with the user", work)
        self.assertIn("`ws settle -w <id> <ticket>`", work)
        self.assertLess(work.index("ws decide"), work.index("ws add --because <Dnnn>"))
        self.assertIn("`ws update <ticket> --status deferred --commit -w <id>`", work)
        # Finishing: close and hand off, never build.
        self.assertIn("`ws wave -w <id>` exits 2 and no fog is left", finish)
        self.assertIn("`ws close -w <id>`", finish)
        self.assertIn("hand off to ws-epic, ws-feature or ws-plan", finish)
        self.assertIn("Never build the destination.", finish)
        self.assertIn("ws protocol map-shape", text)
        description = protocol.description(text)
        self.assertEqual(description, "Chart a foggy idea as a map of decision tickets, and "
                                      "resolve one a session. Never builds it.")
        self.assertLessEqual(audit.tokens(description), 25)

    def test_the_schema_says_how_to_catch_a_filter_that_matches_nothing(self) -> None:
        row = next(line for line in protocol.section("task-schema").splitlines()
                   if line.startswith("| `acceptance` |"))
        self.assertIn("A name filter that matches nothing can still exit 0", row)
        self.assertIn("`expect` should name the line the runner prints for that test passing", row)
        self.assertIn("a bare test name can match an echoed command", row)
        self.assertIn("`ws add --acceptance` can't set `expect`", row)
        self.assertIn("`ws seed` can add such a task to an existing queue", row)

    def test_the_schema_says_ws_update_can_set_expect(self) -> None:
        row = next(line for line in protocol.section("task-schema").splitlines()
                   if line.startswith("| `acceptance` |"))
        self.assertNotIn("`ws update` with `--acceptance` can't set `expect`", row)
        self.assertIn('--expect "<literal>" --because <Dnnn>` sets it', row)
        self.assertIn("without `--expect` the old literal goes", row)

    def test_a_worker_proposes_a_result_that_differs_from_acceptance(self) -> None:
        self.assertIn("A result that differs from an acceptance item goes under Proposed decisions "
                      "as well as in the proof, even if you think it's fine.",
                      protocol.section("worker"))

    def test_the_worker_and_the_schema_describe_cases_links_and_their_limits(self) -> None:
        schema = next(line for line in protocol.section("task-schema").splitlines()
                      if line.startswith("| `cases` |"))
        worker = next(line for line in protocol.section("worker").splitlines()
                      if line.startswith("- A task with cases:"))
        for text in (schema, worker):
            self.assertIn("`- C1 -> <test id>`", text)
            self.assertIn("a test can be weaker than its case", text)
        self.assertIn("a skipped test exits 0", schema)
        self.assertIn("a skipped test passes", worker)
        self.assertIn("Don't change or drop a case: propose that instead", worker)
        self.assertIn("that states no case", protocol.section("plan-shape"))

    def test_the_worker_and_the_schema_describe_the_base_run(self) -> None:
        schema = next(line for line in protocol.section("task-schema").splitlines()
                      if line.startswith("| `cases` |"))
        worker = next(line for line in protocol.section("worker").splitlines()
                      if line.startswith("- A task with cases:"))
        self.assertIn("each linked test must also fail on the base with only the branch's test "
                      "files laid on top, unless its case holds", worker)
        for words in ('`"holds": true`', "`[cases] tests`", "the base run",
                      "it must fail there, or pass for a case that holds"):
            self.assertIn(words, schema)

    def test_plan_and_review_say_their_part_about_the_base_run(self) -> None:
        self.assertIn("Mark a case `\"holds\": true` only for behaviour that must stay as it is",
                      protocol.skill_text("ws-plan"))
        self.assertIn("the base run shows a test fails without the change, but not that it "
                      "matches its case", protocol.skill_text("ws-review"))

    def test_each_skill_says_its_part_about_cases(self) -> None:
        for name, words in (
                ("ws-plan", "2 to 5 cases an item, each a situation and its expected outcome"),
                ("ws-review", "read each linked test against its approved case"),
                ("ws-coordinate", '`ws update <task> --case C1 "<text>" --because <Dnnn> '
                                  '--commit -w <id>`')):
            self.assertIn(words, protocol.skill_text(name), name)

    def test_an_unknown_section_names_the_real_ones(self) -> None:
        with self.assertRaisesRegex(WsError, "there is: worker"):
            protocol.section("nope")

    def test_the_eight_skills_exist_with_names_matching_their_folders(self) -> None:
        self.assertEqual(protocol.skill_names(),
                         ["ws-coordinate", "ws-epic", "ws-feature", "ws-plan", "ws-retro",
                          "ws-review", "ws-run", "ws-wayfind"])
        for name in protocol.skill_names():
            self.assertIn(f"name: {name}\n", protocol.skill_text(name))
            self.assertTrue(protocol.description(protocol.skill_text(name)))

    def test_every_section_a_skill_names_exists(self) -> None:
        known = set(protocol.sections())
        for name in protocol.skill_names():
            self.assertEqual(set(protocol.referenced_sections(protocol.skill_text(name))) - known,
                             set(), name)

    def test_every_section_has_a_reader(self) -> None:
        """A section no role loads is prose nobody reads."""
        named = {s for name in protocol.skill_names()
                 for s in protocol.referenced_sections(protocol.skill_text(name))}
        # The brief prints `worker` itself.
        self.assertEqual(set(protocol.sections()) - named - {"worker"}, set())

    def test_every_command_they_mention_parses(self) -> None:
        """Agents copy these. A renamed flag must not leave a skill telling them to use it."""
        parser = build_parser()
        texts = [protocol.PROTOCOL_FILE.read_text()]
        texts += [protocol.skill_text(n) for n in protocol.skill_names()]
        commands = {c for t in texts for c in COMMAND_RE.findall(t) + FENCED_RE.findall(t)}
        self.assertGreater(len(commands), 15)
        for command in sorted(commands):
            argv = fill_in(command)
            # A reference like `ws set-status` names a command, and its arguments follow in prose.
            with self.subTest(command=command), mock.patch("sys.stderr"):
                if argv[0] in ("set-status", "add", "protocol", "seed"):
                    self.assertIn(argv[0], parser.format_help())
                    continue
                if len(argv) == 1 and argv[0] in ("settle", "verify", "claim", "review", "update",
                                                  "show", "close", "brief", "reset", "decide"):
                    self.assertIn(argv[0], parser.format_help())
                    continue
                parser.parse_args(argv)

    def test_the_retro_skill_ranks_the_digest_and_applies_only_what_is_approved(self) -> None:
        text = protocol.skill_text("ws-retro")
        description = protocol.description(text)
        self.assertLessEqual(len(description) / 4, 20)
        steps = ["`ws retro -w <id>`", "read what it rests on", "**mechanical:** a check, test",
                 "**judgement:** a line in a `[review] standards` source",
                 "**steering:** a pointer in the instructions file or a skill",
                 "Prefer a check over a rule", "Rank the proposals by frequency and harm",
                 "the digest entries it rests on", "Apply only what the owner approves"]
        self.assertEqual(sorted(steps, key=text.index), steps)
        self.assertIn("each as its own commit", text)

    def test_coordinate_closes_with_walk_review_fixes_retro_deferred_then_close(self) -> None:
        text = protocol.skill_text("ws-coordinate")
        closing = text[text.index("**Closing,**"):text.index("**Releasing,**")]
        order = ["Walk the end-to-end section", "two fresh reviewers with the ws-review skill",
                 "`ws review --whole -w <id>`, one per axis", "Each finding the user accepts",
                 "`ws decide`", "`ws add --because <Dnnn>`", "Run them with ws-run",
                 "review again on the new range", "`ws retro -w <id>` with the ws-retro skill",
                 "Deferred tasks", "`ws close -w <id>`"]
        self.assertEqual(sorted(order, key=closing.index), order)

    def test_skills_name_no_agents_tools(self) -> None:
        for name in protocol.skill_names():
            self.assertIsNone(re.search(
                r"AskUserQuestion|EnterPlanMode|ExitPlanMode|ToolSearch|ask_user|write_agent",
                protocol.skill_text(name)), name)

    def test_coordinate_names_both_corrections_a_decision_can_make(self) -> None:
        text = protocol.skill_text("ws-coordinate")
        for command in ('`ws update <task> --acceptance <n> "<text>" --expect "<literal>" '
                        '--because <Dnnn> --commit -w <id>`',
                        '`ws update <task> --summary "<text>" --because <Dnnn> --commit -w <id>`'):
            self.assertIn(command, text)


class ArgumentOrderTests(unittest.TestCase):
    def test_options_may_sit_between_a_subcommand_and_its_ids(self) -> None:
        """The form the skills use. Before Python 3.12 argparse refused it for an action followed
        by a list, so this has to pass on every version CI runs."""
        parser = build_parser()
        for argv, ids in ((["worktree", "create", "-w", "x", "T1", "T2"], ["T1", "T2"]),
                          (["worktree", "remove", "--force", "T1", "-w", "x"], ["T1"]),
                          (["claim", "--commit", "-w", "x", "--by", "y", "T1"], ["T1"]),
                          (["settle", "-w", "x", "T1", "T2"], ["T1", "T2"])):
            self.assertEqual(parser.parse_args(argv).ids, ids, argv)
        self.assertEqual(parser.parse_args(["baseline", "record", "-w", "x", "lint"]).keys, ["lint"])


class AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.measured = audit.measure_flow()

    def row(self, role: str) -> dict:
        return next(r for r in audit.role_rows(self.measured) if r["role"] == role)

    def test_every_role_is_within_budget(self) -> None:
        self.assertEqual([r for r in audit.role_rows(self.measured) if not r["ok"]], [])

    def test_the_plans_targets_are_what_is_enforced(self) -> None:
        self.assertEqual(audit.BUDGETS[audit.ALWAYS_ON], 250)
        self.assertEqual(audit.BUDGETS[audit.WORKER], 2500)
        self.assertEqual(audit.BRIEF_BUDGET, 4500)
        self.assertEqual(audit.BUDGETS[audit.COORDINATOR], 3000)
        self.assertEqual(audit.BUDGETS[audit.PER_TASK], 400)
        self.assertEqual(audit.BUDGETS[audit.PLANNER], 3000)
        self.assertEqual(audit.BUDGETS[audit.SPEC_WRITER], 1500)
        self.assertEqual(audit.SKILLS_BY_ROLE[audit.SPEC_WRITER], ("ws-epic",))
        self.assertEqual(audit.BUDGETS[audit.FEATURE_WRITER], 1500)
        self.assertEqual(audit.SKILLS_BY_ROLE[audit.FEATURE_WRITER], ("ws-feature",))
        self.assertEqual(audit.BUDGETS[audit.WAYFINDER], 3000)
        self.assertEqual(audit.SKILLS_BY_ROLE[audit.WAYFINDER], ("ws-wayfind",))
        self.assertEqual(audit.BUDGETS[audit.RETRO], 1500)
        self.assertEqual(audit.SKILLS_BY_ROLE[audit.RETRO], ("ws-retro",))

    def test_retro_has_its_own_row_on_each_agent(self) -> None:
        roles = {r["role"] for r in audit.role_rows(self.measured)}
        for name in ("claude-code", "copilot-cli"):
            self.assertIn(f"retro on {name}", roles)

    def assert_spec_skill(self, name: str, phrases: tuple[str, ...]) -> str:
        """The phrases are there, it names no protocol section, and its description is short and
        never says workstream. Returns the description."""
        text = protocol.skill_text(name)
        for phrase in phrases:
            self.assertIn(phrase, text, name)
        self.assertEqual(protocol.referenced_sections(text), [], name)
        description = protocol.description(text)
        self.assertLessEqual(audit.tokens(description), 25, name)
        self.assertNotIn("workstream", description.lower(), name)
        return description

    def test_the_epic_skill_writes_epics_only(self) -> None:
        description = self.assert_spec_skill("ws-epic", (
            "summary (with the features it is made of), acceptance criteria",
            "then title", "Ask no requirements and no journeys",
            "propose them from the answers",
            "- Description:", "- Acceptance criteria:", "- Rules:",
            "ws epic new <epic> --title", "### AC1:", "### RULE1:",
            "ws epic status <ref> planned", "ws validate", "Never run ws new",
            "never edit `epics.json` by hand", "Only after the user approves",
            "goes to the ws-feature skill"))
        text = protocol.skill_text("ws-epic")
        for phrase in ("ws epic new <epic>/<feature>", "### R1:", "### J1:", "### TR1:"):
            self.assertNotIn(phrase, text)
        self.assertNotIn("feature", description.lower())

    def test_the_feature_skill_writes_one_feature_in_the_owners_order(self) -> None:
        text = protocol.skill_text("ws-feature")
        self.assert_spec_skill("ws-feature", (
            "Create or fill one feature",
            "in this order: summary, user journeys (at least a happy one), acceptance criteria, "
            "functional requirements, technical requirements, then title and epic",
            "propose them from the answers",
            "scaffold it with `ws epic new <epic> --title", "leave it proposed for the ws-epic skill",
            "ws epic new <epic>/<feature>", "### J1:", "### AC1:", "### R1:", "### TR1:",
            "### RULE1:", "ws epic status <ref> planned", "ws validate", "Never run ws new",
            "never edit `epics.json` by hand", "Only after the user approves"))
        # The approval comes before the status change, and the status change before validate.
        self.assertLess(text.index("Only after the user approves"),
                        text.index("ws epic status <ref> planned"))
        self.assertLess(text.index("ws epic status <ref> planned"), text.index("ws validate"))

    ROUND_LINE = ("Interview in rounds: a round asks every question answerable now (none hangs on "
                  "one still open), numbered and in that order, each with your recommended answer "
                  "worded so yes accepts it, and is acted on only once answered. Look facts up "
                  "with a subagent rather than asking.")

    def test_the_interviewing_skills_ask_in_rounds(self) -> None:
        for name in ("ws-epic", "ws-feature", "ws-plan"):
            text = protocol.skill_text(name)
            self.assertIn(self.ROUND_LINE, text, name)
            self.assertNotIn("one question at a time", text, name)
            # The round follows the owner's order, in the same step.
            step = next(line for line in text.splitlines() if self.ROUND_LINE in line)
            self.assertLess(step.index("in this order:"), step.index(self.ROUND_LINE), name)

    def test_each_adapter_notes_how_its_question_tool_carries_a_round(self) -> None:
        notes = {
            "claude-code": "Ask a round with the question tool in calls of up to 4 questions, "
                           "in frontier order, the recommended answer as the first option.",
            "copilot-cli": "Ask a round with the question tool, which takes one question a call: "
                           "one call per question, in frontier order, the recommended answer as "
                           "the first choice.",
        }
        for name, note in notes.items():
            adapter = adapt.load(name)
            for skill in ("ws-epic", "ws-feature", "ws-plan"):
                text = adapt.skill_text(adapter, skill)
                self.assertIn(note, text, (name, skill))
                self.assertNotIn("one at a time", text, (name, skill))

    def test_each_adapter_notes_how_retro_asks_for_approval(self) -> None:
        for name, phrase in (("claude-code", "calls of up to 4 questions, one per proposal"),
                             ("copilot-cli", "one call per proposal, in rank order")):
            self.assertIn(phrase, adapt.skill_text(adapt.load(name), "ws-retro"), name)

    def test_each_adapter_notes_wayfinds_rounds_and_research_workers(self) -> None:
        notes = {
            "claude-code": ("calls of up to 4 questions",
                            'Start each research worker with the Agent tool: '
                            '`subagent_type: "ws-researcher"`, the agent with the web tools, '
                            'in the background'),
            "copilot-cli": ("which takes one question a call",
                            "Start each research worker with the `task` tool: agent type "
                            "`ws-worker`, `mode: background`"),
        }
        for name, phrases in notes.items():
            text = adapt.skill_text(adapt.load(name), "ws-wayfind")
            for phrase in phrases:
                self.assertIn(phrase, text, name)

    def test_plan_sends_an_epic_spec_to_ws_epic_and_a_feature_spec_to_ws_feature(self) -> None:
        text = protocol.skill_text("ws-plan")
        step = next(line for line in text.splitlines() if line.startswith("6. "))
        self.assertIn("An epic spec to write or fill goes to the ws-epic skill, "
                      "a feature spec to ws-feature.", step)
        self.assertNotIn("A spec to write or fill goes to the ws-epic skill.", step)
        self.assertIn("ws epic new <epic>/<feature>", step)
        self.assertEqual(protocol.description(text),
                         "Plan large work as a workstream of verifiable tasks "
                         "(traps, design, baseline). Never implements it.")

    def test_run_sends_a_decide_map_to_ws_wayfind_and_stops(self) -> None:
        text = protocol.skill_text("ws-run")
        once = next(line for line in text.splitlines() if line.startswith("**Once, first:**"))
        self.assertIn("A decide-tier workstream is a map, worked with ws-wayfind: say so and stop "
                      "before claiming anything.", once)
        # It is said before the loop claims anything.
        self.assertLess(text.index("ws-wayfind"), text.index("ws claim"))

    def test_plan_sends_an_unclear_destination_to_ws_wayfind(self) -> None:
        text = protocol.skill_text("ws-plan")
        step = next(line for line in text.splitlines() if line.startswith("2. "))
        self.assertIn("Work whose destination isn't clear yet goes to ws-wayfind", step)
        self.assertEqual(protocol.description(text),
                         "Plan large work as a workstream of verifiable tasks "
                         "(traps, design, baseline). Never implements it.")

    def test_a_section_a_skill_names_counts_toward_its_role(self) -> None:
        text = audit.role_text(("ws-plan",))
        self.assertIn(protocol.section("task-schema"), text)
        self.assertIn(protocol.section("plan-shape"), text)

    def test_a_section_two_skills_name_counts_once(self) -> None:
        text = audit.role_text(audit.SKILLS_BY_ROLE[audit.COORDINATOR])
        self.assertEqual(text.count(protocol.section("stop")), 1)

    def test_each_agent_is_measured_with_what_it_really_loads(self) -> None:
        for agent in ("claude-code", "copilot-cli"):
            on_agent = self.row(f"{audit.COORDINATOR} on {agent}")
            self.assertGreater(on_agent["tokens"], self.row(audit.COORDINATOR)["tokens"], agent)
            self.assertGreater(self.row(f"{audit.ALWAYS_ON} on {agent}")["tokens"],
                               self.row(audit.ALWAYS_ON)["tokens"], agent)
            self.assertTrue(self.row(f"{audit.ALWAYS_ON} on {agent}")["ok"], agent)

    def test_growth_past_a_limit_is_caught(self) -> None:
        with mock.patch.dict(audit.BUDGETS, {audit.PLANNER: 10}):
            self.assertFalse(self.row(audit.PLANNER)["ok"])

    def test_a_failing_sample_says_why(self) -> None:
        with mock.patch.object(audit._Flow, "set_up", lambda flow: flow.ws("no-such-command")), \
                self.assertRaisesRegex(WsError, "invalid choice"):
            audit.measure_flow()

    def test_the_measured_worker_load_is_the_real_brief(self) -> None:
        self.assertIn("Run `ws brief S-01 -w sample`", self.measured[audit.WORKER])
        self.assertIn("## Acceptance", self.measured[audit.WORKER])

    def test_the_per_task_load_includes_what_the_coordinator_sees(self) -> None:
        text = self.measured[audit.PER_TASK]
        self.assertIn("S-03: done, merged as", text)
        self.assertIn("claimed S-01, S-02, S-03", text)
        self.assertIn("Proposed: P1", text)


class AuditCommandTests(WsTestCase):
    def test_prints_each_role_and_exits_zero(self) -> None:
        out = self.ok("audit", "context")
        for role in audit.BUDGETS:
            self.assertIn(role, out)

    def test_a_task_whose_brief_is_too_big_fails(self) -> None:
        self.new_ws()
        self.seed_ok([task("T1", 10, summary="word " * 4000)])
        code, out, err = self.ws("audit", "context")
        self.assertEqual(code, 1, out + err)
        self.assertIn("brief T1", out)
        self.assertIn("OVER", out)
        self.assertIn("over budget: brief T1", err)

    def test_cited_plan_sections_do_not_count(self) -> None:
        self.new_ws()
        (self.ws_dir / "alpha" / "PLAN.md").write_text(
            "## 2\n\n### T1: trap\n" + "word " * 3000 + "\n")
        self.seed_ok([task("A-1", 10, findings=["T1"])])
        self.ok("audit", "context")

    def test_finished_tasks_are_left_out(self) -> None:
        self.new_ws()
        head = self.git("rev-parse", "HEAD").strip()
        self.write_queue([task("T1", 10, status="done", commit=head, summary="word " * 3000)])
        self.ok("audit", "context")

    def test_protocol_command(self) -> None:
        self.assertIn("task-schema", self.ok("protocol"))
        self.assertIn("Do this task only", self.ok("protocol", "worker"))
        self.assertIn("no protocol section", self.fails("protocol", "nope"))


class NewGateTests(WsTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.new_ws()
        self.set_commands(test="true")
        self.commit_all("config")

    def arrange(self, *tasks_: dict) -> None:
        self.place(list(tasks_))  # some start blocked or in progress, which ws seed refuses
        self.commit_all("seeded")

    def test_a_batch_is_one_phase(self) -> None:
        self.arrange(task("T1", 10), task("T2", 20, phase=2))
        out = self.fails("claim", "--commit", "T1", "T2")
        self.assertIn("a batch is one phase", out)
        self.assertEqual(self.by_id("T1")["status"], "todo")

    def test_a_batch_shares_no_files(self) -> None:
        self.arrange(task("T1", 10, files=["a.py"]), task("T2", 20, files=["a.py"]))
        self.assertIn("T1 and T2 both name a.py", self.fails("claim", "--commit", "T1", "T2"))

    def test_a_claim_refuses_files_shared_with_unfinished_work(self) -> None:
        self.arrange(task("T1", 10, status="blocked", files=["a.py"]),
                     task("T2", 20, status="in-progress", files=["b.py"]),
                     task("T3", 30, phase=2, files=["a.py"]),
                     task("T4", 40, phase=2, files=["b.py"]),
                     task("T5", 50, phase=2))
        self.assertIn("T3 shares a.py with T1, which is blocked",
                      self.fails("claim", "--commit", "T3"))
        self.assertIn("T4 shares b.py with T2, which is in-progress",
                      self.fails("claim", "--commit", "T4"))
        self.assertEqual(self.by_id("T3")["status"], "todo")
        self.ok("claim", "--commit", "T5")

    def test_a_foreground_task_is_claimed_alone(self) -> None:
        self.arrange(task("T1", 10, mode="foreground"), task("T2", 20))
        self.assertIn("foreground tasks run alone", self.fails("claim", "--commit", "T1", "T2"))
        self.ok("claim", "--commit", "T1")

    def test_a_foreground_task_gets_a_worktree(self) -> None:
        self.arrange(task("T1", 10, mode="foreground"),
                     task("T2", 20, requires=["browser"]))
        for task_id in ("T1", "T2"):
            with self.subTest(task_id):
                self.ok("claim", "--commit", task_id)
                self.assertIn(f"{task_id}: {self.root}", self.ok("worktree", "create", task_id))
                self.assertIn(f"task/{task_id.lower()}", self.ok("worktree", "list"))
                self.assertEqual(gitutil.current_branch(self.root), "main")

    def test_the_schema_does_not_say_foreground_means_no_worktree(self) -> None:
        row = next(line for line in protocol.section("task-schema").splitlines()
                   if line.startswith("| `mode` |"))
        self.assertIn("a session to itself", row)
        self.assertNotIn("a worktree can't", row)

    def test_ws_run_does_not_send_a_foreground_task_back_to_the_integration_branch(self) -> None:
        skill = protocol.skill_text("ws-run")
        self.assertIn("**Foreground tasks**", skill)
        self.assertNotIn("return to the integration branch", skill)

    def test_ws_run_makes_a_to_apply_line_the_coordinators_to_apply(self) -> None:
        skill = protocol.skill_text("ws-run")
        self.assertIn("A `to apply:` line", skill)
        self.assertIn("apply it and commit before the next round", skill)
        self.assertIn("do nothing else but apply that text", skill)

    def test_the_only_exception_to_dont_merge_is_a_foreground_briefs_landing_step(self) -> None:
        rule = next(line for line in protocol.section("worker").splitlines()
                    if "Don't merge" in line)
        self.assertIn("don't switch to the integration branch", rule)
        self.assertIn("one exception is the landing step a foreground brief gives", rule)

    def test_a_paused_workstream_can_not_be_claimed(self) -> None:
        self.arrange(task("T1", 10))
        self.ok("set-status", "paused")
        self.assertIn("is paused", self.fails("claim", "T1"))
        self.assertIn("is paused", self.fails("claim", "--commit", "T1"))
        self.ok("set-status", "active")
        self.ok("claim", "T1")

    def test_a_workstream_waits_for_what_it_depends_on(self) -> None:
        self.ok("new", "later", "--title", "L", "--summary", "s", "--depends-on", "alpha",
                "--base", "abc1234")
        self.seed_ok([task("L1", 10)], "later")
        self.assertIn("depends on alpha", self.fails("claim", "-w", "later", "L1"))

    def test_a_deferred_task_shipped_nothing(self) -> None:
        from workstream import registry
        rows = [{"status": "deferred", "releaseImpact": "major", "id": "A"},
                {"status": "done", "releaseImpact": "patch", "id": "B"}]
        self.assertEqual(registry.release_bump(rows), ("patch", []))

    def test_existing_commits_knows_a_commit_from_anything_else(self) -> None:
        (self.root / "a.txt").write_text("a\n")
        commit = self.commit_all("a")
        blob = self.git("rev-parse", "HEAD:a.txt").strip()
        found = gitutil.existing_commits(self.root, [commit[:7], commit, "f" * 40, blob, commit])
        self.assertEqual(found, {commit[:7], commit})
        self.assertEqual(gitutil.existing_commits(self.root, []), set())

    def test_validate_warns_about_a_rewritten_commit(self) -> None:
        self.write_queue([task("T1", 10, status="done", commit="f" * 40)])
        self.assertIn("isn't in this repository", self.ok("validate"))

    def test_validate_warns_about_an_older_protocol(self) -> None:
        path = self.write_queue([task("T1", 10, status="todo")])
        data = self.queue()
        data["protocolVersion"] = "0"
        tasks.save(path, data)
        self.assertIn("planned against protocol 0", self.ok("validate"))

    def test_the_brief_shows_the_scope_rule(self) -> None:
        plan = self.root.parent / "plan.md"
        plan.write_text('# Plan\n\n### R1: no new endpoints\n\n```json ws-tasks\n{"scope": {"rule": '
                        '"No new endpoints.", "outOfScope": ["the admin UI"]}, "tasks": [{"id": "T1", '
                        '"phase": 1, "priority": 10, "title": "t", "findings": ["R1"]}]}\n```\n')
        (self.ws_dir / "alpha" / "PLAN.md").write_text("{{EMPTY}}")
        self.ok("seed", "--from-plan", str(plan), "--approved-by", "Ann")
        self.assertEqual(self.queue()["scope"]["rule"], "No new endpoints.")
        brief = self.ok("brief", "T1")
        self.assertIn("**Scope rule:** No new endpoints.", brief)
        self.assertIn("**Out of scope:** the admin UI", brief)

    def test_a_plan_with_a_bad_scope_is_refused(self) -> None:
        plan = self.root.parent / "plan.md"
        plan.write_text('```json ws-tasks\n{"scope": {"nope": 1}, "tasks": [{"id": "T1"}]}\n```\n')
        (self.ws_dir / "alpha" / "PLAN.md").write_text("{{EMPTY}}")
        self.assertIn("scope may only hold", self.fails("seed", "--from-plan", str(plan), "--approved-by", "Ann"))

    def test_an_open_decision_stays_open_in_the_log(self) -> None:
        from workstream.decisions import render_entry
        self.assertIn("**Closed.**", render_entry(1, "d", "T", "x", "Why."))
        entry = render_entry(1, "d", "T", "x", "Someone must pick. **Open.**")
        self.assertNotIn("**Closed.**", entry)

    def test_evidence_must_name_what_it_rejected(self) -> None:
        from workstream import evidence
        t = {"id": "T", "acceptance": []}
        missing = evidence_text("T", 0, proposals="### P1: a call\nBecause.")
        self.assertIn("doesn't say what was rejected", evidence.problems(missing, t)[0])
        self.assertEqual(evidence.problems(
            evidence_text("T", 0, proposals="### P1: a\nBecause. Rejected: b."), t), [])
        self.assertEqual(evidence.problems(
            evidence_text("T", 0, proposals="### P1: a\nWho decides? **Open.**"), t), [])


if __name__ == "__main__":
    unittest.main()
