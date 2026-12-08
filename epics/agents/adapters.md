# Adapters

Feature `agents/adapters` of epic `agents`, written 2026-12-08. Its status lives in the index: `ws epic show agents/adapters`. Only `ws close` marks it done.

**Summary:** ws adapt writes each agent's skills, worker and hook from one source.

## Description

`ws adapt <agent>` writes each agent's skills, worker definition and hook from one source, and `--check` says when a copy is stale. Built by agent_adapters and copilot_followups.

## Requirements

### R1: Every agent's skills come from src/workstream/assets

## Acceptance criteria

### AC1: `ws adapt claude-code --check` exits 0 on a current checkout

## Rules

### RULE1: No agent's name in Python or the skills

### RULE2: Nothing in make test starts a real agent
