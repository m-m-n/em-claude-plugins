# Threat Model: yaml-load-expansion-limits

## Verdict
threats-identified

## Rationale
Inspected: the feature-docs YAML files that tier.py, collect-retrospect.py and
verify-record.py read (phase-state/tier.yaml, workflow.yaml,
reviews/roundN.yaml; SPEC.md FR1), and the records two of them write and later
read back (tier.yaml written by tier.py record from the decision JSON,
workflow.yaml rewritten by verify-record.py from the items JSON). Tier: full.
task0001 declares input-handling and data-persistence, so both boundaries are
analysed at deep depth. Anyone able to bring a change into the repository can
author these YAML files, and the scripts run unattended in batch runs, so
resource exhaustion is the realistic threat class. Reads outside FR1 (the
rule table, the decision JSON, the reports and items JSON, next-action.py)
are not changed by this feature (SPEC.md A6) and are not analysed here. The
common module is loaded only from the scripts' own plugin directory; an actor
able to write there can already change the scripts themselves, so no separate
threat is recorded for the load.

## Trust Boundaries

### TB-1: feature-docs YAML read by the three scripts
Crossing: YAML text under feature-docs, authored by anyone who can bring a change into the repository, crossing into tier.py (record, upgrade, upgrade-complete), collect-retrospect.py and verify-record.py (update, --cap-status) running unattended in the orchestrator's session
Boundary files: em-workflow/scripts/bounded_yaml.py, em-workflow/scripts/tier.py, em-workflow/scripts/collect-retrospect.py, em-workflow/scripts/verify-record.py
Depth: deep (input-handling, data-persistence)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Denial of service | An oversized file is read whole and parsed before any limit applies, exhausting memory (FR2) | TM-1 | The common module reads at most the byte limit plus one byte and refuses a longer input before parsing | task0001 AC-1 | VERIFICATION.md TM-1 |
| Denial of service | Wide or multi-level aliases, deep nesting, or a walk that re-pushes the children of a shared container grow the pending list and the expanded structure without bound (FR3, FR4, FR7) | TM-2 | Nodes are counted during composition and at push time in the walk (pending children included), depth is limited during composition and in the walk, and construction starts only on a graph that passed every check | task0001 AC-1, AC-3 | VERIFICATION.md TM-2 |
| Denial of service | A recursive alias makes a walk or a construction non-terminating (FR5) | TM-3 | A container found again on its own current path is refused | task0001 AC-2 | VERIFICATION.md TM-3 |
| Denial of service | A merge key (nested `<<` chains, an explicit `!!merge` tag) expands during construction after a node walk that counted it as small (FR6) | TM-4 | Every merge-tagged node is refused before construction, on every FR1 path | task0001 AC-2, AC-3 | VERIFICATION.md TM-4 |
| Denial of service | verify-record.py's structural comparison revisits shared substructure once per reference path, taking time exponential in the document's size (FR12) | TM-5 | Both inputs of the comparison come from documents that passed the common node limit, so the comparison is bounded by it; an over-limit document is refused before any comparison | task0001 AC-5 | VERIFICATION.md TM-5 |
| Denial of service | upgrade accepts a merge-key workflow.yaml that upgrade-complete refuses, so after the upgrade commit no completion record can be written (FR11) | TM-6 | upgrade and upgrade-complete read workflow.yaml through the same common module and refuse the same documents | task0001 AC-3 | VERIFICATION.md TM-6 |
| Information disclosure | A refusal on a new code path reports the YAML library's error message, which quotes input text and positions, or the input path (FR8, NFR3) | TM-7 | Every common-module failure is mapped to the path's fixed failure code alone: stdout empty, one stderr line, no input value, path or file text | task0001 AC-3 | VERIFICATION.md TM-7 |

### TB-2: records written by the scripts and read back later
Crossing: the decision JSON (holding the pre-survey estimate, model output derived from repository content) written by tier.py record into phase-state/tier.yaml, and the items JSON written by verify-record.py into workflow.yaml; the written text crosses into later reads on resume, collection and upgrade
Boundary files: em-workflow/scripts/tier.py, em-workflow/scripts/verify-record.py, em-workflow/scripts/bounded_yaml.py
Depth: deep (data-persistence)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Denial of service | tier.py record writes a record that the existing-record read then refuses (a Japanese pre-survey estimate within RECORD_MAX_CHARACTERS but over the former 1 MiB read limit), so every later record call stops with record-invalid and the unattended run cannot resume (FR9) | TM-8 | Before writing, record applies the same validation function the existing-record read applies (common module plus RECORD_MAX_*) to the text it is about to write; a failure is decision-invalid and nothing is written | task0001 AC-4 | VERIFICATION.md TM-8 |
| Denial of service | verify-record.py writes an edited workflow.yaml that the next read refuses, blocking every later verify record and cap-status call (FR10) | TM-9 | The edited text is read back through the common module before the write; a refusal is edit-failed and nothing is written | task0001 AC-5 | VERIFICATION.md TM-9 |
