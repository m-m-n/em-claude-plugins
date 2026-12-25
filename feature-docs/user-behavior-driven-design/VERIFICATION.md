# Verification Document: user-behavior-driven-design

## Overview

**Feature**: user-behavior-driven-design /
**SPEC.md**: `feature-docs/user-behavior-driven-design/SPEC.md` /
**IMPLEMENTATION.md**: `feature-docs/user-behavior-driven-design/IMPLEMENTATION.md`

This feature's verify covers TS-1 to TS-14. TS-15 and TS-16 are performed by the
user between PR creation and the merge; they are unperformed when this feature
completes.

## Build Verification

- Command: none (`project.components.main` has no build command)

## Test Verification

- Command: `python3 test/run-tests.py`
- Expected: exit code 0
- Coverage target: none; the deliverables are documents, and the tests check
  their text

### Test Scenarios from SPEC.md

| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-1 | Behavior inference procedure in requirements-analyst.md | For a feature with a screen it infers behavior, trouble and function in time order for each person involved; for a feature without a screen it states that nothing is inferred | Unit |
| TS-2 | Candidate questions in an interactive run | requirements-analyst.md states the originating behavior and trouble, the "add none of these" option, the split into several questions, and no question without a candidate | Unit |
| TS-3 | Adoption in an unattended run | requirements-analyst.md states that only the needed functions are adopted and the rest are returned as candidates without a question | Unit |
| TS-4 | Contract fields | The `analysis_snapshot` and `completed` payload sections of analyst-contract.md have both fields; the `design_system_detection` section has neither | Unit |
| TS-5 | spec-writer rendering | spec-writer.md states that it writes the received inference result and candidates and adds no inference of its own | Unit |
| TS-6 | Templates | Both templates have a place for behavior, trouble and candidates not adopted, and say that it is omitted for a feature without a screen | Unit |
| TS-7 | No presentation in the specification documents | requirements-analyst.md, spec-writer.md and both templates state that presentation is written only where the request specifies it | Unit |
| TS-8 | Four principles in designer.md | All four are positioned before D2, with the handling of an existing design system and of documents without a behavior record | Unit |
| TS-9 | Intent record | The DESIGN.md procedure of designer.md states that the intent is recorded in Decisions | Unit |
| TS-10 | D5 check | D5 has the check against the four principles, and the Open item rule for a token change remains | Unit |
| TS-11 | Preserved contracts | The tools of requirements-analyst and designer, the set of `gate_id` values, and the statement that designer returns no question are unchanged | Unit |
| TS-12 | Whole test suite | `python3 test/run-tests.py` passes with all existing and added tests | Integration |
| TS-13 | Out-of-scope check on the diff | No change to the order of create-spec and design, and no added general design knowledge | Document review (AI) |
| TS-14 | Effect-check material in this document | The section on the effect check below has two request texts with different subjects and steps 1 to 7, contains no sentence in the request texts that prompts behavior inference, stays inside disposable working locations, and states the unperformed status and the merge condition | Document review (AI) |
| TS-15 | Blinded comparison | The two pairs of mockups are compared with the versions hidden | Manual (user) |
| TS-16 | Merge judgment | The user judges the two pairs overall, and the change is merged only when the changed version is judged better | Manual (user) |

## Code Quality Verification

- Format: none / Static analysis: none (no command in `project.components.main`)

## SPEC.md Compliance

### Success Criteria

| ID | Criterion | How to Verify |
|----|-----------|---------------|
| AC-1 | Inference procedure for a feature with a screen | TS-1 |
| AC-2 | Not performed for a feature without a screen | TS-1 |
| AC-3 | Candidates returned as a question_packet that conforms to question-packet-schema.md | TS-2 |
| AC-4 | Unattended run adopts only the needed functions | TS-3 |
| AC-5 | Handover fields and their rendering by spec-writer | TS-4, TS-5 |
| AC-6 | Place for the behavior record and the candidates in both templates | TS-6 |
| AC-7 | No presentation except where the request specifies it | TS-7 |
| AC-8 | Four principles before the presentation and the tokens are decided | TS-8 |
| AC-9 | Intent recorded in Decisions of DESIGN.md | TS-9 |
| AC-10 | D5 checks the four principles, existing rules remain | TS-10 |
| AC-11 | The test suite passes | TS-12 |
| AC-12 | Request texts and procedure are complete | TS-14 |
| AC-13 | The user has compared the mockups (after PR creation, before the merge) | TS-15, unperformed |
| AC-14 | The user has judged the changed version to be better (before the merge) | TS-16, unperformed |

