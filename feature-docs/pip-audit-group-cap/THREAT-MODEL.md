# Threat Model: pip-audit-group-cap

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md (FR1-FR7, NFR1-NFR4, Security Considerations) and
REQUIREMENTS.md, tier `full`, one implementation task (task0001) declaring
`input-handling`, `external-io` and `api-contract`. The feature changes how
the pip axis of `scan-dependencies.py scan` turns a changed pip unit (a
poetry.lock / Pipfile.lock, or a requirements.txt / pyproject.toml) into
pip-audit launches and prepared requirements files. The unit is authored by
the change under review, and the number of distinct versions it lists for one
name decides how many version groups, launches and prepared files there are.
Both crossings below carry attacker-influenceable data, so `input-handling`
(TB-1) and `external-io` (TB-2) set deep depth.

Considered and not recorded:
- The cap check raising for untrusted content (NFR1): the check only counts
  the group list the existing conversion or extraction has already built; it
  parses nothing new, so it adds no raise path.
- pip-audit's JSON output: an existing boundary whose handling this feature
  leaves unchanged.
- A change holding many pip units (one per project directory), each within
  the cap: each unit is bounded by NFR3, and the number of units per change is
  outside this feature's scope (SPEC scopes the cap per pip unit). The same
  per-unit launch pattern already exists for every ecosystem.

Post-decomposition check: task0001 declares `input-handling` and
`external-io`; its file `em-workflow/scripts/scan-dependencies.py` is the
boundary file of both TB-1 and TB-2.

## Trust Boundaries

### TB-1: Reviewed-project pip unit -> scanner
Crossing: content of a changed poetry.lock / Pipfile.lock, or of a requirements.txt (with its in-root includes) / pyproject.toml, authored by the change under review and read from the project tree by the scan process; the distinct versions it lists per name decide the number of version groups.
Boundary files: em-workflow/scripts/scan-dependencies.py
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Denial of service | A pip unit listing one name at many versions makes the scanner launch pip-audit once per version group, one after another, each up to the per-launch timeout, with no bound on the total, so an unattended review is held up for a long time (FR1, FR3, NFR3) | TM-1 | A fixed cap of 4 version groups per pip unit, checked in the shared `_audit_prepared_groups` for both the lockfile and the manifest route after the existing checks; a unit over the cap launches nothing, creates no prepared file and is reported as not completed with the fixed reason `pip_version_groups_exceeded` (FR1-FR4) | task0001 AC-1, AC-2, AC-3 | VERIFICATION.md Performance / Security Verification, TM-1 (TS-1, TS-2, TS-3) |
| Tampering | The new over-cap path writes text taken from the untrusted unit (package names, versions, paths) or the group count into `skip_reason` or summary, which the review output carries to its downstream readers, and makes the reason unstable for machine readers (FR2, NFR4) | TM-2 | The reason is the fixed token alone; no text from the unit and no count enters `skip_reason` or summary; in the lockfile route the excluded count stays 0 when the cap is exceeded, so no count note is added (FR2, FR7, NFR4) | task0001 AC-6 | VERIFICATION.md Performance / Security Verification, TM-2 (TS-5) |

### TB-2: Scanner -> pip-audit child process through the shared system temporary directory
Crossing: per-group requirement lines derived from the untrusted pip unit, handed to the pip-audit process through prepared files in the system temporary directory, which other local users can also write to.
Boundary files: em-workflow/scripts/scan-dependencies.py
Depth: deep (external-io)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Denial of service | Every prepared file is created up front, one per group, so the number of temporary files that exist at the same time grows with the version count of the untrusted unit (FR5) | TM-3 | Each group's prepared file is created just before its launch and removed when that launch ends, before the next group's file is created, so at most one exists at any time; when creation or launch raises, the file created so far is removed and the exception propagates (FR5) | task0001 AC-4, AC-5 | VERIFICATION.md Performance / Security Verification, TM-3 (TS-4) |
| Tampering | Rewriting the file lifecycle per group drops exclusive creation, the unpredictable name or owner-only access, so another local user can replace or edit a prepared file between its write and pip-audit's read (FR5) | TM-4 | Each per-group file keeps exclusive creation under a unique, unpredictable name with owner-only access in the system temporary directory outside the project root, and its path stays out of the result (FR5, FR6) | task0001 AC-4 | VERIFICATION.md Performance / Security Verification, TM-4 (TS-4, TS-6) |
