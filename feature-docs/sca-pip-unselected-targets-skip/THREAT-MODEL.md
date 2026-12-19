# Threat Model: sca-pip-unselected-targets-skip

## Verdict
threats-identified

## Rationale
Inspected SPEC.md, REQUIREMENTS.md and the pip path of `em-workflow/scripts/scan-dependencies.py` (`build_scan_jobs`, `manifest_file_for`, the pip scan unit, `run_scan`). Tier: full. Domains of the single task: `input-handling` (deep) and `api-contract`.

The feature adds one judgment over the names in `changed_files`, which the author of the change under review controls, and one fixed reason in the scan result, which is recorded in review artifacts. That crossing is TB-1.

No other boundary is touched. The pip-audit launch (its form, its environment and the number of launches) is unchanged (FR2, A4). The new judgment opens no file and resolves no path (FR1, A6), so no file-content or symlink boundary is added. `build_scan_jobs` and its reasons are unchanged (NFR3).

## Trust Boundaries

### TB-1: Changed-file names from the change under review into the pip scan result
Crossing: the `changed_files` names (author-controlled) cross into the scanner's per-plan unselected-target judgment, and the outcome crosses back out as `skipped` / `skip_reason` / summary, which the review phase records and reads.
Boundary files: em-workflow/scripts/scan-dependencies.py
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | The author changes a harmless pip lockfile in a directory so that a vulnerable pin added to another pip target of the same directory (requirements.txt, pyproject.toml, a second lockfile) is never audited, while the result still reads `skipped: false` as fully scanned (REQUIREMENTS 1.1; FR1, FR2, FR3) | TM-1 | For every pip plan, each changed name whose last path segment differs from that of the plan's own selected target counts as unselected. The comparison uses names only, never re-selects, opens no file and does not raise for any name. Any unselected name adds the fixed reason `pip_unselected_targets`, so the result is `skipped: true` and the summary lists the reason, whatever the outcome of the selected target | task0001 AC-1, AC-2, AC-4, AC-6 | VERIFICATION.md TM-1 |
| Information disclosure | The new reason path carries the names of unselected files, package names or file content from the change into `skip_reason` or the summary, which are recorded in review artifacts (NFR1; SPEC.md Security Considerations, Data Protection) | TM-2 | The reason is the fixed token `pip_unselected_targets` only. `skip_reason` and the summary carry no path, no package name and no file content taken from the change | task0001 AC-5 | VERIFICATION.md TM-2 |
