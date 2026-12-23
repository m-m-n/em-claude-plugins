# Threat Model: security-attacker-input-reachability

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md and REQUIREMENTS.md (FR1 to FR8, NFR1 to NFR5), and the
documents the feature changes: the `## Severity` section of the review
protocol, the em-workflow review-security skill, the `## Occurrence Condition`
section of the review evaluation contract, the THREAT-MODEL.md template and
the threat-modeling section of the plan-writing skill. Tier: full.

The feature adds no code path, file read, network call or worker input. It
changes how the security reviewer and the round evaluator decide whether a
security finding is kept: a finding that needs attacker-supplied input is now
kept only when a party the protocol counts as an attacker can supply that
input. That decision reads untrusted text — the code under review, the
outputs of the reviewer runs (each finding's `reproduction` included) and
THREAT-MODEL.md. A wrong decision drops a real finding, which is what NFR3
protects. This decision point is the one trust boundary below.

The template and plan-writing change only what a planner writes into
THREAT-MODEL.md. Reviewers already read that file as untrusted data, so the
change opens no further boundary; its effect on the supplier decision is
covered by TB-1.

No task declares `auth`, `input-handling`, `external-io` or
`data-persistence` (the tasks declare `api-contract` and `config-infra`), so
TB-1 is analysed at standard depth.

## Trust Boundaries

### TB-1: Untrusted review content feeding the input-supplier decision
Crossing: text that the security reviewer and the round evaluator did not
produce themselves — the diff and files under review, the outputs of the
reviewer runs (Codex CLI, Antigravity and Claude reviewer runs, each
finding's `reproduction` included) and the feature's THREAT-MODEL.md — enters
their LLM prompts, where it now feeds the decision of who can supply an
attack input and therefore whether a security finding is kept.
Boundary files: em-workflow/references/review-protocol.md, em-workflow/skills/review-security/SKILL.md, em-workflow/references/review-evaluation-contract.md
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Spoofing | A claim about who supplies an input, written in the reviewed content, in a reviewer's `reproduction` or on a TB-n of THREAT-MODEL.md, is taken as fact. A finding that an outside party can trigger is then treated as committer-only and is not reported, or is dismissed with `no realistic occurrence` (FR1, FR4, FR5, NFR3). | TM-1 | Who can supply the input, and by which path, is decided from the reviewer's or the evaluator's own reading of the code. A supplier claim in the reviewed content, in `reproduction` or in THREAT-MODEL.md is never on its own the ground for not reporting or dismissing a finding. When the supplier cannot be decided, the input is treated as reachable and the finding is not dropped on this ground. | task0001 AC-4, task0002 AC-3, task0003 AC-3 | VERIFICATION.md, Performance / Security Verification, TM-1 |
| Elevation of privilege | The parties the new condition does not count as attackers are read too widely, for example as anyone who can open a pull request, another local OS user or an external tool. Input from a party that lacks the privilege the attack gains is then treated as coming from a trusted party, and a secret leak or a permission escape that party can trigger is dropped (FR1, FR3, NFR3). | TM-2 | The `## Severity` section names exactly two parties that are not counted as attackers: a party that can commit to the repository, and a process that runs with the same privileges as the user who runs the tool. It applies the condition only to a finding whose result depends on attacker-supplied input, and it leaves exemption (b) unchanged for a finding with a real path to its result and for a finding with no attacker. | task0001 AC-3 | VERIFICATION.md, Performance / Security Verification, TM-2 |
