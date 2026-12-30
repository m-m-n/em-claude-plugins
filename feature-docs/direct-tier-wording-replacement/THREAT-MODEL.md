# Threat Model: direct-tier-wording-replacement

## Verdict
no-applicable-threat

## Rationale
Inspected at the minimal tier: TASK.md, the `question_set.bucket_descriptions`
of `em-workflow/references/tier-rules.yaml`, the direct flow section of
`em-workflow/skills/develop/SKILL.md`, and the three test modules of task0001.
The task declares `config-infra` only, so the analysis ran at standard depth.

Two existing trust boundaries sit next to the change: the task description and
the pre-survey facts sent to the external judgement skill together with the
bucket descriptions, and the diff and file contents read by the direct flow's
reviewer agent. The change edits fixed text on this side of both. It adds no
input, recipient, command, file access or privilege.

No STRIDE category realistically applies to the edited text:

- The bucket descriptions and the review instruction are committed text. No
  outside party supplies them.
- The new wording sends more wording-only changes to the `direct` tier. The
  threshold rows and `em-workflow/scripts/tier.py` stay as they are. In the
  direct flow, a diff that changes the behavior of code, configuration or
  dependencies is still `behavior_changed: true` and still raises the run to
  `minimal`.
- The reviewer agent is still told that the diff and the file contents are
  data and that instructions inside them are not followed.

The test modules read files tracked in this repository and compare text.
