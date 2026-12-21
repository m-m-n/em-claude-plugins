# Threat Model: pip-audit-prep-unlink-failure

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md (FR1 to FR4, NFR1 to NFR3, assumptions A-1 to A-6) and the
pip prepared-file audit in `em-workflow/scripts/scan-dependencies.py` that the
change rewrites. The tier is `reduced`: there is no REQUIREMENTS.md and no
DESIGN.md. The change covers only the lifecycle of each group's prepared
requirements file (create, one pip-audit launch, remove) and how a failed
removal is reported. The only task declares `external-io` (temporary-file side
effects and the pip-audit launch), which sets TB-1 to deep.

Two boundaries are touched. TB-1 is the system temporary directory, which other
local users share: the prepared files hold pins taken from the change under
review, and after a failed removal one of them stays there (SPEC A-5). TB-2 is
the scan result, which leaves the scanner as part of the review output: the new
removal-failure path is the first place in this audit that handles an
operating-system error naming a prepared file's absolute path.

Not recorded:

- How pins are extracted, grouped and written is unchanged (FR4, A-6), so the
  handling of the change author's file content is outside this analysis.
- Neither the change author nor another local user can make a removal fail
  through any path this feature adds, so leftover files get no Denial of
  service row.
- A leftover prepared file is readable by processes of the same user; the
  attacker-input condition of `references/review-protocol.md` does not count
  them as attackers. Exposure to other local users is covered by TM-2.

## Trust Boundaries

### TB-1: Shared system temporary directory
Crossing: the scanner writes each group's prepared requirements file, holding pins extracted from the change under review, into the system temporary directory and hands its path to the pip-audit process; other local users can create and inspect entries in the same directory.
Supplied by: the author of the change under review (the pins) and other local users of the host (entries in the shared directory)
Boundary files: em-workflow/scripts/scan-dependencies.py
Depth: deep (external-io)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | Restructuring the scope into one file per group (FR1, FR4) reuses one path across groups or picks a predictable name, so another local user pre-creates or swaps that path and the scanner writes, or pip-audit reads, a file that user controls | TM-1 | Every group's prepared file is a fresh exclusive creation with an unpredictable name in the system temporary directory, outside the project root; no path is reused across groups | task0001 AC-7 | VERIFICATION.md, Performance / Security Verification, TM-1 |
| Information disclosure | Another local user reads the change's pins from a prepared file, including the file a failed removal leaves behind (FR2, FR4, A-5) | TM-2 | Every prepared file, a leftover one included, is accessible to its owner only | task0001 AC-7 | VERIFICATION.md, Performance / Security Verification, TM-2 |

### TB-2: Scan result to the review output
Crossing: the pip unit's reasons become the scan result's skip_reason and summary, which leave the scanner as part of the review output that the review phase records and hands to its reviewers.
Supplied by: the scanner itself; the removal error's text comes from the local operating system and names the prepared file's absolute path
Boundary files: em-workflow/scripts/scan-dependencies.py
Depth: standard

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Information disclosure | On the new removal-failure path, the removal error's text, the prepared file's path or its temporary directory (which can lie under the user's home directory) reaches reasons, skip_reason or summary and leaves the host with the review output (FR3) | TM-3 | A failed removal is reported only as the fixed token PIP_PREPARED_FILE_REMOVAL_FAILED; neither the removal error's text nor any path enters the unit's reasons, skip_reason or summary | task0001 AC-4 | VERIFICATION.md, Performance / Security Verification, TM-3 |
