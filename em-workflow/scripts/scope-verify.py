#!/usr/bin/env python3
"""Scope verification of one worker dispatch (em-workflow plugin, task0001 of
feature-docs/worker-scope-verify-script; FR1, FR2, FR3, FR5, FR8, NFR1-NFR3).

Replaces the orchestrator's prose procedure for layer 4 of the worker output
validation: the clean check, the pre-dispatch containment check and the
snapshot record before a dispatch (`snapshot`), and the change set and the
scope judgment after it (`compare`). The orchestrator -- never a worker --
runs this script. It judges and reports; it never changes the worktree:
violation removal, stale handling and every phase-state write stay with the
orchestrator.

CLI contract:
    python3 scope-verify.py snapshot --worktree P --write-policy J
    python3 scope-verify.py compare  --snapshot S --written-artifacts J2
  The two subcommands and their options are all there is: no help option, no
  other argument. A usage error is exit 2.

Input documents (UTF-8 JSON, each written by the orchestrator with its
file-writing tool to a location outside the worktree; no path taken from a
document is ever placed on a shell command line):
  P   the integration worktree root: it must be the top level of a git
      working tree. It is the project root of every path rule below.
  J   the write-policy document, an object with
        targets              the dispatch's `write_policy.targets` entries
                             verbatim: each an object with `path` (non-empty
                             string), `action` (`create`, `replace_own`,
                             `replace_authorized`, `extend_only`,
                             `regenerate`, `preserve` or
                             `amend_other_feature`) and, for `regenerate`, a
                             non-empty string `source`; other members are
                             carried and ignored; no path is repeated (two
                             spellings of one path count as a repeat); an
                             `extend_only` target is `design-system/
                             tokens.yaml` or `feature-docs/<feature>/TASK.md`
                             -- any other has no comparison rule and is an
                             input error
        allowed_write_roots  a list of strings
  S   the snapshot document: the whole stdout object `snapshot` printed,
      written unchanged (whitespace and key order do not matter).
  J2  the post-return document, written only after the worker has returned,
      an object with
        snapshot_digest         required, copied from `snapshot`'s stdout
        written_artifacts       required list copied verbatim from the worker
                                result: each element is a path string or an
                                object whose string `path` member is the
                                path; its other members are ignored
        other_feature_doc_fixes optional (create-plan only) list of objects
                                with a string `path`; other members ignored

Paths in every output are project-root-relative and `/`-separated, as git
reports them. A path that git reports and that is not valid UTF-8 is an
error (exit 2).

snapshot:
  Exit 0: stdout is one object with exactly two members, `snapshot` and
  `snapshot_digest`. `snapshot` is opaque to everyone but `compare`; it holds
    head                    the pinned HEAD SHA
    untracked               the untracked, not ignored paths (empty after a
                            passing clean check), ascending
    targets                 J's `targets` verbatim
    allowed_write_roots     J's roots verbatim
    worktree                the worktree root as a real path
    extend_only_baselines   one baseline per `extend_only` target, keyed by
                            the target path with empty and `.` segments
                            dropped; a baseline is an object with `rule`
                            (`yaml_key_paths` or `markdown_prefix`) and
                            `state`: `present`, `uncomparable` (a YAML
                            content that is not a map, holds an alias or a
                            merge key, does not parse or uses a key that is
                            not a string, an integer, a float, a boolean or
                            null -- a mapping, a sequence, a timestamp or a
                            binary used as a key; a Markdown content that is
                            not UTF-8) or `absent`. A present `yaml_key_paths`
                            baseline carries `entries`, ascending by key path
                            (compared level by level, a level by its type name
                            and then its value; a path sorts before its
                            extensions): `{path, map: true}` for a map value
                            and `{path, value}` for any other value. `path` is
                            the non-empty list of the key path's levels from
                            the root, each level `{type, value}`: `string`
                            (the text), `integer` (the number), `float` (the
                            Python `repr` text of the number), `boolean`
                            (true or false) or `null` (value null). Two key
                            paths are equal only when they have the same
                            number of levels and every level is equal in type
                            and value; levels are never joined into one string
                            (an empty-string key, a key holding `.`, the
                            integer key 1 and the string key "1" are each an
                            ordinary level of their own). Repeating one key in
                            a map keeps the last occurrence, as the loaded map
                            does. A present `markdown_prefix` baseline carries
                            `text`, the full text.
    ignore_rules            the rule sources of the pinned rule set that no
                            tracked file holds (see "Ignore rules" under
                            `compare`), each content base64 encoded and null
                            for a source that is absent: `untracked` (every
                            untracked ignore file effective at the snapshot,
                            path -> content), `repo_exclude` (the repository's
                            exclude file) and `global_excludes` (the
                            configured global excludes file)
  `snapshot_digest` is `sha256:` and 64 lowercase hex digits, the sha256 of the
  `snapshot` member serialized by Rule R1's normalization
  (`references/contracts/worker-envelope.md`: keys sorted, separators `,` and
  `:`, non-ASCII unescaped, UTF-8).
  Exit 1: refusal; stdout is one object `{refusals: [{path, reason}]}`
  ascending by path then reason, and nothing is cleaned. The clean check and
  the containment check both run before anything is printed, so the refusals of
  both kinds come together.
  The clean check refuses every path of a dirty worktree: staged changes,
  uncommitted changes of tracked paths and untracked paths that are not
  ignored. Ignored paths never count, except a path that an untracked ignore
  file hides: that file is no part of the pinned tree, so the path is refused
  as an `untracked-file`. The containment check refuses every
  target path and root, as given, that is empty or holds NUL, is absolute, has
  a `..` segment, has a symlink at the path or at any existing segment beneath
  the project root, resolves outside the project root, or collides only by
  case, at any of its segments, with an existing name or with another target
  or root (below); a target with no segment (`.`) is empty, a root `.` names
  the whole project root.
  A case collision is judged for every prefix of an entry's segments (its
  first segment, its first two segments, and so on up to the whole path). A
  prefix collides with an existing name when the directory that holds its last
  segment, in the working tree or in the pinned tree, has an entry whose name
  equals that segment under case folding but differs as given; this is the
  judgment `compare` applies to a changed path, and the two subcommands share
  one implementation of it. Two prefixes, taken from two entries, collide when
  they have the same number of segments, are equal under case folding and
  differ as given. Differently spelled forms of one path (empty and `.`
  segments) are one path.
  Refusal reasons:
    staged-change, uncommitted-change, untracked-file, unmerged-path
    invalid-path, absolute-path, parent-segment, symlink,
    outside-project-root, case-collision
  An entry with several faults is named once, with the first reason of the
  order `invalid-path`, `absolute-path`, `parent-segment`, `symlink`,
  `outside-project-root`, `case-collision`.

compare:
  Precondition: J2's `snapshot_digest` is present and well formed, and equals
  the digest of S's `snapshot` member computed the same way; otherwise exit 2
  with nothing on stdout.
  Exit 0 (no violation) or 1 (violations): stdout is one object
    ok            true exactly when `violations` is empty
    head_moved    true when the worktree's current HEAD differs from the
                  pinned SHA; HEAD movement never adds a change-set entry
    violations    `{path, reason, removal}`, one per path, ascending by path
    change_set    `{path, kind, blob_id, mode, file_type}`, ascending by path
  The change set holds every path whose index entry or working-tree state
  differs from the pinned tree (never the live HEAD), every new untracked path
  (see "Ignore rules") and every snapshot-untracked path now gone, except a
  candidate whose working-tree state equals its pinned state in content, mode
  and file type and whose index entry equals the pinned entry. Observed entry
  state of an entry:
    file_type  `file`, `symlink`, or `absent` (nothing at the path, an entry
               that is neither, or a symlink or non-directory at a parent
               segment)
    mode       `100755` for a regular file with the owner-execute bit,
               `100644` for any other regular file, `120000` for a symlink,
               null when absent
    blob_id    the git blob id of the file bytes, or of the link text for a
               symlink (the link is never followed), null when absent
    kind       `created` (absent from the pinned tree, present now: in the
               working tree or in the index), `deleted` (present in the pinned
               tree, absent from the working tree now; also a snapshot-
               untracked path now gone), `modified` (present in both, with a
               different working-tree state or index entry)
  Ignore rules. A path that an ignore rule hides is not in git's untracked
  listing, so a worker could hide a path it created by changing the rules. The
  untracked paths are therefore enumerated against two rule sets. Git's own
  matching decides whether a rule set ignores a path, so rule order, negation
  and the deepest ignore file winning follow git; the script matches no
  pattern itself.
    pinned rule set   the rules in effect when the snapshot was taken: the
                      per-directory ignore files of the pinned tree, the
                      untracked ignore files effective at the snapshot, the
                      repository's exclude file and the configured global
                      excludes file, as `snapshot` recorded them
    current rule set  the same kinds of source as they are on disk now
  An ignore file is a path whose final segment is `.gitignore`; while git's
  `core.ignorecase` is on the segment is compared case-insensitively. A rule
  source differs between the two sets when an ignore file is among the index
  or working-tree changes, an untracked ignore file is added, removed or
  rewritten, or the repository's exclude file or the global excludes file is
  rewritten. When no source differs the untracked paths are those git lists
  now, and nothing runs under the pinned rule set. When one differs:
    1. an untracked entry that is ignored now (a directory entry as git
       reports it, collapsed) and that the pinned set did not ignore is new:
       a directory entry is expanded and each path beneath it judged the same
       way, a nested repository is one path, without a trailing separator,
       and every new path is a candidate of kind `created`
    2. an untracked path that is not ignored now and that the pinned set
       ignored was exposed by the rule change and may predate the dispatch: it
       is a candidate of kind `created` whose removal is `retain` when it is a
       violation, as is a new index entry that the pinned set ignored
    3. a path ignored under both sets stays outside the change set
  The pinned set is judged by `git check-ignore` in a private temporary
  repository, outside the worktree, that holds copies of its sources; the
  directory is removed on every exit path.
  Every path of the change set and every declared path is judged. A declared
  path is a `written_artifacts` element, an absolute path being made relative
  only when its real path lies inside the project root; a declared path that
  is empty, holds NUL, has a `..` segment (after the drop of empty and `.`
  segments) or is absolute outside the root is a violation of its own. The
  changed set must equal the declared set. A path in `targets` is judged by
  its target even when it also lies inside an allowed root. A path present in
  the pinned tree must be a target, and `deleted` is never permitted;
  `replace_own`, `replace_authorized` permit `modified`; `preserve` and
  `create` permit nothing; `extend_only` is judged by its baseline;
  `regenerate` permits `modified` only when its `source` is in the change set;
  `amend_other_feature` permits `modified` without a file-type change, only
  when the path is listed in J2's `other_feature_doc_fixes`. A path absent from
  the pinned tree must be a `create` target or, when it is no target, lie
  strictly inside an allowed root by segment containment (a path equal to a
  root, or a sibling whose name extends the root's last segment, is not
  inside it; a root `.` contains every project-relative path). A symlink at
  any segment of a path, the final one included, is a violation. A path that
  differs only by case from a sibling name present in the worktree or in the
  pinned tree, at any of its segments, is a violation.
  `extend_only` judgment: YAML (`design-system/tokens.yaml`) -- every baseline
  key path (its levels, each equal in type and value) must still exist at the
  same position, so a key moved to another position is removed from its old
  one; a key path whose old value is not a map keeps an equal value (type
  included), a key path whose old value is a map still holds a map (new keys
  are allowed), and an uncomparable baseline or uncomparable new content makes
  any change a violation. Markdown
  (`feature-docs/<feature>/TASK.md`) -- the baseline text must be an exact
  prefix of the new content, and no line of the new content whose text holds an
  appended character may be an ATX heading line (up to three leading spaces,
  one to six `#`, then a space, a tab or the end of the line; lines end at LF,
  CRLF or CR).
  Violation reasons, one violation per path, the first that applies:
    a changed path     symlink-in-path, case-collision, then a scope reason
                       (not-a-target, deleted, action-forbids-change,
                       source-unchanged, not-in-other-feature-doc-fixes,
                       file-type-changed, extend-only-uncomparable,
                       extend-only-key-removed, extend-only-value-changed,
                       extend-only-prefix-changed,
                       extend-only-heading-appended, target-not-creatable,
                       outside-allowed-roots), then undeclared-change
    a declared path that did not change
                       symlink-in-path, case-collision, declared-unchanged
    a declared path that has no project-relative form
                       invalid-declared-path
  `removal` tells the orchestrator what to undo for one violation:
    tracked    the path exists in the pinned tree (restore index and working
               tree from the pinned blob)
    untracked  the path is absent from the pinned tree and from the index, and
               was not ignored under the pinned rule set (move it aside)
    staged     the path is absent from the pinned tree but has an index entry
               (remove the index entry, so that the index matches the pinned
               tree for the path, and move the working-tree file aside)
    retain     the path is absent from the pinned tree and was ignored under
               the pinned rule set, so it may predate the dispatch: nothing is
               moved, removed or restored for it, and the orchestrator lists
               it in its abort report
    none       nothing in the worktree to undo (a declared path that did not
               change, an invalid declared path, a deleted untracked path)
  When several apply the precedence is `retain`, then `staged`, then `tracked`
  or `untracked`.

Exit codes:
    0   success: snapshot passed, or compare found no violation
    1   snapshot refusal, or compare found violations
    2   usage error, invalid input, a document that cannot be read or parsed,
        a digest mismatch, a git failure or an unexpected failure; one
        `scope-verify: <reason>` line on stderr (a fixed text and the path
        concerned, never file content) and nothing on stdout

Isolation: standard library only, plus PyYAML for the `design-system/
tokens.yaml` comparison. The script reads the documents, the extend_only
targets and the metadata of the paths it judges, and starts git as an argument
list, never through a shell: every git command is a read-only query, runs with
optional locks disabled (no index refresh is written) and literal pathspecs,
and receives each path argument after `--`. Content hashing and blob-id
lookup run only for the candidate paths; no whole-index listing runs. While a
rule source differs, the ignore files of the pinned tree in the directories
above a judged path are read by name (`git ls-tree` with the ignore file names,
or with the directory while `core.ignorecase` is on, never a recursive
listing) and no other tracked path is listed or hashed. It moves no ref and
changes nothing in the worktree or the index; the only files it writes are the
copies of the pinned rule sources in the private temporary directory described
under "Ignore rules", which lies outside the worktree.

Observation cost (compare): the observed entry state of the candidate paths is
read in two passes. The inspection pass looks at every candidate with lstat
alone -- a symlink is never followed, no git process runs -- and sorts it into
a regular file, a symlink or an absent entry. The hashing pass then gives the
regular files their blob ids with `git hash-object --no-filters`, one git
process per chunk of at most HASH_CHUNK_SIZE paths (a module-level setting;
each path is one argument after `--`), so the number of hashing processes
grows with the number of chunks, not with the number of candidates. A symlink's
blob id is computed in the script from git's blob format (`blob <length>`, a
NUL byte, the link text) with the hash function of the repository's object
format, SHA-1 or SHA-256, read with `git rev-parse --show-object-format` at
most once per run; no hashing process runs for a symlink. An absent entry needs
no hashing. Every entry holds the value hashing each path with its own git
process gives. The ignore files among the tracked candidates are read in an
inspection and a hashing pass of their own before the other candidates, because
whether one of them changed decides whether a rule source differs (see "Ignore
rules" under `compare`); a run without such a candidate reads all its candidates
in one pair of passes.
"""

