# Implementation Plan: multi-component-launch-prompt

## Overview

The launch prompt script accepts one or more project components, and the
implementer documents and the workflow.yaml schema describe the same data
lines. The script and the documents are changed by two tasks that meet only at
the contract SC-1 below.

## Technology Stack

- **Python 3**: the script and the tests, as today.
- **PyYAML**: already used by the script to read workflow.yaml. No use is added.
- **Python standard library**: the only thing the tests import (NFR5).
- No dependency is added, so there is no license to record.

## Layer Structure

| Layer | Files | Responsibility |
|-------|-------|----------------|
| Producer | `em-workflow/scripts/build-launch-prompt.py` | Reads workflow.yaml, checks the components and prints the data lines |
| Transport | the three queue hooks | Read the identity lines of the prompt; not changed (NFR2) |
| Consumer | `em-workflow/agents/implementer.md`, `em-workflow/skills/worktree-task-workflow/SKILL.md` | Tell the implementer how to read and run the decoded values |
| Schema | `em-workflow/references/workflow-schema.md` | Tells the author of workflow.yaml what `project.components` may hold and where the commands go |

The producer and the consumer depend on SC-1 only. Neither reads the other's
file at run time or in a test.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| SC-1: command data lines | Carry every component's build, test and format command to the implementer of every task | See "SC-1 contract" below | task0001 (producer), task0002 (consumer documents and schema) |

No file is listed by both tasks.

### SC-1 contract

Precondition: `project.components` is a mapping with one or more entries, each
entry is a mapping, and each of `build_command`, `test_command` and
`format_command` that is present is a string.

Postcondition:

1. There are exactly three command lines, in this order:
   `project_commands.build`, `project_commands.test`,
   `project_commands.format`. They stay in the `Untrusted data` section, at the
   place they have today.
2. Each line is the field name, a colon, a space and one JSON literal. The line
   is ASCII only and is one line whatever the names and commands hold.
3. One component: the literal is a JSON string, the command itself.
4. Two or more components: the literal is a JSON object. A key is a component
   name and a value is that component's command string. Every component has a
   key in all three objects, in the order workflow.yaml lists them.
5. A missing command key gives the empty string, in both shapes.
6. A decoded command is the same string as the workflow.yaml value. Commands
   are never joined.
7. The lines hold every component whatever the task is. No task field names a
   component.

When the precondition does not hold, the script rejects the task and prints no
prompt line.

## Conventions

- **Names used in every text**: "component name" for the key of the object,
  "command" for one decoded string, "command kind" for build, test or format.
- **One value, one command**: every text treats one decoded string as one
  approved command.
- **Empty string**: always "there is no such command", for the component in the
  object shape and for the project in the string shape.
- **Test-first**: each task writes its tests before the change and records that
  they failed.
- **Paths in written files**: repository-relative. No Notion URL and no
  absolute path under a home directory.

## Cross-task Design Decisions

### D1: The producer and the consumer documents are separate tasks

- Decision: task0001 owns the script and its behaviour tests. task0002 owns the
  three documents and their document tests.
- Rationale: the two sets of files do not overlap, and each task passes the
  whole test suite alone, in either merge order.
- Affected tasks: task0001, task0002.

### D2: Each task tests only the files it owns

- Decision: the check of the script's opening description (part of TS-9) is in
  task0001. The check of the schema, `implementer.md` and `SKILL.md` (the rest
  of TS-9) is in task0002.
- Rationale: a test in one task that reads the other task's file fails until
  the other task is merged.
- Affected tasks: task0001, task0002.

### D3: "a component-count rejection" stays in implement-phase.md

- Decision: no task edits `em-workflow/references/implement-phase.md`. After
  this feature the phrase covers the rejection of zero components (FR9).
- Affected tasks: task0001, task0002.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A sentence added to `implementer.md` or `SKILL.md` matches a condition that an existing test allows exactly once | High | Medium | task0002 lists the conditions as wording constraints, and lists the pinning tests in its files |
| The two tasks describe different data line shapes | Low | High | Both follow SC-1; TS-9 checks each side |
| The one-component output changes | Low | High | `TestPromptShape` and `TestPromptEscaping` keep their expected values (TS-3) |

## Open Questions

None.