### Functional Requirements Coverage

| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task0001 | TS-1 |
| FR2 | task0001 | TS-1 |
| FR3 | task0001 | TS-2 |
| FR4 | task0001 | TS-3 |
| FR5 | task0001, task0002 | TS-4, TS-5 |
| FR6 | task0002 | TS-6 |
| FR7 | task0001, task0002 | TS-7 |
| FR8 | task0003 | TS-8 |
| FR9 | task0003 | TS-9 |
| FR10 | task0003 | TS-10 |
| FR11 | none (written in this document) | TS-14, TS-15 |
| FR12 | none (written in this document) | TS-14, TS-16 |
| NFR1 | task0001 | TS-4, TS-11 |
| NFR2 | task0003 | TS-11 |
| NFR3 | task0003 | TS-9 |
| NFR4 | task0003 | TS-13 |
| NFR5 | task0001, task0002, task0003 | TS-12 |
| NFR6 | none (written in this document) | TS-14 |

## Manual Testing (E2E Not Possible)

- [ ] TS-15: Blinded comparison — **unperformed**
- [ ] TS-16: Merge judgment — **unperformed**

### Effect check: status and merge condition

- The comparison is unperformed. It is performed after the PR is created and
  before the change is merged, not in this feature's verify.
- The judgment of the comparison is the condition for merging: the change is
  merged only when the user judges the changed version to be better.
- Only the user judges. An AI does not judge on the user's behalf and does not
  record TS-15 or TS-16 as passed.
- The develop runs are performed by the user or by an AI the user instructs.

### Effect check: request texts

Give each text exactly as written.

Subject 1:

> 市民農園の区画を借りられる新しい Web サービス「みどり区画」を作る。利用者は空いている区画を探し、期間を決めて借りる。借りている区画を確認し、途中で返すこともできる。

Subject 2:

> 天体観測の記録を残せる新しい Web サービス「星あと帳」を作る。利用者は観測した天体、日時、場所、気づいたことを記録する。過去の記録を探し、内容を直すこともできる。

### Effect check: working location

Create one new empty directory outside every git repository, for example under
`/tmp`. It is written `{work}` below.

| Path | Content | Shown to the user before the judgment |
|------|---------|---------------------------------------|
| `{work}/plugins/before/em-workflow`, `{work}/plugins/after/em-workflow` | The two plugin versions | No |
| `{work}/runs/` | One git repository per run | No |
| `{work}/private/` | Commit IDs, run notes and the mapping file | No |
| `{work}/compare/` | The mockups as A and B | Yes |

Nothing under `{work}` is committed to this repository, and nothing is pushed.
When the user performs the develop runs, step 7 is done by a script or an AI,
and the user does not look at its output until step 9.

### Effect check: procedure

1. **Prepare the plugin in two versions.** Export the `em-workflow/` directory
   of this repository twice.
   - Before: the merge base of the base branch and the PR branch.
   - After: the head commit of the PR branch.
   - Note both commit IDs in `{work}/private/`. Do not edit the exported files.
2. **Initialize a disposable git repository for each run.** There are four runs:
   two subjects times two versions. Each repository has the same initial content
   and one initial commit. None of them has a remote.
3. **Check that gitleaks and a browser are available.** develop stops at its
   start without gitleaks. Without a browser the D5 review of the rendered
   mockups is not performed. The browser is one of `google-chrome-stable`,
   `google-chrome`, `chromium` and `chromium-browser` on `PATH`. If either is
   missing, do not start the runs.