import argparse
import base64
import collections
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile

PROGRAM = "scope-verify"
IGNORE_FILE = ".gitignore"

ACTIONS = frozenset(
    {
        "create",
        "replace_own",
        "replace_authorized",
        "extend_only",
        "regenerate",
        "preserve",
        "amend_other_feature",
    }
)

YAML_RULE = "yaml_key_paths"
MARKDOWN_RULE = "markdown_prefix"

_DIGEST_RE = re.compile(r"sha256:[0-9a-f]{64}")
_SHA_RE = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
_ATX_HEADING_RE = re.compile(rb" {0,3}#{1,6}(?:[ \t]|$)")
_LINE_END_RE = re.compile(rb"\r\n|\r|\n")

_UNMERGED = frozenset({"DD", "AU", "UD", "UA", "DU", "AA", "UU"})
_GIT_ENV_DROP = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR",
    "GIT_NAMESPACE",
    "GIT_PREFIX",
)

Target = collections.namedtuple("Target", ["path", "action", "source"])
Policy = collections.namedtuple("Policy", ["entries", "targets", "roots"])
Raw = collections.namedtuple("Raw", ["src_mode", "dst_mode", "src_sha", "dst_sha"])
Observed = collections.namedtuple("Observed", ["file_type", "mode", "blob_id"])
Change = collections.namedtuple(
    "Change",
    ["path", "kind", "observed", "pinned", "indexed", "exposed"],
    defaults=(False, False),
)
# fold: git's case-insensitive mode is on; excludes: the global excludes file.
Settings = collections.namedtuple("Settings", ["fold", "excludes"])
# The recorded rule sources, decoded: the untracked ignore files effective at
# the snapshot (path -> bytes), the repository's exclude file and the global
# excludes file (bytes, or None when absent).
Rules = collections.namedtuple("Rules", ["untracked", "repo_exclude", "global_excludes"])

Inspected = collections.namedtuple("Inspected", ["file_type", "mode", "link_text"])

ABSENT = Observed("absent", None, None)
ABSENT_INSPECTED = Inspected("absent", None, None)

# The most regular-file paths one `git hash-object` process receives. Even
# paths of the longest length a platform accepts (4096 bytes) keep a chunk's
# command line a fraction of the argument limit. A module-level setting so that
# a test can lower it.
HASH_CHUNK_SIZE = 64

# `git rev-parse --show-object-format` name -> the hashlib name of its hash.
_OBJECT_HASHES = {"sha1": "sha1", "sha256": "sha256"}


class InputError(Exception):
    """Anything that ends the run with exit 2: a usage error, invalid input,
    a git failure. The message is fixed text plus the path concerned, never
    file content."""


# ------------------------------------------------------------------ git ----


def run_git(root, args, stdin=None, ok=(0,), literal=True, isolated=None):
    """Run one git command in `root` and return its stdout bytes. The command
    is an argument list, never a shell string. `literal=False` leaves literal
    pathspecs off, for `check-ignore`, which rejects the literal-pathspecs
    switch (it reads plain paths from stdin).

    `isolated` is None for a query of the worktree. For the private temporary
    repository that holds the copies of the pinned rule sources it is a
    mapping of configuration names to values: the run then reads neither the
    user's nor the system's git configuration and takes those values."""
    env = dict(os.environ)
    for name in _GIT_ENV_DROP:
        env.pop(name, None)
    env["GIT_OPTIONAL_LOCKS"] = "0"
    if literal:
        env["GIT_LITERAL_PATHSPECS"] = "1"
    else:
        env.pop("GIT_LITERAL_PATHSPECS", None)
    config = ["-c", "core.fsmonitor=false"]
    if isolated is not None:
        env["GIT_CONFIG_GLOBAL"] = os.devnull
        env["GIT_CONFIG_NOSYSTEM"] = "1"
        for name, value in isolated.items():
            config += ["-c", f"{name}={value}"]
    try:
        proc = subprocess.run(
            ["git", "-C", root, *config, *args],
            input=stdin,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            check=False,
        )
    except OSError:
        raise InputError("cannot run git") from None
    if proc.returncode not in ok:
        raise InputError(f"git {args[0]} failed with exit status {proc.returncode}")
    return proc.stdout


