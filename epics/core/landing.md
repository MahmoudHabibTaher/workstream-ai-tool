# Landing gates

Feature `core/landing` of epic `core`, written 2026-12-08. Its status lives in the index: `ws epic show core/landing`. Only `ws close` marks it done.

**Summary:** Settle's gates check evidence, verification and scope, and nothing walks round them.

## Description

`ws settle` is the only way a task becomes done: it checks evidence, verification, tracking files and scope, merges, and re-runs checks when other work landed first. Built by gate_gaps and gate_bypasses.

## Requirements

### R1: No command marks a task done without settle's gates

## Acceptance criteria

### AC1: `ws update <task> --status done` is refused naming settle

## Rules

### RULE1: Only ws settle marks a task done
