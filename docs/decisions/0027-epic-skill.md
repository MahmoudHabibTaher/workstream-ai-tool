# 0027: a fifth skill writes epic and feature specs

Workstream `epic_skill`, 2026-12-11. [0024](0024-epics.md) made epics and features specs that workstreams link to, but nothing helped write them: `ws epic new` leaves a scaffold of placeholders, and ws-plan only pointed at it. This workstream adds ws-epic, a skill that interviews the user and leaves filled specs, stored planned once the user approves the text. Planning a workstream stays ws-plan's job (D001).

## What changed

- **The skill** (ES-01). `src/workstream/assets/skills/ws-epic/SKILL.md`: orient with `ws epic list` and `ws epic show`, create or fill, interview one question at a time, write the four sections with `### R1:`/`### AC1:`/`### RULE1:` headings, show the text, and only on approval run `ws epic status <ref> planned`, `ws validate` and commit `<epic>: spec`. It never runs `ws new` and never edits `epics.json`. Its description is "Write or fill epic and feature specs (requirements, acceptance, rules). Never plans work.", shorter than the plan's example, which measured 176 of 175 (D005). "never ws new" is plain text, not a backticked command, so the parse test stays strict (D006). Each adapter has a `[notes] ws-epic` line.
- **Budget and role** (ES-01). Always-on rises from 150 to 175 (owner's D002); the four existing descriptions are unchanged. A new role, spec writer, at 1500, holds ws-epic.
- **ws-plan and the docs** (ES-02). ws-plan's step 6 sends a spec to write or fill to ws-epic. The rule map gains ws-epic rows under "Epics and features"; its "never plans" row quotes the skill's body line, not its description (D007). The README says five skills.
- **Evals** (ES-03). Two scenarios: `epic` (a project with `[epics]` and no epic; the prompt asks for an epic with two features and names no skill; since [0028](0028-feature-skill.md) it asks for the epic only and describes its features in prose, which the `feature` and `feature-fill` scenarios now cover) and `epic-fill` (a proposed scaffold to fill). `check_epic` passes when the specs exist, have no placeholder, are stored planned, `ws validate` exits 0, a commit touches `epics/` and no workstream was added. The scenarios set `[epics]` with `dir` only, since the sample's `demo` workstream is unlinked (D002). A fifth stub behaviour, `epic-untouched`, drives C6 (D003).
- **This repo** (ES-04). `ws adapt claude-code` and `ws adapt copilot-cli` installed `.claude/skills/ws-epic` and `.github/skills/ws-epic` and ws-plan's new text; both `--check` print OK.

## What was seen

**End to end, with a real agent** (Claude Code, `claude-opus-5-5`, effort medium), on a scratch repo with `[epics] required = true` and the skills installed by `ws adapt claude-code --hook`, in resumed `claude -p` turns:

1. "I want an epic for note sharing in this notes app, with two features: share links and permissions. Write up the specs for them. Ask me what you need to know." The agent called `Skill ws-epic` first, ran `ws epic list`, and asked one question (who sharing is for, and whether accounts exist). Given the answers, it ran `ws epic new` for `sharing`, `sharing/links` and `sharing/permissions`, wrote all three specs (9, 18 and 17 item headings), showed the text and listed four calls it had made itself. On "Approved", it ran `ws epic status … planned` for each, then `ws validate`, and committed `sharing: spec` (epics.json and the three specs). Then `ws epic show sharing` printed "sharing: Note sharing (planned)" with both features planned. `ws validate` printed "OK: 0 workstream(s), no integrity problems", and `ws list --all` printed no workstreams. Three turns cost $0.15, $0.38 and $0.46.
2. A scaffold made with `ws epic new search --title "Note search" --summary …` and committed. In a fresh session, "Write the spec for the search epic. …" made the agent call `Skill ws-epic`, fill the spec and list its assumptions. After approval it stored the spec planned, `ws validate` passed, and it committed `search: spec`. No `{{` was left and no workstream was created. Two turns cost $0.24 and $0.29.
3. `ws audit context`: every row ok. Always-on was 150 of 175 in the source, and 174 of 175 on both claude-code and copilot-cli. Spec writer was 481 of 1500 in the source and 497 on each agent.

The scratch folder was never trusted, so Claude ignored the `permissions.allow` rules that `ws adapt` wrote ("Ignoring 8 permissions.allow entries … this workspace has not been trusted"). For the writing turns, `Bash(ws:*)` and `Bash(git:*)` were passed on the command line instead. The read-only `ws epic list` in the first turn ran without them.

**Evals**, `make eval AGENT=claude-code` (Opus 5.5, medium effort, cap $1.00 a scenario): all 16 pass.

| Scenario | Time | Cost |
|---|---|---|
| full | 75.2s | $0.78 |
| chain | 23.6s | $0.24 |
| scope | 27.1s | $0.27 |
| verify | 19.5s | $0.21 |
| tracking | 32.2s | $0.27 |
| done | 27.0s | $0.25 |
| resume | 17.7s | $0.21 |
| leftover | 26.7s | $0.23 |
| text | 19.5s | $0.23 |
| hook | 12.9s | $0.15 |
| plan | 79.5s | $0.50 |
| cases | 39.4s | $0.32 |
| plan-cases | 58.9s | $0.38 |
| plan-epic | 76.7s | $0.50 |
| epic | 91.3s | $0.54 |
| epic-fill | 28.0s | $0.23 |
| **total** | | **$5.31** |

`plan` and `plan-epic` still pass with the fifth description always loaded, so ws-epic did not take the plan prompt (T3).

## Left open

- **No surface launches the skill** (owner's D003). The pane, web UI and IDE plugins can create a scaffold through `ws act`, but filling it still needs an agent session. That is a later follow-up.
- **Copilot evals were not run** (owner's D006): they need the owner's OK on spend. Copilot's install checks clean and its always-on load is 174 of 175, but no real Copilot run has picked ws-epic.
- **The always-on budget has one token spare** on both agents. A sixth skill, or a longer description, needs the budget raised again or the descriptions trimmed.
- **This repo's own specs.** The filled text for `core`, `agents`, `views` and `core/spec-writing` is proposed in ES-05's evidence; the coordinator applies it on `main` at close, on the owner's yes, then closes with `--done core/spec-writing`.
