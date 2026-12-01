# Threat Model: destructive-guard-heredoc-trailing-command

## Verdict
no-applicable-threat

## Rationale
Inspected SPEC.md (FR1-FR3, NFR1-NFR4, Assumptions 1-3) at the reduced tier
(no REQUIREMENTS.md; the design step was skipped). One trust boundary is
related: a Bash command string composed by the agent, whose text can be
steered by untrusted content the agent has read, crosses into
`em-workflow/hooks/destructive-guard.py`, which returns allow, ask or deny
before the shell runs it. task0001 declares `input-handling`, so this boundary
was analysed at deep depth; its other domain, `config-infra`, does not change
the analysis.

No STRIDE category realistically applies to this feature's change at that
boundary:

- The change adds three allow cases to the expectation suite
  `em-workflow/hooks/tests/destructive-guard-cases.json`. The guard itself is
  not changed (SPEC Assumption 1), so no verdict it returns changes.
- The pinned commands run nothing destructive. The recursive-delete text sits
  in the body of a quoted-delimiter heredoc that cat writes to a file, and the
  trailing command passes that file's content as one quoted argument, which
  the shell does not read as commands. Pinning them as allow records no missed
  destructive command. An existing allow case already pins a similar form: a
  cat heredoc followed by the same script reading the written file.
- The opposite direction, a real recursive delete placed after a heredoc
  terminator line, is already pinned as deny by existing cases, which FR3
  keeps unchanged (SPEC Assumption 2).
- The runner passes each case command to the guard as data on standard input
  and never executes it.

Domain consistency: task0001's file appears in no `Boundary files` line
because the short form has none. The case file is project test data that pins
verdicts at the boundary above; it is not a boundary of its own, and the
boundary's implementation is not changed by this feature.
