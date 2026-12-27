# Implementation Plan: mockup-screen-visual-check

## Overview
The planner writes the comparison of mockups and screens as an automated item, and the verify phase carries it out with one read-only subagent. A comparison stays with a person only when an image cannot be produced.

## Technology Stack
- **Language / Framework / Key libraries**: Markdown documents, Python standard library (unittest). No new dependency.

## Shared Components
| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| Comparison item | Names one comparison in VERIFICATION.md | One row of the scenario table with a TS-n ID and the test type `Visual comparison`, and one entry with the same ID in the section `## Mockup Comparison`. The entry holds four things: the mockup file; each screen image path with the state it shows; the component and command field that write the images; the allowed differences, each with its source, or the word none | task0001 (owner of the format), task0002 (reader) |
| Screen image path | Place of a screen image | Relative to the root of the integration worktree, inside it, and ignored by git. The approved command writes the image on every run | task0001 (owner of the rule), task0002 (reader) |
| Human check line | Names one comparison left to a person | One checklist line in the section `## Manual Testing (E2E Not Possible)` with the mockup file and the reason. A line that the verify phase adds also starts with the TS-n ID of the item | task0001 (owner of the format), task0002 (writer and reader) |

## Conventions
- `em-workflow/skills/plan-writing/SKILL.md` owns the format of the three components. The planner agent and the develop skill cite it and do not restate the format.
- Each file keeps its present language: the develop skill and the README are in Japanese, the other documents in English.
- Document tests slice by heading, compare normalized white space, and pair each check with a copy of the text on which it fails.

## Cross-task Design Decisions
### The verify phase only reads the images that the approved commands wrote
There is no capture script and no new command. Approval and the choice of the emulator stay where they are. Affected tasks: task0001, task0002.

### The human checks are stored in VERIFICATION.md only
The record script and the schema of workflow.yaml do not change. Affected tasks: task0001, task0002.

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Existing tests pin the text or the hash of the edited parts | High | Low | task0001 lists the four tests that fail when these parts change |

## Open Questions
None.
