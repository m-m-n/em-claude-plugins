# Implementation Plan: security-attacker-input-reachability

## Overview
A security or vulnerability finding that needs attacker-supplied input is kept
only when a party that does not already hold the privileges the attack would
gain can supply that input through a path that really exists. The condition is
defined once, in the `## Severity` section of the em-workflow review protocol;
the review-security skill and the review evaluation contract apply it by name,
and the THREAT-MODEL.md template and plan-writing make each TB-n say who
supplies the crossing input.

## Technology Stack
- **Documents**: Markdown documents of the em-workflow plugin (protocol,
  skills, references, templates).
- **Tests**: Python standard-library unittest only, run with
  `python3 -m unittest discover -s tests` (NFR4).
- **New dependencies**: none.

## Layer Structure
| Layer | Document | Role | May refer to |
|-------|----------|------|--------------|
| Definition | `em-workflow/references/review-protocol.md`, `## Severity` | The only definition of the attacker-input condition, the narrowed exemption (a) and the kept exemption (b) | nothing outside the section (NFR2) |
| Application | `em-workflow/skills/review-security/SKILL.md`; `em-workflow/references/review-evaluation-contract.md`, `## Occurrence Condition` | Tell the security reviewer and the round evaluator to apply the condition | the Definition layer, by name only |
| Planning input | `em-workflow/references/templates/threat-model.md`; `em-workflow/skills/plan-writing/SKILL.md`, `## Threat Modeling (STRIDE)` | Make each TB-n name who supplies the crossing input | neither of the above |

The Application layer never restates the Definition layer. The Planning input
layer is read by reviewers as untrusted data and never, on its own, decides
whether a finding is kept.

## Shared Components
| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| C1: term "attacker-input condition" | Names the condition so the Application layer can refer to it without restating it | Post (task0001): the `## Severity` section defines the term in a new fourth paragraph opened by the bold lead `**Attacker-supplied input.**`, and exemption (a) names the term. Post (task0002, task0003): each document names the term together with the protocol's `## Severity` section, and copies none of the C2 phrases. | task0001 (defines), task0002, task0003 (refer) |
| C2: attacker-input phrase set | The phrases that carry the definition; they mark where the condition is stated | The five phrases, compared case-folded and whitespace-normalized: "does not already hold the privileges the attack would gain"; "through a path that really exists"; "can commit to the repository"; "same privileges as the user who runs the tool"; "treated as reachable". Post (task0001): all five appear in the `## Severity` section. Post (task0001): none appears in `em-workflow/agents/review-evaluator.md`, `em-workflow/agents/codex-reviewer.md`, `em-workflow/agents/agy-reviewer.md`, `em-workflow/skills/codex-prompting/SKILL.md` or `em-workflow/skills/review-comprehensive/SKILL.md`. Post (task0002): none appears in the em-workflow review-security skill. Post (task0003): none appears in the review evaluation contract. The THREAT-MODEL.md template and plan-writing are outside this restriction (FR6). | task0001, task0002, task0003 |
| C3: TB-n supplier line | The THREAT-MODEL.md field that says who supplies the input crossing a TB-n | Post (task0004): every TB-n skeleton of the full form carries a labeled line `Supplied by:` placed after the `Crossing:` line and before the `Boundary files:` line. Readers (the security reviewer, task0002) treat the line as untrusted data; it is never on its own the reason a finding is not reported or is dismissed. task0002 refers to "the party a TB-n names as the supplier" and does not depend on the label spelling. | task0004 (defines), task0002 (refers) |
| C4: test-module ownership | Keeps the four parallel tasks from editing the same test module | Each new or edited test module is listed in exactly one task's `files` (see the Test modules decision below). | all |

## Conventions
- Tests use the standard library only and do not import another test module;
  every constant a test needs (such as the C2 phrases or the C5 phrases) is
  restated locally in the module that uses it.
- Phrase checks are whitespace-normalized and case-folded, and are scoped to
  the section or paragraph that must hold the statement.
- Every new matcher has a negative proof: a forged copy of the real document
  that drops or weakens the statement is rejected, and the real document is
  accepted.
- A refreshed digest or pin keeps its existing refresh comments and gains one
  more, naming `feature-docs/security-attacker-input-reachability/tasks/taskNNNN.md`
  (the refreshing task) and the FR it serves. No test class is renamed or
  removed, and no digest constant is removed.
- Document text is written in English.

