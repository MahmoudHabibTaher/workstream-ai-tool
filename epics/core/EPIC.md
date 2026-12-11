# The ws CLI

Epic `core`, written 2026-12-08. Its status lives in the index beside it: `ws epic show core`.

**Summary:** Planning, claiming, landing and closing workstreams from one CLI.

## Description

The ws CLI runs large work as workstreams: a plan with cited requirements and recorded approval becomes tasks, a coordinator claims them into worktrees for clean workers, settle's gates land each one, and close records which features were built. Epics and features are the specs above workstreams. Everything lives in the repo, and tracking files are written only by ws commands. For the person running the work and the agents doing it.

## Requirements

### R1: ws init adopts a repo with only commands it saw work (setup)

### R2: A plan becomes a workstream only with every requirement cited by a task and approval recorded (planning)

### R3: Only settle's gates mark a task done (landing)

### R4: Epics and features are specs that workstreams link to, and ws close records what was built (specs)

### R5: A skill writes epic and feature specs, stored planned on the user's approval (spec-writing)

## Acceptance criteria

### AC1: On a fresh repo, `ws init` then `ws doctor` exits 0

### AC2: `ws seed --from-plan` refuses a plan with an uncited requirement

### AC3: `ws update <task> --status done` is refused naming settle

### AC4: `ws close` refuses while a linked feature is unnamed

### AC5: `ws validate` passes on this repo with no placeholder in a planned or done spec

## Rules

### RULE1: Tracking files are written only by ws commands, never by hand or on a task branch

### RULE2: Nothing names a stack or an agent in Python

### RULE3: Checks are mechanical; nothing judges prose
