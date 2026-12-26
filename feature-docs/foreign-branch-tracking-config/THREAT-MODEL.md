# Threat Model: foreign-branch-tracking-config

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md, the binding judgment and the snapshot records of `em-workflow/scripts/scope-verify.py`, and the threat model of git-binding-change-stop. The tier is `reduced`. The domain `input-handling` sets the analysis depth.

The verdict holds because the feature narrows a check that detects writes to the git configuration during a dispatch, and because it adds a record derived from that file.

A tolerated addition can still be written by the worker itself. It can only make an untracked branch follow the branch of the same name at an already configured remote.

## Trust Boundaries

### TB-1: Configuration written during a dispatch to the compare judgment
Crossing: the content of the common configuration file goes from any process that runs during the dispatch into the decision whether the result is adopted
Supplied by: the dispatched worker, whose input can carry untrusted text, and parallel processes of the local user
Boundary files: `em-workflow/scripts/scope-verify.py`
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A setting that starts a command or redirects a fetch is written in the form of a tracking section and is no longer detected (FR2, FR3) | TM-1 | The addition is matched byte for byte against what a push writes, the recorded content must be an unchanged prefix, the remote must be a configured name with a url, and the merge value must be the branch of the same name | task0001 AC-3 | VERIFICATION.md, TM-1 |

### TB-2: Configuration content to the snapshot document
Crossing: data derived from the configuration file goes into a document outside the repository
Supplied by: the local user, whose configuration can hold a credential in a url
Boundary files: `em-workflow/scripts/scope-verify.py`
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Information disclosure | A credential of the configuration is copied into the snapshot document (FR4) | TM-2 | The record holds the path and the length only | task0001 AC-5 | VERIFICATION.md, TM-2 |
