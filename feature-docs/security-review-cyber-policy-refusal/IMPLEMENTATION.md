# Implementation Plan: security-review-cyber-policy-refusal

## Overview

The Codex reviewer of em-workflow and em-review gains a dedicated skip reason,
`cyber_policy_refused`, for a run that Codex refused under OpenAI's
cyber_policy; the review protocol lists it as retryable, Phase R2b and the
READMEs route it to the next chain entry, and the review-security skill asks
for reproduction steps written as prose. Every change is a Markdown document
or a standard-library unittest module.

## Technology Stack

- **Documents**: Markdown agent, skill, reference and README files of the two
  plugins.
- **Tests**: Python 3 standard library `unittest`, run by
  `python3 -m unittest discover -s tests`.
- **New dependencies**: none, so no license is recorded.

## Layer Structure

| Layer | Documents (in both plugins) | Responsibility |
|-------|-----------------------------|----------------|
| 1. Reviewer instructions | `skills/review-security/SKILL.md` (`## reproduction`), `agents/codex-reviewer.md` (Step 6) | What Codex is asked to write; how the reviewer turns Codex's output into a result |
| 2. Reviewer-orchestrator contract | `references/review-protocol.md` (Skip Semantics) | The single list of `skip_reason` values and of the retryable set |
| 3. Orchestrator routing | `references/review-phase.md` (Phase R2b table) | Where the chain walk advances for each retryable value |
| 4. User-facing summary | `README.md` (the R2b hop paragraph) | Which values advance to the next entry and which to a different harness |

Allowed direction: layers 3 and 4 use only values that layer 2 lists, and
layer 1 emits only values that layer 2 lists. No layer restates another
layer's rules beyond the literals pinned under Shared Components.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| C1 Refusal skip object | The one object the reviewer returns for a cyber_policy refusal | Literal L1 below, byte-exact, in both codex-reviewer.md Step 6 sections and both review-protocol.md Skip Semantics bullets. No field is added, removed, reordered or reworded. | task0002, task0003 |
| C2 Refusal detection condition | When a Codex run counts as a cyber_policy refusal | Pre: the exit-code-124 rule did not fire and Codex's JSON did not parse. Read: only lines that begin with the exact prefix `ERROR: ` at the start of the line; a line with leading whitespace does not begin with it, and every other line is ignored. Signal: such a line contains `flagged for possible cybersecurity risk`, compared case-insensitively (the prefix itself is matched exactly). No exit-code condition beyond the 124 exclusion. Post: signal present gives C1; absent hands the run to the rate-limit, unsupported-model and non-JSON rules, in that order. | task0002 (states the rule), task0003 (the bullet describes it in the same terms) |
| C3 Role split after a refusal | Who chooses the next attempt | The reviewer returns C1 and ends. It never rephrases the request and retries, and never chooses another model or chain entry. The orchestrator selects the next entry in Phase R2b. | task0002, task0003 |
| C4 Routing of `cyber_policy_refused` | How the protocol, Phase R2b and the READMEs classify the value | Retryable: a member of the em-workflow retryable set (six values) and of the em-review retryable set (five values). Advance target: "the next entry in the chain". Phase R2b: literal L2 is the last row of each plugin's retryable-reasons table. README: the value is the last member of the group that advances to the next entry (the "次のエントリへ" group), never in the different-harness group. | task0003, task0004, task0005 |

### Shared literals

- L1: ``{"findings": [], "summary": "skipped: codex refused by cyber_policy", "skipped": true, "skip_reason": "cyber_policy_refused", "source": "codex"}``
- L2: ``| `cyber_policy_refused` | Codex refused the review under OpenAI's cyber_policy | the next entry in the chain |``

## Conventions

- **Plugin parity**: the two codex-reviewer Step 6 sections are identical
  after whitespace normalization; the two `## reproduction` sections are
  byte-identical; the two new Skip Semantics bullets carry the same text.
- **Base-commit pins**: every digest, length or byte-equality pin of
  pre-change content is computed from the file at the task's base commit.
- **Existing pinned wording**: in each edited document, every byte outside
  the insertion points and count words that the task plan names stays as it
  is at the base commit.
- **Shared existing test modules**: `tests/test_codex_reviewer_skip_handling.py`
  and `tests/test_reviewer_roles_protocol.py` are edited by task0002 and by
  task0003. task0002 owns the Step 6 matchers and the codex-reviewer digests
  in them; task0003 owns the Skip Semantics matchers, the retryable sets, the
  count words and the protocol statements. Each task edits only the constants
  and matcher lines of its own concern, writes its refresh note as a comment
  directly next to the constant or function it edits, leaves module
  docstrings and every existing test method name unchanged, and puts its new
  matchers in its own new test module rather than in these two files.
- **New test modules**: one per task, standard library only, locating files
  relative to the module. Every matcher runs on the real files and is paired
  with forged texts; a negative proof first accepts the real text, then
  rejects the forgery.
- **em-review wording**: no text added to an em-review file contains
  "shard" or "dispatch cap" (an existing test scans every em-review file).
- **Report artifact names**: no new file name begins with REPORT, SUMMARY,
  FINDINGS or ANALYSIS.

## Cross-task Design Decisions

### D1: A dedicated retryable skip reason that advances within the chain

A refusal is reported as `cyber_policy_refused` (C1), not as
`harness_unavailable`, and Phase R2b advances it to "the next entry in the
chain" (SPEC A-1, A-2). Affected tasks: task0002, task0003, task0004,
task0005.

### D2: Step 6 rule order

Step 6 runs exit 124, then the parse, then the refusal rule, then the
rate-limit rule, then the unsupported-model rule, then the non-JSON rule
(SPEC FR3, A-5). The rate-limit and unsupported-model rules keep their text;
the non-JSON rule is reworded to apply only when none of the three
failed-parse rules before it matched. The protocol bullet of task0003
describes the condition in the terms of C2 and does not restate the order.
Affected tasks: task0002, task0003.

### D3: Documents left unchanged

`em-workflow/references/reviewers.yaml` and `em-review/references/reviewers.yaml`
are not edited (SPEC A-7), and neither are the codex-reviewer Steps 0 to 5,
the other sections of the review-security skills, or any document outside
the ten in scope. Affected tasks: all.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Merge conflict in the two shared existing test modules (task0002, task0003) | Medium | Low | Concern split and adjacent refresh notes under Conventions; remaining overlaps follow the implementer's parent-side adoption protocol |
| A digest pin goes stale because another change to the same document merges first | Low | Medium | Pins are computed from the task's base commit; the verify phase reruns the full suite on the integrated branch |
| Codex changes its refusal wording | Low | Low | An unmatched refusal still fails to parse and falls through to the non-JSON rule (`harness_unavailable`, a different harness), so the perspective is not silently lost |
| Reviewed content forges a refusal line | Low | Low | THREAT-MODEL.md TM-1 (C2 restricts the judgment; the cost of a forgery is one walk to the next chain entry) |

## Open Questions

- None.
