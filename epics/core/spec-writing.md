# Spec writing

Feature `core/spec-writing` of epic `core`, written 2026-12-10. Its status lives in the index: `ws epic show core/spec-writing`. Only `ws close` marks it done.

**Summary:** A skill interviews the user and writes epic and feature specs, filled and stored planned once approved.

## Description

The ws-epic skill interviews the user, one question at a time, and writes epic and feature specs. It creates them with `ws epic new`, or fills an existing proposed scaffold, writes all four sections, and on the user's approval stores each spec planned, runs `ws validate` and commits `<epic>: spec`. Planning a workstream stays ws-plan's job. Built by epic_skill (0027).

## Requirements

### R1: Asked for a new epic, an agent picks ws-epic by its description and leaves filled specs

### R2: Asked to write an existing proposed spec, it fills the scaffold the same way

### R3: Specs are stored planned only on approval, then validated and committed, and no workstream is created

### R4: The always-on budget is 175 and every role fits on both agents

## Acceptance criteria

### AC1: `make eval AGENT=claude-code SCENARIOS=epic,epic-fill,plan,plan-epic` passes

### AC2: `ws audit context` shows a spec writer row ok and always-on within 175 on both agents

## Rules

### RULE1: The skill never runs `ws new` and never edits `epics/epics.json` by hand

### RULE2: A spec is stored planned only after the user approves its text