def _decode_path(raw):
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise InputError("git reported a path that is not valid UTF-8") from None


def _nul_items(data):
    return [item for item in data.split(b"\0") if item]


def _rev_parse_head(root):
    sha = run_git(root, ["rev-parse", "--verify", "HEAD"]).decode("ascii", "replace")
    sha = sha.strip()
    if not _SHA_RE.fullmatch(sha):
        raise InputError("git rev-parse did not report a commit id for HEAD")
    return sha


def _is_ignore_name(path, fold):
    """True when the final segment of `path` names a per-directory ignore
    file: `.gitignore`, compared case-insensitively while git's
    case-insensitive mode is on."""
    last = path.rsplit("/", 1)[-1]
    return last.casefold() == IGNORE_FILE if fold else last == IGNORE_FILE


def _config_flag(value):
    """git's reading of a boolean setting; a key without a value is true."""
    if value is None:
        return True
    text = value.strip().lower()
    if text in ("true", "yes", "on"):
        return True
    if text in ("false", "no", "off", ""):
        return False
    try:
        return int(text, 0) != 0
    except ValueError:
        return False


def _git_settings(root):
    """The two settings that shape ignore matching, as git reports them for
    the worktree: whether the case-insensitive mode is on, and the path of the
    global excludes file (the configured one, else git's default location;
    None when there is neither)."""
    fold = False
    configured = None
    for item in _nul_items(run_git(root, ["config", "-z", "--list"])):
        key, separator, value = item.partition(b"\n")
        name = key.decode("utf-8", "replace").lower()
        text = value.decode("utf-8", "replace") if separator else None
        if name == "core.ignorecase":
            fold = _config_flag(text)
        elif name == "core.excludesfile":
            configured = text or None
    if configured is not None:
        excludes = os.path.expanduser(configured)
        if not os.path.isabs(excludes):
            excludes = os.path.join(root, excludes)
        return Settings(fold, excludes)
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(
        os.path.expanduser("~"), ".config"
    )
    return Settings(fold, os.path.join(base, "git", "ignore") if os.path.isabs(base) else None)


def _read_source(path):
    """The bytes of a rule source file; None when git would read nothing from
    it (absent, a directory, not permitted)."""
    if path is None:
        return None
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except (FileNotFoundError, NotADirectoryError, IsADirectoryError, PermissionError):
        return None
    except OSError as exc:
        raise InputError(f"cannot read a rule source: {exc.strerror}") from None


def _read_ignore_file(root, path):
    """The bytes of the untracked ignore file at the project-relative path;
    None when it is not a regular file (git reads no symlink as an ignore
    file)."""
    full = os.path.join(root, *_parts(path))
    st = _lstat(full)
    if st is None or not stat.S_ISREG(st.st_mode):
        return None
    try:
        with open(full, "rb") as handle:
            return handle.read()
    except OSError as exc:
        raise InputError(f"cannot read an ignore file: {exc.strerror}") from None


def _repository_sources(root, settings):
    """(the repository's exclude file, the global excludes file) as bytes, or
    None for a file that is absent."""
    named = _decode_path(run_git(root, ["rev-parse", "--git-path", "info/exclude"]))
    exclude = os.path.join(root, named.rstrip("\n"))
    return _read_source(exclude), _read_source(settings.excludes)


def _untracked_listings(root):
    """(others, ignored): the entries git lists as untracked and not ignored,
    and as untracked and ignored with ignored directories collapsed. A
    directory entry (a collapsed ignored directory, a nested repository) ends
    with `/`."""
    others = [
        _decode_path(item)
        for item in _nul_items(
            run_git(root, ["ls-files", "--others", "--exclude-standard", "-z"])
        )
    ]
    ignored = [
        _decode_path(item)
        for item in _nul_items(
            run_git(
                root,
                [
                    "ls-files",
                    "--others",
                    "--ignored",
                    "--exclude-standard",
                    "--directory",
                    "-z",
                ],
            )
        )
    ]
    return others, ignored


def _check_ignore(root, paths):
    """path -> source for every given path that git ignores, `source` being
    the ignore file that holds the winning rule, as `git check-ignore -v`
    attributes it. A path matched by a negating pattern is not ignored and is
    left out. Each path is given as `./path`, so that a name such as
    `:(glob)x` is never read as pathspec magic."""
    if not paths:
        return {}
    stdin = b"".join(b"./" + p.encode("utf-8") + b"\0" for p in paths)
    data = run_git(
        root,
        ["check-ignore", "-v", "-z", "--stdin"],
        stdin=stdin,
        ok=(0, 1),
        literal=False,
    )
    fields = data.split(b"\0")
    if fields and fields[-1] == b"":
        fields.pop()
    if len(fields) % 4:
        raise InputError("git check-ignore reported an entry in an unknown form")
    result = {}
    for index in range(0, len(fields), 4):
        source = _decode_path(fields[index])
        pattern = _decode_path(fields[index + 2])
        path = _decode_path(fields[index + 3])
        if path.startswith("./"):
            path = path[2:]
        if not pattern.startswith("!"):
            result[path] = source
    return result


def _hidden_by_untracked_rules(root, fold):
    """Paths that an untracked ignore file hides from git's untracked listing.
    The clean check refuses them: such a file is not part of the pinned tree.
    Each ignored path is attributed to the ignore file that holds the winning
    rule, so a path that a tracked ignore file ignores is not named."""
    others, ignored = _untracked_listings(root)
    rule_files = {
        p for p in others + ignored if not p.endswith("/") and _is_ignore_name(p, fold)
    }
    found = set()
    if not rule_files:
        return found
    names = {p.casefold() for p in rule_files} if fold else rule_files

    def untracked_source(source):
        return (source.casefold() if fold else source) in names

    pending = list(ignored)
    expanded = False
    while pending:
        attributed = _check_ignore(root, pending)
        pending = []
        for path, source in attributed.items():
            if not untracked_source(source):
                continue
            if path.endswith("/"):
                if expanded:
                    continue
                listing = run_git(
                    root,
                    [
                        "ls-files",
                        "--others",
                        "--ignored",
                        "--exclude-standard",
                        "-z",
                        "--",
                        path,
                    ],
                )
                pending.extend(_decode_path(i) for i in _nul_items(listing))
            else:
                found.add(path)
        expanded = True
    return found


def _status_entries(root):
    """(XY, path) for every path `git status` reports: staged changes,
    uncommitted tracked changes, untracked paths that are not ignored, and
    paths hidden by an untracked ignore file."""
    data = run_git(
        root,
        [
            "status",
            "--porcelain=v1",
            "-z",
            "--untracked-files=all",
            "--no-renames",
        ],
    )
    entries = []
    for item in _nul_items(data):
        if len(item) < 4 or item[2:3] != b" ":
            raise InputError("git status reported an entry in an unknown form")
        entries.append((item[:2].decode("ascii", "replace"), _decode_path(item[3:])))
    known = {path for _, path in entries}
    hidden = _hidden_by_untracked_rules(root, _git_settings(root).fold)
    for path in sorted(hidden - known):
        entries.append(("??", path))
    return entries


def _diff_index(root, tree, cached):
    """path -> Raw for every path that differs between the tree and the index
    (`cached`) or between the tree and the working tree. Reads no content
    beyond what git itself compares."""
    args = ["diff-index", "--raw", "-z", "--no-renames", "--no-ext-diff"]
    if cached:
        args.append("--cached")
    args += [tree, "--"]
    items = _nul_items(run_git(root, args))
    result = {}
    index = 0
    while index < len(items):
        meta = items[index]
        if not meta.startswith(b":") or index + 1 >= len(items):
            raise InputError("git diff-index reported an entry in an unknown form")
        fields = meta[1:].split(b" ")
        if len(fields) < 5:
            raise InputError("git diff-index reported an entry in an unknown form")
        path = _decode_path(items[index + 1])
        result[path] = Raw(
            fields[0].decode("ascii"),
            fields[1].decode("ascii"),
            fields[2].decode("ascii"),
            fields[3].decode("ascii"),
        )
        index += 2
    return result


def _tree_names(root, tree, parts):
    """The names directly inside the directory `parts` of the pinned tree."""
    if parts:
        args = ["ls-tree", "-z", "--name-only", tree, "--", "/".join(parts) + "/"]
    else:
        args = ["ls-tree", "-z", "--name-only", tree]
    names = set()
    for item in _nul_items(run_git(root, args)):
        names.add(_decode_path(item).rsplit("/", 1)[-1])
    return names


# ---------------------------------------------------------- path helpers ----


def _parts(path):
    """The path's segments with empty and `.` segments dropped."""
    return [part for part in path.split("/") if part not in ("", ".")]


def _is_plain(path):
    """False for an empty path, an absolute path, a path holding NUL and a
    path with a `..` segment."""
    return bool(path) and not path.startswith("/") and "\0" not in path and (
        ".." not in path.split("/")
    )


def _identity(path):
    """The key two spellings of one path share; an unsafe path stands for
    itself."""
    return "/".join(_parts(path)) if _is_plain(path) else path


