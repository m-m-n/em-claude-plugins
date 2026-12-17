# Implementation Plan: yaml-load-expansion-limits

## Overview

Every feature-docs YAML read of tier.py, collect-retrospect.py and
verify-record.py (the paths of SPEC.md FR1) goes through one new common
module, `em-workflow/scripts/bounded_yaml.py`, which bounds input bytes,
nesting depth and expanded node count and refuses recursive aliases and merge
keys on the node graph before any Python object is built. tier.py record and
verify-record.py check the text they are about to write with the same module.

## Technology Stack

- **Language**: Python 3 (the existing em-workflow scripts)
- **Key libraries**: PyYAML (already a runtime dependency of all three
  scripts) for composition and safe construction; the Python standard library
- **New dependencies**: none (project.license is `none`; no license record is
  needed)

## Layer Structure

| Layer | Responsibility | May depend on |
|-------|----------------|---------------|
| Scripts (tier.py, collect-retrospect.py, verify-record.py) | CLI surface, file opening (descriptor / no-follow rules stay as they are), mapping every refusal to the path's existing failure code, script-specific limits (FR13), writes | the common module, PyYAML, standard library |
| Common module (`em-workflow/scripts/bounded_yaml.py`) | Bounded read of an already-open stream, checked composition, post-composition walk, safe construction | PyYAML, standard library only |

The common module knows nothing about failure codes, paths, options or
output: it never opens a file by name, never prints and never writes. The
scripts never call the YAML library's own loading or composing entry points on
feature-docs YAML any more; they call the common module. Reads outside FR1
(tier.py's rule table read, the decision JSON, the collect-retrospect reports
JSON, the verify-record items JSON, next-action.py) are untouched (SPEC.md A6).

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| `bounded_yaml.MAX_BYTES`, `MAX_DEPTH`, `MAX_NODES` | The single definition of the common limits | Integer constants 8,388,608 / 64 / 100,000. No option, environment variable or file changes them. No script defines its own copy of these three limits for a YAML read | task0001 |
| `bounded_yaml.BoundedYamlError` | The one exception type of every refusal | Raised for a limit violation, a recursive alias, a merge-tagged node, a UTF-8 decode error, a YAML syntax error and a stream holding more than one document. Its message never contains input text, a position snippet or a path | task0001 |
| `bounded_yaml.read_limited(stream) -> bytes` | Bounded read | Pre: an open binary stream. Post: returns the stream's bytes when they are at most MAX_BYTES; reads at most MAX_BYTES + 1 bytes in total; more than MAX_BYTES raises BoundedYamlError | task0001 |
| `bounded_yaml.compose_limited(data) -> node or None` | Checked composition and walk | Pre: `data` is bytes (decoded as strict UTF-8) or text (its UTF-8 encoding is what the byte limit measures). Post: the root node of the single document (None for an empty document) whose graph passed every check below; any violation raises BoundedYamlError and no Python object is constructed | task0001 |
| `bounded_yaml.load_limited(data) -> object or None` | Checked load | Pre: as compose_limited. Post: the safe-constructed object of a graph that passed compose_limited; construction never starts on a refused graph | task0001 |

Checks applied by `compose_limited` (FR2 to FR7), in this order:

1. **Bytes** (FR2): the input length in bytes is at most MAX_BYTES; exactly
   MAX_BYTES passes, MAX_BYTES + 1 is refused.
2. **During composition** (FR3, FR4, FR6):
   - Depth: the root container is level 1 and each nested container adds one;
     composing a container at level MAX_DEPTH + 1 is refused before its
     children are composed, so the Python recursion limit is never reached.
   - Nodes: every node the composer creates and every alias occurrence counts
     one; the count exceeding MAX_NODES is refused at that point.
   - Merge: a node whose tag is the merge tag (`tag:yaml.org,2002:merge` —
     a plain `<<` or an explicit `!!merge`), wherever it occurs, is refused.
     A quoted `'<<'` is an ordinary string key.
