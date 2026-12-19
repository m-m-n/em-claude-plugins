# Threat Model: destructive-guard-test-env-coupling

## Verdict
no-trust-boundary

## Rationale
Inspected SPEC.md (FR1-FR4, NFR1-NFR3) at the reduced tier, and the one file
of task0001, `tests/test_destructive_guard_command_substitution.py`. The change
is confined to one unit test. The test stops passing the running environment
to the guard subprocess and passes an environment built from test constants
instead: a fixed HOME, a PATH naming a temporary directory the test itself
creates, and no CLAUDE_BATCH. Nothing is deleted: the delete command is only a
string handed to the guard for classification. The guard is repository code,
started under the same account through the running interpreter, and the
command it receives is a test constant, not external input. No network call,
external service, file from outside the project, LLM prompt or privilege
change is involved.

task0001 declares `external-io` for the temporary `gio` stub directory. That
directory is created by the test with owner-only access and holds one file the
test writes. The guard only looks the stub up on PATH and never runs it, and
the directory is removed when the test ends. No data from a party of different
trust crosses there either, so no boundary names that file. The change narrows
what the guard subprocess receives from the running environment; it does not
widen it.