def _within(path, root):
    return path == root or path.startswith(root + os.sep)


def _lstat(full):
    """lstat, or None when nothing is there (or a parent is not a
    directory)."""
    try:
        return os.lstat(full)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as exc:
        raise InputError(f"cannot inspect a path: {exc.strerror}") from None


def _symlink_in_path(root, parts):
    """True when the root-relative path has a symlink at any existing
    segment, the final one included."""
    full = root
    for part in parts:
        full = os.path.join(full, part)
        st = _lstat(full)
        if st is None:
            return False
        if stat.S_ISLNK(st.st_mode):
            return True
    return False


class _Siblings:
    """The names that exist beside a path segment, read from the pinned tree
    and from the working tree. It is the one existing-name case-collision
    judgment of the script: `snapshot` applies it to the policy entries before
    the dispatch and `compare` to the changed paths after it."""

    def __init__(self, root, tree):
        self.root = root
        self.tree = tree
        self._names = {}

    def names(self, parts):
        """The names directly inside the directory `parts`, in the pinned
        tree or in the working tree."""
        key = tuple(parts)
        if key not in self._names:
            names = set(_tree_names(self.root, self.tree, parts))
            full = os.path.join(self.root, *parts)
            try:
                names.update(os.listdir(full))
            except (FileNotFoundError, NotADirectoryError):
                pass
            except OSError as exc:
                raise InputError(f"cannot list a directory: {exc.strerror}") from None
            self._names[key] = names
        return self._names[key]

    def case_collision(self, parts):
        """True when a segment of the path equals, under case folding but not
        as given, a name in the directory that holds it."""
        for index, segment in enumerate(parts):
            folded = segment.casefold()
            for name in self.names(parts[:index]):
                if name != segment and name.casefold() == folded:
                    return True
        return False


def _normalized_digest(value):
    text = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- input ----


def _reject_constant(name):
    raise ValueError(f"the constant {name} is not valid JSON")


