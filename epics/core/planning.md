# Planning

Feature `core/planning` of epic `core`, written 2026-12-08. Its status lives in the index: `ws epic show core/planning`. Only `ws close` marks it done.

**Summary:** Plans cite requirements, record approval, hold tasks on open questions, and state test cases.

## Description

An approved plan cites its requirements, records who approved it, holds tasks on open questions until answered, and states behaviour cases a worker can't change. Built by plan_quality and acceptance_cases.

## Requirements

### R1: Every task cites the requirements it serves, and every requirement has a task

## Acceptance criteria

### AC1: `ws seed --from-plan` refuses a plan with an uncited requirement

## Rules

### RULE1: Checks on plans are mechanical; nothing judges prose

### RULE2: Cases are judged by exit code alone, and a project without [cases] behaves as before