3. **Walk over the composed graph** (FR3, FR4, FR5, FR6): a single
   non-recursive walk that follows aliases (the expanded tree).
   - Every node is counted when it is pushed onto the pending list (the root
     included); before a container's children (mapping keys and values, or
     sequence items) are pushed, the count plus the number of children is
     checked, and exceeding MAX_NODES is refused without pushing them.
   - Depth is the level of the reference position; a container above
     MAX_DEPTH is refused.
   - A container that is already on the current path (a recursive alias, e.g.
     `&a [*a]`, `&a {k: *a}`, `&a [&b [*a]]`) is refused.
   - A merge-tagged node is refused.
4. Only a graph that passed 1 to 3 is returned (or, for `load_limited`,
   constructed).

## Conventions

- **Loading the module**: each script locates `bounded_yaml.py` from its own
  file's directory only (never through the import search path or the working
  directory), loads it lazily at the first FR1 read of the process, at most
  once per process, with bytecode writing turned off for the load and the
  caller's previous setting restored on every exit (the doc-redaction-guard
  loading pattern; NFR2). A module that is absent, raises while loading, or
  lacks any name in the Shared Components table is a failure of the read that
  needed it, reported with that path's read-failure code (fail closed,
  SPEC.md A5). No path falls back to the YAML library's own loader.
- **Failure mapping**: any exception raised by a common-module call on an FR1
  path (BoundedYamlError, or anything unexpected) becomes the path's existing
  failure code of SPEC.md "Error Codes"; no exception text is ever printed.
  stdout stays empty, stderr holds the one fixed-code line, nothing is written
  (FR8, NFR3).
- **Script-specific limits** (FR13) run after the common load, unchanged:
  RECORD_MAX_NODES / RECORD_MAX_CHARACTERS / RECORD_MAX_DEPTH in tier.py,
  MAX_COPY_NODES / MAX_COPY_DEPTH / MAX_COPY_BYTES and `check_expanded_size` in
  collect-retrospect.py.
- **Save-time checks** use the same read-side function, never a second copy of
  it: tier.py record validates the text it is about to write with the
  function that validates an existing record (failure code decision-invalid,
  no field name, SPEC.md A4); verify-record.py reads the edited text back
  through the common module (edit-failed).
- **Tests** import only the standard library (NFR1). Every adversarial-input
  test runs the script or module in a child process with a 20 second time
  limit and a 2 GiB address-space limit, one child at a time (NFR4; the
  existing BOUNDED_SECONDS / BOUNDED_MEMORY pattern of
  tests/test_tier_decide_record.py).

## Cross-task Design Decisions

### D1: One implementation task

The three scripts cannot load any feature-docs YAML without the common module
(fail closed), and tasks run fully in parallel, so a script task without the
module in its own worktree could not pass its existing tests. The module and
its three users are therefore one task (task0001). Later rework tasks that
touch these paths use the Shared Components contract above.

### D2: verify-record comparison is bounded by its inputs

`same` in verify-record.py stays a structural comparison. Both of its inputs
come from documents that passed the common node limit (the original through
the workflow read, the edited text through the read-back), and the comparison
walks the two sides in lockstep, so its work is bounded by MAX_NODES (FR12).
An over-limit document is refused by the read before any comparison.

### D3: collect-retrospect reports file keeps its own bound

The implementer-reports file is JSON, not an FR1 path. Its byte bound stays in
collect-retrospect.py under a name that refers to the reports file only, and no
YAML read uses it.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| task0001 is large (one module, three scripts, five test modules) | Medium | Medium | Acceptance criteria grouped per path; the bounded child-run helper of tests/test_tier_decide_record.py is the pattern for every adversarial test |
| Boundary documents (8 MiB, 100,000 nodes) parse slowly in pure-Python composition | Medium | Low | Accepted-boundary runs use a longer per-child timeout, as the existing at-limit tests do; children run one at a time |
| The tier.yaml read limit rises from 1 MiB to 8 MiB | Certain | Low | Decided by SPEC.md A1; RECORD_MAX_* still bound the record |
| An existing test reaches a tier.py internal that this task renames | Medium | Low | task0001 updates those test references in the same change |

## Open Questions

- None.
