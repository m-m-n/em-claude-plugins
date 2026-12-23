# Threat Model: sca-pip-safety-guarantees

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md (FR1-FR7, NFR1-NFR6, Security Considerations, Error
Handling, Edge Cases) and REQUIREMENTS.md, tier `full`, the pip axis of
`em-workflow/scripts/scan-dependencies.py` and the shared temporary-parent
rule it reuses. Two implementation tasks: task0001 declares `input-handling`;
task0002 declares `input-handling`, `external-io` and `api-contract`. The
first two of these domains set deep depth for the boundaries they touch.

The pip unit is written by the author of the change under review, who does not
hold the privileges of the person or the unattended job that runs the review.
What that author can reach through the pip axis is: package build code
starting under the reviewer's privileges, a review that is held up, and results
of other units that are lost. The registry passed with `--registry` and the
temporary-directory environment are chosen by the party that runs the review.
That party is not counted as an attacker; its settings are the condition under
which the guarantee fails.

Considered and not recorded:
- Another local user reading or replacing a prepared file: exclusive creation,
  the unpredictable name and owner-only access stay as they are (NFR4). This
  feature only fixes the directory the file is created in.
- pip-audit's JSON output: an existing boundary this feature does not change.
- A change holding many pip units: SPEC.md scopes the deadline per pip unit and
  lists a limit across units as out of scope.
- The reused temporary-parent rule checks the environment candidates in the
  standard order and stops at the first usable one. Two rare cases remain in
  which the standard selection itself could still probe a directory inside the
  reviewed tree: no candidate and no system temporary directory is usable while
  the current directory lies in the tree, or the first candidate passes the
  access check but refuses the probe file and a later candidate lies in the
  tree. SPEC.md FR2 fixes the rule to the existing one and the npm / cargo
  isolation is out of scope, so the rule is not changed here. It is listed under
  Risk Assessment in IMPLEMENTATION.md.

Post-decomposition check: both tasks list
`em-workflow/scripts/scan-dependencies.py`, the boundary file of TB-1, TB-2 and
TB-3. The other files they list are tests that drive these boundaries through
the script and implement no crossing.

## Trust Boundaries

### TB-1: Reviewed pins -> pip-audit command line built from the registry
Crossing: `name==version` pins taken from the change under review are handed to pip-audit with the flag and arguments the registry's `prepared_requirements` form states; those arguments decide whether pip-audit only looks the pins up or installs them, which starts the build code of source packages.
Supplied by: the author of the change under review and the authors of the packages it pins; the registry file is chosen by the party that runs the review, which is not counted as an attacker.
Boundary files: em-workflow/scripts/scan-dependencies.py
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Elevation of privilege | With a registry whose pip form lacks `--no-deps` or `--disable-pip`, or hands the prepared file over with a flag other than `-r`, pip-audit installs the pinned packages into a temporary environment, and the build code of a pinned source package runs with the privileges of the review (FR1) | TM-1 | The registry validation accepts a pip entry only when the form's flag is exactly `-r` and its arguments hold `--no-deps` and `--disable-pip` as separate elements; anything else gives `pip_target_forms_invalid` before any plan exists, so nothing is launched (FR1) | task0001 AC-1, AC-2 | VERIFICATION.md Performance / Security Verification, TM-1 (TS-1) |

### TB-2: Scanner -> file system through the temporary directory
Crossing: the scanner writes each group's audit input into a temporary directory chosen from the process environment, which can point into the reviewed tree directly or through a symbolic link, and reads back file-system errors whose text holds paths.
Supplied by: the environment of the party that runs the review, which is not counted as an attacker; the lines written into the files come from the author of the change under review.
Boundary files: em-workflow/scripts/scan-dependencies.py
Depth: deep (external-io)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A temporary directory that is, lies under or resolves into the project root makes the scanner write audit input into the tree under review, so the reviewed content changes while it is being reviewed (FR2) | TM-2 | Before a unit's first prepared file the temporary parent is decided with the existing real-path rule, before the standard selection may probe a directory; a parent inside the project root, or a project root that cannot be resolved, creates and launches nothing, and an accepted parent is handed explicitly to the file creation (FR2) | task0002 AC-1 | VERIFICATION.md Performance / Security Verification, TM-2 (TS-2) |
| Denial of service | An operating-system error while one unit's prepared file is created, written or closed ends the whole scan, so the findings of every other unit are lost (FR3) | TM-3 | A preparation error of the operating-system family becomes the fixed reason `pip_prepared_file_creation_failed` of that unit alone; the unit stops and is not completed, its earlier findings stay, and the scan goes on with the remaining units (FR3, FR4) | task0002 AC-2 | VERIFICATION.md Performance / Security Verification, TM-3 (TS-3, TS-4) |
| Information disclosure | The new failure paths carry an exception text, a path, a temporary directory name, a package name or an elapsed time into `skip_reason` or `summary`, which the review output hands to its readers (NFR1) | TM-5 | Both new failures are reported with module-level fixed tokens only; no text of the error, the unit or the clock reaches the result (NFR1) | task0002 AC-7 | VERIFICATION.md Performance / Security Verification, TM-5 (TS-2, TS-3, TS-5) |

### TB-3: Reviewed pip unit -> running time of the unattended review
Crossing: the versions a changed pip unit lists decide how many pip-audit runs the scanner starts one after another and how long each one works.
Supplied by: the author of the change under review.
Boundary files: em-workflow/scripts/scan-dependencies.py
Depth: deep (input-handling, external-io)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Denial of service | A pip unit at the cap of 4 version groups whose runs all reach the per-run timeout holds up the unattended review for 1200 seconds, because each run has its own timeout and the unit has none (FR5, NFR2) | TM-4 | One deadline of 600 seconds per pip unit on a monotonic clock, started with the launch loop; each run gets the smaller of the per-run timeout and the remaining time, no file is created and nothing is launched once no time remains, and an exceeded deadline is reported with the fixed reason `pip_unit_deadline_exceeded` (FR5, FR6) | task0002 AC-4, AC-5 | VERIFICATION.md Performance / Security Verification, TM-4 (TS-5) |
