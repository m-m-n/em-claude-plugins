# Verification Document: multi-component-launch-prompt

## Overview

**Feature**: multi-component-launch-prompt / **SPEC.md**: `feature-docs/multi-component-launch-prompt/SPEC.md` / **IMPLEMENTATION.md**: `feature-docs/multi-component-launch-prompt/IMPLEMENTATION.md`

This document covers the integrated run after both tasks are merged. The
criteria of each task are in its task plan.

## Build Verification

- Command: none (the project has no build command)

## Test Verification

- Command: `python3 test/run-tests.py`
- Expected: no new failure compared with base_commit
- Coverage target: none is measured in this project

### Test Scenarios from SPEC.md

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Run the script on a workflow.yaml with the components go and android, both with a build and a test command | Exit code 0; the three command lines are one-line JSON objects keyed by component name with the original strings; the script of base_commit exits 1 and the test fails on it | Unit |
| TS-2 | One of two components has no `build_command` and no `format_command` | Exit code 0; its key stays in the build and the format object with an empty string | Unit |
| TS-3 | Run `TestPromptShape` and `TestPromptEscaping` with their expected values unchanged | All pass; every line of the one-component output is as before | Unit |
| TS-4 | The components are absent, an empty mapping, or not a mapping | Exit code 1; one rejection JSON only; the fixed reason contains `project.components` and does not require exactly one component | Unit |
| TS-5 | One of two components is not a mapping, or one command is not a string; the component names hold a marker | Exit code 1; the reason is a fixed text without the marker | Unit |
| TS-6 | The names and commands of two components hold line breaks, forged identity lines and other control characters | Exit code 0; the line count is that of one component; only the genuine identity lines exist; decoding gives the original names and commands | Unit |
| TS-7 | Pass the prompts of TS-1 and TS-6 to the three queue hooks as they are | The journal, the agent index and the failure record use only the genuine `task_id` and `worktree_path` | Integration |
| TS-8 | Read the named sections of `implementer.md` and `SKILL.md` of worktree-task-workflow | Both hold every statement of AC-8; the tests fail on the documents of base_commit | Unit (document) |
| TS-9 | Read the components block of `workflow-schema.md`, the opening description of the script, `implementer.md` and `SKILL.md` | The two value shapes and the scope of every component for every task agree; nothing limits the components to one | Unit (document) |
| TS-10 | Run `tests/test_build_launch_prompt.py` after the three places of FR11 are updated | All pass; the case with a bad plan path and two components is still rejected by the Plan-path check | Unit |
| TS-11 | Run the whole suite and compare with base_commit | No new failure; the existing document tests pass with their expected values unchanged | Regression |

## Code Quality Verification

- Format: none (the project has no format command) / Static analysis: none
- Added and changed test modules import only the Python standard library

## SPEC.md Compliance

### Success Criteria

| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | The script accepts go and android and the decoded values equal the commands of workflow.yaml | TS-1 |
| AC-2 | An automated test confirms AC-1 and fails on the script of base_commit | TS-1 and the red record of task0001 AC-1 |
| AC-3 | A missing command key gives an empty string and the component key stays | TS-2 |
| AC-4 | The one-component output tests pass with their expected values unchanged | TS-3; compare the two classes with base_commit |
| AC-5 | Zero components and malformed inputs give exit code 1 and one rejection JSON with a fixed reason | TS-4, TS-5 |
| AC-6 | The unchanged queue hooks use only the genuine identity | TS-7; the change set holds none of the three hook files |
| AC-7 | Control characters add no line, and the data lines are ASCII and decode to the original values | TS-6 |
| AC-8 | Both implementer documents state the reading, the empty string, one Bash call for each command, every test command run with combined failures, and the handling of a command that the cd prefix form does not cover | TS-8 |
| AC-9 | The schema, the script description and both documents agree, and nothing limits the components to one | TS-9 |
| AC-10 | The three existing test places are updated as FR11 says and pass | TS-10; read the three places in the diff |
| AC-11 | The existing document tests pass unchanged, the suite has no new failure, and the added tests import only the standard library | TS-11 |

### Functional Requirements Coverage

| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1 |
| FR2 | task0001, task0002 | TS-1, TS-9 |
| FR3 | task0001 | TS-1, TS-2, TS-6 |
| FR4 | task0001 | TS-3, TS-11 |
| FR5 | task0001 | TS-4, TS-5 |
| FR6 | task0002 | TS-8 |
| FR7 | task0002 | TS-8 |
| FR8 | task0002 | TS-8 |
| FR9 | task0001, task0002 | TS-9 |
| FR10 | task0001, task0002 | TS-1, TS-7, TS-8, TS-9 |
| FR11 | task0001 | TS-5, TS-10 |
| NFR1 | task0001 | TS-1, TS-6 |
| NFR2 | task0001 | TS-7 |
| NFR3 | task0001 | TS-6, TS-7 |
| NFR4 | task0002 | TS-11 |
| NFR5 | task0001, task0002 | TS-11 |

## Manual Testing (E2E Not Possible)

None. Every scenario above is automated.

## Performance / Security Verification (if applicable)

- TM-1: names and commands cannot add a line or a forged identity line to the prompt — TS-6 checks the line count and the identity lines, and TS-7 checks what the three hooks record
- TM-2: a rejection reason holds no value of workflow.yaml — TS-5 places a marker in the component names and checks that the reason does not hold it, and TS-4 checks the fixed text
- TM-3: a component name is data only — TS-8 checks that both documents say it is never an instruction and never a part of a command
- TM-4: each decoded command is run as it is and never joined — TS-8 checks that both documents say it

## Verification Summary

| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
| Test scenarios | 11 | 11 | 0 | 0 |
| Success criteria | 11 | 11 | 0 | 0 |
| Security items (TM-1 to TM-4) | 4 | 4 | 0 | 0 |
