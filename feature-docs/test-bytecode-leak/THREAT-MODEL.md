# Threat Model: test-bytecode-leak

## Verdict
no-trust-boundary

## Rationale
Inspected: REQUIREMENTS.md and SPEC.md (FR1 to FR4, NFR1 to NFR3), tier
`full`, and task0001, which declares the domains `config-infra` and
`external-io`. What the change handles: two repository-owned em-workflow
scripts loading a repository-owned sibling script that lies next to them into
the same process; nine repository-owned test modules loading repository-owned
plugin files by path; and a new test that starts child processes of the same
interpreter, as the same user, with an environment derived from its own and
with a cache-prefix directory and input files it creates in its own temporary
directories. The command-line inputs of the two scripts and their handling do
not change (NFR1). No user or external input reaches new handling, and no
network, no file from outside the project, no text interpolated into an LLM
prompt and no privilege change is involved, so nothing crosses between parties
of different trust. The `external-io` domain of task0001 refers to the
file-system side effect being suppressed (bytecode cache writes beside plugin
sources) and to the regression test's child processes and temporary
directories, all inside that single trust domain; this is why no task's files
appear in a `Boundary files` line. SPEC.md's Security Considerations state
"Not applicable".