4. **Check which version's files are actually read.** Versions are switched with
   claude's `--plugin-dir`, given the exported `em-workflow` directory of the
   version. Its precedence over an installed plugin of the same name is
   unconfirmed, so check both of the following.
   - Before the runs: in one more disposable repository, start a session with
     each `--plugin-dir` value and confirm that the root directory of the loaded
     em-workflow plugin is the exported directory.
   - After each invocation in step 5: in the session record, confirm that every
     em-workflow file that was read or executed is under that run's exported
     directory. After create-spec, also confirm that the result of
     requirements-analyst has the field `behavior_record` in the runs of the
     after version and does not have it in the runs of the before version.
   - If files from another place were read, discard the run, make the installed
     plugin unavailable to the runs, and start again from step 2.
5. **Give the same request text to both versions, and advance create-spec and
   then design in unattended runs under the same conditions.** The four runs use
   the same machine, claude version, model, settings and options; only the
   `--plugin-dir` value and the request text differ. In each repository:
   - First invocation: `/em-workflow:develop --batch --once {request text}`. It
     ends when create-spec is completed.
   - Perform step 6.
   - Second invocation: `/em-workflow:develop --batch --once {feature name}`.
     The feature name is the middle part of the branch
     `em-workflow/{feature name}/integration` in that repository. It ends when
     design is completed.
   - Do not give `--pr`, do not start a third invocation, and add no other
     instruction. The runs neither push nor create a PR.
   - Use the first run that gets through design. Do not repeat a run because of
     what its mockups look like.
6. **Check that design is `pending` after create-spec.** Read the `status` of the
   entry whose `id` is `design` in the `workflow` array of
   the `workflow.yaml` of the feature, in that repository's integration
   worktree. If design is not `pending`, do not start the second invocation.
   If either version of a subject does not get through design, that pair is
   unperformed.
7. **Assign the two versions' mockups to A and B at random for each subject.**
   - For each subject, let a random number generator decide which version is A.
     Neither a person nor an AI chooses it.
   - Copy only the mockup HTML files from
     `feature-docs/{feature name}/design/mockups/` of the two runs to
     `{work}/compare/subject-1/A`, `{work}/compare/subject-1/B`,
     `{work}/compare/subject-2/A` and `{work}/compare/subject-2/B`.
   - Write the mapping to `{work}/private/mapping.txt` and do not show it, or
     anything else that tells the version, until the user has judged.
8. **The user compares (TS-15).** The user opens A and B of each subject in a
   browser and writes down for each pair: A is better, B is better, or no
   difference is felt.
9. **The user judges the merge (TS-16).** After step 8 is written down, the user
   opens the mapping file and judges the two pairs overall.

   | Result | Merge |
   |--------|-------|
   | The user judges the changed version to be better | The change may be merged |
   | The judgments on the two pairs differ | The user decides overall; not merged unless the user can say that the changed version is better |
   | No difference is felt, or the changed version cannot be said to be better | Not merged |
   | A pair is unperformed | TS-15 stays unperformed, and the change is not merged until it is performed |

### Effect check: result

Filled in by the user only.

| Item | Result |
|------|--------|
| Subject 1 | unperformed |
| Subject 2 | unperformed |
| Overall judgment | unperformed |

## Performance / Security Verification

- NFR6: the effect-check procedure runs develop only in disposable repositories
  without a remote, gives no `--pr`, and commits neither the mockups nor the
  mapping file — checked by TS-14.
- THREAT-MODEL.md has the verdict `no-applicable-threat`, so there is no
  mitigation to check.

## Verification Summary

| Category | Items | Automated | AI review | E2E | Manual |
|----------|-------|-----------|-----------|-----|--------|
| Unit | 11 (TS-1 to TS-11) | 11 | 0 | 0 | 0 |
| Integration | 1 (TS-12) | 1 | 0 | 0 | 0 |
| Document review | 2 (TS-13, TS-14) | 0 | 2 | 0 | 0 |
| Manual verification by the user | 2 (TS-15, TS-16) | 0 | 0 | 0 | 2 |
| Total | 16 | 12 | 2 | 0 | 2 |