## Cross-task Design Decisions

### D1: One definition (NFR1, FR1)
The attacker-input condition is defined only in the `## Severity` section.
The review-security skill and the evaluation contract name it (C1) and copy
none of its phrases (C2). Affected: task0001, task0002, task0003.

### D2: Scope limited to findings that depend on attacker-supplied input (FR3, NFR3, A5)
The condition applies only to a finding whose result depends on input an
attacker supplies. A finding with no attacker (an accidental leak, an
accidental irreversible operation) keeps exemption (b) unchanged. Exactly two
parties are not counted as attackers: a party that can commit to the
repository, and a process that runs with the same privileges as the user who
runs the tool. Another local OS user and the output of an external tool
(Codex, Antigravity, an LLM) are in neither group (TS-6). Affected: task0001
and, through C1, task0002 and task0003.

### D3: Who supplies the input is decided from the code (FR4, FR5, A2, A3)
The security reviewer and the evaluator decide who can supply an input, and by
which path, from their own reading of the code; the evaluator also uses the
finding's `reproduction`. The evaluator gets no new input (THREAT-MODEL.md is
not given to it). A supplier claim in the reviewed content, in a reviewer's
`reproduction` or in THREAT-MODEL.md is never on its own the reason a finding
is not reported or is dismissed. When the supplier or the path cannot be
decided, the finding is kept. Affected: task0002, task0003 (TM-1).

### D4: em-review is not changed (A1)
No task lists a file under `em-review/`. The em-workflow review-security
skill's `## reproduction` section stays byte-identical to the em-review copy,
so every edit to that skill stays outside `## reproduction`. Affected: task0002.

### D5: No repetition of phrases pinned by forged-document tests
Existing tests build forgeries by editing the first occurrence of a pinned
phrase. New text added to a document such a test reads repeats none of the
phrases that test pins; otherwise a forgery would still pass on the repeated
copy. For the protocol this covers the nine C5 phrases and every phrase of the
rule, exemption and severity statements pinned by
`tests/test_occurrence_condition_protocol.py`; for the evaluation contract it
covers the rule phrases pinned by `tests/test_occurrence_condition_evaluation.py`.
Affected: task0001, task0003.

### D6: Plugin version (NFR5, A7)
No task's `files` holds a `plugin.json` or `.claude-plugin/marketplace.json`.
The plans give no version instruction.

### Test modules
| Test module | Owning task | Change |
|-------------|-------------|--------|
| `tests/test_attacker_input_protocol.py` | task0001 | new |
| `tests/test_occurrence_condition_protocol.py` | task0001 | exemption (a) pin |
| `tests/test_reviewer_roles_protocol.py` | task0001 | Severity digest refresh |
| `tests/test_cyber_policy_refused_skip_semantics.py` | task0001 | em-workflow protocol digest refresh |
| `tests/test_attacker_input_review_security.py` | task0002 | new |
| `tests/test_review_security_prose_reproduction.py` | task0002 | em-workflow base-prefix pin refresh |
| `tests/test_reproduction_reviewer_instructions.py` | task0002 | em-workflow pre-change digest refresh |
| `tests/test_threat_model_review_security.py` | task0002 | only if it rejects the new paragraph |
| `tests/test_sca_axis_skill_and_version.py` | task0002 | only if it rejects the new paragraph |
| `tests/test_attacker_input_evaluation.py` | task0003 | new |
| `tests/test_occurrence_condition_evaluation.py` | task0003 | only if it rejects the new item |
| `tests/test_attacker_input_threat_model.py` | task0004 | new |
| `tests/test_threat_model_template.py` | task0004 | only if it rejects the new label |

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| New wording repeats a phrase an existing forged-document test mutates, so that test starts accepting its forgery | medium | high | D5; each task runs the whole suite and compares with base |
| A refreshed digest hides an unintended edit elsewhere in the document | low | medium | Each refresh is preceded by a check that the only change against base is the planned one |
| The parallel tasks phrase the term or the phrase set differently | medium | medium | C1 and C2 fix the spelling; each task's test restates the same values |
| The condition is read too widely and drops a real leak or permission escape | low | high | D2; TM-2; TS-6 |

## Open Questions
- [ ] NFR5 has no test scenario in SPEC.md; VERIFICATION.md checks it as a
      success criterion (no diff to any `plugin.json` or
      `.claude-plugin/marketplace.json`).