def _read_document(path, what):
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except OSError as exc:
        raise InputError(
            f"cannot read the {what}: {path}: {exc.strerror}"
        ) from None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise InputError(f"the {what} is not valid UTF-8: {path}") from None
    try:
        document = json.loads(text, parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        raise InputError(f"the {what} is not valid JSON: {path}") from None
    if not isinstance(document, dict):
        raise InputError(f"the {what} must be a JSON object: {path}")
    return document


def _extend_only_rule(path):
    parts = _parts(path)
    if parts == ["design-system", "tokens.yaml"]:
        return YAML_RULE
    if (
        len(parts) == 3
        and parts[0] == "feature-docs"
        and parts[1] != ".."
        and parts[2] == "TASK.md"
    ):
        return MARKDOWN_RULE
    return None


def _parse_policy_members(targets, roots, where):
    """Validate `targets` and `allowed_write_roots`; returns a Policy."""
    if not isinstance(targets, list):
        raise InputError(f"{where}: targets must be a list")
    if not isinstance(roots, list) or not all(isinstance(r, str) for r in roots):
        raise InputError(f"{where}: allowed_write_roots must be a list of strings")
    parsed = []
    seen = set()
    for index, entry in enumerate(targets):
        label = f"{where}: targets[{index}]"
        if not isinstance(entry, dict):
            raise InputError(f"{label} must be an object")
        path = entry.get("path")
        if not isinstance(path, str) or not path:
            raise InputError(f"{label}.path must be a non-empty string")
        action = entry.get("action")
        if not isinstance(action, str) or action not in ACTIONS:
            raise InputError(f"{label}.action must be one of {sorted(ACTIONS)}")
        source = entry.get("source")
        if action == "regenerate":
            if not isinstance(source, str) or not source:
                raise InputError(f"{label}.source is required for regenerate")
        else:
            source = None
        key = _identity(path)
        if key in seen:
            raise InputError(f"{where}: targets repeat the path {path!r}")
        seen.add(key)
        if action == "extend_only" and _extend_only_rule(path) is None:
            raise InputError(
                f"{label}: no extend_only comparison rule for the path {path!r}"
            )
        parsed.append(Target(path, action, source))
    return Policy(list(targets), parsed, list(roots))


def read_policy(path):
    document = _read_document(path, "write-policy document")
    if "targets" not in document or "allowed_write_roots" not in document:
        raise InputError(
            f"the write-policy document needs targets and allowed_write_roots: {path}"
        )
    return _parse_policy_members(
        document["targets"], document["allowed_write_roots"], "the write-policy document"
    )


# --------------------------------------------------------- extend_only ----


def _load_yaml():
    try:
        import yaml  # noqa: PLC0415 -- only the tokens.yaml comparison needs it
    except ImportError:
        raise InputError(
            "PyYAML is required for the extend_only comparison of design-system/tokens.yaml"
        ) from None
    return yaml


def _alias_free(yaml, root):
    """True when no node object is reached twice (an alias) and no mapping key
    is `<<` (a merge key) anywhere under `root`."""
    seen = set()
    stack = [root]
    while stack:
        node = stack.pop()
        if id(node) in seen:
            return False
        seen.add(id(node))
        if isinstance(node, yaml.MappingNode):
            for key_node, value_node in node.value:
                if isinstance(key_node, yaml.ScalarNode) and key_node.value == "<<":
                    return False
                stack.append(key_node)
                stack.append(value_node)
        elif isinstance(node, yaml.SequenceNode):
            stack.extend(node.value)
    return True


def _canonical(value):
    """A JSON-safe, type-preserving form of a YAML value."""
    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return {"float": repr(value)}
    if isinstance(value, bytes):
        return {"binary": value.hex()}
    if isinstance(value, (list, tuple)):
        return [_canonical(item) for item in value]
    if isinstance(value, dict):
        pairs = [[_canonical(k), _canonical(v)] for k, v in value.items()]
        pairs.sort(key=lambda pair: json.dumps(pair, sort_keys=True))
        return {"map": pairs}
    if isinstance(value, (set, frozenset)):
        items = [_canonical(item) for item in value]
        items.sort(key=lambda item: json.dumps(item, sort_keys=True))
        return {"set": items}
    if hasattr(value, "isoformat"):
        return {"timestamp": value.isoformat()}
    return {"repr": repr(value)}


def _canonical_text(canonical):
    return json.dumps(canonical, sort_keys=True, separators=(",", ":"))


_MAP_TAG = "tag:yaml.org,2002:map"


def _key_level(yaml, constructor, key_node):
    """The level of a mapping key: a (type, value) pair that keeps the key's
    scalar type and value -- ("string", text), ("integer", number), ("float",
    repr text), ("boolean", flag) or ("null", None). None when the key is not
    a scalar of one of those five types (a mapping or a sequence used as a
    key, a timestamp, a binary)."""
    if not isinstance(key_node, yaml.ScalarNode):
        return None
    key = constructor.construct_object(key_node, deep=True)
    if key is None:
        return ("null", None)
    if isinstance(key, bool):
        return ("boolean", key)
    if isinstance(key, str):
        return ("string", key)
    if isinstance(key, int):
        return ("integer", key)
    if isinstance(key, float):
        return ("float", repr(key))
    return None


def _collect_key_paths(yaml, constructor, node, prefix, out):
    """Fill `out` with key path (a tuple of levels, one per key from the root)
    -> ("map", None) or ("value", canonical text), walking the composed
    mapping `node`. False when a key is not a scalar of the five level types.
    Levels are never joined: two keys are the same level only when they are
    equal in type and value. A key repeated in one map keeps its last
    occurrence, as the loaded map does."""
    last = {}
    for key_node, value_node in node.value:
        level = _key_level(yaml, constructor, key_node)
        if level is None:
            return False
        last[level] = value_node
    for level, value_node in last.items():
        path = prefix + (level,)
        if isinstance(value_node, yaml.MappingNode) and value_node.tag == _MAP_TAG:
            out[path] = ("map", None)
            if not _collect_key_paths(yaml, constructor, value_node, path, out):
                return False
        else:
            value = constructor.construct_object(value_node, deep=True)
            out[path] = ("value", _canonical_text(_canonical(value)))
    return True


def yaml_key_paths(data):
    """The comparable key paths of a YAML content: a dict of key path (a tuple
    of (type, value) levels) to ("map", None) or ("value", canonical text), or
    None when the content is uncomparable (not a map, an alias, a merge key,
    does not parse, or a key that is not a scalar of the five level types)."""
    yaml = _load_yaml()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    constructor = None
    try:
        node = yaml.compose(text, Loader=yaml.SafeLoader)
        if (
            node is None
            or not isinstance(node, yaml.MappingNode)
            or node.tag != _MAP_TAG
        ):
            return None
        if not _alias_free(yaml, node):
            return None
        document = yaml.safe_load(text)
        if not isinstance(document, dict):
            return None
        constructor = yaml.SafeLoader("")
        out = {}
        if not _collect_key_paths(yaml, constructor, node, (), out):
            return None
        return out
    except (yaml.YAMLError, RecursionError, ValueError, TypeError):
        return None
    finally:
        if constructor is not None:
            constructor.dispose()


def _read_regular_file(root, parts):
    """The bytes of the regular file at the path, None when nothing is there,
    False when the path is something else."""
    full = os.path.join(root, *parts)
    st = _lstat(full)
    if st is None:
        return None
    if not stat.S_ISREG(st.st_mode):
        return False
    try:
        with open(full, "rb") as handle:
            return handle.read()
    except OSError as exc:
        raise InputError(f"cannot read an extend_only target: {exc.strerror}") from None


def _make_baseline(rule, data):
    if data is None:
        return {"rule": rule, "state": "absent"}
    if data is False:
        return {"rule": rule, "state": "uncomparable"}
    if rule == YAML_RULE:
        keys = yaml_key_paths(data)
        if keys is None:
            return {"rule": rule, "state": "uncomparable"}
        entries = []
        for path in sorted(keys):
            kind, text = keys[path]
            levels = [{"type": type_, "value": value} for type_, value in path]
            if kind == "map":
                entries.append({"path": levels, "map": True})
            else:
                entries.append({"path": levels, "value": json.loads(text)})
        return {"rule": rule, "state": "present", "entries": entries}
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return {"rule": rule, "state": "uncomparable"}
    return {"rule": rule, "state": "present", "text": text}


def _level_from_json(level):
    """The (type, value) level of a baseline entry's path, None when the
    level is malformed."""
    if not isinstance(level, dict) or "value" not in level:
        return None
    type_, value = level.get("type"), level["value"]
    if type_ == "string" and isinstance(value, str):
        pass
    elif type_ == "integer" and isinstance(value, int) and not isinstance(value, bool):
        pass
    elif type_ == "float" and isinstance(value, str):
        pass
    elif type_ == "boolean" and isinstance(value, bool):
        pass
    elif type_ == "null" and value is None:
        pass
    else:
        return None
    return (type_, value)


def _path_from_json(levels):
    """The key path (a tuple of levels) of a baseline entry, None when the
    path is not a non-empty list of well-formed levels."""
    if not isinstance(levels, list) or not levels:
        return None
    path = tuple(_level_from_json(level) for level in levels)
    return None if None in path else path


def _check_baseline(path, rule, baseline):
    where = f"the snapshot document's baseline of {path!r}"
    if not isinstance(baseline, dict) or baseline.get("rule") != rule:
        raise InputError(f"{where} is malformed")
    state = baseline.get("state")
    if state not in ("present", "uncomparable", "absent"):
        raise InputError(f"{where} is malformed")
    if state == "present":
        if rule == YAML_RULE:
            entries = baseline.get("entries")
            if not isinstance(entries, list) or not all(
                isinstance(e, dict) and _path_from_json(e.get("path")) is not None
                for e in entries
            ):
                raise InputError(f"{where} is malformed")
        elif not isinstance(baseline.get("text"), str):
            raise InputError(f"{where} is malformed")


def _judge_yaml(baseline, data):
    if baseline["state"] != "present":
        return "extend-only-uncomparable"
    new = yaml_key_paths(data)
    if new is None:
        return "extend-only-uncomparable"
    entries = sorted(
        ((_path_from_json(e["path"]), e) for e in baseline["entries"]),
        key=lambda pair: pair[0],
    )
    for path, entry in entries:
        if path not in new:
            return "extend-only-key-removed"
        kind, text = new[path]
        if entry.get("map") is True:
            if kind != "map":
                return "extend-only-value-changed"
        elif kind != "value" or text != _canonical_text(entry.get("value")):
            return "extend-only-value-changed"
    return None


def _appended_heading(data, start):
    """True when a line of `data` whose text holds a byte at or after `start`
    is an ATX heading line."""
    size = len(data)
    pos = 0
    while pos <= size:
        match = _LINE_END_RE.search(data, pos)
        end = match.start() if match else size
        if max(pos, start) < end and _ATX_HEADING_RE.match(data[pos:end]):
            return True
        pos = match.end() if match else size + 1
    return False


def _judge_markdown(baseline, data):
    if baseline["state"] != "present":
        return "extend-only-uncomparable"
    old = baseline["text"].encode("utf-8")
    if not data.startswith(old):
        return "extend-only-prefix-changed"
    if _appended_heading(data, len(old)):
        return "extend-only-heading-appended"
    return None


# ------------------------------------------------------------- snapshot ----


def _resolve_worktree(path):
    if not path or "\0" in path:
        raise InputError("the worktree path is empty or holds NUL")
    real = os.path.realpath(path)
    if not os.path.isdir(real):
        raise InputError(f"the worktree is not a directory: {path}")
    try:
        top = run_git(real, ["rev-parse", "--show-toplevel"])
    except InputError:
        raise InputError(f"the worktree is not a git working tree: {path}") from None
    top = os.path.realpath(_decode_path(top).rstrip("\n"))
    if top != real:
        raise InputError(f"the worktree is not the root of a git working tree: {path}")
    return real


def _dirty_reason(code):
    if code == "??":
        return "untracked-file"
    if code in _UNMERGED:
        return "unmerged-path"
    if code[0] != " ":
        return "staged-change"
    return "uncommitted-change"


def _entry_fault(root, raw, is_target):
    """(reason, parts): the first fault of one target or root as given, or
    None for the reason; `parts` is None when the entry has no usable form."""
    if not raw or "\0" in raw:
        return "invalid-path", None
    if raw.startswith("/"):
        return "absolute-path", None
    if ".." in raw.split("/"):
        return "parent-segment", None
    parts = _parts(raw)
    if is_target and not parts:
        return "invalid-path", None
    if _symlink_in_path(root, parts):
        return "symlink", parts
    resolved = os.path.realpath(os.path.join(root, *parts))
    if not _within(resolved, root):
        return "outside-project-root", parts
    return None, parts


def _folded(parts):
    return tuple(part.casefold() for part in parts)


def containment_refusals(root, policy, tree):
    """The (entry as given, reason) refusals of every target and root; `tree`
    is the pinned tree whose names a segment is compared with."""
    entries = [(t.path, True) for t in policy.targets]
    entries += [(r, False) for r in policy.roots]
    faults = []
    # Every prefix of every entry with a usable form, under its case folding:
    # two spellings under one folding are a case collision between entries.
    prefixes = collections.defaultdict(set)
    for raw, is_target in entries:
        reason, parts = _entry_fault(root, raw, is_target)
        faults.append((raw, reason, parts))
        if parts is not None:
            for size in range(1, len(parts) + 1):
                prefix = tuple(parts[:size])
                prefixes[_folded(prefix)].add(prefix)
    siblings = _Siblings(root, tree)
    refusals = set()
    for raw, reason, parts in faults:
        if reason is None and parts is not None:
            collides = any(
                len(prefixes[_folded(parts[:size])]) > 1
                for size in range(1, len(parts) + 1)
            )
            if collides or siblings.case_collision(parts):
                reason = "case-collision"
        if reason is not None:
            refusals.add((raw, reason))
    return refusals


def _path_digest(full):
    """None when nothing is there, `symlink`, `dir`, or the sha256 of a
    regular file's bytes."""
    st = _lstat(full)
    if st is None:
        return None
    if stat.S_ISLNK(st.st_mode):
        return "symlink"
    if not stat.S_ISREG(st.st_mode):
        return "dir" if stat.S_ISDIR(st.st_mode) else "other"
    try:
        with open(full, "rb") as handle:
            return hashlib.sha256(handle.read()).hexdigest()
    except OSError as exc:
        raise InputError(f"cannot read a git control file: {exc.strerror}") from None


def _git_binding(root):
    """The git-directory binding of the worktree: what `{root}/.git` is, the
    git and common directories, and the control files of each directory that
    lies inside the worktree (a worker may write there)."""
    dot_git = os.path.join(root, ".git")
    st = _lstat(dot_git)
    if st is None or stat.S_ISLNK(st.st_mode):
        raise InputError("the worktree's .git is missing or a symlink")
    if stat.S_ISREG(st.st_mode):
        entry = {"kind": "gitfile", "sha256": _path_digest(dot_git)}
    elif stat.S_ISDIR(st.st_mode):
        entry = {"kind": "dir"}
    else:
        raise InputError("the worktree's .git is neither a file nor a directory")
    dirs = []
    for flag in ("--absolute-git-dir", "--git-common-dir"):
        out = _decode_path(run_git(root, ["rev-parse", flag])).rstrip("\n")
        dirs.append(os.path.realpath(os.path.join(root, out)))
    entry["git_dir"], entry["common_dir"] = dirs
    controls = {}
    for directory in sorted(set(dirs)):
        if not _within(directory, root):
            continue
        files = {
            name: _path_digest(os.path.join(directory, name))
            for name in ("config", "config.worktree", "info/exclude", "info/attributes")
        }
        hooks = os.path.join(directory, "hooks")
        listing = {}
        try:
            names = sorted(os.listdir(hooks))
        except (FileNotFoundError, NotADirectoryError):
            names = []
        except OSError as exc:
            raise InputError(f"cannot list a directory: {exc.strerror}") from None
        for name in names:
            listing[name] = _path_digest(os.path.join(hooks, name))
        files["hooks"] = listing
        controls[directory] = files
    entry["controls"] = controls
    return entry


def _verify_git_binding(root, expected):
    """Fail closed when the git-directory binding no longer matches."""
    dot_git = os.path.join(root, ".git")
    st = _lstat(dot_git)
    if st is None or stat.S_ISLNK(st.st_mode):
        raise InputError("the worktree's git directory binding changed")
    if stat.S_ISREG(st.st_mode):
        if expected.get("kind") != "gitfile" or _path_digest(dot_git) != expected.get("sha256"):
            raise InputError("the worktree's git directory binding changed")
    if _git_binding(root) != expected:
        raise InputError("the worktree's git directory binding changed")


def _encode(data):
    return None if data is None else base64.b64encode(data).decode("ascii")


def _decode(text, where):
    if text is None:
        return None
    if not isinstance(text, str):
        raise InputError(f"the snapshot document's {where} is malformed")
    try:
        return base64.b64decode(text.encode("ascii"), validate=True)
    except ValueError:
        raise InputError(f"the snapshot document's {where} is malformed") from None


def _record_rules(root):
    """The rule sources of the pinned rule set that no tracked file holds: the
    untracked ignore files effective at the snapshot (an ignore file git lists
    as untracked and ignored, outside every ignored directory), the
    repository's exclude file and the configured global excludes file. Each
    content is base64 text, null for a source that is absent."""
    settings = _git_settings(root)
    others, ignored = _untracked_listings(root)
    untracked = {}
    for entry in others + ignored:
        if entry.endswith("/") or not _is_ignore_name(entry, settings.fold):
            continue
        data = _read_ignore_file(root, entry)
        if data is not None:
            untracked[entry] = _encode(data)
    repo_exclude, global_excludes = _repository_sources(root, settings)
    return {
        "untracked": untracked,
        "repo_exclude": _encode(repo_exclude),
        "global_excludes": _encode(global_excludes),
    }


def _read_rules(body):
    rules = body.get("ignore_rules")
    if not isinstance(rules, dict):
        raise InputError("the snapshot document's ignore_rules is not an object")
    untracked = rules.get("untracked")
    if not isinstance(untracked, dict):
        raise InputError("the snapshot document's ignore_rules.untracked is not an object")
    return Rules(
        {
            path: _decode(text, "ignore_rules.untracked")
            for path, text in untracked.items()
        },
        _decode(rules.get("repo_exclude"), "ignore_rules.repo_exclude"),
        _decode(rules.get("global_excludes"), "ignore_rules.global_excludes"),
    )


def snapshot(worktree, policy_path):
    policy = read_policy(policy_path)
    root = _resolve_worktree(worktree)

    refusals = set()
    untracked = []
    for code, path in _status_entries(root):
        if code == "??":
            untracked.append(path)
        refusals.add((path, _dirty_reason(code)))
    head = _rev_parse_head(root)
    refusals |= containment_refusals(root, policy, head)
    if refusals:
        listing = [{"path": p, "reason": r} for p, r in sorted(refusals)]
        return 1, {"refusals": listing}

    baselines = {}
    for target in policy.targets:
        if target.action == "extend_only":
            rule = _extend_only_rule(target.path)
            parts = _parts(target.path)
            baselines["/".join(parts)] = _make_baseline(
                rule, _read_regular_file(root, parts)
            )
    body = {
        "head": head,
        "untracked": sorted(untracked),
        "targets": policy.entries,
        "allowed_write_roots": policy.roots,
        "worktree": root,
        "extend_only_baselines": baselines,
        "ignore_rules": _record_rules(root),
        "git_binding": _git_binding(root),
    }
    return 0, {"snapshot": body, "snapshot_digest": _normalized_digest(body)}


# -------------------------------------------------------------- compare ----


def _read_snapshot_body(body):
    if not isinstance(body, dict):
        raise InputError("the snapshot document has no snapshot object")
    head = body.get("head")
    if not isinstance(head, str) or not _SHA_RE.fullmatch(head):
        raise InputError("the snapshot document's head is not a commit id")
    untracked = body.get("untracked")
    if not isinstance(untracked, list) or not all(isinstance(p, str) for p in untracked):
        raise InputError("the snapshot document's untracked is not a list of strings")
    policy = _parse_policy_members(
        body.get("targets"), body.get("allowed_write_roots"), "the snapshot document"
    )
    worktree = body.get("worktree")
    if not isinstance(worktree, str) or not os.path.isabs(worktree):
        raise InputError("the snapshot document's worktree is not an absolute path")
    baselines = body.get("extend_only_baselines")
    if not isinstance(baselines, dict):
        raise InputError("the snapshot document's extend_only_baselines is not an object")
    for target in policy.targets:
        if target.action == "extend_only":
            key = "/".join(_parts(target.path))
            if key not in baselines:
                raise InputError(f"the snapshot document has no baseline of {target.path!r}")
            _check_baseline(key, _extend_only_rule(target.path), baselines[key])
    return head, set(untracked), policy, worktree, baselines, _read_rules(body)


def _read_artifacts(document, path):
    written = document.get("written_artifacts")
    if written is None:
        written = []
    if not isinstance(written, list):
        raise InputError(f"the written-artifacts document needs a written_artifacts list: {path}")
    declared = []
    for index, element in enumerate(written):
        if isinstance(element, dict):
            element = element.get("path")
        if not isinstance(element, str):
            raise InputError(
                f"written_artifacts[{index}] is neither a path string nor an object with a string path"
            )
        declared.append(element)
    fixes = []
    if document.get("other_feature_doc_fixes") is not None:
        listed = document["other_feature_doc_fixes"]
        if not isinstance(listed, list):
            raise InputError("other_feature_doc_fixes must be a list")
        for index, element in enumerate(listed):
            fix_path = element.get("path") if isinstance(element, dict) else None
            if not isinstance(fix_path, str):
                raise InputError(f"other_feature_doc_fixes[{index}] needs a string path")
            fixes.append(fix_path)
    return declared, fixes


def _normalize_declared(raw, root):
    """The project-root-relative form of a declared path, or None when the
    path is empty, holds NUL, has a `..` segment or is absolute outside the
    root."""
    if not raw or "\0" in raw:
        return None
    if raw.startswith("/"):
        real = os.path.realpath(raw)
        if real == root or not _within(real, root):
            return None
        raw = real[len(root) + 1 :]
    segments = raw.split("/")
    if ".." in segments:
        return None
    parts = [part for part in segments if part not in ("", ".")]
    return "/".join(parts) if parts else None


def _inspect(root, path):
    """The inspection pass for one candidate path: what is at the path, as git
    sees it, found with lstat alone (a symlink is never followed) and without
    hashing. A symlink or a non-directory at a parent segment means nothing is
    at the path."""
    segments = path.split("/")
    full = root
    for part in segments[:-1]:
        full = os.path.join(full, part)
        st = _lstat(full)
        if st is None or not stat.S_ISDIR(st.st_mode):
            return ABSENT_INSPECTED
    full = os.path.join(full, segments[-1])
    st = _lstat(full)
    if st is None:
        return ABSENT_INSPECTED
    if stat.S_ISLNK(st.st_mode):
        return Inspected("symlink", "120000", os.readlink(os.fsencode(full)))
    if stat.S_ISREG(st.st_mode):
        mode = "100755" if st.st_mode & stat.S_IXUSR else "100644"
        return Inspected("file", mode, None)
    return ABSENT_INSPECTED


def _hash_regular_files(root, paths):
    """path -> blob id for regular files, from git's content hashing: one git
    process per chunk of at most HASH_CHUNK_SIZE paths, each path one argument
    after `--`, no filters."""
    blobs = {}
    size = HASH_CHUNK_SIZE
    for start in range(0, len(paths), size):
        chunk = paths[start : start + size]
        out = run_git(root, ["hash-object", "--no-filters", "--", *chunk])
        ids = out.decode("ascii").split()
        if len(ids) != len(chunk):
            raise InputError("git hash-object reported an unexpected number of blob ids")
        blobs.update(zip(chunk, ids))
    return blobs


def _object_hash_name(root):
    """The name of the hash function the repository's object format uses."""
    out = run_git(root, ["rev-parse", "--show-object-format"])
    name = out.decode("ascii", "replace").strip()
    if name not in _OBJECT_HASHES:
        raise InputError("git reported an unknown object format")
    return _OBJECT_HASHES[name]


def _blob_id(hash_name, data):
    """The git blob id of `data`: the hash of `blob <length>`, a NUL byte and
    the content."""
    digest = hashlib.new(hash_name)
    digest.update(b"blob %d\0" % len(data))
    digest.update(data)
    return digest.hexdigest()


def _observe_all(root, paths):
    """path -> Observed for every candidate path. An inspection pass sorts the
    paths into regular files, symlinks and absent entries; a hashing pass then
    gives the regular files their blob ids in chunks; a symlink's blob id is
    computed here, so no git process runs for it, and an absent entry needs no
    hashing. A symlink or a non-directory at a parent segment means nothing is
    at the path, as git sees it."""
    inspected = {path: _inspect(root, path) for path in paths}
    blobs = _hash_regular_files(
        root, [path for path in paths if inspected[path].file_type == "file"]
    )
    hash_name = None
    observed = {}
    for path in paths:
        item = inspected[path]
        if item.file_type == "file":
            observed[path] = Observed("file", item.mode, blobs[path])
        elif item.file_type == "symlink":
            if hash_name is None:
                hash_name = _object_hash_name(root)
            observed[path] = Observed(
                "symlink", item.mode, _blob_id(hash_name, item.link_text)
            )
        else:
            observed[path] = ABSENT
    return observed


def _nonregular_present(root, path):
    """True when an entry exists at path that is neither a regular file nor a
    symlink (a directory such as a nested repository, a FIFO, a socket), with
    only real directories at the parent segments."""
    segments = path.split("/")
    full = root
    for part in segments[:-1]:
        full = os.path.join(full, part)
        st = _lstat(full)
        if st is None or not stat.S_ISDIR(st.st_mode):
            return False
    st = _lstat(os.path.join(full, segments[-1]))
    if st is None:
        return False
    return not (stat.S_ISLNK(st.st_mode) or stat.S_ISREG(st.st_mode))


def _read_blobs(root, shas):
    """sha -> content for each blob id, read with one `git cat-file --batch`."""
    unique = sorted(set(shas))
    if not unique:
        return {}
    for sha in unique:
        if not _SHA_RE.fullmatch(sha):
            raise InputError("git reported an object id in an unknown form")
    out = run_git(
        root,
        ["cat-file", "--batch"],
        stdin=b"".join(sha.encode("ascii") + b"\n" for sha in unique),
    )
    blobs = {}
    pos = 0
    for sha in unique:
        end = out.find(b"\n", pos)
        header = out[pos:end].split(b" ") if end >= 0 else []
        if len(header) != 3 or header[0] != sha.encode("ascii") or header[1] != b"blob":
            raise InputError("git cat-file reported an object in an unknown form")
        size = int(header[2])
        start = end + 1
        blobs[sha] = out[start : start + size]
        pos = start + size + 1
    return blobs


def _write_file(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(data)


class _PinnedRules:
    """Judges paths against the pinned rule set: the ignore rules in effect
    when the snapshot was taken. Git does the matching, so rule order,
    negation and the deepest ignore file winning follow git; the script
    matches no pattern itself. The sources -- the per-directory ignore files
    of the pinned tree, the untracked ignore files recorded at the snapshot,
    the repository's exclude file and the global excludes file as recorded --
    are copied into a private temporary repository outside the worktree, and
    `git check-ignore` runs there. The directory is created at the first
    judgment and removed when the object is left, on every exit path."""

    def __init__(self, root, pinned, rules, fold):
        self.root = root
        self.pinned = pinned
        self.rules = rules
        self.fold = fold
        self._recorded = {}
        for path, data in sorted(rules.untracked.items()):
            if _is_ignore_name(path, fold):
                self._recorded.setdefault(path.rpartition("/")[0], data)
        self._tmp = None
        self._work = None
        self._config = None
        self._ready = set()

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        if self._tmp is not None:
            self._tmp.cleanup()
            self._tmp = None
        return False

    def _start(self):
        if self._work is not None:
            return
        parent = os.path.realpath(tempfile.gettempdir())
        if _within(parent, self.root):
            raise InputError("the temporary directory lies inside the worktree")
        self._tmp = tempfile.TemporaryDirectory(prefix="scope-verify-", dir=parent)
        base = os.path.realpath(self._tmp.name)
        work = os.path.join(base, "worktree")
        global_file = os.path.join(base, "global-excludes")
        os.mkdir(work)
        self._config = {
            "core.ignoreCase": "true" if self.fold else "false",
            "core.excludesFile": global_file,
        }
        run_git(work, ["init", "-q", "--template="], isolated=self._config)
        _write_file(
            os.path.join(work, ".git", "info", "exclude"), self.rules.repo_exclude or b""
        )
        if self.rules.global_excludes is not None:
            _write_file(global_file, self.rules.global_excludes)
        self._work = work

    def _tree_entries(self, specs):
        """(path, mode, type, blob id) of every entry `git ls-tree` reports
        in the pinned tree for the given pathspecs (the root level for None)."""
        chunks = [None] if specs is None else [specs[i : i + 200] for i in range(0, len(specs), 200)]
        entries = []
        for chunk in chunks:
            args = ["ls-tree", "-z", self.pinned]
            if chunk is not None:
                args += ["--", *chunk]
            for item in _nul_items(run_git(self.root, args)):
                meta, tab, name = item.partition(b"\t")
                fields = meta.split(b" ")
                if not tab or len(fields) != 3:
                    raise InputError("git ls-tree reported an entry in an unknown form")
                entries.append(
                    (
                        _decode_path(name),
                        fields[0].decode("ascii"),
                        fields[1].decode("ascii"),
                        fields[2].decode("ascii"),
                    )
                )
        return entries

    def _pinned_blobs(self, directories):
        """directory -> blob id of the ignore file the pinned tree holds in it.
        Only the ignore files of the given directories are looked at: by name
        when git's case-insensitive mode is off, else through a one-level
        listing of each directory."""
        if not self.fold:
            specs = [(d + "/" if d else "") + IGNORE_FILE for d in directories]
            entries = self._tree_entries(specs)
        else:
            entries = self._tree_entries(None) if "" in directories else []
            entries += self._tree_entries([d + "/" for d in directories if d])
        chosen = {}
        for path, mode, kind, sha in sorted(entries):
            if kind != "blob" or mode not in ("100644", "100755"):
                continue  # git reads no symlink as an ignore file
            if _is_ignore_name(path, self.fold):
                chosen.setdefault(path.rpartition("/")[0], sha)
        return chosen

    def _prepare(self, directories):
        todo = sorted(d for d in directories if d not in self._ready)
        if not todo:
            return
        chosen = self._pinned_blobs(todo)
        blobs = _read_blobs(self.root, chosen.values())
        for directory in todo:
            data = blobs[chosen[directory]] if directory in chosen else None
            if data is None:
                data = self._recorded.get(directory)
            if data is not None:
                parts = directory.split("/") if directory else []
                _write_file(os.path.join(self._work, *parts, IGNORE_FILE), data)
            self._ready.add(directory)

    def ignored(self, entries):
        """The entries the pinned rule set ignores. An entry ending with `/`
        is a directory, any other a file; a path beneath an ignored directory
        is ignored."""
        wanted = list(dict.fromkeys(entries))
        if not wanted:
            return set()
        self._start()
        paths = {entry: entry.rstrip("/") for entry in wanted}
        directories = set()
        for path in paths.values():
            parts = path.split("/")[:-1]
            directories.update("/".join(parts[:n]) for n in range(len(parts) + 1))
        self._prepare(directories)
        for entry in wanted:
            if entry.endswith("/"):
                os.makedirs(os.path.join(self._work, *paths[entry].split("/")), exist_ok=True)
        # `./` keeps a name such as `:(glob)x` from being read as pathspec magic.
        data = run_git(
            self._work,
            ["check-ignore", "-z", "--stdin", "--no-index"],
            stdin=b"".join(b"./" + path.encode("utf-8") + b"\0" for path in paths.values()),
            ok=(0, 1),
            literal=False,
            isolated=self._config,
        )
        hits = set()
        for item in _nul_items(data):
            text = _decode_path(item)
            hits.add(text[2:] if text.startswith("./") else text)
        return {entry for entry in wanted if paths[entry] in hits}


def _untracked_ignore_files_differ(root, rules, fold, entries):
    """True when the untracked ignore files now (every regular file named as
    an ignore file among the untracked entries, ignored ones included) are not
    those recorded at the snapshot, by path or by content."""
    current = {}
    for entry in entries:
        if entry.endswith("/") or not _is_ignore_name(entry, fold):
            continue
        data = _read_ignore_file(root, entry)
        if data is not None:
            current[entry] = data
    return current != rules.untracked


def _enumerate_under_rule_change(root, pinned, rules, fold, others, ignored, indexed_new):
    """(created, exposed) when a rule source differs between the pinned and
    the current rule set.

    `created`: the untracked paths that the pinned rule set did not ignore --
    every untracked path that is not ignored now and every path that is
    ignored now (a directory git reports collapsed is expanded, and so is each
    directory beneath it) but was not ignored before. A nested repository is
    one path, without a trailing separator. `exposed`: the paths that the
    pinned rule set ignored and that the current one does not (so that git
    lists them now), and the new index entries that the pinned set ignored;
    they may predate the dispatch. A path ignored under both sets is in
    neither."""
    created = set()
    exposed = set()
    with _PinnedRules(root, pinned, rules, fold) as pinned_rules:
        staged = []
        for path in sorted(indexed_new):
            st = _lstat(os.path.join(root, *path.split("/")))
            staged.append(path + "/" if st is not None and stat.S_ISDIR(st.st_mode) else path)
        hit = pinned_rules.ignored(list(others) + staged)
        for entry in others:
            (exposed if entry in hit else created).add(entry.rstrip("/"))
        exposed.update(entry.rstrip("/") for entry in staged if entry in hit)
        work = list(ignored)
        seen = set()
        while work:
            hit = pinned_rules.ignored(work)
            following = []
            for entry in work:
                if entry in hit or entry in seen:
                    continue
                seen.add(entry)
                if not entry.endswith("/"):
                    created.add(entry)
                    continue
                listing = [
                    _decode_path(item)
                    for item in _nul_items(
                        run_git(
                            root,
                            [
                                "ls-files",
                                "--others",
                                "--ignored",
                                "--exclude-standard",
                                "-z",
                                "--",
                                entry,
                            ],
                        )
                    )
                ]
                if entry in listing:
                    created.add(entry.rstrip("/"))  # a nested repository
                else:
                    following.extend(listing)
            work = following
    return created, exposed


def _compute_changes(root, pinned, snap_untracked, rules):
    snap_untracked = {p.rstrip("/") for p in snap_untracked}
    settings = _git_settings(root)
    fold = settings.fold
    cached = _diff_index(root, pinned, cached=True)
    in_tree = _diff_index(root, pinned, cached=False)
    tracked = sorted(set(cached) | set(in_tree))
    observed = {}

    def observe(paths):
        fresh = sorted({path for path in paths if path not in observed})
        observed.update(_observe_all(root, fresh))

    def classify(path):
        """The Change of a candidate path, None when the path is not a
        change. Its observed entry state must have been read with `observe`."""
        raw = cached.get(path) or in_tree.get(path)
        pinned_entry = None
        if raw is not None and raw.src_mode.strip("0"):
            pinned_entry = (raw.src_mode, raw.src_sha)
        if path in cached:
            idx = cached[path]
            index_entry = (idx.dst_mode, idx.dst_sha) if idx.dst_mode.strip("0") else None
        else:
            index_entry = pinned_entry
        indexed = pinned_entry is None and index_entry is not None
        entry = observed[path]
        present = entry.file_type != "absent"
        if not present and _nonregular_present(root, path):
            kind = "modified" if pinned_entry is not None else "created"
            return Change(path, kind, entry, pinned_entry, indexed)
        if pinned_entry is not None:
            if not present:
                kind = "deleted"
            elif (entry.mode, entry.blob_id) == pinned_entry and index_entry == pinned_entry:
                return None  # touched only: same content, mode, type and index entry
            else:
                kind = "modified"
        elif present or index_entry is not None:
            kind = "created"
        elif path in snap_untracked:
            kind = "deleted"
        else:
            return None
        return Change(path, kind, entry, pinned_entry, indexed)

    # A tracked ignore file that changed is a rule source that differs; reading
    # it needs the observed state of the ignore files among the candidates.
    ignore_files = [path for path in tracked if _is_ignore_name(path, fold)]
    observe(ignore_files)
    others, ignored = _untracked_listings(root)
    plain = {entry.rstrip("/") for entry in others}
    exposed = set()
    if (
        any(classify(path) is not None for path in ignore_files)
        or _untracked_ignore_files_differ(root, rules, fold, others + ignored)
        or _repository_sources(root, settings) != (rules.repo_exclude, rules.global_excludes)
    ):
        indexed_new = {
            path
            for path, raw in cached.items()
            if not raw.src_mode.strip("0") and raw.dst_mode.strip("0")
        }
        created, exposed = _enumerate_under_rule_change(
            root, pinned, rules, fold, others, ignored, indexed_new
        )
        untracked = created | (exposed & plain)
    else:
        untracked = plain
    candidates = set(tracked)
    candidates |= untracked - snap_untracked
    candidates |= snap_untracked - untracked
    observe(candidates)
    changes = []
    for path in sorted(candidates):
        change = classify(path)
        if change is None:
            continue
        if path in exposed and change.pinned is None and change.kind == "created":
            change = change._replace(exposed=True)
        changes.append(change)
    return changes


def _pinned_file_type(pinned_entry):
    mode = pinned_entry[0]
    if mode == "120000":
        return "symlink"
    if mode in ("100644", "100755"):
        return "file"
    return "other"


class _Judge:
    def __init__(self, root, pinned, policy, baselines, declared, fixes, changed):
        self.root = root
        self.pinned = pinned
        self.baselines = baselines
        self.declared = declared
        self.fixes = fixes
        self.changed = changed
        self.targets = {
            "/".join(_parts(t.path)): t for t in policy.targets
        }
        self.roots = [tuple(_parts(r)) for r in policy.roots]
        self.siblings = _Siblings(root, pinned)

    def inside_a_root(self, path):
        parts = path.split("/")
        for root in self.roots:
            if not root:
                return True
            if len(parts) > len(root) and tuple(parts[: len(root)]) == root:
                return True
        return False

    def path_fault(self, path):
        """symlink-in-path or case-collision for one path, else None."""
        parts = path.split("/")
        if _symlink_in_path(self.root, parts):
            return "symlink-in-path"
        if self.siblings.case_collision(parts):
            return "case-collision"
        return None

    def judge_change(self, change):
        path = change.path
        fault = self.path_fault(path)
        if fault is not None:
            return fault
        if change.observed.file_type == "absent" and _nonregular_present(self.root, path):
            return "non-regular-entry"
        target = self.targets.get(path)
        if change.pinned is not None:
            reason = self._judge_existing(change, target)
        else:
            reason = self._judge_absent(change, target)
        if reason is not None:
            return reason
        if path not in self.declared:
            return "undeclared-change"
        return None

    def _judge_absent(self, change, target):
        if change.kind == "deleted":
            return "deleted"
        if target is not None:
            return None if target.action == "create" else "target-not-creatable"
        return None if self.inside_a_root(change.path) else "outside-allowed-roots"

    def _judge_existing(self, change, target):
        if target is None:
            return "not-a-target"
        if change.kind == "deleted":
            return "deleted"
        action = target.action
        if action in ("replace_own", "replace_authorized"):
            return None
        if action in ("preserve", "create"):
            return "action-forbids-change"
        if action == "regenerate":
            source = "/".join(_parts(target.source))
            return None if source in self.changed else "source-unchanged"
        if action == "amend_other_feature":
            if change.path not in self.fixes:
                return "not-in-other-feature-doc-fixes"
            if change.observed.file_type != _pinned_file_type(change.pinned):
                return "file-type-changed"
            return None
        return self._judge_extend_only(change)

    def _judge_extend_only(self, change):
        baseline = self.baselines[change.path]
        data = _read_regular_file(self.root, change.path.split("/"))
        if not isinstance(data, bytes):
            return "extend-only-uncomparable"
        if baseline["rule"] == YAML_RULE:
            return _judge_yaml(baseline, data)
        return _judge_markdown(baseline, data)


def _removal(change):
    """What the orchestrator must undo for a violation of this change; the
    precedence is `retain`, `staged`, then `tracked` or `untracked`."""
    if change.exposed:
        return "retain"
    if change.pinned is not None:
        return "tracked"
    if change.kind == "created":
        return "staged" if change.indexed else "untracked"
    return "none"


def compare(snapshot_path, artifacts_path):
    sdoc = _read_document(snapshot_path, "snapshot document")
    adoc = _read_document(artifacts_path, "written-artifacts document")
    digest = adoc.get("snapshot_digest")
    if not isinstance(digest, str) or not _DIGEST_RE.fullmatch(digest):
        raise InputError(
            f"the written-artifacts document needs a well-formed snapshot_digest: {artifacts_path}"
        )
    body = sdoc.get("snapshot")
    if not isinstance(body, dict):
        raise InputError(f"the snapshot document has no snapshot object: {snapshot_path}")
    if _normalized_digest(body) != digest:
        raise InputError(
            "the snapshot digest does not match the written-artifacts document's snapshot_digest"
        )
    pinned, snap_untracked, policy, worktree, baselines, rules = _read_snapshot_body(body)
    declared_raw, fixes_raw = _read_artifacts(adoc, artifacts_path)

    if not os.path.isdir(worktree):
        raise InputError(f"the snapshot's worktree is not a directory: {worktree}")
    root = os.path.realpath(worktree)

    binding = body.get("git_binding")
    if binding is not None:
        if not isinstance(binding, dict):
            raise InputError("the snapshot document's git_binding is malformed")
        _verify_git_binding(root, binding)

    head_now = _rev_parse_head(root)
    changes = _compute_changes(root, pinned, snap_untracked, rules)

    invalid = set()
    declared = set()
    for raw in declared_raw:
        normalized = _normalize_declared(raw, root)
        if normalized is None:
            invalid.add(raw)
        else:
            declared.add(normalized)
    fixes = {n for n in (_normalize_declared(p, root) for p in fixes_raw) if n}

    norm_baselines = {
        "/".join(_parts(t.path)): baselines["/".join(_parts(t.path))]
        for t in policy.targets
        if t.action == "extend_only"
    }
    changed_paths = {c.path for c in changes}
    judge = _Judge(root, pinned, policy, norm_baselines, declared, fixes, changed_paths)

    violations = {}
    for change in changes:
        reason = judge.judge_change(change)
        if reason is None:
            continue
        violations[change.path] = (reason, _removal(change))
    for path in sorted(declared - changed_paths):
        violations[path] = (judge.path_fault(path) or "declared-unchanged", "none")
    for raw in invalid:
        violations[raw] = ("invalid-declared-path", "none")

    change_set = [
        {
            "path": c.path,
            "kind": c.kind,
            "blob_id": c.observed.blob_id,
            "mode": c.observed.mode,
            "file_type": c.observed.file_type,
        }
        for c in changes
    ]
    result = {
        "ok": not violations,
        "head_moved": head_now != pinned,
        "violations": [
            {"path": p, "reason": violations[p][0], "removal": violations[p][1]}
            for p in sorted(violations)
        ],
        "change_set": sorted(change_set, key=lambda e: e["path"]),
    }
    return (0 if result["ok"] else 1), result


# ------------------------------------------------------------------ CLI ----


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise InputError(f"usage error: {message}")


def _build_parser():
    parser = _Parser(prog="scope-verify.py", add_help=False, allow_abbrev=False)
    commands = parser.add_subparsers(
        dest="command", parser_class=_Parser, required=True
    )
    snap = commands.add_parser("snapshot", add_help=False, allow_abbrev=False)
    snap.add_argument("--worktree", required=True)
    snap.add_argument("--write-policy", required=True)
    comp = commands.add_parser("compare", add_help=False, allow_abbrev=False)
    comp.add_argument("--snapshot", required=True)
    comp.add_argument("--written-artifacts", required=True)
    return parser


def _fail(message):
    sys.stderr.write(f"{PROGRAM}: {message}\n")
    sys.stderr.flush()


def main(argv=None):
    """Run the CLI; `argv` excludes the program name. Returns the exit code."""
    if argv is None:
        argv = sys.argv[1:]
    try:
        args = _build_parser().parse_args(argv)
        if args.command == "snapshot":
            code, result = snapshot(args.worktree, args.write_policy)
        else:
            code, result = compare(args.snapshot, args.written_artifacts)
        output = (
            json.dumps(
                result,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            )
            + "\n"
        ).encode("utf-8")
        sys.stdout.buffer.write(output)
        sys.stdout.buffer.flush()
        return code
    except InputError as exc:
        _fail(str(exc))
        return 2
    except Exception as exc:  # noqa: BLE001 -- last-resort exit-2 safety net
        _fail(f"unexpected failure: {type(exc).__name__}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
