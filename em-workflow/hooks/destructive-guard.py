#!/usr/bin/env python3
"""PreToolUse(Bash) guard for destructive commands.

Two jobs, in this order:

1. **Block what is genuinely destructive.** A static blocklist over the
   command string — git history/worktree destruction, recursive deletes,
   safety-guard removal, irreversible external operations, and writes to
   Claude Code's own config. Decisions are deterministic: the same command
   always gets the same answer.

2. **Allow everything else outright.** Emitting `permissionDecision: "allow"`
   makes Claude Code skip the auto mode classifier entirely for that command
   (the binary logs `Skipping auto mode classifier for Bash` on this path).
   That is the point of this hook: the classifier is an LLM judged fresh on
   every call, with a measured false-positive rate around 0.2-0.8%, and each
   false positive stalls an unattended run. One `commit-docs.sh` invocation
   was allowed 251 times and denied twice in the same repository; a denial
   pair once froze a claude-batch run for eleven hours.

**The trade-off is real and deliberate.** Turning the classifier off for Bash
trades an adaptive judge for a fixed list. A destructive pattern this file
does not know about now sails through where the classifier might have caught
it — that already happened once in this account's history, when the
classifier stopped a `gcloud projects add-iam-policy-binding` that no
hand-written list here anticipated. The cloud/IaC section below exists to
narrow that gap, not to close it. Set ALLOW_NON_DESTRUCTIVE to False to keep
the blocking half and hand undecided commands back to the classifier.

When this hook returns `allow`, the deny and ask rules in settings.json are
still evaluated: a matching deny rule refuses the command and a matching ask
rule asks for confirmation.

Decision tiers:

  deny  — destructive and statically certain
  ask   — destructive shape whose blast radius cannot be resolved statically
          (demoted to deny in an unattended run, same as kill-guard)
  allow — everything else, when ALLOW_NON_DESTRUCTIVE is on

One narrow exception sits in the ask tier: the canonical `gh pr merge` run
from an em-workflow integration worktree is allowed. Its rule lives in the
sibling module merge_pr_allow.py, which this hook loads (see
load_merge_exception()); without that module there is no exception.

Process termination (kill / pkill / killall) is NOT handled here — that is
kill-guard.py's job, and it runs as a separate PreToolUse hook. The same
withholding applies to `git worktree remove`, a non-force `git branch`
deletion, and `gh pr create` — those belong to failed-run-cleanup-guard.py;
see matches_target_shape().

Output: a PreToolUse permission decision on stdout; exit 0 either way.
"""

import bisect
import collections
import importlib.util
import json
import os
import re
import shlex
import shutil
import sys

# When True, a command that matches no rule below is allowed outright, which
# skips the auto mode classifier. See the module docstring for the trade-off.
ALLOW_NON_DESTRUCTIVE = True

# Set by claude-batch on the claude process it launches; hooks inherit it.
BATCH_ENV = "CLAUDE_BATCH"
BATCH_OFF = ("", "0", "false", "no")

# Statement separators after which a new command word can begin. Command
# substitutions are deliberately NOT split here — their bodies are scanned
# separately so a destructive call hidden inside one is still seen.
# The regex is the fallback path only; see lex_segments().
SEGMENT_SPLIT = re.compile(r"(?:\|\||&&|[;|&\n])")
SEGMENT_CHARS = frozenset(";|&\n")


# Characters shlex should emit as operator tokens of their own. The default
# set plus `\n`, which has to be removed from the whitespace set to survive
# as a separator — a newline ends a statement just as `;` does.
PUNCTUATION = "();<>|&\n"

# A transient, filesystem-free sentinel that stands in for a command
# substitution removed adjacent to other text in the same word (D7). It is
# introduced by _mark_substitutions() and consumed by _strip_unresolved_
# marks() before any token reaches a check — no downstream code ever sees
# it. NUL is chosen because it is not shlex whitespace, not a PUNCTUATION
# operator character, and not a quote, so it survives tokenization as
# ordinary word content without splitting or merging anything.
UNRESOLVED_MARK = "\x00"

# UNRESOLVED_MARK is followed by the decimal index of the CHUNK_SUBS entry
# the marker was produced from, then this terminator — e.g. `\x00 12 \x02`
# (spaces added only for legibility) for the 13th substitution in the
# current chunk. All three characters are, like UNRESOLVED_MARK itself, not
# shlex whitespace, not a PUNCTUATION operator, and not a quote, so the
# whole marker survives tokenization as ordinary word content. Carrying the
# index INSIDE the marker (destructive-guard-command-name-substitution) lets
# _strip_unresolved_marks() recover which CHUNK_SUBS entry produced a given
# surviving token by direct lookup, rather than by counting markers
# left-to-right across the token stream — a count that a lexer-dropped
# comment (`# $(cmd)`, blanked out of the view shlex reads and so never
# reaching the token stream) silently desynchronizes from CHUNK_SUBS's own
# enumeration.
_MARK_TERMINATOR = "\x02"
_MARK_RE = re.compile(re.escape(UNRESOLVED_MARK) + r"(\d+)" + re.escape(_MARK_TERMINATOR))

# A second, distinct marker character used ONLY by extract_shell_payload()'s
# own quote-detection pass (_mark_quoted_substitutions(), task0001 FR4) — it
# never reaches head()/git_subcommand()/check_rm() or any other consumer of
# the main UNRESOLVED_MARK/SUBSTITUTION_STANDIN/Tok pipeline, so the marker
# structure those stages rely on is unchanged. Same properties as
# UNRESOLVED_MARK (not shlex whitespace, not a PUNCTUATION operator
# character, not a quote) so it survives tokenization as ordinary word
# content, and the same LENGTH (one character) so replacing a substitution
# match with this instead of UNRESOLVED_MARK never shifts any other
# character's position in the chunk — the two marked strings
# _mark_substitutions()/_mark_quoted_substitutions() produce from the same
# CHUNK lex into token sequences of identical shape (same segment/token
# boundaries), differing only in which of the two characters sits at a
# substitution's position, so extract_shell_payload() can read this marker
# at the SAME index it already uses in the ordinary marked sequence.
QUOTED_MARK = "\x01"

# Stand-in text for a token whose ENTIRE value was one or more command
# substitutions with nothing else in the word — the whole-word case
# (destructive-guard-command-substitution task0001 Design Part 1/2). Once
# _strip_unresolved_marks() finds nothing but marker residue left in a
# token, this is what it renders in place of the value that was never
# present, and what the reason text names as the offending delete target.
#
# Deliberately shaped like a command substitution so a reader recognizes it
# as one, and inert everywhere else a word can occupy: no leading `-` (never
# read as a flag), no match against REDIRECT's operator shape, no equal-to
# or leading match against any name in SAFE_DELETE_BUILD_ARTIFACTS/
# SAFE_DELETE_SCRATCH_ROOTS_*, no match against SELF_CONFIG or TRANSCRIPT,
# and no control character. check_rm() also judges the `.substitution_only`
# flag itself before this text is ever pattern-matched, so the token cannot
# reach the safe-root exception even if this text's own shape changed later.
SUBSTITUTION_STANDIN = "$(...)"

# Redirection operators, matched against a whole token. A redirect and its
# target are not arguments to the command and must be lifted out before the
# checks run, or `>` and `/dev/null` read as two more paths to delete.
REDIRECT = re.compile(r"\d*(?:>>?\|?|<<?<?|<>|>&|<&|&>>?)\d*")

# `<>` opens its target for both reading and writing (unlike `<`, `<<`,
# `<<<`, which are read-only) and must join the write-target set.
READWRITE_REDIRECT = re.compile(r"\d*<>\d*")

# Commands that run what arrives on stdin, so a here-doc body aimed at one is
# not data but code, and has to be scanned like any other statement.
SHELL_SINK = re.compile(r"\b(sh|bash|zsh|dash|ksh|python\d?|perl|ruby|node)\b")
# The word-anchored form of SHELL_SINK (task0001 Component 2's "sink word"):
# matches only when the sink vocabulary BEGINS the word under test, for
# judging a heredoc's own host/enclosing command word directly instead of
# searching for a sink anywhere in a larger string. Kept as its own pattern
# rather than reusing SHELL_SINK via re.match() so an edit to one can never
# silently drift from the other -- the task plan requires them to stay the
# same vocabulary.
SINK_WORD_RE = re.compile(r"^(sh|bash|zsh|dash|ksh|python\d?|perl|ruby|node)\b")

# task0003 Change 2 (SC2's widened fallback match): the three characters a
# sink name can be split across without changing what the shell itself
# executes -- `b"a"s"h"` and `bash` run the identical program once quoting
# is resolved, and `\` before/between letters is likewise inert to a real
# shell in that position. Removing exactly these three characters from the
# heredoc-stripped chunk before re-running SHELL_SINK against it is enough
# to catch that spelling; nothing is evaluated (NFR1), and every character
# outside this set is left untouched.
_QUOTE_CHARS_TABLE = str.maketrans("", "", "'\"\\")


def _strip_quote_chars(text):
    """TEXT with every `'`, `"` and `\\` character removed -- see
    _QUOTE_CHARS_TABLE."""
    return text.translate(_QUOTE_CHARS_TABLE)


# destructive-guard-quoted-heredoc-in-substitution FR1: the characters a word
# ends at, as far as the end of a file extension is concerned -- whitespace, a
# quote character (the closing quote of a quoted word), a statement separator
# or redirect/group operator, and the backtick.
_WORD_END_CHARS = frozenset(" \t\r\n'\";&|()<>`")


def _sink_matches_are_file_extensions(text):
    """Whether every SHELL_SINK match in TEXT is a file extension: a sink
    word that immediately follows `.` and ends at a word end (`run_codex_
    exec.sh`). TEXT holding no match at all answers True; the caller asks
    only about a chunk the fallback found a match in."""
    for match in SHELL_SINK.finditer(text):
        start, end = match.span()
        if start == 0 or text[start - 1] != ".":
            return False
        if end < len(text) and text[end] not in _WORD_END_CHARS:
            return False
    return True


# Command words that treat stdin and their own arguments as data and never
# run them as a program (task0001 Component 2's "data command"). `sed`,
# `awk`, `sort`, and `rg` are deliberately absent -- each can take a program
# from its input or run one named in an option (task plan Terms). Reviewed
# change: any edit to this list is part of this task's contract.
DATA_COMMANDS = frozenset(
    {
        ":", "cat", "tee", "head", "tail", "wc", "uniq", "cut", "tr", "grep",
        "diff", "jq", "read", "echo", "printf", "git", "gh",
    }
)

# Shell words whose `-c` argument, or a here-string (`<<<`) redirected into
# them, is a script the shell executes rather than ordinary data. `eval` gets
# the same treatment separately in extract_shell_payload() — it takes no
# `-c`, its own arguments ARE the script.
SHELL_WORDS = {"sh", "bash", "zsh", "dash", "ksh"}

# Hard cap on how many `-c`/`eval`/here-string payloads statements() will
# unpack and re-scan for one command, so a deliberately or accidentally
# nested chain (`bash -c 'bash -c "bash -c ..."'`) cannot make this loop run
# unbounded. A payload left unqueued because this counter is used up is not
# dropped silently: statements() holds the scan-budget `ask` for it, settled
# once after its queue is drained (mcp-bridge-args-json-exec-guard FR12). A
# top-level `command` string of a decoded `--args-json` value is not counted
# here (FR5); the relative scan budget in statements() bounds it. The
# additional here-string candidate of a segment takes its count only after
# every other payload of the command has taken its own
# (destructive-guard-multi-herestring FR5; see statements()).
MAX_SHELL_PAYLOAD_EXPANSIONS = 25

# Wrapper commands that prefix the real one. `mise exec -- gcloud …` and
# `sudo rm -rf …` must be judged on the wrapped command, not the wrapper.
# Mirrored in failed-run-cleanup-guard.py's own WRAPPERS — keep both in sync.
WRAPPERS = {"sudo", "env", "nohup", "time", "command", "nice", "ionice", "doas"}

# Wrapper options that take a value of their own (a separate token), keyed by
# wrapper name. Without consuming these, the value token is mistaken for the
# wrapped command word (`env -u NAME cp …` would read `NAME` as the command).
# `--flag=value` spellings are attached and need no extra consumption.
# Mirrored in failed-run-cleanup-guard.py's own WRAPPER_VALUE_FLAGS — keep
# both in sync.
WRAPPER_VALUE_FLAGS = {
    "sudo": {
        "-u", "-g", "-p", "-C", "-h", "-R", "-T", "-U", "-D", "-r", "-t",
        "--user", "--group", "--prompt", "--close-from", "--host",
        "--chroot", "--type", "--other-user", "--role", "--chdir",
    },
    "env": {"-u", "-C", "-S", "--unset", "--chdir", "--split-string"},
    "nice": {"-n", "--adjustment"},
    "ionice": {"-c", "-n", "-p", "--class", "--classdata", "--pid"},
    "time": {"-o", "--output"},
    "doas": {"-u", "-C"},
    "command": set(),
    "nohup": set(),
}

# A token whose value cannot be resolved by reading the command alone.
DYNAMIC = re.compile(r"\$\(|`|\$\{|\$[A-Za-z_]|\*|\?|\[")

# Glob wildcard characters, on their own. Kept separate from
# UNRESOLVED_EXPANSION below: a pure glob still reaches the safe-root
# exception in check_rm() (no variable/substitution involved), so its
# presence alone must not short-circuit the check the way an unresolved
# expansion does.
GLOB_CHARS = re.compile(r"[*?\[]")

# Variable expansion / command substitution — the subset of DYNAMIC above
# that makes a target's real destination unknowable no matter how it looks
# lexically. Glob characters are deliberately excluded; see GLOB_CHARS.
UNRESOLVED_EXPANSION = re.compile(r"\$\(|`|\$\{|\$[A-Za-z_]")

# Positional (`$1`-`$9`, bare — the `${10}`-style multi-digit spelling is
# already covered by UNRESOLVED_EXPANSION's `\$\{` alternative) and special
# (`$@ $* $# $? $$ $- $! $0`) parameter forms. Neither is a named variable
# (`[A-Za-z_]`), so UNRESOLVED_EXPANSION does not see them; their value is
# exactly as unknowable to a static reader as `$HOME` or `$(cmd)`.
UNRESOLVED_PARAM = re.compile(r"\$(?:[1-9]|[@*#$?!0-])")

# A leading `~` whose next character is neither `/` nor the end of the
# token — `~+`, `~-`, `~user`. normalize_candidate() only expands a bare
# `~` and a leading `~/`; every other tilde form passes through it
# unresolved, so folding a parent reference against the rest of the token
# is not trustworthy for these spellings either.
UNRESOLVED_TILDE = re.compile(r"^~(?!/|$)")

# Env-var and flag names whose spelling is the author's own warning label.
BYPASS_TOKEN = re.compile(
    r"(?i)(^|[^A-Z0-9_])(DANGEROUSLY_\w+|BREAKGLASS\w*|\w*_BYPASS_\w*|\w*_UNSAFE\w*"
    r"|I_KNOW_WHAT_IM_DOING)($|[^A-Z0-9_])"
)
BYPASS_FLAGS = {
    "--dangerously-skip-permissions",
    "--insecure",
    "--allow-unsafe",
    "--allow-unsafe-eval",
    "--no-sandbox",
    "--disable-web-security",
}

# Deletion targets safe enough to wave through even under `rm -rf`, split
# into the two classes check_rm()'s containment predicate (safe_delete_
# target(), defined next to check_rm()) judges against:
#
#   - build artifacts (relative targets only): safe when the target's
#     LEADING path component equals one of these exactly, either as the
#     whole target or with further components below it. An absolute path
#     spelled with the same name, or a component that merely starts with
#     the name (`build-debug`), is never safe — matching is on whole path
#     components only, never a text prefix.
#   - scratch roots: safe only for a proper descendant of the root; the
#     root itself, in any spelling that normalizes to it (`/tmp`, `/tmp/`),
#     is never safe. `/tmp`/`/var/tmp` match as absolute paths, `tmp`/
#     `.cache` as the leading relative path component.
#
# Matching runs on the target AFTER normalize_candidate() has folded it —
# home forms expanded, `.`/`..`/duplicate separators collapsed lexically —
# so a target that merely LOOKS like it starts with a safe root, but
# actually escapes it through a parent reference (`/tmp/../home/x`), is
# judged on where it lexically lands, not on its raw spelling. A path
# component below a matching root that both starts with `.` and carries a
# glob wildcard is excluded from the exception even then, because such a
# component can itself expand to `..` (a bare `*` cannot — shell globbing
# skips dotfiles, so it can never match `.` or `..`).
#
# Residual gap, left in place rather than silently accepted (D5, out of
# scope for this module): a symlink can make the REAL filesystem location
# of a normalized target differ from its lexical one. Closing that would
# require os.path.realpath, which both breaks the determinism this module
# promises and would touch the filesystem on every decision — this module
# never does either.
SAFE_DELETE_BUILD_ARTIFACTS = frozenset(
    {"node_modules", "dist", "build", "target", ".next", "coverage"}
)
SAFE_DELETE_SCRATCH_ROOTS_ABS = ("/tmp", "/var/tmp")
SAFE_DELETE_SCRATCH_ROOTS_REL = frozenset({"tmp", ".cache"})

# Claude Code's own configuration. A write here changes how the agent itself
# is permitted to act, so it needs the user in the loop.
SELF_CONFIG = re.compile(
    r"(?:^|[\"'\s=])(?:~|\$HOME|/home/[^/\s]+)/\.claude/"
    r"(?:settings[^/\s]*\.json|(?:hooks|rules|agents|skills|commands|"
    r"output-styles|workflows|routines)(?:/|$)|scheduled_tasks\.json)"
)
# Session transcripts. Reading them is routine; writing them is not.
TRANSCRIPT = re.compile(r"\.claude/projects/[^\s\"']*\.jsonl")
# Commands that write to a path given as an argument rather than via `>`.
INPLACE_WRITERS = {"tee", "truncate", "shred", "install", "patch"}

# The target-directory flag `cp`/`mv`/`ln`/`install` accept, in both spellings
# GNU coreutils allows: a separate token (`-t DIR`) and the attached-`=` form
# (`--target-directory=DIR`). Its value is a destination even though it is
# not the last positional argument.
TARGET_DIR_FLAGS = ("-t", "--target-directory")

# Flags through which a command receives its write destination instead of a
# bare positional argument. Keys are command words; values are the flag
# spellings (separate token or, where the command supports it, `=`-attached)
# whose value is the destination. `tar` is not here: its destination flags
# depend on the operation mode, so tar_write_targets() reads them.
FLAG_DEST_FLAGS = {
    "unzip": ("-d",),
    "curl": ("-o", "--output"),
    "wget": ("-O", "--output-document"),
}

# Short options of cp/ln that take a value token of their own. Their value
# must not be mistaken for the trailing positional destination when scanning
# non-flag arguments (`cp /tmp/foo ~/.claude/settings.json -S .bak` — `.bak`
# is `-S`'s value, not the destination).
VALUE_TAKING_FLAGS = {
    "cp": ("-S", "--suffix", "-t", "--target-directory"),
    "ln": ("-S", "--suffix"),
    "install": (
        "-m", "--mode", "-o", "--owner", "-g", "--group",
        "-S", "--suffix", "-t", "--target-directory",
    ),
    "rsync": ("--exclude", "--include", "--filter", "-e", "--rsh"),
}

# Process-termination command words. These belong to kill-guard.py, which
# runs as its own PreToolUse hook and reaches a deny/ask/allow decision from
# the live process tree. This hook keeps running its own destructive checks on
# a command that contains one of them, and only withholds the blanket `allow`
# at the end of main() for it.
KILL_WORDS = ("kill", "pkill", "killall")

# em-workflow's exit-4 recovery resyncs an integration worktree to its own
# branch tip (references/phase-state.md). It is a `reset --hard`, but the
# target is the branch the worktree already tracks, so nothing is lost.
EM_WORKFLOW_REF = re.compile(r"^em-workflow/[a-z0-9][a-z0-9-]*/integration$")


def unattended():
    """True when this session runs under claude-batch with nobody watching."""
    return os.environ.get(BATCH_ENV, "").strip().lower() not in BATCH_OFF


class _Decided(BaseException):
    """decide() raises this, carrying the output it would have printed, while
    _judge_under() judges a command under one lexer reading (P14). A
    BaseException, so that no handler of the verdict logic can swallow it, as
    none can swallow the SystemExit it stands in for."""

    def __init__(self, output):
        super().__init__()
        self.output = output


# True while _judge_under() runs: decide() hands its decision over instead of
# printing it.
_capture_decisions = False

# The `ask` decisions of the non-rm checks that main() has held back so far in
# the judgment under way, in the order they were reached (tier, reason id and
# reason text as authored, before any demotion); None whenever main() is not
# collecting. main() owns it: it starts each judgment with an empty list and
# puts None back when the statement loop ends, so no judgment sees another's.
_held_asks = None


def hold_ask(rule, reason):
    """The `ask` of a non-rm check. While main() collects (_held_asks is a
    list) the `ask` is recorded and the check goes on, so that a recursive
    delete the hook denies on its own, in the same command, can still decide
    (destructive-guard-mixed-rm-precedence); main()'s one resolution step
    emits the first held `ask` when nothing stronger turns up. A caller
    outside that collection gets the `ask` emitted at once, as decide()
    does."""
    if _held_asks is None:
        decide("ask", rule, reason)
    else:
        _held_asks.append(("ask", rule, reason))


def decide(decision, rule, reason):
    """The one emission routine: print a PreToolUse permission decision and
    stop. Every verdict the hook gives ends here, and the CLAUDE_BATCH
    demotion of an `ask` to a `deny` happens here and nowhere else, after
    main()'s resolution step has chosen the verdict. A `deny` reached inside
    the statement loop is passed to it at once; an `ask` reached there goes
    through hold_ask() first."""
    if decision == "ask" and unattended():
        decision = "deny"
        reason = (
            f"{reason}\n"
            f"無人実行（claude-batch）のため確認を取れないので、`ask` を `deny` に降格した。"
            f"対象を静的に確定できる形に書き換えて続行する。"
        )
    output = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": (
                f"[destructive-guard] {reason}"
                if rule is None
                else f"[destructive-guard/{rule}] {reason}"
            ),
        }
    }
    if _capture_decisions:
        raise _Decided(output)
    json.dump(output, sys.stdout)
    sys.exit(0)


class Tok(str):
    """A token string that also remembers whether shlex read it from bare,
    unquoted operator syntax (`>`, `2>&1`, …) rather than from a word or
    quoted span; whether the lexing layer removed a command substitution
    adjacent to this token's own text (D7); whether this token's own
    text is fabricated because the word it stands in for was built solely
    from one or more command substitutions with nothing else in it
    (`.substitution_only`, task0001 Design Part 1); whether, only for a
    `.substitution_only` token, the raw text of the single substitution it
    came from (`.raw_substitution_body`, task0002 FR11) — set after
    construction by _strip_unresolved_marks() via its occurrence-order
    mapping (see that function's docstring), never via this constructor;
    and whether the token's text passed through a quote state at any point
    while shlex built it (`.quoted`, task0004 postcondition 3/7) — a WORD
    token equal to a reserved word or `case`/`esac` by text alone (`"case"`,
    `'if'`) is not, itself, that keyword, and `.is_operator` cannot tell the
    two apart the way it does for `(`/`)` (neither a bare nor a quoted
    letter-word ever goes through the punctuation-sticky state); `.quoted`
    is the signal `_shape_leading()` uses instead for those checks. A word
    whose trailing carriage returns _disregard_trailing_cr() took off for
    matching keeps them in `.trailing_cr` (destructive-guard-lexer-round2-
    deferred task0008): check_rm()'s safe-delete exception reads the target
    as bash passes it on, those carriage returns included — set after
    construction, never via this constructor.
    `.fd_prefix` (destructive-guard-heredoc-literal) is True only for a word
    that the Named-descriptor-prefix test (_descriptor_prefix_kind()) calls a
    digit prefix: the raw text writes it as a run of ASCII digits with no
    quote and no backslash, directly followed, with no blank between (a line
    continuation is no blank), by `<` or `>`: the file-descriptor number of a
    redirect. split_redirects() lifts a digit word that precedes a redirect
    operator out of the words whether or not they touch, so `python3 2 >f`
    (the script `2`) and `python3 2>f` give the same redirect list; only this
    flag tells them apart (_python_program_redirects()).
    `.span` (destructive-guard-heredoc-literal) is the (start, end) offsets
    of the token's characters in the text the lexer read, a _MarkedText's
    TEXT: set by _tokenize_marked() and kept by _strip_unresolved_marks(),
    it is what _read_word_as_written() restores the word as written from.
    None on a token no tokenizer read (an operator piece split off a fused
    token, a plain split word).
    `.escaped` (destructive-guard-grouping-deferred-fixes task0001, D3) is
    True when any character of the word was backslash-escaped outside quotes
    (`\\case`, `ca\\se`, `\\!`), whether or not the word also holds a quote.
    It is an attribute of its own and not a widening of `.quoted`: every
    reader of `.quoted` keeps the meaning it has always had (the span holds
    a quote of any kind), and only the keyword readings -- _shape_leading()'s
    `case` / `esac` / `time` / `!` rules, through _is_plain_word() -- ask
    for both. A word that is quoted or escaped is no reserved word in bash.
    Every consumer besides split_redirects()/check_rm()/
    read_command_name_evidence()/_shape_leading() treats it as an ordinary
    str; every attribute but `.trailing_cr` (empty: nothing was taken off)
    defaults to a closed-fail value (False / None) so a plain str used where
    a Tok is expected fails closed.
    """

    is_operator = False
    unresolved = False
    substitution_only = False
    raw_substitution_body = None
    quoted = False
    escaped = False
    trailing_cr = ""
    fd_prefix = False
    span = None

    def __new__(
        cls, value, is_operator=False, unresolved=False, substitution_only=False,
        quoted=False, escaped=False,
    ):
        obj = str.__new__(cls, value)
        obj.is_operator = is_operator
        obj.unresolved = unresolved
        obj.substitution_only = substitution_only
        obj.quoted = quoted
        obj.escaped = escaped
        return obj


class _TrackingLexer(shlex.shlex):
    """shlex.shlex that also records whether the token `get_token()` just
    returned began in the base class's punctuation state ('c') — i.e. bare,
    unquoted operator syntax — as opposed to a word or quoted span; and
    whether building that token ever passed through a quote state (task0004
    postcondition 3/7 — `last_was_quoted`), regardless of whether the quoted
    span was the whole token or only part of it.

    shlex resolves quoting before the token text ever reaches a caller, so a
    quoted `"2>&1"` and a real, unquoted `2>&1` come out as the identical
    string — and likewise a quoted `"case"` and a real, bare `case` both come
    out as the plain word `case`, with `.is_operator` False for both (neither
    ever enters the punctuation-sticky state 'c', since letters are never
    punctuation_chars). `last_was_quoted` is the analogous signal for that
    case: it is set the moment `state` is assigned one of shlex's own quote
    characters (`self.quotes`, default `'"`), and — like `last_was_operator`
    — is NOT cleared when the state later returns to plain word-building, so
    it stays true for the rest of that one token even if unquoted text
    follows the closing quote within the same word. `state` is overridden as
    a property purely to observe every assignment the base class's
    `read_token()` already makes; no parsing behaviour changes.

    `last_was_escaped` (destructive-guard-grouping-deferred-fixes task0001)
    is the same kind of signal for a backslash escape outside quotes: it is
    set when `state` is assigned the escape character from any state that is
    not a quote state (a backslash inside double quotes is part of the quoted
    span, which `last_was_quoted` already records), and it too stays set for
    the rest of the token. A `\\case` and a bare `case` come out of shlex as
    the same string, and bash reads only the second as a reserved word.
    """

    def __init__(self, *args, **kwargs):
        self.last_was_operator = False
        self.last_was_quoted = False
        self.last_was_escaped = False
        self.last_end = 0
        super().__init__(*args, **kwargs)

    @property
    def state(self):
        return self.__dict__.get("_state", " ")

    @state.setter
    def state(self, value):
        previous = self.__dict__.get("_state", " ")
        self.__dict__["_state"] = value
        if value == "c":
            self.last_was_operator = True
        elif isinstance(value, str) and value in self.quotes:
            self.last_was_quoted = True
        elif (
            isinstance(value, str)
            and value
            and value in self.escape
            and not (isinstance(previous, str) and previous in self.quotes)
        ):
            self.last_was_escaped = True

    def read_token(self):
        self.last_was_operator = False
        self.last_was_quoted = False
        self.last_was_escaped = False
        token = super().read_token()
        # How many characters of the input the lexer has taken in once this
        # token is complete -- the token's own end, or one past it when the
        # character that ended the token (whitespace, or the next character,
        # pushed back for the following token) was read as well.
        # _lex_layout() turns this into offsets; nothing else reads it.
        self.last_end = self.instream.tell()
        return token


# --- Unified lexer (destructive-guard-unified-lexer, FR1-FR9) ---------------
#
# lex_shell() is the ONE place in this file that decides where a quote, a
# comment, a parameter / arithmetic expansion, a command / backtick / process
# substitution, a here-string operator and a real here-document operator
# begin and end. strip_heredocs(), scan_structure(), the text _TrackingLexer
# reads and tokens() all take those judgments from its map; none of them
# classifies a character on its own. See IMPLEMENTATION.md ("Unified lexer
# contract", postconditions P1-P12).
#
# Rework round 1 (task0002) -- three readings the lexer takes the way bash
# does, so a destructive statement after them is never dropped as a heredoc
# body or a comment (review findings 42180fe3cd060309, 6ad3de37b64392ec,
# acf9e8aa8bb287ea):
#
#   P10 (FR3)  a reserved word is recognized directly after a closer (the `)`
#              of a subshell group, the `}` of a brace group, the `))` of an
#              arithmetic command, the `]]` of a conditional command, and
#              `fi` / `done` / `esac`), and a recognized one sets command
#              position exactly as at a command position; the `do` after
#              `for NAME` / `select NAME` is one too; the position after
#              `coproc NAME`, `function NAME` and `function NAME ()` is a
#              command position. Grammar state: _LexFrame.rw, .kw, .cond.
#   P11 (FR8)  a pending heredoc body begins after the first newline read
#              while no region opened after its operator is still open; a
#              backslash-newline never begins one. Each operator remembers
#              the region sequence number it was registered at.
#   P12 (FR6)  a process substitution stays part of its word: after its
#              closing `)` the word continues, so a `#` right after it is no
#              comment.
#
# destructive-guard-heredoc-syntax-error adds one more reading:
#
#   P13        a `<<` written directly inside an array compound assignment
#              (`x=( <<EOF`) is a syntax error in bash, which drops that
#              physical line and runs the next one. It is no operator here,
#              and the line it is on takes no body (_lex_pass(), "Discarded
#              line"); the lines after it are command lines. Grammar state:
#              _LexFrame.asg, .decl, .arr_end and the frame kind `array`.
#   P14        the array contexts P13 knows are completed, and what a valid
#              array holds no longer discards the line: `eval`, `let` and
#              `alias` take assignment arguments like the declaration
#              builtins; a `NAME[` word at an assignment position, and a word
#              inside an array that starts with `[`, have their subscript read
#              to the matching `]` the way bash does (the frame kind
#              `subscript`; blanks, `<<` and the other operator characters are
#              part of it, and a `]` that never comes is LexUnmatchedSubscript);
#              an extended-glob parenthesis directly inside an array is read
#              under a lexer reading (lex_shell()'s EXTGLOB): with extglob on it
#              is a pattern group (the frame kind `extglob`), with it off it is
#              the syntax error P13 discards the line for. The hook cannot know
#              which one bash will take, so run() judges the command under both
#              readings -- when the lexer met such a parenthesis -- and keeps
#              the stricter verdict.
#
# Round 2 residuals (destructive-guard-lexer-round2-residuals, task0002,
# FR3; review finding 9381769d7116fab2, first half) meets P14.
#
#   Array subscript (FR3)  the subscript P14 reads to its matching `]` is an
#              `array-subscript` region: it is masked from shlex and no `<<`
#              operator, comment or command position opens inside it. In the
#              arguments of a declaration builtin bash reads the word with the
#              ordinary word rules, so there the subscript ends the word at an
#              unquoted blank or metacharacter (a `bound` subscript frame,
#              without a region): `declare a[1<<2]=x` registers the `<<` as
#              bash does, and `declare -a x[0]=(` still opens an array.
#
# Rework round 1 (destructive-guard-lexer-round2-residuals, task0005, FR4;
# review findings 1baa909f9b288847 and 19edf404b5cbeb2b).
#
#   Unreadable delimiter word (FR4)  a `<<` whose delimiter word cannot be read
#              (_read_heredoc_delimiter()) registers no operator and is a tail
#              source: from it on no comment, no quote region (`'`, `"`, `$'`,
#              `$"`) and no further `<<` operator is opened, so every line
#              after it stays subject to inspection. The quote characters left
#              literal are reported in the map's UNOPENED (the masked view
#              hides them from shlex) and the map's TAIL_START is the earlier
#              of this `<<` and the settle channel's. The pass state is
#              _LexPassState.tail_source / .tail_start, restored by a resume.
#   Close line (FR4)  a line ends a body only where bash 5.3 ends it: under
#              `<<` it equals the delimiter value (its line end removed),
#              under `<<-` it does once its leading tabs are removed.
#              _LexLines.close_lines() is that index, one pass per kind.
#
# destructive-guard-heredoc-bypass-fixes (findings b0734a006de6f4d7,
# f34ee27bc8c323b1; review round 1 findings 267e8e9657658f40,
# 643305535d3c874d, 1f64cb294e6ffe41, d9c0ee86072979fe) adds:
#
#   Logical word  bash removes every backslash-newline before it splits
#              words, so the assignment-word judgment (`NAME=`, `NAME+=`,
#              `NAME[`) and the command-name classification read the leading
#              plain text with each in-word line continuation skipped
#              (_lex_pass() logical_word()). ARR_END and SUB_AT stay offsets in
#              the original text.
#   P16        a real here-document operator whose delimiter word the lexer
#              cannot read (`$(`, `${`, `$'`, `$[`, a backquote, a quote never
#              closed, a word that spans lines, a `<<` split by a
#              backslash-newline) is a tail source as above, and the map says
#              so (LexMap.UNREADABLE). bash takes a body for such an operator
#              and skips its lines up to the delimiter line; which lines those
#              are cannot be told, so a judgment that read such a map is never
#              an `allow`: run() turns it into its own `ask`
#              (ask_unreadable_heredoc_delimiter()) unless it is a `deny`.
#   Parse units  the extended-glob parse units of a judgment are identified
#              by the origin of the chunk statements() lexes and the line
#              start in it (_note_extglob_units()), not by the text before the
#              parenthesis.
#
# Round 2 deferred (destructive-guard-lexer-round2-deferred, task0001, FR2 and
# FR8; review finding 52bfa0f59d1ea852 and the tail-gate part of
# c8c16caba82d6238).
#
#   Tail gate (FR8)  every question the pass asks about its tail -- may this
#              opener open here -- is answered by one function of the pass,
#              tail_gate(), for an opener kind and its offset. A tail-start
#              opener (a comment, a here-document operator, a subscript, an
#              array's discarded-line trigger) is refused from the tail start
#              on; a tail-source opener (a quote, `$'`, `$"`, the parameter
#              form of `${`, `$((`, `$[`, a `((` at a command position, a case
#              construct) once a `<<` whose delimiter word cannot be read has
#              been met. `$(`, a backtick, a process substitution and the
#              command form of `${` are never asked about. The tail start's own
#              bookkeeping is not a question and stays out of the gate.
#   After a tail source (FR2)  no parameter-form `${`, `$((`, `$[` or `((` at
#              a command position opens: the characters stay literal text, the
#              offset is listed in UNOPENED, and reading goes on after them as
#              after a settled opener. A `case` word opens no case construct --
#              in the pass, and in statement shaping for a statement that begins
#              at or after the chunk's tail start (_shape_leading()'s TAIL): it
#              is the statement's command word.
#
# Round 2 deferred (destructive-guard-lexer-round2-deferred, task0003, FR3 and
# FR5; review findings e959ba60bde865a4 and 2b52be5874de85f4).
#
#   Line separator (FR3)  a line ends at `\n` only, as in bash 5.3: the line
#              index (_LexLines) starts a line at offset 0 and right after each
#              `\n`, and a delimiter word ends at a metacharacter only (space,
#              tab, newline, `;`, `|`, `&`, `(`, `)`, `<`, `>`). `\r`, `\x0b`,
#              `\x0c`, `\x1c`-`\x1e`, `\x85`, U+2028 and U+2029 are characters of
#              the word, quoted or not, and of the delimiter value; "on the
#              operator's line" means before the next `\n`.
#   Joined close line (FR5)  a body of an unquoted delimiter ends at a line
#              that equals the delimiter value once it is joined with the lines
#              it continues into (a backslash-newline removed: the line before
#              ends with an odd number of backslashes), under `<<-` once the
#              joined line's leading tabs are removed; the close extent runs to
#              the end of the last joined line, and the next body starts after
#              it. The first line of a body is always a candidate: bash reads
#              every body afresh. A quoted delimiter joins nothing. The index
#              is _LexJoinedLines, one pass per operator flavour, and the first
#              line of a body inside a run costs the delimiter's length.
#
# Round 2 deferred (destructive-guard-lexer-round2-deferred, task0005, FR7;
# review finding 1fcae1f76f2a20f0).
#
#   Command form of `${` (FR7)  bash 5.3 runs `${ cmd; }` and `${|cmd; }` as a
#              command substitution whose content is read as commands. `${`
#              directly followed by a space, a tab, a newline or `|` is that
#              form (decided before anything else about a `${`; every other
#              `${` is the parameter form, read as before). It opens a
#              `bracecmd` frame -- shell rules, content at a command position
#              -- and a `brace-command-substitution` region, one of the
#              substitution kinds and not masked. It is never settled and never
#              refused by a tail source: an unclosed one is no UNOPENED offset
#              and sets no tail start, it runs to the end of the text (or of the
#              discarded line it was opened on). A `}` at a position where a
#              reserved word is recognized (the start of the content, after `;`,
#              `&`, a newline or a closer) is a token of its own and closes the
#              innermost form, unless it closes a `{` group opened inside it
#              (_LexFrame.braces); a `}` anywhere else closes nothing.
#
# Round 2 deferred (destructive-guard-lexer-round2-deferred, task0007, review
# round 1; findings a9d11e5242397844 and e7dc3c995b363c9d).
#
#   Line continuation (review round 1)  bash removes a backslash-newline pair
#              before it reads the characters around it. The lexer's `$`
#              handling finds the character after the `$`, the second `(` of
#              `$((` and the character after `${` past any run of pairs
#              (skip_pairs(); the look-ahead stops at the end of the text and at
#              the newline that ends a discarded line): `$\<newline>{ cmd; }`
#              is the command form, its region starts at the `$`, and what
#              follows is decided as for the adjacent opener. The downstream
#              readers of a command form start its inner text after the opener
#              and the pairs in and after it (_span_inner(),
#              _unclosed_command_forms()). The tokenizer splits the masked view
#              with every pair outside single-quoted text taken out
#              (_MarkedText.pairs) and reports offsets of the text it was made
#              from, so `r\<newline>m` is the word `rm` and a pair before a
#              command word hides nothing.
#
# Round 2 deferred, review round 1 (destructive-guard-lexer-round2-deferred,
# task0006, FR7; review findings e79128f331828941, e6478d6af2a50e57,
# 31165687b890b8bc and d1d035263eb03a8a).
#
#   Backtick extent (FR7)  a backtick substitution ends at the next backtick
#              that is not escaped -- the second character of a backslash pair
#              read from the opening backtick on, that is, one that follows an
#              odd number of backslashes -- which bash finds before it reads
#              the content as a script. The extent is fixed when the backtick
#              opens (_lex_pass()'s backtick_extent(): one index of the
#              text's unescaped backticks, a bisection per substitution), and
#              the content is read up to it only: no comment, quote,
#              expansion, subscript or command form opened inside it carries
#              the reading past that backtick. What is still open there ends
#              unclosed at it (region end at the backtick, not closed; the
#              openers that cannot end that way -- the parameter form `${`,
#              `$((`, `$[`, `$'` -- are settled as at the end of the text),
#              and the backtick closes the substitution, which stays a closed
#              span. A here-document operator inside the extent takes its body
#              only from lines inside it: a delimiter line after the backtick
#              closes nothing, and a delimiter word that runs past the backtick
#              is no word. With no such backtick the substitution runs to
#              where the reading ends, as it did. At most one backtick
#              substitution is open at a time; _LexPassState.bt_end is its
#              extent's end and bounds LIMIT.
#   Unsettled chunks  an unclosed subscript inside a backtick extent ends with
#              it, so the command around it reads fine, while the chunk that
#              holds the substitution's body does not (its subscript never
#              closes there): statements() leaves such a derived chunk out and
#              main() judges the rest, asking only when nothing in it is a
#              `deny`.
#
# Work bound (P7, D4). A pass reads the text once, left to right, with an
# explicit stack (no recursion). An opener that never closes cannot be known
# to be one until the end of the text, so the text is read again with every
# such opener settled as "not opened". Every opener settled this way is
# remembered, so a pass never rescans because of an opener it has already
# settled, and all unclosed openers found by one pass are settled together --
# `${` repeated twenty thousand times costs two passes, not twenty thousand.
#
# A `((` / `$((` whose first close is not an adjacent `))` is read as two
# parentheses (review round 2, finding 29bbf9032dd762a0), and that is found out
# only at its close. The pass does not start over for it: nothing before the
# opener, and no frame below it, changes while it is open, so the pass takes a
# _LexResumeSnapshot of its state (a _LexPassState) when it pushes the opener,
# restores it at the close and resumes at the opener, now read as two
# parentheses. The openers it reads that way are part of what the pass
# returns; the set it was given is not changed.
# That is the very reading a whole-text restart with the opener added gives,
# for the cost of the opener's span alone (read as arithmetic, then as two
# parentheses): any number of openers one after another, or inside one span,
# cost a constant number of reads of their spans. Only a chain of openers each
# nested in the next, every one closing without an adjacent `))`, reads the
# inner spans once more per level of the chain. The total number of loop
# iterations over all passes and re-reads is counted; past
# LEX_WORK_FACTOR times the text length (plus a floor) the lexer raises
# LexBudgetExceeded and the hook issues its scan-budget "ask" decision, never
# an "allow".

LEX_WORK_FACTOR = 8
_LEX_WORK_FLOOR = 1024


class LexBudgetExceeded(Exception):
    """lex_shell() could not settle a text within its linear work bound.
    run() turns it into the existing scan-budget "ask" decision
    (destructive-guard-unified-lexer D4, NFR3)."""


class LexUnmatchedSubscript(LexBudgetExceeded):
    """lex_shell() met an array subscript whose matching `]` is not found
    before the end of the text (P14). bash keeps reading for the `]` across
    lines, so the line boundaries the lexer would hand the later stages cannot
    be placed. It is a LexBudgetExceeded -- the text cannot be settled -- that
    the hook answers with its own `ask` (ask_unmatched_subscript()), never an
    `allow`."""


LexRegion = collections.namedtuple(
    "LexRegion", ["kind", "start", "end", "parent", "closed"]
)
LexHeredoc = collections.namedtuple(
    "LexHeredoc",
    ["start", "end", "delimiter", "quoted", "body_start", "body_end", "close_end"],
)
LexCandidate = collections.namedtuple(
    "LexCandidate", ["quote", "start", "end", "enclosing"]
)

# The region kind of the bash 5.3 command form of `${` (`${ cmd; }`,
# `${|cmd; }`): a command substitution that `}` closes.
LEX_BRACE_COMMAND_SUBSTITUTION = "brace-command-substitution"
LEX_SUBSTITUTION_KINDS = frozenset(
    {
        "command-substitution",
        "backtick-substitution",
        "process-substitution",
        LEX_BRACE_COMMAND_SUBSTITUTION,
    }
)
LEX_QUOTE_KINDS = frozenset(
    {"single-quote", "double-quote", "ansi-c-quote", "locale-quote"}
)
# The two region kinds of a discarded line (destructive-guard-heredoc-syntax-
# error): a direct-position `<<` in an array compound assignment makes bash
# drop the rest of that physical line and read the next one as a fresh command
# line (see _lex_pass(), "Discarded line"). What the map keeps of the dropped
# line is read as ordinary commands, except what shlex would read across the
# line end, which is hidden from it as the two kinds below say; both are in
# LEX_MASKED_KINDS and cover nothing but the hidden characters:
#   discarded-quote         the opening quote character (`"`, `'`, or `$"`) of
#                           a quote still open at the line end -- the quote is
#                           no region any more, and the text after the opener
#                           stays command text;
#   discarded-continuation  a backslash that ends the line, which is no line
#                           continuation for shlex either.
LEX_DISCARDED_QUOTE = "discarded-quote"
LEX_DISCARDED_CONTINUATION = "discarded-continuation"
# Regions that are inert for statement-separator counting at the top level.
LEX_OPAQUE_KINDS = LEX_QUOTE_KINDS | LEX_SUBSTITUTION_KINDS | frozenset(
    {
        "comment",
        "parameter-expansion",
        "arithmetic-expansion",
        "bracket-arithmetic",
        "arithmetic-command",
        "array-subscript",
    }
)
# Regions whose content shlex would read differently from bash: the masked
# view hides every character inside one of these (comments are blanked).
LEX_MASKED_KINDS = frozenset(
    {
        "ansi-c-quote",
        "parameter-expansion",
        "arithmetic-expansion",
        "bracket-arithmetic",
        "arithmetic-command",
        "array-subscript",
        LEX_DISCARDED_QUOTE,
        LEX_DISCARDED_CONTINUATION,
    }
)


class LexMap:
    """The lexical map lex_shell() returns (IMPLEMENTATION.md, "Output").

    - REGIONS: LexRegion(kind, start, end, parent, closed) in order of start;
      END is exclusive, PARENT the index of the immediately enclosing region
      (None at the top level), CLOSED False for a quote or substitution that
      runs to the end of the text unterminated -- or to the end of a
      discarded line (P13), where an open quote is only a `discarded-quote`
      region over its opening character, and a backslash that ends the line a
      `discarded-continuation` region (both hidden from shlex). The bash 5.3
      command form of `${` (`${ cmd; }`, `${|cmd; }`) is a substitution of
      kind `brace-command-substitution`; unclosed, it too runs to the end of
      its extent and is never settled (no UNOPENED offset, no TAIL_START).
    - HEREDOCS: LexHeredoc for every real here-document operator in text
      order: START/END span the `<<` / `<<-` through its delimiter word;
      DELIMITER is that word with its quotes removed (_read_heredoc_delimiter())
      and QUOTED whether it held a quote character (`'`, `"` or `\\`);
      BODY_START/BODY_END the body lines and CLOSE_END the end of the
      delimiter line (the last of its physical lines when an unquoted
      delimiter's line is joined from several; all None when the delimiter
      line never appears, when
      the operator sits on a discarded line (P13), or when the map was made
      without body skipping). An operator whose delimiter word cannot be read
      is not reported at all and takes no body; it is a tail source instead
      (TAIL_START, and no quote region opens from it on).
    - CANDIDATES: LexCandidate(quote, start, end, enclosing) -- P8: the
      substitutions the broad search reads inside the single-quote or
      ansi-c-quote region with index QUOTE; ENCLOSING is the index of the
      substitution region around that quote, or None.
    - UNOPENED: offsets of the openers settled as not opened (P4), of the
      `'` / `"` characters a tail source leaves literal (no quote region opens
      from a `<<` whose delimiter word cannot be read on), and of the
      expansion openers the tail gate refuses after one (the parameter form of
      `${`, `$((`, `$[`, a `((` at a command position; round 2 deferred,
      task0001); TAIL_START the earliest settled opener or such a `<<` (the
      re-read tail starts there), None without either.
    - WORK / ROUNDS: loop iterations and passes it cost (P7).
    - EXT_LINES / EXT_MET (P14): the start offsets, in the lexed text and in
      ascending order, of the lines on which the lexer met an extended-glob
      parenthesis inside an array, and whether it met one at all. Both are
      set on every map -- empty and False when none was met -- and they are
      the only way a lexing hands these facts on: a map from the cache and a
      fresh one for the same key carry the same. EXT_LINES is read by
      _note_extglob_units(), EXT_MET by lex_shell() itself, which raises
      the flag run() decides the second reading on (_lex_extglob_met).
    - UNREADABLE (P16): whether a real here-document operator's delimiter
      word could not be read (the tail source above). lex_shell() raises the
      flag run() turns into an `ask` from it (_lex_unreadable_met).
    - BODY_BOUNDS (paren-unseparated-then-body): the ascending offsets, in the
      lexed text, of the bare `then` / `do` / `else` / `elif` the pass
      recognizes directly after the closer of a command-position subshell or
      of an arithmetic command (the `)` of a group whose `(` stood at a command
      position, the `))` of an arithmetic command or of an arithmetic `for`
      header; see _LexFrame.rw_body). A statement ends directly before each
      one: _lex_layout() is the one place that turns them into statements.
      Empty when there is none, and the same on a map from the cache as on a
      fresh one.
    - BODIES: the offsets, in ascending order, of the reserved words `then`,
      `do`, `else` and `elif` that the lexer read directly after the `]]` that
      closed a conditional command opened at a command position, with nothing
      but blanks (and line continuations) between them: the words Bash reads
      as reserved although no `;` or newline stands before them. The lexer's
      own state decides each one -- the command position of the `[[`, the
      `case` and pattern state around it, the right-hand side of a `=~`, and
      the position directly after the closer -- and _lex_layout() ends the
      statement at each (dbracket-unseparated-then-body). An offset inside a
      substitution is the offset of a word of that substitution's own chunk."""

    __slots__ = (
        "regions", "heredocs", "candidates", "unopened", "tail_start", "work",
        "rounds", "ext_lines", "ext_met", "unreadable", "body_bounds", "bodies",
    )

    def __init__(
        self, regions, heredocs, candidates, unopened, tail_start, work, rounds,
        ext_lines=(), ext_met=False, unreadable=False, body_bounds=(), bodies=(),
    ):
        self.ext_lines = tuple(ext_lines)
        self.ext_met = bool(ext_met)
        self.unreadable = bool(unreadable)
        self.body_bounds = tuple(body_bounds)
        self.bodies = tuple(bodies)
        self.regions = regions
        self.heredocs = heredocs
        self.candidates = candidates
        self.unopened = unopened
        self.tail_start = tail_start
        self.work = work
        self.rounds = rounds

    def as_tuple(self):
        return (
            tuple(self.regions), tuple(self.heredocs), tuple(self.candidates),
            tuple(self.unopened), self.tail_start, self.work, self.rounds,
            self.body_bounds,
        )


class _LexFrame:
    """One open context on the lexer's stack. KIND is `top`, `btop` (the
    literal top level of a heredoc body), `cmdsub`, `backtick`, `procsub`,
    `group`, `bracecmd` (the command form of `${`; BRACES counts the `{`
    groups opened in it and not yet closed) (shell rules); `dq`, `locale`,
    `sq`, `ansi`, `param`, `arith`, `bracket`. REGION is the region the frame
    owns and REG the region a child of this frame hangs under. The grammar state of the shell-rule kinds is
    CMD (the next word is at a command position), RW (P10: the next word
    comes directly after a closer or a `for` / `select` name, so a reserved
    word is recognized there although it is not a command position), CS (the
    case-construct stack), COND (a `[[` opened at a command position awaits
    its `]]`), DBL (the frame is a group opened inside such a conditional, so
    a `=~` in it starts a right-hand side too), RX / RXD (the right-hand side
    of a `=~` in a conditional: RX 1 waits for its first character, RX 2 is
    inside it with RXD the depth of the parentheses it has opened; Bash reads
    the whole right-hand side as one word, up to a blank, a newline, a `;`,
    `&`, `<`, `>` or a `)` that closes no parenthesis of its own, so a `|`, a
    `]]` or a parenthesis group in it is part of the pattern), CL (the offset
    after the `]]` that just closed the conditional, -1 when the next word does
    not directly follow one) and the little markers TIME_P (0; 1 directly after `time`, where
    `-p` and `--` are options; 2 directly after `time -p`, where only `--`
    is), KW (the keyword the previous
    word was: `for`, `select` or `coproc`), function-name and function-head
    tracking. ASG (every word since the command position was an assignment
    word, so the next one is still in assignment position), DECL (the command
    word was a declaration builtin, so its words are in declaration-argument
    position) and ARR_END (the offset of the `(` that would open an array
    compound assignment: the end of the `NAME=` / `NAME+=` word just read in
    one of those positions) are the grammar state that tells an array
    compound assignment's `(` from every other parenthesis. RD_CMD says a
    redirection was read at the command position of the simple command being
    read: bash 5.3 recognizes no reserved word after it (`>/dev/null time`
    runs a command named `time`), though it still takes assignment words.
    NOSUB says a redirection was read after an assignment word: bash takes no
    more assignment words then, so a `NAME[` word opens no subscript (its
    `<<` is an operator); the array compound assignment of P13 is still read
    there, which only keeps more lines inspected. The kind `array`
    is the array context (shell rules, but its words are elements, never
    commands): it opens at that `(` and closes at its matching `)`. SUB_AT
    (the offset of the `[` of a `NAME[` word at an assignment position, which
    opens a subscript right after the word's first run, or when the pass
    reaches it past the line continuations the name holds), and the kinds
    `subscript` (a bracketed subscript read to its matching `]`; NAMED says it
    follows `NAME`, so the `=(` after it can open an array) owns an
    `array-subscript` region, unless it is BOUND: a subscript in an argument
    of a declaration builtin, read with the word rules bash applies there --
    an unquoted blank or metacharacter ends it with the word -- and without a
    region. `extglob` (the pattern group of an extended-glob parenthesis
    inside an array, read to its matching `)`) is a frame without a region of
    its own, as `array` is; regions opened inside it hang under REG.

    The origin of the pending after-closer state (paren-unseparated-then-body):
    RW_BODY says RW was set by the closer of a command-position subshell or
    of an arithmetic command (and nothing but blanks and redirections has been
    read since), so a bare `then` / `do` / `else` / `elif` read next is a body
    boundary. It is set next to RW by those two closers only and cleared
    wherever RW is cleared. AT_CMD (a `group` frame) says its `(` stood at a
    command position, which is what makes its `)` such a closer. PAIR_AT (a
    `group` frame) is the offset of the second parenthesis of a `((` that is
    read as two groups, -1 for none: that second group counts as opened at a
    command position exactly when the `((` stood at one."""

    __slots__ = (
        "kind", "start", "region", "reg", "cmd", "cs", "in_word", "depth",
        "prev_plain", "time_p", "kw", "fn_p", "rw", "cond", "asg", "decl",
        "arr_end", "redir", "rd_cmd", "nosub", "sub_at", "sub_bound", "named", "bound", "snap",
        "braces", "rw_body", "at_cmd", "pair_at", "dbl", "rx", "rxd", "cl", "cop",
    )

    def __init__(self, kind, start, region, reg, cmd=False, depth=0):
        self.kind = kind
        self.start = start
        self.region = region
        self.reg = reg
        self.cmd = cmd
        self.cs = []
        self.in_word = False
        self.depth = depth
        self.prev_plain = False
        self.time_p = False
        self.kw = ""
        self.fn_p = False
        self.rw = False
        self.rw_body = False
        self.at_cmd = False
        self.pair_at = -1
        self.cond = False
        self.dbl = False
        self.rx = 0
        self.rxd = 0
        self.cl = -1
        # Where a word stands in the test a conditional command reads: 0 at
        # the start of a primary, 1 after its first operand, 3 where an
        # operand is owed (after a unary or a binary operator).
        self.cop = 0
        self.asg = False
        self.decl = False
        self.arr_end = -1
        self.redir = False
        self.rd_cmd = False
        self.nosub = False
        self.sub_at = -1
        self.sub_bound = False
        self.named = False
        self.bound = False
        self.braces = 0
        # An `arith` frame: a _LexResumeSnapshot of what the pass held when
        # the frame was pushed, to resume from there when its first close is
        # not an adjacent `))`.
        self.snap = None


class _LexLines:
    """Line index of a text for here-document body lookup: START offsets of
    every line and, built on first use of each kind, the close-line indexes
    (NFR3). A line ends at `\\n` only, as in bash 5.3: the line starts are
    offset 0 and the offset right after each `\\n` that does not end the text,
    never after `\\r`, `\\x0b`, `\\x0c`, `\\x1c`-`\\x1e`, `\\x85`, U+2028 or
    U+2029 (which str.splitlines() would split at).

    close_lines(DASH) maps a delimiter value to the physical lines that close
    a body with it, one pass over the lines per kind: a line closes the body of
    a `<<` operator when the line, its line end removed, equals the delimiter
    value; of a `<<-` operator when it does once its leading tabs are removed
    too (bash 5.3). The key of a line is therefore the line itself (DASH
    false) or the line without its leading tabs (DASH true), so a value that
    holds blanks is looked up like any other. This is the close-line rule of a
    quoted delimiter word.

    close_lines(DASH, JOINED=True) is the index of an unquoted delimiter word
    (_LexJoinedLines): bash joins the lines it reads for such a body at every
    backslash-newline before it compares one with the delimiter.

    find_close() is the lookup the lexer pass uses: the line a body starting
    at a given line closes at, for either rule."""

    __slots__ = ("text", "starts", "_close_lines", "_joined_lines")

    def __init__(self, text):
        starts = []
        n = len(text)
        if n:
            starts.append(0)
            at = text.find("\n")
            while at != -1 and at + 1 < n:
                starts.append(at + 1)
                at = text.find("\n", at + 1)
        self.text = text
        self.starts = starts
        self._close_lines = [None, None]
        self._joined_lines = [None, None]

    def close_lines(self, dash, joined=False):
        """{key: [indexes of the lines with that key, in order]} for a `<<-`
        operator (DASH true) or a `<<` operator (DASH false). With JOINED the
        indexes are those of the lines an unquoted delimiter's close line can
        start at, the key the line joined with the lines it continues into
        (the _LexJoinedLines keys); without it every physical line is a
        candidate, as a quoted delimiter has it."""
        if joined:
            return self._joined(dash).keys
        kind = 1 if dash else 0
        mapping = self._close_lines[kind]
        if mapping is None:
            mapping = {}
            starts = self.starts
            text = self.text
            last = len(starts) - 1
            for idx, s in enumerate(starts):
                e = starts[idx + 1] if idx < last else len(text)
                if e > s and text[e - 1] == "\n":
                    e -= 1
                key = text[s:e]
                if dash:
                    key = key.lstrip("\t")
                mapping.setdefault(key, []).append(idx)
            self._close_lines[kind] = mapping
        return mapping

    def _joined(self, dash):
        kind = 1 if dash else 0
        index = self._joined_lines[kind]
        if index is None:
            index = self._joined_lines[kind] = _LexJoinedLines(self, dash)
        return index

    def find_close(self, dash, value, quoted, first):
        """The close line of a body that starts at line FIRST, for the
        delimiter VALUE of a `<<-` (DASH) or `<<` operator whose word is
        QUOTED or not: (the line the close line starts at, the last physical
        line it extends over), or None when no line closes the body. A quoted
        delimiter's close line is one physical line; an unquoted one may be
        several, joined at backslash-newline."""
        if first >= len(self.starts):
            return None
        if quoted:
            found = self.close_lines(dash).get(value, ())
            pos = bisect.bisect_left(found, first)
            if pos < len(found):
                return found[pos], found[pos]
            return None
        return self._joined(dash).find(value, first)


class _LexJoinedLines:
    """The close lines of an unquoted delimiter word, for one operator flavour
    (DASH: `<<-`), read in one pass over the lines of a _LexLines.

    bash reads the lines of an unquoted-delimiter body with every
    backslash-newline removed: a line that ends with an odd number of
    backslashes (and a newline) continues into the next line, the last of
    those backslashes and the newline dropped. A RUN is a maximal series of
    lines joined that way; its joined text J is what bash compares with the
    delimiter value (under `<<-` once the leading tabs of J are removed). A
    line is a candidate for a close line when it starts a run, and the first
    line of a body is one wherever it sits in a run: bash starts reading every
    body afresh, so the line before a body's first line (a quoted delimiter's
    close line, for one) never joins it.

    KEYS maps the key of a run (J, or J without its leading tabs) to the
    indexes of the lines the runs start at. The rest serves the one candidate
    that is not a run start, the first line of a body inside a run, without
    reading the run again: RUN_OF (a line's run), HEADS / LASTS / TEXTS (a
    run's first line, last line and J), OFFSET (where a line's own text starts
    in J) and LEAD (under `<<-`: how many tabs J has from that offset on). The
    rest of the run from such a line equals the delimiter value exactly when
    its length, less the leading tabs, is the value's and the value is at
    that place of J: work proportional to the value's length, however many
    continuation lines follow."""

    __slots__ = ("keys", "run_of", "heads", "lasts", "texts", "offset", "lead")

    def __init__(self, lines, dash):
        text = lines.text
        starts = lines.starts
        n = len(text)
        count = len(starts)
        keys = {}
        run_of = [0] * count
        offset = [0] * count
        lead = [0] * count if dash else None
        heads = []
        lasts = []
        texts = []
        pieces = []
        size = 0
        head = 0

        def end_run(last):
            joined = "".join(pieces)
            key = joined.lstrip("\t") if dash else joined
            keys.setdefault(key, []).append(head)
            heads.append(head)
            lasts.append(last)
            texts.append(joined)
            if dash:
                # The tabs J has from each line's own text on, read from the
                # end of the run: a line of nothing but tabs adds its own to
                # the tabs the rest of the run starts with.
                after = 0
                for k in range(len(pieces) - 1, -1, -1):
                    piece = pieces[k]
                    rest = piece.lstrip("\t")
                    after = len(piece) - len(rest) if rest else len(piece) + after
                    lead[head + k] = after

        for idx in range(count):
            s = starts[idx]
            e = starts[idx + 1] if idx + 1 < count else n
            has_newline = e > s and text[e - 1] == "\n"
            if has_newline:
                e -= 1
            raw = text[s:e]
            continues = has_newline and (len(raw) - len(raw.rstrip("\\"))) % 2 == 1
            piece = raw[:-1] if continues else raw
            run_of[idx] = len(heads)
            offset[idx] = size
            pieces.append(piece)
            size += len(piece)
            if not continues:
                end_run(idx)
                head = idx + 1
                pieces = []
                size = 0
        if pieces:
            # The text ends right after a backslash-newline: bash reads end
            # of input as the continued line's end, so the run ends here.
            end_run(count - 1)
        self.keys = keys
        self.run_of = run_of
        self.heads = heads
        self.lasts = lasts
        self.texts = texts
        self.offset = offset
        self.lead = lead

    def find(self, value, first):
        """(line the close line starts at, the last line it extends over) for
        a body whose first line is FIRST, or None."""
        run = self.run_of[first]
        if self.heads[run] != first:
            # The first line is inside a run: it is a candidate all the same,
            # joined with the rest of its run.
            at = self.offset[first]
            if self.lead is not None:
                at += self.lead[first]
            joined = self.texts[run]
            if len(joined) - at == len(value) and joined.startswith(value, at):
                return first, self.lasts[run]
        found = self.keys.get(value)
        if found:
            pos = bisect.bisect_left(found, first)
            if pos < len(found):
                head = found[pos]
                return head, self.lasts[self.run_of[head]]
        return None


# Blanks of the shell-rule frames are space and tab only, as in bash 5.3
# (destructive-guard-lexer-round2-deferred FR6): they end a word, are skipped
# between words, leave the next character at a word start and end a bound
# subscript. A `\r` is an ordinary word character in all of these roles.
_LEX_WS = re.compile(r"[ \t]+")
_LEX_WORD_RUN = re.compile(r"[^ \t\n;|&()<>\"'`$\\]+")
_LEX_DQ_SPECIAL = re.compile(r"[\\\"$`]")
_LEX_PARAM_SPECIAL = re.compile(r"[\\'\"$`}]")
_LEX_ARITH_SPECIAL = re.compile(r"[\\'\"$`()]")
_LEX_EXTGLOB_SPECIAL = re.compile(r"[\\'\"$`()<>]")
_LEX_BRACKET_SPECIAL = re.compile(r"[\\'\"$`\[\]]")
_LEX_SUBSCRIPT_SPECIAL = re.compile(r"[\\'\"$`\[\]<>]")
# A BOUND subscript (a declaration-builtin argument) ends with its word at an
# unquoted blank or metacharacter as well.
_LEX_SUBSCRIPT_BOUND_SPECIAL = re.compile(r"[\\'\"$`\[\] \t\n;|&()<>]")
# A line ends at `\n` only (bash 5.3): `\r`, `\x0b`, `\x0c`, `\x1c`-`\x1e`, `\x85`,
# U+2028 and U+2029 are ordinary characters, in a delimiter word and in the line
# index alike. A here-document delimiter word ends at a metacharacter only.
_LEX_DELIM_BLANKS = re.compile(r"[ \t]*")
# A run of delimiter word characters read without a decision: everything but
# a metacharacter (space, tab, newline, `;|&()<>`) and the characters that open
# an escape, a quote, an expansion or a substitution.
_LEX_DELIM_RUN = re.compile(r"[^ \t\n;|&()<>\\'\"`$]+")
# Inside double quotes: the characters that need a decision.
_LEX_DELIM_DQ_SPECIAL = re.compile(r"[\\\"$`\n]")
_LEX_ANSI_SPECIAL = re.compile(r"[\\']")
_LEX_BODY_SPECIAL = re.compile(r"[\\$`]")
# A backtick that no backslash pair takes: it follows an even number of
# backslashes (none included), counted back to the character before them. The
# one that ends a backtick substitution is the next of these after the
# backtick that opens it.
_LEX_UNESCAPED_BACKTICK = re.compile(r"(?<!\\)(?:\\\\)*`")
_LEX_FUNCTION_HEAD = re.compile(r"\((?:[ \t]|\\\n)*\)")
_LEX_CANDIDATE_OPEN = re.compile(r"\$\(|`")
_LEX_WORD_END = frozenset(" \t\n;|&()<>")
_LEX_SHELL_KINDS = frozenset(
    {"top", "cmdsub", "group", "procsub", "backtick", "array", "bracecmd"}
)
# What directly follows the `${` of the bash 5.3 command form (`${ cmd; }`,
# `${<tab>cmd; }`, `${<newline>cmd<newline>}`, `${|cmd; }`); any other `${` is
# the parameter form.
_LEX_BRACE_COMMAND_FOLLOW = " \t\n|"
# The start of an assignment word (`NAME=`, `NAME+=`); a word that is nothing
# more is the one a compound-assignment parenthesis follows.
_LEX_ASSIGN_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\+?=")
# The start of a subscripted assignment word: `NAME[`. Its subscript is read to
# the matching `]` by a `subscript` frame, and the `=` or `+=` after that `]`
# makes the word an assignment word.
_LEX_SUBSCRIPTED_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\[")
# The builtins bash parses assignment arguments for: after one of them a
# `NAME=(` word opens an array compound assignment. `eval` and `let` are
# assignment-argument builtins in the parser, `alias` is an assignment builtin.
_LEX_DECLARATION_BUILTINS = frozenset(
    {"declare", "typeset", "local", "export", "readonly", "eval", "let", "alias"}
)
# What an extended-glob parenthesis follows directly, inside one word.
_LEX_EXTGLOB_PREFIXES = "?*+@!"
# Case-construct states while a pattern is being read: PATTERN_FIRST right
# after `in`, PATTERN_NEXT right after a `;;` (where a bare `esac` always ends
# the construct, so `$(case x in x) :;; esac)` closes at its last `)`), and
# PATTERN_REST once the pattern's first word is past.
_LEX_CASE_PATTERN_STATES = ("pattern_first", "pattern_next", "pattern_rest")
# The tail gate (round 2 deferred, task0001, FR8): the one question the lexer
# pass asks about its tail -- may an opener of this kind, at this offset, open
# -- in the two classes its answer comes in. A TAIL-START opener is refused
# from the tail start on: the earliest settled opener, or the first `<<` whose
# delimiter word cannot be read. A TAIL-SOURCE opener is refused once a `<<`
# whose delimiter word cannot be read (a tail source) has been met. `$(`, a
# backtick, a process substitution and the command form `${ ` / `${|` are
# never asked about: they run their content as commands, so refusing one would
# turn commands bash runs into arguments of the command before it.
_LEX_TAIL_START_OPENERS = frozenset(
    {
        "comment",
        "heredoc-operator",
        "assignment-subscript",
        "array-subscript",
        "discarded-line",
    }
)
_LEX_TAIL_SOURCE_OPENERS = frozenset(
    {
        "single-quote",
        "double-quote",
        "ansi-c-quote",
        "locale-quote",
        "parameter-expansion",
        "arithmetic-expansion",
        "bracket-arithmetic",
        "arithmetic-command",
        "case-construct",
    }
)
# Words after which the next word is still at a command position (P3).
_LEX_COMMAND_KEEPERS = frozenset(
    {"if", "then", "elif", "else", "do", "while", "until", "time", "coproc", "!", "{"}
)
# The reserved words recognized directly after a closer (P10). Each is
# handled afterwards exactly as at a command position. `{` is one of them for
# the group a `for ((...)) {` header opens; after any other closer it is read
# the same way, which can only remove a here-document operator, never add one.
_LEX_AFTER_CLOSER_WORDS = frozenset(
    {"then", "do", "else", "elif", "fi", "done", "esac", "}", "{"}
)
# The words of _LEX_AFTER_CLOSER_WORDS that begin a body (paren-unseparated-
# then-body): one of them read directly after the closer of a command-position
# subshell or of an arithmetic command is a body boundary, where a statement
# ends as it does at a `;` written before it.
_LEX_BODY_WORDS = frozenset({"then", "do", "else", "elif"})
# The reserved words that start the body of a compound command and that Bash
# recognizes directly after the `]]` that closes a conditional command, with no
# `;` or newline between them (`if [[ x ]] then cmd; fi`). The lexer names the
# offset of each such word it reads there (LexMap.bodies), and the layout ends
# the statement at it (dbracket-unseparated-then-body).
_UNSEPARATED_BODY_WORDS = frozenset({"then", "do", "else", "elif"})
# What may stand between the `]]` of a conditional and the reserved word that
# follows it directly: blanks, and the line continuations Bash removes.
_LEX_CLOSER_GAP = re.compile(r"(?:[ \t]|\\\n)*")
# After `coproc`, a word that begins a compound command is not the coprocess
# NAME; any other word is, and the position after it is a command position.
_LEX_COPROC_COMPOUND = frozenset(
    {"{", "if", "while", "until", "case", "for", "select", "function", "time",
     "!", "[[", "coproc"}
)
_LEX_SPECIAL_PARAMETERS = "$?#!-@*0123456789"

_LEX_CACHE = {}
_LEX_CACHE_LIMIT = 16


def _lex_original_offset(starts, offsets, k):
    """The offset in the original input of the character at index K of a
    logical word (see _lex_pass() logical_word()) made of runs that begin at
    the indexes STARTS of it and at the offsets OFFSETS of the input."""
    run = bisect.bisect_right(starts, k) - 1
    return offsets[run] + (k - starts[run])


def _lex_quote_candidates(text, lo, hi, quote_index, enclosing, out):
    """P8: the candidate substitutions inside the quote content TEXT[LO:HI],
    appended to OUT as LexCandidate. Left to right: a `$(` closes at the `)`
    that balances its own `(` when every `(` and `)` up to HI counts alike,
    failing that at the first `)` after it, with none it is no candidate; a
    backtick closes at the next backtick before HI, with none it is no
    candidate; scanning resumes after a candidate's end. One forward pass
    for all the `$(` (_single_quoted_sub_closes()), one `find` per backtick
    that is either paired or the last one: linear in HI - LO."""
    closes = None
    p = lo
    while True:
        m = _LEX_CANDIDATE_OPEN.search(text, p, hi)
        if m is None:
            return
        j = m.start()
        if m.group() == "`":
            k = text.find("`", j + 1, hi)
            if k == -1:
                p = j + 1
                continue
            out.append(LexCandidate(quote_index, j, k + 1, enclosing))
            p = k + 1
        else:
            if closes is None:
                closes = _single_quoted_sub_closes(text, j, hi)
            c = closes.get(j, -1)
            if c == -1:
                p = j + 1
                continue
            out.append(LexCandidate(quote_index, j, c + 1, enclosing))
            p = c + 1


def _heredoc_word_start(text, i):
    """The offset at which the delimiter word of the `<<` / `<<-` at I
    begins: after the operator and the blanks (spaces and tabs) following it."""
    p = i + 2
    if text.startswith("-", p):
        p += 1
    return _LEX_DELIM_BLANKS.match(text, p).end()


def _read_heredoc_delimiter(text, i):
    """The delimiter word of the here-document operator at I (`<<` / `<<-`,
    never `<<<`), as (END, DELIMITER, QUOTED), or None when the word cannot be
    read -- then the `<<` is no operator and takes no body (NFR6, SPEC A3).

    The word runs from after the operator and its blanks to the next unquoted
    metacharacter (space, tab, newline, `;`, `|`, `&`, `(`, `)`, `<`, `>`);
    quoted segments and backslash escapes are part of it, and every other
    character is a character of the word (`\\r`, `\\x0b`, `\\x0c`,
    `\\x1c`-`\\x1e`, `\\x85`, U+2028 and U+2029 included: bash 5.3 breaks a
    line at `\\n` only). DELIMITER is the word with its quotes removed
    (`END-X` -> `END-X`, `E\\X` -> `EX`, `E"X"` -> `EX`, `'E-X'` -> `E-X`,
    `\\EOF` -> `EOF`); a `$` that starts no expansion
    stays a character of it (`E$X` -> `E$X`: nothing is expanded). QUOTED is
    True exactly when the word holds a `'`, `"` or `\\`: the body is then
    literal. Inside double quotes a backslash removes itself only before
    `$`, a backtick, `"` and `\\`.

    Unreadable: no word before a metacharacter or the end of the text; a
    quote that does not close on the operator's line, that is before the next
    newline (nor does a backslash before a newline); a command substitution, a
    backtick, `${`, `$((`, `$[`, `$'` or `$"` in the word; an extended-glob
    group (`@(` and the like); the marker residue of a substitution
    (_mark_substitutions()) in an unquoted word. The `<<` is then no operator
    and a tail source: _lex_pass() opens no comment, quote region or operator
    from it on, so every following line stays subject to inspection (and the
    map says so, P16)."""
    n = len(text)
    start = _heredoc_word_start(text, i)
    parts = []
    quoted = False
    q = start
    while q < n:
        m = _LEX_DELIM_RUN.match(text, q)
        if m is not None:
            run = m.group()
            if UNRESOLVED_MARK in run or QUOTED_MARK in run:
                # Marker residue of a substitution: in the text the marked
                # one was made from this word held a `$(` or a backquote,
                # which a raw word reads as unreadable -- an `eval` / `-c`
                # payload only reaches here marked, and each marker carries
                # its own index, so no body line could equal the word.
                return None
            parts.append(run)
            q = m.end()
            if run[-1] in _LEX_EXTGLOB_PREFIXES and text.startswith("(", q):
                # extglob `@(`, `!(`, ...: bash reads through the `)`.
                return None
            continue
        c = text[q]
        if c == "\\":
            nxt = text[q + 1 : q + 2]
            if nxt == "" or nxt == "\n":
                return None
            parts.append(nxt)
            quoted = True
            q += 2
        elif c == "'":
            close = text.find("'", q + 1)
            if close == -1:
                return None
            if text.find("\n", q + 1, close) != -1:
                return None
            parts.append(text[q + 1 : close])
            quoted = True
            q = close + 1
        elif c == '"':
            r = q + 1
            while True:
                m = _LEX_DELIM_DQ_SPECIAL.search(text, r)
                if m is None:
                    return None
                j = m.start()
                d = text[j]
                parts.append(text[r:j])
                if d == '"':
                    q = j + 1
                    break
                if d == "\\":
                    nxt = text[j + 1 : j + 2]
                    if nxt == "" or nxt == "\n":
                        return None
                    parts.append(nxt if nxt in '$`"\\' else "\\" + nxt)
                    r = j + 2
                elif d == "$":
                    if text[j + 1 : j + 2] in ("(", "{", "["):
                        return None
                    parts.append("$")
                    r = j + 1
                else:
                    # A backtick, or a line break: the quote does not close
                    # on the operator's line.
                    return None
            quoted = True
        elif c == "$":
            if text[q + 1 : q + 2] in ("(", "{", "[", "'", '"'):
                return None
            parts.append("$")
            q += 1
        elif c == "`":
            return None
        else:
            break
    if q == start:
        return None
    return q, "".join(parts), quoted


class _LexPassState:
    """The state ONE pass of _lex_pass() builds up and moves as it reads. The
    pass keeps all of it in this one record, under these names, so the fields
    can be enumerated (`__slots__`) and every one of them is classified by
    _LexResumeSnapshot: restored by a resume, or named as not restored.

    Collections that grow: REGIONS (the lexical map under construction, one
    `[kind, start, end, parent, closed, nearest substitution ancestor]` list
    per region), CANDIDATES (single-quote substitution candidates), ENCOUNTERED
    (the settled openers the pass read as literal text), OPS (the here-document
    operators, each `[start, end, delimiter, quoted, body_start, body_end,
    close_end]`), STACK (the open contexts, bottom first), RSEQ (the sequence
    numbers of the regions open now), HD_PENDING (the operators waiting for a
    body, in registration order) and HD_SEQS (the region sequence number each
    pending operator was registered at). The pass holds each of these lists
    under its own name as well: they are only ever changed in place.

    Scalars: HD_TRIGGER (the offset of the line start at which the pending
    operators are looked at again, None without any), LIMIT (the offset no scan
    reads past: the trigger, the end of the discarded line, or the end of the
    backtick extent below, whichever comes first, else the end of the text),
    BT_END (the offset of the backtick that ends the backtick substitution
    open now, or the end of the text when none ends it; None outside a
    backtick substitution -- there is at most one open at a time, as an
    unescaped backtick inside one ends it), CONT_AT (the offset after
    the last backslash-newline continuation, -1 for none), SEQ (the last
    region sequence number given out), TAIL_START (the offset from which no
    comment, no `<<` operator and no array subscript is opened: the earliest
    settled opener, or the tail source below when that comes first, None for
    neither) and TAIL_SOURCE (the offset of the first `<<` whose delimiter word
    could not be read, None until one is met: from it on no quote region is
    opened either), DISCARD_END (the offset of the newline that ends the
    discarded line being read (P13), None outside one) and EXTGLOB_MET
    (whether an extended-glob parenthesis was met directly inside an array,
    P14). DISCARD_UNCLOSED (the openers of the expansions a discarded line or
    a backtick extent left open, settled with the rest at the end of the pass),
    EXT_LINES (the line start of every such parenthesis met, in order) and
    BODY_BOUNDS (the offset of every body boundary met, in order; see
    LexMap.body_bounds) are collections that grow too.

    BODIES (a collection that grows too) lists, in order, the offsets of the
    reserved words (`then`, `do`, `else`, `elif`) the pass read directly after
    the `]]` that closed a conditional command, with nothing but blanks between
    them: the unseparated reserved words (dbracket-unseparated-then-body).

    ITERATIONS counts the loop iterations of the pass, and REPAREN_FOUND the
    `((` / `$((` openers the pass found to close without an adjacent `))`.

    The scan position of the loop is not a field: it is the loop's own cursor,
    and a resume sets it to the opener's offset."""

    __slots__ = (
        "regions", "candidates", "encountered", "ops", "stack", "rseq",
        "hd_pending", "hd_seqs", "hd_trigger", "limit", "cont_at", "seq",
        "tail_start", "tail_source", "iterations", "reparen_found",
        "discard_end", "discard_unclosed", "extglob_met", "ext_lines", "bt_end",
        "body_bounds", "bodies",
    )

    def __init__(self, root, n):
        self.regions = []
        self.candidates = []
        self.encountered = []
        self.ops = []
        self.stack = [root]
        self.rseq = []
        self.hd_pending = []
        self.hd_seqs = []
        self.hd_trigger = None
        self.limit = n
        self.cont_at = -1
        self.seq = 0
        self.tail_start = None
        self.tail_source = None
        self.iterations = 0
        self.reparen_found = set()
        self.discard_end = None
        self.discard_unclosed = []
        self.extglob_met = False
        self.ext_lines = []
        self.bt_end = None
        self.body_bounds = []
        self.bodies = []


class _LexResumeSnapshot:
    """What the pass takes back when a `((` / `$((` opener, pushed as
    arithmetic, turns out to close without an adjacent `))` (see "Work bound"
    above): captured when the opener is pushed, restored at its first close.
    Capture and restore are the only code that reads these fields of a
    _LexPassState for a resume, and the three lists below are the only place
    that says which field is restored how -- a field of _LexPassState that is
    in none of them (or in two) fails the completeness test.

    COLLECTIONS are cut back, in place, each to the length it had when the
    snapshot was captured; every one has its own recorded length, so two
    collections never rest on the assumption that they grow together. The
    entries before that length are not changed while the opener is open: every
    operator pending at the opener stays pending (a region opened after it is
    open), and the frames below it are not touched. SCALARS are set back to
    their captured values. NOT_RESTORED are the fields a resume deliberately
    keeps as they are: ITERATIONS, because the work of reading a span twice is
    counted, and REPAREN_FOUND, because it is what the resume itself learned."""

    COLLECTIONS = (
        "regions", "candidates", "encountered", "ops", "stack", "rseq",
        "hd_pending", "hd_seqs", "discard_unclosed", "ext_lines", "body_bounds",
        "bodies",
    )
    SCALARS = (
        "hd_trigger", "limit", "cont_at", "seq", "tail_start", "tail_source",
        "discard_end", "extglob_met", "bt_end",
    )
    NOT_RESTORED = ("iterations", "reparen_found")

    __slots__ = ("_extents", "_values")

    def __init__(self, extents, values):
        self._extents = extents
        self._values = values

    @classmethod
    def capture(cls, state):
        return cls(
            tuple(len(getattr(state, name)) for name in cls.COLLECTIONS),
            tuple(getattr(state, name) for name in cls.SCALARS),
        )

    def restore(self, state):
        for name, extent in zip(self.COLLECTIONS, self._extents):
            del getattr(state, name)[extent:]
        for name, value in zip(self.SCALARS, self._values):
            setattr(state, name, value)


# What one pass returns: STATUS is "done" (the map parts are set) or "restart"
# (they are None: the pass ended to have the openers in SETTLE settled as not
# opened); REPAREN lists the openers the pass newly read as two parentheses;
# TAIL_SOURCE (a "done" pass) is the offset of the first `<<` whose delimiter
# word could not be read, None without one; AMBIGUOUS (a "done" pass) says an
# extended-glob parenthesis was met directly inside an array, so the other
# reading could differ (P14), and EXT_LINES is the ascending tuple of the
# offsets of the lines it was met on (empty exactly when AMBIGUOUS is false).
# BODY_BOUNDS (a "done" pass) is the ascending tuple of the body boundaries the
# pass met (LexMap.body_bounds); the pass the whole-text restart reading drives
# returns what the resumed one does. BODIES is the tuple of the offsets of the
# unseparated reserved words the pass read (see _LexPassState).
# The pass never changes the opener sets it was given; the caller adds SETTLE
# and REPAREN to them for the next pass.
_LexPassResult = collections.namedtuple(
    "_LexPassResult",
    [
        "status", "regions", "ops", "candidates", "encountered", "settle",
        "reparen", "iterations", "tail_source", "ambiguous", "ext_lines",
        "body_bounds", "bodies",
    ],
)


def _lex_pass(
    text, mode, settled, reparen, lines, budget, extglob=False, whole_restart=False
):
    """ONE left-to-right pass of lex_shell(). SETTLED are the openers earlier
    passes settled as not opened (P4) and REPAREN the `((` / `$((` openers
    earlier passes found to close without an adjacent `))`, which are read as
    two parentheses; neither set is changed. LINES is the line index when
    here-document bodies are to be skipped (None otherwise); EXTGLOB is the
    reading of an extended-glob parenthesis inside an array (P14). Returns a
    _LexPassResult: status "done" with the map parts, or status "restart" when
    this pass learned of openers to settle (SETTLE); either way its REPAREN
    holds the openers this pass newly found to close without an adjacent `))`.
    Raises LexBudgetExceeded past BUDGET iterations and LexUnmatchedSubscript
    when a subscript's `]` never comes.

    An opener that closes without an adjacent `))` is added to the pass's own
    set of found openers and the pass resumes at it, read as two parentheses
    (see "Work bound" above, and _LexResumeSnapshot for what the resume takes
    back); it never ends the pass. WHOLE_RESTART turns that off for the
    reference reading the agreement test compares with: the pass then ends
    with status "restart" and that opener as its REPAREN at the first such
    close, and the caller reads the whole text again.

    The grammar state a shell-rule frame carries (CMD, RW, CS and the small
    markers on _LexFrame) is advanced one word at a time by word_transition():
    it is what decides, by P3 and P10, whether a bare `((` is arithmetic.

    Here-document bodies (P6, P11). A real operator is queued in HD_PENDING
    with the region sequence number it was registered at (HD_SEQS; every
    pushed region gets the next number, RSEQ holds the numbers of the regions
    open now). While operators are pending, HD_TRIGGER is the offset of the
    next line start and no scan reads past it (LIMIT). When the lexer arrives
    there, an operator takes its body from that line on exactly when no
    region opened after it is still open -- the topmost open region's number
    is not above its own -- and the newline just read was no backslash-newline
    line continuation; otherwise the operator stays pending and the next line
    start becomes the trigger. A region that encloses the operator was open
    when it registered and so never defers it. A newline inside the
    parentheses of a `=~` right-hand side (Bash reads them as one word) starts
    no body either: the operators wait for the first line start after the
    parentheses have closed.

    Discarded line (P13). A `<<` / `<<-` whose innermost open context is an
    array compound assignment (kind `array`: the `(` of `NAME=(` / `NAME+=(`
    at an assignment position, or of the same word as an argument of
    `declare` / `typeset` / `local` / `export` / `readonly`) is a syntax
    error in bash. Bash drops the rest of that physical line and reads the
    next line as a fresh command line, so the `<<` is no operator and the
    line it is on -- through the first newline after it, whatever a quote,
    substitution, comment or backslash-newline opened on it would do -- is
    DISCARDED (DISCARD_END is that newline's offset): no operator on it takes
    a body (the ones registered before the `<<` stay in the map without one --
    the pending record is emptied, never re-read -- and the later ones are not
    registered at all), and at the newline every open context is cleared by
    end_discard() -- a quote or substitution still open there ends at the
    newline with CLOSED False, an open expansion that has no such end is
    settled as not opened like an unterminated one at the end of the text --
    and the next line is read at the top level, command position. A `<<` in a
    context nested in the array (a substitution, a quote) is not at that
    position and is read as before.

    Subscripts and extended-glob parentheses (P14). A word at an assignment
    position that starts with `NAME[`, and a word inside an array that starts
    with `[`, have the bracketed part read to the matching `]` the way bash
    reads it (a `subscript` frame: quotes, `$(`, `${`, `$((`, backquotes and
    nested brackets are matched; blanks, `<<` and the other operator
    characters are part of the subscript, and a `<<` in it is never an
    operator and never starts a discarded line). The `=(` / `+=(` after the
    `]` of a `NAME[...]` word opens an array like `NAME=(` does. A `(` directly
    after one of `?*+@!` inside one word of an array is an extended-glob
    parenthesis: with EXTGLOB true it is a pattern group (an `extglob` frame,
    read to its matching `)`), with it false it is the syntax error a bare `(`
    is. A subscript still open at the end of the text raises
    LexUnmatchedSubscript."""
    n = len(text)
    state = _LexPassState(
        _LexFrame("btop" if mode == "heredoc-body" else "top", 0, None, None, True), n
    )
    # From this offset on no comment, no `<<` operator and no array subscript
    # is opened: the earliest settled opener, until a `<<` whose delimiter word
    # cannot be read is met (a tail source, which moves it to its own offset).
    state.tail_start = min(settled) if settled else None
    # The collections of the state, held under their own names (a resume cuts
    # them back in place, never rebinds them).
    regions = state.regions
    ops = state.ops
    candidates = state.candidates
    encountered = state.encountered
    stack = state.stack
    rseq = state.rseq
    hd_pending = state.hd_pending
    hd_seqs = state.hd_seqs
    discard_unclosed = state.discard_unclosed
    # The backtick frame open when the discarded line began (None for none).
    discard_bt = [None]
    new_reparen = state.reparen_found
    i = 0

    def as_two_parentheses(opener):
        return opener in reparen or opener in new_reparen

    def ending(settle):
        return _LexPassResult(
            "restart", None, None, None, None, tuple(settle), frozenset(new_reparen),
            state.iterations, None, False, (), (),
        )

    def tail_gate(opener, offset):
        """The tail gate: whether an opener of kind OPENER (one of
        _LEX_TAIL_START_OPENERS or _LEX_TAIL_SOURCE_OPENERS) at OFFSET may open
        in the pass state as it stands. A tail-start opener may not from the
        tail start on (OFFSET is where the opener begins; for an assignment-
        word subscript, where its word begins); a tail-source opener may not
        once a tail source has been met, wherever it lies. This is the only
        place of the pass that compares an offset with the tail start or tests
        the tail source for an opener's sake; what keeps the two up to date
        (the initial tail start, a tail source being met, the end of a
        discarded line) is the pass's own bookkeeping and stays where it is.
        A refused opener is literal text, and the caller lists it in
        UNOPENED."""
        if opener in _LEX_TAIL_SOURCE_OPENERS:
            return state.tail_source is None
        if opener in _LEX_TAIL_START_OPENERS:
            return state.tail_start is None or offset < state.tail_start
        raise ValueError("unknown opener kind: %r" % (opener,))

    def new_region(kind, start, f):
        parent = f.reg
        if parent is None:
            anc = None
        else:
            anc = parent if regions[parent][0] in LEX_SUBSTITUTION_KINDS else regions[parent][5]
        regions.append([kind, start, None, parent, True, anc])
        return len(regions) - 1

    def push(f, kind, region_kind, start, cmd=False, depth=0):
        # What resuming from an arithmetic opener takes back is captured
        # before anything of the opener is pushed.
        snap = _LexResumeSnapshot.capture(state) if kind == "arith" else None
        idx = new_region(region_kind, start, f)
        frame = _LexFrame(kind, start, idx, idx, cmd, depth)
        frame.snap = snap
        stack.append(frame)
        state.seq += 1
        rseq.append(state.seq)

    def close(f, end):
        regions[f.region][2] = end
        stack.pop()
        rseq.pop()
        if f.kind == "sq":
            _lex_quote_candidates(
                text, f.start + 1, end - 1, f.region, regions[f.region][5], candidates
            )
        elif f.kind == "ansi":
            _lex_quote_candidates(
                text, f.start + 2, end - 1, f.region, regions[f.region][5], candidates
            )

    # The offsets of the backticks no backslash pair takes, ascending: the ones
    # a backtick substitution can end at. Built once, on the first backtick met.
    unescaped = None

    def backtick_extent(start):
        """Where the backtick substitution the backtick at START opens ends: the
        offset of the next backtick after START that is not escaped (it is the
        second character of a backslash pair read from START + 1 on), or N when
        there is none, the substitution then running to where the reading
        ends. bash finds this end before it reads the content as a script, so
        no quote, comment or expansion inside the content takes part in it.
        One index of the text serves every substitution: a lookup is a
        bisection, never a rescan."""
        nonlocal unescaped
        if unescaped is None:
            unescaped = [m.end() - 1 for m in _LEX_UNESCAPED_BACKTICK.finditer(text)]
        k = bisect.bisect_right(unescaped, start)
        return unescaped[k] if k < len(unescaped) else n

    def set_limit():
        """LIMIT, the offset no scan reads past: the next line start while
        here-document operators are pending, the end of the discarded line
        while one is being read, and the end of the extent of the backtick
        substitution open now, whichever of them is first (the end of the text
        otherwise)."""
        limit = n
        if state.discard_end is not None:
            limit = state.discard_end
        elif state.hd_trigger is not None:
            limit = state.hd_trigger
        if state.bt_end is not None and state.bt_end < limit:
            limit = state.bt_end
        state.limit = limit

    def open_backtick(f, i):
        """The backtick at I opens a backtick substitution on top of F. Its
        extent is fixed here, before any of its content is read, and the
        reading is bound by it (end_extent())."""
        push(f, "backtick", "backtick-substitution", i, cmd=True)
        state.bt_end = backtick_extent(i)
        set_limit()

    def end_extent():
        """The reading is at the backtick that ends the substitution open now
        (BT_END). Every frame opened inside it and still open ends here
        unclosed -- its region ends at the backtick, not closed; the openers
        that cannot end that way (the parameter form `${`, `$((`, `$[`, `$'`)
        are settled with the rest at the end of the pass, as at the end of the
        text -- and the here-document operators registered inside it that still
        wait for a body get none: a line after the backtick is never a body
        line of them. The backtick then closes the substitution, which stays a
        closed span; the frame below goes on after it."""
        end = state.bt_end
        while stack[-1].kind != "backtick":
            fu = stack.pop()
            if fu.kind not in ("group", "array"):
                rseq.pop()
            if fu.kind in ("param", "arith", "bracket", "ansi"):
                discard_unclosed.append(fu.start)
            if fu.region is not None:
                region = regions[fu.region]
                region[2] = end
                region[4] = False
                if fu.kind == "sq":
                    _lex_quote_candidates(
                        text, fu.start + 1, end, fu.region, region[5], candidates
                    )
        cut = bisect.bisect_left(hd_seqs, rseq[-1])
        if cut < len(hd_pending):
            del hd_pending[cut:]
            del hd_seqs[cut:]
            if not hd_pending:
                state.hd_trigger = None
        if state.discard_end is not None and stack[-1] is discard_bt[0]:
            # The discarded line began inside this substitution: the syntax
            # error was the substitution's own, and it ends here.
            state.discard_end = None
            discard_bt[0] = None
        close(stack[-1], end + 1)
        state.bt_end = None
        set_limit()
        return end + 1

    def open_bare(f, kind, start, named=False, bound=False):
        """P14: a `subscript` (at its `[`) or `extglob` (at its `(`) frame on
        top of F. An `extglob` frame, and a BOUND subscript (a declaration-
        builtin argument), have no region of their own -- regions opened
        inside them hang under F's; any other subscript owns an
        `array-subscript` region from its `[`. Either way the frame counts as
        an open context for the here-document bodies pending before it, as a
        region does, so it takes a region sequence number."""
        if kind == "subscript" and not bound:
            idx = new_region("array-subscript", start, f)
            child = _LexFrame(kind, start, idx, idx, depth=1)
        else:
            child = _LexFrame(kind, start, None, f.reg, depth=1)
        child.named = named
        child.bound = bound
        stack.append(child)
        state.seq += 1
        rseq.append(state.seq)

    def close_bare(f, end=None):
        """The frame F opened by open_bare() ends (at END, its region's end):
        the word of the frame below goes on after it."""
        if f.region is not None:
            regions[f.region][2] = end
        stack.pop()
        rseq.pop()
        stack[-1].in_word = True

    def close_subscript(f, after):
        """F's subscript ends with the `]` just before AFTER. After the `]` of
        a `NAME[...]` word, `=(` / `+=(` open an array compound assignment (the
        `(` sets ARR_END); any other `=` / `+=` makes it an assignment word,
        and anything else makes it no assignment word at all."""
        close_bare(f, after)
        if f.named:
            parent = stack[-1]
            op_at = after
            while text.startswith("\\\n", op_at):
                op_at += 2
            if text.startswith("+", op_at):
                # A line continuation may also separate the `+` from the `=`.
                op_at += 1
                while text.startswith("\\\n", op_at):
                    op_at += 2
                op_at = op_at + 1 if text.startswith("=", op_at) else -1
            elif text.startswith("=", op_at):
                op_at += 1
            else:
                op_at = -1
            paren = op_at
            while op_at >= 0 and text.startswith("\\\n", paren):
                paren += 2
            if op_at >= 0 and paren < n and text[paren] == "(":
                parent.arr_end = paren
            elif op_at < 0:
                parent.asg = False

    def logical_word(i, end):
        """The logical word of the word whose first plain run is TEXT[I:END]
        when a backslash-newline follows that run directly: bash removes every
        backslash-newline before it splits words, so the plain text goes on
        across them. Returns None when no line continuation follows (the
        logical word is the run itself); else the tuple (TEXT, LSTARTS,
        OSTARTS, LAST_END, COMPLETE): the logical plain text -- the runs
        joined with each skipped backslash-newline dropped -- LSTARTS the
        index in it where each run begins and OSTARTS the offset in the
        original input of the same run, LAST_END the offset after the last
        run, and COMPLETE whether the plain text ends at a word boundary.
        Any other boundary (a quote, an expansion, an operator, a blank, an
        escape that is no continuation) ends the plain text as it does
        without continuations. A backslash-newline whose newline ends the
        discarded line is no continuation (the main loop reads it the same
        way). The text is read once, left to right, and every step is counted
        against the work bound of the pass."""
        stop = n if state.discard_end is None else state.discard_end
        parts = None
        lstarts = None
        ostarts = None
        size = end - i
        last_end = end
        q = end
        while True:
            p = q
            while p + 2 <= stop and text.startswith("\\\n", p):
                p += 2
                state.iterations += 1
            if p == q:
                break
            state.iterations += 1
            if state.iterations > budget:
                raise LexBudgetExceeded()
            m = _LEX_WORD_RUN.match(text, p, stop)
            if m is None:
                # No plain run after the continuations: the plain text ends.
                q = p
                break
            q = m.end()
            if parts is None:
                parts = [text[i:end]]
                lstarts = [0]
                ostarts = [i]
            lstarts.append(size)
            ostarts.append(p)
            parts.append(text[p:q])
            size += q - p
            last_end = q
        if q == end:
            return None
        if parts is None:
            return (text[i:end], [0], [i], end, q >= n or text[q] in _LEX_WORD_END)
        return (
            "".join(parts), lstarts, ostarts, last_end,
            q >= n or text[q] in _LEX_WORD_END,
        )

    def word_transition(f, w, end, first=None, logical=None, start=-1):
        """F's grammar state advances over one word: W is its text when it
        is a plain, complete word, else None; END the offset after it; FIRST
        the plain run the word starts with (None for a word that starts with
        a quote, an expansion or an escape); LOGICAL the logical word (see
        logical_word()) when a line continuation follows FIRST and the word
        is at a position where it is judged, else None; START the offset the
        word begins at (-1 where the caller reads no plain word: a boundary is
        recorded only for a word with one).

        The assignment-word judgment and the command-name classification read
        the logical word: the leading plain text with every line continuation
        bash removes skipped. For a word without one they read FIRST and W,
        as they always did. The offsets the judgment records (ARR_END,
        SUB_AT) stay offsets in the original input.

        P10 (FR3). RW says the word comes directly after a closer (or after
        the NAME of a `for` / `select`): a reserved word of
        _LEX_AFTER_CLOSER_WORDS is recognized there and handled as at a
        command position, any other word is an argument. `]]` closes a
        conditional command opened at a command position (COND); `fi`,
        `done`, `esac` and `}` at a command position are closers themselves
        and set RW for the word after them; the word after `coproc` is the
        coprocess NAME unless it begins a compound command, and the position
        after the NAME -- like the one after `function NAME` -- is a command
        position. Directly after `time` a `-p` is an option (the command
        position stays and the marker records that it was seen) and a `--`
        ends the options; directly after `time -p` only `--` is an option, so
        any other word -- a second `-p` included -- is the command word and
        ends the command position like every other command word. In every
        case a `--` keeps the command position and clears the marker.

        Body boundary (paren-unseparated-then-body). Where the P10 rule
        recognizes a bare `then`, `do`, `else` or `elif` (W, a plain word
        never quoted or escaped) and the pending state's origin RW_BODY says a
        command-position subshell or an arithmetic command closed right before
        it, the offset START is recorded in the pass state's BODY_BOUNDS. The
        origin is read here and cleared with RW; a word read after a redirection
        target (the early return below) leaves both as they were, exactly as RW
        always did.

        The conditional command (dbracket-unseparated-then-body). `]]` closes a
        conditional opened at a command position (COND) unless it is the first
        word of a `=~` right-hand side (RX 1): that word, and everything up to
        a blank at depth 0, is the pattern (see the main loop for how the rest
        of the right-hand side is read). The offset of the word that follows
        the closer directly -- CL is the offset after the `]]` -- is recorded
        in BODIES when it is `then`, `do`, `else` or `elif` and only blanks
        and line continuations lie between: Bash reads it as the reserved word
        although no `;` or newline stands before it. A redirection, a
        parenthesis or any other word between them leaves it a plain word
        (`[[ x ]] >f then` is a syntax error in Bash). The operator state
        (COP) is set up only where a conditional is opened, a `[[` read at a
        command position: a `[[` read while one is open is an operand word,
        and the `=~` after it is the binary operator.

        P13. A word at a command position or after assignment words only
        (ASG) is in assignment position; one after a declaration builtin, or
        `eval`, `let` or `alias` (DECL) is in declaration-argument position.
        A `NAME=` / `NAME+=` word in either position that a `(` follows
        directly sets ARR_END to its end: that `(` opens an array compound
        assignment. P14: a `NAME[` word in either position sets SUB_AT to the
        offset of its `[`, where a subscript frame opens; its `]` followed by
        `=(` / `+=(` sets ARR_END. The `NAME[` test reads the word's leading
        characters with every backslash-newline pair removed (the logical
        word, round 2 deferred FR4), so a name that holds continuations opens
        its subscript at the original offset of the `[`."""
        if f.redir:
            # The target word of a redirection: it is no command or
            # assignment word and leaves the grammar state as it was.
            f.redir = False
            f.prev_plain = False
            return
        if logical is not None and logical[4]:
            # A complete logical word (line continuation after the first
            # run) is the word the reserved-word classification reads.
            w = logical[0]
        time_p = f.time_p
        kw = f.kw
        rw = f.rw
        rw_body = f.rw_body
        rd_cmd = f.rd_cmd
        nosub = f.nosub and not f.cmd
        closed_at = f.cl
        f.cl = -1
        # Whether this word opens a conditional expression: a `[[` read at a
        # command position. A `[[` read while one is open is an operand.
        opened = False
        in_pattern = f.rx == 1
        if in_pattern:
            # The first word of a `=~` right-hand side: a pattern, never a
            # closer or a reserved word.
            f.rx = 2
            f.rxd = 0
        f.time_p = False
        f.kw = ""
        f.rw = False
        f.rw_body = False
        f.prev_plain = False
        cs = f.cs
        top = cs[-1] if cs else None
        if rw and not f.cmd and w in _LEX_AFTER_CLOSER_WORDS:
            f.cmd = True
            if (
                rw_body
                and start >= 0
                and w in _LEX_BODY_WORDS
                and (top is None or top == "body")
            ):
                state.body_bounds.append(start)
            if w in _UNSEPARATED_BODY_WORDS and closed_at >= 0:
                word_start = end - len(first)
                if _LEX_CLOSER_GAP.fullmatch(text, closed_at, word_start):
                    state.bodies.append(word_start)
        assign_pos = f.cmd or f.asg
        decl_pos = f.decl and not f.cmd
        if f.cmd:
            f.asg = False
            f.decl = False
            f.nosub = False
        if f.cond and not in_pattern and w == "]]":
            f.cond = False
            f.cmd = False
            f.rw = True
            f.cl = end if logical is None else logical[3]
        elif top == "await_subject":
            cs[-1] = "await_in"
            f.cmd = False
        elif top == "await_in":
            cs[-1] = "pattern_first"
            f.cmd = False
        elif top == "pattern_first" or top == "pattern_next":
            if w == "esac":
                rest = end
                while rest < n and text[rest] in " \t":
                    rest += 1
                if top == "pattern_first" and rest < n and text[rest] == ")":
                    cs[-1] = "pattern_rest"
                else:
                    cs.pop()
                    f.cmd = False
                    f.rw = True
            else:
                cs[-1] = "pattern_rest"
        elif top == "pattern_rest":
            pass
        elif f.fn_p:
            f.fn_p = False
            f.cmd = True
            f.prev_plain = True
        elif time_p == 1 and w == "-p":
            # The one `-p` `time` takes: the command position is kept and
            # F.TIME_P records it, so only a `--` can follow as an option.
            f.time_p = 2
        elif time_p and w == "--":
            # The end of `time`'s options: the command position is kept and
            # F.TIME_P, cleared above, stays cleared, so no later `-p` or `--`
            # is an option.
            pass
        elif kw == "for" or kw == "select":
            f.cmd = False
            f.rw = True
        elif kw == "coproc" and (w is None or w not in _LEX_COPROC_COMPOUND):
            f.cmd = True
        elif f.cmd and w is not None and not rd_cmd:
            if w == "esac":
                if cs:
                    cs.pop()
                f.cmd = False
                f.rw = True
            elif w == "case" and tail_gate("case-construct", end - len(w)):
                # After a tail source the gate refuses the construct: the
                # word is read as the ordinary command word it falls through
                # to below, and the words after it are arguments.
                cs.append("await_subject")
                f.cmd = False
            elif w in _LEX_COMMAND_KEEPERS:
                f.time_p = 1 if w == "time" else 0
                if w == "coproc":
                    f.kw = "coproc"
                elif w == "{" and f.kind == "bracecmd":
                    # A `{` group opened inside a command form: the `}` that
                    # closes it is not the form's own (FR7).
                    f.braces += 1
            elif w == "function":
                f.fn_p = True
                f.cmd = False
            elif w == "for" or w == "select":
                f.kw = w
                f.cmd = False
            elif w == "fi" or w == "done" or w == "}":
                f.cmd = False
                f.rw = True
            elif w == "[[":
                f.cond = True
                f.cmd = False
                opened = True
            else:
                f.cmd = False
                f.prev_plain = True
        else:
            f.cmd = False
        if (f.cond or f.dbl) and not in_pattern:
            if opened or w == "]]":
                # The operator state of a conditional expression starts where
                # one is opened (a `[[` at a command position). A `[[` read
                # inside an open one is an ordinary operand word, read below
                # like any other: it neither resets the state nor opens a
                # nested expression, so the `=~` after it is the binary
                # operator.
                f.cop = 0
            elif f.cop == 3:
                # The operand a unary or binary operator was owed.
                f.cop = 0
            elif w == "!" and f.cop == 0:
                pass
            elif f.cop == 1 and w == "=~":
                # Only a binary `=~` takes a right-hand side; the word after
                # it is that right-hand side.
                f.rx = 1
                f.cop = 0
            elif f.cop == 1 and w is not None and (
                w in ("==", "!=", "=", "<", ">")
                or (len(w) == 3 and w[0] == "-" and w[1:] in
                    ("eq", "ne", "lt", "le", "gt", "ge", "nt", "ot", "ef"))
            ):
                f.cop = 3
            elif f.cop == 0 and w is not None and len(w) == 2 and w[0] == "-" and w[1] in "abcdefghkprstuwxGLNOSznovR":
                f.cop = 3
            else:
                f.cop = 1
        # The word the assignment-word judgment and the command-name
        # classification read: the logical word when a line continuation
        # follows the first run, else the first run itself. An index in it
        # maps to its offset in the original input through LW_STARTS and
        # LW_OFFSETS (_lex_original_offset()).
        if logical is None:
            lw = first
            lw_end = end
            name = w
        else:
            lw, lw_starts, lw_offsets, lw_end, lw_complete = logical
            name = lw if lw_complete else None

        def sub_offset(sub_name):
            if logical is None:
                return end - len(first) + sub_name.end() - 1
            return _lex_original_offset(lw_starts, lw_offsets, sub_name.end() - 1)

        array_word = False
        sub_open = -1
        if (
            lw is not None
            and state.discard_end is None
            and not nosub
            and tail_gate("assignment-subscript", end - len(first))
        ):
            # No subscript is read from the tail start on (round 2 residuals,
            # FR3): its `[` stays literal there, as every opener does. The
            # logical word is the one tested, whatever line continuations the
            # name holds (round 2 deferred, FR4).
            sub_name = _LEX_SUBSCRIPTED_NAME.match(lw)
            if sub_name is not None:
                sub_open = sub_offset(sub_name)
        if assign_pos:
            if lw is not None and _LEX_ASSIGN_WORD.match(lw):
                f.asg = True
                f.decl = False
                array_word = _LEX_ASSIGN_WORD.fullmatch(lw)
            elif sub_open >= 0:
                # `NAME[`: an assignment word when the `=` / `+=` follows the
                # subscript's `]`, which close_subscript() finds out; until
                # then it is taken for one, and the subscript opens at its `[`.
                f.asg = True
                f.decl = False
                f.sub_at = sub_open
                f.sub_bound = False
            else:
                f.asg = False
                f.decl = name in _LEX_DECLARATION_BUILTINS
        elif decl_pos:
            if sub_open >= 0:
                # In a declaration-builtin argument bash reads the word with
                # the ordinary word rules: the subscript is BOUND, ending with
                # the word at an unquoted blank or metacharacter.
                f.sub_at = sub_open
                f.sub_bound = True
            else:
                array_word = lw is not None and _LEX_ASSIGN_WORD.fullmatch(lw)
        if not f.asg:
            f.rd_cmd = False
            f.nosub = False
        if array_word:
            # Line continuations between the `=` and the `(` are removed by
            # bash before it reads the word: skip them, keeping the offset
            # of the `(` in the original text.
            paren = lw_end
            while text.startswith("\\\n", paren):
                paren += 2
            if paren < n and text[paren] == "(":
                f.arr_end = paren

    def mark_redirect(f):
        """A redirection operator was read: the next word is its target. One
        read at the command position turns off reserved words for the rest of
        the simple command (RD_CMD); one read after an assignment word ends
        the positions where a `NAME[` word opens a subscript (NOSUB; bash
        5.3)."""
        f.redir = True
        if f.cmd:
            f.rd_cmd = True
        elif f.asg:
            f.nosub = True

    def start_word(f, i):
        if not f.in_word:
            word_transition(f, None, i)
            f.in_word = True

    def reserved_position(f):
        """Whether the next word of the shell-rule frame F sits where bash
        recognizes a reserved word: at a command position, or directly after a
        closer (`)`, `fi`, `done`, `esac`, `}`) -- the positions at which
        word_transition() takes a `}` for a closer. A redirection read at the
        command position, a case subject or pattern, and the name after
        `for` / `select` / `coproc` / `function` are none of them."""
        if f.redir or f.rd_cmd or f.fn_p or f.kw:
            return False
        cs = f.cs
        if cs and cs[-1] != "body":
            return False
        return f.cmd or f.rw

    def skip_pairs(j):
        """J moved past any run of backslash-newline pairs: bash removes them
        before it reads the characters around them (round 2 deferred, task0007).
        The look-ahead never passes the current reading's bound: the end of the
        text, or -- on a discarded line (P13) -- the newline that ends the line,
        which is no continuation."""
        while text.startswith("\\\n", j) and j + 1 != state.discard_end:
            j += 2
        return j

    def in_regex_parens(f):
        """Whether the frame F is inside the parentheses of the right-hand
        side of a `=~` (RX 2, RXD the depth of the parentheses it has opened):
        Bash reads them as one matched pair, a word that holds blanks, newlines
        and every operator character."""
        return f.rx == 2 and f.rxd > 0

    def past(i, r):
        """R, the offset the pass goes on at after the opener the `$` at I
        started, which may lie past backslash-newline pairs the look-ahead
        skipped. A pair the look-ahead skipped that ends at the line start the
        pending here-document operators are looked at again at is a
        continuation, as one the loop reads itself: it never starts a body
        (P11)."""
        trigger = state.hd_trigger
        if trigger is not None and i < trigger <= r:
            state.cont_at = trigger
        return r

    def dollar(i, f, in_quotes, body_literal):
        """The `$` at I: open the expansion it starts, or consume the special
        parameter it names; returns the offset to continue at (P1-P3). Bash
        removes backslash-newline before it reads, so the character after the
        `$` -- and the second `(` of `$((`, and the character after `${` -- is
        looked for past any run of such pairs (round 2 deferred, task0007);
        the region starts at the `$`."""
        p = skip_pairs(i + 1)
        c2 = text[p] if p < n else ""
        if c2 == "(":
            p2 = skip_pairs(p + 1)
            if p2 < n and text[p2] == "(":
                if i in settled:
                    # Settled as unclosed: literal text, read on after it.
                    encountered.append(i)
                    return past(i, p2 + 1)
                if not tail_gate("arithmetic-expansion", i):
                    # Refused after a tail source: the arithmetic reading is
                    # not taken, but bash may re-read `$((` as `$(` + `(`, so
                    # open the command substitution and let the inner `(`
                    # be read as a group (inspects more text).
                    encountered.append(i)
                elif not as_two_parentheses(i):
                    push(f, "arith", "arithmetic-expansion", i, depth=2)
                    return past(i, p2 + 1)
            push(f, "cmdsub", "command-substitution", i, cmd=True)
            return past(i, p + 1)
        if c2 == "{":
            j2 = skip_pairs(p + 1)
            if j2 < n and text[j2] in _LEX_BRACE_COMMAND_FOLLOW:
                # The bash 5.3 command form `${ cmd; }` / `${|cmd; }` (FR7):
                # decided before any settle or tail decision. Its content is
                # read as commands from a command position; it is never
                # settled and never refused. A `${|` is read from after the
                # `|`.
                push(f, "bracecmd", LEX_BRACE_COMMAND_SUBSTITUTION, i, cmd=True)
                return past(i, j2 + 1 if text[j2] == "|" else j2)
            # The parameter form: the command form `${ ` / `${|` is decided
            # before this point (task0005) and is never refused.
            if i in settled or not tail_gate("parameter-expansion", i):
                encountered.append(i)
                return past(i, p + 1)
            push(f, "param", "parameter-expansion", i)
            return past(i, p + 1)
        if c2 == "[":
            if i in settled or not tail_gate("bracket-arithmetic", i):
                encountered.append(i)
                return past(i, p + 1)
            push(f, "bracket", "bracket-arithmetic", i, depth=1)
            return past(i, p + 1)
        if c2 == "'" and not in_quotes and not body_literal:
            if i in settled:
                encountered.append(i)
                return past(i, p + 1)
            if tail_gate("ansi-c-quote", i):
                push(f, "ansi", "ansi-c-quote", i)
                return past(i, p + 1)
        if (
            c2 == '"' and not in_quotes and not body_literal
            and tail_gate("locale-quote", i)
        ):
            push(f, "locale", "locale-quote", i)
            return past(i, p + 1)
        # No opener: a special parameter is read here only when the character
        # follows the `$` directly; after a pair the loop reads the pair and
        # the `$` again, which keeps more of the text inspected.
        c1 = text[i + 1] if i + 1 < n else ""
        if c1 and c1 in _LEX_SPECIAL_PARAMETERS:
            return i + 2
        return i + 1

    def register_operator(i, word):
        """A real here-document operator at I, its delimiter word read as
        WORD = (end, delimiter, quoted): queue it for a body (P11). Its body
        is not looked up here -- where it begins depends on the newlines read
        after it."""
        op = [i, word[0], word[1], word[2], None, None, None]
        ops.append(op)
        if lines is None:
            return
        if not hd_pending:
            starts = lines.starts
            k = bisect.bisect_right(starts, i)
            state.hd_trigger = starts[k] if k < len(starts) else None
            set_limit()
        hd_pending.append(op)
        hd_seqs.append(state.seq)

    def begin_discard(i):
        """The `<<` at I is at direct position in an array: the line it is on
        becomes the discarded line. No scan reads past its newline (LIMIT).
        The operators still pending -- the line's own before the `<<`, and
        any an earlier line left waiting -- are dropped without a body, now:
        the pending record is emptied, nothing is re-read, and no line start
        before the newline can hand out a body."""
        newline = text.find("\n", i)
        state.discard_end = n if newline == -1 else newline
        discard_bt[0] = None
        if state.bt_end is not None:
            for k in range(len(stack) - 1, 0, -1):
                if stack[k].kind == "backtick":
                    discard_bt[0] = stack[k]
                    break
        cut = 0
        if discard_bt[0] is not None:
            # Inside a backtick: bash reads its content only when it expands
            # it, so the syntax error does not discard the outer line. Only
            # the operators registered inside the extent are dropped; the
            # ones registered before the backtick stay.
            above = sum(
                1 for f in stack[k:] if f.kind not in ("group", "array")
            )
            ridx = len(rseq) - above
            if 0 <= ridx < len(rseq):
                cut = bisect.bisect_left(hd_seqs, rseq[ridx])
        del hd_pending[cut:]
        del hd_seqs[cut:]
        if not hd_pending:
            state.hd_trigger = None
        set_limit()

    def end_discard():
        """The discarded line ends (at DISCARD_END): every open context is
        cleared and the next line is read at the top level, command position.
        The openers of the expansions that cannot end at the newline are
        collected in DISCARD_UNCLOSED: the pass goes on, and at its end they
        are settled together with the rest, so many discarded lines cost no
        more passes than one."""
        end = state.discard_end
        if state.tail_start is not None and state.tail_start < end:
            # An opener left unclosed on this discarded line reaches no
            # further than its newline: the lines after it are read with
            # only the later unclosed openers in force. A tail source (a
            # `<<` whose delimiter word cannot be read) stays in force.
            later = [s for s in settled if s >= end]
            if state.tail_source is not None:
                later.append(state.tail_source)
            state.tail_start = min(later) if later else None
        if text[end - 1] == "\\" and not (
            regions and regions[-1][0] == "comment" and regions[-1][2] == end
        ):
            # A backslash ends the line (inside a quote it consumed the
            # newline, in a word it never began a continuation): the view
            # must not read it as an escape of the newline.
            idx = new_region(LEX_DISCARDED_CONTINUATION, end - 1, stack[-1])
            regions[idx][2] = end
        # A backtick substitution open now keeps its frame and its extent: the
        # discarded line ends inside it, and only what was opened above its
        # frame is cleared. The extent was fixed when it opened and the
        # backtick that ends it still ends it.
        # Only a backtick that was already open when the line began is kept; one
        # opened on the discarded line goes with the line.
        keep = 1
        if state.bt_end is not None and discard_bt[0] is not None:
            for k in range(len(stack) - 1, 0, -1):
                if stack[k] is discard_bt[0]:
                    keep = k + 1
                    break
        discard_bt[0] = None
        cut_quotes = []
        for f in stack[keep:]:
            if f.kind in ("param", "arith", "bracket", "ansi"):
                discard_unclosed.append(f.start)
            if f.region is None:
                continue
            region = regions[f.region]
            region[2] = end
            region[4] = False
            if f.kind == "sq":
                _lex_quote_candidates(text, f.start + 1, end, f.region, region[5], candidates)
            if f.kind in ("sq", "dq", "locale"):
                cut_quotes.append(f.region)
        if cut_quotes:
            # A quote still open at the newline is no quote: its region
            # shrinks to the opening character (hidden from shlex) and what
            # it held belongs to the region around it, so the text after the
            # opener is read as the commands it is. The stack is ordered, so
            # one pass over the regions after the first quote does it.
            hoist = {}
            for q in cut_quotes:
                parent = regions[q][3]
                hoist[q] = hoist.get(parent, parent)
            for k in range(cut_quotes[0] + 1, len(regions)):
                parent = regions[k][3]
                if parent in hoist:
                    regions[k][3] = hoist[parent]
            for q in cut_quotes:
                region = regions[q]
                region[0] = LEX_DISCARDED_QUOTE
                # The opening character, or -- for `$"` -- both its characters
                # and any backslash-newline pairs between them.
                region[2] = (
                    text.index('"', region[1]) + 1
                    if text[region[1]] == "$"
                    else region[1] + 1
                )
        dropped = sum(1 for f in stack[keep:] if f.kind not in ("group", "array"))
        del stack[keep:]
        if dropped:
            del rseq[len(rseq) - dropped:]
        if keep == 1:
            del rseq[:]
            state.bt_end = None
        base = stack[-1]
        base.cmd = True
        base.cs = []
        base.in_word = False
        base.prev_plain = base.time_p = False
        base.kw = ""
        base.fn_p = False
        base.rw = False
        base.rw_body = False
        base.cond = False
        base.dbl = False
        base.rx = 0
        base.rxd = 0
        base.cl = -1
        base.asg = base.decl = False
        base.arr_end = -1
        base.redir = False
        base.rd_cmd = False
        base.nosub = False
        base.sub_at = -1
        state.discard_end = None
        set_limit()

    while i < n:
        state.iterations += 1
        if state.iterations > budget:
            raise LexBudgetExceeded()
        if state.discard_end is not None and i >= state.discard_end:
            # The newline that ends the discarded line (a backslash or a quote
            # may have consumed it already): everything open is cleared and
            # the next line starts at the top level.
            newline = state.discard_end
            end_discard()
            i = max(i, newline + 1)
            continue
        if state.hd_trigger is not None and i >= state.hd_trigger:
            # A line start with here-document operators pending (P11). The
            # operators whose registration-time regions are all that is
            # open now (the pending list is in registration order, so they
            # are a suffix of it) take their bodies from this line on, in
            # operator order; the others -- and all of them after a
            # backslash-newline -- wait for the next line start.
            boundary = state.hd_trigger
            starts = lines.starts
            if in_regex_parens(stack[-1]):
                # A newline inside the parentheses of a `=~` right-hand side
                # starts no body: Bash reads the parentheses as one word, and
                # gathers the pending bodies at the first newline after it,
                # so the operators wait for the line start after the
                # parentheses have closed.
                cut = len(hd_pending)
            elif boundary == state.cont_at:
                cut = len(hd_pending)
            else:
                cut = bisect.bisect_left(hd_seqs, rseq[-1] if rseq else 0)
            if cut < len(hd_pending):
                hd_next = bisect.bisect_right(starts, boundary) - 1
                jump = None
                for op in hd_pending[cut:]:
                    # `<<-` removes leading tabs from a line before it is
                    # compared with the delimiter, `<<` compares the line; an
                    # unquoted delimiter compares the line joined with the
                    # lines it continues into, and the close extent ends at
                    # the last of them.
                    found = lines.find_close(
                        text.startswith("-", op[0] + 2), op[2], op[3], hd_next
                    )
                    if found is not None and state.bt_end is not None:
                        # Inside a backtick extent (every operator that takes
                        # a body here was registered inside it): the close
                        # line lies inside it too, or the body never ends
                        # there -- a line after the closing backtick is never
                        # a body line.
                        close_next = found[1] + 1
                        if (starts[close_next] if close_next < len(starts) else n) > state.bt_end:
                            found = None
                    if found is not None:
                        close_first, close_last = found
                        op[4] = starts[hd_next]
                        op[5] = starts[close_first]
                        op[6] = starts[close_last + 1] if close_last + 1 < len(starts) else n
                        hd_next = close_last + 1
                        jump = op[6]
                del hd_pending[cut:]
                del hd_seqs[cut:]
                if jump is not None and jump > i:
                    i = jump
                stack[-1].in_word = False
            if hd_pending:
                k = bisect.bisect_right(starts, max(i, boundary))
                state.hd_trigger = starts[k] if k < len(starts) else None
            else:
                state.hd_trigger = None
            set_limit()
            continue
        if state.bt_end is not None and i >= state.bt_end:
            # The backtick that ends the backtick substitution open now: it
            # closes it, whatever is still open inside (see end_extent()).
            i = end_extent()
            continue
        f = stack[-1]
        kind = f.kind

        if kind in _LEX_SHELL_KINDS:
            c = text[i]
            if c in " \t":
                i = _LEX_WS.match(text, i, state.limit).end()
                if f.rx == 2:
                    if f.rxd:
                        # A blank inside the parentheses of a `=~` right-hand
                        # side is part of that word.
                        continue
                    f.rx = 0
                f.in_word = False
                continue
            if c == "\n":
                if f.rx:
                    if f.rx == 2 and f.rxd:
                        # So is a newline: Bash reads the parentheses of the
                        # right-hand side as one matched pair.
                        i += 1
                        continue
                    f.rx = 0
                f.cmd = kind != "array" and not (f.cond or f.dbl)
                f.in_word = False
                f.redir = False
                f.rd_cmd = False
                f.prev_plain = f.time_p = False
                f.kw = ""
                i += 1
                continue
            if c == "\\":
                if text.startswith("\n", i + 1):
                    if i + 1 == state.discard_end:
                        # The discarded line's own newline: no continuation;
                        # the line ends here (see the end of the line below).
                        i += 1
                        continue
                    # A line continuation: it never starts a here-document body (P11).
                    i += 2
                    state.cont_at = i
                    continue
                start_word(f, i)
                i += 2
                continue
            if c == "#" and not f.in_word and tail_gate("comment", i):
                end = text.find("\n", i, state.limit)
                if end == -1:
                    end = state.limit
                idx = new_region("comment", i, f)
                regions[idx][2] = end
                i = end
                continue
            if f.rx and c in "<>" and text.startswith("(", skip_pairs(i + 1)) and (
                i == 0 or text[i - 1] not in "<>" or in_regex_parens(f)
            ):
                # A process substitution in the right-hand side is expanded
                # (run) by Bash: keep the word going and let the process
                # substitution code below open its frame. Inside the
                # parentheses of the right-hand side the `<` or `>` before the
                # `(` opens it whatever character precedes it: the one before
                # it is a pattern character there.
                if f.rx == 1:
                    if not f.in_word:
                        word_transition(f, None, i)
                    f.in_word = True
                    f.rx = 2
                    f.rxd = 0
            elif f.rx and c in "()|;&<>":
                # The right-hand side of a `=~` (dbracket-unseparated-then-
                # body) is one word to Bash: it begins at its first character,
                # whatever that is, a `|` is part of it at any depth, a `(`
                # opens a matched pair that holds blanks, newlines and every
                # operator character up to its `)`, and only a `;`, `&`, `<`,
                # `>` or a `)` that closes no parenthesis of its own ends it.
                if f.rx == 1:
                    if c in "(|":
                        if not f.in_word:
                            word_transition(f, None, i)
                        f.in_word = True
                        f.rx = 2
                        f.rxd = 0
                    else:
                        f.rx = 0
                if f.rx == 2:
                    if c == "(":
                        f.rxd += 1
                        i += 1
                        continue
                    if c == "|":
                        i += 1
                        continue
                    if f.rxd:
                        if c == ")":
                            f.rxd -= 1
                        i += 1
                        continue
                    f.rx = 0
            if c == ";":
                # A `case` item terminator (`;;`, `;&`, `;;&`) is read on the
                # text with the line continuations removed, as Bash reads it:
                # `;` backslash-newline `;` is `;;`. END is where the item
                # that follows begins, the offset the shared layout starts it
                # at too; a lone `;` ends at its own character and leaves a
                # continuation after it to the loop.
                end = i + 1
                after = skip_pairs(i + 1)
                if after < n and text[after] == ";":
                    end = after + 1
                    amp = skip_pairs(end)
                    if amp < n and text[amp] == "&":
                        end = amp + 1
                elif after < n and text[after] in "&|":
                    end = after + 1
                step = end - i
                if kind == "array" and state.discard_end is None and tail_gate("discarded-line", i):
                    # `;` directly in an array compound assignment: a syntax
                    # error; this line is the discarded line (P13).
                    begin_discard(i)
                cs = f.cs
                if step > 1 and cs and cs[-1] == "body":
                    cs[-1] = "pattern_next"
                elif step == 1 and cs and cs[-1] in _LEX_CASE_PATTERN_STATES:
                    # A `;` that is no item terminator, read before the
                    # pattern's closing `)`: the pattern is dropped and what
                    # follows is read at a command position, as the statement
                    # shaping reads it (_drop_open_case_pattern()).
                    cs.pop()
                f.cmd = kind != "array"
                f.in_word = False
                f.redir = False
                f.rd_cmd = False
                f.prev_plain = f.time_p = False
                f.kw = ""
                # A continuation the terminator spans that ends at the line
                # start pending here-document operators are looked at again at
                # is a continuation: it never starts a body (P11).
                i = past(i, end)
                continue
            if c == "&" or c == "|":
                if kind == "array" and state.discard_end is None and tail_gate("discarded-line", i):
                    # `&` / `|` directly in an array compound assignment: a
                    # syntax error; this line is the discarded line (P13).
                    begin_discard(i)
                f.in_word = False
                f.redir = False
                f.rd_cmd = False
                if c == "&" and text.startswith("&>", i):
                    mark_redirect(f)
                    i += 3 if text.startswith("&>>", i) else 2
                    continue
                in_pattern = bool(f.cs) and f.cs[-1] in _LEX_CASE_PATTERN_STATES
                if in_pattern and c == "|" and not text.startswith("||", i):
                    # An alternative of the pattern (a `|&` is read the same
                    # way, its `&` taken with it).
                    i += 2 if text.startswith("|&", i) else 1
                    continue
                if in_pattern:
                    # `&&`, `||` or `&` before the pattern's closing `)`: the
                    # pattern is dropped and what follows is read at a command
                    # position, as the statement shaping reads it
                    # (_drop_open_case_pattern()).
                    f.cs.pop()
                op2 = skip_pairs(i + 1)
                if op2 < state.limit and (
                    text[op2] == c or (c == "|" and text[op2] == "&")
                ):
                    if (f.cond or f.dbl) and not (c == "|" and text[op2] == "&"):
                        # A new expression starts after `&&` / `||`
                        # (a line continuation may sit between the two).
                        f.cop = 0
                    i = op2 + 1
                else:
                    i += 1
                f.cmd = kind != "array" and not (f.cond or f.dbl)
                f.prev_plain = f.time_p = False
                f.kw = ""
                continue
            if c == "(":
                top_cs = f.cs[-1] if f.cs else None
                in_word = f.in_word
                f.in_word = False
                if top_cs == "pattern_first" or top_cs == "pattern_next":
                    # A leading `(` of a case item: bash does not treat a
                    # following `esac` as a reserved word.
                    f.cs[-1] = "pattern_rest"
                    i += 1
                    continue
                if kind == "array":
                    # The logical previous character: backslash-newline line
                    # continuations are removed before bash reads the word.
                    prev_j = i - 1
                    while prev_j >= 1 and text[prev_j] == "\n" and text[prev_j - 1] == "\\":
                        k = prev_j - 1
                        while k >= 0 and text[k] == "\\":
                            k -= 1
                        if (prev_j - 1 - k) % 2 == 0:
                            break
                        prev_j -= 2
                    if (
                        in_word
                        and state.discard_end is None
                        and prev_j >= 0
                        and text[prev_j] in _LEX_EXTGLOB_PREFIXES
                    ):
                        # An extended-glob parenthesis (P14): valid with
                        # extglob on, a syntax error with it off. The reading
                        # decides; either way the other one could differ.
                        state.extglob_met = True
                        state.ext_lines.append(text.rfind("\n", 0, i) + 1)
                        if extglob:
                            open_bare(f, "extglob", i)
                            i += 1
                            continue
                    # A parenthesis inside an array compound assignment is a
                    # syntax error in bash as well: this line is the
                    # discarded line, and no operator on it gets a body (P13).
                    if state.discard_end is None and tail_gate("discarded-line", i):
                        begin_discard(i)
                    i += 1
                    continue
                # Skip backslash-newline line continuations right before the
                # `(`: bash joins them, so the prefix char is the one before.
                eg_k = i - 1
                while eg_k > 0 and text[eg_k] == "\n" and text[eg_k - 1] == "\\":
                    eg_k -= 2
                # Count the backslashes right before the prefix char; an even
                # count leaves it unescaped, with or without a continuation.
                eg_bs = 0
                while eg_k - 1 - eg_bs >= 0 and text[eg_k - 1 - eg_bs] == "\\":
                    eg_bs += 1
                if (
                    (f.cond or f.dbl)
                    and in_word
                    and i > 0
                    and eg_k >= 0
                    and text[eg_k] in _LEX_EXTGLOB_PREFIXES
                    and eg_bs % 2 == 0
                ):
                    # An extended-glob pattern inside `[[ ]]`: bash reads
                    # `?(...)` `*(...)` `+(...)` `@(...)` `!(...)` as one
                    # word whatever `extglob` is set to. The word goes on
                    # after the closing `)`.
                    f.in_word = True
                    open_bare(f, "extglob", i)
                    i += 1
                    continue
                if f.prev_plain:
                    m = _LEX_FUNCTION_HEAD.match(text, i, state.limit)
                    if m is not None:
                        i = m.end()
                        f.cmd = True
                        f.prev_plain = f.time_p = False
                        f.kw = ""
                        continue
                if f.arr_end == i:
                    # The `(` right after a `NAME=` / `NAME+=` word at an
                    # assignment or declaration-argument position (P13).
                    f.kw = ""
                    f.prev_plain = f.time_p = False
                    stack.append(_LexFrame("array", i, None, f.reg))
                    i += 1
                    continue
                if (
                    in_word
                    and f.decl
                    and not f.cmd
                    and text[i - 1] == "="
                    and state.discard_end is None
                    and tail_gate("discarded-line", i)
                ):
                    # A `(` right after the `=` of a declaration-builtin
                    # argument that is no `NAME=` / `NAME[...]=` word (a BOUND
                    # subscript ended it early: `declare x[a b]=(`): a syntax
                    # error in bash. Read like the array error (P13): this line
                    # is the discarded line, so no operator on it gets a body.
                    begin_discard(i)
                    i += 1
                    continue
                if (
                    (f.cmd or f.kw == "for")
                    and text.startswith("((", i)
                    and not (f.cond or f.dbl)
                    and top_cs not in _LEX_CASE_PATTERN_STATES
                ):
                    if i in settled or not tail_gate("arithmetic-command", i):
                        # Settled as unclosed, or refused after a tail
                        # source: the two characters are literal text that
                        # starts a word and ends the command position.
                        encountered.append(i)
                        f.in_word = True
                        f.cmd = False
                        f.rw_body = False
                        f.kw = ""
                        f.prev_plain = f.time_p = False
                        i += 2
                        continue
                    if not as_two_parentheses(i):
                        f.kw = ""
                        f.redir = False
                        f.rd_cmd = False
                        f.prev_plain = f.time_p = False
                        push(f, "arith", "arithmetic-command", i, depth=2)
                        i += 2
                        continue
                # Whether this `(` stands at a command position (a body
                # boundary after its `)` needs it). The second parenthesis of
                # a `((` read as two groups counts exactly as the first one
                # did: the first is the `((` the pass took for an arithmetic
                # command (or an arithmetic `for` header) before it turned
                # out to be two parentheses.
                if kind == "group" and f.pair_at == i:
                    at_cmd = f.at_cmd
                else:
                    at_cmd = f.cmd
                is_pair = (
                    (f.cmd or f.kw == "for")
                    and text.startswith("((", i)
                    and top_cs not in _LEX_CASE_PATTERN_STATES
                )
                f.kw = ""
                f.redir = False
                f.rd_cmd = False
                f.prev_plain = f.time_p = False
                group = _LexFrame("group", i, None, f.reg, not (f.cond or f.dbl))
                group.at_cmd = at_cmd
                if is_pair:
                    group.pair_at = i + 1
                # A group inside a conditional command groups its expressions:
                # a `=~` in it has a right-hand side as well.
                group.dbl = f.cond or f.dbl
                stack.append(group)
                i += 1
                continue
            if c == ")":
                f.in_word = False
                f.redir = False
                f.rd_cmd = False
                f.prev_plain = f.time_p = False
                f.kw = ""
                top_cs = f.cs[-1] if f.cs else None
                if top_cs in _LEX_CASE_PATTERN_STATES:
                    f.cs[-1] = "body"
                    f.cmd = True
                elif kind == "group":
                    stack.pop()
                    parent = stack[-1]
                    parent.cmd = False
                    parent.in_word = False
                    if not f.dbl:
                        parent.rw = True
                        parent.rw_body = f.at_cmd
                elif kind == "array":
                    # The array compound assignment ends; its word is whole,
                    # and the assignment position it was read in stays.
                    stack.pop()
                    stack[-1].in_word = False
                elif kind == "cmdsub":
                    close(f, i + 1)
                elif kind == "procsub":
                    # P12: the process substitution is part of its word, as a
                    # command substitution is; the word stays in progress.
                    close(f, i + 1)
                i += 1
                continue
            if c == "<" or c == ">":
                in_word = f.in_word
                f.in_word = False
                f.prev_plain = f.time_p = False
                f.kw = ""
                if c == "<":
                    j = i + 1
                    while text.startswith("\\\n", j):
                        j += 2
                    if j > i + 1 and text.startswith("<", j):
                        # Backslash-newline (one or more) is removed before
                        # tokenizing, so this is `<<` / `<<<` split across
                        # lines: its delimiter and body cannot be placed. A
                        # tail source (P16). Only the first `<` is consumed;
                        # the main loop reads the continuations as usual.
                        if state.discard_end is None:
                            if kind == "array":
                                begin_discard(i)
                            elif tail_gate("heredoc-operator", i):
                                state.tail_source = state.tail_start = i
                        mark_redirect(f)
                        i += 1
                        continue
                    if text.startswith("<<<", i):
                        if kind == "array" and state.discard_end is None and tail_gate("discarded-line", i):
                            begin_discard(i)
                        mark_redirect(f)
                        idx = new_region("here-string-operator", i, f)
                        regions[idx][2] = i + 3
                        i += 3
                        continue
                    if text.startswith("<<", i):
                        if state.discard_end is not None:
                            # On the discarded line: no operator (P13).
                            i += 2
                            continue
                        if kind == "array":
                            # Direct position in an array compound assignment:
                            # a syntax error, no operator; this line is the
                            # discarded line (P13).
                            begin_discard(i)
                            i += 2
                            continue
                        word = None
                        if tail_gate("heredoc-operator", i):
                            word = _read_heredoc_delimiter(text, i)
                            if word is not None and state.bt_end is not None and word[0] > state.bt_end:
                                # A word that runs past the backtick ending
                                # the substitution it is in is no word: bash
                                # reads the content up to the backtick only.
                                word = None
                            if word is None:
                                # A delimiter word that cannot be read: no
                                # operator, and the text from here on is read
                                # as a tail (no comment, quote region or
                                # operator opens), so a line bash 5.3 would
                                # run as a command is never hidden by one.
                                state.tail_source = state.tail_start = i
                        # A here-document operator is a redirection as well; its
                        # delimiter word is part of it, so no target follows.
                        mark_redirect(f)
                        f.redir = False
                        if word is not None:
                            register_operator(i, word)
                            i = word[0]
                        else:
                            i += 2
                        continue
                    paren = skip_pairs(i + 1)
                    if text.startswith("(", paren) and (
                        i == 0 or text[i - 1] not in "<>" or in_regex_parens(f)
                    ):
                        # Bash removes backslash-newline before it reads the
                        # `(`: `<\<newline>(` is a process substitution.
                        f.in_word = in_word
                        start_word(f, i)
                        push(f, "procsub", "process-substitution", i, cmd=True)
                        i = past(i, paren + 1)
                        continue
                    if kind == "array" and state.discard_end is None and tail_gate("discarded-line", i):
                        begin_discard(i)
                    mark_redirect(f)
                    i += 2 if (text.startswith("<&", i) or text.startswith("<>", i)) else 1
                    continue
                paren = skip_pairs(i + 1)
                if text.startswith("(", paren) and (
                    i == 0 or text[i - 1] not in "<>" or in_regex_parens(f)
                ):
                    f.in_word = in_word
                    start_word(f, i)
                    push(f, "procsub", "process-substitution", i, cmd=True)
                    i = past(i, paren + 1)
                    continue
                if kind == "array" and state.discard_end is None and tail_gate("discarded-line", i):
                    begin_discard(i)
                mark_redirect(f)
                i += 2 if (
                    text.startswith(">>", i) or text.startswith(">&", i) or text.startswith(">|", i)
                ) else 1
                continue
            if c == "'":
                start_word(f, i)
                if tail_gate("single-quote", i):
                    push(f, "sq", "single-quote", i)
                else:
                    encountered.append(i)
                i += 1
                continue
            if c == '"':
                start_word(f, i)
                if tail_gate("double-quote", i):
                    push(f, "dq", "double-quote", i)
                else:
                    encountered.append(i)
                i += 1
                continue
            if c == "$":
                start_word(f, i)
                i = dollar(i, f, False, False)
                continue
            if c == "`":
                # A backtick read here opens a substitution: the one that ends
                # an open substitution is met by the loop's own check of its
                # extent, never as a character of the content.
                start_word(f, i)
                open_backtick(f, i)
                i += 1
                continue
            if (
                c == "}"
                and kind == "bracecmd"
                and not f.in_word
                and reserved_position(f)
            ):
                # In a command form (FR7) a `}` where a reserved word is
                # recognized is a token of its own, whatever follows it: it
                # closes a `{` group opened in the form, else the form itself.
                # (Anywhere else it is an ordinary character of its word.)
                if f.braces:
                    f.braces -= 1
                    word_transition(f, "}", i + 1, "}")
                else:
                    close(f, i + 1)
                i += 1
                continue
            run = _LEX_WORD_RUN.match(text, i, state.limit)
            end = run.end()
            if f.in_word:
                if f.sub_at >= 0 and i <= f.sub_at < end:
                    # The `[` of a `NAME[` word whose `NAME` a line
                    # continuation separates from it: the subscript opens
                    # here, in the run the logical word reaches it in.
                    at = f.sub_at
                    f.sub_at = -1
                    bound = f.sub_bound
                    f.sub_bound = False
                    open_bare(f, "subscript", at, True, bound)
                    i = at + 1
                    continue
                i = end
                continue
            if (
                end < n
                and text[end] in "<>"
                and (
                    text[i:end].isdigit()
                    or re.fullmatch(r"\{[A-Za-z_][A-Za-z0-9_]*\}", text[i:end]) is not None
                )
                and not text.startswith("(", end + 1)
            ):
                # The fd number of a redirection: it leaves the grammar state
                # as it was; the operator that follows sets REDIR.
                f.in_word = True
                i = end
                continue
            complete = end >= n or text[end] in _LEX_WORD_END
            logical = None
            if (
                not complete
                and (f.cmd or f.asg or f.decl or f.rw or f.cond or f.dbl)
                and not f.redir
                and text.startswith("\\\n", end)
            ):
                # A line continuation follows the run at a position where the
                # word is judged as an assignment word, a command name, a
                # reserved word after a closer or a word of a conditional
                # command (its `]]` and `=~`): the judgment reads the logical
                # word.
                logical = logical_word(i, end)
            f.sub_at = -1
            word_transition(
                f, text[i:end] if complete else None, end, text[i:end], logical, i
            )
            f.in_word = True
            if 0 <= f.sub_at < end:
                # A `NAME[` word at an assignment position: its subscript
                # opens at the `[` (P14). A `[` past this run, after line
                # continuations in the name, opens when the pass reaches it.
                at = f.sub_at
                f.sub_at = -1
                open_bare(f, "subscript", at, True, f.sub_bound)
                i = at + 1
                continue
            if (
                kind == "array"
                and text[i] == "["
                and state.discard_end is None
                and tail_gate("array-subscript", i)
            ):
                # An element of an array that starts with `[`: a subscript.
                open_bare(f, "subscript", i)
                i += 1
                continue
            i = end
            continue

        if kind == "dq" or kind == "locale":
            m = _LEX_DQ_SPECIAL.search(text, i, state.limit)
            if m is None:
                i = state.limit
                continue
            j = m.start()
            c = text[j]
            if c == "\\":
                i = j + 2
            elif c == '"':
                close(f, j + 1)
                i = j + 1
            elif c == "$":
                i = dollar(j, f, True, False)
            else:
                open_backtick(f, j)
                i = j + 1
            continue

        if kind == "sq":
            j = text.find("'", i, state.limit)
            if j == -1:
                i = state.limit
            else:
                close(f, j + 1)
                i = j + 1
            continue

        if kind == "ansi":
            m = _LEX_ANSI_SPECIAL.search(text, i, state.limit)
            if m is None:
                i = state.limit
                continue
            j = m.start()
            if text[j] == "\\":
                i = j + 2
            else:
                close(f, j + 1)
                i = j + 1
            continue

        if kind == "param":
            m = _LEX_PARAM_SPECIAL.search(text, i, state.limit)
            if m is None:
                i = state.limit
                continue
            j = m.start()
            c = text[j]
            if c == "\\":
                i = j + 2
            elif c == "}":
                close(f, j + 1)
                i = j + 1
            elif c == "'":
                if tail_gate("single-quote", j):
                    push(f, "sq", "single-quote", j)
                else:
                    encountered.append(j)
                i = j + 1
            elif c == '"':
                if tail_gate("double-quote", j):
                    push(f, "dq", "double-quote", j)
                else:
                    encountered.append(j)
                i = j + 1
            elif c == "$":
                i = dollar(j, f, False, False)
            else:
                open_backtick(f, j)
                i = j + 1
            continue

        if kind == "arith":
            m = _LEX_ARITH_SPECIAL.search(text, i, state.limit)
            if m is None:
                i = state.limit
                continue
            j = m.start()
            c = text[j]
            if c == "\\":
                i = j + 2
            elif c == "(":
                f.depth += 1
                i = j + 1
            elif c == ")":
                f.depth -= 1
                if f.depth != 1:
                    i = j + 1
                elif text.startswith(")", j + 1):
                    close(f, j + 2)
                    if regions[f.region][0] == "arithmetic-command":
                        parent = stack[-1]
                        parent.cmd = False
                        parent.in_word = False
                        parent.rw = True
                        parent.rw_body = True
                    i = j + 2
                elif whole_restart:
                    new_reparen.add(f.start)
                    return ending(())
                else:
                    # The first close is not an adjacent `))`: read the opener
                    # as two parentheses (P4). Take back what the pass held
                    # at the opener, the opener's own frame included, and
                    # resume there: nothing before the opener, and nothing in
                    # the frames below it, has changed.
                    new_reparen.add(f.start)
                    is_command = regions[f.region][0] == "arithmetic-command"
                    f.snap.restore(state)
                    parent = stack[-1]
                    if is_command:
                        # `((`: two nested groups. The `((` stood at a command
                        # position exactly when the parent's CMD is set (an
                        # arithmetic `for` header is none), and both groups
                        # count as opened at one then.
                        first = _LexFrame(
                            "group", f.start, None, parent.reg,
                            not (parent.cond or parent.dbl),
                        )
                        first.at_cmd = parent.cmd
                        first.pair_at = f.start + 1
                        first.dbl = parent.cond or parent.dbl
                        stack.append(first)
                        i = f.start + 1
                    else:
                        # `$((`: a command substitution whose body starts
                        # with a group.
                        push(parent, "cmdsub", "command-substitution", f.start, cmd=True)
                        i = past(f.start, skip_pairs(f.start + 1) + 1)
            elif c == "'":
                if tail_gate("single-quote", j):
                    push(f, "sq", "single-quote", j)
                else:
                    encountered.append(j)
                i = j + 1
            elif c == '"':
                if tail_gate("double-quote", j):
                    push(f, "dq", "double-quote", j)
                else:
                    encountered.append(j)
                i = j + 1
            elif c == "$":
                i = dollar(j, f, False, False)
            else:
                open_backtick(f, j)
                i = j + 1
            continue

        if kind == "bracket":
            m = _LEX_BRACKET_SPECIAL.search(text, i, state.limit)
            if m is None:
                i = state.limit
                continue
            j = m.start()
            c = text[j]
            if c == "\\":
                i = j + 2
            elif c == "[":
                f.depth += 1
                i = j + 1
            elif c == "]":
                f.depth -= 1
                if f.depth == 0:
                    close(f, j + 1)
                i = j + 1
            elif c == "'":
                if tail_gate("single-quote", j):
                    push(f, "sq", "single-quote", j)
                else:
                    encountered.append(j)
                i = j + 1
            elif c == '"':
                if tail_gate("double-quote", j):
                    push(f, "dq", "double-quote", j)
                else:
                    encountered.append(j)
                i = j + 1
            elif c == "$":
                i = dollar(j, f, False, False)
            else:
                open_backtick(f, j)
                i = j + 1
            continue

        if kind == "subscript":
            # A subscript (P14), read the way bash matches `[` ... `]`: only
            # quotes, expansions, backquotes, backslash escapes and nested
            # brackets mean anything; a blank, `<<` or `;` is part of it.
            # A BOUND subscript ends with its word at an unquoted blank or
            # metacharacter instead: the frame below reads that character.
            m = (
                _LEX_SUBSCRIPT_BOUND_SPECIAL if f.bound else _LEX_SUBSCRIPT_SPECIAL
            ).search(text, i, state.limit)
            if m is None:
                i = state.limit
                continue
            j = m.start()
            c = text[j]
            if c == "\\":
                i = j + 2
            elif f.bound and c in _LEX_WORD_END:
                stack.pop()
                rseq.pop()
                i = j
            elif c == "<" or c == ">":
                if text.startswith("(", j + 1) and (j == 0 or text[j - 1] not in "<>"):
                    # A process substitution runs inside a subscript too.
                    push(f, "procsub", "process-substitution", j, cmd=True)
                    i = j + 2
                else:
                    i = j + 1
            elif c == "[":
                f.depth += 1
                i = j + 1
            elif c == "]":
                f.depth -= 1
                i = j + 1
                if f.depth == 0:
                    close_subscript(f, i)
            elif c == "'":
                if tail_gate("single-quote", j):
                    push(f, "sq", "single-quote", j)
                else:
                    encountered.append(j)
                i = j + 1
            elif c == '"':
                if tail_gate("double-quote", j):
                    push(f, "dq", "double-quote", j)
                else:
                    encountered.append(j)
                i = j + 1
            elif c == "$":
                i = dollar(j, f, False, False)
            else:
                open_backtick(f, j)
                i = j + 1
            continue

        if kind == "extglob":
            # The pattern group of an extended-glob parenthesis inside an
            # array (P14), read to its matching `)`: parentheses nest, and a
            # `<<` or `;` in it is pattern text.
            m = _LEX_EXTGLOB_SPECIAL.search(text, i, state.limit)
            if m is None:
                i = state.limit
                continue
            j = m.start()
            c = text[j]
            if c == "\\":
                i = j + 2
            elif c == "<" or c == ">":
                paren = skip_pairs(j + 1)
                if text.startswith("(", paren):
                    # A process substitution runs inside a pattern too.
                    push(f, "procsub", "process-substitution", j, cmd=True)
                    i = paren + 1
                else:
                    i = j + 1
            elif c == "(":
                f.depth += 1
                i = j + 1
            elif c == ")":
                f.depth -= 1
                i = j + 1
                if f.depth == 0:
                    close_bare(f)
            elif c == "'":
                if tail_gate("single-quote", j):
                    push(f, "sq", "single-quote", j)
                else:
                    encountered.append(j)
                i = j + 1
            elif c == '"':
                if tail_gate("double-quote", j):
                    push(f, "dq", "double-quote", j)
                else:
                    encountered.append(j)
                i = j + 1
            elif c == "$":
                i = dollar(j, f, False, False)
            else:
                open_backtick(f, j)
                i = j + 1
            continue

        # `btop`: the literal top level of a heredoc body -- only the `$`
        # expansions, backticks and backslash escapes mean anything.
        m = _LEX_BODY_SPECIAL.search(text, i, state.limit)
        if m is None:
            i = state.limit
            continue
        j = m.start()
        c = text[j]
        if c == "\\":
            i = j + 2
        elif c == "$":
            i = dollar(j, f, False, True)
        else:
            open_backtick(f, j)
            i = j + 1

    if state.discard_end is not None:
        # The text ends inside the discarded line.
        end_discard()
    unclosed = discard_unclosed + [
        f.start for f in stack[1:] if f.kind in ("param", "arith", "bracket", "ansi")
    ]
    if unclosed:
        return ending(unclosed)
    if any(f.kind == "subscript" and not f.bound for f in stack):
        # A subscript whose `]` never comes (P14): bash keeps reading for it.
        # (A BOUND one simply ends with its word at the end of the text.)
        raise LexUnmatchedSubscript()
    for f in stack[1:]:
        if f.region is not None:
            regions[f.region][2] = n
            regions[f.region][4] = False
            if f.kind == "sq":
                _lex_quote_candidates(
                    text, f.start + 1, n, f.region, regions[f.region][5], candidates
                )
    return _LexPassResult(
        "done", regions, ops, candidates, encountered, (), frozenset(new_reparen),
        state.iterations, state.tail_source, state.extglob_met,
        tuple(sorted(set(state.ext_lines))), tuple(state.body_bounds),
        tuple(state.bodies),
    )


# The reading of an extended-glob parenthesis inside an array (P14) that
# lex_shell() takes when its caller names none, and whether the judgment under
# way read a map that met such a parenthesis. run() judges a command under
# extglob off and, when a map it read met one, under extglob on as well
# (_judge_under()); the stages in between call lex_shell() without a reading,
# so the reading in force is set here, once, by the one function that combines
# the verdicts. The cache below is keyed on it.
#
# _lex_extglob_met is raised by lex_shell() for every map it returns that
# carries the fact (LexMap.ext_met), a map from the cache included, and reset
# by run() at the start of a judgment; it is read by run() only.
# _lex_unreadable_met is the same for LexMap.unreadable (P16).
#
# One reading puts the three states back as it found them: the env route's
# reading of a `bash -c` payload (_args_json_env_body_readings()), which only
# the notion-pair check uses, so what it lexes raises no flag for run() and
# the reading it switches for its second pass does not stay switched
# (env-route-lex-flag-isolation FR1 to FR3).
#
# The parse units of the reading under judgment that hold such a parenthesis,
# each an (origin, position) pair, are the one record of them: they are
# recorded at one point, where statements() lexes a chunk and knows its origin
# (_note_extglob_units()), reset at the start of each reading's judgment
# (_judge_under()), and counted when that reading ends
# (_count_extglob_units()).
_lex_extglob = False
_lex_extglob_met = False
_lex_unreadable_met = False
_lex_ext_seen = set()


def _note_extglob_units(origin, lex_map):
    """Record the parse units LEX_MAP met an extended-glob parenthesis in:
    the one place a unit is recorded, called by statements() for each chunk it
    pops, and read by _count_extglob_units() alone.
    LEX_MAP is the lexer's map of one chunk of statements() read as written
    (not stripped of its here-document bodies, nor marked), ORIGIN the chunk's
    origin position (see statements()): `()` for the top-level command string,
    otherwise where the `eval` / `-c` payload, substitution or here-document
    body the chunk was taken from sits in its parent.

    A unit is the pair (ORIGIN, the offset its line starts at in the chunk's
    text). Both are known here, from the chunk being scanned and the line
    starts its map carries (LexMap.ext_lines, the one carrier of them,
    whether the map was lexed just now or came from the cache), so no input is
    read again; the text before the parenthesis plays no part. Only this
    reading of the chunk is recorded: the later stages read texts derived from
    it (stripped, marked, a fragment) whose offsets are not the chunk's, and
    they are not new units."""
    for line_start in lex_map.ext_lines:
        _lex_ext_seen.add((origin, line_start))


def _count_extglob_units():
    """How many parse units the lexing met an extended-glob parenthesis in
    during one judgment: the number of distinct (origin, position) pairs
    _note_extglob_units() recorded -- the same line of the same chunk is one
    unit however often it is read, and lines of different chunks (the
    top-level text, an `eval` / `-c` payload, and each of those inside
    another) are different units whatever precedes the parenthesis. Read by
    _judge_under() alone, which keeps the count of each reading for run()."""
    return len(_lex_ext_seen)


def lex_shell(text, mode="shell", bodies=True, extglob=None):
    """The unified lexer (FR1-FR9, and FR3 / FR6 / FR8 as reworked by P10-P12;
    IMPLEMENTATION.md "Unified lexer contract", P1-P13): ONE forward reading
    of TEXT that decides every quote, comment, expansion and substitution
    range, every real here-document operator, and the single-quote
    substitution candidates. Returns a LexMap.

    MODE is `shell` (the default) or `heredoc-body`: in `heredoc-body` mode,
    outside any substitution, quote characters, `$'`, `$"`, `#`, `<(` / `>(`
    and a bare `((` are literal text, while the `$` expansions are
    recognized; inside a substitution the shell rules apply.

    BODIES (shell mode) says TEXT still holds its here-document bodies: the
    body lines of a real operator, through its delimiter line, are then
    skipped (they change no lexer state) and reported on the operator. The
    body begins on the line after the first newline read while no region
    opened after the operator is still open, never after a backslash-newline
    (P11). Pass
    False for a text whose bodies were already removed (strip_heredocs()'s
    output): its operators are still reported, but consume nothing, so the
    text after them is lexed as it stands.

    TEXT is any string, including one with unbalanced quotes or unclosed
    openers (P4: an opener among the parameter form `${`, `$((`, `$[`, `((`
    and `$'` that never closes is not a region, its characters are literal,
    and the text from the earliest such opener on is read without any `<<`
    operator and without any comment; the command form `${ ` / `${|` is no
    such opener: it is a substitution that stays open to the end of the
    text). A `<<` whose delimiter word cannot be read is a tail source
    too: from it on no comment, no quote region, no operator, no parameter-form
    `${`, `$((`, `$[`, no `((` at a command position and no case construct
    opens (`$(` and backticks still do), and the quote characters and the
    expansion openers left literal are listed in UNOPENED. The same TEXT, MODE
    and BODIES always give the same map;
    nothing is read from disk and nothing is evaluated (P7). Raises
    LexBudgetExceeded when the work bound is exceeded.

    EXTGLOB (P14) is the reading of an extended-glob parenthesis directly
    inside an array compound assignment: True reads it as the pattern group
    bash accepts with `shopt -s extglob`, False as the syntax error it is
    without it. None -- what every stage but the one that combines the two
    readings passes -- takes the reading in force (_lex_extglob). Whether the
    lexing met such a parenthesis, that is, whether the other reading could
    give another map, and the offsets of the lines it met one on are facts on
    the returned map (LexMap.ext_met, LexMap.ext_lines), the same for a map
    from the cache as for a fresh one; they reach consumers through the map
    alone. The module flag _lex_extglob_met, which tells run() to judge the
    command under the other reading as well, is raised here from that fact
    for every map returned, a cached one included; _lex_unreadable_met is
    raised the same way from LexMap.unreadable (P16). Raises
    LexUnmatchedSubscript (a LexBudgetExceeded) for a subscript whose `]`
    never comes.

    The result is cached on (TEXT, MODE, BODIES, EXTGLOB): the maps are never
    modified, and every stage that needs the lexer's reading of one chunk
    shares one lexing."""
    global _lex_extglob_met, _lex_unreadable_met
    if mode not in ("shell", "heredoc-body"):
        raise ValueError("unknown lexer mode: %r" % (mode,))
    if bodies and (mode != "shell" or "<<" not in text):
        bodies = False
    if extglob is None:
        extglob = _lex_extglob
    key = (text, mode, bodies, extglob)
    lex_map = _LEX_CACHE.get(key)
    if lex_map is None:
        n = len(text)
        budget = LEX_WORK_FACTOR * n + _LEX_WORK_FLOOR
        lines = _LexLines(text) if bodies else None
        settled = set()
        reparen = set()
        used = 0
        rounds = 0
        while True:
            rounds += 1
            # A pass ends early only to settle unclosed openers
            # (RESULT.SETTLE); it resumes by itself at each opener that closes
            # without an adjacent `))`, and returns those (RESULT.REPAREN) for
            # the passes after it.
            result = _lex_pass(text, mode, settled, reparen, lines, budget - used, extglob)
            if result.status == "done":
                break
            used += result.iterations
            settled.update(result.settle)
            reparen.update(result.reparen)
        regions, ops, candidates, encountered = (
            result.regions, result.ops, result.candidates, result.encountered
        )
        used += result.iterations
        # The re-read tail starts at the earliest opener settled as not opened
        # or at the `<<` whose delimiter word could not be read, whichever
        # comes first: it is the very rule the final pass applied (no `<<`
        # operator, no comment from there on).
        unopened = sorted(encountered)
        tail_start = min(settled) if settled else None
        if result.tail_source is not None and (
            tail_start is None or result.tail_source < tail_start
        ):
            tail_start = result.tail_source
        lex_map = LexMap(
            [LexRegion(kind, s, e, parent, closed) for kind, s, e, parent, closed, _anc in regions],
            [LexHeredoc(*op) for op in ops],
            sorted(candidates, key=lambda c: (c.start, c.end)),
            unopened,
            tail_start,
            used,
            rounds,
            result.ext_lines,
            result.ambiguous,
            result.tail_source is not None,
            result.body_bounds,
            result.bodies,
        )
        if len(_LEX_CACHE) >= _LEX_CACHE_LIMIT:
            del _LEX_CACHE[next(iter(_LEX_CACHE))]
        _LEX_CACHE[key] = lex_map
        if bodies and all(op.body_start is None for op in lex_map.heredocs):
            _LEX_CACHE[(text, mode, False, extglob)] = lex_map
    if lex_map.ext_met:
        _lex_extglob_met = True
    if lex_map.unreadable:
        _lex_unreadable_met = True
    return lex_map


# --- Position map, masked view and value restoration (FR7) -----------------
#
# The text _TrackingLexer reads is not the text the lexer read: a substitution
# became marker residue, and the content of an ANSI-C quote, a parameter or
# arithmetic expansion is hidden from shlex, which would read it differently
# from bash. Three coordinate systems therefore meet here: O (the command
# chunk), S (O without real heredoc bodies) and M (S with top-level
# substitutions replaced by marker residue). A _PositionMap translates between
# two neighbours; a _MarkedText carries M, its map back to S, and the masked
# view of M that shlex reads.


class _PositionMap:
    """Position translation between two texts, OLD and NEW, as an ordered
    list of SEGMENTS `(kind, old_start, old_end, new_start, new_end, ref)`
    covering both texts end to end without a gap.

    A `copy` segment is a run of characters carried verbatim: both ranges have
    one length and a position inside it moves by a constant shift, so a
    round trip returns the same position and the same character. A `replace`
    segment is a range that has no character-level counterpart -- a removed
    heredoc body (its NEW range is empty, REF the HeredocRecord) or a marked
    substitution (its NEW range the marker residue, whatever length that has,
    REF the span): every position inside either range maps to the whole of the
    other, never to a single position in it. Nothing is promised across
    replaced segments beyond the order being kept.

    to_new(pos) is ("copy", new_pos) or ("replace", new_start, new_end, ref);
    to_old(pos) is ("copy", old_pos) or ("replace", old_start, old_end, ref).
    A position at or past the end of the text maps to the other text's end.
    Building the map is linear in the number of segments, a lookup one
    bisect (destructive-guard-unified-lexer, position map contract)."""

    __slots__ = ("segments", "old_len", "new_len", "_old_starts", "_new_starts")

    def __init__(self, segments, old_len, new_len):
        self.segments = segments
        self.old_len = old_len
        self.new_len = new_len
        self._old_starts = [seg[1] for seg in segments]
        self._new_starts = [seg[3] for seg in segments]

    def to_new(self, pos):
        if pos >= self.old_len:
            return ("copy", self.new_len)
        kind, old_start, _old_end, new_start, new_end, ref = self.segments[
            bisect.bisect_right(self._old_starts, pos) - 1
        ]
        if kind == "copy":
            return ("copy", new_start + pos - old_start)
        return ("replace", new_start, new_end, ref)

    def to_old(self, pos):
        if pos >= self.new_len:
            return ("copy", self.old_len)
        # Of several segments sharing a start (an empty replaced range in
        # NEW), the last one is the one that holds POS.
        kind, old_start, old_end, new_start, _new_end, ref = self.segments[
            bisect.bisect_right(self._new_starts, pos) - 1
        ]
        if kind == "copy":
            return ("copy", old_start + pos - new_start)
        return ("replace", old_start, old_end, ref)


def _identity_map(length):
    """The map of a text onto itself."""
    segments = [("copy", 0, length, 0, length, None)] if length else []
    return _PositionMap(segments, length, length)


_PRIVATE_USE = re.compile("[-\U000f0000-\U000ffffd\U00100000-\U0010fffd]")


def _mask_char_for(*texts):
    """A private-use character that occurs in none of TEXTS: the mask the
    masked view writes over hidden content. shlex reads it as an ordinary
    word character (not whitespace, a quote, an escape, a punctuation
    character or a commenter), and it differs from every marker character this
    module uses. Chosen per text so a command that itself holds private-use
    characters cannot collide with it; restoration is by position and never
    searches the text for the mask."""
    present = set()
    for text in texts:
        present.update(_PRIVATE_USE.findall(text))
    for first, last in ((0xE000, 0xF8FF), (0xF0000, 0xFFFFD), (0x100000, 0x10FFFD)):
        for code in range(first, last + 1):
            ch = chr(code)
            if ch not in present:
                return ch
    raise LexBudgetExceeded()


def _merge_ranges(ranges):
    """RANGES -- (start, end) pairs -- sorted, with overlapping ones joined."""
    merged = []
    for start, end in sorted(ranges):
        if merged and start < merged[-1][1]:
            if end > merged[-1][1]:
                merged[-1] = (merged[-1][0], end)
        else:
            merged.append((start, end))
    return merged


def _map_copy_ranges(posmap, ranges):
    """The parts of RANGES (sorted, disjoint ranges of OLD) that lie in copy
    segments, as ranges of NEW. A part inside a replaced segment has no
    counterpart and is dropped: marker residue is never masked."""
    segments = posmap.segments
    out = []
    for lo, hi in ranges:
        k = max(bisect.bisect_right(posmap._old_starts, lo) - 1, 0)
        while k < len(segments):
            kind, old_start, old_end, new_start, _new_end, _ref = segments[k]
            if old_start >= hi:
                break
            if kind == "copy":
                a = max(lo, old_start)
                b = min(hi, old_end)
                if a < b:
                    out.append((new_start + a - old_start, new_start + b - old_start))
            k += 1
    return out


# One escape of the masked view: a backslash and the character it escapes. The
# first group is set when that character is the newline, which makes the two a
# line continuation.
_ESCAPE_OR_CONTINUATION = re.compile(r"\\(?:(\n)|.)", re.DOTALL)


def _continuation_pairs(view, literal_ranges):
    """The offsets, ascending, of the backslash-newline pairs of VIEW that bash
    removes before it reads: every pair outside LITERAL_RANGES (sorted,
    disjoint (start, end) ranges of VIEW: the single-quoted text, where a pair
    stays as it is). Read left to right outside the literal ranges, a
    backslash takes the character after it with it, so the second of two
    backslashes starts no pair; a backslash before any other character (a
    `\\r` included) is no pair. The characters the masked view hides (an
    expansion, an ANSI-C quote, a backslash that ends a discarded line) are
    not backslashes here."""
    if "\\\n" not in view:
        return []
    pairs = []
    cursor = 0
    for lo, hi in literal_ranges + [(len(view), len(view))]:
        for m in _ESCAPE_OR_CONTINUATION.finditer(view, cursor, lo):
            if m.group(1) is not None:
                pairs.append(m.start())
        cursor = hi
    return pairs


class _MarkedText:
    """The text _TrackingLexer reads, with everything needed to read it
    back (FR7; IMPLEMENTATION.md "Masked view and value restoration").

    - SOURCE: the text the lexer read (S). TEXT: SOURCE with substitutions
      replaced by marker residue (M). POSMAP: the S-to-M _PositionMap.
    - VIEW: TEXT's masked view, as long as TEXT. Every character inside a
      region whose content shlex would read differently from bash
      (ansi-c-quote, parameter-expansion, the three arithmetic kinds) is
      MASK_CHAR, and so is the quote character of a `$'` settled as not
      opened (P4); comment text is blank up to, not including, its newline.
      Marker residue is never masked, so the existing marker mechanism still
      yields the same unresolved / substitution_only flags.
    - MASK_RANGES: the (start, end) ranges of TEXT that VIEW masks, sorted.
      Values are restored from them by position, never by searching a text
      for the mask character.
    - SUBSCRIPT_RANGES: the (start, end) ranges of TEXT that are the array
      subscripts the lexer read (the `array-subscript` regions), sorted. A
      subscript read across a newline is one word: the parse-failure path of
      _lex_layout() splits a chunk outside them only.
    - TAIL_START: the lexer's tail start for SOURCE (LexMap.tail_start) as an
      offset of TEXT -- a tail inside a replaced substitution lands on that
      substitution's marker -- or None without one. Statement shaping compares
      it with where each statement of TEXT begins (round 2 deferred, task0001).
    - BODY_BOUNDS, SOURCE_BOUNDS (paren-unseparated-then-body): the lexer's
      body boundaries of SOURCE (LexMap.body_bounds) as ascending offsets of
      TEXT and of SOURCE. A boundary inside a marked substitution has no
      counterpart in TEXT and is dropped from both: the substitution's own
      chunk is lexed on its own and records its own. _lex_layout() splits the
      statements of TEXT at BODY_BOUNDS; _statements_ended_by() counts
      SOURCE_BOUNDS as statement ends when the chunk has no layout offsets.
    - PAIRS: the offsets in TEXT, ascending, of the backslash-newline pairs
      the tokenizer takes out of VIEW before it splits it: every pair bash
      removes, which is every pair outside single-quoted text (the lexer's
      `single-quote` regions). VIEW itself keeps them; _tokenize_marked()
      reads VIEW without them and reports offsets of TEXT (round 2 deferred,
      task0007).
    - TOP_REGIONS: the lexer's regions of SOURCE that sit at its top level
      (no enclosing region), in order of start, and TOP_STARTS their starts.
      _read_word_as_written() reads a word's regions from them, in SOURCE
      offsets (destructive-guard-heredoc-literal).
    - BODY_STARTS: the offsets of TEXT at which the lexer read an unseparated
      reserved word (LexMap.bodies) -- a `then`, `do`, `else` or `elif` right
      after the `]]` that closed a conditional command -- as a set. _lex_layout()
      ends a statement at the token that starts at one of them
      (dbracket-unseparated-then-body). An offset the lexer named inside a
      substitution has no counterpart in TEXT (a marker stands there) and is
      left out: that substitution is a chunk of its own.

    Built from the lexer's map of SOURCE alone: no stage that reads VIEW
    classifies a character itself."""

    __slots__ = (
        "source", "text", "posmap", "view", "mask_char", "mask_ranges",
        "subscript_ranges", "tail_start", "pairs", "_mask_starts",
        "_quote_starts", "_quote_ends", "top_regions", "top_starts",
        "_outer_marked", "_is_derived", "_nameref_declared_cache",
        "_notion_lifted_cache", "_statement_words", "body_bounds",
        "source_bounds", "body_starts",
    )

    def __init__(self, source, text, posmap):
        lexmap = lex_shell(source, "shell", False)
        self.tail_start = (
            None if lexmap.tail_start is None else posmap.to_new(lexmap.tail_start)[1]
        )
        body_bounds = []
        source_bounds = []
        for pos in lexmap.body_bounds:
            mapped = posmap.to_new(pos)
            if mapped[0] == "copy":
                body_bounds.append(mapped[1])
                source_bounds.append(pos)
        self.body_bounds = body_bounds
        self.source_bounds = source_bounds
        masked = []
        blanked = []
        quoted = []
        subscripts = []
        single_quoted = []
        top_regions = []
        for region in lexmap.regions:
            kind = region.kind
            if region.parent is None:
                top_regions.append(region)
            if kind in LEX_MASKED_KINDS:
                masked.append((region.start, region.end))
                if kind == "array-subscript":
                    subscripts.append((region.start, region.end))
            elif kind == "comment":
                blanked.append((region.start, region.end))
            if kind in LEX_QUOTE_KINDS:
                quoted.append((region.start, region.end))
            if kind == "single-quote":
                single_quoted.append((region.start, region.end))
        for pos in lexmap.unopened:
            if source[pos] == "$":
                # A `$'` settled as not opened (P4): its quote character,
                # which may lie past backslash-newline pairs, is hidden from
                # shlex.
                quote = _skip_continuations(source, pos + 1)
                if source.startswith("'", quote):
                    masked.append((quote, quote + 1))
            elif source[pos] in "'\"":
                # A quote character left literal by a tail source (rework
                # round 1, task0005): shlex must not open a quote at it.
                masked.append((pos, pos + 1))
        for op in lexmap.heredocs:
            if op.quoted:
                # The quote characters of `<<'EOF'` are quote delimiters of
                # the delimiter word, though not a region of their own.
                quoted.append((_heredoc_word_start(source, op.start), op.end))
        mask_ranges = _map_copy_ranges(posmap, _merge_ranges(masked))
        blank_ranges = _map_copy_ranges(posmap, _merge_ranges(blanked))
        subscript_ranges = _map_copy_ranges(posmap, _merge_ranges(subscripts))
        quote_ranges = []
        for lo, hi in _merge_ranges(quoted):
            start = posmap.to_new(lo)
            if start[0] != "copy":
                continue  # inside a marked substitution: that is its own chunk
            end = posmap.to_new(hi - 1)
            quote_ranges.append((start[1], end[1] + 1 if end[0] == "copy" else end[2]))
        mask_char = _mask_char_for(source, text)
        chars = list(text)
        for lo, hi in blank_ranges:
            chars[lo:hi] = " " * (hi - lo)
        for lo, hi in mask_ranges:
            chars[lo:hi] = mask_char * (hi - lo)
        self.source = source
        self.text = text
        self.posmap = posmap
        self.view = "".join(chars)
        self.pairs = _continuation_pairs(
            self.view, _map_copy_ranges(posmap, _merge_ranges(single_quoted))
        )
        self.top_regions = top_regions
        self.top_starts = [region.start for region in top_regions]
        body_starts = set()
        for pos in lexmap.bodies:
            mapped = posmap.to_new(pos)
            if mapped[0] == "copy":
                body_starts.add(mapped[1])
        self.body_starts = frozenset(body_starts)
        self.mask_char = mask_char
        self.mask_ranges = mask_ranges
        self.subscript_ranges = subscript_ranges
        self._mask_starts = [lo for lo, _hi in mask_ranges]
        self._quote_starts = [lo for lo, _hi in quote_ranges]
        self._quote_ends = [hi for _lo, hi in quote_ranges]
        # The marked text of the chunk this one was derived from, which the
        # nameref answer walks up to the command's own chunk; _is_derived says
        # the chunk is not the top one, so a missing link reads as "nameref
        # possibly declared". Both, and the answer cached for a chunk whose
        # unquoted heredoc body holds a current-shell substitution, are set by
        # _ChunkLinks.register(), which _queue_args_json_chunks() calls for
        # the chunk before it asks for any decision -- not by statements().
        self._outer_marked = None
        self._is_derived = False
        self._nameref_declared_cache = None
        # The answer of _args_json_notion_lifted() for this chunk, kept on
        # every chunk its walk visits (mcp-bridge-function-shadow NFR2): None
        # until it is computed. It is a slot of its own; the nameref cache
        # above is neither read nor written by that decision.
        self._notion_lifted_cache = None
        # The words of each lexed statement of this chunk before statement
        # shaping, {span of a word: the statement's words}, built on the first
        # question _args_json_statement_words() asks of the chunk
        # (mcp-bridge-function-shadow FR4): None until then.
        self._statement_words = None

    @classmethod
    def plain(cls, text):
        """TEXT as it stands: nothing marked, nothing removed."""
        return cls(text, text, _identity_map(len(text)))

    def masked_parts(self, start, end):
        """The parts of TEXT[START:END] that VIEW masks, in order."""
        ranges = self.mask_ranges
        out = []
        k = max(bisect.bisect_right(self._mask_starts, start) - 1, 0)
        while k < len(ranges):
            lo, hi = ranges[k]
            if lo >= end:
                break
            if hi > start:
                out.append((max(lo, start), min(hi, end)))
            k += 1
        return out

    def touches_quote(self, start, end):
        """Whether TEXT[START:END] holds a quote region or a quote
        delimiter of any kind (single, double, ANSI-C, locale), one nested
        in an expansion included."""
        k = bisect.bisect_right(self._quote_starts, end - 1) - 1
        return k >= 0 and self._quote_ends[k] > start

    def restore(self, raw, start, end):
        """The inspection value of the token shlex read as RAW from
        TEXT[START:END] of VIEW: RAW with its mask characters -- one for each
        masked position of the span, in order -- given back their original
        characters. A span without masked positions keeps RAW exactly. No
        value leaves here holding the mask character."""
        parts = self.masked_parts(start, end)
        if not parts:
            return raw
        fill = "".join(self.text[lo:hi] for lo, hi in parts)
        pieces = raw.split(self.mask_char)
        if len(pieces) - 1 != len(fill):
            # shlex did not carry every hidden character into the token; the
            # span's own text is the value that is never wrong.
            return self.text[start:end]
        out = [pieces[0]]
        for ch, piece in zip(fill, pieces[1:]):
            out.append(ch)
            out.append(piece)
        return "".join(out)


# The shape of a descriptor prefix word, as the raw text writes it: a run of
# ASCII digits (group 1) or the `{name}` word of the variable form of a file
# descriptor, a name bash accepts as a variable name.
_DESCRIPTOR_PREFIX_WORD = re.compile(r"([0-9]+)|\{[A-Za-z_][A-Za-z0-9_]*\}")


def _descriptor_prefix_kind(text, span):
    """The Named-descriptor-prefix test (destructive-guard-multi-herestring
    FR2): "digits" or "name" when the word at SPAN of TEXT is the descriptor
    prefix of the redirect operator after it, None when it is an ordinary word
    of the command. The one determination every reader of a descriptor prefix
    calls: the tokenizer (Tok.fd_prefix, the digit form), the payload
    extraction (the `{name}` words that are no command word), the feeds-stdin
    test and _args_json_strip_redirections().

    Everything is read from the raw text. TEXT is the text the `.span` offsets
    index (the lexer's _MarkedText.text) and SPAN is the (start, end) of the
    word in it. Bash removes every line continuation (a backslash followed by
    a newline) before it reads a word, so they are removed from the word's raw
    text and skipped in the gap after it. The word is a prefix only when what
    is left is a digit run or a `{name}` word, so a quote or a backslash
    anywhere in the raw word (`\\3`, `"3"`, `\\{fd}`, `\\{fd\\}`, `'{fd}'`)
    makes it an ordinary word, and so does a trailing carriage return that
    stays in the raw word (`{fd}<CR>`: bash receives `{fd}<CR>`, no name),
    whatever value the token has after quote removal or after
    _disregard_trailing_cr(). No blank may lie between the word and the
    operator: the first character after the gap is `<` or `>`.

    A word that a blank separates from the operator (`3 <<<`), a digit word
    the walk of split_redirects() took as the target of the redirect before it
    (the `1` of `2>&1<<<`, which the callers never ask about), and a word
    without a span are no prefix; TEXT that is not a str is missing evidence
    and nothing is a prefix then. A wrong "ordinary word" only makes a
    here-string feed stdin, which is the side the hook judges."""
    if not isinstance(text, str) or span is None:
        return None
    start, end = span
    match = _DESCRIPTOR_PREFIX_WORD.fullmatch(text[start:end].replace("\\\n", ""))
    if match is None:
        return None
    after = _skip_continuations(text, end)
    if text[after : after + 1] not in ("<", ">"):
        return None
    return "digits" if match.group(1) else "name"


def _tokenize_marked(marked, layout=True):
    """Tokenize MARKED's masked view with _TrackingLexer and return
    [(Tok, start, end)], START and END being the token's span in
    MARKED.text.

    LAYOUT (the default) is the lexing pass of _lex_layout(): newline and
    the operator characters are punctuation, so statements stay separated.
    Without it the view is split into plain words, the way tokens() reads a
    segment. Comments never reach the tokenizer (shlex's own commenters are
    off): the view has them blank.

    Each Tok's value is restored from MARKED (restore()), is_operator comes
    from the lexer's own state, quoted is True when the token's span holds
    a quote region or quote delimiter of any kind, and escaped is True when
    the lexer read a backslash escape outside quotes in the word. Raises
    ValueError when the view does not tokenize (an unclosed quote, a trailing
    backslash).

    The text shlex splits is the view without the backslash-newline pairs bash
    removes before it reads (MARKED.PAIRS: every pair outside single-quoted
    text), so `r\\<newline>m` is the word `rm`; the offsets reported are
    offsets of MARKED.text all the same -- a word that held a pair spans the
    pair, and the span of a token ends after its own last character (round 2
    deferred, task0007)."""
    view = marked.view
    pairs = marked.pairs
    # The offset in the text shlex reads of the character that follows each
    # pair: a character of that text at S lies at S plus two for every pair
    # that is cut out before it.
    cuts = []
    if pairs:
        pieces = []
        cursor = 0
        for k, at in enumerate(pairs):
            pieces.append(view[cursor:at])
            cursor = at + 2
            cuts.append(at - 2 * k)
        pieces.append(view[cursor:])
        view = "".join(pieces)

    def original(pos):
        return pos + 2 * bisect.bisect_right(cuts, pos) if cuts else pos

    # Space and tab are the blanks, as in the lexer (FR6); `\r` is a word
    # character in both modes. The plain-word mode also splits at a newline.
    if layout:
        lex = _TrackingLexer(view, posix=True, punctuation_chars=PUNCTUATION)
        lex.whitespace = " \t"
    else:
        lex = _TrackingLexer(view, posix=True)
        lex.whitespace = " \t\n"
    lex.whitespace_split = True
    lex.commenters = ""
    whitespace = lex.whitespace
    size = len(view)
    out = []
    previous_end = 0
    while True:
        raw = lex.get_token()
        if raw is None or raw == lex.eof:
            break
        # last_end is where the lexer's input stands once the token is whole:
        # past the character that ended it (whitespace, consumed; or the next
        # character, pushed back for the following token), unless the input
        # ended with the token (state None).
        end = lex.last_end if lex.state is None else lex.last_end - 1
        start = previous_end
        while start < size and view[start] in whitespace:
            start += 1
        previous_end = end
        if cuts:
            first = original(start)
            last = original(end - 1) + 1 if end > start else first
            start, end = first, last
        value = marked.restore(raw, start, end)
        quoted = lex.last_was_quoted or marked.touches_quote(start, end)
        tok = Tok(
            value, lex.last_was_operator, quoted=quoted, escaped=lex.last_was_escaped
        )
        tok.span = (start, end)
        # A redirect's file-descriptor number is a word of digits that the
        # redirect operator touches (Tok.fd_prefix): the Named-descriptor-
        # prefix test decides, from the raw text.
        if _descriptor_prefix_kind(marked.text, tok.span) == "digits":
            tok.fd_prefix = True
        out.append((tok, start, end))
    return out


def lex_segments(chunk):
    """Split a chunk into statements, each returned as (tokens, lexed, sep).

    Separators only count when they sit OUTSIDE quotes, and telling those
    apart is the whole reason shlex does the splitting rather than a regex.
    `echo 'a; rm -rf /x'` is one statement headed by `echo`; a quote-blind
    split reads it as two and finds a recursive delete in the second, which
    denied a command that deletes nothing. Literal command text like that
    shows up constantly in generated docs, tests, and commit messages.

    CHUNK is a str or a _MarkedText (a chunk whose substitutions are already
    marker residue, with the masked view built from the lexer's map of it).
    shlex reads only the masked view, so a separator, a `<<` or a quote
    inside an ANSI-C quote, a parameter or arithmetic expansion, or a
    comment never reaches it as syntax (destructive-guard-unified-lexer
    FR1-FR3, FR5, FR7).

    LEXED is True on this path: each returned token is a Tok, carrying (as
    `.is_operator`) whether shlex read it from bare operator syntax or from
    a word/quoted span — the signal split_redirects() needs to tell a real
    `>` apart from a quoted string that merely looks like one — and (as
    `.quoted`, task0004) whether the token's span holds a quote of any kind,
    the analogous signal `_shape_leading()` needs to tell a bare
    `case`/reserved word apart from a quoted string that merely matches its
    text (`.is_operator` cannot do this for a word: neither a bare nor a
    quoted letter-word ever enters the punctuation-sticky state). A Tok's
    value is the text of its span: characters hidden from shlex are given
    back, so no value holds the mask character. A carriage return at the end
    of a word is not part of its value (_disregard_trailing_cr(), task0004).

    SEP (task0001, case-pattern tracking) is the raw separator text that
    ended this statement (possibly fused with an adjacent separator, e.g.
    `;;\n` when a newline directly follows a double-semicolon with no
    space — punctuation_chars fuses contiguous punctuation regardless of
    which characters they are), or None for the trailing statement, which
    has nothing following it in this chunk. statements() reads whether
    `";;"` occurs in SEP to know a case item just ended; nothing else in
    this file consults it.

    Falls back to the regex split when the chunk will not parse — an
    unbalanced quote, usually. That path keeps the old false positives and
    returns LEXED False (and SEP always None, since separator provenance is
    unavailable there too); a parse failure is rare, and waving the chunk
    through unexamined would be a hole rather than a nuisance. The words of
    each fallback statement come from tokens(), which reads them through the
    lexer too: a comment is never part of a word there either.

    The lexing itself lives in _lex_layout(), which can also report where
    each statement sits in CHUNK; this function is its segments only.
    """
    return _lex_layout(chunk, False)[0]


def _lex_segments_with_ends(chunk):
    """lex_segments()'s result plus SEG_ENDS, the character offset in the
    lexed text (CHUNK itself when it is a str, its marked TEXT when it is a
    _MarkedText) at which each statement's own separator starts — the offset
    where the statement ends — and the length of that text for the trailing
    statement. A statement's number is its index in the result, so an offset
    maps to "how many statements end at or before it" by bisecting SEG_ENDS
    (statements() uses that to place a heredoc body between statements).
    SEG_ENDS is None on the parse-failure fallback, whose statements carry
    no offsets, and whenever _lex_layout() reports no LAYOUT. It is read off
    LAYOUT: a statement's separator is the bare operator text that ends just
    where the next statement begins. Everything lex_segments() documents
    applies here unchanged; reading offsets does not change which statements
    or tokens come out."""
    segments, starts, _operators = _lex_layout(chunk, True)
    if starts is None:
        return segments, None
    seg_ends = [
        starts[k + 1] - len(sep) for k, (_, _, sep) in enumerate(segments[:-1])
    ]
    seg_ends.append(len(chunk.text if isinstance(chunk, _MarkedText) else chunk))
    return segments, seg_ends


def _split_outside_subscripts(text, ranges, bounds=()):
    """SEGMENT_SPLIT.split(TEXT), except that a separator inside one of RANGES
    -- sorted, disjoint (start, end) ranges of TEXT, the array subscripts the
    lexer read (_MarkedText.subscript_ranges) -- does not split. The
    parse-failure path of _lex_layout() splits by this: a subscript that
    closes on a later line is one word (`a[1` + newline + `]=x`), and
    each half read alone is a subscript the lexer cannot settle, which would
    turn the lines after it into an `ask` instead of the verdict they have
    (round 2 deferred, FR1). With no RANGES it is SEGMENT_SPLIT.split(TEXT).

    BOUNDS -- the ascending offsets of TEXT the lexer read as body boundaries
    (_MarkedText.body_bounds) -- split too: a statement ends directly before
    each, the way a separator would end it (paren-unseparated-then-body)."""
    if not ranges and not bounds:
        return SEGMENT_SPLIT.split(text)
    out = []
    start = 0
    k = 0
    b = 0
    for m in SEGMENT_SPLIT.finditer(text):
        pos = m.start()
        while k < len(ranges) and ranges[k][1] <= pos:
            k += 1
        if k < len(ranges) and ranges[k][0] <= pos:
            continue
        while b < len(bounds) and bounds[b] < pos:
            if bounds[b] > start:
                out.append(text[start:bounds[b]])
                start = bounds[b]
            b += 1
        out.append(text[start:pos])
        start = m.end()
    while b < len(bounds):
        if bounds[b] > start:
            out.append(text[start:bounds[b]])
            start = bounds[b]
        b += 1
    out.append(text[start:])
    return out


def _disregard_trailing_cr(words):
    r"""The words of one statement as the destructive rules match them
    (destructive-guard-lexer-round2-deferred, task0004, FR6): a `\r` at the
    end of a word is disregarded.

    The lexer and the tokenizer take space and tab as the only blanks, as
    bash 5.3 does, so in a command text with CRLF line ends a `\r` stays at
    the end of the last word of a line (`git reset --hard\r`) and is a word of
    its own after a separator or a blank (`ls;\r`). Left in the words, it
    would stop a command name, an option, a target, a reserved word or a
    substitution-only word from matching, and a denied command would become an
    allowed one. Only a `\r` at the very end of a word goes: the words the
    lexer and the tokenizer read, and the offsets they report, keep it, and so
    does a `\r` inside a word.

    The disregarded `\r` is not lost (task0008, FR6, NFR6): bash passes it to
    the command as part of the word, so the changed word remembers it in
    `.trailing_cr`, and a decision that would turn the word into an allow
    reads it back (_as_bash_receives()). Only a decision that can lead to
    nothing but ask or deny may go without it. A plain str word, which is
    what the fallback word split yields, becomes a Tok for that.

    A word without a trailing `\r` is returned as the object it is. A changed
    word is a copy that keeps every attribute of its token. An operator is
    never changed. A word that is nothing but `\r` is a run of blanks when it
    is not quoted, so it is dropped; a quoted one is kept as it is."""
    out = []
    for word in words:
        if not word.endswith("\r") or getattr(word, "is_operator", False):
            out.append(word)
            continue
        if getattr(word, "quoted", False):
            # A quoted word's CR may be part of the name bash passes on
            # (`rm -rf "build\r"`); keep it so a safe-target exception
            # cannot match a different name.
            out.append(word)
            continue
        stripped = word.rstrip("\r")
        if not stripped:
            continue
        matched = Tok(stripped)
        if isinstance(word, Tok):
            matched.__dict__.update(word.__dict__)
        matched.trailing_cr = word[len(stripped):]
        out.append(matched)
    return out


def _as_bash_receives(word):
    r"""WORD as bash passes it on: the text matching reads, followed by the
    trailing `\r` _disregard_trailing_cr() took off it (task0008)."""
    return str(word) + getattr(word, "trailing_cr", "")


def _cut_token_pieces(marked, start, end, cuts):
    """The tokens of the one tokenizer token spanning MARKED.text[START:END],
    cut at the offsets CUTS (ascending, strictly inside the span), as
    [(Tok, start, end)] (paren-unseparated-then-body). Only a word that a
    masked arithmetic word is fused with (`((1))then`) reaches here: the
    tokenizer sees the masked `((1))` as word characters and reads the pieces
    on either side of it as one word.

    Each piece has the span of its own part, and is read from the view of that
    part with the settings _tokenize_marked() reads the whole view with
    (backslash-newline pairs taken out first), so its value is restored from
    its own span -- no mask character, no continuation -- and its flags
    (operator, quoted, escaped) are those of its own part: a reserved-word
    piece is a plain, unquoted, unescaped word. A part that does not read as
    exactly one token raises ValueError, which the caller takes for a chunk
    that does not tokenize."""
    view = marked.view
    pairs = marked.pairs
    edges = [start] + list(cuts) + [end]
    out = []
    for lo, hi in zip(edges, edges[1:]):
        piece = view[lo:hi]
        if pairs:
            first = bisect.bisect_left(pairs, lo)
            last = bisect.bisect_left(pairs, hi)
            if first < last:
                parts = []
                cursor = lo
                for at in pairs[first:last]:
                    parts.append(view[cursor:at])
                    cursor = at + 2
                parts.append(view[cursor:hi])
                piece = "".join(parts)
        lex = _TrackingLexer(piece, posix=True, punctuation_chars=PUNCTUATION)
        lex.whitespace = " \t"
        lex.whitespace_split = True
        lex.commenters = ""
        raw = lex.get_token()
        if raw is None or raw == lex.eof:
            raise ValueError("a cut token piece holds no token")
        operator = lex.last_was_operator
        quoted = lex.last_was_quoted or marked.touches_quote(lo, hi)
        escaped = lex.last_was_escaped
        rest = lex.get_token()
        if rest is not None and rest != lex.eof:
            raise ValueError("a cut token piece holds more than one token")
        tok = Tok(
            marked.restore(raw, lo, hi), operator, quoted=quoted, escaped=escaped
        )
        tok.span = (lo, hi)
        if _descriptor_prefix_kind(marked.text, tok.span) == "digits":
            tok.fd_prefix = True
        out.append((tok, lo, hi))
    return out


def _cut_at_body_bounds(marked, toks):
    """(TOKS, STARTS): TOKS -- _tokenize_marked()'s [(Tok, start, end)] --
    with the token a body boundary falls strictly inside cut in two there, and
    STARTS the set of the start offsets of the tokens a statement ends
    directly before: the token that begins at a boundary (paren-unseparated-
    then-body). The boundaries are MARKED.body_bounds, ascending, and the walk
    over them is one pass beside the walk over the tokens."""
    bounds = marked.body_bounds
    count = len(bounds)
    out = []
    starts = set()
    b = 0
    for tok, start, end in toks:
        while b < count and bounds[b] <= start:
            starts.add(start)
            b += 1
        if b >= count or bounds[b] >= end:
            out.append((tok, start, end))
            continue
        cuts = []
        while b < count and bounds[b] < end:
            cuts.append(bounds[b])
            b += 1
        pieces = _cut_token_pieces(marked, start, end, cuts)
        out.append(pieces[0])
        for piece in pieces[1:]:
            starts.add(piece[1])
            out.append(piece)
    return out, starts


# The answers of _ClosingScan.feed().
_CLOSER_FOUND = "found"
_CLOSER_UNSETTLED = "unsettled"


class _ClosingScan:
    """The depth reading of the closer of a `[[ ]]` conditional, one word at
    a time (dbracket-regex-settled). _args_json_conditional_step() reads a
    statement through it. The statement boundary after a closer does not: that
    one is read from the lexer's own state (LexMap.bodies), so a closer this
    scan cannot settle never decides it.

    The closer is placed by the depth of the parentheses of a pattern. A word
    written exactly `=~`, or a word ending in one of `?*+@!` that is directly
    followed by `(` (an extended pattern), starts a pattern; after it, each
    unquoted operator token made of parentheses only changes the depth by one
    for every character (`(` adds one, `)` takes one away), and the closer is
    the first word written exactly `]]` at depth 0 (before any pattern start,
    the first one). A `]]` at depth 1 or more is part of the pattern. The
    closer cannot be placed (feed() answers _CLOSER_UNSETTLED) when the depth
    falls below 0, an operator token holds a parenthesis together with another
    character, a `=~` or an extended-pattern prefix is written across a line
    continuation or `=~` carries a stripped carriage return, or a `]]` touches
    a `|` or, after a pattern start, a parenthesis. The counting restarts with
    every statement (restart()); DEPTH, STARTED and COUNTED (the parenthesis
    tokens counted) are what the reading holds.

    The scan reports two facts apart. feed() answers where the closer is (or
    that it cannot be placed); CONTINUED says whether the spelling of the
    closer that feed() just answered _CLOSER_FOUND for held a line
    continuation (`]`, a backslash, a newline, `]`). Bash removes the
    continuation before it reads, so the word is the closer; the consumer
    decides what that means for itself. _args_json_conditional_step() keeps the
    reading it always had and takes such a closer as one it cannot place."""

    __slots__ = ("marked", "depth", "started", "counted", "continued")

    def __init__(self, marked):
        self.marked = marked
        self.restart()

    def restart(self):
        """Begin counting at depth 0, with no pattern started."""
        self.depth = 0
        self.started = False
        self.counted = []
        self.continued = False

    def feed(self, tok):
        """Read TOK, the next token. _CLOSER_FOUND when TOK is the closer,
        _CLOSER_UNSETTLED when the closer cannot be placed, None to read on.
        CONTINUED is set (to whether TOK's own spelling held a line
        continuation) when TOK is the closer."""
        marked = self.marked
        self.continued = False
        if getattr(tok, "is_operator", False):
            if not self.started:
                return None
            if tok and all(c in "()" for c in tok):
                for c in tok:
                    self.depth += 1 if c == "(" else -1
                    if self.depth < 0:
                        return _CLOSER_UNSETTLED
                self.counted.append(tok)
            elif "(" in tok or ")" in tok:
                return _CLOSER_UNSETTLED
            return None
        src = _args_json_word_source(marked, tok)
        if src is None:
            return None
        carriage_return = getattr(tok, "trailing_cr", "")
        plain = src.replace("\\\n", "")
        if plain == "=~":
            # `=~` written across a line continuation, or with a carriage
            # return stripped from it: where the pattern ends cannot be told.
            if src != "=~" or carriage_return:
                return _CLOSER_UNSETTLED
            self.started = True
            return None
        continued = False
        if plain == "]]" and src != "]]":
            # `]]` written across a line continuation: Bash removes the
            # continuation before it reads, so this is the closer; the
            # neighbours are read past the continuation below.
            src = "]]"
            continued = True
        span = getattr(tok, "span", None)
        if span is not None and plain and plain[-1] in "?*+@!":
            text = marked.text
            after = span[1]
            skipped = False
            while text.startswith("\\\n", after):
                after += 2
                skipped = True
            if text.startswith("(", after):
                if skipped:
                    return _CLOSER_UNSETTLED
                self.started = True
                return None
        if (
            src == "]]"
            and not carriage_return
            and (not self.started or self.depth == 0)
        ):
            before = None
            after_ch = None
            if span is not None:
                text = marked.text
                # Line continuations (a backslash and a newline) are removed
                # by Bash, so the characters next to `]]` are read past them.
                left = span[0]
                while left >= 2 and text[left - 2:left] == "\\\n":
                    left -= 2
                if left > 0:
                    before = text[left - 1]
                right = span[1]
                while text.startswith("\\\n", right):
                    right += 2
                if right < len(text):
                    after_ch = text[right]
            if before == "|":
                # `a|]]` is one regex word in Bash although the lexer splits
                # the statement at the `|`: not a closer.
                return _CLOSER_UNSETTLED
            if self.started:
                # Bash reads `(x)]]` / `]](x)` as one pattern word, so a `]]`
                # touching a parenthesis is not the closer, also across a
                # line continuation.
                if span is None:
                    return _CLOSER_UNSETTLED
                if (before is not None and before in "()") or (
                    after_ch is not None and after_ch in "()|"
                ):
                    return _CLOSER_UNSETTLED
            self.continued = continued
            return _CLOSER_FOUND
        return None


def _lex_layout(chunk, track):
    """lex_segments()'s one lexing pass: (segments, layout, operators).
    SEGMENTS is lex_segments()'s own return value, unchanged.

    CHUNK is a str or a _MarkedText; the offsets below are offsets in the
    text shlex's view was made from (a _MarkedText's TEXT), which is exactly
    as long as that view.

    With TRACK, LAYOUT says where the statements sit in that text as a list:
    LAYOUT[k] is the offset where statement k begins, which is the end of the
    separator before it (0 for the first). Statement k is everything from
    LAYOUT[k] up to LAYOUT[k + 1], its own terminating separator included, or
    to the end of the text for the last one. LAYOUT is None when the chunk
    does not lex, or when a separator's offset could not be confirmed against
    the text.

    OPERATORS, with TRACK, is the record of heredoc operator starts: {k: the
    offsets, ascending, of every `<<` that statement k holds as bare,
    unquoted operator syntax}. Only a token the lexer read from operator
    syntax is searched, so a `<<` inside a quoted word, a comment, an
    expansion or an arithmetic region never enters the record; and a token
    fused with neighbouring punctuation (`;<<`, `(<<`) is searched piece by
    piece, each piece attributed to the statement it falls in. A statement
    holding no such `<<` has no entry. OPERATORS is None exactly when LAYOUT
    is.

    Separators are recognised once, here. Whatever places a heredoc's host
    statement reads these offsets rather than counting separator characters
    on its own, so a redirection (`2>&1`, `&>`, `>|`) or an escape (an
    escaped `;` or `&`, a backslash before a newline) that this pass does
    not count as a separator can never be counted as one by a second
    rule.

    Body boundaries (paren-unseparated-then-body) are turned into statements
    here too, and only here: a statement ends directly before each offset of
    the marked text's BODY_BOUNDS -- the bare `then` / `do` / `else` / `elif`
    the lexer pass read after the closer of a command-position subshell or an
    arithmetic command -- and the next one begins at the boundary, so LAYOUT
    gains that offset and holds one start per statement. The statement ended
    there has the empty string as its separator, which is no pipe, no list
    operator and no case item terminator, and the here-document operator
    records follow the index the split gives. The one token a boundary can
    fall inside (a masked arithmetic word fused with the reserved word,
    `((1))then`) is cut into two tokens (_cut_token_pieces()); the tokenizer is
    not changed. A text for which this is the parse-failure path splits at the
    boundaries as well. For a text X and its semicolon form X' (`;` written
    directly before each boundary reserved word) the layout yields the same
    number of statements with the same token values, the separators differing
    only where X has the empty string and X' has `;`.

    A statement also ends with no separator text where Bash reads a
    `then`, `do`, `else` or `elif` directly after the `]]` that closed a
    conditional command (`if [[ x ]] then cmd; fi`), the statement ends before
    the word, its separator is the empty string and the next statement starts
    at the word (dbracket-unseparated-then-body). The layout does not decide
    that: it ends the statement at each token that starts at an offset the
    lexer named (MARKED.BODY_STARTS, from LexMap.bodies), and keeps no
    reading of command positions, `case` constructs or patterns of its own."""
    marked = chunk if isinstance(chunk, _MarkedText) else _MarkedText.plain(chunk)
    text = marked.text
    bounds = marked.body_bounds
    try:
        toks = _tokenize_marked(marked)
        cut_starts = ()
        if bounds:
            toks, cut_starts = _cut_at_body_bounds(marked, toks)
    except ValueError:
        return [
            (_disregard_trailing_cr(tokens(seg)), False, None)
            for seg in _split_outside_subscripts(text, marked.subscript_ranges, bounds)
            if seg.strip()
        ], None, None

    out, current = [], []
    starts = [0]
    operators = {}
    confirmed = track
    body_starts = marked.body_starts
    for t, tok_start, tok_end in toks:
        if tok_start in cut_starts:
            # A body boundary: the statement ends here with the empty string
            # as its separator, and the next one begins at the boundary.
            out.append((current, True, Tok("", True)))
            current = []
            starts.append(tok_start)
        # punctuation_chars makes shlex fuse adjacent punctuation into one
        # token, so a separator with no space before the next operator
        # (';>', '\n(') arrives as a single token that is neither a clean
        # separator nor a clean operator. Split such fused tokens back into
        # their runs — each all-SEGMENT_CHARS or all-non-SEGMENT_CHARS —
        # before the separator test below, carrying is_operator forward onto
        # every piece so split_redirects() still recognizes the operator half.
        if t and all(c in PUNCTUATION for c in t) and not all(
            c in SEGMENT_CHARS for c in t
        ):
            pieces, i = [], 0
            while i < len(t):
                # `>|` `>&` `&>>` は 1 個のリダイレクト演算子。`|` / `&` が
                # SEGMENT_CHARS でも、演算子全体は割らずに 1 片として残す。
                # 割ると区切りと解釈され、リダイレクト先が次の文へ流出する。
                if REDIRECT.fullmatch(t[i:]):
                    pieces.append(t[i:])
                    break
                j = i + 1
                while j < len(t) and (t[j] in SEGMENT_CHARS) == (
                    t[i] in SEGMENT_CHARS
                ):
                    j += 1
                # 閉じ括弧などに融合した `>|` / `>&`(`)>|` `)>&` `(>|`)。
                # 非区切り文字の連なりが単独の `>` で終わり、直後が `|` か
                # `&` のとき、その 1 文字は演算子の一部であり、区切りでも
                # バックグラウンド指定でもない。連なりに含めて 1 片にし、
                # リダイレクト先が次の文へ流出しないようにする。`>` の前が
                # 括弧でない形(`>>|` `<>|`)は、ここで読む演算子ではない
                # ので、従来どおり割る。
                if (
                    t[i] not in SEGMENT_CHARS
                    and j < len(t)
                    and t[j] in "|&"
                    and t[j - 1] == ">"
                    and j - 2 >= i
                    and t[j - 2] in "()"
                ):
                    j += 1
                # 括弧に融合した入力の fd 複製 `(<&0` `(<&-` `)<&0`。非区切り
                # 文字の連なりが単独の `<` で終わり、直後が `&` で、`<` の前が
                # 括弧のとき、その `&` は `<&` の一部であり、区切りでも
                # バックグラウンド指定でもない。連なりに含めて 1 片にし、
                # fd 番号とその後のコマンドが次の文へ流出しないようにする
                # (`>` の形と同じ読み方。`<<&` `<>&` は演算子でないので従来
                # どおり割る)。
                elif (
                    t[i] not in SEGMENT_CHARS
                    and j < len(t)
                    and t[j] == "&"
                    and t[j - 1] == "<"
                    and j - 2 >= i
                    and t[j - 2] in "()"
                ):
                    j += 1
                pieces.append(t[i:j])
                i = j
            segs = [Tok(p, t.is_operator) for p in pieces]
        else:
            segs = [t]
        # Only a bare operator token is the characters it was read from, so
        # only its offsets can be taken from the lexer's position -- and a
        # separator, like a heredoc operator's `<<`, is always inside one.
        base = None
        if (
            confirmed
            and t.is_operator
            and (any(c in SEGMENT_CHARS for c in t) or "<<" in t)
        ):
            if text[tok_start:tok_end] == t:
                base = tok_start
            else:
                confirmed = False
        offset = 0
        for seg in segs:
            seg_start = None if base is None else base + offset
            offset += len(seg)
            if (
                seg
                and all(c in SEGMENT_CHARS for c in seg)
                and getattr(seg, "is_operator", False)
            ):
                out.append((current, True, seg))
                current = []
                if seg_start is not None:
                    starts.append(seg_start + len(seg))
            else:
                if (
                    tok_start in body_starts
                    and len(segs) == 1
                    and seg in _UNSEPARATED_BODY_WORDS
                    and not getattr(seg, "is_operator", False)
                ):
                    # The lexer read this word as the reserved word that
                    # follows the `]]` closing a conditional command directly
                    # (LexMap.bodies): it ends the statement as a `;` before
                    # it would, with no separator text of its own. The
                    # statement's separator is empty and the next one starts
                    # at the word.
                    out.append((current, True, ""))
                    current = []
                    if confirmed:
                        starts.append(tok_start)
                current.append(seg)
                # The statement under construction is the next one to be
                # appended to OUT. Every `<<` of the piece is recorded,
                # overlapping ones included: each is `<<` in bare operator
                # text, which is all the record says.
                if seg_start is not None and getattr(seg, "is_operator", False):
                    k = seg.find("<<")
                    while k != -1:
                        operators.setdefault(len(out), []).append(seg_start + k)
                        k = seg.find("<<", k + 1)
    out.append((current, True, None))
    out = [(_disregard_trailing_cr(words), lexed, sep) for words, lexed, sep in out]
    if not confirmed or len(starts) != len(out):
        return out, None, None
    return out, starts, operators


def split_redirects(toks, lexed=True):
    """Return (the statement's own words, its redirection tokens).

    `rm -rf /tmp/x > /dev/null` has to be judged on `rm -rf /tmp/x`. With the
    redirect left in, `>` and `/dev/null` looked like two more delete targets
    and the command was denied for writing to the bit bucket. A leading file
    descriptor (`2` in `2>&1`) is part of the redirect too.

    A token counts as a redirect operator only when its text matches the
    operator shape AND — when LEXED, i.e. token provenance is available —
    its own `.is_operator` marking confirms it came from real, unquoted
    operator syntax rather than a word or quoted span. Without that second
    test, a quoted data word whose text happens to look like an operator
    (`echo "2>&1" > ~/.claude/settings.json`) paired with the token after it
    as if it were the operator, and the real `>` that followed lost its
    target. When LEXED is False (the parse-failure fallback, where tokens
    carry no provenance), the text-shape test alone applies, unchanged from
    before this marking existed.
    """
    words, redirects = [], []
    i = 0
    while i < len(toks):
        t = toks[i]
        if REDIRECT.fullmatch(t) and (not lexed or getattr(t, "is_operator", False)):
            if words and words[-1].isdigit():
                redirects.append(words.pop())
            redirects.extend(toks[i : i + 2])
            i += 2
            continue
        words.append(toks[i])
        i += 1
    return words, redirects


def _payload_index(seq, start):
    """Return the index in SEQ of the first token at/after START that is not
    a `.substitution_only` placeholder — an unquoted, unresolved expansion
    that resolves to nothing disappears along with its whole word in a real
    shell, so the word after it is what actually carries a payload. Falls
    back to START itself when nothing past it qualifies (or START is already
    out of range), so a caller can always index SEQ with the result when
    START itself was in range.
    """
    j = start
    while j < len(seq) and getattr(seq[j], "substitution_only", False):
        j += 1
    return j if j < len(seq) else start


def _here_string_target_start(text, after):
    """The offset in TEXT where the target word starts of the `<<<` operator
    that follows the word ending at AFTER (destructive-guard-multi-herestring
    FR2); -1 when what follows is not `<<<`. Bash removes the line
    continuations before it reads the operator, so they may stand before the
    first `<` and between the three of them, and the target word is read past
    the blanks and line continuations that follow the operator. An operator
    carries no `.span` of its own, so this offset is what stands for it: it is
    the offset where the `.span` of its target word starts."""
    at = _skip_continuations(text, after)
    for _ in range(3):
        if not text.startswith("<", at):
            return -1
        at = _skip_continuations(text, at + 1)
    while at < len(text) and text[at] in " \t":
        at = _skip_continuations(text, at + 1)
    return at


def _here_string_feeds_stdin(descriptor, target, words, text, memo):
    """Whether a `<<<` operator feeds stdin (destructive-guard-multi-herestring
    FR2). It is aimed at another descriptor only when one of these is
    observed; in every other case it feeds stdin:

    - DESCRIPTOR, the descriptor word split_redirects() lifted in front of
      this operator (None when the walk met none), has `.fd_prefix` (the
      tokenizer's mark that the Named-descriptor-prefix test,
      _descriptor_prefix_kind(), gave an unquoted, unescaped digit run that
      touches the operator) and a value other than 0;
    - a `{name}` word of WORDS, the statement's words, is a named prefix of
      the operator by that test, and the operator that follows it is `<<<`
      (_here_string_target_start()): the offset where TARGET (the operator's
      target word) starts is the offset where that operator's target starts.
      A word the test calls ordinary (a blank between it and the operator, a
      quote or a backslash in it, a carriage return after it) is a word of
      the command (`bash -s` reads it as `$1`).

    split_redirects() lifts any digit word that precedes an operator, touching
    or not, so the lift alone never decides: a digit word that a blank
    separates from the operator is an ordinary word of the command, and a
    digit word the walk took as the target of the redirect before (the `1` of
    `2>&1<<<`) is no descriptor word at all, which the caller sees as
    DESCRIPTOR None.

    All handling of missing evidence is here, and it reads as "feeds stdin":
    the digit decision needs no text (the mark was made when the word was
    lexed); the `{name}` decision needs TEXT, the str the `.span` offsets of
    WORDS index (the lexer's _MarkedText.text), and a TEXT that is not a str
    leaves no word a named prefix (a segment with no `{name}` word needs none,
    so the last stdin here-string of such a segment is never lost); a TARGET
    without a `.span` cannot be placed. MEMO is a dict the caller keeps for
    the whole walk of one segment, so the offsets are read once."""
    if getattr(descriptor, "fd_prefix", False):
        return str(descriptor).strip("0") == ""
    span = getattr(target, "span", None)
    if span is None:
        return True
    if "starts" not in memo:
        starts = set()
        if isinstance(text, str):
            for word in words:
                word_span = getattr(word, "span", None)
                if _descriptor_prefix_kind(text, word_span) == "name":
                    at = _here_string_target_start(text, word_span[1])
                    if at >= 0:
                        starts.add(at)
        memo["starts"] = starts
    return span[0] not in memo["starts"]


def _here_string_candidate(
    at, words, marked_words, redirects, marked_redirects, quoted_redirects
):
    """(payload, anchor) of the here-string whose `<<<` operator stands at AT
    in REDIRECTS (its target is the next element): the rules the here-string
    branch of extract_shell_payload_anchored() applies to one target word.

    A plain word is the payload. A whole-word substitution (`.substitution_only`)
    is, when it sat inside a pair of double quotes (QUOTED_REDIRECTS), no
    payload (None, None): the substitution's own output would be the script
    (FR7, out of scope). Unquoted, it is an unresolved expansion that resolves
    to nothing and disappears along with its word, so the word after it is
    what a real shell runs: the first word of WORDS from position 1 that is not
    such a placeholder (_payload_index()), or the placeholder itself when
    nothing follows. The words after the `<<<` and its target are in WORDS,
    not in REDIRECTS, since split_redirects() takes only the operator and the
    ONE token right after it into the redirections."""
    if not getattr(redirects[at + 1], "substitution_only", False):
        return marked_redirects[at + 1], marked_redirects[at + 1]
    if at + 1 < len(quoted_redirects) and QUOTED_MARK in quoted_redirects[at + 1]:
        return None, None
    j = _payload_index(words, 1)
    if (
        j > 0
        and j < len(words)
        and not getattr(words[j], "substitution_only", False)
    ):
        return marked_words[j], marked_words[j]
    return marked_redirects[at + 1], marked_redirects[at + 1]


def extract_shell_payload(toks, lexed, quoted_toks=None):
    """The literal script a shell-invocation segment (TOKS) will execute —
    extract_shell_payload_anchored()'s first value, None when there is no
    such script. See that function for the contract."""
    return extract_shell_payload_anchored(toks, lexed, quoted_toks)[0]


def extract_shell_payload_anchored(
    toks, lexed, quoted_toks=None, word_count=None, source_text=None
):
    """Return (payload, anchor, extra_payload, extra_anchor): the literal
    script a shell-invocation segment (TOKS) will execute via `-c`, `eval`, or
    a here-string (`<<<`) redirect aimed at a shell word, and the token of
    TOKS that script was taken from — the payload word (for `eval`, its first
    argument) whose position in the original command string is where the
    payload's own statements are anchored (statements() origin positions).
    Returns (None, None, None, None) when the segment is not such an
    invocation, its payload is not a single literal token statements() can
    push back onto its own queue and re-scan like any other statement, or
    (task0001 FR4/FR7) the payload argument position is a substitution
    enclosed in quotes. ANCHOR is always one of the very objects in TOKS
    (never a rebuilt copy), so statements() finds it again by identity.

    The two EXTRA values (destructive-guard-multi-herestring FR1) are an
    additional candidate of the here-string source and (None, None) for every
    other source. A shell word without a `-c` payload reads its script from
    stdin, and a segment may hold several here-strings, of which bash feeds
    the last one that is aimed at stdin. So the first pair stays what it was
    before this feature, the body of the FIRST `<<<` operator that has a
    target, and the extra pair is the body of the LAST `<<<` that feeds stdin
    (_here_string_feeds_stdin()), when that is another operator than the
    first. Each candidate takes one count of MAX_SHELL_PAYLOAD_EXPANSIONS; with
    the counter used up a candidate is not queued and the scan-budget ask is
    held, as for any other payload. statements() queues the first pair like
    any other payload, and the extra one only after every payload that is not
    derived from an extra pair has taken its own count (see statements()).
    Each target word goes through the rules of
    _here_string_candidate() on its own: a substitution-only first target
    still decides the first pair, and the walk goes on to the last stdin
    here-string; a quoted whole-word substitution as the last target gives no
    extra pair, and the walk does not fall back to an earlier here-string.
    When the extra pair's anchor is the very token the first pair's anchor is
    (both promote to the same following word), the extra pair is dropped.
    Other stdin redirects (`<file`, `<&`, `<>`, here-doc `<<`) are not looked
    at when the last stdin here-string is chosen. The `eval` and `-c`
    branches take precedence and give no extra pair. SOURCE_TEXT is the text
    the `.span` offsets of TOKS index (the chunk's _MarkedText.text), which
    the descriptor prefix of a `{name}` word is read from, by the
    Named-descriptor-prefix test (_descriptor_prefix_kind()); None means the
    raw text is missing: no word is a `{name}` prefix then, and a here-string
    whose digit prefix does not aim it elsewhere feeds stdin
    (_here_string_feeds_stdin() handles every missing-evidence case; this
    function has no branch of its own for it).

    Command-name determination reads the words bash passes on: a `{name}`
    word that the Named-descriptor-prefix test marks as the prefix of a
    redirect operator (`{fd}<<< x bash <<< 'BODY'`, `{fd}>/dev/null bash -c
    'BODY'`) is no word of the command and is taken out of the words before
    the command name, the arguments and the payload index are read. A word
    that is quoted, escaped, separated from the operator by a blank or ended
    by a carriage return stays a word (`'{fd}'<<< x bash` runs `{fd}`). After
    that the `eval`, `-c` and here-string branches work as they did, `-c`
    first.

    A `<<<` operator written with a line continuation after its first or
    second `<` is one operator for the tokenizer: its token is `<<<`, and the
    descriptor prefix before it is read through the continuation by the
    Named-descriptor-prefix test, so the walk below meets it as it meets an
    operator written without one. The lexer, on the other hand, reads the
    split operator as a tail source (P16: its here-document reading cannot
    place a delimiter), from which on no quote region opens; the hook answers
    such a command with the ask `unreadable-heredoc-delimiter`, or with a deny
    that the statements read in the tail earn. The walk takes the target
    token the tokenizer gives.

    Out-of-scope declaration (FR7, task0002; stated identically in the case
    labels for the two forms it covers and here — a divergence in scope
    between the two is a defect): this hook's static analysis deliberately
    does not decide two forms, both left `allow` by design rather than by
    oversight. First, the form returning None here — a substitution enclosed
    in quotes at the payload position — because deciding it would require
    evaluating the substitution's own expanded output as the script body,
    and this module never evaluates anything (NFR1). Second, unrelated to
    this function — read_command_name_evidence()'s "unreadable" result — a
    substitution-headed statement whose command name cannot be read
    statically out of the substitution's own text.

    The top-level `command` of a decoded `--args-json` value (a `mcp-bridge
    run` statement other than the notion pair) is another source of shell
    payloads (mcp-bridge-args-json-exec-guard FR5). This function does not
    extract it: statements() queues it through
    _queue_args_json_chunks(), as a shell payload like the ones extracted
    here, but taking no count from MAX_SHELL_PAYLOAD_EXPANSIONS; the relative
    scan budget of statements() bounds it. Two forms of that source are out
    of scope (mcp-bridge-args-json-exec-guard FR8; stated with the same scope
    in the docstring of _mcp_bridge_args_json_chunks() and in the labels of
    the cases that cover them -- a divergence in scope between them is a
    defect). Neither is sent to `ask`; each keeps the verdict it has without
    the decoded-value inspection:

    - O1: a command written as plain text, without a substitution, in a key
      other than the top-level `command` (for example the `input` of
      desktop-commander's `interact_with_process`), or in a `command` key
      below the top level. Only the candidate search applies there.
    - O2: the forms that keep the raw-string verdict (FR6):
      1. an `--args-json` value word that is not static, set by a
         substitution, a variable expansion or the like (a substitution Bash
         itself runs is still re-scanned);
      2. a word in flag position that is not static in the same sense;
      8. a value word of the mcp, tool, format or session flag, or the value
         part after the `=` of a flag word, that Bash expansion turns into a
         word count other than one, shifting where mcp-bridge reads flags and
         values so that a later args-json value is hidden (the flag reading
         reads words as written, and the form keeps its current verdict
         without the decoded-value inspection and is not sent to ask);
      3. an unknown flag;
      4. a value-taking flag with no value word;
      5. no `--args-json`;
      6. a value that does not decode as JSON;
      7. a decoded value whose top level is not an object.

    Only lexed (LEXED True) segments are examined: token provenance is what
    tells split_redirects() a real `<<<` apart from a quoted word that merely
    looks like one, and head()/split_redirects() both expect that provenance
    to be present. On the parse-failure fallback (LEXED False) this returns
    None, same as any other feature here that depends on tokenization; the
    fallback's own whole-segment matching still sees the raw text.

    Structural decisions (which word is the command, which args are `-c`/
    redirects) are made on marker-stripped spellings, so residual
    UNRESOLVED_MARK characters in TOKS cannot desync those comparisons; the
    payload text itself is still pulled from the corresponding marked token,
    so its substitution evidence survives into the re-scanned statement.

    QUOTED_TOKS (task0001 FR4) is statements()'s parallel lexing of the SAME
    chunk through _mark_quoted_substitutions() instead of
    _mark_substitutions() — identical token shape, differing only in
    whether a payload-position substitution's marker is QUOTED_MARK (it sat
    inside a pair of double quotes in the raw text) or UNRESOLVED_MARK
    (everywhere else, including no quotes at all, single quotes — a real
    shell would not expand a substitution there either; the marking still
    covers it, and statements() skips the re-scan of its body only under the
    conditions of _single_quote_skip_spans() of destructive-guard-false-deny,
    which a command holding a `-c`/eval/here-string payload never meets --
    or quotes mixed with other text). None (the
    caller could not supply a same-shaped parallel) is treated as "never
    quoted", which reproduces this function's pre-FR4 behaviour exactly
    rather than guessing.

    When the argument sitting right after `-c` (or a bare here-string
    target) is itself a whole-word substitution (`.substitution_only`):

    - Unquoted (FR5, unchanged): an unresolved expansion that resolves to
      nothing disappears along with its entire word in a real shell, so the
      word AFTER it is what `-c`/the here-string actually runs — this walks
      past any run of such placeholders to find that word (_payload_index()),
      falling back to the placeholder itself when nothing follows it.
    - Quoted (FR4): the word survives even an empty expansion (a quoted
      empty string is still one argument), so THIS position — not the next
      word — is the real payload boundary; the following argument is the
      shell's own `$0`, not script text, and is left alone (no promotion).
      The substitution's own expanded output is what a real shell would
      actually run there, but resolving that requires evaluating the
      substitution, which this module never does (NFR1) — out of scope, by
      design (FR7, same declared range as read_command_name_evidence()'s
      "unreadable": a form whose substitution's expanded output itself
      becomes the script body is outside this hook's static analysis). This
      function returns None for that position rather than guess at it.

    Both bullets above apply ONLY when the payload-position word is a
    substitution IN ITS ENTIRETY (`.substitution_only`) — checked first, on
    both the `-c` side and the here-string side alike (task0002 FR4/FR5/
    FR12: the two are now symmetric). Anything else at that position —
    including a word that merely CONTAINS a quoted substitution somewhere
    inside it, mixed with other text — always falls to the plain, always-
    re-scan return below, regardless of quoting. Before task0002 the `-c`
    side tested containment (`QUOTED_MARK` present ANYWHERE in the word)
    without checking whole-word-ness first, which silently cancelled the
    rescan of an ordinary mixed body — `bash -c 'cd "$(dirname /a/b)" &&
    rm -rf ~'` interpolates a directory name next to a destructive command,
    and the quoted substitution nested inside that word was enough to stop
    the rescan of the whole argument. The here-string side already tested
    whole-word-ness first; the `-c` side now matches it.

    Only stage 3 (this function and its helpers) ever reads quote
    information; the marker structure (UNRESOLVED_MARK / SUBSTITUTION_STANDIN
    / Tok's three attributes) is unchanged, and no quote knowledge leaks
    into head() / git_subcommand() / check_rm(), which keep working from
    tokens alone.

    WORD_COUNT (FR10, 41774f12f61e3cdc) is, when the caller has it, how many
    of the leading tokens of TOKS are the statement's own words — the caller
    built TOKS as its shaped words followed by its redirects. `eval` builds
    its payload from those words alone: the redirects are handed over as the
    tokens after them and never join the payload text, and a digit word among
    eval's words stays a word. Splitting TOKS again would lift such a digit
    word out as the file descriptor of the first redirect that follows it
    (`eval >/dev/null rm -rf 123` read the `123` that way, and its payload
    came out as `rm -rf`). Without WORD_COUNT (None) the whole of TOKS is
    split, as before; the `-c` and here-string branches always read the
    split TOKS.
    """
    if not lexed:
        return None, None, None, None

    # Structural decisions use marker-stripped spellings. The parallel
    # marked lists retain the evidence that must be copied into a payload
    # before statements() scans it again.
    comparison_toks = _strip_unresolved_marks(toks)
    words, redirects = split_redirects(comparison_toks, lexed)
    marked_words, marked_redirects = split_redirects(toks, lexed)
    if len(words) != len(marked_words) or len(redirects) != len(marked_redirects):
        # A mismatch means the marker's presence made split_redirects() draw
        # the word/redirect boundary differently between the two passes.
        # Falling back to `return None` here would skip re-scanning the
        # payload entirely (fail-open); instead fall back to judging and
        # extracting from the marked side alone, same as before this mismatch
        # check existed.
        words, redirects = marked_words, marked_redirects

    # task0001 FR4: QUOTED_TOKS mirrors TOKS's own shape (see docstring). A
    # length mismatch against marked_words/marked_redirects — the same
    # failure mode the block above already guards against for the ordinary
    # marked side — falls back to "never quoted" rather than guessing.
    if quoted_toks is not None:
        quoted_words, quoted_redirects = split_redirects(quoted_toks, lexed)
        if len(quoted_words) != len(marked_words) or len(
            quoted_redirects
        ) != len(marked_redirects):
            quoted_words, quoted_redirects = marked_words, marked_redirects
    else:
        quoted_words, quoted_redirects = marked_words, marked_redirects

    # Command-name determination (destructive-guard-multi-herestring FR1): a
    # `{name}` word that the Named-descriptor-prefix test marks as the prefix of
    # a redirect operator (`{fd}<<< x bash ...`, `{fd}>/dev/null bash ...`) is
    # no word of the command. It is taken out of every parallel list, so the
    # command name, the arguments and the payload index below all read the
    # words bash passes on. A segment without such a word keeps its words. The
    # feeds-stdin test below still reads the `{name}` words, so it is given
    # the statement's words as they were before the removal (STATEMENT_WORDS).
    statement_words = marked_words
    named = {
        k
        for k, w in enumerate(marked_words)
        if _descriptor_prefix_kind(source_text, getattr(w, "span", None)) == "name"
    }
    if named:
        words = [w for k, w in enumerate(words) if k not in named]
        quoted_words = [w for k, w in enumerate(quoted_words) if k not in named]
        marked_words = [w for k, w in enumerate(marked_words) if k not in named]

    word, args = head(words)
    marked_args = marked_words[-len(args):] if args else []
    quoted_args = quoted_words[-len(args):] if args else []

    if word == "eval":
        if word_count is not None:
            # FR10: eval's own words, exactly as the statement's shaping
            # separated them from its redirects (WORD_COUNT, see the
            # docstring) — not the words of a second split of TOKS, which
            # reads a digit word right before the redirects as their fd.
            eval_marked = list(toks[:word_count])
            _eval_word, eval_args = head(_strip_unresolved_marks(eval_marked))
            marked_args = eval_marked[-len(eval_args):] if eval_args else []
        if marked_args:
            return " ".join(marked_args), marked_args[0], None, None
        return None, None, None, None
    if word in SHELL_WORDS:
        if "-c" in args:
            idx = args.index("-c")
            if idx + 1 < len(args):
                # task0002 FR4/FR5: symmetric with the here-string branch
                # below — whole-word-ness is checked FIRST. A word that is
                # not a substitution in its entirety always falls straight
                # through to the plain return, regardless of quoting; only
                # a whole-word substitution's OWN quoting decides between
                # "this is the payload boundary" (quoted) and "promote to
                # the next word" (unquoted).
                if not getattr(args[idx + 1], "substitution_only", False):
                    return marked_args[idx + 1], marked_args[idx + 1], None, None
                if idx + 1 < len(quoted_args) and QUOTED_MARK in quoted_args[idx + 1]:
                    return None, None, None, None
                promoted = marked_args[_payload_index(args, idx + 1)]
                return promoted, promoted, None, None
        # Walk the redirections in order: an operator consumes itself and its
        # one target word, a non-operator element is a descriptor word that
        # split_redirects() lifted for the operator right after it. The walk
        # does not stop at the first `<<<`: it remembers the first one that
        # has a target (the first candidate, handled as before) and the last
        # one that feeds stdin (the additional candidate).
        first_at = None
        stdin_at = None
        descriptor = None
        feeds_memo = {}
        i = 0
        while i < len(redirects):
            t = redirects[i]
            if REDIRECT.fullmatch(t):
                if t == "<<<" and i + 1 < len(redirects):
                    if first_at is None:
                        first_at = i
                    if _here_string_feeds_stdin(
                        descriptor, marked_redirects[i + 1], statement_words,
                        source_text, feeds_memo,
                    ):
                        stdin_at = i
                descriptor = None
                i += 2
            else:
                descriptor = marked_redirects[i]
                i += 1
        if first_at is None:
            return None, None, None, None
        lists = (redirects, marked_redirects, quoted_redirects)
        payload, anchor = _here_string_candidate(
            first_at, words, marked_words, *lists
        )
        extra_payload, extra_anchor = None, None
        if stdin_at is not None and stdin_at != first_at:
            extra_payload, extra_anchor = _here_string_candidate(
                stdin_at, words, marked_words, *lists
            )
            if extra_anchor is anchor:
                # The same token a second time (SPEC A-8): not queued twice.
                extra_payload, extra_anchor = None, None
        return payload, anchor, extra_payload, extra_anchor
    return None, None, None, None


class HeredocRecord:
    """One here-document found by strip_heredocs(): BODY is the raw text
    removed for it, and OP_START/OP_END are the character offsets, in the
    STRIPPED chunk strip_heredocs() returns, of this heredoc's own operator
    (`<<`/`<<-` through its delimiter word) -- enough to find, by re-lexing
    around that span, which statement the operator sits in (Component 2's
    "host statement"), without strip_heredocs() itself needing to know
    anything about statements, substitutions, or pipelines.

    QUOTED is whether the delimiter word itself was written quoted
    (`<<'EOF'`/`<<"EOF"`/`<<\\EOF`) -- when it is, the shell never expands
    anything inside the body (it is taken completely literally), but when
    it is NOT, the shell expands `$(...)`/`` `...` `` inside the body before
    the body ever reaches the destination command -- true regardless of
    whether that destination is a data command or a sink. A `data`
    destination therefore still needs its body's own substitutions scanned
    whenever QUOTED is False; only a quoted delimiter makes the body inert.
    """

    __slots__ = ("body", "op_start", "op_end", "quoted")

    def __init__(self, body, op_start, op_end, quoted=False):
        self.body = body
        self.op_start = op_start
        self.op_end = op_end
        self.quoted = quoted


class _StrippedWithShellSubstitution(str):
    """A chunk with its heredoc bodies removed (_strip_heredocs_mapped()), one
    of which has an unquoted delimiter and holds something that may change the
    shell state of the caller: a Bash 5.3 current-shell substitution
    (args-json-quoting-bypass TM-1) or an expansion that re-evaluates a value
    as code in the current shell (args-json-deferred-eval-bypass FR1; see
    _bodies_hold_current_shell_substitution()). The shell expands such a body,
    so `${ cmd; }` / `${| cmd; }` in it runs in the current shell and its state
    change (a nameref included) outlasts the heredoc, and an arithmetic
    expansion or a `${var@P}` in it evaluates a value there. The text is equal
    to, and hashed like, the plain stripped text; the type alone carries the
    fact, to the _MarkedText built from it (MARKED.source), where
    _ChunkLinks.register() reads it. Nothing is kept outside the value, so the
    answer for a chunk never depends on what was judged before it."""

    __slots__ = ()


def _bodies_hold_current_shell_substitution(records):
    """Whether one of the HeredocRecord RECORDS has an unquoted delimiter and a
    body that may change the shell state of the caller, which the shell
    expands before the destination command reads the body: it holds a
    current-shell substitution opener (`${` followed by whitespace or `|`,
    line continuations removed), or an expansion that re-evaluates a value as
    code in the current shell. The second reading is the lexer's own, in its
    `heredoc-body` mode (quote characters and a bare `((` are literal, the `$`
    expansions are recognised), counted by the rules of the expansion level
    (_args_json_regions_defer_evaluation()): subshell bodies are left out. The
    body is read as written and, when it holds a line continuation, with the
    continuations removed as well. A body the lexer cannot settle (its work
    bound exceeded, or any other failure) reads as holding one, the safe
    side; nothing is raised, since the removal step serves every command the
    hook judges. The body of a quoted delimiter is not expanded and is left
    out."""
    for record in records:
        if record.quoted:
            continue
        body = record.body.replace("\\\r\n", "").replace("\\\n", "")
        if re.search(r"\$\{[\s|]", body):
            return True
        if "$" not in record.body:
            continue
        texts = [record.body]
        if body != record.body:
            texts.append(body)
        for text in texts:
            try:
                regions = lex_shell(text, "heredoc-body", False).regions
                if _args_json_regions_defer_evaluation(text, regions):
                    return True
            except Exception:
                return True
    return False


def _strip_heredocs_mapped(chunk, lexmap=None):
    """(CHUNK with every real heredoc body removed, the ordered list of
    HeredocRecord, the original-to-stripped _PositionMap). Which `<<` is a
    real operator, and which lines are its body, is lex_shell()'s judgment
    (P6, FR8): this function only cuts the lines the lexer reported. LEXMAP
    is lex_shell(CHUNK, "shell") when the caller already holds it.

    Each removed body -- the body lines and the delimiter line, through its
    line end -- is one `replace` segment of the map (its stripped range
    empty, its REF the body's HeredocRecord); the text between bodies is
    copied verbatim. Construction is linear in the chunk.

    The stripped text is a plain str, except when a removed body with an
    unquoted delimiter holds a current-shell substitution or an expansion that
    re-evaluates a value in the current shell, or a body the lexer cannot
    settle: it is then a _StrippedWithShellSubstitution, so that the fact
    outlives the removal of the body
    (_bodies_hold_current_shell_substitution(), which raises nothing)."""
    if lexmap is None:
        lexmap = lex_shell(chunk, "shell")
    ops = [op for op in lexmap.heredocs if op.body_start is not None]
    if not ops:
        return chunk, [], _identity_map(len(chunk))
    close_ends = [op.close_end for op in ops]
    removed_before = [0]
    for op in ops:
        removed_before.append(removed_before[-1] + op.close_end - op.body_start)

    def stripped_pos(pos):
        # Bodies removed from before POS: the ones that end at or before it.
        return pos - removed_before[bisect.bisect_right(close_ends, pos)]

    out = []
    records = []
    segments = []
    cursor = 0
    new_cursor = 0
    for op in ops:
        record = HeredocRecord(
            chunk[op.body_start : op.body_end],
            stripped_pos(op.start),
            stripped_pos(op.end),
            op.quoted,
        )
        records.append(record)
        if op.body_start > cursor:
            out.append(chunk[cursor : op.body_start])
            length = op.body_start - cursor
            segments.append(
                ("copy", cursor, op.body_start, new_cursor, new_cursor + length, None)
            )
            new_cursor += length
        segments.append(
            ("replace", op.body_start, op.close_end, new_cursor, new_cursor, record)
        )
        cursor = op.close_end
    if cursor < len(chunk):
        out.append(chunk[cursor:])
        length = len(chunk) - cursor
        segments.append(
            ("copy", cursor, len(chunk), new_cursor, new_cursor + length, None)
        )
        new_cursor += length
    stripped = "".join(out)
    if _bodies_hold_current_shell_substitution(records):
        stripped = _StrippedWithShellSubstitution(stripped)
    return stripped, records, _PositionMap(segments, len(chunk), new_cursor)


def strip_heredocs(chunk):
    """Return (CHUNK with every heredoc body removed, an ordered list of
    HeredocRecord). See the task plan's Component 1 for the exact
    postconditions this implements; in short:

    - A line with one heredoc operator strips exactly as the old single-
      pattern version did: the operator line stays, the body and the
      delimiter line go.
    - Several operators on one line consume body lines in left-to-right
      order, each up to its own delimiter line, the next starting right
      after that delimiter line.
    - An operator whose delimiter never appears in the rest of the input
      consumes nothing (its would-be body stays in the chunk, exactly as
      before this task), and does not stop a LATER operator on the same
      line from finding its own delimiter independently.
    - Only a REAL operator is collected: a `<<WORD` inside single quotes,
      double quotes, a `#`-comment, a parameter expansion or an arithmetic
      region is not syntax at all, so it opens no heredoc and consumes no
      body -- it stays in the chunk as ordinary text and the lines after it
      stay where they are, to be read by their actual syntax. A real
      operator inside a command substitution stays one, even when the
      substitution sits in a double-quoted string. The body lines of a real
      operator change no lexer state, so a quote character or `#` inside one
      opens nothing in the command text after its delimiter line.

    Which operators are real, and which lines are their bodies, is decided
    by lex_shell() (destructive-guard-unified-lexer FR8); nothing here
    classifies a character. The delimiter-line lookup is the lexer's indexed
    one: finding (or ruling out) an operator's own closing line is a bisect
    into the candidate lines of that one word, never a scan of everything
    after the operator, so an unterminated operator does not cost a fresh
    pass over the remaining input (NFR3, TM-5).

    _strip_heredocs_mapped() is the same result plus the position map from
    the original chunk to the stripped one."""
    stripped, records, _omap = _strip_heredocs_mapped(chunk)
    return stripped, records


# --- Component 2: per-heredoc destination decision -------------------------
#
# A heredoc's body is data, sink-bound, or of undeterminable destination,
# judged from the statement its own operator sits in (the "host statement")
# and, when that statement is itself inside a command substitution, every
# statement enclosing that substitution in turn -- see the task plan's
# Component 2 for the exact rules. The functions below implement that
# decision; _heredoc_destinations() is the single entry point statements()
# calls, once per popped chunk, with every heredoc found in it.

# Process-substitution operators (`<(`/`>(`), matched either as one fused
# token (adjacent in the source, e.g. `>(bash)`) or as two adjacent operator
# tokens (a space in between, e.g. `> (bash)`) -- see _has_process_
# substitution().
PROCESS_SUB_TOKENS = ("<(", ">(")

# VAR=value assignment shape (`NAME=value` and the append form `NAME+=value`,
# which bash reads as an assignment prefix just the same), the one test
# _skip_assignments_and_wrappers(), _shape_leading() and _deferral_head() apply
# at command position, and _is_assignment_only() below checks against an
# ALREADY-shaped statement's remaining words -- a different question ("is EVERY
# word one of these") from the skip's own ("skip a run of these at the front").
ASSIGNMENT_PREFIX = re.compile(r"^[A-Za-z_]\w*\+?=")

class _StmtInfo:
    """One statement's contribution to a heredoc destination decision: its
    own command WORD (None when it has none of its own, or lexing failed --
    see PARSE_FAILED), whether a LATER statement in its own pipeline has a
    sink command word (PIPELINE_SINK), whether such a stage leaves the
    destination undetermined, as judged (PIPELINE_UNDETERMINED) and with the
    FR4-downgraded words restored (RESTORED_PIPELINE_UNDETERMINED), whether
    it contains a process substitution (HAS_PROCESS_SUB), and whether every
    one of its own words is a VAR=value assignment (IS_ASSIGNMENT_ONLY --
    the exemption Component 2 gives an enclosing statement that only stores a
    substitution's output).
    """

    __slots__ = (
        "word", "pipeline_sink", "pipeline_undetermined", "has_process_sub",
        "is_assignment_only", "parse_failed", "python_program",
        "plain_assignment", "downstream_safe", "substitution_argument_of_word",
        "skipped_downgrade", "restored_pipeline_undetermined",
    )

    def __init__(
        self, word=None, pipeline_sink=False, pipeline_undetermined=False,
        has_process_sub=False, is_assignment_only=False, parse_failed=False,
        python_program=False, plain_assignment=False, downstream_safe=False,
        substitution_argument_of_word=False, skipped_downgrade=None,
        restored_pipeline_undetermined=False,
    ):
        # SKIPPED_DOWNGRADE: _Stmt.skipped_downgrade of the statement (C5),
        # read by the restored reading whether the statement is the host or an
        # enclosing one.
        self.skipped_downgrade = skipped_downgrade
        # RESTORED_PIPELINE_UNDETERMINED: PIPELINE_UNDETERMINED in the
        # restored reading of C5 (_pipeline_downstream()'s third finding).
        self.restored_pipeline_undetermined = restored_pipeline_undetermined
        # SUBSTITUTION_ARGUMENT_OF_WORD: a substitution sits in an argument
        # word of this statement (not a redirect target or an assignment
        # value), and every SHELL_SINK match among its tokens is inside its
        # own command word, which holds one.
        self.substitution_argument_of_word = substitution_argument_of_word
        # PLAIN_ASSIGNMENT: only plain scalar NAME=value / NAME+=value words
        # (no subscript, no arithmetic). DOWNSTREAM_SAFE: every downstream
        # pipeline stage is a literal-argument filter (grep/head/tail/wc/
        # cat/tee) and no compound group is open at the statement.
        self.plain_assignment = plain_assignment
        self.downstream_safe = downstream_safe
        self.word = word
        self.pipeline_sink = pipeline_sink
        self.pipeline_undetermined = pipeline_undetermined
        self.has_process_sub = has_process_sub
        self.is_assignment_only = is_assignment_only
        self.parse_failed = parse_failed
        # PYTHON_PROGRAM: the statement runs a Python interpreter on its one
        # heredoc as the program (_python_program_statement()).
        self.python_program = python_program


# `git`/`gh` are in DATA_COMMANDS on the premise that their stdin/arguments
# are never executed. `-c <name>=<value>` breaks that premise: it can define
# a shell alias (`-c alias.x=!bash`) that a following subcommand invocation
# then runs, turning what looks like a data command into code execution.
# `--config-env=<name>=<envvar>` reads the value out of an environment
# variable instead of the command line, but defines the exact same kind of
# config entry — same risk, same treatment. Any `-c`/`--config`/
# `--config-env`/`--git-dir`-style option value cannot be read statically
# for this, so a gh invocation carrying a bare `-c` (or `-C`, which git also
# treats as a global option position, though it only changes cwd) is judged
# conservatively: not a data command at all.
#
# `git` itself no longer uses this condition (task0003, IMPLEMENTATION.md
# D3/SC1): its own data/undeterminable split is _git_is_data() below, a
# closed list of built-in subcommands rather than a flag blocklist, because
# an alias route through `git` is not confined to `-c`/`--config`/
# `--config-env`/GIT_CONFIG_* — any subcommand not on that closed list can
# itself BE an alias defined by a configuration source this module never
# reads (a `.gitconfig` file, say), and a flag-shaped test can only ever
# catch the routes that happen to look like a flag. `gh` keeps this
# condition unchanged; task0003 changes what SC1 decides for `git` only.
GIT_LIKE_DATA_COMMANDS = frozenset({"gh"})
GIT_UNSAFE_GLOBAL_FLAGS = {"-c", "--config", "--config-env"}

# GIT_CONFIG_COUNT/GIT_CONFIG_KEY_<n>/GIT_CONFIG_VALUE_<n>/
# GIT_CONFIG_PARAMETERS, set as VAR=value assignments leading a gh
# invocation, configure it exactly as `-c`/`--config`/`--config-env` do —
# including defining an alias — with no `-c`-shaped flag anywhere on the
# command line for the checks above to see. (`git` no longer reads this;
# see GIT_LIKE_DATA_COMMANDS above.)
GIT_CONFIG_ENV_RE = re.compile(r"^GIT_CONFIG_(COUNT|KEY_\d+|VALUE_\d+|PARAMETERS)=")


def _git_alias_risk(word, shaped, leading=()):
    """True when WORD is `gh` and either SHAPED (its own shaped argument
    list, command word included) carries a `-c`/`--config`/`--config-env`
    global option, or LEADING (the VAR=value assignment tokens stripped
    from in front of the command word before SHAPED was built) carries a
    GIT_CONFIG_-prefixed assignment — see GIT_LIKE_DATA_COMMANDS's own
    comment for why either disqualifies it from being treated as a data
    command. `git` is judged by _git_is_data() instead, not by this
    function (task0003)."""
    if word not in GIT_LIKE_DATA_COMMANDS:
        return False
    if any(GIT_CONFIG_ENV_RE.match(a) for a in leading):
        return True
    for a in shaped[1:]:
        if a in GIT_UNSAFE_GLOBAL_FLAGS or any(
            a.startswith(f"{flag}=") for flag in GIT_UNSAFE_GLOBAL_FLAGS
        ):
            return True
    return False


# `git`'s own global options that take a value, either as a separate token
# or attached with `=` — task0003 Change 1, task plan step 1. Skipped left
# to right before the subcommand word is read, so `git -c user.name=x
# commit` and `git -C /tmp/r commit` still reach their subcommand.
GIT_GLOBAL_VALUE_FLAGS = frozenset(
    {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
)
# `git`'s own global options that take no value — skipped the same way, but
# consuming only their own token.
GIT_GLOBAL_BOOLEAN_FLAGS = frozenset(
    {
        "-p", "-P", "--paginate", "--no-pager", "--bare", "--no-replace-objects",
        "--literal-pathspecs", "--glob-pathspecs", "--noglob-pathspecs",
        "--icase-pathspecs", "--no-optional-locks",
    }
)

# The closed list of `git` built-in subcommands SC1 treats as data (task
# plan step 3) — stdin/arguments a real shell never hands to a configured
# or option-named program. `credential` and `hook` are deliberately absent
# (each hands stdin to a configured program); so are `bisect`,
# `filter-branch`, `submodule`, `difftool`, `mergetool` and `rebase` (each
# runs a program named in its own options or configuration). Any subcommand
# NOT on this list — including an alias defined by any configuration
# source, an external `git-*` program, or an unlisted built-in — is
# undeterminable (task plan step 4): a built-in cannot be shadowed by an
# alias, so this closed list is the only route through which an alias can
# be reached.
GIT_DATA_SUBCOMMANDS = frozenset(
    {
        "add", "am", "apply", "blame", "branch", "cat-file", "check-attr",
        "check-ignore", "check-mailmap", "commit", "commit-tree", "diff",
        "diff-tree", "fast-import", "hash-object", "interpret-trailers",
        "log", "ls-files", "ls-tree", "mailinfo", "mailsplit", "mktag",
        "mktree", "notes", "rev-list", "rev-parse", "show", "status", "tag",
        "update-index", "update-ref",
    }
)


def _statically_unknown_word(word):
    """Whether WORD -- a shaped token -- cannot be read statically: built
    entirely from a command substitution (`.substitution_only`), or
    carrying an unresolved variable/positional/special-parameter expansion
    anywhere in its own text (UNRESOLVED_EXPANSION/UNRESOLVED_PARAM — the
    same two tests check_rm() already uses for an unresolvable rm target).
    """
    return bool(
        getattr(word, "substitution_only", False)
        or UNRESOLVED_EXPANSION.search(word)
        or UNRESOLVED_PARAM.search(word)
    )


def _git_global_options_end(args):
    """The index in ARGS -- everything after the `git` command word -- where
    `git`'s own global options end: `-C`/`-c`/`--git-dir`/`--work-tree`/
    `--namespace`/`--config-env` with their value (a separate token, or
    attached with `=`) and the value-less options in GIT_GLOBAL_BOOLEAN_FLAGS
    are passed over left to right. Shared by _git_is_data(), which reads the
    word at that index as the subcommand, and by the FR6 skipped-word sink
    check, which reads ARGS[:index] as the words the resolution skipped.
    """
    i = 0
    n = len(args)
    while i < n:
        a = args[i]
        if a in GIT_GLOBAL_VALUE_FLAGS:
            i += 2
            continue
        if any(a.startswith(f"{flag}=") for flag in GIT_GLOBAL_VALUE_FLAGS):
            i += 1
            continue
        if a in GIT_GLOBAL_BOOLEAN_FLAGS:
            i += 1
            continue
        break
    return i


def _git_is_data(args):
    """Whether a `git` statement counts as a data command (task0003 Change
    1 / task plan "Change 1: the git condition in statement classification
    (SC1)"). ARGS is everything after the `git` command word itself (as
    head() returns it) -- global options, the subcommand, and whatever
    follows.

    Global options are skipped left to right first (GIT_GLOBAL_VALUE_FLAGS/
    GIT_GLOBAL_BOOLEAN_FLAGS, task plan step 1). The statement is
    undeterminable (returns False) when, after that skip: another
    `-`-leading word remains before a subcommand is reached (this includes
    `--exec-path`, which is not on either recognized-option list, so it
    falls straight into this case); no subcommand word remains; or the
    subcommand word cannot be read statically (_statically_unknown_word()).
    Only a subcommand on the closed GIT_DATA_SUBCOMMANDS list makes the
    statement data; any other subcommand is undeterminable (task plan step
    4) -- including one that is itself an alias defined by any
    configuration source (`.gitconfig`, `-c`, `--config-env`,
    GIT_CONFIG_*, …): a built-in cannot be shadowed by an alias, so an
    alias can only be reached through a subcommand this list does not
    contain, and that route is already undeterminable by construction.
    Assignments in front of the statement (GIT_CONFIG_COUNT=… and similar)
    therefore need no special-case handling here — unlike gh's own
    condition (_git_alias_risk()), which still reads them.
    """
    i = _git_global_options_end(args)
    n = len(args)
    if i >= n or args[i].startswith("-"):
        return False
    sub = args[i]
    if _statically_unknown_word(sub):
        return False
    return sub in GIT_DATA_SUBCOMMANDS


# Compound-statement keywords that can start a pipeline continuation stage
# (`cmd | if ...; then bash; fi`, `cmd | while read x; do bash; done`,
# `cmd | for x in ...; do bash; done`, `cmd | case $x in ...) bash;; esac`,
# `cmd | select x in ...; do bash; done`). Component 3's own per-statement
# shaping strips one of these via _shape_leading() (RESERVED_SKIP_WORDS)
# exactly as statements()'s own per-segment scan does, which is right for
# THAT scan (it later sees every one of the compound's own inner segments
# as its own, separately-lexed statement) but wrong for pipeline lookahead
# (_pipeline_downstream()): that function only ever looks at ONE lexer
# segment per pipeline stage (the text up to the compound's own first
# `;`/newline), so stripping the keyword and reading the word behind it
# (`if :` -> `:`, a DATA_COMMANDS entry) misses every later branch of the
# SAME compound statement (`then bash; fi`) that a real shell would also
# feed this stage's stdin -- and, through it, the piped-in heredoc body.
# Recognised on the RAW, unshaped token so the stage is judged
# conservatively as "other" rather than by the now-hidden word behind the
# keyword.
COMPOUND_STATEMENT_KEYWORDS = frozenset(
    {"if", "while", "until", "for", "case", "select"}
)


def _is_pipe_sep(sep):
    """Whether SEP -- the raw separator lex_segments() returned for a
    statement -- is a Pipeline separator per the task plan's Terms: `|` or
    `|&`, allowing a fused trailing newline (a pipe directly followed by a
    line break; punctuation_chars fuses the two into one separator token).
    """
    if not sep:
        return False
    return sep.replace("\n", "") in ("|", "|&")


def _has_process_substitution(toks):
    """Whether TOKS -- one statement's own raw (unshaped) tokens -- contains
    a process substitution opener. `>(`/`<(` survive lex_segments() as one
    fused token when adjacent in the source (both characters are
    PUNCTUATION and neither is a SEGMENT_CHARS separator, so lex_segments()'s
    own fused-token re-split keeps them together); the two-token check below
    covers the same construct written with a space before the `(`.
    """
    for idx, t in enumerate(toks):
        if t in PROCESS_SUB_TOKENS:
            return True
        if (
            t in ("<", ">")
            and getattr(t, "is_operator", False)
            and idx + 1 < len(toks)
            and toks[idx + 1] == "("
            and getattr(toks[idx + 1], "is_operator", False)
        ):
            return True
    return False


def _is_assignment_only(words_only):
    """Whether every one of WORDS_ONLY (a statement's own words BEFORE
    _shape_leading()'s command-position skip -- redirects already pulled
    out, but nothing else) is a VAR=value assignment, and there is at
    least one -- the exemption Component 2 gives an enclosing statement
    whose only job is to store a substitution's output (`x="$(cat <<'EOF'
    ... EOF)"`). Deliberately NOT the shaped remainder _shape_leading()
    itself would produce: a statement that is nothing BUT assignments has
    _shape_leading() consume every one of them as leading VAR=value
    tokens, leaving an EMPTY remainder -- `bool([])` is False, so checking
    the remainder can never recognise the exact shape this function's own
    docstring example names as its purpose. Checking the PRE-skip words
    instead means a real command word surviving the skip (`FOO=bar cat`)
    still fails this test on its own account (`cat` itself does not match
    ASSIGNMENT_PREFIX), so the result is identical to checking the
    remainder in every case except the one the remainder can never catch."""
    return bool(words_only) and all(
        ASSIGNMENT_PREFIX.match(t) for t in words_only
    )


# --- Component 1: lexical structure scan -----------------------------------
#
# scan_structure() is the structural reading every caller that needs to find
# comment spans, quoted spans, or substitution spans shares: chunk processing
# (statements() itself), heredoc operator collection (strip_heredocs()) and
# body-substitution extraction (_extract_heredoc_body_substitutions()). Where
# a substitution starts and ends is lex_shell()'s judgment (the unified lexer
# above), so a heredoc's destination, and every other caller, agree by
# construction rather than by two independent re-lexes drawing the same line
# differently.

_SQ_PAREN_TOKEN = re.compile(r"\$\(|[()]")


def _single_quoted_sub_closes(text, start, limit):
    """Closing parenthesis of every `$(` in TEXT[START:LIMIT], found in ONE
    forward pass -- the rest of one single-quote or ANSI-C-quote region, for
    the single-quote substitution candidates of lex_shell() (P8, FR9), LIMIT
    being its closing quote (or the end of TEXT when the quote is never
    closed). This is the candidate rule's own helper: only
    _lex_quote_candidates() calls it.
    Returns {offset of the `$`: offset of its `)`}; a `$(` absent from the
    result stays unmatched. Each character in the range is examined a
    bounded number of times however many `$(` it holds, so the total cost
    is linear in the range.

    Each `$(` gets what a search started at that `$(` alone would find.
    Every `(` and `)` after it up to LIMIT counts alike (no quote, escape
    or nested-`$(` rule), and
    1. the `)` that balances the `$(`'s own `(` is its close; failing that,
    2. the first `)` after the `$(` is its close; with none in the range,
    3. the `$(` is unmatched.
    A `$(` the caller skips over (inside an earlier span) is resolved too and
    simply never asked for.
    """
    closes = {}
    first_close = {}
    # One entry per `(` still waiting for its `)`: the offset of the `$` for
    # a `$(`'s own `(`, -1 for a plain `(`.
    open_stack = []
    # `$(` offsets that have not seen any `)` after them yet; the next `)`
    # is the first one for all of them, and each is settled exactly once.
    waiting = []
    for m in _SQ_PAREN_TOKEN.finditer(text, start, limit):
        tok = m.group()
        if tok == ")":
            k = m.start()
            for d in waiting:
                first_close[d] = k
            waiting.clear()
            if open_stack:
                d = open_stack.pop()
                if d >= 0:
                    closes[d] = k
        elif tok == "(":
            open_stack.append(-1)
        else:
            d = m.start()
            open_stack.append(d)
            waiting.append(d)
    for d, k in first_close.items():
        closes.setdefault(d, k)
    return closes


def scan_structure(text, mode="shell", checkpoints=None, honor_single_quotes=True):
    """Component 1. The structural reading of TEXT (a text and an outer MODE,
    `shell` or `heredoc-body`), taken from lex_shell(): this function keeps
    the span bookkeeping and the choice of which lexer output each search
    policy reads, and classifies no character itself
    (destructive-guard-unified-lexer layer 3). Returns (spans, parent_of,
    unmatched, opaque, containing_span):

    - SPANS: every `$( … )`/`` ` … ` ``/`<( … )`/`>( … )`/`${ … }`/`${| … }`
      span found, at every nesting level -- inside a parameter expansion, an
      arithmetic expansion or a double-quoted string included (FR4). A process
      substitution is a substitution (D5): its span starts at the `<` or `>`,
      and its body is its own chunk. So is the bash 5.3 command form of `${`
      (`${ cmd; }`, `${|cmd; }`; _span_inner() gives its inner text); one
      that is never closed is in UNMATCHED like any other, and
      _unclosed_command_forms() gives the inner text statements() still
      inspects.
    - PARENT_OF: {span: its immediate enclosing span, or None} -- a span
      strictly containing it with nothing tighter in between.
    - UNMATCHED: start offsets of an opener never closed by end of text.
    - OPAQUE: TOP-LEVEL ranges inert for statement-separator counting: a
      quoted span, a comment span, a parameter-expansion or arithmetic
      region, or a top-level substitution span (mode `shell` only --
      `heredoc-body` mode returns `[]` here, since quotes and comments are
      literal at that mode's own top level and no caller needs separator
      counting over heredoc-body text). No caller counts separators from
      these ranges any more: which statement a position belongs to is read
      from lex_segments() itself (_lex_layout()), so there is one separator
      rule, not two.
    - CONTAINING_SPAN: {checkpoint position: the innermost span enclosing
      it, or None} for every position in CHECKPOINTS -- the position-only way
      a heredoc operator is matched to the substitution (if any) that holds
      it, with no marker text ever written into TEXT (Component 3: "no
      marker characters are inserted... a control character in the input has
      no special meaning").

    Postconditions:
    1. Inside a substitution body, shell rules apply in BOTH modes: a `)`
       inside quotes, inside a comment, or ending a case pattern never
       closes the span, and nested substitutions are reported at every
       level.
    2. In `shell` mode, a `#` at the start of a word outside quotes starts
       a comment that runs to the end of the line. Text inside a comment
       or inside single quotes opens no substitution.
    3. In `heredoc-body` mode, quote characters and `#` outside any
       substitution are literal text. A backslash-escaped `$` or backtick
       opens no span, in either mode.
    4. An unterminated span is reported as unterminated (in UNMATCHED); it is
       not among SPANS and extends to the end of the text; it is never
       truncated silently.
    5. Outside quotes, a backslash-escaped `'` or `"` is a literal
       character, never a quote start (C2).

    HONOR_SINGLE_QUOTES defaults to True, which is postcondition 2 exactly
    (real shell semantics: single quotes suppress expansion, so a `$(`/
    backtick inside them opens no span) -- used by every heredoc-facing
    caller (chunk-wide `chunk_scan`, `_statement_info_at()`,
    `_extract_heredoc_body_substitutions()`), since Component 3/4's
    statement/case-state analysis needs the position of a REAL shell
    separator, which a single-quoted `$(`/backtick can never introduce.
    Passing False keeps every other rule identical but also reports the
    lexer's single-quote substitution candidates (P8, FR9: the `$(`/backtick
    ranges the pre-change broad search found inside every single-quote and
    ANSI-C-quote region) -- used ONLY by `statements()`'s own general,
    non-heredoc substitution discovery, which predates this task and must
    keep its own pre-existing, quote-agnostic reach. Its span list does two
    things with a single-quote candidate, and they differ:

    - It MARKS the candidate (`_mark_substitutions()`/
      `_mark_quoted_substitutions()`), always: check_rm() and the other
      per-token checks read `.unresolved` as "this token's value was never
      fully present, regardless of how the substitution sitting in it was
      written" -- a static, conservative reading that intentionally does not
      depend on whether a real shell would actually expand that spot, the
      same way UNRESOLVED_EXPANSION's own raw-text search (check_rm() step 3)
      never did either.
    - It QUEUES the candidate's body on `pending` for re-scanning as a
      command unless _single_quote_skip_spans() names the candidate's span
      (destructive-guard-false-deny FR2). It names a span only in the
      top-level chunk, the original command string, and only when that
      chunk is one static `mcp-bridge run` command whose options determine
      the `--mcp notion` / `--tool notion-create-comment` pair, or one static
      `printf '%s\\n' <word>` command, and the candidate fills the data word
      whole (the `--args-json` value for the mcp-bridge command), in a
      single-quote or ANSI-C-quote region that is not nested in another
      region. The body is then data the program never runs, and is not
      queued. The options determine the pair only in the canonical flag
      sequence (mcp-bridge-exec-tool-rescan FR1; S1 of
      _single_quote_skip_spans()): any other `mcp-bridge run` command, and
      every form outside that sequence (a repeated flag, a quoted flag word
      or value, an `=` form, a single-dash flag, a `--` terminator, a
      positional word), is queued as before. So is a candidate in any other
      chunk or command, or in a quote region nested in another region
      (`"${X:-'$(cmd)'}"`, where bash does expand it). The span list and this
      queueing concern the raw text only: the decoded `--args-json` value of a
      `mcp-bridge run` statement other than the notion pair is inspected
      separately, in the statement loop of statements(), through
      _queue_args_json_chunks() (which asks
      _mcp_bridge_args_json_chunks() for the decision;
      mcp-bridge-args-json-exec-guard FR10), whatever spans the skip names.
    """
    lexmap = lex_shell(text, mode, False)
    regions = lexmap.regions
    # Per region, the index of the nearest CLOSED substitution around it:
    # only a closed substitution is a span, so an unterminated one is no
    # parent (its content is reported as if it sat at the level outside).
    around = [None] * len(regions)
    span_of = {}
    spans = []
    unmatched = []
    for index, region in enumerate(regions):
        parent = region.parent
        if parent is not None:
            parent_region = regions[parent]
            around[index] = (
                parent
                if parent_region.kind in LEX_SUBSTITUTION_KINDS and parent_region.closed
                else around[parent]
            )
        if region.kind in LEX_SUBSTITUTION_KINDS:
            if region.closed:
                span = (region.start, region.end)
                span_of[index] = span
                spans.append(span)
            else:
                unmatched.append(region.start)
    parent_of = {}
    for index, span in span_of.items():
        enclosing = around[index]
        parent_of[span] = span_of[enclosing] if enclosing is not None else None

    if not honor_single_quotes:
        for candidate in lexmap.candidates:
            span = (candidate.start, candidate.end)
            spans.append(span)
            enclosing = candidate.enclosing
            if enclosing is not None and not regions[enclosing].closed:
                enclosing = around[enclosing]
            parent_of[span] = span_of[enclosing] if enclosing is not None else None

    opaque = []
    if mode == "shell":
        opaque = [
            (region.start, region.end)
            for region in regions
            if region.parent is None and region.kind in LEX_OPAQUE_KINDS
        ]

    containing_span = {}
    if checkpoints:
        # The innermost substitution (open or not) strictly around each
        # checkpoint; one sweep over the regions, which are ordered by start.
        subs = [
            (index, region)
            for index, region in enumerate(regions)
            if region.kind in LEX_SUBSTITUTION_KINDS
        ]
        stack = []
        cursor = 0
        for pos in sorted(set(checkpoints)):
            while cursor < len(subs) and subs[cursor][1].start < pos:
                stack.append(subs[cursor])
                cursor += 1
            while stack and stack[-1][1].end <= pos:
                stack.pop()
            containing_span[pos] = span_of.get(stack[-1][0]) if stack else None
    return spans, parent_of, unmatched, opaque, containing_span


def _top_level_spans(spans, parent_of):
    """SPANS with no enclosing parent, sorted left to right -- the ones a
    caller marks/queues at THIS level; a nested one is found again once its
    parent's own body is queued and re-scanned as its own chunk."""
    return sorted(s for s in spans if parent_of.get(s) is None)


def _skip_continuations(text, j):
    """J moved past any run of backslash-newline pairs of TEXT: bash removes
    them before it reads the characters around them (round 2 deferred,
    task0007). The pairs the lexer found an opener past are the ones the
    downstream readers of that opener skip here."""
    while text.startswith("\\\n", j):
        j += 2
    return j


def _command_form_inner_start(text, start):
    """The offset in TEXT where the inner text of the command form `${ ...` /
    `${|...` opened by the `$` at START begins: after the `$`, the `{` and the
    `|` of `${|`, and every backslash-newline pair between and after them."""
    k = _skip_continuations(text, _skip_continuations(text, start + 1) + 1)
    if k < len(text) and text[k] == "|":
        k = _skip_continuations(text, k + 1)
    return k


def _span_inner(text, span):
    """(inner text, its own start offset in TEXT) for SPAN, a (start, end)
    pair from scan_structure(). The inner text is what lies between the
    opener and the closing character: after the backtick, `$(`, `<(` / `>(`,
    `${` or `${|`, before the closing `)`, backtick or `}`. Bash removes
    backslash-newline before it reads, so the characters of a `$` opener may
    have pairs between them, and the inner text of a command form begins
    after the pairs that follow its opener as well (round 2 deferred,
    task0007)."""
    start, end = span
    if text[start] == "`":
        return text[start + 1 : end - 1], start + 1
    if text[start] == "$":
        k = _skip_continuations(text, start + 1)
        if text.startswith("{", k):
            k = _command_form_inner_start(text, start)
            return text[k : max(end - 1, k)], k
        return text[k + 1 : end - 1], k + 1
    if text[start] in "<>":
        # `<(` / `>(` with backslash-newline pairs between the two characters.
        k = _skip_continuations(text, start + 1)
        return text[k + 1 : end - 1], k + 1
    return text[start + 2 : end - 1], start + 2


def _unclosed_command_forms(text, mode="shell"):
    """[(inner text, start offset of the opener in TEXT)] for every OUTERMOST
    command form `${ ...` / `${|...` of TEXT that is never closed (the
    bash 5.3 form is a syntax error then, but its content is still inspected,
    SPEC F7), in ascending offset order. The inner text runs from after the
    opener (`${`, or `${|`) to the end of the form's extent -- the end of the
    text, or of the discarded line the form was opened on. A form inside
    another unclosed form is not listed: its text is inside the outer one's,
    and is found when that inner text is scanned in turn. Reads the lexer's
    map of TEXT (the one scan_structure() reads), so it costs one pass over
    the regions."""
    regions = lex_shell(text, mode, False).regions
    inside = [False] * len(regions)
    out = []
    for index, region in enumerate(regions):
        parent = region.parent
        within = parent is not None and (
            inside[parent]
            or (
                regions[parent].kind == LEX_BRACE_COMMAND_SUBSTITUTION
                and not regions[parent].closed
            )
        )
        inside[index] = within
        if (
            region.kind == LEX_BRACE_COMMAND_SUBSTITUTION
            and not region.closed
            and not within
        ):
            opener_end = _command_form_inner_start(text, region.start)
            out.append((text[opener_end : region.end], region.start))
    return out


def _unclosed_command_form_chars(text, mode="shell"):
    """How many characters of inner text statements() has to scan for the
    unclosed command forms `${ ...` / `${|...` of TEXT: the sum of the lengths
    of their inner texts, the outermost ones it queues from this chunk and the
    ones nested in them, each of which it queues in turn when the text around
    it is scanned as a chunk of its own. The inner text of an unclosed form
    runs to the end of the text, so a nest of d forms holds d nearly whole
    copies of the text. An estimate that leaves out what it cannot count
    cheaply: a form that ends before the end of TEXT (the end of a discarded
    line) and one whose inner text is blank (never queued) are not counted, and
    a here-document body the later scan of a nested text strips is counted as
    the lexer of TEXT reads it. Reads the lexer's map of TEXT, the one
    _unclosed_command_forms() reads, in one pass over its regions."""
    regions = lex_shell(text, mode, False).regions
    end = len(text)
    last = None
    total = 0
    for region in regions:
        if (
            region.kind == LEX_BRACE_COMMAND_SUBSTITUTION
            and not region.closed
            and region.end == end
        ):
            if last is None:
                last = len(text.rstrip())
            inner = _command_form_inner_start(text, region.start)
            if inner < last:
                total += end - inner
    return total


# --- Component 5: substitutions in an unquoted-delimiter heredoc body ------


def _extract_heredoc_body_substitutions(text):
    """Every OUTERMOST `$( … )`/`` ` … ` ``/`${ … }`/`${| … }` in TEXT (an
    unquoted-delimiter heredoc body), found by Component 1's own scanner in
    `heredoc-body` mode rather than a separate ad hoc parse -- so a `)` that
    closes a case pattern or sits inside a quoted string, however deep the
    nesting, never ends the span early. Returns (bodies, needs_whole_body);
    NEEDS_WHOLE_BODY is True when an opener is never closed, so the caller
    falls back to scanning the whole text rather than silently dropping the
    unresolved tail. Each returned body is queued as its own chunk by the
    caller; nested levels are found in turn when THAT chunk is scanned next.
    The caller also queues the content of an unclosed command form
    (_unclosed_command_forms()) separately in that case, since the whole text
    read as shell hides it behind a quote or `#` before it.

    BODIES is a list of (inner text, start offset in TEXT of the whole
    substitution — its `$(` or backtick), in ascending offset order: the
    caller anchors each queued chunk at that offset inside the heredoc body
    (statements() origin positions)."""
    spans, parent_of, unmatched, _opaque, _containing = scan_structure(
        text, mode="heredoc-body"
    )
    if unmatched:
        return [], True
    top_spans = _top_level_spans(spans, parent_of)
    return [(_span_inner(text, span)[0], span[0]) for span in top_spans], False


# --- destructive-guard-heredoc-literal: a heredoc that is a Python program --
#
# The body of a heredoc whose host statement runs a Python interpreter on it
# is a Python program, and a closed ordinary string literal in that program is
# data: a destructive command quoted there is not run by any shell. The
# destination decision gains one outcome for such a heredoc, "python", which
# statements() answers by reading the body with the content of those literals
# masked (_mask_python_literals()). Every condition below is fail-closed: a
# shape that a condition does not positively recognise fails it, and the
# heredoc is then decided exactly as it was before this outcome existed.

# A short-option cluster: one `-` and letters only.
_PYTHON_SHORT_OPTIONS = re.compile(r"-[A-Za-z]+")

# The redirect operators that write to a file.
_OUTPUT_REDIRECT_OPERATORS = frozenset({">", ">>", ">|", "&>", "&>>"})

# The character a masked literal's content is replaced by: not a quote, a
# backslash, `$`, a backtick, `#`, a shell operator character or whitespace,
# and not a letter, so that no sink name can be spelled across it.
_LITERAL_FILLER = "_"

# The prefix letters of an ordinary (non-f, non-t) Python string literal.
_ORDINARY_LITERAL_PREFIX_LETTERS = "rRbBuU"


def _is_python_name(word):
    """Whether WORD -- a command word -- is matched by the Python alternative
    of SINK_WORD_RE (`python`, `python3`, `python3.12`, ...). The vocabulary is
    that pattern's own, so it cannot drift from the sink words."""
    match = SINK_WORD_RE.match(word)
    return bool(match) and match.group(1).startswith("python")


def _python_program_redirects(redirects):
    """Whether REDIRECTS -- split_redirects()'s flat [digit?, operator,
    target, ...] list for a statement -- leave a heredoc as the one thing
    Python reads its program from: exactly one `<<`, on standard input (no
    file-descriptor number, or 0), and every other redirect an output
    redirect to a file (`>`, `>>`, `>|`, `&>`, `&>>`) on a descriptor other
    than 0. A here-string, an input redirect, a duplication, move or close of
    a descriptor (every `<&` and `>&` form) fails it.

    split_redirects() lifts a word of digits in front of an operator whether
    or not the two touch, so a script operand (`python3 0 <<'PY'`) arrives
    looking like a descriptor number; only a word the Named-descriptor-prefix
    test marked (Tok.fd_prefix) is one. Any other digit word fails."""
    heredocs = 0
    i = 0
    n = len(redirects)
    while i < n:
        fd = None
        if re.fullmatch(r"[0-9]+", redirects[i]):
            if not getattr(redirects[i], "fd_prefix", False):
                return False
            fd = 0 if not redirects[i].strip("0") else 1
            i += 1
        if i + 1 >= n or not getattr(redirects[i], "is_operator", False):
            return False
        operator = redirects[i]
        i += 2
        if operator == "<<":
            heredocs += 1
            if heredocs > 1 or (fd is not None and fd != 0):
                return False
        elif operator in _OUTPUT_REDIRECT_OPERATORS:
            if fd == 0:
                return False
        else:
            return False
    return heredocs == 1


def _holds_substitution_residue(word):
    """Whether WORD -- a shaped token -- is built from, or has text next to, a
    command substitution (_strip_unresolved_marks() flags such a token), so
    that what the shell passes on is not the text read."""
    return bool(
        getattr(word, "substitution_only", False) or getattr(word, "unresolved", False)
    )


def _python_program_statement(shaped_words, redirects):
    """Whether the lexed statement with SHAPED_WORDS (its words from its
    wrappers and assignments on) and REDIRECTS takes the Python program it
    runs from its one heredoc and from nothing else (TM-3): the command word
    is read statically, the words after it are only the lone `-` and
    letter-only short-option clusters without `c` or `m`, and the redirects
    pass _python_program_redirects(). A script operand, `-c`, `-m`, a long
    option, an option value written as its own word and a named descriptor
    (`{fd}`) are words that fail it."""
    index, saw_substitution, _last = _skip_to_command_word(shaped_words)
    if saw_substitution or index >= len(shaped_words):
        return False
    command = shaped_words[index]
    if _holds_substitution_residue(command) or not re.fullmatch(
        r"[A-Za-z0-9_.+/-]+", command
    ):
        return False
    for word in shaped_words[index + 1 :]:
        if _holds_substitution_residue(word):
            return False
        if word == "-":
            continue
        if (
            _PYTHON_SHORT_OPTIONS.fullmatch(word)
            and "c" not in word
            and "m" not in word
        ):
            continue
        return False
    return _python_program_redirects(redirects)


def _mask_python_literals(body):
    """BODY -- a heredoc body that is a Python program -- with the content of
    every closed ordinary string literal replaced, or None when the extent of
    a literal cannot be settled (the caller then reads the body as it always
    did). Nothing in BODY is evaluated, compiled, executed or imported, and
    Python's own tokenizer and parser are not used: this is one left-to-right
    pass over the characters.

    The result has BODY's length with every line feed where it was. A
    character outside a literal's content -- the quote characters, the prefix
    letters, comments and all code between literals -- is unchanged; every
    other character of the content is _LITERAL_FILLER.

    Rules:
    - Outside a literal `#` starts a comment that ends at the next line feed;
      a quote in a comment opens nothing.
    - Outside a literal `'` or `"` opens a literal, triple-quoted when the
      next two characters are the same quote. The prefix is the run of
      letters, digits and `_` just before the quote. An empty prefix, or one
      made of r, b and u in any case, is an ordinary literal; any other
      prefix (every f- and t-prefix included) makes the body undecidable: an
      f-string or t-string may nest quotes of its own kind inside a
      replacement field, so its extent is never guessed.
    - A backslash inside a literal, raw or not, consumes the next character
      (a line feed included) when the closing quote is looked for.
    - A single-line literal closes at the next unconsumed quote of its kind;
      an unconsumed line feed first makes the body undecidable. A
      triple-quoted literal closes at the next unconsumed run of its three
      quotes and may span lines.
    - The end of BODY inside a literal makes the body undecidable.
    Whether BODY is valid Python is not checked."""
    # A body that calls a shell-executing or dynamic-execution API hands its
    # string literals to a shell or interpreter: leave it unmasked.
    if re.search(
        r"\b(?:os\s*\.\s*(?:system|popen|exec\w*|spawn\w*)|subprocess"
        r"|exec\w*|eval|compile|__import__|importlib|pty\s*\.\s*spawn"
        r"|commands\s*\.\s*getoutput"
        r"|system|popen|spawn\w*|getattr|__builtins__|builtins|ctypes"
        r"|runpy|multiprocessing|asyncio|posix"
        r"|(?:import|from)\s+(?:os|pty|posix|commands|shlex))\b",
        body,
    ):
        return None
    size = len(body)
    out = list(body)
    i = 0
    run_start = None  # where the identifier run that ends at I began
    while i < size:
        ch = body[i]
        if ch == "#":
            newline = body.find("\n", i)
            if newline == -1:
                break
            i = newline
            run_start = None
            continue
        if ch != "'" and ch != '"':
            if ch.isalnum() or ch == "_":
                if run_start is None:
                    run_start = i
            else:
                run_start = None
            i += 1
            continue
        prefix = "" if run_start is None else body[run_start:i]
        if prefix.strip(_ORDINARY_LITERAL_PREFIX_LETTERS):
            return None
        quote = ch
        closer = quote * 3
        triple = body.startswith(closer, i)
        opening = 3 if triple else 1
        content = i + opening
        j = content
        while True:
            if j >= size:
                return None
            c = body[j]
            if c == "\\":
                j += 2
            elif triple:
                if body.startswith(closer, j):
                    break
                j += 1
            elif c == quote:
                break
            elif c == "\n":
                return None
            else:
                j += 1
        for k in range(content, j):
            if body[k] != "\n":
                out[k] = _LITERAL_FILLER
        i = j + opening
        run_start = None
    return "".join(out)


# --- Component 3: chunk statement analysis, built once per chunk -----------


class _Stmt:
    """One statement's contribution to Component 3's per-chunk table --
    everything Component 4's destination decision (and, for its own
    purposes, _mark_substitutions()'s callers) reads about ONE lex_segments()
    statement, computed once and shared by every heredoc in the chunk."""

    # SKIPPED_DOWNGRADE (C5, destructive-guard-sink-override-gaps): the
    # command word this statement had before the FR4 skipped-word substitution
    # test downgraded it (WORD is None then), or None when that test did not
    # downgrade it. A word the existing FR6 sink test downgraded is not
    # recorded. The restored reading of C5 reads this word in place of WORD
    # wherever the statement stands: as the host, as a downstream pipeline
    # stage (_pipeline_downstream()) or as an enclosing statement
    # (_decide_destination()), so that _heredoc_destinations() can tell whether
    # the downgrades alone made a heredoc's destination undetermined.
    __slots__ = (
        "toks", "lexed", "sep", "shaped_words", "redirects", "word",
        "has_process_sub", "is_assignment_only", "opens_group",
        "closes_group", "is_compound_keyword", "python_program",
        "skipped_downgrade",
    )

    def __init__(self, **kw):
        for key in self.__slots__:
            setattr(self, key, kw.get(key))


def _leading_group_opener_char(toks):
    """Whether TOKS' own command position, after skipping any VAR=value/
    WRAPPERS prefix, lands on an unquoted grouping opener, and which
    bracket/keyword-pair it opens ('{', '(', 'if', 'loop' for the
    for/while/until/select family, or 'case') -- the type Component 3's
    group tracking needs to match against the correct closer -- or None.
    Recognising the compound-statement keyword pairs closes the gap where
    `if ...; then cat <<'EOF' ...\\nEOF\\nfi | bash`,
    `for ...; do cat <<'EOF' ...\\nEOF\\ndone | bash`, and
    `case ... in ...) cat <<'EOF' ...\\nEOF\\n;; esac | bash` (and their
    `while`/`until`/`select` counterparts) piped the closer's own line to a
    shell sink and were not tracked as a group the way `{`/`(` already are."""
    i = 0
    n = len(toks)
    while i < n:
        advance = _skip_assignments_and_wrappers(toks[i:])
        if not advance:
            break
        i += advance
    if i >= n:
        return None
    t = toks[i]
    quoted = getattr(t, "quoted", False)
    if t == "(" and getattr(t, "is_operator", False):
        return "("
    if t == "{" and not quoted:
        return "{"
    if t == "if" and not quoted:
        return "if"
    if t in ("for", "while", "until", "select") and not quoted:
        return "loop"
    if t == "case" and not quoted:
        return "case"
    return None


def _leading_group_closer(toks, case_stack=None):
    """The closer counterpart to _leading_group_opener_char(): which
    bracket/keyword-pair TOKS' own leading position closes ('{' for a bare
    `}`, '(' for a `)` operator, 'if' for `fi`, 'loop' for `done`, 'case'
    for `esac`), or None.

    CASE_STACK (the same per-chunk case-pattern/body stack
    _build_statement_table() carries into _shape_leading(), snapshotted
    BEFORE that call mutates it) decides whether a leading `esac` closes a
    case construct here: it does when the case-tracking state at the start
    of this statement is empty/"body" (ordinary command position) or
    "pattern_first" (the empty-case-body shape `case x in esac`) -- the
    same positions _shape_leading() itself treats `esac` as a closer.
    "await_subject"/"await_in" (the subject/`in` word position) and
    "pattern_rest" (opaque pattern content past its first word) never treat
    `esac` as a closer, mirroring _shape_leading() exactly."""
    i = 0
    n = len(toks)
    while i < n:
        advance = _skip_assignments_and_wrappers(toks[i:])
        if not advance:
            break
        i += advance
    if i >= n:
        return None
    t = toks[i]
    quoted = getattr(t, "quoted", False)
    if t == "}" and not quoted:
        return "{"
    if t == ")" and getattr(t, "is_operator", False):
        return "("
    if t == "fi" and not quoted:
        return "if"
    if t == "done" and not quoted:
        return "loop"
    if t == "esac" and not quoted:
        top = case_stack[-1] if case_stack else None
        if top in ("await_subject", "await_in", "pattern_rest"):
            return None
        if top == "pattern_first":
            followed_by_closer = (
                i + 1 < n
                and toks[i + 1] == ")"
                and getattr(toks[i + 1], "is_operator", False)
            )
            if followed_by_closer:
                return None
        return "case"
    return None


# --- FR6: a sink among the words the command-word resolution skipped ------
#
# A statement's command word is found by passing over VAR=value assignments,
# WRAPPERS with their options and option values, and `git`'s global options
# with theirs. `GIT_EDITOR=bash git commit -e -F - <<'EOF'` therefore reads as
# `git` -- a data command -- while the shell it hands the body to is named in
# a word that was passed over. These helpers collect those words once per
# statement and decide whether any of them names a sink.


def _collect_skipped_words(words, end, skipped):
    """Add to SKIPPED (a _SkippedWords) every assignment / wrapper word that
    _skip_assignments_and_wrappers() passes over in WORDS[:END], walking the
    prefix once left to right. Anything else in the prefix (a grouping
    token, a reserved word, a case pattern) is stepped over without being
    collected: only the three kinds of word FR6 names count as skipped.
    """
    i = 0
    while i < end:
        j = _skip_assignments_and_wrappers(words, i, end, skipped)
        i = j if j > i else i + 1


def _skipped_word_has_sink(word):
    """Whether SHELL_SINK, applied exactly as it is applied to a chunk, finds
    a sink in WORD as written, in the part after its first `=`, or in the
    leading word of that part -- and in each of those with every quote and
    backslash character removed (`core.editor=b'a'sh` is `bash` once the
    shell that git hands it to has resolved the quoting)."""
    forms = [word]
    if "=" in word:
        value = word.split("=", 1)[1]
        forms.append(value)
        leading = value.split(None, 1)
        if leading:
            forms.append(leading[0])
    for form in forms:
        if SHELL_SINK.search(form) or SHELL_SINK.search(_strip_quote_chars(form)):
            return True
    return False


def _holds_command_substitution(word):
    """C2 (destructive-guard-sink-override-gaps): whether the token WORD --
    read after _strip_unresolved_marks() -- holds a command substitution
    (`$(...)`, backticks): it carries `.substitution_only` or `.unresolved`,
    or still holds a substitution marker character. A word whose only dynamic
    part is a variable expansion (`$VAR`) holds none. Reads the token only.
    The one definition behind the editor-setting value test and the
    skipped-word substitution test."""
    return bool(
        getattr(word, "substitution_only", False)
        or getattr(word, "unresolved", False)
        or UNRESOLVED_MARK in word
        or QUOTED_MARK in word
    )


def _skipped_word_findings(words_only, lead, shaped_words, word, args):
    """(SINK, SUBSTITUTION) for the words skipped before this statement's
    command WORD. WORDS_ONLY[:LEAD] is what statement shaping passed over;
    SHAPED_WORDS may still start with assignments/wrappers (and command
    substitutions) that head() skips; and for `git`, ARGS' leading global
    options and their values count as skipped too.

    SINK (FR6): an `env` -S/--split-string option in any spelling, or a sink
    in any collected skipped word -- an assignment, a wrapper word with its
    options and option values, a git global option and its value.

    SUBSTITUTION (destructive-guard-sink-override-gaps FR4): a skipped word
    that holds a command substitution (C2), whose output no static reading
    can name. Besides the collected words it reads every word statement
    shaping passed over (WORDS_ONLY[:LEAD]) and every word head() passes over
    before the command word (SHAPED_WORDS up to _skip_to_command_word()'s
    stop index): a `.substitution_only` word in front of the command word
    (`$(printf 'bash -s') cat`) is passed over there, and the collection
    above steps over it without keeping it."""
    skipped = _SkippedWords()
    _collect_skipped_words(words_only, lead, skipped)
    skip_index, _, _ = _skip_to_command_word(shaped_words)
    _collect_skipped_words(shaped_words, skip_index, skipped)
    if word == "git":
        skipped.words.extend(args[: _git_global_options_end(args)])
    sink = skipped.env_split or any(_skipped_word_has_sink(w) for w in skipped.words)
    substitution = (
        any(_holds_command_substitution(w) for w in skipped.words)
        or any(_holds_command_substitution(w) for w in words_only[:lead])
        or any(_holds_command_substitution(w) for w in shaped_words[:skip_index])
    )
    return sink, substitution


def _skipped_words_make_undetermined(
    words_only, lead, shaped_words, word, args, substitution=False
):
    """FR6: whether the words skipped before this statement's command WORD
    make its destination undetermined -- an `env` -S/--split-string option
    in any spelling, or a sink in any skipped word
    (_skipped_word_findings()).

    SUBSTITUTION (destructive-guard-sink-override-gaps FR4) adds a third
    reason: a skipped word that holds a command substitution (C2), whose
    output no static reading can name. Only the statement table's downgrade
    of a non-sink command word asks for it (it reads the two findings
    itself, to tell the two reasons apart); the Python-program decision
    leaves it off."""
    sink, held = _skipped_word_findings(words_only, lead, shaped_words, word, args)
    return sink or (substitution and held)


def _statements_in_tail(marked, starts, count):
    """For each of the COUNT statements of MARKED's lexing, whether it begins
    at or after the chunk's tail start (round 2 deferred, task0001, FR2): the
    lexer's tail start for the chunk's text (_MarkedText.TAIL_START, an offset
    of the marked text) against STARTS, where each statement begins in that
    same marked text (_lex_layout()'s layout; None when there is none). A
    statement in the tail opens no case construct with `case`
    (_shape_leading()'s TAIL), the way the lexer opens none after a tail
    source. Without a layout nothing says where a statement begins, so every
    statement is taken to lie in a tail the chunk has -- the reading that
    keeps more of it inspected."""
    tail = marked.tail_start
    if tail is None:
        return [False] * count
    if starts is None:
        return [True] * count
    return [start >= tail for start in starts]


def _build_statement_table(chunk, marked_chunk):
    """Component 3. ONE lexing pass of MARKED_CHUNK (CHUNK with every
    top-level substitution already blanked by _mark_substitutions()),
    yielding the same per-statement shaping statements() itself computes
    (case state carried statement-by-statement via _shape_leading(), the
    same fused-closer/redirect/wrapper handling, and -- SC1's git/gh
    condition -- _git_is_data() for a `git` command word, _git_alias_risk()
    for a `gh` one, task0003) -- built once per chunk and read by every
    heredoc's destination decision instead of each heredoc re-lexing the
    chunk on its own.

    Returns (TABLE, STARTS, OPERATORS): STARTS is _lex_layout()'s statement
    start offsets for the same lexing pass and OPERATORS its record of the
    heredoc operator starts each statement holds (both None when they are
    unavailable), in MARKED_CHUNK's own coordinates."""
    segments, starts, operators = _lex_layout(marked_chunk, True)
    in_tail = _statements_in_tail(marked_chunk, starts, len(segments))
    case_stack = []
    table = []
    for index, (toks, lexed, sep) in enumerate(segments):
        stripped = _strip_unresolved_marks(toks)
        if lexed:
            fused = _split_fused_closer_redirects(stripped)
            words_only, redirects = split_redirects(fused, lexed)
            # Snapshotted BEFORE _shape_leading() mutates case_stack, so a
            # leading `esac` on THIS statement is judged against the
            # case-tracking state this statement actually started in (see
            # _leading_group_closer()'s own docstring).
            case_stack_before = list(case_stack)
            lead = _shape_leading(words_only, case_stack, in_tail[index])
            shaped_words = _shaped_remainder(words_only, lead)
            ends_case_item = bool(
                sep and any(term in sep for term in (";;", ";&", ";|"))
            )
            if ends_case_item and case_stack and case_stack[-1] == "body":
                case_stack[-1] = "pattern_first"
            _drop_open_case_pattern(case_stack, sep)
            word, args = head(shaped_words)
            if word == "git":
                if not _git_is_data(args):
                    word = None
            elif _git_alias_risk(word, shaped_words, words_only[:lead]):
                word = None
            # FR6: a sink among the skipped words (or an `env` split-string)
            # makes a would-be data word undetermined, and so does a command
            # substitution among them, one passed over in front of the command
            # word included (destructive-guard-sink-override-gaps FR4: its
            # output may name a shell). A word that is itself a sink stays a
            # sink -- only a non-sink command word is downgraded here.
            #
            # C5: a downgrade that only the substitution test made keeps the
            # word it replaced in SKIPPED_DOWNGRADE, so that the destination
            # decision can mark the heredoc bodies it made undetermined --
            # whether the statement is their host, a downstream stage or an
            # enclosing statement -- and statements() can re-scan them like
            # data bodies. A downgrade the sink test made carries no mark:
            # its sink word stands in the statement's own chunk, which the
            # per-chunk fallback matches.
            skipped_downgrade = None
            if word is not None and not SINK_WORD_RE.match(word):
                skipped_sink, skipped_substitution = _skipped_word_findings(
                    words_only, lead, shaped_words, word, args
                )
                if skipped_sink:
                    word = None
                elif skipped_substitution:
                    skipped_downgrade = word
                    word = None
            raw_index = _skip_assignments_and_wrappers(stripped)
            is_compound_keyword = (
                raw_index < len(stripped)
                and stripped[raw_index] in COMPOUND_STATEMENT_KEYWORDS
            )
            has_process_sub = _has_process_substitution(stripped)
            # destructive-guard-heredoc-literal: whether this statement runs
            # a Python interpreter on its one heredoc as the program (TM-2,
            # TM-3). The skipped-word rule above is applied here to the
            # Python word too, which it passes over as a sink.
            python_program = (
                word is not None
                and _is_python_name(word)
                and not has_process_sub
                and not _skipped_words_make_undetermined(
                    words_only, lead, shaped_words, word, args
                )
                and _python_program_statement(shaped_words, redirects)
            )
            table.append(_Stmt(
                toks=stripped, lexed=True, sep=sep, shaped_words=shaped_words,
                redirects=redirects, word=word,
                has_process_sub=has_process_sub,
                is_assignment_only=_is_assignment_only(words_only),
                opens_group=_leading_group_opener_char(stripped),
                closes_group=_leading_group_closer(stripped, case_stack_before),
                is_compound_keyword=is_compound_keyword,
                python_program=python_program,
                skipped_downgrade=skipped_downgrade,
            ))
        else:
            fallback_words, redirects = split_redirects(stripped, lexed)
            shaped_words = _shape_fallback(fallback_words)
            table.append(_Stmt(
                toks=stripped, lexed=False, sep=sep, shaped_words=shaped_words,
                redirects=redirects, word=None, has_process_sub=False,
                is_assignment_only=False, opens_group=None, closes_group=None,
                is_compound_keyword=False, python_program=False,
            ))
    return table, starts, operators


def _track_groups(table):
    """One forward pass over TABLE building GROUP_CLOSER_OF ({statement
    index that OPENS a group: the statement index that CLOSES it}),
    OPEN_GROUPS_AT (per statement index, a reference to the persistent
    linked-stack node -- (bracket, open index, parent node), or None when
    nothing is open -- describing every group open AT that statement,
    including one it opens itself and any opened by an earlier statement
    or on an earlier line -- Component 3's own definition), and MISMATCHED
    (True when a closer was seen that does not match the top of the group
    stack -- including a closer seen with an empty stack). A vocabulary gap
    in _leading_group_opener_char() (a compound-statement keyword this pass
    does not yet recognise as an opener, e.g. one only reachable after
    `then`/`do`/`else`/`elif`/`!`) produces exactly this shape: its paired
    closer arrives with no matching opener on the stack. Rather than
    silently ignoring that closer -- which would leave the heredocs it was
    meant to re-enclose looking like top-level, undetermined-free
    statements -- MISMATCHED tells the caller this table's own group
    tracking is unreliable, so it can fall back to treating every heredoc
    resolved against this table as undetermined instead of guessing.

    The stack is a persistent singly-linked list rather than a Python list
    copied per statement: pushing/popping only ever rebinds the current
    top node, so OPEN_GROUPS_AT holds one O(1) reference per statement
    instead of an O(open groups) copy, keeping this pass and its memory
    linear in the number of statements even when groups never close
    (NFR3)."""
    group_top = None
    group_closer_of = {}
    open_groups_at = []
    mismatched = False
    for idx, stmt in enumerate(table):
        if stmt.lexed:
            closer = stmt.closes_group
            if closer is not None:
                if group_top is not None and group_top[0] == closer:
                    _bracket, open_idx, parent = group_top
                    group_closer_of[open_idx] = idx
                    group_top = parent
                else:
                    mismatched = True
            opener = stmt.opens_group
            if opener is not None:
                group_top = (opener, idx, group_top)
        open_groups_at.append(group_top)
    return group_closer_of, open_groups_at, mismatched


_PIPELINE_MEMO_KEY = "_pipeline_memo"


def _pipeline_downstream(table, index, memo):
    """(has_sink, has_other, has_restored_other) for the run of statements
    later than TABLE[INDEX], joined to it by an unbroken run of Pipeline separators --
    same semantics the first pass's _pipeline_has_sink() had, but reading
    each lookahead statement's WORD/flags from the shared, case-aware
    TABLE instead of re-lexing it with a fresh case_stack, and memoized so
    a group closer or enclosing level queried by more than one heredoc in
    the same chunk costs one lookup, not one re-walk (NFR3).

    A statement holding no tokens at all (Component 3: "Segments that hold
    only whitespace or newlines are skipped. They never end the downstream
    search.") is skipped over, regardless of its OWN separator -- a bare
    trailing space/tab after a pipe (`cmd | \n...`, `cmd |\t\n...`) lexes as
    an empty statement whose own SEP is a plain `\n`, not `|`, since nothing
    else shares its line; without this skip, that empty statement's
    non-pipe SEP would end the walk right there, one stage short of the
    statement the pipe actually feeds.

    HAS_RESTORED_OTHER (C5) is HAS_OTHER in the restored reading: the same
    conditions, applied to the word a stage had before the FR4 skipped-word
    substitution test downgraded it (_Stmt.skipped_downgrade). Without a
    downgraded stage in the run the two are equal. A downgraded word is never
    a sink, so HAS_SINK is the same in both readings."""
    if index in memo:
        return memo[index]
    n = len(table)
    if index >= n or not _is_pipe_sep(table[index].sep):
        memo[index] = (False, False, False)
        return memo[index]
    has_other = False
    has_restored_other = False
    i = index + 1
    while True:
        while i < n and table[i].lexed and not table[i].toks:
            i += 1
        if i >= n:
            result = (False, has_other, has_restored_other)
            break
        stmt = table[i]
        if not stmt.lexed:
            result = (True, has_other, has_restored_other)
            break
        if stmt.is_compound_keyword:
            has_other = True
            has_restored_other = True
        else:
            word = stmt.word
            if word is not None and SINK_WORD_RE.match(word):
                result = (True, has_other, has_restored_other)
                break
            restored_word = (
                word if stmt.skipped_downgrade is None else stmt.skipped_downgrade
            )
            unsafe_shape = stmt.has_process_sub or stmt.opens_group is not None
            if word is None or word not in DATA_COMMANDS or unsafe_shape:
                has_other = True
            if (
                restored_word is None
                or restored_word not in DATA_COMMANDS
                or unsafe_shape
            ):
                has_restored_other = True
        if not _is_pipe_sep(stmt.sep):
            result = (False, has_other, has_restored_other)
            break
        i += 1
    memo[index] = result
    return result


def _group_chain_pipeline(table, node, group_closer_of, memo):
    """(has_sink, has_other, has_restored_other), as
    _pipeline_downstream() defines them, aggregated over NODE's own group's downstream
    pipeline OR'd with its parent node's own aggregate, memoized per node
    (keyed by identity, since nodes are shared linked-stack cells) so a
    node reachable from more than one heredoc's OPEN_GROUPS_AT costs one
    lookup instead of one re-walk of the whole enclosing chain (NFR3)."""
    pending = []
    cur = node
    while cur is not None and ("group", id(cur)) not in memo:
        pending.append(cur)
        cur = cur[2]
    sink, other, restored_other = (
        memo[("group", id(cur))] if cur is not None else (False, False, False)
    )
    for nd in reversed(pending):
        close_idx = group_closer_of.get(nd[1])
        if close_idx is None:
            s2, o2, r2 = False, True, True
        else:
            s2, o2, r2 = _pipeline_downstream(table, close_idx, memo)
        sink = sink or s2
        other = other or o2
        restored_other = restored_other or r2
        memo[("group", id(nd))] = (sink, other, restored_other)
    return sink, other, restored_other


def _statement_pipeline_info(table, idx, group_closer_of, open_groups_at, memo):
    """Component 4 levels 2-3 combined for TABLE[IDX]: its own downstream
    pipeline, OR the downstream pipeline after the closer of any compound
    group open at it. A group whose closer cannot be found anywhere in the
    chunk makes this undeterminable (Component 4 rule 2), not silently
    'no sink here'. Returns the three findings of _pipeline_downstream(),
    the third one being C5's restored reading of the second."""
    sink, other, restored_other = _pipeline_downstream(table, idx, memo)
    node = open_groups_at[idx]
    if node is not None:
        s2, o2, r2 = _group_chain_pipeline(table, node, group_closer_of, memo)
        sink = sink or s2
        other = other or o2
        restored_other = restored_other or r2
    return sink, other, restored_other


def _substitution_argument_of_word(stmt):
    """Whether the substitution in STMT sits in an argument word of its
    command (no redirect target, no assignment value or wrapper word holds
    one), and every SHELL_SINK match among STMT's tokens -- as written and
    with quote characters removed -- lies in its command word, which has one.
    Anything not positively established is False."""
    try:
        words = stmt.shaped_words
        if not stmt.lexed or stmt.word is None or not words:
            return False
        index, _saw, _last = _skip_to_command_word(words)
        if index >= len(words):
            return False
        command = words[index]
        if _holds_substitution_residue(command):
            return False
        if not any(_holds_substitution_residue(w) for w in words[index + 1 :]):
            return False
        if any(_holds_substitution_residue(w) for w in words[:index]):
            return False
        if any(_holds_substitution_residue(t) for t in stmt.redirects):
            return False
        if not (
            SHELL_SINK.search(command)
            or SHELL_SINK.search(_strip_quote_chars(command))
        ):
            return False
        rest = list(stmt.toks)
        for pos, tok in enumerate(rest):
            if tok == command:
                del rest[pos]
                break
        else:
            return False
        return not any(
            SHELL_SINK.search(t) or SHELL_SINK.search(_strip_quote_chars(t))
            for t in rest
        )
    except Exception:
        return False


def _stmt_destination_info(table, idx, group_closer_of, open_groups_at, memo):
    """The _StmtInfo Component 4 reads for TABLE[IDX] as either a host or
    an enclosing statement."""
    stmt = table[idx]
    if not stmt.lexed:
        return _StmtInfo(parse_failed=True)
    pipeline_sink, pipeline_undetermined, restored_undetermined = (
        _statement_pipeline_info(
            table, idx, group_closer_of, open_groups_at, memo
        )
    )
    return _StmtInfo(
        word=stmt.word,
        substitution_argument_of_word=_substitution_argument_of_word(stmt),
        pipeline_sink=pipeline_sink,
        pipeline_undetermined=pipeline_undetermined,
        has_process_sub=stmt.has_process_sub,
        is_assignment_only=stmt.is_assignment_only,
        python_program=stmt.python_program,
        plain_assignment=_is_plain_assignment(stmt),
        downstream_safe=(
            open_groups_at[idx] is None and _downstream_stages_safe(table, idx)
        ),
        skipped_downgrade=stmt.skipped_downgrade,
        restored_pipeline_undetermined=restored_undetermined,
    )


_PLAIN_ASSIGNMENT_WORD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\+?=")
_SAFE_DOWNSTREAM_WORDS = frozenset({"grep", "head", "tail", "wc", "cat", "tee"})


def _token_is_literal(tok):
    """Whether TOK holds no expansion or substitution of any kind."""
    return not (
        "$" in tok or "`" in tok or _holds_substitution_residue(tok)
    )


def _is_plain_assignment(stmt):
    """Whether STMT consists only of plain scalar assignments (NAME=value,
    NAME+=value) -- no subscript, no declaration command, no arithmetic."""
    if not stmt.lexed or not stmt.is_assignment_only or stmt.redirects:
        return False
    if not stmt.toks:
        return False
    for tok in stmt.toks:
        if "((" in tok or "[" in tok.split("=", 1)[0]:
            return False
    for tok in stmt.toks:
        if not _PLAIN_ASSIGNMENT_WORD_RE.match(tok):
            return False
        name = tok.split("=", 1)[0].rstrip("+")
        # Only names holding at least one lowercase letter: all-uppercase /
        # digit / underscore names may be special or integer-attribute
        # variables whose value the shell re-evaluates.
        if not any("a" <= c <= "z" for c in name):
            return False
    return True


def _downstream_stages_safe(table, idx):
    """Whether every pipeline stage after TABLE[IDX] is a grep/head/tail/wc/
    cat/tee command whose tokens hold no expansion or substitution. Anything
    else is not positively safe."""
    n = len(table)
    i = idx
    while i < n and _is_pipe_sep(table[i].sep):
        j = i + 1
        while j < n and table[j].lexed and not table[j].toks:
            j += 1
        if j >= n:
            return True
        stmt = table[j]
        if (
            not stmt.lexed
            or stmt.word not in _SAFE_DOWNSTREAM_WORDS
            or stmt.has_process_sub
            or stmt.opens_group is not None
            or stmt.is_compound_keyword
            or not all(_token_is_literal(t) for t in stmt.toks)
        ):
            return False
        i = j
    return True


# --- Component 4: destination decision --------------------------------------


def _decide_destination(chain, restored=False):
    """The task plan's Component 4 decision, given CHAIN[0] (the host
    statement, its own pipeline/group levels already folded in) and
    CHAIN[1:] (its enclosing statements, innermost first, each with its
    own pipeline/group levels folded in the same way): 'sink',
    'undetermined', or 'data'.

    A sink at ANY level wins outright, even when another level in the same
    chain is unlexable or undeterminable (checked first, in its own pass,
    before any parse-failure/undetermined check runs).

    RESTORED (C5) reads, at the host and at every enclosing statement, the
    command word as it was before the FR4 skipped-word substitution test
    downgraded it (_StmtInfo.skipped_downgrade), and the downstream pipeline
    with the downgraded words of its stages restored
    (_StmtInfo.restored_pipeline_undetermined), to ask whether the downgrades
    alone made the destination undetermined. Everything else is read as
    without it. Only _heredoc_destinations() asks."""
    for level in chain:
        if level.parse_failed:
            continue
        if level.word is not None and SINK_WORD_RE.match(level.word):
            return "sink"
        if level.pipeline_sink:
            return "sink"

    for level in chain:
        pipeline_undetermined = (
            level.restored_pipeline_undetermined
            if restored
            else level.pipeline_undetermined
        )
        if level.parse_failed or pipeline_undetermined or level.has_process_sub:
            return "undetermined"

    for depth, level in enumerate(chain):
        # An enclosing statement that only assigns is passed over; the host
        # is judged whatever it holds.
        if depth and level.is_assignment_only:
            continue
        word = level.word
        if restored and level.skipped_downgrade is not None:
            word = level.skipped_downgrade
        if word is None or word not in DATA_COMMANDS:
            return "undetermined"

    return "data"


def _is_python_program_chain(chain):
    """Whether a heredoc that _decide_destination() judged 'sink' from CHAIN
    (the same chain: the host statement first, its enclosing statements after
    it, each with its own pipeline/group levels folded in) is the program a
    Python interpreter runs and goes nowhere else (destructive-guard-heredoc-
    literal, FR2, TM-1):
    - the host statement runs a Python interpreter on its one heredoc
      (_Stmt.python_program), is lexed and holds no process substitution;
    - its downstream pipeline, the downstream of any group open at it
      included, has no sink stage and no undetermined stage;
    - every enclosing statement is lexed, has no sink command word, has no
      sink or undetermined stage downstream, holds no process substitution,
      and either only assigns or is headed by a DATA_COMMANDS word.
    A shape none of these positively recognises is not a Python program, and
    the heredoc stays 'sink'."""
    host = chain[0]
    if (
        host.parse_failed
        or not host.python_program
        or host.has_process_sub
        or host.pipeline_sink
        or host.pipeline_undetermined
        or not host.downstream_safe
    ):
        return False
    for level in chain[1:]:
        if not level.plain_assignment or not level.downstream_safe:
            return False
        if (
            level.parse_failed
            or level.has_process_sub
            or level.pipeline_sink
            or level.pipeline_undetermined
            or (level.word is not None and SINK_WORD_RE.match(level.word))
        ):
            return False
        if level.is_assignment_only:
            continue
        if level.word is None or level.word not in DATA_COMMANDS:
            return False
        # printf -v and read evaluate an argument as a variable name / array
        # subscript, re-running any $( ) in it: never a plain data host here.
        if level.word in ("printf", "read"):
            return False
    return True


def _statement_holds_operator(operators, idx, marked_pos):
    """Whether the lex_segments() statement IDX holds the heredoc operator
    whose `<<` starts at MARKED_POS (FR2), MARKED_POS being the operator's
    position in the text the lexer saw. It does only when OPERATORS -- the
    record _lex_layout() builds in the same lexing pass -- lists that
    position for the statement: a `<<` the lexer read from bare, unquoted
    operator syntax. Anything else is False, which the caller reads as an
    undetermined destination (never data): no recorded start matches, the
    statement has no record, or the position is not one the record can
    hold. One lookup per heredoc against one statement's record (NFR3)."""
    held = operators.get(idx)
    return held is not None and marked_pos in held


def _statement_info_at(text, pos, memo_key, tables_cache, operator=False):
    """The Component 3 table (built once per TEXT, cached in TABLES_CACHE
    keyed by MEMO_KEY) plus the statement index at POS in TEXT, plus that
    table's own group-tracking and pipeline memo -- shared by every level
    of every heredoc's chain that resolves against this same TEXT.

    The statement at POS is the one lex_segments() yields for that position
    (FR1): the table is built from that very lexing pass, and the offsets of
    its statements come from the same pass (_lex_layout()), so a separator
    is a separator here exactly where it is one to lex_segments().

    OPERATOR says POS is the start of a heredoc's own `<<` operator, which
    the statement selected for it has to hold as bare operator syntax (FR2,
    _statement_holds_operator()). When it does not, or when the text does
    not lex so no statement offsets exist, None comes back, which the
    callers read as an undetermined destination -- never data."""
    cached = tables_cache.get(memo_key)
    if cached is None:
        spans, parent_of, unmatched, _opaque, _containing = scan_structure(
            text, mode="shell"
        )
        top_spans = _top_level_spans(spans, parent_of)
        marked = _mark_substitutions(text, top_spans, 0)
        table, starts, operators = _build_statement_table(text, marked)
        group_closer_of, open_groups_at, mismatched = _track_groups(table)
        cached = (
            table, group_closer_of, open_groups_at, {}, unmatched, starts,
            operators, marked.posmap, mismatched,
        )
        tables_cache[memo_key] = cached
    (
        table, group_closer_of, open_groups_at, pipe_memo, unmatched, starts,
        operators, posmap, mismatched,
    ) = cached
    if any(p < pos for p in unmatched):
        return None
    if starts is None:
        return None
    # POS in the text the lexer actually saw (substitutions replaced by their
    # markers), through the position map -- a position inside a marked
    # substitution lands on its marker -- then a bisect over the statement
    # starts: O(log n) per query against one O(n) pass shared by every
    # heredoc in TEXT (NFR3).
    marked_pos = posmap.to_new(pos)[1]
    idx = bisect.bisect_right(starts, marked_pos) - 1
    if idx >= len(table):
        return None
    if operator and not _statement_holds_operator(operators, idx, marked_pos):
        return None
    if mismatched:
        # This table's own group tracking saw a closer that did not match
        # its stack (see _track_groups()'s own docstring) -- undetermined
        # here rather than a possibly-wrong sink/data guess; a sink found
        # at another level of the same chain still wins (_decide_destination()).
        return _StmtInfo(parse_failed=True)
    return _stmt_destination_info(table, idx, group_closer_of, open_groups_at, pipe_memo)


def _walk_enclosing_chain(chunk, cur_span, parent_of, tables_cache):
    """The chain of enclosing statements around CUR_SPAN -- a (start, end)
    span for the substitution directly holding a heredoc's host statement
    -- innermost first, up to the outermost. Each level is resolved
    against whichever text actually holds it (CHUNK itself for the
    outermost level, or the immediate parent substitution's own inner text
    otherwise), using PARENT_OF (built once per chunk) for O(1) lookups
    rather than re-scanning the whole chunk per heredoc (NFR3)."""
    chain = []
    cur = cur_span
    for _ in range(10):
        parent = parent_of.get(cur)
        if parent is None:
            info = _statement_info_at(chunk, cur[0], "chunk", tables_cache)
            chain.append(info if info is not None else _StmtInfo(parse_failed=True))
            break
        inner_text, inner_base = _span_inner(chunk, parent)
        local_pos = cur[0] - inner_base
        info = _statement_info_at(inner_text, local_pos, parent, tables_cache)
        chain.append(info if info is not None else _StmtInfo(parse_failed=True))
        cur = parent
    else:
        chain.append(_StmtInfo(parse_failed=True))
    return chain


def _is_quoted_data_heredoc_in_substitution(chunk, record, containing, parent_of, chain):
    """Whether the heredoc RECORD, whose destination _decide_destination()
    judged 'undetermined' from CHAIN, is the shape destructive-guard-quoted-
    heredoc-in-substitution FR1 names -- a quoted-delimiter heredoc fed to a
    data command inside a command substitution, where only the words of the
    statements around that substitution are outside DATA_COMMANDS. All of
    these hold:
    (a) CONTAINING (the substitution directly holding the heredoc's host
        statement) and every substitution around it open with `$(`;
    (b) the delimiter is written with single or double quotes;
    (c) the host statement's command word is in DATA_COMMANDS;
    (d) no statement in CHAIN has a sink command word (SINK_WORD_RE), a sink
        or undetermined stage downstream, a process substitution or a lexing
        failure, and every enclosing statement has a command word of its own
        or only assigns.
    A condition the parsed structure cannot establish does not hold. CHUNK is
    the text RECORD's offsets and the spans of PARENT_OF refer to."""
    # (a)
    if containing is None:
        return False
    span = containing
    while span is not None:
        if not chunk.startswith("$(", span[0]):
            return False
        span = parent_of.get(span)
    # (b)
    delimiter = chunk[record.op_start : record.op_end]
    if not record.quoted or ("'" not in delimiter and '"' not in delimiter):
        return False
    # (c)
    host = chain[0]
    if host.word is None or host.word not in DATA_COMMANDS:
        return False
    # (c2) The substitution holds one simple host statement and nothing else:
    # the command word is written as a bare DATA_COMMANDS name (no path), no
    # redirect, pipe or separator precedes the heredoc, and the heredoc's
    # terminator line is the last line of the substitution. A shape not
    # positively established falls back to rescanning the body.
    try:
        head_text = chunk[containing[0] + 2 : record.op_start]
        written = head_text.split(None, 1)
        if not written or written[0] not in DATA_COMMANDS:
            return False
        if re.search(r"[;&|<>\n`()$\\]", head_text):
            return False
        # CHUNK is the heredoc-stripped text: the body and terminator line are
        # already gone, so nothing but whitespace may remain between the
        # operator's end and the substitution's closing `)`.
        if chunk[record.op_end : containing[1] - 1].strip():
            return False
    except Exception:
        return False
    # (d)
    for level in chain:
        if (
            level.parse_failed
            or level.has_process_sub
            or level.pipeline_sink
            or level.pipeline_undetermined
            or (level.word is not None and SINK_WORD_RE.match(level.word))
        ):
            return False
    # The substitution must be an argument of the enclosing statement's
    # command word, and any script extension must be in that word itself; an
    # assignment-only statement stores the output and is unchanged.
    # Only the single-level shape is accepted: CONTAINING is itself a
    # top-level substitution of CHUNK, its one enclosing statement has a
    # command word, and CONTAINING sits in an argument word of that statement
    # (not in a leading assignment, a redirect target or the command word).
    # Anything not positively established falls back to rescanning the body.
    try:
        if len(chain) != 2 or parent_of.get(containing) is not None:
            return False
        outer = chain[1]
        if (
            outer.is_assignment_only
            or outer.word is None
            or not outer.substitution_argument_of_word
        ):
            return False
        word_start = containing[0]
        word_end = containing[1]
        if word_start > 0 and chunk[word_start - 1] == '"':
            word_start -= 1
            if word_end < len(chunk) and chunk[word_end] == '"':
                word_end += 1
            else:
                return False
        if word_start > 0 and not chunk[word_start - 1].isspace():
            return False
        if word_end < len(chunk) and not chunk[word_end].isspace():
            return False
        prefix = chunk[:word_start]
        if re.search(r"""[$`'"()<>\\]""", prefix.rsplit("\n", 1)[-1]):
            return False
        segment = re.split(r"[;&|\n]", prefix)[-1]
        tokens = segment.split()
        if len(tokens) < 2:
            return False
        if _PLAIN_ASSIGNMENT_WORD_RE.match(tokens[0]):
            return False
        return True
    except Exception:
        return False


def _heredoc_destinations(
    chunk, records, chunk_scan, quoted_data_in_substitution=None,
    skipped_downgraded=None,
):
    """{index into RECORDS: 'sink'/'python'/'data'/'undetermined'} for every
    heredoc strip_heredocs() found in CHUNK ('python' is a 'sink' whose body
    is the program a Python interpreter runs and goes nowhere else,
    _is_python_program_chain()) -- the single entry point statements()
    calls, once per popped chunk, before that chunk's own substitution
    bodies are queued. CHUNK_SCAN is CHUNK's own Component 1 scan result
    (scan_structure(chunk, mode="shell", checkpoints=[r.op_start for r in
    RECORDS])), computed once by the caller and shared with this chunk's
    substitution marking -- never a separate re-lex of CHUNK.

    QUOTED_DATA_IN_SUBSTITUTION, when given, is a set that receives the index
    of every heredoc judged 'undetermined' that is the shape of
    _is_quoted_data_heredoc_in_substitution().

    SKIPPED_DOWNGRADED (C5, destructive-guard-sink-override-gaps), when given,
    is a set that receives the index of every heredoc judged 'undetermined'
    that only the FR4 skipped-word substitution test made so: the destination
    would be 'data' with every word that test downgraded restored, in the host
    statement, in the downstream pipeline stages and in the enclosing
    statements (_decide_destination()'s RESTORED). A heredoc that stays
    undetermined for another reason (the existing FR6 sink test, a parse
    failure, an unmatched opener, a process substitution, a stage or an
    enclosing statement outside DATA_COMMANDS, a group without a closer) is
    not in it. The recorded destination is the unrestored one."""
    if not records:
        return {}

    spans, parent_of, unmatched, opaque, containing_span = chunk_scan
    tables_cache = {}

    destinations = {}
    for index, record in enumerate(records):
        if any(pos < record.op_start for pos in unmatched):
            destinations[index] = "undetermined"
            continue
        containing = containing_span.get(record.op_start)
        if containing is None:
            info = _statement_info_at(
                chunk, record.op_start, "chunk", tables_cache, operator=True
            )
            chain = [info if info is not None else _StmtInfo(parse_failed=True)]
        else:
            inner_text, inner_base = _span_inner(chunk, containing)
            local_start = record.op_start - inner_base
            host = _statement_info_at(
                inner_text, local_start, containing, tables_cache, operator=True
            )
            chain = [host if host is not None else _StmtInfo(parse_failed=True)]
            chain.extend(
                _walk_enclosing_chain(chunk, containing, parent_of, tables_cache)
            )
        destination = _decide_destination(chain)
        if destination == "sink" and _is_python_program_chain(chain):
            destination = "python"
        destinations[index] = destination
        if (
            skipped_downgraded is not None
            and destination == "undetermined"
            and _decide_destination(chain, restored=True) == "data"
        ):
            skipped_downgraded.add(index)
        if (
            quoted_data_in_substitution is not None
            and destination == "undetermined"
            and _is_quoted_data_heredoc_in_substitution(
                chunk, record, containing, parent_of, chain
            )
        ):
            quoted_data_in_substitution.add(index)
    return destinations


def _substitution_body_range(chunk, span):
    """The part of SPAN -- a (start, end) pair from scan_structure() -- that
    marking replaces by marker residue. A command or backtick substitution is
    replaced whole. A process substitution `<( … )` / `>( … )` is replaced by
    its BODY only: the two opener characters and the closing `)` stay in the
    text, so the statement holding it still shows the opener (and the closer)
    as bare operator tokens, which is what _has_process_substitution() reads
    and what keeps `tee >(bash) <<'EOF'` a sink-bound heredoc (D5). The body
    is queued as its own chunk, like the body of a `$( … )`."""
    start, end = span
    if chunk[start] in "<>":
        return _skip_continuations(chunk, start + 1) + 1, end - 1
    return start, end


def _mark_with(chunk, top_spans, marker_for):
    """CHUNK with the body of every span in TOP_SPANS replaced by
    MARKER_FOR(span index, span), as a _MarkedText (the position map from
    CHUNK to the marked text is built here, each replaced body one `replace`
    segment whose marker may be shorter or longer than it)."""
    out = []
    segments = []
    cursor = 0
    new_cursor = 0
    for i, span in enumerate(top_spans):
        lo, hi = _substitution_body_range(chunk, span)
        if lo >= hi:
            continue  # an empty process substitution body: nothing to mark
        if lo > cursor:
            out.append(chunk[cursor:lo])
            segments.append(("copy", cursor, lo, new_cursor, new_cursor + lo - cursor, None))
            new_cursor += lo - cursor
        marker = marker_for(i, span)
        out.append(marker)
        segments.append(("replace", lo, hi, new_cursor, new_cursor + len(marker), span))
        new_cursor += len(marker)
        cursor = hi
    if cursor < len(chunk):
        out.append(chunk[cursor:])
        segments.append(
            ("copy", cursor, len(chunk), new_cursor, new_cursor + len(chunk) - cursor, None)
        )
        new_cursor += len(chunk) - cursor
    return _MarkedText(
        chunk, "".join(out), _PositionMap(segments, len(chunk), new_cursor)
    )


def _mark_substitutions(chunk, top_spans, offset_=0):
    """Blank every span in TOP_SPANS -- CHUNK's own top-level `$( … )`/
    `` ` … ` ``/`<( … )`/`>( … )` spans, Component 1's scan_structure()
    result narrowed by _top_level_spans() -- by replacing it with
    UNRESOLVED_MARK, so the word it sat in survives lexing as a token no
    matter whether the span filled the whole word or sat beside real text
    (destructive-guard-command-substitution task0001 Design Part 1, "evidence
    survives the lexing boundary"). Unlike SUBSTITUTION's own single-level,
    paren-free regex, TOP_SPANS already reflects true nesting (Component 1),
    so a chunk whose only substitution is several levels deep is still marked
    correctly here -- the nested levels are found in turn once this span's
    own inner text is queued and re-scanned as its own chunk (see call site).

    The result is a _MarkedText: the marked text, the position map from CHUNK
    to it (each marked substitution one replaced segment, whose marker may be
    longer or shorter than the substitution), and the masked view shlex reads
    (destructive-guard-unified-lexer FR7).

    A process substitution is marked by its BODY only: `<(` / `>(` and the
    closing `)` stay in the text as operator tokens, the body becomes marker
    residue. The statement holding it therefore keeps the opener evidence
    _has_process_substitution() reads (D5), while the body -- queued as its
    own chunk -- is scanned like the body of a `$(...)`.

    Unlike before this task, there is no boundary test here and no separate
    "blank to a space" branch: every match becomes marker residue, and
    _strip_unresolved_marks() is what tells the two shapes apart, by whether
    any real text is left once the residue is peeled back out —

    - A word whose ENTIRE text was one or more command substitutions and
      nothing else collapses, once every match in it is replaced, into a
      token made purely of marker characters. _strip_unresolved_marks()
      turns that into exactly one token carrying SUBSTITUTION_STANDIN and
      `.substitution_only` — never zero tokens, which was the hole this
      closes: a bare `rm -rf $(mktemp -d)` used to blank straight to
      whitespace here, vanish at tokenization, and reach the recursive-delete
      check with no target at all.
    - A match beside real text keeps that text once the marker is peeled
      back out; `.unresolved` is set on it exactly as before.

    A substitution sitting inside an otherwise-empty pair of quotes
    (`"$(cmd)"`) reaches the same one-token-of-marker-only result as the
    unquoted form, because quoting is resolved by the lexer before this
    function's output is ever tokenized — no special case is needed for it
    here.

    Each span is replaced with a marker carrying that span's own ordinal
    position among TOP_SPANS, OFFSET by OFFSET_ — statements() passes the
    number of entries already accumulated in its run-global ALL_SUBS list
    before this chunk's own spans are appended, so the index baked into
    each marker names a position in that run-global list rather than in
    this chunk's own local enumeration (destructive-guard-command-name-
    substitution). A marker's index therefore stays meaningful even if the
    marked token text later leaks into a re-scanned chunk (e.g. via a
    `bash -c '...'` payload pushed back onto PENDING), where a fresh,
    differently-numbered local list would otherwise either miss the entry
    (index out of range) or, worse, resolve to an unrelated entry that
    merely happens to be in range. This lets _strip_unresolved_marks() recover
    the right ALL_SUBS entry for a surviving marker by direct index lookup
    even when some other span in the same chunk never reaches the token
    stream at all (dropped whole by a comment).
    """
    return _mark_with(
        chunk,
        top_spans,
        lambda i, span: f"{UNRESOLVED_MARK}{offset_ + i}{_MARK_TERMINATOR}",
    )


def _mark_quoted_substitutions(chunk, top_spans):
    """Like _mark_substitutions(), but a span in TOP_SPANS that sits
    immediately between a pair of double-quote characters in CHUNK's raw
    text — `"$(...)"` / `` "`...`" ``, with nothing else between the quote
    and the substitution boundary on either side — is replaced with
    QUOTED_MARK instead of UNRESOLVED_MARK. Every other occurrence (bare,
    single-quoted — a real shell would not expand that; the marking, which
    this function is part of, still covers every single-quote candidate, and
    statements() leaves a candidate's body unqueued only under the
    conditions of _single_quote_skip_spans() of destructive-guard-false-deny
    — or mixed with other text inside the quotes) gets the ordinary
    UNRESOLVED_MARK, byte for byte as
    _mark_substitutions() itself would produce (a single marker character,
    no index, no terminator — the two functions' outputs are compared only
    by segment/token shape, never by absolute offset, so this narrower
    replacement is enough; see this function's own second docstring
    paragraph below). A process substitution is marked by its body only, as
    in _mark_substitutions().

    Used ONLY by extract_shell_payload() (task0001 FR4), which lexes this
    output as a second, parallel token sequence to _mark_substitutions()'s
    own — same shape, same boundaries, differing only in which marker
    character sits at a substitution's position (see QUOTED_MARK) — so it
    can read, at the payload argument position and nowhere else, whether
    that specific substitution was written enclosed in quotes. No other
    stage calls this function.
    """

    def marker_for(_i, span):
        start, end = span
        if 0 < start and end < len(chunk) and chunk[start - 1] == '"' and chunk[end] == '"':
            return QUOTED_MARK
        return UNRESOLVED_MARK

    return _mark_with(chunk, top_spans, marker_for)


def _strip_unresolved_marks(toks, chunk_subs=None):
    """Peel UNRESOLVED_MARK back out of TOKS (task0001 Design Part 1).

    A token made ENTIRELY of marker characters — one command substitution
    that filled the whole word, or several with nothing else between them —
    contributed no real text at all; it is replaced by SUBSTITUTION_STANDIN
    and carries `.substitution_only`, so check_rm() can judge it as a target
    whose value was never present, rather than dropping it (the hole this
    feature closes — AC-1). A token mixing marker characters with real text
    keeps that text, with `.unresolved` set so check_rm() can tell this
    target's value was never fully present — unchanged from before this
    task. Tokens without the marker pass through untouched — a command with
    no substitution in it is unaffected, byte for byte (AC-6).

    CHUNK_SUBS (task0002 FR11, R1/D5; positional lookup added by
    destructive-guard-command-name-substitution) lets this pass additionally
    recover, for a token that collapses entirely into marker residue, the
    RAW text of the substitution it came from — attached as
    `.raw_substitution_body` on the resulting `.substitution_only` Tok, for
    read_command_name_evidence() to read later. Despite its name (kept for
    continuity with earlier tasks), CHUNK_SUBS is, as of destructive-guard-
    command-name-substitution's index-leak fix, the RUN-GLOBAL list
    (`all_subs` in statements()) accumulated across every chunk processed
    so far in the current statements() call, not just the current chunk —
    each surviving marker's encoded index names its position in that
    run-global list. Each surviving marker already carries, encoded in its
    own text, the index into CHUNK_SUBS it was produced from (see
    _mark_substitutions()'s OFFSET_ parameter); this pass reads that index
    back out and looks CHUNK_SUBS up directly, rather than counting markers
    left-to-right across the token stream. A left-to-right ordinal count
    would desync the moment any match in the chunk never reaches the token
    stream at all — which happens when a `#` comment, and any `$(...)`/
    `` `...` `` written inside it, is blanked out of the masked view before
    lexing ever produces a marker token for it; CHUNK_SUBS still
    counts that match, but no token carries its marker, so a plain
    left-to-right count silently attributes every later marker to the WRONG
    entry. Reading the index out of the marker itself is immune to that: a
    dropped match's marker is dropped along with it, and every surviving
    marker still names its own, correct CHUNK_SUBS entry regardless of what
    else in the chunk was dropped. Using a run-global index instead of a
    chunk-local one additionally makes this immune to a marked token's TEXT
    leaking into a re-scanned chunk (a `bash -c '...'` payload pushed back
    onto PENDING carries its marker's text verbatim into a fresh
    statements() iteration with its OWN chunk-local matches); a chunk-local
    index would either fall out of range there (evidence silently lost) or,
    worse, collide with an unrelated entry that happens to be in range
    (wrong evidence). A token whose marker count is not exactly one —
    several substitutions concatenated into the same whole word, so there
    is no single raw occurrence to attribute the token to — gets no
    evidence (`.raw_substitution_body` stays None, the constructor
    default): deliberately left unreadable rather than guessing which body
    applies (task0002 Design "Command-name evidence", "the token position
    cannot be mapped back to a raw occurrence"). The same applies, as a
    defence-in-depth backstop, when a marker's encoded index is out of
    range for CHUNK_SUBS or otherwise fails to parse: rather than guess, or
    raise, the token is left unreadable and read_command_name_evidence()
    falls back to `allow`. CHUNK_SUBS defaults to None, which reproduces
    this function's pre-FR11 behaviour exactly (no attribute set) — the
    extract_shell_payload() comparison call elsewhere in this file omits
    it, since it never needs this evidence.
    """
    out = []
    for t in toks:
        if UNRESOLVED_MARK not in t:
            out.append(t)
            continue
        matches = list(_MARK_RE.finditer(t))
        marker_count = len(matches)
        raw_body = None
        if chunk_subs is not None and marker_count == 1:
            try:
                index = int(matches[0].group(1))
            except ValueError:
                index = None
            if index is not None and 0 <= index < len(chunk_subs):
                raw_body = chunk_subs[index]
        cleaned = _MARK_RE.sub("", t)
        # A marker character that survived the well-formed-sequence
        # substitution above (UNRESOLVED_MARK/QUOTED_MARK/_MARK_TERMINATOR
        # not part of a full `UNRESOLVED_MARK + digits + _MARK_TERMINATOR`
        # run) came from the user's own command string, not from this
        # module's marking pass — strip it too, so head()'s basename() read
        # of the command word cannot land on residue mixed into the token
        # (destructive-guard-command-name-substitution: a NUL byte inside
        # e.g. `rm` would otherwise make the token match neither `rm` nor
        # anything else, and the destructive check would silently never run).
        cleaned = cleaned.replace(UNRESOLVED_MARK, "").replace(QUOTED_MARK, "").replace(
            _MARK_TERMINATOR, ""
        )
        if cleaned == "":
            new_tok = Tok(
                SUBSTITUTION_STANDIN,
                getattr(t, "is_operator", False),
                substitution_only=True,
                quoted=getattr(t, "quoted", False),
                escaped=getattr(t, "escaped", False),
            )
            new_tok.raw_substitution_body = raw_body
            new_tok.span = getattr(t, "span", None)
            out.append(new_tok)
            continue
        new_tok = Tok(
            cleaned,
            getattr(t, "is_operator", False),
            unresolved=True,
            quoted=getattr(t, "quoted", False),
            escaped=getattr(t, "escaped", False),
        )
        new_tok.span = getattr(t, "span", None)
        out.append(new_tok)
    return out


def _shaped_remainder(words, lead):
    """WORDS[LEAD:] with every bare `)` closer dropped (task0001 FR3): a
    closer is never counted among a shaped statement's arguments. `[]` when
    LEAD has reached or passed the end of WORDS (task0001 FR2: a statement
    consisting entirely of syntax has no command of its own).
    """
    if lead >= len(words):
        return []
    return [
        a for a in words[lead:] if not (a == ")" and getattr(a, "is_operator", False))
    ]


def _marker_free_text(tok):
    """TOK's text with every marker residue of the marking passes taken out
    (the well-formed `UNRESOLVED_MARK + digits + _MARK_TERMINATOR` runs, then
    any stray marker character, QUOTED_MARK included): the text
    _strip_unresolved_marks() leaves the token with, or "" when nothing but
    marker residue was in it (that function renders such a token as
    SUBSTITUTION_STANDIN; split_redirects() reads neither that nor "" as a
    digit word or an operator, so the two spellings split alike). The marked
    and the quoted-marked parallel lists both read through this, so both give
    the canonical list's own text.
    """
    text = _MARK_RE.sub("", tok)
    return (
        text.replace(UNRESOLVED_MARK, "")
        .replace(QUOTED_MARK, "")
        .replace(_MARK_TERMINATOR, "")
    )


def _shape_parallel(source_toks, canonical_word_count, lead):
    """Apply the SAME fused-closer split, redirect separation, and LEAD
    slice that produced the canonical shaped statement to SOURCE_TOKS — a
    marker-bearing parallel of the canonical tokens (statements()'s own
    MARKED or QUOTED_MARKED sequence for this statement) with identical
    segment/token shape (task0004 postcondition 1: "The substitution-marked
    and quoted-marked parallel token lists ... must be shaped the same
    way, so that all three stay aligned token for token"). Returns
    (shaped_words, redirects) for extract_shell_payload() to read the
    grouping-stripped statement from, instead of the unshaped one.

    A marker character never occurs inside an operator token — markers are
    word content, and a PUNCTUATION/REDIRECT operator token is built
    purely from shlex punctuation_chars — so _split_fused_closer_redirects()
    makes IDENTICAL closer/redirect/word-boundary decisions on SOURCE_TOKS as
    it did on the canonical, marker-stripped tokens: the two token lists it
    gives are the same length and shape, differing only in the TEXT of
    non-operator tokens. split_redirects() is the one step whose decision a
    marker can change: it lifts a digit word that precedes a redirect
    operator out of the words as that redirect's file descriptor, and a
    word that is digits plus a marker (`2$(printf '')>/dev/null`) is no digit
    word in SOURCE_TOKS although its marker-stripped canonical spelling `2`
    is, so the SOURCE_TOKS word list comes out longer than the canonical one
    (FR6, ffa03e03e2976f59).

    LEAD counts words of the canonical list, so it cannot be applied to a
    list of another length. The two lists are aligned by token position
    instead: the word/redirect split is run on the marker-free spelling of
    every token — the spelling the canonical list was split on, through
    split_redirects() itself — to find the token the canonical command starts
    at (the word LEAD names), and the words of SOURCE_TOKS's own split from
    that token on are returned. The returned words never start with a token
    the canonical shaping consumed as a leading construct (a group opener, a
    reserved word, a case pattern, a function head): the payload extraction
    always sees the command word. A digit-plus-marker word stays a word of
    the payload, as the shell reads it (the reading that exposes the command
    to the checks, the stricter direction of IMPLEMENTATION.md Conventions).
    LEAD itself is computed once, from the canonical pass, via
    _shape_leading() — calling that scan a second time here would
    double-mutate CASE_STACK.

    When the marker-free split still does not come out CANONICAL_WORD_COUNT
    words long (the invariant above does not hold), the lists cannot be
    aligned. The words are then never returned unshaped — that would leave
    the leading construct in front of the command word, where the payload
    extraction cannot see the command at all. The word/redirect split of
    SOURCE_TOKS itself is cut at LEAD all the same: a leading construct sits
    at the front of the statement, ahead of any digit-word difference, so
    LEAD still names its end.
    """
    fused = _split_fused_closer_redirects(source_toks)

    def split_positions(spellings):
        # split_redirects() over copies of FUSED carrying SPELLINGS, as the
        # positions (in FUSED) of the words and of the redirect tokens.
        probes = [
            Tok(spelling, getattr(tok, "is_operator", False))
            for spelling, tok in zip(spellings, fused)
        ]
        where = {id(probe): i for i, probe in enumerate(probes)}
        words, redirects = split_redirects(probes, True)
        return [where[id(w)] for w in words], [where[id(r)] for r in redirects]

    canonical_words, _ = split_positions([_marker_free_text(tok) for tok in fused])
    source_words, source_redirects = split_positions(fused)
    redirects = [fused[i] for i in source_redirects]
    if len(canonical_words) != canonical_word_count:
        return _shaped_remainder([fused[i] for i in source_words], lead), redirects
    if lead >= len(canonical_words):
        return [], redirects
    start = canonical_words[lead]
    return _shaped_remainder([fused[i] for i in source_words if i >= start], 0), redirects


# Characters a parse-failure fallback token can start/end with while still
# being grouping syntax fused to a real word (`(rm`, `/home/user/x)`) —
# _shape_fallback()'s only vocabulary, since it has no operator/quote
# provenance to test against.
_FALLBACK_OPENERS = "({"
_FALLBACK_CLOSERS = ")}"

# The words that open a construct a trailing `fi` / `done` closes (FR11 of
# destructive-guard-grouping-deferred-fixes). `for` and `select` are named
# here as the FR gives them, but RESERVED_SKIP_WORDS has neither, so the front
# loop of _shape_fallback() strips neither: today `if`, `while` and `until`
# are the words that can set the flag.
_FALLBACK_COMPOUND_OPENERS = frozenset({"if", "for", "while", "until", "select"})


def _shape_fallback(words):
    """Strip wrapper, grouping and reserved-word syntax at the front, and a
    fused closer at the tail, from a parse-failure fallback segment's
    plain-text WORDS (task0004 postcondition 7: "grouping and compound syntax
    at command position is still removed before the command word is
    located... That syntax includes an opener fused to the first word
    (`(rm`) and a closer fused to the last argument (`/home/user/x)`)").

    No `.is_operator`/`.quoted` provenance is available on this path
    (tokens() falls back to shlex.split()/str.split(), neither of which
    carries lexer state), so quoting cannot be told apart here at all —
    the stricter reading applies (IMPLEMENTATION.md Conventions): a word
    that looks like this syntax is read as it, whether or not it was
    actually quoted in the raw text.

    Handles a standalone token (`(`, `if`) and an opener/closer fused to
    the first/last real word with no space, the two shapes this fallback
    tokenizer actually produces for our grouping vocabulary (it never runs
    a real operator/word boundary scan). No case-pattern tracking is
    attempted here — this fallback path is rare (an unbalanced quote,
    usually) and untracked case constructs on it are out of scope; see
    lex_segments()'s own docstring for why the fallback exists at all.

    Front stripping repeats two steps until neither removes anything
    (destructive-guard-grouping-deferred-fixes FR12): (1) leading
    VAR=value assignments and WRAPPERS, with their value-taking options, as
    _skip_assignments_and_wrappers() reads them -- the same skipper the
    lexed path interleaves in _shape_leading(), unchanged here -- and (2) the
    leading reserved words, case words and group openers. So `time ( rm -rf
    x )` and `! time { rm -rf x; }` reach the same command word as the same
    statement written alone, where one pass of step 2 alone would have left
    the opener behind the wrapper as the "command".

    A trailing `fi` / `done` is stripped only when step 2 stripped one of
    _FALLBACK_COMPOUND_OPENERS at the front of this same statement (FR11);
    otherwise it is an argument (`rm -rf done`) and stays. The trailing
    group closers keep their handling: a closer is stripped wherever it
    ends the statement.
    """
    words = list(words)
    # The reserved and case words step 2 stripped at the front.
    front_stripped = set()
    changed = True
    while words and changed:
        changed = False
        skipped = _skip_assignments_and_wrappers(words)
        if skipped:
            del words[:skipped]
            changed = True
            continue
        w = words[0]
        if w in RESERVED_SKIP_WORDS or w in ("case", "esac"):
            front_stripped.add(w)
            words.pop(0)
            changed = True
            continue
        if w and w[0] in _FALLBACK_OPENERS:
            stripped = w.lstrip(_FALLBACK_OPENERS)
            if stripped:
                words[0] = stripped
            else:
                words.pop(0)
            changed = True
            continue
    closes_compound = bool(front_stripped & _FALLBACK_COMPOUND_OPENERS)
    changed = True
    while words and changed:
        changed = False
        w = words[-1]
        if w in ("fi", "done") and closes_compound:
            words.pop()
            changed = True
            continue
        if w and w[-1] in _FALLBACK_CLOSERS:
            stripped = w.rstrip(_FALLBACK_CLOSERS)
            if stripped:
                words[-1] = stripped
            else:
                words.pop()
            changed = True
            continue
    return words


# --- Origin positions (destructive-guard-rm-reason-positions) ---------------
#
# statements() walks the command's own text first and then every chunk derived
# from it (substitution bodies, `-c` / eval / here-string payloads, heredoc
# bodies), in an order that has nothing to do with where those chunks were
# written. An ORIGIN POSITION is what lets a later stage put two tokens from
# different chunks back into the order they have in the original command
# string: a tuple of steps, each step a (statement index, token index, within)
# triple of ints, compared as ordinary tuples.
#
# - A chunk carries an ANCHOR: the steps that lead from the original command
#   to the place the chunk was derived from. The original command's anchor is
#   `()`.
# - A token's position is its chunk's anchor followed by one step for the
#   token itself: its statement index in the chunk, its index among that
#   statement's tokens as written (before shaping — wrappers, assignments and
#   grouping tokens included), and 0.
# - A derived chunk's anchor is the anchor of the chunk it came from followed
#   by the step of the place it was derived from (see statements()):
#   `within` is 1 + the occurrence number of a substitution inside its token
#   (after the token's own start, 0), -1 for a heredoc body (before the first
#   token of the statement that follows the operator's line), and the offset
#   inside a heredoc body for a substitution extracted from it.
#
# A shorter tuple that is a prefix of a longer one sorts first, so a token
# sorts before everything derived from inside it.

# Greater than any statement or token index a chunk can hold.
_AFTER_EVERYTHING = 1 << 30


def _token_index(toks, tok):
    """Index of TOK in TOKS: by identity first (shaping and payload
    extraction hand back the very token objects lexing produced), then by
    text, then 0 — a token a fallback shaping step rewrote cannot be found by
    identity, and any stable index serves there."""
    for i, t in enumerate(toks):
        if t is tok:
            return i
    for i, t in enumerate(toks):
        if t == tok:
            return i
    return 0


def token_position(origin, toks, tok):
    """Origin position of TOK, a token of the statement whose TOKS and
    ORIGIN statements() yielded together."""
    anchor, statement_index = origin
    return anchor + ((statement_index, _token_index(toks, tok), 0),)


def _segment_boundaries(text, opaque):
    """The START offset of every real (non-comment, non-quoted, non-
    substitution) statement-separator run in TEXT, in ascending order,
    using OPAQUE (scan_structure()'s top-level ranges) to skip inert
    regions -- ONE forward pass over the whole of TEXT. Only
    _statements_ended_by() reads it, for a chunk whose lexing fell back to
    the regex split and so has no lexer offsets."""
    boundaries = []
    i = 0
    n = len(text)
    oi = 0
    m = len(opaque)
    while i < n:
        while oi < m and opaque[oi][1] <= i:
            oi += 1
        if oi < m and opaque[oi][0] <= i < opaque[oi][1]:
            i = min(opaque[oi][1], n)
            continue
        c = text[i]
        if c in SEGMENT_CHARS:
            boundaries.append(i)
            j = i
            while j < n and text[j] in SEGMENT_CHARS:
                j += 1
            i = j
            continue
        i += 1
    return boundaries


def _statements_ended_by(chunk, marked, seg_ends, opaque):
    """A function mapping a character position in CHUNK to the number of
    statements of the lexed chunk that END at or before it (their separator
    starts at or before it) — so the statement with that index is the first
    one that starts after the position.

    The statements are those statements() lexes: the chunk with its top-level
    substitutions replaced by markers, MARKED (a _MarkedText), and SEG_ENDS
    their separator offsets in its marked text (_lex_segments_with_ends()). A
    position is first moved from CHUNK to the marked text through MARKED's
    position map (a position inside a marked substitution lands on that
    substitution's marker); the count is a bisect over SEG_ENDS. When the
    chunk fell back to the regex split (SEG_ENDS None) there are no lexer
    offsets, and the count comes from _segment_boundaries() over OPAQUE (the
    chunk scan's opaque ranges) instead — best effort, and stable. A body
    boundary the lexer read (paren-unseparated-then-body: the bare `then` /
    `do` / `else` / `elif` after the closer of a command-position subshell or
    an arithmetic command) ends a statement there as well, so a here-document
    body is anchored between the same two statements the parse-failure split
    of _lex_layout() produces; MARKED.source_bounds holds them as offsets of
    CHUNK, those inside a marked substitution left out. A boundary directly
    after a separator character (the newline of a backslash-newline pair,
    which the scan counts as a separator) is that statement end already."""
    if seg_ends is None:
        boundaries = _segment_boundaries(chunk, opaque)
        extra = [
            at for at in marked.source_bounds
            if not (at > 0 and chunk[at - 1] in SEGMENT_CHARS)
        ]
        if extra:
            boundaries = sorted(set(boundaries) | set(extra))
        return lambda pos: bisect.bisect_right(boundaries, pos)
    separators = seg_ends[:-1]
    posmap = marked.posmap

    def ended_by(pos):
        return bisect.bisect_right(separators, posmap.to_new(pos)[1])

    return ended_by


def _heredoc_body_step(chunk, ended_by, record, index):
    """The step a heredoc body queued whole is anchored at: the start of the
    body, which sits after everything on its operator's line and before
    anything that follows the delimiter line — before the first token of the
    first statement that starts after that line. CHUNK is the heredoc-
    stripped chunk, ENDED_BY its _statements_ended_by() function, RECORD the
    heredoc and INDEX its number among the chunk's heredocs (two operators on
    one line keep their written order)."""
    newline = chunk.find("\n", record.op_end)
    if newline == -1:
        newline = len(chunk)
    return (ended_by(newline), -1, index)


def _payload_source_spans(marked_chunk, payload_toks, payload_word):
    """C4 (destructive-guard-sink-override-gaps): the (start, end) offsets in
    the text MARKED_CHUNK was made from (the heredoc-stripped chunk) of the
    argument words one statement hands to a shell as a payload chunk through
    extract_shell_payload_anchored(): the payload word PAYLOAD_WORD (a `-c`
    script, a here-string target) and, for `eval`, every argument word, since
    the payload is all of them joined. PAYLOAD_TOKS are the statement's shaped
    marked words and redirects the extraction read. A word without a span in
    the lexed text gives none, so its text stays in the chunk's contribution
    (the side that finds more sink words)."""
    words, _redirects = split_redirects(payload_toks, True)
    word, args = head(_strip_unresolved_marks(words))
    if word == "eval" and args:
        carriers = words[len(words) - len(args):]
    else:
        carriers = [payload_word]
    posmap = marked_chunk.posmap
    spans = []
    for tok in carriers:
        span = getattr(tok, "span", None)
        if span is None:
            continue
        start, end = span
        low = posmap.to_old(start)[1]
        high = low
        if end > start:
            last = posmap.to_old(end - 1)
            high = last[1] + 1 if last[0] == "copy" else last[2]
        spans.append((low, max(high, low)))
    return spans


def _chunk_holds_sink(chunk, payload_spans):
    """C4 (destructive-guard-sink-override-gaps): whether SHELL_SINK matches
    the sink contribution of CHUNK (a chunk after heredoc stripping) -- the
    chunk without the text of the argument words PAYLOAD_SPANS name, each
    left as a blank so the text around it does not join into a word -- as
    written or with every `'`, `"` and backslash removed, the two forms the
    per-chunk fallback matches."""
    text = chunk
    if payload_spans:
        pieces = []
        cursor = 0
        for low, high in sorted(payload_spans):
            if low > cursor:
                pieces.append(chunk[cursor:low])
            cursor = max(cursor, high)
        pieces.append(chunk[cursor:])
        text = " ".join(pieces)
    return bool(SHELL_SINK.search(text) or SHELL_SINK.search(_strip_quote_chars(text)))


def _register_marker_positions(marker_pos, marked, anchor, statement_index):
    """Record, for every substitution marker in MARKED (one statement's
    tokens before marks are stripped), the origin position of the place the
    marker sits in this chunk. A payload chunk repeats its parent's marker
    text, so its registration — made later — refines the parent's: the
    substitution body is then anchored where the substitution sits inside
    the payload, not merely inside the payload word.

    A token can hold any byte sequence, including one that looks like a
    marker but was never produced by this module (NUL, digits, STX written
    in the command itself). When such a marker's digit run is longer than
    the interpreter's integer-from-string limit, its index cannot be
    converted: that marker is skipped, not registered, exactly as
    _strip_unresolved_marks() skips it. Registration therefore never raises
    on any token content, and the skipped marker's text is left to the
    downstream steps as it always was."""
    for token_index, tok in enumerate(marked):
        if UNRESOLVED_MARK not in tok:
            continue
        for occurrence, m in enumerate(_MARK_RE.finditer(tok)):
            try:
                index = int(m.group(1))
            except ValueError:
                continue
            marker_pos[index] = anchor + (
                (statement_index, token_index, occurrence + 1),
            )


# --- FR7: constructs that replace what a command name runs -----------------
#
# A function definition, an alias, `hash`, `enable` or a PATH assignment makes
# a data command name (`cat`, `git`) run something else -- possibly a shell
# that reads the heredoc body. No heredoc judged data in a command holding
# one of these can be trusted, so statements() turns every data judgment in
# that command into undetermined as soon as one is seen (once per hook
# invocation, in the single traversal it already makes).

# Builtins that change what a command name resolves to when they sit at
# command position.
OVERRIDE_BUILTINS = frozenset({"alias", "hash", "enable"})

# The variable that holds the hashed command paths. The one definition of its
# name: both forms of the override reading below and the masking-stop
# vocabulary (STOP_VARIABLE_NAMES) refer to it.
OVERRIDE_VARIABLE_NAME = "BASH_CMDS"

# An assignment to PATH, `PATH=` or `PATH+=`. (Both are ASSIGNMENT_PREFIX
# matches, so a leading one is skipped with the other assignment words.)
PATH_ASSIGNMENT = re.compile(r"^PATH\+?=")

# The builtins that take assignments as arguments and keep them in the shell
# the heredoc's command runs in. A PATH assignment among their arguments
# replaces what a command name resolves to, as `export PATH=...` does
# (destructive-guard-sink-override-gaps FR1). `local` is not here: outside a
# function bash rejects it, and inside one the function definition is already
# an override construct.
DECLARATION_BUILTINS = frozenset({"export", "declare", "typeset", "readonly"})


def _builtin_chain(word, args, max_builtins=None):
    """C1 (destructive-guard-sink-override-gaps): the effective command word
    of one statement and the words after it, once the `builtin` and wrapper
    words in front of it are passed over. WORD and ARGS are head()'s result.

    Each `builtin` word and each WRAPPERS word is passed over together with
    its option words (a word starting with `-` other than `-` alone; `--` is
    passed over and ends that word's options; the value word of a
    value-taking wrapper option is passed over too), any number of levels
    deep, each word visited once. The result is the first other word and the
    words after it, or (None, []) when none is left. The pass-over
    vocabulary is the one _peel_command_word() uses; the words are compared
    as they are written in the shaped statement, with no as-written
    restoration. One definition for the override reading and the
    editor-setting reading, lexed and parse-failure alike.

    MAX_BUILTINS, when not None, ends the pass-over at the `builtin` word
    that would be the MAX_BUILTINS + 1'th one passed: that word is the
    result. Only _reaches_override_builtin() sets it, for one pinned form
    (see there)."""
    i = 0
    size = len(args)
    builtins_passed = 0
    while word == "builtin" or word in WRAPPERS:
        if word == "builtin":
            if max_builtins is not None and builtins_passed >= max_builtins:
                break
            builtins_passed += 1
        value_flags = WRAPPER_VALUE_FLAGS.get(word, ())
        while i < size:
            option = args[i]
            if option == "--":
                i += 1
                break
            if option == "-" or not option.startswith("-"):
                break
            i += 1
            if option in value_flags:
                i += 1  # the option's value word
        if i >= size:
            return None, []
        word = args[i]
        i += 1
    return word, args[i:]


def _reaches_override_builtin(word, args):
    """Whether the statement head() read as WORD and ARGS has an
    OVERRIDE_BUILTINS word as its effective command word, behind the wrapper
    words (`command`, ...) and any number of `builtin` words (C1).

    One form is left unread: `alias` behind a SECOND `builtin` word
    (`builtin builtin alias ...`), the reading this guard has always had. The
    existing case `destructive-guard-heredoc-literal TS-31` pins that a data
    heredoc in a command holding `builtin builtin alias` keeps its verdict,
    the digest tests of the case table pin that case with it, and FR7 of
    destructive-guard-sink-override-gaps keeps every existing case. `alias`
    is the one word chosen: a non-interactive shell expands no alias unless
    `expand_aliases` is set, so it is the override builtin that changes least
    by itself; `hash` and `enable` behind any chain are read. The PATH
    assignment reading of the declaration builtins is not limited this way."""
    chained = _builtin_chain(word, args)[0]
    if chained not in OVERRIDE_BUILTINS:
        return False
    if chained != "alias":
        return True
    return _builtin_chain(word, args, max_builtins=1)[0] == "alias"


def _defines_function(words, lead):
    """Whether WORDS -- a statement's non-redirect words -- define a shell
    function at command position, in any spelling: `NAME()` and `NAME ()`
    (the lexer gives a `()` token, or `(` then `)`), `function NAME` with or
    without `()`, with any body form (`{ ... }`, `( ... )`, ...).

    Statement shaping has already stepped LEAD words past command position,
    and consumes the brace-bodied prefixes (`NAME() {`, `function NAME {`)
    as part of that; the others leave NAME at WORDS[LEAD]. Windows are
    therefore read from index 0 through LEAD, so every spelling shows up
    exactly once. A name ending in `=` is an assignment (`arr=()`), not a
    function name.

    The head is the one _shape_leading() reads (task0003 FR4, FR5): one
    unquoted `()` operator token, or an operator `(` and `)` with or without a
    blank between them -- a quoted `'()'` word is no operator, so it is never
    one. This reading is deliberately WIDER than the name rule of
    _is_function_name() and asks for no body: any word before such a head
    counts, so a definition bash accepts under a name that rule leaves out
    (`$f ()`, `'f' ()`) still turns every data judgment of the command into
    undetermined (fail-closed).
    """
    n = len(words)
    for i in range(min(lead, n - 1) + 1):
        t = words[i]
        if t == "function" and not getattr(t, "quoted", False):
            return True
        if i + 1 < n and not getattr(t, "is_operator", False) and not t.endswith("="):
            nxt = words[i + 1]
            if getattr(nxt, "is_operator", False):
                if nxt.startswith("()"):
                    return True
                if (
                    nxt == "("
                    and i + 2 < n
                    and words[i + 2] == ")"
                    and getattr(words[i + 2], "is_operator", False)
                ):
                    return True
    return False


def _overrides_command_name(words, lead, shaped_words):
    """Whether one lexed statement holds a command-name override construct
    (FR7): a function definition, `alias`/`hash`/`enable` as the command
    word (also behind any chain of `builtin` and wrapper words, C1), a PATH
    assignment -- as a prefix of a command, as a statement of its own, or as
    an argument of `export`, `declare`, `typeset` or `readonly` (also behind
    that chain). WORDS is the statement's non-redirect words, LEAD where
    command position starts in them, SHAPED_WORDS what remains from there.

    Reads only the statement's own words, so a quoted `alias` or `f()`, a
    comment, or an argument-position `PATH=...` of any other command is not a
    match, and bodies of data heredocs never reach it.
    """
    if _defines_function(words, lead):
        return True
    # The override variable holds the hashed command paths: any statement
    # that names it in any word (an element assignment, an array assignment,
    # `declare -A NAME`, `declare -n r=NAME`, ...) may change what a command
    # name runs (fail-closed, substring match on every word).
    if any(OVERRIDE_VARIABLE_NAME in w for w in words):
        return True
    if any(PATH_ASSIGNMENT.match(w) for w in words[:lead]):
        return True
    if shaped_words and PATH_ASSIGNMENT.match(shaped_words[0]):
        return True
    word, args = head(shaped_words)
    if _reaches_override_builtin(word, args):
        return True
    word, args = _builtin_chain(word, args)
    if word in DECLARATION_BUILTINS and any(PATH_ASSIGNMENT.match(a) for a in args):
        return True
    return False


def _overrides_command_name_unlexed(toks, shaped_words):
    """_overrides_command_name() for a statement of a chunk that would not
    lex (an unbalanced quote): no operator/quote provenance exists, so the
    same constructs are read from plain words (the builtin chain, C1,
    included), and a PATH assignment anywhere in the statement counts (the
    stricter reading, which also covers the declaration builtins)."""
    if any(OVERRIDE_VARIABLE_NAME in t for t in toks):
        return True
    if _reaches_override_builtin(*head(shaped_words)):
        return True
    if toks and toks[0] == "function":
        return True
    if any("()" in t for t in toks[:2]) or toks[1:3] == ["(", ")"]:
        return True
    return any(PATH_ASSIGNMENT.match(t) for t in toks)


# --- destructive-guard-sink-override-gaps FR2: editor settings --------------
#
# An editor setting does not change what a command name runs, so it is not an
# override construct (the reading above never calls this one). It matters for
# a heredoc judged data: `git commit -e -F - <<'EOF'` hands the editor the
# message file, and the editor a statement elsewhere in the command set to a
# shell runs it. statements() raises the editor-setting flag (C3) from this
# reading, and the flag has the two data-judgment effects only.

# An assignment (`=` or `+=`) to one of the variables git consults for an
# editor.
EDITOR_ASSIGNMENT = re.compile(r"^(?:GIT_EDITOR|GIT_SEQUENCE_EDITOR|VISUAL|EDITOR)\+?=")

# The git configuration keys that name an editor, compared ignoring case.
EDITOR_CONFIG_KEYS = frozenset({"core.editor", "sequence.editor"})

# The builtins whose arguments an editor assignment can be written in: the
# declaration builtins of the override reading, and `local`.
EDITOR_DECLARATION_BUILTINS = DECLARATION_BUILTINS | frozenset({"local"})


def _editor_value_counts(word):
    """Whether an editor setting written as WORD -- an assignment word for an
    assignment, the value word for a `git config` setting -- counts: the
    word matches the skipped-word sink test, or holds a command substitution
    (C2). A setting to anything else (`EDITOR=vim`) counts for nothing."""
    return _skipped_word_has_sink(word) or _holds_command_substitution(word)


def _git_config_editor_values(args):
    """The value words of the editor settings among the words ARGS that
    follow a `git` command word: when the word after git's global options is
    `config`, each word that follows a later word equal -- ignoring case --
    to an EDITOR_CONFIG_KEYS key. Options and a `set` subcommand between
    `config` and the key are allowed. A key with no word after it (a read,
    `git config --get core.editor`) gives no value."""
    start = _git_global_options_end(args)
    if start >= len(args) or args[start] != "config":
        return []
    return [
        args[k + 1]
        for k in range(start + 1, len(args) - 1)
        if args[k].lower() in EDITOR_CONFIG_KEYS
    ]


def _sets_editor(words, lead, shaped_words):
    """Whether one lexed statement sets an editor to something that counts
    (_editor_value_counts()): an assignment to an EDITOR_ASSIGNMENT variable
    written as a statement of its own (no command word left after shaping) or
    as an argument of an EDITOR_DECLARATION_BUILTINS word reached through the
    builtin chain (C1), or `git config` writing a value to an
    EDITOR_CONFIG_KEYS key. A prefix assignment on a command does not
    persist to the statements after it, so it is not counted. WORDS is the
    statement's non-redirect words, LEAD where command position starts in
    them, SHAPED_WORDS what remains from there."""
    pool = []
    index, _, _ = _skip_to_command_word(shaped_words)
    if index >= len(shaped_words):
        pool.extend(w for w in words[:lead] if EDITOR_ASSIGNMENT.match(w))
        pool.extend(w for w in shaped_words if EDITOR_ASSIGNMENT.match(w))
    elif EDITOR_ASSIGNMENT.match(shaped_words[index]):
        # `NAME+=value` is not a prefix assignment of the shaping, so it
        # stands at command position.
        pool.append(shaped_words[index])
    word, args = _builtin_chain(*head(shaped_words))
    if word in EDITOR_DECLARATION_BUILTINS:
        pool.extend(a for a in args if EDITOR_ASSIGNMENT.match(a))
    elif word == "git":
        pool.extend(_git_config_editor_values(args))
    return any(_editor_value_counts(w) for w in pool)


def _sets_editor_unlexed(toks):
    """_sets_editor() for a statement of a chunk that would not lex: no
    operator/quote provenance exists, so an editor assignment word anywhere
    in the statement counts (the stricter reading the PATH check takes
    there), and `git config` is read from the plain words in order: `git`,
    `config`, the key, the value."""
    pool = [t for t in toks if EDITOR_ASSIGNMENT.match(t)]
    size = len(toks)
    git = next((k for k, t in enumerate(toks) if os.path.basename(t) == "git"), None)
    if git is not None:
        config = next((k for k in range(git + 1, size) if toks[k] == "config"), None)
        if config is not None:
            pool.extend(
                toks[k + 1]
                for k in range(config + 1, size - 1)
                if toks[k].lower() in EDITOR_CONFIG_KEYS
            )
    return any(_editor_value_counts(w) for w in pool)


# --- destructive-guard-heredoc-literal FR9: what stops literal masking ------
#
# The Python-program masking path (statements()) reads the content of closed
# string literals as data. It stops, for the rest of the command, when a
# statement the traversal reads may have replaced what a command name runs,
# changed the shell state or the attributes of a variable, or has a command
# word that cannot be fixed statically as a single word. This check raises
# only the masking-stop flag, never the FR7 override flag above.
#
# The two vocabularies below are derived from the FR7 override vocabulary
# (OVERRIDE_BUILTINS, OVERRIDE_VARIABLE_NAME): a word added there stops
# masking too, and so does every statement the override reading flags (NFR5).

# The command words that stop masking: the override builtins and the builtins
# that change shell state or variable attributes (FR9 (2)).
STOP_COMMAND_WORDS = OVERRIDE_BUILTINS | frozenset({
    "declare", "typeset", "local", "export", "readonly", "let", "shopt",
    "set", "unset", "source", ".", "eval",
    # `trap` runs a string as a statement later; `read`, `mapfile`,
    # `readarray` and `getopts` write variables chosen by name at run time.
    # (`printf -v` is handled in _masking_stop_reached().)
    "trap", "read", "mapfile", "readarray", "getopts",
})

# The variable names that stop masking wherever a word of a statement holds
# one: the override variable and the aliases variable (FR9 (2)).
STOP_VARIABLE_NAMES = (OVERRIDE_VARIABLE_NAME, "BASH_ALIASES")

# Python-body mark of a queued chunk (Component 5; statements()). PY_BODY_NONE:
# not marked. PY_BODY: a chunk of a "Python program" heredoc body, or derived
# from one; FR9 (3) is not applied to its statements. PY_BODY_UNQUOTED: marked
# as well, but the heredoc's delimiter is unquoted, so the substitution bodies
# and unclosed command forms found in it are the shell's to evaluate before
# Python reads the body: they, and everything derived from them, are not marked.
PY_BODY_NONE = 0
PY_BODY = 1
PY_BODY_UNQUOTED = 2

# The escapes of an ANSI-C quote that stand for one fixed character. The
# decoder supports these, `\nnn`, `\xHH`, `\uHHHH` and `\UHHHHHHHH`; any other
# escape makes the word undeterminable.
_ANSI_C_SIMPLE_ESCAPES = {
    "a": "\a", "b": "\b", "e": "\x1b", "E": "\x1b", "f": "\f", "n": "\n",
    "r": "\r", "t": "\t", "v": "\v", "\\": "\\", "'": "'", '"': '"',
    "?": "?",
}
_OCTAL_DIGITS = "01234567"
_HEX_DIGITS = "0123456789abcdefABCDEF"

# The name of an assignment word, for the subscripted form (_is_assignment_word()).
ASSIGNMENT_NAME = re.compile(r"[A-Za-z_]\w*")

# What a plain word (no as-written reading, Component 1 rule 2) may not hold.
_PLAIN_WORD_UNREADABLE = frozenset("\"'\\$`*?[{}(")


def _decode_ansi_c(body):
    """BODY -- the content of an ANSI-C quote (`$'...'`) -- as bash decodes
    it, or None when an escape in it is not one this decoder supports and
    decodes as bash does. A character outside ASCII and NUL (which ends a
    word in bash) are not decoded: they give None. Nothing is evaluated; the
    characters of BODY are read once, left to right."""
    out = []
    i, size = 0, len(body)
    while i < size:
        ch = body[i]
        i += 1
        if ch != "\\":
            out.append(ch)
            continue
        if i >= size:
            return None
        esc = body[i]
        i += 1
        simple = _ANSI_C_SIMPLE_ESCAPES.get(esc)
        if simple is not None:
            out.append(simple)
            continue
        if esc in _OCTAL_DIGITS:
            digits, limit, base, allowed = esc, 3, 8, _OCTAL_DIGITS
        elif esc == "x":
            digits, limit, base, allowed = "", 2, 16, _HEX_DIGITS
        elif esc in "uU":
            digits, limit, base, allowed = "", 4 if esc == "u" else 8, 16, _HEX_DIGITS
        else:
            return None
        while i < size and len(digits) < limit and body[i] in allowed:
            digits += body[i]
            i += 1
        if not digits:
            return None
        code = int(digits, base)
        if base == 8:
            code &= 0xFF
        if not 0 < code < 0x80:
            return None
        out.append(chr(code))
    return "".join(out)


# What reading a `$` found (_read_dollar()).
_DOLLAR_LITERAL = "literal"  # a literal `$`
_DOLLAR_EXPANSION = "expansion"  # an expansion, with no line continuation after the `$`
_DOLLAR_CONTINUED = "continued"  # an expansion started across a line continuation (FR3)

# The outcomes of _read_double_quoted().
_DQ_RESTORED = "restored"  # the restored text
_DQ_EXPANSION = "expansion"  # the body holds an expansion
_DQ_CONTINUED = "continued"  # the body holds the FR3 form and no expansion


def _starts_expansion(ch, quoted):
    """Whether the character CH, directly after a `$` (and the line
    continuations after it, if any), starts an expansion: an ASCII letter, an
    ASCII digit, `_`, a special-parameter character (`@*#?-$!`), `{`, `(` or
    `[`, and, outside double quotes (QUOTED false), `'` or `"` (the opener of
    an ANSI-C or locale quote). A non-ASCII character starts none (FR4)."""
    if not ch.isascii():
        return False
    if ch.isalnum() or ch in "_@*#?-$!{([":
        return True
    return not quoted and ch in "'\""


def _read_dollar(text, pos, limit, quoted):
    """Reads the `$` at TEXT[POS] of a text that ends at LIMIT: (KIND, AFTER).
    AFTER is the offset of the first character after the `$` and the line
    continuations (a backslash and a newline each, any number) directly after
    it; the reading goes on there, and the continuations vanish. KIND is
    _DOLLAR_LITERAL when no character follows or the character at AFTER starts
    no expansion (_starts_expansion(); QUOTED tells whether the `$` is inside
    double quotes), _DOLLAR_EXPANSION when it starts one and no continuation
    was skipped, and _DOLLAR_CONTINUED when it starts one and at least one was
    skipped (the FR3 form)."""
    after = pos + 1
    skipped = False
    while after + 1 < limit and text[after] == "\\" and text[after + 1] == "\n":
        after += 2
        skipped = True
    if after >= limit or not _starts_expansion(text[after], quoted):
        return _DOLLAR_LITERAL, after
    return (_DOLLAR_CONTINUED if skipped else _DOLLAR_EXPANSION), after


def _read_double_quoted(body):
    """BODY -- the content of a double-quoted region -- read once, left to
    right, as (OUTCOME, TEXT):

    - (_DQ_RESTORED, TEXT): the body with a backslash before `$`, a backtick,
      `"`, `\\` or a newline resolved (a backslash and a newline vanish).
    - (_DQ_EXPANSION, None): it holds an unescaped backtick or an unescaped
      `$` that starts an expansion with no line continuation between them. A
      `$` starts one only when the next character is an ASCII letter, an ASCII
      digit, `_`, a special-parameter character (`@*#?-$!`), `{`, `(` or `[`;
      any other `$` (before a space, the closing quote, a backslash or another
      symbol, or at the end) is passed on as a literal `$`, as Bash does. A
      `$` before a non-ASCII character is a literal `$` (FR4). A character not
      known to be literal counts as an expansion (safe side).
    - (_DQ_CONTINUED, None): it holds the FR3 form and no other expansion:
      a `$`, one or more line continuations (a backslash and a newline), and a
      character that starts an expansion. Bash removes the continuations first
      and reads an expansion, which this reading does not restore. A `$` whose
      next character after the continuations starts no expansion (or that ends
      the body) is a literal `$`, and the continuations vanish.

    The whole body is read first. When an ordinary expansion or backtick is
    also in the body, the outcome is _DQ_EXPANSION (SPEC FR3: a word that
    holds another FR6 (1) element stays not static)."""
    out = []
    continued = False
    expansion = False
    i, size = 0, len(body)
    while i < size:
        ch = body[i]
        if ch == "\\":
            if i + 1 >= size:
                expansion = True
                break
            nxt = body[i + 1]
            if nxt == "\n":
                i += 2
                continue
            if nxt in '$`"\\':
                out.append(nxt)
                i += 2
                continue
        elif ch == "`":
            expansion = True
        elif ch == "$":
            kind, after = _read_dollar(body, i, size, True)
            if kind == _DOLLAR_EXPANSION:
                expansion = True
            elif kind == _DOLLAR_CONTINUED:
                continued = True
            out.append(ch)
            i = after
            if kind != _DOLLAR_LITERAL and body[after] in "@*#?-$!0123456789":
                out.append(body[after])
                i = after + 1
            continue
        out.append(ch)
        i += 1
    if expansion:
        return _DQ_EXPANSION, None
    if continued:
        return _DQ_CONTINUED, None
    return _DQ_RESTORED, "".join(out)


def _word_source_bounds(marked, start, end):
    """The offsets (lo, hi) in MARKED.source of the word that MARKED.text
    holds at START..END, or None when its first character has no counterpart
    there (a substitution's residue). HI is the end of the replaced range when
    the word's last character is a substitution's residue."""
    first = marked.posmap.to_old(start)
    if first[0] != "copy":
        return None
    last = marked.posmap.to_old(end - 1)
    return first[1], (last[1] + 1 if last[0] == "copy" else last[2])


def _read_word_as_written(marked, tok):
    """Component 1 of the masking-stop check (FR9 (3)): the word TOK as the
    shell passes it on, or None when it cannot be fixed statically ("undeter-
    minable"). The word is read from the characters it was written with in
    MARKED (the _MarkedText its statement was lexed from) and the lexer's
    top-level region kinds over them -- never from TOK's own value, which has
    lost the quotes and cannot tell `'decl?re'` (one fixed word) from `decl?re`
    (a pattern). Nothing is evaluated, executed or imported.

    Left to right: a single-quoted region is its content; a double-quoted
    region is its content with `\\$`, `` \\` ``, `\\"`, `\\\\` and backslash-
    newline resolved; an ANSI-C quote is decoded (_decode_ansi_c()); a
    backslash outside quotes keeps the next character, and with a newline
    after it vanishes. Undeterminable: a locale quote, a double-quoted region
    that holds an expansion or the form of a `$`, one or more line
    continuations (a backslash and a newline), and a character that starts an
    expansion (Bash removes the continuations and reads the expansion; a `$`
    before a non-ASCII character is a literal `$`, so it is not one), any
    other region kind (a substitution, a parameter or arithmetic expansion, an
    array subscript), an unquoted `$` or backtick, an unquoted `*` or `?`, an
    unquoted `[` with a later unquoted `]`, an unquoted `{` with a later
    unquoted `}`, an unquoted `~` as the first character, an unquoted `?`,
    `*`, `+`, `@` or `!` that ends the word directly before a `(` (an
    extended-glob pattern, which the tokenizer splits at the parenthesis), a
    word that holds marker residue of a substitution, and a region the word
    does not hold whole.

    A word without a span (a token no tokenizer read) or without MARKED (the
    parse-failure fallback's plain split) has no as-written reading: it is
    undeterminable unless _read_plain_word() accepts it.

    This is the masking-stop reading only. The `--args-json` step of
    `mcp-bridge run` reads its words with _read_static_word()
    (mcp-bridge-args-json-exec-guard D5), which tells a word that is not
    static from one whose quoting cannot be restored; the reading here keeps
    its single outcome and its result."""
    span = getattr(tok, "span", None)
    if getattr(tok, "substitution_only", False):
        return None
    if getattr(tok, "unresolved", False):
        return None
    if marked is None or span is None:
        return _read_plain_word(tok)
    start, end = span
    text = marked.text
    cr = getattr(tok, "trailing_cr", "")
    if cr and text.startswith(cr, end - len(cr)):
        end -= len(cr)  # bash passes the CR on; the check disregards it
    word = text[start:end]
    if not word:
        return None
    if UNRESOLVED_MARK in word or QUOTED_MARK in word or _MARK_TERMINATOR in word:
        return None
    bounds = _word_source_bounds(marked, start, end)
    if bounds is None:
        return None
    if bounds[1] - bounds[0] != end - start:
        return None
    lo, hi = bounds
    regions = marked.top_regions
    by_start = {}
    k = max(bisect.bisect_right(marked.top_starts, lo) - 1, 0)
    while k < len(regions) and regions[k].start < hi:
        region = regions[k]
        k += 1
        if region.end <= lo:
            continue
        if region.start < lo or region.end > hi or not region.closed:
            return None
        by_start[region.start] = region
    source = marked.source
    chars = []  # the restored characters
    bare = []  # parallel: whether the character stands unquoted and unescaped
    pos = lo
    while pos < hi:
        region = by_start.get(pos)
        if region is not None:
            if region.kind == "single-quote":
                opener, closer, skip = "'", "'", 1
            elif region.kind == "double-quote":
                opener, closer, skip = '"', '"', 1
            elif region.kind == "ansi-c-quote":
                opener, closer, skip = "$'", "'", 2
            else:
                return None
            if not source.startswith(opener, pos) or source[region.end - 1] != closer:
                return None
            body = source[pos + skip:region.end - 1]
            if region.kind == "double-quote":
                outcome, body = _read_double_quoted(body)
                if outcome != _DQ_RESTORED:
                    return None  # an expansion, or the FR3 form: undeterminable
            elif region.kind == "ansi-c-quote":
                body = _decode_ansi_c(body)
            if body is None:
                return None
            chars.extend(body)
            bare.extend([False] * len(body))
            pos = region.end
            continue
        ch = source[pos]
        if ch == "\\":
            if pos + 1 >= hi or pos + 1 in by_start:
                return None
            if source[pos + 1] != "\n":
                chars.append(source[pos + 1])
                bare.append(False)
            pos += 2
            continue
        if ch in "$`":
            return None
        chars.append(ch)
        bare.append(True)
        pos += 1
    if not chars:
        return ""
    for opener, closer in (("[", "]"), ("{", "}")):
        opened = False
        for ch, free in zip(chars, bare):
            if not free:
                continue
            if ch == opener:
                opened = True
            elif ch == closer and opened:
                return None
    if any(free and ch in "*?" for ch, free in zip(chars, bare)):
        return None
    if bare[0] and chars[0] == "~":
        return None
    if bare[-1] and chars[-1] in "?*+@!" and text[end:end + 1] == "(":
        return None
    return "".join(chars)


def _read_plain_word(word):
    """A word with no as-written reading (Component 1 rule 2): the word as it
    stands, or None unless it holds no quote character, backslash, `$`,
    backtick, `*`, `?`, `[`, `{`, `}` or `(`, and does not begin with `~`."""
    if word.startswith("~") or any(ch in _PLAIN_WORD_UNREADABLE for ch in word):
        return None
    return str(word)


def _is_assignment_word(marked, tok):
    """Whether TOK is an assignment word: where the command-word reading
    recognises one (`NAME=value`), and also a `NAME[subscript]=value` or
    `NAME[subscript]+=value` whose subscript the lexer read as one. Whatever
    the subscript and the value hold."""
    if ASSIGNMENT_PREFIX.match(tok):
        return True
    span = getattr(tok, "span", None)
    if marked is None or span is None or "[" not in tok:
        return False
    bounds = _word_source_bounds(marked, span[0], span[1])
    if bounds is None:
        return False
    lo, hi = bounds
    source = marked.source
    name = ASSIGNMENT_NAME.match(source, lo, hi)
    if name is None:
        return False
    at = bisect.bisect_left(marked.top_starts, name.end())
    if at >= len(marked.top_starts) or marked.top_starts[at] != name.end():
        return False
    region = marked.top_regions[at]
    return (
        region.kind == "array-subscript"
        and region.closed
        and region.end < hi
        and (source.startswith("=", region.end) or source.startswith("+=", region.end))
    )


def _bang_before_paren(marked, tok):
    """Whether TOK is an unquoted `!` written directly before a `(` (no blank
    between): an extended-glob pattern, whatever statement shaping made of
    the `!`."""
    span = getattr(tok, "span", None)
    return (
        marked is not None
        and span is not None
        and tok == "!"
        and not getattr(tok, "quoted", False)
        and not getattr(tok, "is_operator", False)
        and marked.text[span[1]:span[1] + 1] == "("
    )


def _peel_command_word(marked, consumed, words):
    """Component 2 of the masking-stop check (FR9): the effective command word
    of one statement, as (determinable, word). (False, None) is
    "undeterminable"; (True, None) is "no word left"; otherwise WORD is the
    restored command word.

    WORDS are the statement's words from its command position, as statement
    shaping leaves them; CONSUMED are the words shaping consumed before it.
    In one loop, each word visited once, any number of levels deep, the peel
    passes over assignment words (_is_assignment_word(); not judged), wrapper
    words of the command-word reading's vocabulary (WRAPPERS, with the options
    and the value word of each value-taking option, WRAPPER_VALUE_FLAGS; the
    value is not judged), mise / asdf `exec` prefixes, and `builtin` /
    `command` words with their options (a word that begins with `-` and is not
    `-` alone; a `--` is passed over and ends them). Every other word the loop
    reads -- a possible command word, the name of a wrapper, `builtin` or
    `command`, an option of one of them -- is read through
    _read_word_as_written() first, and the first undeterminable one ends the
    peel; so does a word built entirely from a command substitution at a
    command-word position, which the command-word reading passes over. An
    unquoted `!` among CONSUMED written directly before a `(` is an
    extended-glob pattern, so undeterminable too. The names are compared with
    the restored word.

    This is the only place the masking-stop check removes `builtin` /
    `command`. The command-word reading and the override reading's one-level
    `builtin` reading are not replaced by it."""
    if any(_bang_before_paren(marked, tok) for tok in consumed):
        return False, None
    size = len(words)
    read = {}

    def restored(k):
        if k not in read:
            read[k] = _read_word_as_written(marked, words[k])
        return read[k]

    i = 0
    while i < size:
        if _is_assignment_word(marked, words[i]):
            i += 1
            continue
        name = restored(i)
        if name is None:
            return False, None
        i += 1
        if name == "builtin" or name in WRAPPERS:
            value_flags = WRAPPER_VALUE_FLAGS.get(name, ())
            while i < size and not _is_assignment_word(marked, words[i]):
                option = restored(i)
                if option is None:
                    return False, None
                if option == "--":
                    i += 1
                    break
                if option == "-" or not option.startswith("-"):
                    break
                i += 1
                if option in value_flags:
                    i += 1  # the option's value word: not judged
            continue
        if name in ("mise", "asdf") and i < size and str(words[i]) == "exec":
            i += 1
            while i < size and str(words[i]) != "--":
                i += 1
            i += 1
            continue
        return True, name
    return True, None


def _masking_stop_reached(marked, toks, consumed, shaped_words, in_python_body):
    """Component 4 of the masking-stop check (FR9): whether this statement
    stops literal masking for the rest of the command, besides the statements
    the override reading flags (the caller ORs those in). TOKS are the
    statement's tokens, CONSUMED the words statement shaping consumed before
    its command position, SHAPED_WORDS the rest. MARKED is the _MarkedText the
    statement was lexed from, None for a statement of the parse-failure
    fallback. IN_PYTHON_BODY says the statement stands in a chunk marked as a
    Python-program body, where a command word that cannot be fixed statically
    is the program's code (a pattern, a bracket, a brace, a tilde) and stops
    nothing.

    True when a word holds one of STOP_VARIABLE_NAMES (as it is written, or
    restored when it holds an ANSI-C quote), or when the peeled command word
    is one of STOP_COMMAND_WORDS (by its last path segment, as the
    command-word reading compares a command word), or is undeterminable
    outside a Python-body chunk."""
    for tok in toks:
        if any(name in tok for name in STOP_VARIABLE_NAMES):
            return True
        if "$'" in tok:
            decoded = _read_word_as_written(marked, tok)
            if decoded is not None and any(name in decoded for name in STOP_VARIABLE_NAMES):
                return True
    # An arithmetic expansion or evaluation (`$(( ))`, `$[ ]`, `(( ))`, and the
    # `[[ ]]` test, whose -v / -eq operands are evaluated arithmetically)
    # re-evaluates a variable's value, running any `$( )` in an array
    # subscript it holds. Not applied inside a Python-program body, where
    # these characters are the program's code.
    if not in_python_body:
        for tok in toks:
            text = str(tok)
            if "$((" in text or "$[" in text or text in ("((", "[["):
                return True
            # Array-subscript assignment, subscripted or substring expansion,
            # and the -v operand of test / [ also evaluate arithmetically.
            if (
                re.match(r"[A-Za-z_][A-Za-z0-9_]*\[.*\]\+?=", text)
                or re.search(r"\$\{[A-Za-z_][A-Za-z0-9_]*\[", text)
                or re.search(r"\$\{[A-Za-z_][A-Za-z0-9_]*:[^-=+?]", text)
                or (text == "-v" and any(str(t) in ("test", "[") for t in toks))
            ):
                return True
    determinable, word = _peel_command_word(marked, consumed, shaped_words)
    if not determinable:
        return not in_python_body
    if word is None:
        return False
    base = os.path.basename(word)
    if base in STOP_COMMAND_WORDS:
        return True
    if not in_python_body and base in ("((", "[["):
        return True
    # `printf -v NAME` writes a variable chosen by name at run time (it can
    # build BASH_CMDS from pieces); plain printf stops nothing.
    if base != "printf":
        return False
    # Look only at the option positions: the words after the command word up
    # to `--` or the first non-option word (the format string). Words are
    # restored from their written form; a word whose value cannot be fixed
    # statically (expansion, quoting) stops masking.
    def written_of(t):
        if marked is None:
            return str(t)
        return _read_word_as_written(marked, t)

    cmd_index = None
    for i, t in enumerate(toks):
        w = written_of(t)
        if os.path.basename(str(t)) == "printf" or (
            w is not None and os.path.basename(w) == "printf"
        ):
            cmd_index = i
            break
    if cmd_index is None:
        return any(str(t).startswith("-v") for t in toks)
    for t in toks[cmd_index + 1:]:
        text = written_of(t)
        if text is None:
            return True
        if text == "--":
            return False
        if not text.startswith("-"):
            return False
        if text.startswith("-v"):
            return True
    return False


# destructive-guard-false-deny FR2: which single-quote candidates of the
# top-level chunk statements() leaves unqueued. The decision is
# _single_quote_skip_spans(); the two helpers before it read the lexer's
# regions (positions, kinds, nesting) and the characters at those positions,
# and nothing else.


def _command_word_pieces(chunk, regions):
    """CHUNK read as the words of one simple command, from the lexer's
    REGIONS alone: a list of words, each a list of pieces
    (kind, start, end, region index). A piece is a region of the top level
    (kind: the region's kind) or a run of characters outside every region
    (kind None, region index None), so a word that joins a quote region with
    other text has more than one piece.

    The result is None unless CHUNK is exactly: blank-separated words, then at
    most one comment, then blanks and newlines (a trailing newline ends the
    command; a comment may follow the last word but not a newline). Any
    operator character outside a region (`;`, `|`, `&`, `(`, `)`, `<`, `>`:
    a second command, a pipe, a redirect, a here-document, a group, a process
    substitution), any backslash outside a region (a line continuation or an
    escape), or anything but blanks and newlines after the first newline or
    the comment makes it None. Reads positions only.
    """
    top = [(index, region) for index, region in enumerate(regions) if region.parent is None]
    words = []
    word = None
    tail = False
    pos = 0
    k = 0
    size = len(chunk)
    while pos < size:
        if k < len(top) and top[k][1].start <= pos:
            index, region = top[k]
            k += 1
            if region.start != pos or region.end <= pos:
                return None
            pos = region.end
            if region.kind == "comment":
                if tail or word is not None:
                    return None
                tail = True
                continue
            if tail:
                return None
            if word is None:
                word = []
                words.append(word)
            word.append((region.kind, region.start, region.end, index))
            continue
        char = chunk[pos]
        if char in " \t":
            word = None
        elif char == "\n":
            word = None
            tail = True
        elif tail or char in ";|&()<>\\":
            return None
        else:
            if word is None:
                word = []
                words.append(word)
            if word and word[-1][0] is None and word[-1][2] == pos:
                word[-1] = (None, word[-1][1], pos + 1, None)
            else:
                word.append((None, pos, pos + 1, None))
        pos += 1
    return words


def _piece_is_static(chunk, piece, leading):
    """Whether one piece of a word (_command_word_pieces()) is text the shell
    passes on as written (W4). A single-quote or ANSI-C-quote region is
    whatever it holds. A double-quote region holds no `$`, backtick or
    backslash. An unquoted run holds no `$`, backtick, backslash, glob
    character (`*`, `?`, `[`) or brace, and does not open the word with a
    tilde (LEADING: it is the word's first piece). Every other region kind (a
    substitution, a parameter or arithmetic expansion, a locale quote, ...)
    is not static."""
    kind, start, end, _index = piece
    text = chunk[start:end]
    if kind is None:
        if leading and text.startswith("~"):
            return False
        return not any(char in text for char in "$`\\*?[{}")
    if kind in ("single-quote", "ansi-c-quote"):
        return True
    if kind == "double-quote":
        return not any(char in text for char in "$`\\")
    return False


def _single_quote_skip_spans(chunk, lexmap, real_spans, lexed):
    """The spans of the single-quote candidates whose bodies statements()
    does not queue for re-scanning (destructive-guard-false-deny FR2). It is
    called for the top-level chunk only, before any of its candidate bodies
    is queued; every other chunk skips none. The result is a set of
    (start, end) spans, empty when every body is queued.

    CHUNK is the top-level chunk, LEXMAP lex_shell()'s map of it, REAL_SPANS
    the spans the quote-aware scan reports (a span in it is a real
    substitution, not a single-quote candidate), and LEXED whether every
    statement of the chunk lexed without the parse-failure fallback. It reads
    positions, region kinds and region nesting, and changes nothing outside
    its result. Any condition that is false or cannot be decided gives the
    empty set. A candidate is named only when all of these hold:

    - W1: LEXED, no here-document, no opener the lexer settled as not
      opened, and every quote and substitution closed.
    - W2: CHUNK is exactly one simple command: no second command, redirect,
      here-document, group or substitution at the top level, no backslash
      outside a region, and nothing after its words but one comment and
      newlines (_command_word_pieces()).
    - W3: its command word is the first word, unquoted, and exactly
      `mcp-bridge` or exactly `printf`. A word that has an assignment, a
      wrapper, a path or a quote in front of it is another word.
    - W4: every word is static (_piece_is_static()).
    - S1: for `mcp-bridge`, the second word is exactly `run`, the words after
      it read as a flag sequence in the canonical form, and the options
      determine the `--mcp notion` / `--tool notion-create-comment` pair
      (mcp-bridge-exec-tool-rescan FR1; notion_comment_pair() below). Then
      the word that directly follows a word exactly `--args-json` is the data
      word. The canonical form is: every word in flag position is exactly one
      of `--mcp`, `--tool`, `--args-json`, `--format`, `--session` (each takes
      the next word as its value) or `--dry-run`, written as one unquoted
      run; `--mcp`, `--tool` and `--args-json` each appear once; the `--mcp`
      value is `notion` and the `--tool` value is `notion-create-comment`,
      each as one unquoted run. Every other form -- a repeated flag, a quoted
      flag word or value, an `=` form, a single-dash flag, a `--` terminator,
      a positional word, an unknown name, a value-taking flag with no value,
      a missing `--mcp` or `--tool`, another server or tool -- gives no data
      word: S1 names nothing, and every candidate of the statement is
      re-scanned. S1 concerns the raw-string candidates of the `--args-json`
      value only; the decoded value is a separate matter (the closing
      paragraph), which covers the forms listed here as giving no data word
      too.
    - S2: for `printf`, the second word is exactly one single-quote region
      holding `%s\\n`, and every word after it is a data word.
    - C1: the candidate sits in a data word that is one closed single-quote
      or ANSI-C-quote region at the top level, the whole word.

    Such a word reaches the program as data and the program never runs it, so
    a command in a substitution written inside it is not queued. Every other
    candidate, and every real substitution, is queued as before.

    The skip keeps its conditions (mcp-bridge-args-json-exec-guard FR2): it
    names the raw-string candidates of the `--args-json` value only for the
    notion pair, in the top-level single static command (W1 to W4, C1, S1,
    S2), and the canonical reading of S1 alone decides the pair. It never
    names the candidates of any other pair. Apart from this function, every
    other `mcp-bridge run` statement in any chunk -- the top-level chunk, a
    chain, behind a wrapper, a substitution body, a payload, a queued
    `command` string -- is read the way mcp-bridge reads its flags
    (mcp-bridge-exec-tool-rescan D1; mcp-bridge-args-json-exec-guard D2) and
    has each static `--args-json` value decoded and inspected through
    _queue_args_json_chunks() and _mcp_bridge_args_json_chunks()
    (mcp-bridge-args-json-exec-guard FR1 to FR5, D1, D2). That holds for the
    forms S1 lists as giving no data word too: they get no skip, and their
    decoded values are inspected all the same. The forms that
    _mcp_bridge_args_json_chunks() leaves to the raw-string verdict are
    listed in the out-of-scope declaration of
    extract_shell_payload_anchored(). So for the notion pair neither the raw
    candidates nor the decoded value is scanned where this function names its
    candidates; where it names none (a chain, a wrapper, a substitution
    body), its raw candidates are re-scanned as before, and its decoded value
    is still not inspected while `_args_json_notion_lifted()` answers false.
    When an override or shell-state construct stands in its chunk or an
    enclosing chunk that answer is true, and the decoded value is inspected
    like every other pair's (mcp-bridge-function-shadow FR1 to FR5).
    """
    skip = set()
    real = set(real_spans)
    candidates = [c for c in lexmap.candidates if (c.start, c.end) not in real]
    regions = lexmap.regions
    if (
        not candidates
        or not lexed
        or lexmap.heredocs
        or lexmap.unopened
        or lexmap.tail_start is not None
        or lexmap.unreadable
        or not all(region.closed for region in regions)
    ):
        return skip
    words = _command_word_pieces(chunk, regions)
    if not words or not all(
        _piece_is_static(chunk, piece, n == 0)
        for word in words
        for n, piece in enumerate(word)
    ):
        return skip

    def unquoted(word):
        """The text of WORD when it is a single unquoted run, else None."""
        if len(word) == 1 and word[0][0] is None:
            return chunk[word[0][1] : word[0][2]]
        return None

    def notion_comment_pair(rest):
        """Whether the words REST (the words after `run`) read as a complete
        flag sequence in the canonical form that determines the `--mcp notion`
        / `--tool notion-create-comment` pair (mcp-bridge-exec-tool-rescan
        FR1). Read left to right; the first word is in flag position. A word in
        flag position must be exactly one of the known `run` flags as one
        unquoted run: `--dry-run` takes no value, and `--mcp`, `--tool`,
        `--args-json`, `--format` and `--session` take the next word as their
        value, whatever it holds (a value word is never read as a flag). Any
        other word in flag position (`--`, a positional word, a single-dash or
        `=` form, a quoted flag word, an unknown or abbreviated name), and a
        value-taking flag with no value word, make the pair undeterminable.
        `--mcp`, `--tool` and `--args-json` must each appear exactly once; the
        number of `--format`, `--session` and `--dry-run` is not restricted.
        True only when the `--mcp` value is `notion` and the `--tool` value is
        `notion-create-comment`, each written as one unquoted run."""
        counts = {}
        values = {}
        k = 0
        while k < len(rest):
            flag = unquoted(rest[k])
            if flag == "--dry-run":
                k += 1
                continue
            if flag not in ("--mcp", "--tool", "--args-json", "--format", "--session"):
                return False
            if k + 1 >= len(rest):
                return False
            counts[flag] = counts.get(flag, 0) + 1
            values[flag] = rest[k + 1]
            k += 2
        if any(counts.get(flag, 0) != 1 for flag in ("--mcp", "--tool", "--args-json")):
            return False
        return (
            unquoted(values["--mcp"]) == "notion"
            and unquoted(values["--tool"]) == "notion-create-comment"
        )

    if len(words) < 2:
        return skip
    command = unquoted(words[0])
    if command == "mcp-bridge":
        if unquoted(words[1]) != "run" or not notion_comment_pair(words[2:]):
            return skip
        data = [
            words[j]
            for j in range(2, len(words))
            if unquoted(words[j - 1]) == "--args-json"
        ]
    elif command == "printf":
        form = words[1]
        if not (
            len(form) == 1
            and form[0][0] == "single-quote"
            and chunk[form[0][1] : form[0][2]] == "'%s\\n'"
        ):
            return skip
        data = words[2:]
    else:
        return skip
    for word in data:
        if len(word) == 1 and word[0][0] in ("single-quote", "ansi-c-quote"):
            quote = word[0][3]
            skip.update((c.start, c.end) for c in candidates if c.quote == quote)
    return skip


# mcp-bridge-args-json-exec-guard: the `--args-json` step. For an `mcp-bridge
# run` statement it reads the words after `run` the way mcp-bridge reads them
# (FR3), rebuilds each static `--args-json` value under Bash quoting rules,
# decodes it as JSON, and finds the substitution candidates of every decoded
# string and every top-level `command` string.
# _mcp_bridge_args_json_chunks() is that decision. _queue_args_json_chunks() is
# its bookkeeping (NFR5): it queues what the decision found for the ordinary
# re-scan, adds the scan charge to the running total and holds the asks the
# step owes (a bound left something unscanned, FR7; a static word's quoting
# cannot be restored, FR11) until the queue is drained (D6). statements() calls
# the collaborator once per statement it yields. The step only adds chunks to
# the queue and holds asks: the raw-string scan before it, and every verdict it
# gives, stay (NFR2).

# The deepest JSON nesting the step decodes (decision D3): a value nested
# deeper sets Overrun before the decoder runs.
MAX_ARGS_JSON_DEPTH = 100

# The flags of `mcp-bridge run` the canonical flag reading knows
# (mcp-bridge-exec-tool-rescan D1): each takes the next word as its value. The
# reading takes that word whatever it holds, but it determines the notion pair
# only when the `--format`, `--session` and `--args-json` value words are
# single-word-certain (args-json-quoting-bypass FR1: Bash always passes them
# as exactly one argument, so none of them can shift where the flags and
# values sit). `--dry-run` takes none. Only the notion-pair reading (FR2) uses
# this canonical form.
_MCP_RUN_VALUE_FLAGS = frozenset(
    {"--mcp", "--tool", "--args-json", "--format", "--session"}
)

# The flag names of the flag reading (FR3 (b)), without their dashes: each of
# these takes the next word as its value, or the text after the first `=` of
# its own word. `dry-run` takes no value.
_MCP_RUN_VALUE_NAMES = frozenset({"mcp", "tool", "args-json", "format", "session"})

# One decoded `--args-json` value: WORD is the word it is anchored at (the
# value word, or the flag word of the `=` form), BODIES the candidate bodies of
# its decoded strings and COMMANDS its top-level `command` strings, each in
# document order.
ArgsJsonValue = collections.namedtuple("ArgsJsonValue", ["word", "bodies", "commands"])

# The result of _mcp_bridge_args_json_chunks(). VALUES: one ArgsJsonValue for
# each `--args-json` value, in order, that is static and decodes to a JSON
# object. CHARGE: the scan cost of those values (for each, its rebuilt length,
# one per JSON value visited and the length of each string searched). OVERRUN:
# some value nests deeper than MAX_ARGS_JSON_DEPTH or fails the decoder for a
# reason other than a JSON syntax error (D3). UNRESTORABLE: a word the step
# read is static but its quoting cannot be restored (FR11, D5). IN_LIMIT: set
# only by the env route (_args_json_env_combine()) when exactly one of its two
# readings overran: VALUES and CHARGE are then those of the in-limit reading
# alone, and _queue_args_json_chunks() queues them although OVERRUN is raised
# (env-route-partial-overrun-check D3). Every other result leaves it false, and
# its VALUES and CHARGE are queued only when OVERRUN is not raised. The result
# with no values, no charge and no flag is "nothing to do".
ArgsJsonResult = collections.namedtuple(
    "ArgsJsonResult",
    ["values", "charge", "overrun", "unrestorable", "in_limit"],
    defaults=(False,),
)
_ARGS_JSON_NOTHING = ArgsJsonResult((), 0, False, False)
_ARGS_JSON_UNRESTORABLE = ArgsJsonResult((), 0, False, True)

# One token of the nesting pass: a JSON string (an unclosed one runs to the end
# of the text; a backslash inside it escapes the next character), or an opening
# or closing bracket outside any string.
_JSON_NESTING_TOKEN = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*"?|([\[{])|([\]}])', re.DOTALL)


class _JsonObject:
    """A decoded JSON object: PAIRS holds every (key, value) pair in source
    order, duplicates included (the decoder's own object keeps only the last
    value of a repeated key)."""

    __slots__ = ("pairs",)

    def __init__(self, pairs):
        self.pairs = pairs


def _args_json_unquoted_run(marked, word):
    """The text of WORD when it is one unquoted run -- its source text in
    MARKED equals its value and holds no quote character, backslash, `$` or
    backtick -- else None."""
    span = getattr(word, "span", None)
    if marked is None or span is None or getattr(word, "is_operator", False):
        return None
    bounds = _word_source_bounds(marked, span[0], span[1])
    if bounds is None:
        return None
    written = marked.source[bounds[0]:bounds[1]]
    if written != str(word) or any(ch in written for ch in "'\"\\$`"):
        return None
    return written


def _json_nesting_exceeds(text, bound):
    """Whether TEXT nests deeper than BOUND: one pass, outside JSON strings
    (a `"` opens and closes one; inside one a backslash escapes the next
    character), `[` and `{` count up and `]` and `}` down (never below zero)."""
    depth = 0
    for match in _JSON_NESTING_TOKEN.finditer(text):
        if match.group(1):
            depth += 1
            if depth > bound:
                return True
        elif match.group(2) and depth:
            depth -= 1
    return False


def _walk_args_json(top):
    """The walk over the decoded TOP (a _JsonObject): (values visited, length
    of the strings searched, candidate bodies, top-level `command` strings).
    Iterative, so no nesting can exhaust the stack. Each member value and array
    element at every depth is visited in document order; each string is
    searched with the candidate rule of the lexer (_lex_quote_candidates(), the
    rule it applies to single-quote content), and each body that is not blank
    is collected; object keys are not searched. A member of TOP whose key is
    exactly `command` and whose value is a string is collected as a command
    string when it is not blank, duplicates included; a `command` below the top
    level, and a value that is not a string, get only the candidate search."""
    visited = 1  # TOP itself
    searched = 0
    bodies = []
    commands = []
    found = []
    for key, member in top.pairs:
        if key == "command" and isinstance(member, str) and member.strip():
            commands.append(member)
        stack = [member]
        while stack:
            item = stack.pop()
            visited += 1
            if isinstance(item, str):
                searched += len(item)
                del found[:]
                _lex_quote_candidates(item, 0, len(item), 0, None, found)
                for candidate in found:
                    inner = _span_inner(item, (candidate.start, candidate.end))[0]
                    if inner.strip():
                        bodies.append(inner)
            elif isinstance(item, _JsonObject):
                stack.extend(child for _key, child in reversed(item.pairs))
            elif isinstance(item, list):
                stack.extend(reversed(item))
    return visited, searched, bodies, commands


def _args_json_span_index(toks):
    """{span: index} over TOKS (a statement's tokens as written), the index of
    the first token that has each span: the token step of the origin position
    of what an `--args-json` value word queues is the index of the token with
    the word's span. One walk of TOKS, whatever the number of values looked
    up. A token without a span has no entry."""
    index = {}
    for i, tok in enumerate(toks):
        span = getattr(tok, "span", None)
        if span is not None:
            index.setdefault(span, i)
    return index


# The three outcomes of _read_static_word() (D5).
WORD_STATIC = "static"
WORD_NOT_STATIC = "not-static"
WORD_UNRESTORABLE = "unrestorable"


def _read_static_word(marked, tok):
    """The word reader of the `--args-json` step (mcp-bridge-args-json-exec-
    guard D5): the word TOK, of a statement lexed from MARKED (the
    _MarkedText), as (OUTCOME, TEXT). Nothing is evaluated, executed or
    imported. The word is read from the characters it was written with in
    MARKED and the lexer's top-level region kinds over them, as
    _read_word_as_written() reads one, but the three outcomes are told apart:

    - (WORD_STATIC, TEXT): the characters Bash passes on. A single-quoted
      region is its content, a double-quoted region has a backslash before
      `$`, a backtick, `"`, a backslash or a newline resolved, an ANSI-C quote
      is decoded (_decode_ansi_c()), a backslash outside quotes keeps the next
      character (and with a newline after it vanishes). The marker residue the
      marking left for a single-quote candidate -- a `$(` or backtick inside a
      single-quote or ANSI-C-quote region of the word -- does not count
      against the word: its characters are the literal text Bash passes on. A
      `$` before a non-ASCII character is a literal `$` (FR4), and so is a `$`
      whose next character after its line continuations starts no expansion
      (the continuations vanish).
    - (WORD_NOT_STATIC, None): the word holds an element of FR6 (1): a region
      of a kind other than a single-quote, double-quote, ANSI-C or locale quote
      (a substitution, a parameter or arithmetic expansion, an array
      subscript); an unescaped `$` that starts an expansion, or a backtick,
      inside a double-quote or locale-quote region; an unquoted `$` that starts
      an expansion, or a backtick; an unquoted glob, brace, tilde or
      extended-glob form that _read_word_as_written() rejects; residue of a
      real substitution; a word that is a substitution as a whole. A word with
      no as-written reading (no span, no marked text) is not static unless
      _read_plain_word() accepts it.
    - (WORD_UNRESTORABLE, None): the word holds none of those, and its quoting
      still cannot be restored (FR11): an ANSI-C quote that
      _decode_ansi_c() gives no result for (a NUL, a character outside ASCII,
      an escape it does not handle), a locale quote whose content holds no
      unescaped `$` that starts an expansion or backtick, a marker character
      the source itself holds, the form of a `$`, one or more line
      continuations (a backslash and a newline), and a character that starts an
      expansion (FR3; inside double quotes or outside quotes, where the
      character may also be `'` or `"`; Bash removes the continuations and
      reads an expansion, which is not restored), or any other failure of the
      restoration.

    The whole word is read before the outcome is settled, so a word that holds
    an element of FR6 (1) is not static whatever else it holds: it sets
    nothing. The FR3 line-continuation form makes the word Unrestorable only
    when it is the word's sole non-static element: a word that also holds any
    other FR6 (1) element, in any region, is not static."""
    span = getattr(tok, "span", None)
    if getattr(tok, "substitution_only", False):
        return WORD_NOT_STATIC, None
    if marked is None or span is None:
        if getattr(tok, "unresolved", False):
            return WORD_NOT_STATIC, None
        text = _read_plain_word(tok)
        if text is None:
            return WORD_NOT_STATIC, None
        return WORD_STATIC, text
    start, end = span
    text = marked.text
    cr = getattr(tok, "trailing_cr", "")
    if cr and text.startswith(cr, end - len(cr)):
        end -= len(cr)  # bash passes the CR on; the reading disregards it
    if end <= start:
        return WORD_NOT_STATIC, None
    bounds = _word_source_bounds(marked, start, end)
    if bounds is None:
        return WORD_NOT_STATIC, None  # its first character is a substitution's residue
    lo, hi = bounds
    source = marked.source
    written = source[lo:hi]
    unrestorable = (
        UNRESOLVED_MARK in written or QUOTED_MARK in written or _MARK_TERMINATOR in written
    )
    regions = marked.top_regions
    by_start = {}
    k = max(bisect.bisect_right(marked.top_starts, lo) - 1, 0)
    while k < len(regions) and regions[k].start < hi:
        region = regions[k]
        k += 1
        if region.end <= lo:
            continue
        if region.start < lo or region.end > hi or not region.closed:
            if region.kind not in LEX_QUOTE_KINDS:
                return WORD_NOT_STATIC, None
            unrestorable = True  # a quote the word does not hold whole
            continue
        by_start[region.start] = region
    plain_expansion = False  # an ordinary expansion seen in some region
    continued = False  # an FR3 line-continuation form seen in some region
    chars = []  # the restored characters
    bare = []  # parallel: whether the character stands unquoted and unescaped
    pos = lo
    while pos < hi:
        region = by_start.get(pos)
        if region is not None:
            if region.kind == "single-quote":
                opener, closer, skip = "'", "'", 1
            elif region.kind == "double-quote":
                opener, closer, skip = '"', '"', 1
            elif region.kind == "ansi-c-quote":
                opener, closer, skip = "$'", "'", 2
            elif region.kind == "locale-quote":
                opener, closer, skip = '$"', '"', 2
            else:
                return WORD_NOT_STATIC, None
            if not source.startswith(opener, pos) or source[region.end - 1] != closer:
                unrestorable = True
                pos = region.end
                continue
            body = source[pos + skip:region.end - 1]
            if region.kind == "double-quote":
                outcome, body = _read_double_quoted(body)
                if outcome == _DQ_EXPANSION:
                    # Settled after the whole word is read: any ordinary
                    # expansion makes the word not static.
                    plain_expansion = True
                    body = "\x00"
                elif outcome == _DQ_CONTINUED:
                    # The FR3 form: Bash reads an expansion the restoration
                    # cannot. The reading goes on, so a later non-static
                    # element still makes the word not static.
                    unrestorable = True
                    continued = True
                    body = "\x00"  # a quoted placeholder, never read as unquoted text
            elif region.kind == "ansi-c-quote":
                body = _decode_ansi_c(body)
                if body is None:
                    unrestorable = True
                    body = "\x00"  # a quoted placeholder, never read as unquoted text
            elif region.kind == "locale-quote":
                # A locale quote expands like a double-quote region, and the
                # translation of its text cannot be told statically.
                if _read_double_quoted(body)[0] == _DQ_EXPANSION:
                    return WORD_NOT_STATIC, None
                unrestorable = True
                body = "\x00"
            chars.extend(body)
            bare.extend([False] * len(body))
            pos = region.end
            continue
        ch = source[pos]
        if ch == "\\":
            if pos + 1 >= hi or pos + 1 in by_start:
                unrestorable = True
                pos += 1
                continue
            if source[pos + 1] != "\n":
                chars.append(source[pos + 1])
                bare.append(False)
            pos += 2
            continue
        if ch == "`":
            return WORD_NOT_STATIC, None
        if ch == "$":
            # An unquoted `$` is literal when it ends the word or the next
            # character after its line continuations cannot start an expansion
            # (same rule as _read_double_quoted(), with `'` and `"` added: the
            # opener of an ANSI-C or locale quote). A non-ASCII character
            # starts none. With no continuation, an expansion is not static;
            # with one or more (the FR3 form) the word is unrestorable unless
            # another non-static element is present; the reading goes on.
            kind, after = _read_dollar(source, pos, hi, False)
            if kind == _DOLLAR_EXPANSION:
                plain_expansion = True
            if kind == _DOLLAR_CONTINUED:
                unrestorable = True
                continued = True
            chars.append(ch)
            bare.append(True)
            pos = after
            if kind != _DOLLAR_LITERAL and source[after] in "@*#?-$!0123456789":
                chars.append(source[after])
                bare.append(False)
                pos = after + 1
            continue
        chars.append(ch)
        bare.append(True)
        pos += 1
    if chars:
        for opener, closer in (("[", "]"), ("{", "}")):
            opened = False
            for ch, free in zip(chars, bare):
                if not free:
                    continue
                if ch == opener:
                    opened = True
                elif ch == closer and opened:
                    return WORD_NOT_STATIC, None
        if any(free and ch in "*?" for ch, free in zip(chars, bare)):
            return WORD_NOT_STATIC, None
        if bare[0] and chars[0] == "~":
            return WORD_NOT_STATIC, None
        if bare[-1] and chars[-1] in "?*+@!" and text[end:end + 1] == "(":
            return WORD_NOT_STATIC, None
    if plain_expansion:
        return WORD_NOT_STATIC, None
    if unrestorable:
        return WORD_UNRESTORABLE, None
    return WORD_STATIC, "".join(chars)


def _flag_equals_prefix_name(marked, tok):
    """For a flag-position word that is not static as a whole: the flag name
    when the word begins with one or two `-` and a name (letters, digits, `_`,
    `-`, possibly written with single quotes, double quotes without `$`, backtick
    or backslash, or backslash escapes) followed directly by an unquoted `=` or
    an unquoted backslash-escaped `=` (`\\=`; either one ends the name part),
    so that only the value part after the `=` is non-static. A `\\=` inside
    double quotes is not an end: it keeps its backslash, which makes the name
    one that is not valid. None for any other word (no `=` after the name, a
    `$` or backtick in the name part, an unterminated quote, no span or marked
    text)."""
    span = getattr(tok, "span", None)
    if marked is None or span is None:
        return None
    start, end = span
    cr = getattr(tok, "trailing_cr", "")
    if cr and marked.text.startswith(cr, end - len(cr)):
        end -= len(cr)
    if end <= start:
        return None
    bounds = _word_source_bounds(marked, start, end)
    if bounds is None:
        return None
    lo, hi = bounds
    source = marked.source
    pos = lo
    chars = []
    eq_inside = False  # the `=` was found inside a single or ANSI-C quote
    while pos < hi:
        ch = source[pos]
        if ch == "=":
            break
        if ch == "$" and source.startswith("$'", pos) and pos + 2 <= hi:
            j = pos + 2
            while j < hi and source[j] != "'":
                j += 2 if source[j] == "\\" else 1
            if j >= hi:
                return None
            decoded = _decode_ansi_c(source[pos + 2:j])
            if decoded is None:
                return None
            if "=" in decoded:
                chars.extend(decoded[:decoded.index("=")])
                eq_inside = True
                break
            chars.extend(decoded)
            pos = j + 1
            continue
        if ch in "$`":
            return None
        if ch == "\\":
            if pos + 1 >= hi:
                return None
            if source[pos + 1] == "=":
                # An unquoted backslash-escaped `=` ends the name part the way
                # an unquoted `=` does: Bash's quote removal makes it the `=`
                # of the `=`-form word. POS moves onto the `=` itself.
                pos += 1
                break
            if source[pos + 1] != "\n":
                chars.append(source[pos + 1])
            pos += 2
            continue
        if ch in "'\"":
            if ch == '"':
                # Read the name part inside the double quote; an `=` ends the
                # name even when the value part after it holds expansions.
                j = pos + 1
                found_eq = False
                closed = False
                while j < hi:
                    c = source[j]
                    if c == "=":
                        found_eq = True
                        break
                    if c == '"':
                        closed = True
                        break
                    if c in "$`":
                        return None
                    if c == "\\":
                        if j + 1 >= hi:
                            return None
                        nxt = source[j + 1]
                        if nxt in "$`\"\\":
                            chars.append(nxt)
                        elif nxt != "\n":
                            chars.append(c)
                            chars.append(nxt)
                        j += 2
                        continue
                    chars.append(c)
                    j += 1
                if found_eq:
                    pos = j
                    break
                if not closed:
                    return None
                pos = j + 1
                continue
            close = source.find(ch, pos + 1, hi)
            if close < 0:
                return None
            body = source[pos + 1:close]
            if "=" in body:
                chars.extend(body[:body.index("=")])
                eq_inside = True
                break
            chars.extend(body)
            pos = close + 1
            continue
        chars.append(ch)
        pos += 1
    if not eq_inside and (pos >= hi or source[pos] != "="):
        return None
    prefix = "".join(chars)
    if not prefix.startswith("-") or not all(
        c.isascii() and (c.isalnum() or c in "_-") for c in prefix
    ):
        return None
    name = prefix[2:] if prefix.startswith("--") else prefix[1:]
    return name or None


def _args_json_notion_pair(marked, words):
    """Whether the words WORDS (the words after `run`) read as a complete flag
    sequence in the canonical form that determines the `--mcp notion` /
    `--tool notion-create-comment` pair (mcp-bridge-args-json-exec-guard FR2,
    D2; mcp-bridge-exec-tool-rescan FR1; args-json-quoting-bypass FR1). This
    reading is not widened: a word in flag position must be exactly one of the
    known flags as one unquoted run (_args_json_unquoted_run()), `--dry-run`
    takes no value, the other flags take the next word as their value, and any
    other word -- a quoted, `=`-form or single-dash flag word, `--`, a
    positional word, an unknown name -- or a value-taking flag with no value
    word makes the pair undeterminable. `--mcp`, `--tool` and `--args-json`
    must each appear exactly once, and the `--mcp` value and the `--tool`
    value must be `notion` and `notion-create-comment`, each as one unquoted
    run.

    The flags take the next word as their value whatever it holds, but the
    pair is determined only when the `--format`, `--session` and `--args-json`
    value words (every occurrence) are single-word-certain
    (_args_json_single_word_certain()): Bash always passes each as exactly one
    argument. A value word that Bash may turn into a different number of words
    would move where mcp-bridge reads the flags and values, so such a
    statement is not excluded and goes on to the flag reading unchanged."""
    values = {flag: [] for flag in _MCP_RUN_VALUE_FLAGS}
    k = 0
    while k < len(words):
        flag = _args_json_unquoted_run(marked, words[k])
        if flag == "--dry-run":
            k += 1
            continue
        if flag not in _MCP_RUN_VALUE_FLAGS or k + 1 >= len(words):
            return False
        values[flag].append(words[k + 1])
        k += 2
    return (
        len(values["--mcp"]) == len(values["--tool"]) == len(values["--args-json"]) == 1
        and _args_json_unquoted_run(marked, values["--mcp"][0]) == "notion"
        and _args_json_unquoted_run(marked, values["--tool"][0]) == "notion-create-comment"
        and all(
            _args_json_single_word_certain(marked, value)
            for flag in ("--format", "--session", "--args-json")
            for value in values[flag]
        )
    )


def _args_json_nameref_declared(marked):
    """Whether the shell state in effect for the statements of MARKED (the
    _MarkedText of one chunk) may hold a nameref: the text of the chunk
    declares one (`declare -n`, `local -n`, `typeset -n`) or leaves the shell
    state unknown (_args_json_nameref_scan()), or the text of an enclosing
    chunk does.

    A derived chunk (a command substitution body, a `bash -c` payload, a
    decoded `--args-json` value, ...) records the chunk it was derived from
    (MARKED._outer_marked, set when _queue_args_json_chunks() registers the
    chunk, _ChunkLinks.register()) and inherits the variables of every chunk
    around it: its answer counts the declarations of its own text and of each
    enclosing chunk, up to the top chunk, whatever the depth and wherever the
    declaration stands in that chunk (the safe side). A payload that a new
    process runs (`bash -c`) is treated the same way, which is the safe side
    as well. A derived chunk that carries no link reads as "declared". So does
    a chunk with a heredoc body of an unquoted delimiter that holds a
    current-shell substitution or an expansion that re-evaluates a value in
    the current shell: its cache is set at registration too.

    Computed once per chunk and kept on it. The chain is walked without
    recursion, so a deep nest of substitutions never meets the recursion
    limit."""
    if marked is None:
        return True
    walked = []
    result = False
    node = marked
    while True:
        cached = node._nameref_declared_cache
        if cached is not None:
            result = cached
            break
        walked.append(node)
        if _args_json_nameref_scan(node):
            result = True
            break
        if not node._is_derived:
            break
        node = node._outer_marked
        if node is None:
            result = True
            break
    for visited in walked:
        visited._nameref_declared_cache = result
    return result


def _args_json_has_brace_substitution(marked):
    """Whether the chunk MARKED holds a Bash 5.3 current-shell substitution
    (`${ cmd; }` / `${| cmd; }`) the lexer recognises as a
    LEX_BRACE_COMMAND_SUBSTITUTION region, or holds the opener anywhere in its
    text, quoted or not (a quoted value can be evaluated later). A chunk with a line continuation
    whose removal makes the opener appear is read as holding one (the safe
    side), in case the lexer does not see the opener across the continuation."""
    source = getattr(marked, "source", "") or ""
    # Quoted text is not safe to leave out: a value assigned in single quotes
    # can be evaluated later in the current shell (an arithmetic context or
    # an array subscript, `${var@P}`), so an opener anywhere in the chunk,
    # quoted or not, reads as one (the safe side).
    if re.search(r"\$\{[\s|]", source):
        return True
    try:
        regions = lex_shell(source, "shell", False).regions
    except Exception:
        return True
    for region in regions:
        if region.kind == LEX_BRACE_COMMAND_SUBSTITUTION:
            return True
    if "\\\n" in source and re.search(
        r"\$\{[\s|]", source.replace("\\\r\n", "").replace("\\\n", "")
    ):
        return True
    return False


# --- The expansion-level reading (args-json-deferred-eval-bypass FR1) -----
#
# Expansions that re-evaluate a value as code in the current shell, so that a
# value assigned earlier (in single quotes, ANSI-C quotes, from `read`) runs
# later, where the literal check of _args_json_has_brace_substitution() cannot
# see it. The three helpers below read the lexer's map of the text and the
# text of its parameter-expansion regions; nothing is executed or evaluated.

# A region inside one of these is a subshell's own: the construct changes the
# subshell, not the caller (IMPLEMENTATION.md D2). A brace-command-substitution
# runs in the current shell and is not listed.
_ARGS_JSON_SUBSHELL_KINDS = frozenset(
    {"command-substitution", "backtick-substitution", "process-substitution"}
)
# How much of the text of a parameter-expansion region is read: the head (the
# parameter, its subscript, the operator) is all the reading needs, so a deep
# nest of expansions costs a constant per region, not its own length.
_ARGS_JSON_PARAMETER_WINDOW = 256
# The parameter a `${...}` names, after the `!` form has been ruled out: an
# optional `#` (the length), then a name, a positional number or a special
# parameter.
_ARGS_JSON_PARAMETER_HEAD = re.compile(r"#?([A-Za-z_][A-Za-z0-9_]*|[0-9]+|[@*#?$!-])")
# The subscripts that evaluate nothing: digits only, `@` and `*`.
_ARGS_JSON_QUIET_SUBSCRIPT = re.compile(r"\[(?:[0-9]+|[@*])\]")
_ARGS_JSON_DIGITS = re.compile(r"[0-9]+")
# What follows `${name:` of a substring expansion when nothing is evaluated:
# an offset and a length that are digit strings (an optional sign and blanks
# allowed), either of them left out.
_ARGS_JSON_QUIET_SUBSTRING = re.compile(
    r"(?:\s*(?:[+-]\s*)?[0-9]+)?\s*(?::(?:\s*(?:[+-]\s*)?[0-9]+)?\s*)?"
)


def _args_json_parameter_defers(head, whole):
    """Whether HEAD, the text of a parameter-expansion region from its `${` (at
    most _ARGS_JSON_PARAMETER_WINDOW characters after it; WHOLE says it is the
    whole region), is an expansion that re-evaluates a value as code in the
    current shell or assigns one:

    - an indirect expansion (`${!x}`, `${!a[@]}`, `${!prefix*}`: the text
      starts with the `!` form);
    - a subscript after the parameter name that is not digits only, `@` or `*`
      (`${a[$i]}`, `${#a[i]}`, `${a[i]:-x}`): Bash evaluates it as arithmetic;
    - the `@P` transformation (`${x@P}`, `${a[0]@P}`);
    - an assigning expansion (`${x=...}`, `${x:=...}`), whatever the name: it
      may name an integer-attribute variable or `PS4`;
    - a substring expansion (`${x:offset}`, `${x:offset:length}`) whose offset
      or length is not a digit string (_ARGS_JSON_QUIET_SUBSTRING). `:-`, `:=`,
      `:?` and `:+` are not substrings. A substring whose text is longer than
      the window reads as evaluating.

    A line continuation is removed first. A window that ends inside an
    unfinished line continuation (a backslash, or a backslash and a carriage
    return, at its end) is not settled and reads as evaluating. Reads nothing
    but HEAD."""
    if not whole and (head.endswith("\\") or head.endswith("\\\r")):
        return True  # the window cut a line continuation in two
    head = head.replace("\\\r\n", "").replace("\\\n", "")
    if not head.startswith("${"):
        return True  # not settled: the opener itself is not readable
    body = head[2:]
    if whole and body.endswith("}"):
        body = body[:-1]
    if body.startswith("!"):
        return True
    parameter = _ARGS_JSON_PARAMETER_HEAD.match(body)
    if parameter is None:
        return not whole  # the window may have ended before the name
    rest = body[parameter.end():]
    if rest.startswith("["):
        subscript = _ARGS_JSON_QUIET_SUBSCRIPT.match(rest)
        if subscript is None:
            return True
        rest = rest[subscript.end():]
    if not whole and rest in ("", "@"):
        return True  # the window ended inside the name or the operator
    if rest.startswith(("@P", "=", ":=")):
        return True
    if rest.startswith(":") and rest[1:2] not in ("-", "=", "?", "+"):
        return not whole or _ARGS_JSON_QUIET_SUBSTRING.fullmatch(rest, 1) is None
    return False


def _args_json_regions_defer_evaluation(text, regions):
    """Whether TEXT, whose lexer regions are REGIONS (a LexMap's), holds an
    expansion that re-evaluates a value as code in the current shell, at a
    position the lexer reads as syntax:

    - an arithmetic expansion `$((...))` or a bracket arithmetic `$[...]`;
    - an array subscript the lexer read (an assignment word's `a[...]=` or a
      compound assignment's `([...]=v)`) that is not digits only;
    - a parameter expansion _args_json_parameter_defers() counts.

    Regions nested in others are read as well (a parameter expansion in an
    operand, an expansion in double quotes, ...), except a region inside a
    command substitution, a backtick substitution or a process substitution
    (_ARGS_JSON_SUBSHELL_KINDS): that is the subshell's own, and its text is a
    chunk of its own. A region inside a brace-command-substitution is read.
    Single quotes, ANSI-C quotes and comments have no region inside them, so
    nothing there is counted. Linear in the number of REGIONS."""
    window = _ARGS_JSON_PARAMETER_WINDOW
    quiet = [False] * len(regions)
    for index, region in enumerate(regions):
        parent = region.parent
        if parent is not None and (
            quiet[parent] or regions[parent].kind in _ARGS_JSON_SUBSHELL_KINDS
        ):
            quiet[index] = True
            continue
        kind = region.kind
        if kind in ("arithmetic-expansion", "bracket-arithmetic"):
            return True
        if kind == "array-subscript":
            last = region.end - 1 if region.closed else region.end
            if _ARGS_JSON_DIGITS.fullmatch(text, region.start + 1, last) is None:
                return True
        elif kind == "parameter-expansion":
            limit = region.start + 2 + window
            if _args_json_parameter_defers(
                text[region.start:min(region.end, limit)], region.end <= limit
            ):
                return True
    return False


def _args_json_has_deferred_evaluation(marked):
    """Whether the chunk MARKED (the _MarkedText of one chunk) holds an
    expansion that re-evaluates a value as code in the current shell
    (args-json-deferred-eval-bypass FR1; the constructs and the positions that
    count are those of _args_json_regions_defer_evaluation() and
    _args_json_parameter_defers()). Such a chunk leaves the shell state
    uncertain: a value assigned earlier, quoted so that the literal check of
    _args_json_has_brace_substitution() does not see it, is evaluated here.

    It reads the lexer's map of the chunk's source, the one the literal check
    and the _MarkedText itself already ask for (lex_shell() caches it), and
    nothing else: nothing is executed or evaluated. A text the lexer cannot
    settle (its work bound exceeded, or any other failure) reads as holding
    one (the safe side); nothing is raised. Called only from
    _args_json_nameref_scan(), so its result is kept with the chunk's
    answer."""
    source = getattr(marked, "source", "") or ""
    try:
        regions = lex_shell(source, "shell", False).regions
        return _args_json_regions_defer_evaluation(source, regions)
    except Exception:
        return True


# --- Syntax read from a word as written (args-json-deferred-eval-bypass FR1) -
#
# Two readings of the per-chunk scan judge a word by the characters it was
# written with, not by its quote-removed value: a backslash or a quote changes
# what Bash makes of a `{name[subscript]}` word in front of a redirection
# operator, and of the words that open and close a `[[ ]]` conditional. The
# helpers below read those characters (_args_json_word_source()).
# _args_json_fd_variable_deferred() is called only from
# _args_json_nameref_scan(). The conditional reading
# (_args_json_conditional_step()) and the helpers it uses are called from both
# _args_json_nameref_scan() and _args_json_shadow_scan(), and each of the two
# scans keeps its answer per chunk.

# A word Bash may take as the variable of a redirection and that names an array
# element: `{`, a name, a bracketed subscript (group 1) and `}`.
_ARGS_JSON_FD_VARIABLE = re.compile(r"\{[A-Za-z_][A-Za-z0-9_]*(\[.*)\}", re.DOTALL)


def _args_json_word_source(marked, word):
    r"""The characters WORD, a word of a statement lexed from MARKED (the
    _MarkedText), was written with: the slice of MARKED.source it stands for,
    its quotes, backslashes and line continuations included. None when they
    cannot be read: an operator, a token with no span, a word whose first
    character is a substitution's residue. A trailing carriage return that the
    lexing took off the word is not part of it."""
    span = getattr(word, "span", None)
    if marked is None or span is None or getattr(word, "is_operator", False):
        return None
    start, end = span
    cr = getattr(word, "trailing_cr", "")
    if cr and marked.text.startswith(cr, end - len(cr)):
        end -= len(cr)
    if end <= start:
        return None
    bounds = _word_source_bounds(marked, start, end)
    if bounds is None:
        return None
    return marked.source[bounds[0]:bounds[1]]


def _args_json_fd_variable_deferred(marked, words):
    """Whether WORDS, the tokens of one statement lexed from MARKED, hold the
    variable word of a redirection whose subscript Bash evaluates as
    arithmetic in the current shell.

    Bash takes a word as the variable of a redirection when it starts with
    `{`, ends with `}` and is touched, with no blank between, by a redirection
    operator that starts with `<` or `>`. For `{name[subscript]}` it evaluates
    the subscript and assigns the file-descriptor number to that array
    element. The word counts when it is written (_args_json_word_source()) as
    `{`, a name, a bracketed subscript and `}`, and the subscript is anything
    but digits only, `@` or `*`: a name, a `$` expansion, an expression, a
    quoted or an empty subscript, one that cannot be read. It counts whatever
    command carries the redirection (a name the allowlist keeps certain, a
    closing reserved word, no command name at all), since it is read here and
    not by _args_json_declares_nameref(), which takes the redirections out
    first.

    Not counted: `{name}` with no subscript, a subscript of digits, `@` or
    `*`, a word that a blank separates from the operator (an argument word), a
    word whose braces are quoted or escaped, and text that is no word of the
    statement (single quotes, ANSI-C quotes, a comment, the body of a heredoc
    whose delimiter is quoted, the body of a substitution, which is a chunk of
    its own)."""
    for index in range(len(words) - 1):
        word = words[index]
        span = getattr(word, "span", None)
        if (
            span is None
            or getattr(word, "is_operator", False)
            or not getattr(words[index + 1], "is_operator", False)
        ):
            continue
        # Bash removes line continuations before reading the word, so skip
        # them between the word and the operator.
        after = span[1]
        while marked.text.startswith("\\\n", after):
            after += 2
        if marked.text[after:after + 1] not in ("<", ">"):
            continue
        source = _args_json_word_source(marked, word)
        if source is not None:
            # Read the word the way Bash does: line continuations removed
            # (also inside quotes, which errs toward counting the word).
            source = source.replace("\\\n", "")
        match = None if source is None else _ARGS_JSON_FD_VARIABLE.fullmatch(source)
        if match and _ARGS_JSON_QUIET_SUBSCRIPT.fullmatch(match.group(1)) is None:
            return True
    return False


def _args_json_command_name_word(marked, toks):
    """The word of the simple command TOKS (the tokens between two command
    boundaries) that Bash reads as the command name, found the way
    _args_json_declares_nameref() finds it: the redirections are taken out,
    then the assignment words and the prefixes (`builtin`, `command`, `exec`,
    `time`, `!` and the reserved words that introduce a command, with the
    options of `command` and `time` and the `--` that follows) are skipped. A
    word that cannot be restored stops the skipping and is the result. None
    when no word is left and when TOKS are the elements of a compound
    assignment, which are data."""
    if _args_json_in_array_literal(marked, toks):
        return None
    words = _args_json_strip_redirections(marked, toks)
    prefixes = (
        "builtin", "command", "exec", "time", "!",
        "if", "elif", "then", "else", "while", "until", "do",
    )
    size = len(words)
    k = 0
    while k < size:
        text, ok = _args_json_declaration_word(marked, words[k])
        if not ok:
            break
        if text in prefixes:
            k += 1
            if text in ("command", "time"):
                while k < size:
                    option, option_ok = _args_json_declaration_word(marked, words[k])
                    if not (option_ok and re.fullmatch(r"-[A-Za-z]+", option)):
                        break
                    k += 1
            if k < size and _args_json_declaration_word(marked, words[k]) == ("--", True):
                k += 1
            continue
        if _args_json_assignment_target(text) is not None:
            k += 1
            continue
        break
    return words[k] if k < size else None


def _args_json_separator_breaks_conditional(sep):
    """Whether SEP, the separator text that ended a statement (None for the
    last statement of a chunk), holds a `;` or a lone `&`: Bash accepts
    neither inside a `[[ ]]` conditional. `&&`, `||` and the pipes do not
    count."""
    if not sep:
        return False
    return any(
        piece in (";", "&") for piece in re.findall(r"&&|\|&|\|\||[;&|]", sep)
    )


def _args_json_continues_after_closer(sep, after_closer, was_open, is_open):
    """Whether the statement that follows one read by
    _args_json_conditional_step() is the body of a conditional that a closer
    in a later statement than its opener closed: the statement ended with no
    separator text (the layout ended it at an unseparated reserved word,
    _lex_layout()), and it either closed a conditional that was open when it
    began (WAS_OPEN, not IS_OPEN after it) or itself followed such a closer
    (AFTER_CLOSER). The reading before that boundary existed took the words of
    the whole body for words after the closer. A conditional that opened and
    closed in the one statement (`if [[ x ]] then ...`) never had them read."""
    return sep == "" and (after_closer or (was_open and not is_open))


def _args_json_conditional_step(
    marked, words, commands, sep, was_open, after_closer=False
):
    r"""One statement's share of the `[[ ]]` reading of
    _args_json_nameref_scan(): (UNCERTAIN, OPEN, COUNTED). WORDS are the
    tokens of the statement, operators included, COMMANDS its simple commands
    (split at the boundaries of _args_json_command_boundary()), SEP the
    separator that ended it and WAS_OPEN whether a conditional opened in an
    earlier statement of the chunk is still open: `&&`, `||` and the
    parentheses of a conditional split it into several statements.
    AFTER_CLOSER is whether the statement follows, with no separator between,
    one that closed a conditional opened in a statement before it
    (_args_json_continues_after_closer()). OPEN is
    whether one is open after the statement. COUNTED are the parenthesis
    tokens of WORDS that the depth reading below counted, kept by position
    (never read from their text, which is the same for every `(`); the caller
    reads them only when UNCERTAIN is false.

    Opener and closer are judged from each word as written
    (_args_json_word_source()). An opener is the command-name word of a simple
    command (_args_json_command_name_word()) written exactly `[[`. A
    command-name word whose restored text is `[[` but which is written with a
    backslash, a quote or a line continuation (`\[\[`, `\[[`, `"[["`, `'[['`)
    opens no conditional: Bash runs it as an ordinary command name, which the
    allowlist does not keep certain, so the statement is uncertain. A closer
    is a word written exactly `]]` after the opener, in its statement or a
    later one. A word whose restored text is `]]` but which is written with a
    backslash or a quote (`\]\]`, `\]]`, `]\]`, `"]"]`, `$']]'`) is an
    operand: the conditional stays open and the words of the later statements
    are the conditional's.

    The closer is placed by the depth of the parentheses of a pattern. A word
    written exactly `=~`, or a word ending in one of `?*+@!` that is directly
    followed by `(` (an extended pattern), starts a pattern; after it, each
    unquoted operator token made of parentheses only changes the depth by one
    for every character (`(` adds one, `)` takes one away), and the closer is
    the first word written exactly `]]` at depth 0 (before any pattern start,
    the first one). A `]]` at depth 1 or more is part of the pattern, as in
    Bash. A quoted or escaped parenthesis is a word and is not counted, and
    neither are the grouping parentheses in front of a pattern start. A `]]`
    that touches a `|` with no space before it, or (after a pattern start)
    after it, is part of a regex word in Bash and not a closer: the statement
    is uncertain. The
    statement is uncertain when a closer cannot be placed that way: the depth
    falls below 0, an operator token holds a parenthesis together with another
    character (`)>`), the statement ends at depth 1 or more (the lexer splits
    the statements of `(a|b)` at the `|`), or a `=~` or an extended-pattern
    prefix is written across a line continuation or `=~` carries a stripped
    carriage return, or the statement started a pattern and ended at a lone
    `|` without a closer (the next statement would restart the depth at 0).
    A statement that ends at depth 0 without a closer leaves
    the conditional open, and the next statement counts from depth 0. The
    words after the closer are not read by the depth reading in either
    statement.

    In the statement that holds the opener, the words from just after the
    opener up to just before the closer (to the end of the statement when it
    has none) are read for those operator words too, whatever simple command
    they fall in: a parenthesis inside the conditional (`[[ ( true -eq 0 ) &&
    true ]]`) makes the words after it a simple command of its own, and the
    command-level reading keeps such a command certain under an allowlisted
    name whatever its words hold. Words before the opener and words after the
    closer are not read here. In a later statement that holds the closer, the
    words up to just before the closer are read; after the closer, the
    redirection targets are not read here, and the other words are still read.
    A `then`, `do`, `else` or `elif` written as is that follows the closer
    directly is not among them: the lexer names the word (LexMap.bodies) and
    the lexing pass ends the statement there (_lex_layout()), so the body
    after it is a statement of its own, read from its start. A body that
    starts so after a closer which closed, in a later statement, a conditional
    opened in an earlier one (AFTER_CLOSER) is read from its start with one
    rule more: a new `[[` in it whose pattern starts (a `=~` or an extended
    pattern, as the words after such a closer were read before the layout
    ended the statement there) is uncertain. A `then`, `do`, `else` or `elif` that stands after the
    closer in the same statement, past a redirection or a parenthesis (`]]
    >/dev/null then`), has no boundary before it, and what follows it is a
    command this reading does not classify, so the statement is uncertain.
    After the closer, a `=~` (also across a line continuation) or a word
    ending in one of `?*+@!` directly followed by `(` is uncertain too: the
    depth reading does not place a closer there. The conditional is closed
    after the statement.

    While a conditional is open, a word that is an operator evaluating its
    operand (_ARGS_JSON_DOUBLE_BRACKET_WORDS) is uncertain, and so is a `;` or
    a lone `&` that ends a statement before the closer
    (_args_json_separator_breaks_conditional()). So a closer that was misread
    never lets the reading swallow the statements after it, and a closer
    written across a line continuation (`]`, a backslash, a newline, `]`) is
    not read as one, and a statement holding such a word is uncertain with no
    counted parentheses handed on (_depth_reading()): the conditional stays
    open until a `;` or a lone `&`, and
    a conditional still open at the end of the chunk is uncertain too (the
    caller). A word with a trailing carriage return stripped by the lexer is
    not read as a closer. Called only from _args_json_nameref_scan() and
    _args_json_shadow_scan(), each of which keeps its answer per chunk."""
    is_open = was_open

    def _depth_reading(tokens):
        # (UNCERTAIN, CLOSER, COUNTED, STARTED) of TOKENS, the range of one
        # statement: CLOSER is the index in TOKENS of the word that closes the
        # conditional, None when the range has none; STARTED whether a pattern
        # started before it.
        reader = _ClosingScan(marked)
        for index, tok in enumerate(tokens):
            result = reader.feed(tok)
            if result == _CLOSER_UNSETTLED:
                return True, None, [], reader.started
            if result == _CLOSER_FOUND:
                if reader.continued:
                    # `]]` written across a line continuation: Bash closes
                    # the conditional here, the reading does not, so the
                    # statement is uncertain and no parentheses counted so
                    # far are handed on. The scan reports the closer and the
                    # continuation apart; this reading takes the closer it
                    # always took.
                    return True, None, [], reader.started
                return False, index, reader.counted, reader.started
        if reader.started and sep and any(
            s in ("|", "||") for s in re.findall(r"&&|\|&|\|\||[;&|]", sep)
        ):
            # The lexer split a regex at a `|` or a `||` (Bash can read a
            # `||` without spaces as part of the pattern): the parenthesis
            # depth of the pattern would restart at 0 in the next
            # statement, so the reading cannot place the closer.
            return True, None, [], reader.started
        return reader.depth > 0, None, reader.counted, reader.started

    def _pattern_start_after_closer(tok, src):
        # After the closer the depth reading places no closer, so a `=~`
        # (also across a line continuation) or a word ending in one of
        # `?*+@!` that is directly followed by `(` (an extended pattern)
        # leaves where the words after the closer end unknown.
        if src is None:
            return False
        src = src.replace("\\\n", "")
        if src == "=~":
            return True
        span = getattr(tok, "span", None)
        if span is None or not src or src[-1] not in "?*+@!":
            return False
        text = marked.text
        i = span[1]
        while text.startswith("\\\n", i):
            i += 2
        return text.startswith("(", i)

    if was_open:
        uncertain, closer, counted, _started = _depth_reading(words)
        if uncertain:
            return True, True, []
        head = words if closer is None else words[:closer]
        for tok in head:
            if getattr(tok, "is_operator", False):
                continue
            if _args_json_declaration_word(marked, tok)[0] in _ARGS_JSON_DOUBLE_BRACKET_WORDS:
                return True, True, []
        if closer is not None:
            # The statement can go on after the closer only past a redirection
            # or a parenthesis: a `then`, `do`, `else` or `elif` that follows
            # the closer directly ends the statement (_lex_layout()).
            # Keep reading the words after the closer, and skip only the word
            # that directly follows a redirection operator there (its
            # target), since that word is no word of a conditional. An
            # operator is read from the tokens after the fused-closer split,
            # so a fused `)>` counts as `)` followed by `>`; a quoted or
            # escaped `>` is a word, not an operator.
            target_next = False
            for tok in _split_fused_closer_redirects(words[closer + 1:]):
                if getattr(tok, "is_operator", False):
                    target_next = REDIRECT.fullmatch(tok) is not None
                    continue
                if target_next:
                    target_next = False
                    continue
                tok_src = _args_json_word_source(marked, tok)
                if (
                    tok_src is not None
                    and tok_src.replace("\\\n", "") in _UNSEPARATED_BODY_WORDS
                ):
                    # A reserved word after the closer with no boundary before
                    # it (`]]`, a redirection, `then`): the command after it
                    # is not classified here, uncertain (safe side).
                    return True, True, []
                if _pattern_start_after_closer(tok, tok_src):
                    return True, True, []
                if _args_json_declaration_word(marked, tok)[0] in _ARGS_JSON_DOUBLE_BRACKET_WORDS:
                    return True, True, []
            is_open = False
    else:
        counted = []
        opener = None
        for command in commands:
            name = _args_json_command_name_word(marked, command)
            if name is None:
                continue
            text, ok = _args_json_declaration_word(marked, name)
            if not ok or text != "[[":
                continue
            if _args_json_word_source(marked, name) != "[[":
                return True, False, []
            if opener is None:
                opener = name
        if opener is not None:
            rest = []
            seen = False
            for tok in words:
                if seen:
                    rest.append(tok)
                elif tok is opener:
                    seen = True
            uncertain, closer, counted, started = _depth_reading(rest)
            if uncertain:
                return True, True, []
            if after_closer and started:
                # A nested conditional with a pattern in the body that an
                # unseparated reserved word starts, after a closer that
                # closed a conditional opened earlier: uncertain, as the
                # words after such a closer were before the layout made the
                # body a statement of its own.
                return True, closer is None, []
            inside = rest if closer is None else rest[:closer]
            is_open = closer is None
            for tok in inside:
                if getattr(tok, "is_operator", False):
                    continue
                if _args_json_declaration_word(marked, tok)[0] in _ARGS_JSON_DOUBLE_BRACKET_WORDS:
                    return True, is_open, []
    if is_open and _args_json_separator_breaks_conditional(sep):
        return True, True, []
    return False, is_open, counted


def _args_json_nameref_scan(marked):
    """Whether the text of one chunk, MARKED, may bring a nameref into being or
    leave the shell state unknown. The chunk's own enclosing chunks are not read
    here (_args_json_nameref_declared()). It reads, in this order, and is true
    at the first that holds:

    1. Nothing to read: no chunk, or a chunk with no top regions.
    2. A substitution that runs in the current shell (Bash 5.3
       `${ command; }` and `${| command; }`, a `${` followed by whitespace or
       `|`). Its side effects are not tracked: the chunk reads as uncertain
       when the lexer reads one (a LEX_BRACE_COMMAND_SUBSTITUTION region, also
       across a line continuation), or when the opener stands anywhere in the
       text, quoted or not, since a quoted value can be evaluated later
       (_args_json_has_brace_substitution()).
    3. An expansion that re-evaluates a value as code in the current shell,
       at a position the lexer reads as syntax: an arithmetic expansion, a
       bracket arithmetic, an array subscript that is not digits only, and the
       parameter expansions that evaluate an index, a transformation, an
       indirection or an offset, or that assign
       (_args_json_has_deferred_evaluation()). A construct that only stands
       in a single-quoted, ANSI-C-quoted or commented text, or inside a
       command substitution, a backtick substitution or a process
       substitution, does not count here.
    4. The lexed statements of the chunk (lex_segments(): the boundaries the
       rest of the hook works from). A statement the lexer could not read is
       uncertain, and so is a simple command that
       _args_json_declares_nameref() reads as uncertain. A redirection (an
       operator and its target, a file-descriptor number or `{name}` in front
       of the operator) is taken out of a simple command before the command
       is read, whether it stands before the name, touches it or comes after
       it, so a glued form and its spaced form read the same. A `(`, `)`, `{`
       or `}` word begins a new simple command, except the parentheses of a
       `[[ ]]` pattern that item 5 counted by depth: those stay inside their
       simple command (_args_json_simple_commands()), so the words between
       them are no command names. That function holds the rules for command
       names, options and words, decided from the words as Bash reads them
       after quote removal, at command position only.
    5. Two readings of the lexed statements that judge a word by the
       characters it was written with, not by its quote-removed value, each
       read from every statement whatever command it holds. A word that Bash
       takes as the variable of a redirection and whose subscript it
       evaluates as arithmetic, `{name[subscript]}` touched by a `<` or `>`
       operator, with a subscript that is anything but digits only, `@` or
       `*` (_args_json_fd_variable_deferred()). The brackets of a `[[ ]]`
       conditional, which `&&`, `||` and parentheses split across statements:
       an opener or closer written with a backslash or a quote is neither,
       and a conditional left open at a `;`, at a lone `&` or at the end of
       the chunk is uncertain. After a regex word or an extended-pattern
       prefix the closer is placed by the depth of the pattern's parentheses
       (the first closer at depth 0); a closer that cannot be placed that way
       is uncertain (_args_json_conditional_step()).

    False otherwise. Only the chunk's own text is read; nothing is executed
    and no lexer exception escapes."""
    if marked is None or getattr(marked, "top_regions", None) is None:
        return True
    if _args_json_has_brace_substitution(marked):
        return True
    if _args_json_has_deferred_evaluation(marked):
        return True
    in_dbracket = False
    after_closer = False
    for words, lexed, sep in lex_segments(marked):
        if not lexed:
            return True
        if _args_json_fd_variable_deferred(marked, words):
            return True
        commands = _args_json_simple_commands(words, ())
        # A `[[ ]]` that `&&` or `||` split into several statements: the words
        # of every statement up to the one holding the closer are the
        # conditional's.
        was_open = in_dbracket
        uncertain, in_dbracket, counted = _args_json_conditional_step(
            marked, words, commands, sep, in_dbracket, after_closer
        )
        if uncertain:
            return True
        after_closer = _args_json_continues_after_closer(
            sep, after_closer, was_open, in_dbracket
        )
        if counted:
            # The parentheses of a pattern whose end the conditional reading
            # placed by depth stay inside their simple command, so the words
            # between them are no command names.
            commands = _args_json_simple_commands(words, counted)
        for command in commands:
            if _args_json_declares_nameref(marked, command):
                return True
        # A `{` or `}` word after the first word of a simple command is an
        # argument, not a reserved word, so Bash keeps reading the same
        # command past it. Read the whole statement as one command as well.
        whole = [
            tok for tok in _split_fused_closer_redirects(words)
            if not getattr(tok, "is_operator", False)
        ]
        if any(
            idx > 0 and tok in ("{", "}") and not getattr(tok, "quoted", False)
            for idx, tok in enumerate(whole)
        ):
            if _args_json_declares_nameref(marked, whole):
                return True
    return in_dbracket


def _args_json_simple_commands(words, counted):
    """The simple commands of the statement WORDS (its tokens, operators
    included): the tokens split at every boundary
    (_args_json_command_boundary()), the fused operators first split by
    _split_fused_closer_redirects(). COUNTED are the parenthesis tokens of
    WORDS that the conditional reading counted as a pattern's
    (_args_json_conditional_step()), identified by object identity: a token
    derived from one of them, itself or a piece of its split, is not a
    boundary and stays inside its simple command. Called only from
    _args_json_nameref_scan() and _args_json_shadow_scan()."""
    counted_ids = {id(tok) for tok in counted}
    commands = [[]]
    for tok in words:
        inside = id(tok) in counted_ids
        for piece in _split_fused_closer_redirects([tok]):
            if not inside and _args_json_command_boundary(piece):
                commands.append([])
            else:
                commands[-1].append(piece)
    return commands


def _args_json_command_boundary(tok):
    """Whether TOK, a token of a lexed statement, ends one simple command and
    begins another inside the statement: an unquoted operator made of
    parentheses only (`(`, `)`, `((`, `)(`, `()`), or an unquoted `{` or `}`
    word."""
    if getattr(tok, "is_operator", False):
        return bool(tok) and all(c in "()" for c in tok)
    return tok in ("{", "}") and not getattr(tok, "quoted", False)


# An assignment word as the command-start reading sees it: `VAR=`, `VAR[i]=`
# and `VAR+=` at the beginning of the word.
_ARGS_JSON_ASSIGNMENT_WORD = re.compile(
    r"[A-Za-z_][A-Za-z0-9_]*(?:\[[^\]]*\])?\+?="
)


def _args_json_command_start(marked, toks, unrestorable_assignments=False):
    """(WORDS, K) of the simple command whose tokens are TOKS (a statement's
    tokens between two boundaries): WORDS are TOKS without its redirections
    (_args_json_strip_redirections()), and K is the index in WORDS of its
    command name, or len(WORDS) when it has none.

    The words in front of the command name are skipped: `VAR=value`
    assignments, the prefixes `builtin`, `command`, `exec`, `time`, `!` and
    the reserved words that introduce a command (`if`, `elif`, `then`, `else`,
    `while`, `until`, `do`), each with its own `--` terminator when one
    follows; `command` and `time` also with their own options (`-p`, `-v`,
    `-V`, ...), so `command -p -- declare -n r` is read as `declare -n r`. A
    `-v` or `-V` option is read as if `command` ran the word (the safe side).
    A word that cannot be restored statically ends the skipping: it is the
    command name. UNRESTORABLE_ASSIGNMENTS makes one exception: a word that
    cannot be restored but begins, as written, with an assignment (`VAR=` and
    its `VAR[i]=` and `VAR+=` forms, the value holding a substitution or an
    expansion) is skipped as an assignment too, so `VAR=$(cmd)` is not a
    command name that cannot be read (_args_json_runs_string_as_code())."""
    words = _args_json_strip_redirections(marked, toks)
    prefixes = (
        "builtin", "command", "exec", "time", "!",
        "if", "elif", "then", "else", "while", "until", "do",
    )
    size = len(words)
    k = 0
    while k < size:
        text, ok = _args_json_declaration_word(marked, words[k])
        if not ok:
            if (
                unrestorable_assignments
                and not getattr(words[k], "is_operator", False)
                and _ARGS_JSON_ASSIGNMENT_WORD.match(str(words[k]))
            ):
                k += 1
                continue
            break
        if text in prefixes:
            k += 1
            if text in ("command", "time"):
                while k < size:
                    option, option_ok = _args_json_declaration_word(marked, words[k])
                    if not (option_ok and re.fullmatch(r"-[A-Za-z]+", option)):
                        break
                    k += 1
            if k < size and _args_json_declaration_word(marked, words[k]) == ("--", True):
                k += 1
            continue
        if _ARGS_JSON_ASSIGNMENT_WORD.match(text):
            k += 1
            continue
        break
    return words, k


def _args_json_declares_nameref(marked, toks):
    """Whether the simple command whose tokens are TOKS (a statement's tokens
    between two boundaries) may declare a nameref or leave the shell state
    uncertain (_args_json_nameref_scan()).

    The words inside the parentheses of a compound assignment (`A=(x y)`) are
    data and name no command (_args_json_in_array_literal()); such a command is
    certain, unless an element carries a `[...]` subscript that is not digits
    only (`A=([i]=1)`: Bash evaluates the subscript as an arithmetic
    expression; `A=([@]=1)` and `A=([*]=1)` are uncertain too).

    For any other command the redirections go first, and the words in front
    of the command name are skipped (_args_json_command_start()). A skipped
    assignment whose target name (the part before `=` or `+=`, a subscript
    left out) is in _ARGS_JSON_INTEGER_VARIABLES, which Bash evaluates as an
    arithmetic expression on assignment, or is `PS4`, makes the command
    uncertain. With no word left the command is certain.

    The word after them is the command name, classified by an allowlist
    (_args_json_name_uncertain()); any other name is uncertain, and so is a
    name that cannot be restored statically: a word holding an expansion, a
    substitution or an arithmetic command (`((...))`). Certain whatever their
    words hold: `mcp-bridge`, `echo`, `:`, `true`, `false`, and `fi` and
    `done`, which close a compound command. Certain unless their own condition
    holds: `printf` (an option word in front of the format, which covers `-v`;
    a `%n` conversion in the format; an option or format word that cannot be
    restored), `test` and `[` (a word whose restored text is `-v`, or a word
    that cannot be restored), `[[` (a word whose restored text is `-eq`,
    `-ne`, `-lt`, `-le`, `-gt`, `-ge` or `-v`), and `declare`, `local` and
    `typeset` (an option word holding `n` or `i`; a word that cannot be
    restored; an assignment to an integer-attribute or `PS4` target; a `[...]`
    subscript that is not digits only, `@` or `*`). The name after a skipped
    prefix is classified the same way. The name word of a function definition
    stands as a simple command of its own, so it is classified like a call."""
    if _args_json_in_array_literal(marked, toks):
        return any(
            _args_json_variable_subscript(
                _args_json_declaration_word(marked, tok)[0], True
            )
            for tok in toks
        )
    words, k = _args_json_command_start(marked, toks)
    for word in words[:k]:
        target = _args_json_assignment_target(
            _args_json_declaration_word(marked, word)[0]
        )
        if target is not None and _args_json_evaluated_target(target):
            return True
    size = len(words)
    if k >= size:
        return False
    name, ok = _args_json_declaration_word(marked, words[k])
    if not ok:
        return True
    return _args_json_name_uncertain(marked, name, words[k + 1:])


# The shell variables Bash gives the integer attribute without any
# declaration: the names `declare -p NAME` shows with `-i` in a Bash 5.3 that
# has run no script (MAILCHECK only in an interactive one). Assigning to an
# integer-attribute variable evaluates the value as an arithmetic expression,
# so a value kept for later can run code in the current shell; that was
# confirmed for OPTIND, RANDOM, SRANDOM, HISTCMD and MAILCHECK, and the other
# names are listed for the attribute alone (the safe side). Only names
# confirmed against Bash itself are listed.
_ARGS_JSON_INTEGER_VARIABLES = frozenset({
    "BASHPID", "EUID", "HISTCMD", "MAILCHECK", "OPTIND", "PPID", "RANDOM",
    "SECONDS", "SRANDOM", "UID",
})

# The command names that are certain whatever their words hold: builtins and
# one external command that change no shell state, evaluate no string and take
# no variable name as an argument, and the reserved words that close a
# compound command. The list is closed; a name outside it and outside the
# conditional names of _args_json_name_uncertain() is uncertain.
_ARGS_JSON_CERTAIN_NAMES = frozenset({
    "mcp-bridge", "echo", ":", "true", "false", "fi", "done",
})

# The words of a `[[ ]]` command that evaluate an operand as an arithmetic
# expression (`-eq` and the other integer comparisons) or test a variable name
# (`-v`).
_ARGS_JSON_DOUBLE_BRACKET_WORDS = frozenset({
    "-eq", "-ne", "-lt", "-le", "-gt", "-ge", "-v",
})


def _args_json_assignment_target(text):
    """The variable name an assignment word of restored text TEXT assigns to
    (`NAME=value`, `NAME+=value`, `NAME[subscript]=value`), or None when TEXT
    is no assignment word."""
    match = re.match(r"([A-Za-z_][A-Za-z0-9_]*)(?:\[[^\]]*\])?\+?=", text)
    return match.group(1) if match else None


def _args_json_evaluated_target(name):
    """Whether assigning to the variable NAME evaluates the value as an
    arithmetic expression (an integer-attribute variable), or sets the prompt
    Bash expands for every traced command (`PS4`)."""
    return name in _ARGS_JSON_INTEGER_VARIABLES or name == "PS4"


def _args_json_in_array_literal(marked, toks):
    """Whether TOKS, the words of one simple command between two boundaries,
    are the elements written inside the parentheses of a compound assignment:
    the text in front of the first word, blanks aside, is an opening
    parenthesis that touches the `=` (or `+=`) of a variable name (`A=(`,
    `A+=(`, `declare -a A=(`). The elements are data: no word of them is a
    command name. Read from the first word only, so a body written over
    several lines is recognised on its first line, and every other line reads
    as a command (the safe side). A subscript element stays visible to the
    caller, which reads it."""
    span = None
    for tok in toks:
        span = getattr(tok, "span", None)
        break
    if span is None:
        return False
    text = marked.text
    pos = span[0]
    while pos > 0 and text[pos - 1] in " \t\n":
        pos -= 1
    if pos < 2 or text[pos - 1] != "(" or text[pos - 2] != "=":
        return False
    pos -= 2
    if pos > 0 and text[pos - 1] == "+":
        pos -= 1
    end = pos
    while pos > 0 and (
        text[pos - 1] == "_" or (text[pos - 1].isascii() and text[pos - 1].isalnum())
    ):
        pos -= 1
    return pos < end and not text[pos].isdigit()


def _args_json_name_uncertain(marked, name, args):
    """Whether the command named NAME (its restored text), whose words after
    the name are ARGS, may leave the shell state uncertain: the allowlist of
    _args_json_declares_nameref(). A name outside it is uncertain."""
    if name in _ARGS_JSON_CERTAIN_NAMES:
        return False
    if name == "printf":
        return _args_json_printf_uncertain(marked, args)
    if name in ("test", "["):
        for word in args:
            text, ok = _args_json_declaration_word(marked, word)
            if not ok or text == "-v":
                return True
        return False
    if name == "[[":
        # The operators of `[[ ]]` are never expanded, so the restored text of
        # a word decides, whether or not the rest of the word is static.
        return any(
            _args_json_declaration_word(marked, word)[0] in _ARGS_JSON_DOUBLE_BRACKET_WORDS
            for word in args
        )
    if name in ("declare", "local", "typeset"):
        return _args_json_declaration_uncertain(marked, args)
    return True


def _args_json_printf_uncertain(marked, args):
    """Whether `printf` with the words ARGS (after the name) may leave the
    shell state uncertain: the first word is an option (`-v name` assigns to a
    variable; a lone `--` ends the options and is skipped), the format word
    holds a `%n` conversion, or the option-position word or the format word
    cannot be restored. Words after the format are its arguments and are not
    read."""
    if not args:
        return False
    text, ok = _args_json_declaration_word(marked, args[0])
    if ok and text == "--":
        if len(args) < 2:
            return False
        text, ok = _args_json_declaration_word(marked, args[1])
        if not ok:
            return True
    elif not ok or text.startswith("-"):
        return True
    return _args_json_format_has_n_conversion(text)


def _args_json_format_has_n_conversion(text):
    """Whether the printf format TEXT holds a conversion whose conversion
    character is `n`: a `%`, then flags, a width, a precision and length
    modifiers, then `n`. `%%` is a literal percent sign and starts none."""
    pos = text.find("%")
    while pos >= 0:
        pos += 1
        if text.startswith("%", pos):
            pos += 1
        else:
            while pos < len(text) and text[pos] in "-+ #'0123456789.*hlLjzt":
                pos += 1
            if text.startswith("n", pos):
                return True
        pos = text.find("%", pos)
    return False


def _args_json_declaration_uncertain(marked, args):
    """Whether `declare`, `local` or `typeset` with the words ARGS (after the
    name) may leave the shell state uncertain: a word that cannot be restored;
    an option word holding `n` (a nameref) or `i` (the integer attribute); an
    assignment to an integer-attribute variable or `PS4`; or a `[...]`
    subscript in the restored text that is not digits only, `@` or `*` (the
    lexer gives a declaration builtin's argument no subscript region, so the
    subscript is read from the text)."""
    for word in args:
        text, ok = _args_json_declaration_word(marked, word)
        if not ok or re.fullmatch(r"-[A-Za-z]*[ni][A-Za-z]*", text):
            return True
        target = _args_json_assignment_target(text)
        if target is not None and _args_json_evaluated_target(target):
            return True
        # The restored text of a quoted `NAME=(...)` / `NAME+=(...)` (the quotes
        # removed, so the builtin reads it as a compound assignment and expands
        # its content again), whether or not `-a` is given.
        if re.match(r"[A-Za-z_][A-Za-z0-9_]*(?:\[[^\]]*\])?\+?=\(", text):
            return True
        if _args_json_variable_subscript(text, False):
            return True
    return False


def _args_json_variable_subscript(text, leading):
    """Whether the restored text TEXT holds a `[...]` subscript that Bash may
    evaluate as an arithmetic expression. The two cases differ in which
    subscripts are harmless.

    LEADING true: TEXT is the word of an element `[sub]=value` of a compound
    assignment, and only a subscript that starts TEXT counts. It is variable
    unless it is digits only; an `@` or `*` subscript is variable too (Bash
    rejects it as an indexed-array element subscript, so it is the uncertain
    side, as in the expansion-level reading of the same element).

    LEADING false: TEXT is the restored text of a declaration-builtin
    argument, and any subscript in TEXT counts. It is variable unless it is
    digits only, `@` or `*`."""
    if leading:
        match = re.match(r"\[([^\]]*)\]", text)
        return match is not None and not re.fullmatch(r"[0-9]+", match.group(1))
    return any(
        not re.fullmatch(r"[0-9]+|@|\*", sub)
        for sub in re.findall(r"\[([^\]]*)\]", text)
    )


# The words whose appearance in any word of a chunk lifts the notion-pair
# exclusion of the `--args-json` decision (mcp-bridge-function-shadow FR3): the
# prefix of the variable name through which Bash imports a function from the
# environment, and the variable that holds the aliases. A substring match on
# the word's value, quoted or not. They are named here only, and only
# _args_json_shadow_scan() reads them: they are not part of OVERRIDE_BUILTINS,
# OVERRIDE_VARIABLE_NAME, STOP_COMMAND_WORDS or STOP_VARIABLE_NAMES, so the
# override reading, the heredoc data decision and the masking stop do not see
# them.
_ARGS_JSON_SHADOW_ENVIRONMENT_WORDS = ("BASH_FUNC_", "BASH_ALIASES")

# The command names that run a string as code in the current shell, which can
# define a function or an alias of the name `mcp-bridge` out of the hook's
# sight (mcp-bridge-function-shadow FR2, TM-2): the three words of FR2 and the
# three that the nameref reading already counts as leaving the shell state
# unknown (`trap` runs its action string later, `mapfile` and `readarray` run
# the `-C` callback).
_ARGS_JSON_STRING_AS_CODE_WORDS = (
    "eval", "source", ".", "trap", "mapfile", "readarray",
)


def _args_json_runs_string_as_code(marked, toks):
    """Whether the simple command whose tokens are TOKS (a statement's tokens
    between two boundaries, as _args_json_nameref_scan() splits them) has a
    command name that cannot be restored statically
    (_args_json_declaration_word()), or whose restored text is one of
    _ARGS_JSON_STRING_AS_CODE_WORDS. The redirections and the words in front of
    the command name are skipped the way the nameref reading skips them
    (_args_json_command_start()), except that an assignment whose value cannot
    be restored (`VAR=$(cmd)`) is skipped too; a command with no name is not
    one. The `declare -n` rule of the nameref reading is not part of this
    reading. The elements inside the parentheses of a compound assignment
    name no command (_args_json_in_array_literal())."""
    if _args_json_in_array_literal(marked, toks):
        return False
    words, k = _args_json_command_start(marked, toks, True)
    if k >= len(words):
        return False
    name, ok = _args_json_declaration_word(marked, words[k])
    if not ok or name in _ARGS_JSON_STRING_AS_CODE_WORDS:
        return True
    # An unquoted leading `~` at the command name expands to HOME in Bash, so
    # the name cannot be read statically.
    if not getattr(words[k], "quoted", False) and str(words[k]).startswith("~"):
        return True
    # `alias` / `hash` / `enable` reached through `builtin [--]` (the prefix
    # skipping of _args_json_command_start() restores the name).
    return name in OVERRIDE_BUILTINS


def _args_json_static_runs(marked, word):
    """The static runs of WORD, a word of a statement lexed from MARKED (the
    _MarkedText), each restored on its own, in order
    (mcp-bridge-function-shadow FR1, FR3). A static run is a maximal run of
    parts of the word whose characters Bash passes on literally, read from the
    characters the word was written with and the lexer's top-level region
    kinds over them, the way _args_json_declaration_word() reads a word:

    - the content of a single-quote region;
    - the content of a double-quote region that holds no expansion (no `$` and
      no backtick), with its backslash escapes resolved;
    - the content of an ANSI-C quote region that _decode_ansi_c() decodes;
    - unquoted literal characters, a backslash escape kept as the escaped
      character.

    A run ends at every part that is not static or cannot be restored: a
    region of another kind (a command, process, parameter or arithmetic
    expansion, an array subscript), a double-quote or locale-quote region that
    holds an expansion, a locale-quote region, an ANSI-C quote region that
    does not decode, and an unquoted `$` (with the name of a simple
    parameter expansion after it, `$USER`), backtick, `*` or `?`. The word is
    not restorable as a whole then, which is why the runs are read apart:
    `$'BASH\\x5fFUNC_x'"$USER"` has the run `BASH_FUNC_x`, and the double-quote
    part after it ends that run. No run is read for a word that has no span,
    no marked text, no source counterpart for its first character, or a region
    that the word does not hold whole or that is not closed: [] is returned.
    Nothing is evaluated; the only reader of the runs is
    _args_json_shadow_scan()."""
    span = getattr(word, "span", None)
    if marked is None or span is None or getattr(word, "is_operator", False):
        return []
    start, end = span
    text = marked.text
    cr = getattr(word, "trailing_cr", "")
    if cr and text.startswith(cr, end - len(cr)):
        end -= len(cr)
    if end <= start:
        return []
    bounds = _word_source_bounds(marked, start, end)
    if bounds is None:
        return []
    lo, hi = bounds
    source = marked.source
    regions = marked.top_regions
    by_start = {}
    k = max(bisect.bisect_right(marked.top_starts, lo) - 1, 0)
    while k < len(regions) and regions[k].start < hi:
        region = regions[k]
        k += 1
        if region.end <= lo:
            continue
        if region.start < lo or region.end > hi or not region.closed:
            return []
        by_start[region.start] = region
    quote_kinds = {
        "single-quote": 1,
        "double-quote": 1,
        "ansi-c-quote": 2,
        "locale-quote": 2,
    }
    runs = []
    current = []
    pos = lo
    while pos < hi:
        region = by_start.get(pos)
        if region is not None:
            kind = region.kind
            body = None
            if kind == "arithmetic-command":
                # `((expr))` is kept as written, as _args_json_declaration_word()
                # keeps it.
                body = source[pos:region.end]
            elif kind in quote_kinds:
                content = source[pos + quote_kinds[kind]:region.end - 1]
                if kind == "single-quote":
                    body = content
                elif kind == "double-quote":
                    if "$" not in content and "`" not in content:
                        # Bash drops backslash-newline and unescapes \" \\ \$
                        # \` inside double quotes.
                        restored = []
                        i = 0
                        while i < len(content):
                            c = content[i]
                            if (
                                c == "\\"
                                and i + 1 < len(content)
                                and content[i + 1] in '"\\$`\n'
                            ):
                                if content[i + 1] != "\n":
                                    restored.append(content[i + 1])
                                i += 2
                                continue
                            restored.append(c)
                            i += 1
                        body = "".join(restored)
                elif kind == "ansi-c-quote":
                    decoded = _decode_ansi_c(content)
                    if decoded is not None:
                        body = "".join(decoded)
            if body is None:
                if current:
                    runs.append("".join(current))
                    current = []
            else:
                current.append(body)
            pos = max(region.end, pos + 1)
            continue
        ch = source[pos]
        if ch == "\\":
            if pos + 1 >= hi or pos + 1 in by_start:
                if current:
                    runs.append("".join(current))
                    current = []
                pos += 1
                continue
            if source[pos + 1] != "\n":
                current.append(source[pos + 1])
            pos += 2
            continue
        if ch in "$`*?":
            if current:
                runs.append("".join(current))
                current = []
            pos += 1
            if ch == "$" and pos < hi and source[pos].isascii():
                # The name of a simple parameter expansion (`$USER`, `$1`,
                # `$@`) is part of the expansion, not literal text.
                if source[pos].isalpha() or source[pos] == "_":
                    while (
                        pos < hi
                        and source[pos].isascii()
                        and (source[pos].isalnum() or source[pos] == "_")
                    ):
                        pos += 1
                elif source[pos] in "@*#?-$!0123456789":
                    pos += 1
            continue
        current.append(ch)
        pos += 1
    if current:
        runs.append("".join(current))
    return runs


def _args_json_shadow_scan(marked):
    """Whether the text of one chunk, MARKED (its _MarkedText), holds a
    construct that may change what the name `mcp-bridge` runs or leaves the
    shell state unknown (mcp-bridge-function-shadow FR1 to FR3, FR6). Only the
    chunk's own text is read: its enclosing chunks are not
    (_args_json_notion_lifted()), and neither are the bodies of its
    substitutions, which are chunks of their own and stand in this text as
    marker residue. True when any of these holds:

    1. Some statement of the chunk is flagged by _overrides_command_name(): a
       function definition of any name or form, `alias` / `hash` / `enable` as
       the command word, a PATH assignment, a word that holds `BASH_CMDS`. The
       statements are read the way statements() reads them (the same lexing of
       the marked text, the same token preparation, fused closers split,
       redirections taken out, the command position found by _shape_leading()
       with the chunk's own case-pattern state and its tail statements), so a
       construct is at command position here exactly when statements() reads
       it there.
    2. The chunk holds a current-shell substitution, as
       _args_json_has_brace_substitution() reads it (quoted or not, also across
       a line continuation), or its source is a _StrippedWithShellSubstitution
       (a heredoc body of an unquoted delimiter that holds one).
    3. Some simple command of the chunk, split at the same boundaries as
       _args_json_nameref_scan() splits it, has a command name that runs a
       string as code or cannot be read statically
       (_args_json_runs_string_as_code()). The parentheses that the
       conditional reading (_args_json_conditional_step()) counted as a
       pattern's, in a `[[ ]]` conditional it settled (no statement from the
       one holding its opener through the one holding its closer was read
       uncertain), stay inside their simple command
       (_args_json_simple_commands()): the words between them are pattern
       text, no command names. The reading runs over this scan's own lexing
       of the chunk, and takes nothing from _args_json_nameref_scan(). Every
       other statement is split at every parenthesis: one the reading read
       uncertain, every later statement, the statements of a conditional left
       open or abandoned, and the parentheses before a pattern start, before
       the opener and after the closer.
    4. Some word of some statement, a redirection target included, holds one of
       _ARGS_JSON_SHADOW_ENVIRONMENT_WORDS as a substring of its value. The
       match is made on the word's raw text, on its whole restored value when
       the word can be restored statically, and, when it cannot, on each of
       its static runs (_args_json_static_runs(), the static-run match): a
       word that also holds an expansion still lifts the exclusion when the
       statically restorable part of it holds one of those words or
       `BASH_CMDS`, as `$'BASH\\x5fFUNC_x'"$USER"` does.
    5. Fail safe: a chunk without lexer regions, or one any of whose statements
       comes from the parse-failure fallback, reads as true. That covers every
       construct _overrides_command_name_unlexed() reads.

    A function definition, `alias` or `eval` written inside quotes or a
    comment, and one in the body of a data heredoc (which is taken out of the
    chunk's text and never queued), is not at command position of any
    statement, so it matches none of 1 to 3. Items 1 (the `BASH_CMDS` part) and
    4 are substring matches, so they match a quoted word too."""
    if marked is None or getattr(marked, "top_regions", None) is None:
        return True
    if isinstance(marked.source, _StrippedWithShellSubstitution):
        return True
    if _args_json_has_brace_substitution(marked):
        return True
    segments, starts, _operators = _lex_layout(marked, True)
    in_tail = _statements_in_tail(marked, starts, len(segments))
    # The parentheses of a pattern that item 3 keeps inside their simple
    # command, by the index of their statement: the conditional reading runs
    # over this lexing's own tokens, the statements in order, the conditional
    # closed before the first. A statement read uncertain stops the reading,
    # and what is pending for a conditional still open at that point is
    # dropped (as it is for one left open at the end of the chunk): only a
    # conditional whose closer the reading reaches with no statement uncertain
    # hands out its counted parentheses, those of its opening statement
    # through those of the statement holding its closer.
    counted_by_statement = {}
    pending = []
    in_dbracket = False
    after_closer = False
    for index, (seg_toks, lexed, sep) in enumerate(segments):
        if not lexed:
            break
        was_open = in_dbracket
        uncertain, in_dbracket, counted = _args_json_conditional_step(
            marked, seg_toks, _args_json_simple_commands(seg_toks, ()), sep,
            in_dbracket, after_closer,
        )
        if uncertain:
            break
        after_closer = _args_json_continues_after_closer(
            sep, after_closer, was_open, in_dbracket
        )
        if counted:
            pending.append((index, counted))
        if not in_dbracket:
            counted_by_statement.update(pending)
            pending = []
    case_stack = []
    for index, (seg_toks, lexed, sep) in enumerate(segments):
        if not lexed:
            return True
        toks = _strip_unresolved_marks(seg_toks)
        if any(
            word in tok
            for tok in toks
            for word in _ARGS_JSON_SHADOW_ENVIRONMENT_WORDS
        ):
            return True
        # The same substring match on the restored value of a word that can be
        # restored statically (ANSI-C quoting such as `$'BASH\x5fFUNC_x'`).
        for tok in toks:
            if getattr(tok, "is_operator", False):
                continue
            restored, restored_ok = _args_json_declaration_word(marked, tok)
            if restored_ok and any(
                word in restored for word in _ARGS_JSON_SHADOW_ENVIRONMENT_WORDS
            ):
                return True
            if restored_ok and "BASH_CMDS" in restored:
                return True
            # The static-run match: each run of the word that Bash passes on
            # literally, restored on its own, for a word that holds an
            # expansion and so cannot be restored as a whole.
            if not restored_ok:
                for run in _args_json_static_runs(marked, tok):
                    if "BASH_CMDS" in run or any(
                        word in run for word in _ARGS_JSON_SHADOW_ENVIRONMENT_WORDS
                    ):
                        return True
        fused = _split_fused_closer_redirects(toks)
        words_only, _redirects = split_redirects(fused, lexed)
        lead = _shape_leading(words_only, case_stack, in_tail[index])
        shaped_words = _shaped_remainder(words_only, lead)
        if _overrides_command_name(words_only, lead, shaped_words):
            return True
        commands = _args_json_simple_commands(
            seg_toks, counted_by_statement.get(index, ())
        )
        for command in commands:
            if _args_json_runs_string_as_code(marked, command):
                return True
        # The case state that the next statement starts in, as statements()
        # advances it: a statement that ends a case item (`;;`, `;&`, `;|`)
        # turns a "body" frame back to "pattern_first".
        if sep and any(term in sep for term in (";;", ";&", ";|")):
            if case_stack and case_stack[-1] == "body":
                case_stack[-1] = "pattern_first"
        _drop_open_case_pattern(case_stack, sep)
    return False


def _args_json_notion_lifted(marked):
    """Whether the notion-pair exclusion of the `--args-json` decision is
    lifted for a statement lexed from MARKED (the _MarkedText of its chunk;
    mcp-bridge-function-shadow FR4, NFR2): the chunk, or a chunk of its
    enclosing chain up to the command's own chunk, holds a construct that may
    change what the name `mcp-bridge` runs or leaves the shell state unknown
    (_args_json_shadow_scan()), wherever it stands in that chunk, before or
    after the statement. None reads as lifted (the safe side).

    A derived chunk (a command substitution body, a `bash -c` payload, a
    decoded `--args-json` value, ...) records the chunk it was derived from
    (MARKED._outer_marked, set when _queue_args_json_chunks() registers the
    chunk, _ChunkLinks.register()). The chain is walked without recursion, in
    a loop that follows that link, so a deep nest of substitutions never meets
    the recursion limit. The walk stops at the first chunk that has a kept
    answer, at the first chunk whose scan is true, and at the command's own
    chunk (the one that is not derived). A derived chunk with no link reads as
    lifted. A construct in a sibling chunk, which is on no chunk's chain, is
    not counted.

    Computed once per chunk and kept: every chunk the walk visited keeps the
    answer in MARKED._notion_lifted_cache, so the scan runs at most once for
    each chunk of a statements() run. The nameref answer
    (_args_json_nameref_declared()) and its cache are neither read nor
    written."""
    if marked is None:
        return True
    walked = []
    result = False
    node = marked
    while True:
        cached = node._notion_lifted_cache
        if cached is not None:
            result = cached
            break
        walked.append(node)
        if _args_json_shadow_scan(node):
            result = True
            break
        if not node._is_derived:
            break
        node = node._outer_marked
        if node is None:
            result = True
            break
    for visited in walked:
        visited._notion_lifted_cache = result
    return result


def _args_json_strip_redirections(marked, toks):
    """The tokens TOKS of one simple command without its redirections: each
    redirection operator with its target word (split_redirects()), the
    file-descriptor number it takes, and a `{name}` word that the
    Named-descriptor-prefix test (_descriptor_prefix_kind()) marks as the
    prefix of a redirect operator (the variable form of the file descriptor;
    a quoted or escaped word, one a blank separates from the operator and one
    a carriage return ends are ordinary words). What is left is the command's
    words in order, wherever the redirections stood."""
    text = getattr(marked, "text", None)
    kept = [
        tok
        for tok in toks
        if _descriptor_prefix_kind(text, getattr(tok, "span", None)) != "name"
    ]
    return split_redirects(kept, True)[0]


def _args_json_declaration_word(marked, word):
    """(text, restorable) of WORD, a word of a statement lexed from MARKED
    (the _MarkedText): TEXT is the word as Bash passes it on after quote
    removal, read from the characters it was written with and the lexer's
    top-level region kinds over them, not from the token's own value, which has
    lost the quotes. RESTORABLE is False when the word cannot be settled
    statically: it holds an expansion (an unquoted or double-quoted `$` or
    backtick, a substitution, a parameter or arithmetic expansion), an ANSI-C
    quote that does not decode, a region the word does not hold whole or that
    is not closed, or it has no span. A word holding an arithmetic command
    (`((expr))`) is not restorable either, as for every other region that is
    not a quote: the command evaluates an expression. A form Bash may rewrite
    (an unquoted brace pair, an unquoted `*` or `?`, an unquoted bracket pair)
    is not restorable, since brace and pathname expansion can change the
    word's spelling or count. A trailing `\\r` that the lexing took off the
    word is not part of it."""
    value = str(word)
    span = getattr(word, "span", None)
    if marked is None or span is None or getattr(word, "is_operator", False):
        return value, False
    start, end = span
    text = marked.text
    cr = getattr(word, "trailing_cr", "")
    if cr and text.startswith(cr, end - len(cr)):
        end -= len(cr)
    if end <= start:
        return value, False
    bounds = _word_source_bounds(marked, start, end)
    if bounds is None:
        return value, False
    lo, hi = bounds
    source = marked.source
    regions = marked.top_regions
    by_start = {}
    k = max(bisect.bisect_right(marked.top_starts, lo) - 1, 0)
    while k < len(regions) and regions[k].start < hi:
        region = regions[k]
        k += 1
        if region.end <= lo:
            continue
        if region.start < lo or region.end > hi or not region.closed:
            return value, False
        by_start[region.start] = region
    quote_kinds = {
        "single-quote": 1,
        "double-quote": 1,
        "ansi-c-quote": 2,
        "locale-quote": 2,
    }
    restorable = True
    unquoted_marks = set()
    out = []
    pos = lo
    while pos < hi:
        region = by_start.get(pos)
        if region is not None:
            kind = region.kind
            if kind not in quote_kinds:
                return value, False
            skip = quote_kinds[kind]
            body = source[pos + skip:region.end - 1]
            if kind in ("double-quote", "locale-quote"):
                if "$" in body or "`" in body:
                    restorable = False
                # Bash drops backslash-newline and unescapes \" \\ \$ \`
                # inside double quotes.
                restored = []
                i = 0
                while i < len(body):
                    c = body[i]
                    if c == "\\" and i + 1 < len(body) and body[i + 1] in '"\\$`\n':
                        if body[i + 1] != "\n":
                            restored.append(body[i + 1])
                        i += 2
                        continue
                    restored.append(c)
                    i += 1
                body = "".join(restored)
            elif kind == "ansi-c-quote":
                decoded = _decode_ansi_c(body)
                if decoded is None:
                    restorable = False
                else:
                    body = "".join(decoded)
            out.append(body)
            pos = max(region.end, pos + 1)
            continue
        ch = source[pos]
        if ch == "\\":
            if pos + 1 < hi and source[pos + 1] != "\n":
                out.append(source[pos + 1])
            pos += 2
            continue
        prev_idx = pos - 1
        if ch == "~":
            # Bash removes backslash-newline pairs, so skip them when
            # looking for the character before the `~`.
            while (
                prev_idx - 1 >= lo
                and source[prev_idx] == "\n"
                and source[prev_idx - 1] == "\\"
            ):
                prev_idx -= 2
        if ch in "$`*?":
            restorable = False
        elif ch == "~" and (prev_idx < lo or source[prev_idx] in "=:"):
            # Tilde expansion: a word-initial unquoted `~`, or one right
            # after `=` or `:`, expands to a value (OLDPWD, PWD, a home
            # directory) that is not settled statically.
            restorable = False
        elif ch in "{}[]":
            unquoted_marks.add(ch)
        out.append(ch)
        pos += 1
    # Bash rewrites a word with an unquoted brace pair or bracket pair
    # (brace and pathname expansion), so such a word is not restorable. A
    # lone `[`, `[[`, `]`, `]]`, `{` or `}` word is no pair and stays so.
    if {"{", "}"} <= unquoted_marks or {"[", "]"} <= unquoted_marks:
        restorable = False
    return "".join(out), restorable


def _args_json_single_word_certain(marked, word):
    """Whether Bash always passes WORD -- a word of a statement lexed from
    MARKED (the _MarkedText) -- as exactly one argument
    (args-json-quoting-bypass FR1, NFR6). True only for a word that is certain;
    False for everything else, and for anything this reading cannot settle: a
    word without a span or without MARKED, one that holds marker residue, a
    quote region the word does not hold whole, an unclosed region. This is the
    only place the judgment is made; the word readers are not used, since the
    reading here must not move with how they treat `$`
    (_read_double_quoted(), _read_static_word() and _read_word_as_written()
    are not called).

    The word is read from the characters it was written with in MARKED and the
    lexer's top-level region kinds over them, left to right:

    - A single-quote region, an ANSI-C quote region (whether or not
      _decode_ansi_c() decodes it) and unquoted literal characters, a
      backslash escape included, are certain.
    - A double-quote region is certain unless its content holds an `@`-form
      array expansion: `$@`, or a `${...}` whose content holds `@` (which
      covers `${name[@]...}` and `${!prefix@}`). A command substitution or a
      parameter expansion inside the double quotes (`"$(cat comment.json)"`,
      `"$SID"`) is certain, unless the command declares a nameref
      (`declare -n`, `local -n`, `typeset -n`), in which case a `$` inside
      the double quotes is not certain. A locale quote region is checked the
      same way.
    - Any other top-level region kind (a command, process, parameter or
      arithmetic expansion, an array subscript) is not certain.
    - An unquoted `$` that does not open an ANSI-C or locale quote, and an
      unquoted backtick, are not certain.
    - An unquoted brace pair, an unquoted glob character (`*`, `?`), an
      unquoted bracket pair, an extended-glob form (an unquoted `+`, `@` or `!`
      that ends the word directly before a `(`) and an unquoted `~` as the
      first character are not certain."""
    span = getattr(word, "span", None)
    if marked is None or span is None or getattr(word, "is_operator", False):
        return False
    start, end = span
    text = marked.text
    cr = getattr(word, "trailing_cr", "")
    if cr and text.startswith(cr, end - len(cr)):
        end -= len(cr)  # bash passes the CR on; the reading disregards it
    if end <= start:
        return False
    bounds = _word_source_bounds(marked, start, end)
    if bounds is None:
        return False  # its first character is a substitution's residue
    lo, hi = bounds
    source = marked.source
    if any(
        mark in source[lo:hi] for mark in (UNRESOLVED_MARK, QUOTED_MARK, _MARK_TERMINATOR)
    ):
        return False
    regions = marked.top_regions
    by_start = {}
    k = max(bisect.bisect_right(marked.top_starts, lo) - 1, 0)
    while k < len(regions) and regions[k].start < hi:
        region = regions[k]
        k += 1
        if region.end <= lo:
            continue
        if region.start < lo or region.end > hi or not region.closed:
            return False
        by_start[region.start] = region

    def holds_array_form(body):
        """Whether BODY, the content of a double-quote or locale-quote
        region as written, holds an unescaped `$@`, a `${...}` with an `@`
        in its content, or an indirect `${!...}` expansion, nested ones
        included (its word count is not settled; line continuations after
        `${` are skipped) (a `${` nests only with another `${`; one that is never
        closed cannot be settled and counts as holding one)."""
        i, size = 0, len(body)

        def after_continuations(k):
            # Bash drops backslash-newline pairs before reading further.
            while body.startswith("\\\n", k):
                k += 2
            return k

        while i < size:
            ch = body[i]
            if ch == "\\":
                i += 2
                continue
            if ch == "$":
                k = after_continuations(i + 1)
                if k >= size:
                    i += 1
                    continue
                nxt = body[k]
                if nxt == "@":
                    return True
                if nxt == "{":
                    if body.startswith("!", after_continuations(k + 1)):
                        return True  # indirect expansion: the word count is open
                    depth, j = 1, k + 1
                    while j < size and depth:
                        c = body[j]
                        if c == "\\":
                            j += 2
                            continue
                        if c == "$":
                            m = after_continuations(j + 1)
                            if body.startswith("{", m):
                                if body.startswith("!", after_continuations(m + 1)):
                                    return True  # nested indirect expansion
                                depth += 1
                                j = m + 1
                                continue
                        if c == "@":
                            return True
                        if c == "}":
                            depth -= 1
                        j += 1
                    if depth:
                        return True
                    i = j
                    continue
            i += 1
        return False

    # A `declare -n` / `local -n` / `typeset -n` in the command can make a
    # variable a nameref to an array (`R='A[@]'`), so `"$R"` may expand to
    # several words.
    nameref_declared = _args_json_nameref_declared(marked)
    opened = {"[": False, "{": False}
    leading = True  # no character of the word has been read yet
    last_bare = None  # the last character read, when it stands unquoted
    pos = lo
    while pos < hi:
        region = by_start.get(pos)
        if region is not None:
            if region.kind == "single-quote":
                opener, closer, skip = "'", "'", 1
            elif region.kind == "double-quote":
                opener, closer, skip = '"', '"', 1
            elif region.kind == "ansi-c-quote":
                opener, closer, skip = "$'", "'", 2
            elif region.kind == "locale-quote":
                opener, closer, skip = '$"', '"', 2
            else:
                return False
            if not source.startswith(opener, pos) or source[region.end - 1] != closer:
                return False
            if region.kind in ("double-quote", "locale-quote"):
                body_text = source[pos + skip:region.end - 1]
                if holds_array_form(body_text):
                    return False
                if nameref_declared and "$" in body_text:
                    return False  # a nameref may make the expansion an array
            leading = False
            last_bare = None
            pos = region.end
            continue
        ch = source[pos]
        if ch == "\\":
            if pos + 1 >= hi or pos + 1 in by_start:
                return False
            if source[pos + 1] != "\n":
                leading = False
            last_bare = None
            pos += 2
            continue
        if ch in "$`*?":
            return False
        if ch == "~" and leading:
            return False
        if ch in "[{":
            opened[ch] = True
        elif ch in "]}" and opened["[" if ch == "]" else "{"]:
            return False
        leading = False
        last_bare = ch
        pos += 1
    return not (last_bare is not None and last_bare in "+@!" and text[end:end + 1] == "(")


def _mcp_bridge_args_json_chunks(shaped_words, marked):
    """The `--args-json` decision for one statement (mcp-bridge-args-json-exec-
    guard FR1 to FR8, FR11): whether it is an `mcp-bridge run` statement with
    `--args-json` values to decode, and what _queue_args_json_chunks() queues
    for the ordinary re-scan when it is. SHAPED_WORDS are the words of a
    statement that statements() yielded from a lexed segment (after statement
    shaping), MARKED the _MarkedText it was lexed from. Nothing is evaluated,
    executed or read, and no token, no marked text and no state of statements()
    changes. The result is an ArgsJsonResult:

    - VALUES: for each `--args-json` value, in order, that is static and
      decodes to a JSON object: the word it is anchored at, the candidate
      bodies found in its decoded strings (FR4) and its top-level `command`
      strings (FR5), each list in document order. A decoded `command` string
      takes no count from MAX_SHELL_PAYLOAD_EXPANSIONS (A4); the scan budget
      alone bounds it (FR7).
    - CHARGE: the scan cost of those values (FR7): for each, its rebuilt
      length, one per JSON value visited and the length of each string
      searched.
    - OVERRUN: some value nests deeper than MAX_ARGS_JSON_DEPTH, or fails the
      decoder for a reason other than a JSON syntax error (D3).
    - UNRESTORABLE: a word the step read is static but its quoting cannot be
      restored (FR11, D5).

    No values, no charge and no flag is "nothing to do": the statement is not a
    target, its options determine the notion pair and
    `_args_json_notion_lifted()` answers false, or it is one of the forms of O2
    below.

    Per statement, in order:

    1. Target (FR1): the command word that head() returns over SHAPED_WORDS is
       exactly `mcp-bridge` and carries no substitution flag, and the first
       word after it is exactly `run`. A statement in which `mcp-bridge run` is
       only text inside another command's argument has another command word.
       One more reading applies only to a lifted notion pair
       (mcp-bridge-function-shadow FR1, FR5, FR7). When the command word is
       not exactly `mcp-bridge`, it is read by _read_static_word(), and the
       statement goes on only when the statically restored command word has
       the basename `mcp-bridge` (`$'mcp-bridge'`, `$'\\x6dcp-bridge'`), the
       next word is `run`, _args_json_notion_pair() answers true and
       _args_json_notion_lifted() answers true; it then goes on to step 3 like
       a lifted notion statement whose command word is plainly `mcp-bridge`.
       In every other case the statement is nothing to do: a pair other than
       the notion pair, a notion pair that is not lifted, a command word that
       is not static or cannot be restored (it sets no Unrestorable flag), or
       another basename.
       The same applies to the notion statements of a `bash -c` payload that
       head() does not reach because `env` is written as a path
       (`/usr/bin/env`), has a lone `-` after its options, or has an
       assignment whose `=` is written in ANSI-C quoting
       (_args_json_env_payload_values()): a lifted notion statement of such a
       payload queues what a lifted notion statement queues, anchored at the
       payload word, and nothing else of the payload is queued. Nothing in
       this paragraph changes the decision for another pair or any check other
       than the notion-pair path.
    2. Notion pair (FR2): the canonical reading (_args_json_notion_pair()) that
       determines the `--mcp notion` / `--tool notion-create-comment` pair
       makes the statement nothing to do, and sets no Unrestorable flag,
       unless _args_json_notion_lifted() answers true: the lift, which holds
       when the statement's chunk, or a chunk that encloses it, has a
       construct that may change what the name `mcp-bridge` runs or leaves the
       shell state unknown (a function definition, `alias`, `PATH`,
       `BASH_FUNC_`, `eval` and the like; mcp-bridge-function-shadow FR1 to
       FR5). A lifted statement goes on to step 3 like every other pair. The
       reading takes the next word of a flag as its value whatever it holds,
       but it determines the pair only when the `--format`, `--session` and
       `--args-json` value words are single-word-certain
       (_args_json_single_word_certain(): Bash always passes the word as
       exactly one argument); a statement for which it does not goes on to
       step 3. Only this reading excludes a statement, and only while the lift
       answers false; it is not widened.
    3. Flag reading (FR3, FR6, FR11): every other statement is read left to
       right the way mcp-bridge reads its options; the first word after `run`
       is in flag position. A word in flag position is read by
       _read_static_word() (step 4): Not static makes the statement nothing to
       do, except an `=`-form word whose plain unquoted name part is a known
       value-taking name and whose value part is the non-static one (for
       example `--session="$SID"`, `--args-json="$X"`): that value alone is
       skipped and the reading goes on. Unrestorable sets Unrestorable and ends the reading with no value
       inspected, and otherwise its restored text is used, so a quoted or
       backslashed flag word reads as the plain one. The restored text `--`
       ends the flag sequence, and so does a word that does not begin with `-`
       (a positional word) and a word whose restored text is shorter than two
       characters (the empty text, a lone `-`), which is a positional word too.
       The `--args-json` values read before the end are inspected; the words
       after it are not read as flags. One or two leading dashes are removed,
       and the rest is split at its first `=` into a name and an inline value.
       The names `mcp`, `tool`, `args-json`, `format` and `session` take the
       inline value, or else the next word, whatever it holds (a value-taking
       flag with neither makes the statement nothing to do); the word after a
       value word is in flag position. The name `dry-run` takes no value. Any
       other name makes the statement nothing to do. The first stop decides.
       The values of `--mcp`, `--tool`, `--format` and `--session` are not
       examined. No `--args-json` makes the statement nothing to do.
    4. Word outcomes (D5): _read_static_word() gives a word one of three
       outcomes. Not static: it holds an element of FR6 (1) (a substitution, a
       parameter or arithmetic expansion, an unquoted `$` or backtick that
       starts an expansion, an unquoted glob, brace or tilde form, residue of a
       real substitution). Unrestorable: it holds none of those, and its
       quoting still cannot be restored (an ANSI-C quote that _decode_ansi_c()
       gives no result for, a locale quote, a `$`, one or more line
       continuations (a backslash and a newline), and a character that starts
       an expansion, which Bash reads as the expansion). Static: the
       characters Bash passes on (a single-quote region is its content, a
       double-quote region has its backslash escapes resolved, an ANSI-C quote
       is decoded, a backslash outside quotes keeps the next character, a `$`
       before a non-ASCII character is a literal `$`).
    5. Values (FR3): every `--args-json` value is handled on its own, in
       order. A value word of its own is read by _read_static_word(): Not
       static skips that value, Unrestorable skips it and sets Unrestorable,
       Static is the value. An inline value is the text after the first `=` of
       the restored flag word, anchored at that flag word.
    6. Nesting bound (D3): one pass over the value, outside JSON strings,
       counts `[` and `{` up and `]` and `}` down; a depth above
       MAX_ARGS_JSON_DEPTH sets Overrun for that value, before the decoder
       runs.
    7. Decode (FR4, D3): the value is decoded as standard JSON with the
       standard library's decoder, keeping every key/value pair of each object
       in source order, duplicates included. The decoder's own acceptance is
       not narrowed. A JSON syntax error skips the value; any other decoder
       failure sets Overrun. A decoded top level that is not an object skips
       the value.
    8. Walk (FR4, FR5): an iterative walk (_walk_args_json()) collects the
       candidate bodies of every string value at every depth and the top-level
       `command` strings, duplicates included.

    Out of scope (FR8; stated with the same scope in the out-of-scope
    declaration of extract_shell_payload_anchored() and in the labels of the
    cases that pin them). Neither form is sent to ask; each keeps the verdict it
    has without this step:

    - O1: a command written as plain text, without a substitution, in a key
      other than the top-level `command` (for example the `input` of
      desktop-commander's `interact_with_process`), or in a `command` key below
      the top level. Only the candidate search applies there.
    - O2: the FR6 forms, which keep the raw-string verdict:
        1. an `--args-json` value word that is not static, set by a
           substitution, a variable expansion or the like (a substitution Bash
           itself runs is still re-scanned);
        2. a word in flag position that is not static in the same sense;
        8. a value word of the mcp, tool, format or session flag, or the
           value part after the `=` of a flag word, that Bash expansion turns
           into a word count other than one, shifting where mcp-bridge reads
           flags and values so that a later args-json value is hidden (the
           flag reading reads words as written, and the form keeps its current
           verdict without the decoded-value inspection and is not sent to
           ask);
        3. an unknown flag;
        4. a value-taking flag with no value word;
        5. no `--args-json`;
        6. a value that does not decode as JSON;
        7. a decoded value whose top level is not an object.
    """
    if marked is None:
        return _ARGS_JSON_NOTHING
    name, args = head(shaped_words)
    if name != "mcp-bridge":
        # The notion-path readings of step 1: the statically restored command
        # word, and a `bash -c` payload that head() does not reach through
        # `env`. Nothing here applies to a pair other than the notion pair.
        if name is None:
            return _ARGS_JSON_NOTHING
        words = _args_json_lifted_notion_words(shaped_words, marked, name, args)
        if words is not None:
            return _args_json_read_values(marked, words)
        return _args_json_env_payload_values(shaped_words, marked, args)
    if not args:
        return _ARGS_JSON_NOTHING
    command_word = shaped_words[len(shaped_words) - len(args) - 1]
    run_word = args[0]
    for word in (command_word, run_word):
        if getattr(word, "unresolved", False) or getattr(word, "substitution_only", False):
            return _ARGS_JSON_NOTHING
    run_outcome, run_text = _read_static_word(marked, run_word)
    if run_outcome == WORD_NOT_STATIC:
        return _ARGS_JSON_NOTHING
    if run_outcome == WORD_UNRESTORABLE:
        return _ARGS_JSON_UNRESTORABLE
    if run_text != "run":
        return _ARGS_JSON_NOTHING
    words = args[1:]
    if _args_json_notion_pair(marked, words) and not _args_json_notion_lifted(marked):
        return _ARGS_JSON_NOTHING
    return _args_json_read_values(marked, words)


def _args_json_read_values(marked, words):
    """Steps 3 to 8 of _mcp_bridge_args_json_chunks(): the flag reading over
    WORDS, the words after `run` of a statement lexed from MARKED (the
    _MarkedText), and the inspection of every static `--args-json` value it
    finds, as an ArgsJsonResult. The decision decides which statements get
    here; this reads the options of one of them, the first stop deciding.
    """
    # The flag reading (FR3, D2): the first stop decides.
    value_words = []  # (anchor word, inline value text or None) per `--args-json`
    k = 0
    while k < len(words):
        outcome, flag = _read_static_word(marked, words[k])
        if outcome == WORD_NOT_STATIC:
            # An `=`-form flag word whose name part is a plain known
            # value-taking name and whose value part is not static: only that
            # value is skipped (FR6 (1)); the values of the other names are
            # not examined. Any other non-static flag word is FR6 (2).
            prefix_name = _flag_equals_prefix_name(marked, words[k])
            if prefix_name not in _MCP_RUN_VALUE_NAMES:
                return _ARGS_JSON_NOTHING
            k += 1
            continue
        if outcome == WORD_UNRESTORABLE:
            return _ARGS_JSON_UNRESTORABLE
        # The flag sequence ends at `--`, at a word that does not begin with
        # `-`, and at a restored text shorter than two characters (the empty
        # text, a lone `-`): each is a positional word (D2 step 2).
        if flag == "--" or len(flag) < 2 or not flag.startswith("-"):
            break
        rest = flag[2:] if flag.startswith("--") else flag[1:]
        flag_name, equals, inline = rest.partition("=")
        if flag_name == "dry-run":
            k += 1
            continue
        if flag_name not in _MCP_RUN_VALUE_NAMES:
            return _ARGS_JSON_NOTHING
        if equals:
            anchor_word, inline_value = words[k], inline
            k += 1
        else:
            if k + 1 >= len(words):
                return _ARGS_JSON_NOTHING
            anchor_word, inline_value = words[k + 1], None
            k += 2
        if flag_name == "args-json":
            value_words.append((anchor_word, inline_value))
    values = []
    charge = 0
    overrun = False
    unrestorable = False
    for anchor_word, value in value_words:
        if value is None:
            outcome, value = _read_static_word(marked, anchor_word)
            if outcome == WORD_UNRESTORABLE:
                unrestorable = True
            if outcome != WORD_STATIC:
                continue
        if _json_nesting_exceeds(value, MAX_ARGS_JSON_DEPTH):
            overrun = True
            continue
        try:
            decoded = json.loads(value, object_pairs_hook=_JsonObject)
        except json.JSONDecodeError:
            continue
        except Exception:
            # Whatever else the decoder refuses (an integer past the interpreter's
            # digit limit, a recursion or memory failure) is a value that only
            # this decoder fails on: not an FR6 form (TM-3).
            overrun = True
            continue
        if not isinstance(decoded, _JsonObject):
            continue
        visited, searched, bodies, commands = _walk_args_json(decoded)
        charge += len(value) + visited + searched
        values.append(ArgsJsonValue(anchor_word, tuple(bodies), tuple(commands)))
    return ArgsJsonResult(tuple(values), charge, overrun, unrestorable)


def _args_json_lifted_notion_words(shaped_words, marked, name, args):
    """The words after `run` of the statement SHAPED_WORDS (lexed from MARKED,
    the _MarkedText of its chunk) when it is a lifted notion `mcp-bridge run`
    statement, else None (mcp-bridge-function-shadow FR1, FR5, FR7). NAME and
    ARGS are what head() returned over SHAPED_WORDS: the command word's
    basename and the words after it. This is the target and notion-pair
    reading of the notion path only, which never takes a statement of another
    pair:

    - the command word is exactly `mcp-bridge`, or it is read by
      _read_static_word() and its statically restored text has the basename
      `mcp-bridge` (an ANSI-C quoted `$'mcp-bridge'`, `$'\\x6dcp-bridge'`,
      `$'/usr/local/bin/mcp-bridge'`);
    - neither the command word nor the next word carries a substitution flag,
      and the next word is `run` as _read_static_word() restores it;
    - _args_json_notion_pair() answers true for the words after it, and
      _args_json_notion_lifted() answers true (asked only after the pair
      predicate).

    A command word or a `run` word that is not static, or that cannot be
    restored, gives None and sets no Unrestorable flag: no command gets a new
    `ask` from this reading."""
    if not args:
        return None
    command_word = shaped_words[len(shaped_words) - len(args) - 1]
    run_word = args[0]
    for word in (command_word, run_word):
        if getattr(word, "unresolved", False) or getattr(word, "substitution_only", False):
            return None
    if name != "mcp-bridge":
        outcome, text = _read_static_word(marked, command_word)
        if outcome != WORD_STATIC or os.path.basename(text) != "mcp-bridge":
            return None
    outcome, text = _read_static_word(marked, run_word)
    if outcome != WORD_STATIC or text != "run":
        return None
    words = args[1:]
    if not _args_json_notion_pair(marked, words) or not _args_json_notion_lifted(marked):
        return None
    return words


def _args_json_env_child_index(marked, words, head_index):
    """The index in WORDS of the child command of the `env` the statement runs,
    read statically, or None (mcp-bridge-function-shadow FR3, FR4, FR5). WORDS
    are the words of one statement lexed from MARKED (the _MarkedText of its
    chunk) before statement shaping (_args_json_statement_words()), which
    still hold a leading `env` and its options; HEAD_INDEX is the index in
    WORDS of the command word head() returns over the shaped statement.

    This reader is used only by the `--args-json` decision, for notion-pair
    statements (_args_json_env_payload_values()); head() does not use it.
    head(), _skip_assignments_and_wrappers(), _deferral_head() and the
    shell-payload extraction read `env` as before, and so does every check
    other than the notion-pair path.

    1. Name: the first word at or before HEAD_INDEX whose statically
       restored text (_read_static_word()) has the basename `env` -- `env`,
       `/usr/bin/env` -- is env. No such word: None.
    2. Options: env's options are read the way the skip loop of head() reads
       them. `--` ends them and is consumed, and the value-taking options of
       env (WRAPPER_VALUE_FLAGS) take their value. A lone `-` also ends them
       and is consumed (the skip loop leaves it as the command word).
    3. Assignments: after the options, every word whose statically restored
       text holds `=` is an assignment operand, whatever the name holds (the
       skip loop sees only a `=` written as such, so an ANSI-C `=` ends its
       reading). A word that cannot be restored statically ends the
       assignments.
    4. The first word after that is the child command: its index, or None
       when no word is left."""
    size = len(words)
    env_at = None
    for i in range(min(head_index, size - 1) + 1):
        outcome, text = _read_static_word(marked, words[i])
        if outcome == WORD_STATIC and os.path.basename(text) == "env":
            env_at = i
            break
    if env_at is None:
        return None
    value_flags = WRAPPER_VALUE_FLAGS["env"]
    k = env_at + 1
    while k < size:
        option = str(words[k])
        if option in ("--", "-"):
            k += 1
            break
        if not option.startswith("-"):
            break
        k += 1
        if option in value_flags:
            k += 1
    while k < size:
        outcome, text = _read_static_word(marked, words[k])
        if outcome != WORD_STATIC or "=" not in text:
            break
        k += 1
    return k if k < size else None


def _args_json_payload_chunk(payload, outer_marked):
    """The derived chunk of PAYLOAD (the text of a `bash -c` payload as Bash
    passes it on) as a _MarkedText, or None when it cannot be lexed within the
    lexer's bounds. It is built the way statements() builds the chunk of a
    queued payload (heredocs taken out, top-level substitutions marked), and
    it records OUTER_MARKED, the _MarkedText of the chunk the statement that
    runs the payload sits in, as the chunk it was derived from, so the chain
    of _args_json_notion_lifted() reaches the words around the payload. It is
    read by the `--args-json` decision only and is never queued."""
    try:
        chunk, _heredocs, _omap = _strip_heredocs_mapped(
            payload, lex_shell(payload, "shell")
        )
        spans, parent_of, _unmatched, _opaque, _containing = scan_structure(
            chunk, mode="shell", honor_single_quotes=False
        )
        marked = _mark_substitutions(chunk, _top_level_spans(spans, parent_of), 0)
    except LexBudgetExceeded:
        return None
    marked._is_derived = True
    marked._outer_marked = outer_marked
    return marked


def _args_json_chunk_statements(marked):
    """The shaped words of each lexed statement of MARKED (the _MarkedText of
    one chunk), in order, read the way statements() reads them: the same
    lexing of the marked text, fused closers split, redirections taken out,
    the command position found by _shape_leading() with the chunk's own
    case-pattern state and its tail statements, as _args_json_shadow_scan()
    reads them. A statement from the parse-failure fallback is left out."""
    segments, starts, _operators = _lex_layout(marked, True)
    in_tail = _statements_in_tail(marked, starts, len(segments))
    case_stack = []
    for index, (seg_toks, lexed, sep) in enumerate(segments):
        if lexed:
            toks = _strip_unresolved_marks(seg_toks)
            fused = _split_fused_closer_redirects(toks)
            words_only, _redirects = split_redirects(fused, lexed)
            lead = _shape_leading(words_only, case_stack, in_tail[index])
            yield _shaped_remainder(words_only, lead)
        if sep and any(term in sep for term in (";;", ";&", ";|")):
            if case_stack and case_stack[-1] == "body":
                case_stack[-1] = "pattern_first"
        _drop_open_case_pattern(case_stack, sep)


def _args_json_statement_words(marked, word):
    """The words of the lexed statement of MARKED (the _MarkedText of a
    chunk) that holds WORD, before statement shaping: redirections taken out,
    but the grouping syntax, the assignments and the wrappers that
    _shape_leading() skips still in front, or None when WORD is no word of a
    lexed statement of the chunk. WORD is found by its span, so it may be a
    word of the shaped remainder of the statement, which no longer holds those
    leading words. The table is built once per chunk, on the first question
    asked of it, from one lexing of the chunk (_lex_layout()), and kept on the
    chunk (MARKED._statement_words)."""
    span = getattr(word, "span", None)
    if marked is None or span is None:
        return None
    table = marked._statement_words
    if table is None:
        table = {}
        segments, _starts, _operators = _lex_layout(marked, True)
        for seg_toks, lexed, _sep in segments:
            if not lexed:
                continue
            fused = _split_fused_closer_redirects(_strip_unresolved_marks(seg_toks))
            words_only, _redirects = split_redirects(fused, lexed)
            for member in words_only:
                member_span = getattr(member, "span", None)
                if member_span is not None:
                    table.setdefault(member_span, words_only)
        marked._statement_words = table
    return table.get(span)


def _args_json_has_dash_c(marked, words):
    """Whether some word of WORDS other than the last is `-c` as written, or
    an ANSI-C quoted word that is `-c` once restored: the cheap condition
    under which _args_json_env_payload_values() looks at the statement
    further."""
    for word in words[:-1]:
        text = str(word)
        if text == "-c":
            return True
        if "$'" in text and _read_static_word(marked, word) == (WORD_STATIC, "-c"):
            return True
    return False


# What one reading of the payload of the env route finds of one lifted notion
# statement: the scan charge of its `--args-json` values and the candidate
# bodies and decoded `command` strings of all of them, in order.
_EnvBodyEntry = collections.namedtuple("_EnvBodyEntry", ["charge", "bodies", "commands"])
# One reading of the payload under one extglob setting: its _EnvBodyEntry per
# lifted notion statement, and whether it raised Overrun / Unrestorable.
# Unrestorable comes from the tail rule (_args_json_env_tail_unrestorable())
# or from a lifted notion statement (_args_json_read_values()); the tail rule
# changes neither the entries nor Overrun. A reading whose chunk was not built
# (a step of the chunk build after the payload's map failed) has no entries and
# no Overrun, and still carries the rule's answer on that map
# (env-route-unreadable-heredoc-ask FR1, FR2).
_EnvBodyReading = collections.namedtuple(
    "_EnvBodyReading", ["entries", "overrun", "unrestorable"]
)

# What the tail rule looks for in the unread tail of a payload once the line
# continuations (backslash-newline pairs) are removed from it: condition (b),
# the two-character openers of an ANSI-C quote and of a locale quote, in the
# tail as it stands; then, after the characters of _ENV_TAIL_QUOTE_CHARS are
# removed from it, condition (a), the word.
_ENV_TAIL_QUOTE_OPENERS = ("$'", '$"')
_ENV_TAIL_WORD = "mcp-bridge"
_ENV_TAIL_QUOTE_CHARS = ("'", '"', "\\")


def _args_json_env_tail_unrestorable(payload, lex_map):
    """The tail rule of the env route (env-route-unreadable-heredoc-ask FR1):
    whether the `bash -c` payload PAYLOAD is unrestorable because a
    here-document delimiter word of it cannot be read and what the lexer left
    unread holds the `mcp-bridge` word, `$'` or `$"`, each as it is once the
    line continuations are removed.

    LEX_MAP is the map lex_shell() returned for PAYLOAD in shell mode under
    the extglob setting in force, the map the payload's chunk was built from
    (_args_json_payload_chunk()). The answer is true exactly when
    LEX_MAP.unreadable is set and the TAIL meets one of two conditions. TAIL
    is the raw text of PAYLOAD from LEX_MAP.tail_start to its end; an absent
    tail start, which does not occur when `unreadable` is set, reads as the
    start of PAYLOAD. JOINED is TAIL with every backslash-newline pair (line
    continuation) removed, and nothing else removed.

    (b) JOINED contains the two characters `$'` or the two characters `$"`.
        A backslash between the `$` and the quote character still separates
        them (`$\\"` is no locale quote), and a line continuation does not.
    (a) Otherwise, with every `'`, `"` and `\\` character removed from
        JOINED, the text contains `mcp-bridge`. The order is fixed: the
        continuations first, then the quote and backslash characters.

    No expansion is evaluated, so a name that becomes `mcp-bridge` only after
    expansion (`${a}cp-bridge`, `$(printf ...)`) does not match, and the text
    before the tail start is never examined. The rule lexes nothing, reads no
    module state and raises no flag; its cost is linear in the length of
    TAIL."""
    if not lex_map.unreadable:
        return False
    start = lex_map.tail_start
    joined = payload[0 if start is None else start:].replace("\\\n", "")
    for opener in _ENV_TAIL_QUOTE_OPENERS:
        if opener in joined:
            return True
    for char in _ENV_TAIL_QUOTE_CHARS:
        joined = joined.replace(char, "")
    return _ENV_TAIL_WORD in joined


def _args_json_env_body_reading(payload, marked):
    """One reading of PAYLOAD, the text of the `bash -c` payload
    _args_json_env_payload_values() found, as an _EnvBodyReading, under the
    extglob setting in force (_lex_extglob). MARKED is the _MarkedText of the
    chunk the statement that runs the payload sits in.

    1. The payload's map is obtained through the lexer call the chunk build
       makes (the payload text, shell mode, the setting in force). A payload
       that cannot be lexed within the lexer's bounds (the call raises
       LexBudgetExceeded, LexUnmatchedSubscript included) gives a reading with
       nothing in it, and the tail rule is not evaluated.
    2. The tail rule (_args_json_env_tail_unrestorable()) is evaluated on that
       map. Its answer is the starting value of the reading's Unrestorable
       (env-route-unreadable-heredoc-ask FR1, FR2).
    3. The payload chunk is built (_args_json_payload_chunk()); the lexer's
       cache returns the map of step 1 inside it, so the payload is not lexed
       again. When a later step of the build fails (it answers None), the
       reading has no entries and no Overrun, and keeps the rule's answer.
    4. For each statement of the payload that
       _args_json_lifted_notion_words() takes, the options are read as for any
       lifted notion statement (_args_json_read_values()); their Unrestorable
       is ORed into the reading's.

    The tail rule changes neither the entries nor Overrun. It runs before the
    statements are read, so a LexBudgetExceeded raised by
    _args_json_chunk_statements() propagates unchanged."""
    try:
        lex_map = lex_shell(payload, "shell")
    except LexBudgetExceeded:
        return _EnvBodyReading((), False, False)
    unrestorable = _args_json_env_tail_unrestorable(payload, lex_map)
    chunk = _args_json_payload_chunk(payload, marked)
    if chunk is None:
        return _EnvBodyReading((), False, unrestorable)
    entries = []
    overrun = False
    for inner in _args_json_chunk_statements(chunk):
        inner_name, inner_args = head(inner)
        if inner_name is None:
            continue
        inner_words = _args_json_lifted_notion_words(inner, chunk, inner_name, inner_args)
        if inner_words is None:
            continue
        result = _args_json_read_values(chunk, inner_words)
        overrun = overrun or result.overrun
        unrestorable = unrestorable or result.unrestorable
        bodies = []
        commands = []
        for value in result.values:
            bodies.extend(value.bodies)
            commands.extend(value.commands)
        if result.charge or bodies or commands:
            entries.append(_EnvBodyEntry(result.charge, tuple(bodies), tuple(commands)))
    return _EnvBodyReading(tuple(entries), overrun, unrestorable)


def _args_json_env_body_readings(payload, marked):
    """The readings (_args_json_env_body_reading()) the env route makes of
    PAYLOAD, as a list: the first under the extglob setting in force, and, when
    some lexer result returned during it reported an extended-pattern
    parenthesis (LexMap.ext_met, seen as the module flag _lex_extglob_met),
    a second under the opposite setting, so a notion pair that only one of the
    two settings shows is not missed (env-route-lex-flag-isolation FR3).

    Whatever the readings do to `_lex_unreadable_met`, `_lex_extglob_met` and
    `_lex_extglob` is undone before this returns: the three are put back to
    the values they had at entry, never to a fixed value, on a normal return
    and when an exception (LexBudgetExceeded) propagates, which it does
    unchanged (FR1, FR2). The flags the lexing of the rest of the command
    raised stay raised for run(); those the payload's own lexing raises do not
    reach it."""
    global _lex_unreadable_met, _lex_extglob_met, _lex_extglob
    entry_unreadable = _lex_unreadable_met
    entry_met = _lex_extglob_met
    entry_extglob = _lex_extglob
    readings = []
    try:
        # The flag is clear while the first reading runs, so that what is left
        # of it afterwards says whether that reading met a parenthesis.
        _lex_extglob_met = False
        readings.append(_args_json_env_body_reading(payload, marked))
        if _lex_extglob_met:
            _lex_extglob = not entry_extglob
            readings.append(_args_json_env_body_reading(payload, marked))
    finally:
        _lex_extglob = entry_extglob
        _lex_extglob_met = entry_met
        _lex_unreadable_met = entry_unreadable
    return readings


def _args_json_env_combine(payload_word, readings):
    """The ArgsJsonResult of the READINGS (_args_json_env_body_readings()) of
    one payload, whose word is PAYLOAD_WORD: one ArgsJsonValue anchored at the
    payload word holding the candidate bodies and decoded `command` strings of
    the readings that count, with the scan charge and the Overrun and
    Unrestorable flags.

    Overrun and Unrestorable are set when either reading set them (TM-4),
    whatever became of its values; Overrun keeps its meaning when only one
    reading raised it (env-route-partial-overrun-check D3). Which readings
    count depends on how many overran:

    - none: the union of the readings is returned, each value once (FR4). A
      string a reading returned that an earlier reading already returned is
      left out of the value; duplicates inside one reading stay, as in a
      single reading. A notion statement's entry that equals one an earlier
      reading found (the same statement read under both settings), or all of
      whose strings an earlier reading returned, is charged once, not again.
    - every returned reading (two of two, or the single one): none counts, and
      the result carries no value and no charge, as nothing is queued.
    - exactly one of two (the one-sided overrun): the in-limit reading alone
      counts, with every item of the overrun reading dropped, those that fit
      the limit individually included (D1). Its items and its charge are
      computed by the rule above over that reading alone, so the overrun
      reading takes no part in the comparison and the order of the two
      readings changes nothing. The result sets IN_LIMIT, which lets
      _queue_args_json_chunks() queue those items although Overrun is raised.
    """
    overrun = any(reading.overrun for reading in readings)
    unrestorable = any(reading.unrestorable for reading in readings)
    counted = readings
    if overrun:
        counted = [reading for reading in readings if not reading.overrun]
    bodies = []
    commands = []
    charge = 0
    earlier = []
    earlier_bodies = set()
    earlier_commands = set()
    for reading in counted:
        unmatched = list(earlier)
        for entry in reading.entries:
            if entry in unmatched:
                unmatched.remove(entry)
                continue
            if (
                (entry.bodies or entry.commands)
                and all(body in earlier_bodies for body in entry.bodies)
                and all(command in earlier_commands for command in entry.commands)
            ):
                continue
            charge += entry.charge
            bodies.extend(body for body in entry.bodies if body not in earlier_bodies)
            commands.extend(
                command for command in entry.commands if command not in earlier_commands
            )
        for entry in reading.entries:
            earlier.append(entry)
            earlier_bodies.update(entry.bodies)
            earlier_commands.update(entry.commands)
    values = ()
    if bodies or commands:
        values = (ArgsJsonValue(payload_word, tuple(bodies), tuple(commands)),)
    return ArgsJsonResult(
        values, charge, overrun, unrestorable, overrun and bool(counted)
    )


def _args_json_env_payload_values(shaped_words, marked, args):
    """The notion-path env reading of the `--args-json` decision
    (mcp-bridge-function-shadow FR3, FR4, FR5, FR7), for a statement whose
    command word head() returned is not `mcp-bridge`: the `bash -c` payload of
    a statement that runs a shell through `env` in a form head() misreads --
    `/usr/bin/env`, a lone `-` after env's options, an assignment whose `=` is
    written in ANSI-C quoting -- as an ArgsJsonResult. ARGS are the words
    after the command word head() returned.

    Statement shaping has taken a leading `env` and its options off
    SHAPED_WORDS, so the reader works on the statement's words before
    shaping (_args_json_statement_words()). The child command is read by
    _args_json_env_child_index(). The reading applies only when that child
    differs from the command word head() returned (a statement head() reads
    right keeps the payload extraction of statements()) and is a shell
    (SHELL_WORDS, by its statically restored text) with a `-c` followed by a
    payload in a single static word, the payload the shell-payload extraction
    would take if it had read that child. The payload is read as a derived
    chunk whose enclosing chunk is the statement's own chunk
    (_args_json_payload_chunk()). For each statement of it that
    _args_json_lifted_notion_words() takes -- a lifted notion `mcp-bridge run`
    statement -- the options are read as for any lifted notion statement
    (_args_json_read_values()), and the decoded `command` strings and the
    candidate bodies found are returned as one ArgsJsonValue anchored at the
    payload word; the charge, Overrun and Unrestorable of those readings are
    added to the result.

    Nothing is queued for any other statement of the payload, for a notion
    statement that is not lifted, or for a payload that is not a single static
    word: they keep the verdict they had before this reading. The payload
    itself is not queued, so no check but the notion-pair path sees it.

    The reading of the payload (_args_json_env_body_readings()) is confined to
    this route (env-route-lex-flag-isolation): it leaves
    `_lex_unreadable_met`, `_lex_extglob_met` and `_lex_extglob` as it found
    them, on every exit, and a payload that holds an extended-pattern
    parenthesis is read under both extglob settings, the notion pairs of
    either reading being checked (_args_json_env_combine()). When exactly one
    of the two readings overruns, the result carries the in-limit reading's
    items beside the reported overrun, and _queue_args_json_chunks() queues
    them (env-route-partial-overrun-check); an overrun of every returned
    reading carries none. What the route reads records no extglob unit:
    statements() stays the only caller of _note_extglob_units().

    The one way an unreadable here-document delimiter in the payload reaches
    the decision is the tail rule (_args_json_env_tail_unrestorable();
    env-route-unreadable-heredoc-ask FR1, FR2): when the delimiter word of a
    here-document in the payload cannot be read and the unread tail, with its
    line continuations removed, holds the `mcp-bridge` word, `$'` or `$"`, the
    reading is unrestorable, and the result's Unrestorable flag becomes the
    `args-json-unrestorable` ask (ARGS_JSON_UNRESTORABLE_ASK). It is set when
    either reading's tail rule answers true, also when a step of the chunk
    build after the payload's map failed. A payload whose map cannot be
    obtained is read as nothing, as before. The flag the lexer raises for such
    a delimiter (_lex_unreadable_met) still does not leave the route."""
    if not _args_json_has_dash_c(marked, shaped_words):
        return _ARGS_JSON_NOTHING
    head_word = shaped_words[len(shaped_words) - len(args) - 1]
    words = _args_json_statement_words(marked, head_word)
    if words is None:
        return _ARGS_JSON_NOTHING
    head_span = getattr(head_word, "span", None)
    head_index = None
    for i, word in enumerate(words):
        if getattr(word, "span", None) == head_span:
            head_index = i
            break
    if head_index is None:
        return _ARGS_JSON_NOTHING
    child = _args_json_env_child_index(marked, words, head_index)
    if child is None or child == head_index:
        return _ARGS_JSON_NOTHING
    outcome, text = _read_static_word(marked, words[child])
    if outcome != WORD_STATIC or os.path.basename(text) not in SHELL_WORDS:
        return _ARGS_JSON_NOTHING
    rest = words[child + 1:]
    payload_word = None
    for k, word in enumerate(rest):
        outcome, text = _read_static_word(marked, word)
        if (text if outcome == WORD_STATIC else str(word)) == "-c":
            if k + 1 < len(rest):
                payload_word = rest[k + 1]
            break
    if payload_word is None:
        return _ARGS_JSON_NOTHING
    outcome, payload = _read_static_word(marked, payload_word)
    if outcome != WORD_STATIC or not payload.strip():
        return _ARGS_JSON_NOTHING
    return _args_json_env_combine(
        payload_word, _args_json_env_body_readings(payload, marked)
    )


# The scan-budget `ask` (reason id, reason text): the static analysis would
# cost far more than the input is long, either because statements() queued too
# much text (its own relative cap) or because lex_shell() could not settle the
# text within its linear work bound (LexBudgetExceeded,
# destructive-guard-unified-lexer D4).
SCAN_BUDGET_ASK = (
    "scan-budget-exceeded",
    "入れ子/積み上げの構造が深く、静的解析の走査量が入力長に対して"
    "過大になったため打ち切った。安全側で確認を挟む。",
)

# The `ask` (reason id, reason text) for an `mcp-bridge run` `--args-json`
# value word or flag-position word that holds no non-static element but whose
# quoting cannot be restored statically (mcp-bridge-args-json-exec-guard FR11,
# D5): an ANSI-C quote the decoder gives no result for, a locale quote, a `$`,
# one or more line continuations (a backslash and a newline), and a character
# that starts an expansion (args-json-quoting-bypass FR3). One more cause is
# the tail rule of the env route: a `bash -c` payload whose here-document
# delimiter word cannot be read and whose unread tail holds the `mcp-bridge`
# word, `$'` or `$"` once its line continuations are removed
# (_args_json_env_tail_unrestorable(); env-route-unreadable-heredoc-ask FR1,
# FR2). The `--args-json`
# step holds it in the _DeferredAsks record and statements() settles it once
# the queue is drained; the scan-budget ask outranks it (D6).
ARGS_JSON_UNRESTORABLE_ASK = (
    "args-json-unrestorable",
    "mcp-bridge run の --args-json の値、またはフラグの語の引用を静的に"
    "復元できないため、中身を検査できない。安全側で確認を挟む。",
)

# The `ask` for an array subscript whose matching `]` is not found before the
# end of the input (LexUnmatchedSubscript, P14): bash keeps reading for the
# `]`, so the line boundaries it would use cannot be placed statically.
UNMATCHED_SUBSCRIPT_ASK = (
    "unmatched-subscript",
    "配列の添字の `]` が入力の終わりまでに見つからない。bash は `]` が来るまで"
    "続きの行を読み続けるため、行の境界を静的に決められない。安全側で確認を挟む。",
)


def lex_unsettled_ask(exc):
    """The (reason id, reason text) of the `ask` for a text lex_shell() could
    not settle: the unmatched-subscript one for an unmatched subscript, the
    scan-budget one for everything else. main() takes it as the early-stop
    `ask` when such an exception ends the statement scan."""
    if isinstance(exc, LexUnmatchedSubscript):
        return UNMATCHED_SUBSCRIPT_ASK
    return SCAN_BUDGET_ASK


def ask_scan_budget_exceeded():
    """Emit the scan-budget `ask` (SCAN_BUDGET_ASK) through decide() and stop.
    Never an `allow`: under claude-batch decide() demotes the `ask` to
    `deny`. main() does not call this for an early stop: the scan-budget
    overrun that statements() detects ends the scan and is handed to main()
    as the early-stop `ask`, which the resolution step weighs against the rm
    decisions and the held asks before it is emitted. This function is the
    answer for a caller that has no such step: statements() without an
    EARLY_STOP list, and ask_lex_unsettled()."""
    decide("ask", *SCAN_BUDGET_ASK)


def ask_unmatched_subscript():
    """Emit the unmatched-subscript `ask` (UNMATCHED_SUBSCRIPT_ASK) through
    decide() and stop. Never an `allow`; under claude-batch decide() demotes
    the `ask` to `deny`. Like ask_scan_budget_exceeded(), this is the answer
    of a caller with no resolution step; main() takes the same `ask` as its
    early-stop `ask` (lex_unsettled_ask())."""
    decide("ask", *UNMATCHED_SUBSCRIPT_ASK)


def ask_unreadable_heredoc_delimiter():
    """Emit the `ask` decision for a here-document operator whose delimiter
    word lex_shell() cannot read (LexMap.unreadable, P16): bash takes a body
    for the operator and skips its lines up to the delimiter line, so the
    lines it skips cannot be placed statically. Never an `allow`; under
    claude-batch decide() demotes the `ask` to `deny`."""
    decide(
        "ask",
        "unreadable-heredoc-delimiter",
        "ヒアドキュメントの区切り語を読み取れない。bash が読み飛ばす本文の行を"
        "静的に決められず、後続の行のどれを bash が実行するか確定できない。"
        "安全側で確認を挟む。",
    )


def ask_lex_unsettled(exc):
    """The `ask` decision for a text lex_shell() could not settle: its own
    for an unmatched subscript, the scan-budget one for everything else
    (lex_unsettled_ask()). Emitted at once: _judge_under() uses it for a
    LexBudgetExceeded that escapes main() from outside the statement loop,
    where no rm decision or held `ask` is being kept."""
    decide("ask", *lex_unsettled_ask(exc))


class _ChunkLinks:
    """The chunks one statements() run has met, kept for the nameref answer of
    a chunk (_args_json_nameref_declared()), which walks from a derived chunk
    to the chunk it was derived from, up to the command's own chunk
    (args-json-quoting-bypass FR1, NFR6). statements() records no derivation:
    the `--args-json` collaborator, which it calls with each chunk's marked
    text, registers the chunk here.

    BY_ANCHOR maps the origin-position prefix of each chunk registered so far
    (the ANCHOR statements() gives the collaborator; the command's own chunk
    has the empty one) to its _MarkedText, the chunk registered last for equal
    anchors. LAST is the chunk registered last: the statements of one chunk
    are handed over one after the other, so a later statement of it finds it
    there."""

    __slots__ = ("by_anchor", "last")

    def __init__(self):
        self.by_anchor = {}
        self.last = None

    def register(self, marked_chunk, anchor):
        """Register MARKED_CHUNK, the _MarkedText of the chunk being processed
        (None registers nothing), under ANCHOR, once: the call for a later
        statement of the chunk registered last does nothing. It sets, before
        the nameref answer of the chunk is first asked for:

        - the derivation link. A chunk with a non-empty anchor is derived
          (_is_derived), and is linked (_outer_marked) to the registered chunk
          with the longest anchor that is a proper prefix of its own: the
          anchor of a derived chunk extends the anchor of the chunk it was
          derived from, so the chain reaches that chunk and the command's own
          chunk. When several registered chunks qualify, or the refined
          anchor of a substitution body points into a payload derived from the
          true parent, the chain may name a chunk below the true parent; it
          still reaches the true parent and counts more chunks than the true
          chain, which is the safe side. A derived chunk with no registered
          prefix keeps no link, which the chain walk reads as "declared".
        - the heredoc result. A chunk whose source is a
          _StrippedWithShellSubstitution (a removed unquoted-delimiter heredoc
          body held a current-shell substitution or an expansion that
          re-evaluates a value in the current shell) reads as "may hold a
          nameref"."""
        if marked_chunk is None or marked_chunk is self.last:
            return
        self.last = marked_chunk
        if anchor:
            marked_chunk._is_derived = True
            for end in range(len(anchor) - 1, -1, -1):
                parent = self.by_anchor.get(anchor[:end])
                if parent is not None:
                    marked_chunk._outer_marked = parent
                    break
        if isinstance(marked_chunk.source, _StrippedWithShellSubstitution):
            marked_chunk._nameref_declared_cache = True
        self.by_anchor[anchor] = marked_chunk


class _ScanState:
    """The relative scan-cost state of one statements() run (TM-5): SCANNED is
    the running total of the text scanned so far, BUDGET the cap on it
    (statements() sets it from the length of the command). The `--args-json`
    step's collaborator adds its charge to SCANNED, or leaves SCANNED unchanged
    when the charge does not fit (mcp-bridge-args-json-exec-guard D3, NFR5).
    LINKS is the run's _ChunkLinks, which the collaborator registers each
    chunk in (the derivation links of the nameref answer)."""

    __slots__ = ("scanned", "budget", "links")

    def __init__(self, budget):
        self.scanned = 0
        self.budget = budget
        self.links = _ChunkLinks()


class _DeferredAsks:
    """The asks one statements() run holds until its queue is drained
    (mcp-bridge-args-json-exec-guard NFR5, D6): at most the scan-budget ask
    (SCAN_BUDGET_ASK; held for an `--args-json` Overrun or a charge that does
    not fit, FR7, and for a payload the used-up payload counter left unqueued,
    FR12, D7) and the `--args-json` unrestorable ask
    (ARGS_JSON_UNRESTORABLE_ASK; FR11).

    statements() settles the record once, after the queue is drained
    (settle()): with an early-stop list the strongest held ask -- the
    scan-budget ask, then the unrestorable ask -- is appended to it, for main()
    to weigh against what the statements already earned (a deny found
    anywhere wins over every ask); with no list it is emitted through decide();
    an empty record does nothing. An ordinary scan-budget overrun that ends the
    scan early keeps its present behaviour (statements() returns with the
    scan-budget ask), and the record is then not settled.

    ARGS_JSON_STOPPED says the `--args-json` step itself has held the
    scan-budget ask (D3): from then on the step does nothing for the rest of
    the run. A scan-budget ask held for a payload does not set it."""

    __slots__ = ("scan_budget", "unrestorable", "args_json_stopped")

    def __init__(self):
        self.scan_budget = False
        self.unrestorable = False
        self.args_json_stopped = False

    def hold_scan_budget(self):
        """Hold the scan-budget ask."""
        self.scan_budget = True

    def hold_unrestorable(self):
        """Hold the `--args-json` unrestorable ask."""
        self.unrestorable = True

    def stop_args_json(self):
        """Hold the scan-budget ask for the `--args-json` step and stop the
        step for the rest of the run."""
        self.scan_budget = True
        self.args_json_stopped = True

    def strongest(self):
        """The (reason id, reason text) of the strongest held ask, or None."""
        if self.scan_budget:
            return SCAN_BUDGET_ASK
        if self.unrestorable:
            return ARGS_JSON_UNRESTORABLE_ASK
        return None

    def settle(self, early_stop):
        """Hand the strongest held ask over: appended to EARLY_STOP when it is
        a list, else emitted through decide(). Nothing when none is held."""
        ask = self.strongest()
        if ask is None:
            return
        if early_stop is None:
            decide("ask", *ask)
            return
        early_stop.append(ask)


def _queue_args_json_chunks(
    shaped_words, marked_chunk, tokens, lexed, anchor, seg_index, derived_mark,
    pending, scan, asks,
):
    """The bookkeeping of the `--args-json` step, outside statements()
    (mcp-bridge-args-json-exec-guard NFR5, FR5, FR7, FR11): it asks
    _mcp_bridge_args_json_chunks() for its decision once and does everything
    statements() would otherwise do inline for it. statements() calls it once
    for each statement it yields, after the statement's own payload extraction.

    SHAPED_WORDS and MARKED_CHUNK are the arguments of the decision. TOKENS are
    the statement's tokens as written, LEXED says the statement was lexed (not
    the parse-failure fallback), ANCHOR is the chunk's origin-position prefix,
    SEG_INDEX the statement's index in the chunk, DERIVED_MARK the Python-body
    mark a chunk derived from this one carries. PENDING is the run's queue,
    SCAN its _ScanState (scanned total and budget) and ASKS its _DeferredAsks
    record.

    Before step 1 it registers MARKED_CHUNK in the run's chunk record
    (SCAN.links, _ChunkLinks.register()): once for each chunk, at the first of
    its statements the collaborator is called for, whatever LEXED says and
    before the early return of step 1, so a chunk that holds statements is
    never skipped by the chain a derived chunk walks. The registration sets the
    chunk's derivation link and its heredoc result for the nameref answer
    (_args_json_nameref_declared()), which the decision asks for after it. It
    queues nothing and changes nothing that steps 1 to 4 queue, charge or hold.

    1. A statement from the parse-failure fallback, and any statement once this
       step has held the scan-budget ask in the run, are left alone.
    2. On Overrun, or when the charge would take the scanned total past the
       budget, the scanned total is left unchanged, nothing of the statement is
       queued, and the scan-budget ask is held (D3). The queue already filled
       is processed within the bounds as they stand; the ask is settled after
       it is drained (D6). One result goes on to step 3 although Overrun is
       raised: the env route's one-sided overrun (IN_LIMIT, set by
       _args_json_env_combine() when exactly one of its two readings
       overran), whose VALUES and CHARGE are those of the in-limit reading
       alone, when that charge fits the budget. Its scan-budget ask is still
       held and the `--args-json` step still stops for the rest of the run, as
       for any Overrun, and a `deny` the queued items earn wins over the held
       ask when it is settled (env-route-partial-overrun-check D2). Any other
       overrun, the env route's included when every returned reading overran,
       queues nothing.
    3. Otherwise the charge is added to the scanned total, and every candidate
       body is queued like a substitution body and every `command` string like
       a `-c` payload. Neither takes a count from MAX_SHELL_PAYLOAD_EXPANSIONS
       (D7); a `command` string is charged to the scan budget when it is popped
       like every chunk. Each entry is anchored at its value's word: the
       anchor, the statement index, the index of that word in TOKENS and an
       ordinal that keeps the entries of one word in document order (bodies
       first, then `command` strings), with the chunk's derived Python-body mark
       and no substitution index. A value that queues nothing gets no index.
       For one that queues something, the index of its word comes from a map
       from token span to the index of the first token with that span
       (_args_json_span_index()); the map is built at most once per call, when
       the first value whose word has a span is reached. A word without a
       span, or whose span is not in the map, is found by _token_index().
    4. On Unrestorable the `args-json-unrestorable` ask is held, whatever 2 or
       3 did (FR11).

    It never emits a decision and never ends the scan."""
    scan.links.register(marked_chunk, anchor)
    if not lexed or asks.args_json_stopped:
        return
    result = _mcp_bridge_args_json_chunks(shaped_words, marked_chunk)
    if result.unrestorable:
        asks.hold_unrestorable()
    fits = scan.scanned + result.charge <= scan.budget
    if result.overrun or not fits:
        asks.stop_args_json()
        # Only the env route's one-sided overrun (IN_LIMIT) goes on, and only
        # when the in-limit charge fits the budget (env-route-partial-overrun-
        # check D2, D3).
        if not (result.in_limit and fits):
            return
    scan.scanned += result.charge
    span_index = None
    for value in result.values:
        if not value.bodies and not value.commands:
            continue
        span = getattr(value.word, "span", None)
        token_index = None
        if span is not None:
            if span_index is None:
                span_index = _args_json_span_index(tokens)
            token_index = span_index.get(span)
        if token_index is None:
            token_index = _token_index(tokens, value.word)
        word_step = (seg_index, token_index)
        ordinal = 0
        for body in value.bodies:
            ordinal += 1
            pending.append(
                (body, anchor + (word_step + (ordinal,),), None, derived_mark)
            )
        for command_string in value.commands:
            ordinal += 1
            pending.append(
                (command_string, anchor + (word_step + (ordinal,),), None, derived_mark)
            )


def statements(command, unsettled=None, early_stop=None):
    """Yield (text, tokens, lexed, shaped_words, redirects, origin) per
    command segment, substitution bodies included -- but for the bodies of
    the single-quote candidates that _single_quote_skip_spans() names
    (destructive-guard-false-deny FR2: the data argument of one static
    `mcp-bridge run` command whose options determine the `--mcp notion` /
    `--tool notion-create-comment` pair -- its `--args-json` value -- or of
    one static `printf '%s\\n'` command, which is the whole command string).
    The options determine the pair only in the canonical flag sequence
    (mcp-bridge-exec-tool-rescan FR1); every other `mcp-bridge run` command,
    and every form outside that sequence, has its candidates re-scanned. The
    marking still covers those candidates; only their re-scan is skipped (see
    the queueing loop below).

    UNSETTLED (a list, or None) says what happens to a chunk derived from the
    command -- a substitution body, an unclosed command form's content, a
    here-document body, a payload -- whose subscript never closes
    (LexUnmatchedSubscript): with None it ends the scan, as it does for the
    command itself; with a list the chunk is left out, the exception is
    appended to the list, and the other chunks are read all the same. A
    backtick substitution ends at its next backtick whatever it holds, so a
    subscript can be left open inside one while the command around it reads
    fine: the caller then judges everything that could be read, and asks only
    when nothing in it is a `deny` (main()).

    EARLY_STOP (a list, or None) says what happens when the relative scan
    budget below runs out, either as a chunk is taken off the queue or after
    the statements of a chunk that holds unclosed command forms: with None the
    scan-budget `ask` is emitted at once (ask_scan_budget_exceeded()); with a
    list the scan simply ends -- no further statement is yielded -- and the
    scan-budget `ask` (SCAN_BUDGET_ASK) is appended to it, for the caller to
    weigh against what the statements already yielded earned (main(): the
    early stop of destructive-guard-mixed-rm-precedence). Either way, the
    statements yielded before the overrun were yielded in full.

    Besides that early stop, a run that ends normally may hand over one held
    ask. The run-local record _DeferredAsks holds at most two: the scan-budget
    `ask` (SCAN_BUDGET_ASK), held for the decoded-value step's Overrun or a
    charge that does not fit, and for a payload left unqueued because the
    MAX_SHELL_PAYLOAD_EXPANSIONS counter is used up (FR12); and the
    `args-json-unrestorable` `ask` (ARGS_JSON_UNRESTORABLE_ASK), held for a
    word of an `mcp-bridge run` statement whose quoting cannot be restored
    statically (FR11). The record is settled once, after the queue is
    drained, and hands over the strongest held ask, the scan-budget `ask`
    before the `args-json-unrestorable` `ask`: with an EARLY_STOP list it is
    appended to that list, with None it is emitted through decide(); an empty
    record does nothing. A `deny` found in the scan still wins over it in
    main() (D6). When an ordinary overrun ends the scan early (above), the
    record is not settled.

    The statement loop below also inspects the decoded `--args-json` value of
    every `mcp-bridge run` statement other than the notion pair, in every
    chunk (mcp-bridge-args-json-exec-guard FR1 to FR7). This is separate from
    the skip above, which concerns raw-string candidates only: whatever the
    skip names, the decoded value of the notion pair is left uninspected only
    while `_args_json_notion_lifted()` answers false, and is inspected like
    every other pair's when an override or shell-state construct stands in its
    chunk or an enclosing chunk (mcp-bridge-function-shadow FR1 to FR5). The
    loop calls
    _queue_args_json_chunks() once per statement it yields from a lexed
    segment, next to the `-c` / `eval` / here-string payload extraction; that
    collaborator asks _mcp_bridge_args_json_chunks() for the decision and
    does the queueing and the bookkeeping. Every static `--args-json` value of
    the statement is inspected, whatever the destination (the `--mcp`,
    `--tool`, `--format` and `--session` values are not examined). A
    statement in one of the forms that _mcp_bridge_args_json_chunks() does not
    inspect keeps the raw-string verdict (FR6). The inspection queues two
    kinds of chunk, each list in document order: the candidate bodies found in
    every decoded string value (FR4), queued like any other substitution
    body, and the top-level `command` strings (FR5), queued like shell
    payloads. The `command` strings take no count from
    MAX_SHELL_PAYLOAD_EXPANSIONS, which counts the `-c` / `eval` /
    here-string payloads only; the candidate bodies, like any substitution
    body, take from no counter. Both are bounded by the relative scan budget
    below (FR5, D7), and each is charged when it is popped, like every chunk.
    Rebuilding the value, decoding it and walking the result are charged to
    that budget too (FR7), which is counted apart from the payload counter.
    The step's charge is added to the scanned total only when it fits. Nesting
    deeper than MAX_ARGS_JSON_DEPTH, a decoder failure other than a JSON
    syntax error (an Overrun), and a charge that does not fit leave the
    scanned total unchanged and queue nothing of the statement (FR7, D3); the
    scan-budget `ask` is held instead (settled as the paragraph above says).
    The one exception is the env route's one-sided overrun, where exactly one
    of the two extglob readings of a `bash -c` payload overran: the
    in-limit reading's bodies and `command` strings are queued as well, when
    their charge fits, and the held `ask` still waits behind any `deny` they
    earn (env-route-partial-overrun-check). A JSON syntax error is no
    overrun, and the statement keeps the raw-string verdict.

    The payload counter MAX_SHELL_PAYLOAD_EXPANSIONS is spent in a fixed order
    (destructive-guard-multi-herestring FR5). A base-derived payload is a `-c`
    payload, an eval payload, the first here-string candidate of a segment, or
    any payload found while re-scanning a base-derived payload; an
    additional-derived payload is the additional here-string candidate of a
    segment (the body of the last stdin here-string), or any payload found
    while re-scanning an additional-derived payload. Base-derived payloads are
    queued and counted in the same order, and with the same counts, as when no
    segment has an additional candidate. An additional candidate takes no
    count while any base-derived payload of the command remains to be found or
    counted: it is parked when it is found, and queued only once the queue
    holds nothing else, in the order the candidates were found, each taking
    one count from what is left; with the counter used up it is not queued and
    the scan-budget ask is held, settled as above. So an additional candidate
    never takes a count a base-derived payload needs, and a `deny` the hook
    gave through a base-derived payload is not turned into the scan-budget
    `ask` by it. A blank candidate takes no count and holds no ask.

    The text is the tokens rejoined, so quoting is already resolved by the
    time the regex-based checks see it. LEXED is lex_segments()'s per-segment
    parse-success flag — False only on the parse-failure fallback, where
    token provenance is unavailable.

    ORIGIN (destructive-guard-rm-reason-positions) is the statement's origin
    position information: an (anchor, statement index) pair, which
    token_position() turns into the origin position of any token of the
    statement — a tuple whose order, across statements of every chunk, is
    the order the tokens have when the original command string is read left
    to right. Chunks are scanned in a stack order unrelated to that, so the
    caller sorts by origin position rather than by arrival. The anchor of a
    derived chunk is the position it was derived from in the chunk it came
    out of: a substitution body, at the substitution's own opening (refined
    to where the substitution sits inside the payload when it was written
    inside a `-c` / eval / here-string payload); a payload, at the payload
    word; a candidate body or a top-level `command` string of a decoded
    `--args-json` value (mcp-bridge-args-json-exec-guard), at the
    `--args-json` value word of the `mcp-bridge run` statement it was decoded
    from (for the `=` form, the flag word, which carries the value); a
    heredoc body queued whole, at the start of the body (after
    everything on the operator's line, before anything after the delimiter
    line — not at the operator); a substitution extracted from an unquoted
    heredoc body, at its offset inside that body's start. A chunk lexed
    through the parse-failure fallback gets positions from the fallback's
    own statement and token order.

    SHAPED_WORDS (task0001 D1, reshaped by task0004 postcondition 6) is
    TOKENS with every redirect operator/target (and any leading fd digit)
    pulled out FIRST, then every grouping/compound-construct token at
    command position removed from what is left — see _shape_leading()'s
    docstring for the full vocabulary and CASE_STACK's semantics — and any
    remaining bare `)` operator token dropped (task0001 FR3: a closer is
    never counted among a command's arguments). REDIRECTS is the flat
    [digit?, operator, target, ...] list split_redirects() pulled out;
    every per-statement check reads it for write-target extraction instead
    of re-deriving it from SHAPED_WORDS. Pulling redirects out BEFORE the
    grouping/wrapper scan runs — rather than after, on the scan's own
    output, as before this task — is what lets a redirect sitting between
    a wrapper and that wrapper's own options or command word (`sudo
    2>/dev/null -u root rm -rf ...`) stop neither: with the redirect still
    inline, the wrapper's own option-skip loop met the redirect's leading
    fd digit immediately after the wrapper name, read it as looking like a
    command word, and stopped there — misreading the wrapper's OWN flag
    (`-u`) as the command. SHAPED_WORDS is `[]` for a statement that
    consists entirely of grouping syntax (no command here).

    TOKENS itself (the second yielded value) is UNCHANGED by this: it is
    still exactly what lexing/mark-stripping produced, so main()'s
    deferral computation (strip_grouping_prefix()/_deferral_head()/
    matches_target_shape()) keeps working from it precisely as before —
    only the destructive checks (check_rm(), check_git(), check_file_
    destruction(), check_external(), check_permissions(), check_self_
    modification(), and the substitution-headed route) read SHAPED_WORDS/
    REDIRECTS. CASE_STACK is reset to `[]` at the start of each chunk below
    (never carried across a substitution body, here-doc body, or
    `-c`/eval/here-string payload boundary — task0001 "the same command
    string or payload"), and a statement's own trailing separator flips a
    "body" frame to "pattern_first" when it contains `;;`, `;&`, or `;|`
    (`ends_case_item` below, task0004 postcondition 2 — `;;&` already
    contains `;;` as a substring, so it needs no separate test), so a case
    construct's pattern/body alternation survives across the terminator-
    separated statements of one chunk. This flip is evaluated for EVERY
    statement lex_segments() yields, including one with zero tokens
    (task0004 postcondition 2: "A statement with no tokens of its own
    still has its separator evaluated for case state") — a standalone
    `;;`/`;&`/`;|` line, with nothing else on it, is exactly such a
    statement, and skipping the flip for it left the NEXT statement's case
    state one step behind. Shaping (and this flip) is only ever applied
    when LEXED is True — grouping/closer recognition needs the
    `.is_operator`/`.quoted` provenance the parse-failure fallback does not
    have; on that path, SHAPED_WORDS/REDIRECTS instead come from
    _shape_fallback() (task0004 postcondition 7), a text-only, provenance-
    free approximation of the same stripping.

    The shell-payload extraction below runs on the SHAPED marked/quoted-
    marked parallels — statements()'s own MARKED/QUOTED_MARKED token
    sequences (still carrying raw UNRESOLVED_MARK/QUOTED_MARK residue),
    put through the SAME fused-closer-split/redirect-separation/LEAD-slice
    as the canonical SHAPED_WORDS above (_shape_parallel(), task0004
    postcondition 1) — rather than on the raw, unshaped sequences (as
    before this task). Extracting from the unshaped sequence meant a
    `-c`/eval/here-string invocation sitting behind grouping (`(bash -c
    'rm -rf ...')`) was never recognised: head()'s own skip has no grouping
    awareness, so the word it found there was the grouping token itself
    (`(`), never `bash`. Extracting from the marked-but-unstripped-of-
    markers tokens (rather than the flag-converted ones) is unchanged from
    before this task — converting residue into the per-token
    `.unresolved`/`.substitution_only` flags erases the substitution's
    textual trace from the token TEXT (the whole point of
    _strip_unresolved_marks()); extracting a `-c`/`eval`/here-string
    payload AFTER that conversion means the string pushed back onto
    PENDING for re-scanning no longer contains any trace of the
    substitution that used to sit in it, so the re-scanned statement's own
    marking pass has nothing left to find — a bare `bash -c 'rm -rf
    $(mktemp -d)'` used to re-scan as a targetless `rm -rf`, the exact
    zero-target hole this closes. Extracting from the marked-but-unstripped
    tokens instead means the marker character itself survives into the
    payload string, so the re-scan's OWN _mark_substitutions()/
    _strip_unresolved_marks() pass (run fresh, once, when that string is
    popped off PENDING) reproduces the same flag it would for the
    identical text written directly — the marker is plain, inert token
    content until then, so this cannot double-convert or nest
    (idempotent: each pass converts what it introduces, not what a previous
    pass already resolved). The tokens handed to the checks below (via
    `yield`) are still the flag-converted ones, unchanged from before this
    task.

    task0001 FR4: alongside the ordinary marked segments, this also lexes
    the SAME chunk through _mark_quoted_substitutions() — identical
    segment/token shape, differing only in which marker character sits at
    a substitution's position (see QUOTED_MARK) — and hands the
    corresponding quoted-marked segment to extract_shell_payload() so it
    can tell a quoted payload-position substitution from an unquoted one.
    Segment counts are expected to match (both lexings split the same
    underlying text on the same non-marker characters); a caller-side
    length check in extract_shell_payload() itself covers the case where
    they do not.

    task0002 FR11: CHUNK_SUBS below is the ordered list of every
    substitution match's raw body text seen so far across THIS statements()
    call — ALL_SUBS, appended to (never rebuilt) once per chunk from the
    same finditer() pass that already feeds PENDING, its results kept
    instead of discarded. _mark_substitutions() is given that chunk's
    OFFSET into ALL_SUBS so the index it bakes into each marker names a
    position in ALL_SUBS rather than in a per-chunk list (destructive-
    guard-command-name-substitution index-leak fix — see that function's
    docstring for why a chunk-local list is unsafe once marked text can
    leak into a re-scanned chunk). _strip_unresolved_marks() maps each
    `.substitution_only` token back to the one raw body it came from by
    that index encoded into its own surviving marker, not by a shared
    position counter — so this is not a new read of the raw command string
    beyond what this loop already performs, just string processing over
    CHUNK alone plus one running list.

    The two parallel lists of the payload extraction are cut at the canonical
    LEAD by token position, not by word count (FR6, ffa03e03e2976f59): a word
    that is digits plus a substitution marker (`2$(printf '')>/dev/null`) is
    no file-descriptor digit in a marked list although its marker-stripped
    spelling is one in the canonical list, so the word counts of the lists can
    differ; _shape_parallel() still starts every list at the token the
    canonical command starts at, and the extraction always reads the command
    word. The extraction is also told how many of the tokens it gets are the
    statement's shaped words (the rest are its redirects), so `eval` reads a
    digit word among them as a word and not as the descriptor of a redirect
    that follows it (FR10, 41774f12f61e3cdc). The queueing, the scan budget
    and the `--args-json` step are as described above.
    """
    # Each entry is (chunk text, anchor, substitution index, Python-body
    # mark): the anchor is the chunk's origin-position prefix (see "Origin
    # positions" above); the substitution index is the run-global ALL_SUBS
    # index of the substitution a body chunk was queued for (None for every
    # other chunk), which lets the anchor be refined at pop time from
    # MARKER_POS. The Python-body mark (PY_BODY_NONE, PY_BODY,
    # PY_BODY_UNQUOTED; destructive-guard-heredoc-literal Component 5) says
    # whether the chunk is the body of a "Python program" heredoc, or derived
    # from one; the masking-stop check reads it (_masking_stop_reached()) and
    # nothing else does.
    pending = [(command, (), None, PY_BODY_NONE)]
    # {ALL_SUBS index: origin position of that substitution's marker}, kept
    # by _register_marker_positions(); a later (deeper) registration
    # replaces an earlier one.
    marker_pos = {}
    budget = [MAX_SHELL_PAYLOAD_EXPANSIONS]
    # Relative scan-cost cap (TM-5): each chunk popped off PENDING below is
    # scanned a constant number of times (scan_structure() runs twice, plus
    # the lexing passes), so the running total of chunk lengths processed is
    # a fair proxy for total work done. A deeply nested substitution chain
    # requeues a slightly shorter copy of the same text at every level
    # (_span_inner()/CHUNK_SUBS above), so that total grows with the SQUARE
    # of nesting depth even though COMMAND itself only grows linearly — the
    # O(d x length) blowup this guards against. The cap is deliberately
    # relative to len(command) (8x, plus a floor so a short command with a
    # few legitimate levels of nesting is never cut short) rather than an
    # absolute character count: an absolute cap previously tried here made a
    # single large, flat command (a 60KB heredoc, a 50KB echo) trip the same
    # limit a small nested one would, which is wrong — cost must scale with
    # input length, not sit at a fixed ceiling regardless of it.
    scan = _ScanState(8 * len(command) + 4096)
    # The asks held until the queue is drained (mcp-bridge-args-json-exec-guard
    # NFR5, D6): the `--args-json` step's, through _queue_args_json_chunks(),
    # and the payload counter's own (FR12, D7). Settled after the loop below.
    asks = _DeferredAsks()
    # Run-global: one list for the whole statements() call, appended to as
    # each chunk is processed, never rebuilt per chunk. A marker's encoded
    # index (see _mark_substitutions()) names a position in THIS list, so
    # it stays valid even if the marked token text leaks into a re-scanned
    # chunk pushed back onto PENDING (destructive-guard-command-name-
    # substitution index-leak fix) — a chunk-local list would desync there.
    all_subs = []
    # FR7: set the first time any statement of any chunk holds a command-name
    # override construct (_overrides_command_name()). From then on every
    # heredoc judged data is treated as undetermined. A data heredoc seen
    # BEFORE the first construct has already been passed over, so its body
    # is parked in DEFERRED_DATA_BODIES, with a note of whether its chunk
    # holds a sink word (the per-chunk fallback), and released the moment a
    # substitution construct is first seen. The flag is raised at most once,
    # so each parked body is queued at most once.
    #
    # destructive-guard-sink-override-gaps (C3, C4): EDITOR_SEEN is the second
    # substitution-construct flag, raised by _sets_editor(); it has the two
    # data-judgment effects of OVERRIDE_SEEN (data becomes undetermined, the
    # parked data bodies are released) and no other: it never stops masking
    # and the decision to mask Python literals never reads it. A body made
    # undetermined by either flag is re-scanned when its own chunk holds a
    # sink word, as before, and also once a sink word stands anywhere in the
    # command outside heredoc bodies (COMMAND_SINK_SEEN, C4): such a body
    # waits in AWAITING_SINK_BODIES until both conditions hold, whichever
    # chunk is processed first. A body is parked once and queued once: a
    # released list is emptied. A body the FR4 skipped-word substitution test
    # made undetermined (C5) is handled the same way as a data body, with the
    # one difference that a body its own chunk's fallback matched is queued by
    # that fallback and not parked.
    override_seen = False
    editor_seen = False
    command_sink_seen = False
    deferred_data_bodies = []
    awaiting_sink_bodies = []
    # The masking-stop flag (destructive-guard-heredoc-literal FR9): raised by
    # the statement check below -- _masking_stop_reached(), or a statement the
    # override reading flags -- for a statement whose effect on command names
    # or shell state cannot be read statically, wherever it stands relative to
    # the heredoc. Stops further masking and queues the parked originals of
    # already masked bodies; data judgments and the FR7 flag are not affected.
    masking_stopped = False
    deferred_python_bodies = []
    # The additional here-string candidates found while base-derived payloads
    # are still being found or counted (destructive-guard-multi-herestring
    # FR5): parked here, ready to be queued, in the order they were found. When
    # the queue runs empty -- nothing base-derived is left to find or count --
    # each is queued against what is left of the payload counter, or holds the
    # scan-budget ask; from then on a candidate is taken as it is found,
    # since every payload still in the queue is additional-derived.
    parked_extras = []
    extras_released = False
    command_chunk = True
    while pending or parked_extras:
        if not pending:
            extras_released = True
            for parked in parked_extras:
                if budget[0] > 0:
                    budget[0] -= 1
                    pending.append(parked)
                else:
                    asks.hold_scan_budget()
            parked_extras = []
            continue
        chunk, anchor, sub_index, py_mark = pending.pop()
        is_command, command_chunk = command_chunk, False
        # What a chunk derived from this one carries (Component 5): the mark
        # as it stands, except that the substitution bodies and unclosed
        # command forms of an unquoted-delimiter Python body are the shell's
        # to evaluate before Python reads the body, so they carry none.
        derived_mark = PY_BODY if py_mark else PY_BODY_NONE
        substitution_mark = (
            PY_BODY_NONE if py_mark == PY_BODY_UNQUOTED else derived_mark
        )
        if sub_index is not None:
            anchor = marker_pos.get(sub_index, anchor)
        scan.scanned += len(chunk)
        if scan.scanned > scan.budget:
            if early_stop is None:
                ask_scan_budget_exceeded()
            early_stop.append(SCAN_BUDGET_ASK)
            return
        try:
            # The chunk's first lexing, as written: the extended-glob parse
            # units it holds are identified here, by this chunk's origin
            # (ANCHOR) and their offsets in this text, once -- the stages
            # below read derived texts and record nothing
            # (_note_extglob_units()).
            chunk_lexmap = lex_shell(chunk, "shell")
            _note_extglob_units(anchor, chunk_lexmap)
            chunk, heredocs, _omap = _strip_heredocs_mapped(chunk, chunk_lexmap)
            # Component 1: ONE structural scan of CHUNK, shared by every
            # caller below that needs to know where CHUNK's own top-level
            # substitutions sit -- the heredoc destination decision, and this
            # chunk's own CHUNK_SUBS/marking -- rather than each re-lexing or
            # re-scanning CHUNK on its own (NFR3; also what lets a heredoc's
            # destination and this chunk's own substitution marking agree by
            # construction).
            chunk_scan = scan_structure(
                chunk, mode="shell", checkpoints=[r.op_start for r in heredocs]
            )
        except LexUnmatchedSubscript as exc:
            if unsettled is None or is_command:
                raise
            unsettled.append(exc)
            continue
        # This chunk's own general, non-heredoc substitution discovery --
        # what CHUNK_SUBS (the bodies queued below) and this loop's own _mark_
        # substitutions()/_mark_quoted_substitutions() calls below read --
        # predates this task and must keep its own, wider, quote-agnostic
        # reach (scan_structure()'s HONOR_SINGLE_QUOTES docstring): every
        # per-token check downstream (check_rm() among them) reads
        # `.unresolved`/`.substitution_only` as "this token's value was
        # never fully present", a static reading that has never depended on
        # whether the `$(`/backtick sat inside a pair of single quotes. So
        # the span list, the marking and the extension of ALL_SUBS cover the
        # single-quote candidates of every chunk, and they are all unchanged.
        # Only the queueing of a candidate's body for re-scanning is
        # decided apart, by _single_quote_skip_spans() (the comment above the
        # queueing loop below): a body is queued unless that function names
        # its span. The heredoc destination decision (CHUNK_SCAN above,
        # passed to _heredoc_destinations() untouched) stays on the
        # quote-aware default it needs for correct statement/case-state
        # structure; only TOP_SPANS below reads the wider scan.
        legacy_spans, legacy_parent_of, _l_unmatched, _l_opaque, _l_containing = (
            scan_structure(chunk, mode="shell", honor_single_quotes=False)
        )
        top_spans = _top_level_spans(legacy_spans, legacy_parent_of)
        chunk_subs = [_span_inner(chunk, span)[0] for span in top_spans]
        offset = len(all_subs)
        # An unclosed command form `${ cmd` (bash 5.3 reports a syntax error)
        # stays inspected (SPEC F7): the text after its opener is queued as its
        # own chunk, like a substitution body. Only the outermost one of a
        # nest is queued; each level queues the rest of its text in turn, and
        # the relative scan budget above answers a deep nest with the
        # scan-budget ask.
        unclosed_forms = _unclosed_command_forms(chunk)
        unclosed_form_chars = _unclosed_command_form_chars(chunk)
        # The chunk's one lexing: its statements are walked further down, and
        # SEG_ENDS (where each statement's separator starts) lets a heredoc
        # body queued below be anchored between the right two statements.
        marked_chunk = _mark_substitutions(chunk, top_spans, offset)
        segments, seg_ends = _lex_segments_with_ends(marked_chunk)
        # Where each statement begins in the marked text: the end of the
        # separator before it (the same offsets _lex_layout() reports).
        seg_starts = (
            None if seg_ends is None
            else [0] + [end + len(seg[2]) for end, seg in zip(seg_ends, segments[:-1])]
        )
        in_tail = _statements_in_tail(marked_chunk, seg_starts, len(segments))
        if heredocs:
            # Component 2/3 (task0001): each heredoc is judged on its own
            # destination, not on whether a sink word appears ANYWHERE in
            # the chunk -- see _heredoc_destinations().
            quoted_data_in_substitution = set()
            # C5: the bodies the FR4 skipped-word substitution test made
            # undetermined; judged below like data bodies for the C3 / C4
            # re-scan.
            skipped_downgraded = set()
            destinations = _heredoc_destinations(
                chunk, heredocs, chunk_scan, quoted_data_in_substitution,
                skipped_downgraded,
            )
            # task0003 Change 2 (SC2): the fallback for an undeterminable
            # heredoc matches when SHELL_SINK finds a sink word in the
            # heredoc-stripped chunk as written (today's behaviour, kept
            # exactly) OR in that same chunk with every `'`/`"`/`\` removed
            # (task plan Change 2) -- so a sink name split across quote
            # characters (`b"a"s"h"`) is still caught. Computed once per
            # chunk, not once per heredoc, since every undeterminable
            # heredoc in this chunk asks the identical chunk-wide question.
            chunk_sink_fallback = bool(
                SHELL_SINK.search(chunk) or SHELL_SINK.search(_strip_quote_chars(chunk))
            )
            # destructive-guard-quoted-heredoc-in-substitution FR1: whether
            # every sink match behind that fallback is a file extension, in
            # the chunk as written and in the chunk with its quote characters
            # removed alike (`run_codex_exec.sh`, not `b"a"s"h"`). Only a
            # fallback that found a match is asked, and only when some
            # heredoc of this chunk has the shape that could use the answer.
            chunk_sink_only_extensions = (
                chunk_sink_fallback
                and bool(quoted_data_in_substitution)
                and _sink_matches_are_file_extensions(chunk)
                and _sink_matches_are_file_extensions(_strip_quote_chars(chunk))
            )
            # Where each queued body sits among the chunk's statements, built
            # once and only when some body is queued: every queued body is
            # anchored by which statement starts after its operator's line.
            heredoc_ended_by = None
            for index, record in enumerate(heredocs):
                if not record.body.strip():
                    continue  # a blank body is never queued, as before this task
                destination = destinations.get(index, "undetermined")
                defer_data = False
                masked_body = None
                # The mark of the chunks queued from this body whole
                # (Component 5): a Python program's body is marked, and with
                # an unquoted delimiter its own substitutions are not; any
                # other body derives from this chunk.
                body_mark = derived_mark
                if destination == "python":
                    body_mark = PY_BODY if record.quoted else PY_BODY_UNQUOTED
                    # destructive-guard-heredoc-literal: the body is a Python
                    # program, read with the content of its closed ordinary
                    # string literals masked. A command-name override seen
                    # already (TM-2), or a literal whose extent cannot be
                    # settled (FR6), reads it as the sink body it was
                    # before this outcome existed.
                    if not override_seen and not masking_stopped:
                        masked_body = _mask_python_literals(record.body)
                    if masked_body is None:
                        destination = "sink"
                if (
                    destination == "undetermined"
                    and chunk_sink_only_extensions
                    and index in quoted_data_in_substitution
                ):
                    # destructive-guard-quoted-heredoc-in-substitution FR1: a
                    # quoted-delimiter heredoc fed to a data command inside a
                    # command substitution, undetermined only because the
                    # statement around the substitution has a command word
                    # outside DATA_COMMANDS, and the chunk's only sink
                    # evidence is a file extension. The sink fallback would
                    # queue its body whole, and a recursive-delete example in
                    # the body would be judged as a command. The body is data
                    # here, like any data body: parked for a command-name
                    # override seen later, and queued as before when one has
                    # been seen already (below).
                    destination = "data"
                # destructive-guard-sink-override-gaps: whether this body was
                # made undetermined by a substitution construct seen already
                # (C3), the one reason that is also re-scanned for a sink
                # word anywhere in the command (C4). Every other reason for
                # an undetermined body keeps the per-chunk fallback alone.
                construct_undetermined = False
                if destination == "data":
                    if override_seen or editor_seen:
                        destination = "undetermined"
                        construct_undetermined = True
                    else:
                        defer_data = True
                elif (
                    destination == "undetermined"
                    and index in skipped_downgraded
                    and not chunk_sink_fallback
                ):
                    # C5: a body the FR4 skipped-word substitution test made
                    # undetermined, whose own chunk the per-chunk fallback did
                    # not match, is handled as a data body is. With a
                    # construct seen it is queued below when the command-wide
                    # sink flag is up and parked in AWAITING_SINK_BODIES
                    # otherwise; with none seen it is parked in
                    # DEFERRED_DATA_BODIES, noted as not matched by its chunk
                    # (CHUNK_SINK_FALLBACK is False here), so that its release
                    # queues it only once the flag is up. One whose chunk the
                    # fallback did match is queued by that fallback below, as
                    # before, and is not parked: it is neither parked nor
                    # queued a second time.
                    if override_seen or editor_seen:
                        construct_undetermined = True
                    else:
                        defer_data = True
                queued_whole = destination == "sink" or (
                    destination == "undetermined"
                    and (
                        chunk_sink_fallback
                        or (construct_undetermined and command_sink_seen)
                    )
                )
                park_awaiting = construct_undetermined and not queued_whole
                if (
                    queued_whole
                    or defer_data
                    or park_awaiting
                    or masked_body is not None
                    or not record.quoted
                ):
                    if heredoc_ended_by is None:
                        heredoc_ended_by = _statements_ended_by(
                            chunk, marked_chunk, seg_ends, chunk_scan[3]
                        )
                    body_anchor = anchor + (
                        _heredoc_body_step(chunk, heredoc_ended_by, record, index),
                    )
                if defer_data:
                    deferred_data_bodies.append(
                        (
                            (record.body, body_anchor, None, body_mark),
                            chunk_sink_fallback,
                        )
                    )
                if park_awaiting:
                    awaiting_sink_bodies.append(
                        (record.body, body_anchor, None, body_mark)
                    )
                if masked_body is not None:
                    # The masked text is the only version of the body that is
                    # read as statements, in place of the body. The original
                    # is parked for a command-name override seen later in
                    # this command (TM-2), queued whole then through the
                    # same deferral a data body uses; the flag is raised
                    # once, so it is queued at most once.
                    deferred_python_bodies.append(
                        (record.body, body_anchor, None, body_mark)
                    )
                    pending.append((masked_body, body_anchor, None, body_mark))
                if queued_whole:
                    pending.append((record.body, body_anchor, None, body_mark))
                elif not record.quoted:
                    # An unquoted delimiter (`<<EOF`, not `<<'EOF'`/
                    # `<<"EOF"`) means the shell itself expands
                    # `$(...)`/`` `...` `` inside the body before the body
                    # ever reaches the destination command -- true even
                    # when that destination is a plain data command (`cat
                    # <<EOF\n$(git reset --hard $(echo HEAD))\nEOF`). The
                    # body itself is not re-scanned as a statement here (it
                    # is still just data once expanded), but each OUTERMOST
                    # substitution inside it is queued for the same
                    # scanning every other substitution gets.
                    # _extract_heredoc_body_substitutions() uses Component
                    # 1's own scan_structure() (`heredoc-body` mode) to find
                    # each outermost `$( … )`/`` ` … ` `` whole, however
                    # deeply nested, rather than a single-level regex that
                    # would find just the inner `echo HEAD` and silently
                    # drop the outer, actually-executed `git reset --hard
                    # ...`; queuing that whole body (rather than trying to
                    # recurse here) is enough, because the queued text goes
                    # through the ordinary chunk path next iteration, whose
                    # own top-level-span scan then finds the nested
                    # substitution in turn. A backslash-escaped `$(` is
                    # literal text the shell never expands, so it is not a
                    # substitution boundary here either.
                    bodies, needs_whole_body = _extract_heredoc_body_substitutions(
                        record.body
                    )
                    # BODIES holds (inner text, offset of the substitution
                    # in the heredoc body), each anchored below at the
                    # body's start plus that offset.
                    if needs_whole_body:
                        # An unbalanced/unclosed `$(`/`` ` `` could not be
                        # extracted as a discrete substitution; treat the
                        # whole body as the scan target rather than silently
                        # dropping it.
                        pending.append((record.body, body_anchor, None, PY_BODY_NONE))
                        # An unclosed command form `${ cmd` in the body stays
                        # inspected as well, read as the body reads it (a
                        # quote or `#` before it opens nothing there), not
                        # only as the whole-body chunk above reads it (SPEC
                        # F7). `${|` is read from after the `|`.
                        for inner, opener in _unclosed_command_forms(
                            record.body, "heredoc-body"
                        ):
                            if inner.strip():
                                pending.append(
                                    (
                                        inner,
                                        body_anchor + ((opener, 0, 0),),
                                        None,
                                        PY_BODY_NONE,
                                    )
                                )
                    else:
                        for body, offset_in_body in bodies:
                            if body.strip():
                                pending.append(
                                    (
                                        body,
                                        body_anchor + ((offset_in_body, 0, 0),),
                                        None,
                                        PY_BODY_NONE,
                                    )
                                )
        # TOP_SPANS (Component 1, computed once above) already reflects true
        # nesting, unlike SUBSTITUTION's own single-level, paren-free regex:
        # a chunk-local substitution several levels deep no longer needs a
        # second regex pass here to be marked at all. Each span's own inner
        # text is queued, but for the bodies named below; a nested level
        # inside it is found in turn once that text is popped off PENDING and
        # scanned as its own chunk.
        #
        # destructive-guard-false-deny FR2: the one exception is decided by
        # _single_quote_skip_spans(), asked once, here, before any body of
        # this chunk is queued, and answering for the top-level chunk (the
        # original command string, IS_COMMAND) only; every other chunk gets
        # the empty set. It names the spans of single-quote candidates that
        # fill the data argument of one static `printf '%s\n'` command, or the
        # `--args-json` value of one static `mcp-bridge run` command whose
        # options determine the `--mcp notion` / `--tool
        # notion-create-comment` pair, which is the whole chunk
        # (mcp-bridge-exec-tool-rescan FR1: only the canonical flag sequence
        # determines the pair; any other `mcp-bridge run` command, and every
        # form outside that sequence, names nothing and has its candidates
        # re-scanned). A body it names is not queued, every other body is
        # queued as it always was
        # (the same entries in the same order; none is pushed and removed
        # again). Everything else this loop does -- TOP_SPANS, the marking, the
        # extension of ALL_SUBS (so a marker's index still names the right
        # entry, an unqueued body's included), the marker positions -- is
        # unchanged. The statements of the chunk lexed through the
        # parse-failure fallback make the function answer with the empty set
        # (SEGMENTS holds their LEXED flags).
        #
        # That skip concerns raw-string candidates only. The decoded
        # `--args-json` value of a `mcp-bridge run` statement other than the
        # notion pair is not decided here: it is inspected in the statement
        # loop below, through _queue_args_json_chunks() (which asks
        # _mcp_bridge_args_json_chunks() for the decision;
        # mcp-bridge-args-json-exec-guard FR10), whatever the skip names.
        skipped_spans = (
            _single_quote_skip_spans(
                chunk,
                lex_shell(chunk, "shell", False),
                chunk_scan[0],
                all(lexed for _m, lexed, _s in segments),
            )
            if is_command
            else frozenset()
        )
        for i, body in enumerate(chunk_subs):
            if body.strip():
                if top_spans[i] in skipped_spans:
                    continue
                # Anchored at its marker's position once the statements below
                # (and any payload chunk derived from them) have registered
                # it; the "after everything" step is only the answer for a
                # marker that never reaches a token.
                pending.append(
                    (
                        body,
                        anchor + ((_AFTER_EVERYTHING, _AFTER_EVERYTHING, i),),
                        offset + i,
                        substitution_mark,
                    )
                )
        for k, (body, _opener) in enumerate(unclosed_forms):
            if body.strip():
                pending.append(
                    (
                        body,
                        anchor
                        + ((_AFTER_EVERYTHING, _AFTER_EVERYTHING, len(chunk_subs) + k),),
                        None,
                        substitution_mark,
                    )
                )
        all_subs.extend(chunk_subs)
        quoted_segments = lex_segments(_mark_quoted_substitutions(chunk, top_spans))
        # task0001: case-pattern/body state, scoped to this one chunk only.
        case_stack = []
        # C4: the (start, end) offsets in CHUNK of the argument words this
        # chunk's statements hand to a shell as a payload chunk; the text of
        # those words is left out of the chunk's sink contribution.
        payload_spans = []
        for seg_index, (marked, lexed, sep) in enumerate(segments):
            toks = _strip_unresolved_marks(marked, all_subs)
            _register_marker_positions(marker_pos, marked, anchor, seg_index)
            statement_editor = False
            if lexed:
                fused = _split_fused_closer_redirects(toks)
                words_only, redirects = split_redirects(fused, lexed)
                lead = _shape_leading(words_only, case_stack, in_tail[seg_index])
                shaped_words = _shaped_remainder(words_only, lead)
                stop_source, stop_consumed = marked_chunk, words_only[:lead]
                statement_overrides = not override_seen and _overrides_command_name(
                    words_only, lead, shaped_words
                )
                statement_editor = not editor_seen and _sets_editor(
                    words_only, lead, shaped_words
                )
                # task0004 postcondition 2: evaluated for every statement,
                # including one with zero tokens (an standalone
                # `;;`/`;&`/`;|` line) — see this function's docstring.
                # `;;&` already contains `;;`, so no separate test for it.
                ends_case_item = bool(
                    sep and any(term in sep for term in (";;", ";&", ";|"))
                )
                if ends_case_item and case_stack and case_stack[-1] == "body":
                    case_stack[-1] = "pattern_first"
                _drop_open_case_pattern(case_stack, sep)
            else:
                fallback_words, redirects = split_redirects(toks, lexed)
                shaped_words = _shape_fallback(fallback_words)
                stop_source, stop_consumed = None, []
                statement_overrides = (
                    not override_seen
                    and _overrides_command_name_unlexed(toks, shaped_words)
                )
                statement_editor = not editor_seen and _sets_editor_unlexed(toks)
            if statement_overrides or statement_editor:
                # The first substitution construct of the command, whichever
                # flag it raises: the data bodies parked before it are
                # released. One whose chunk holds a sink word, or every one
                # once a sink word is known anywhere in the command, is
                # queued; the rest wait for a sink word (C4).
                override_seen = override_seen or statement_overrides
                editor_seen = editor_seen or statement_editor
                for parked, parked_chunk_sink in deferred_data_bodies:
                    if parked_chunk_sink or command_sink_seen:
                        pending.append(parked)
                    else:
                        awaiting_sink_bodies.append(parked)
                deferred_data_bodies = []
            # The masking-stop check (FR9): every statement the override
            # reading flags stops masking, and so does one that
            # _masking_stop_reached() flags -- in a lexed or a fallback
            # statement alike, in a Python-body chunk too (where only its
            # statically undeterminable command word is let through).
            if not masking_stopped and (
                statement_overrides
                or _masking_stop_reached(
                    stop_source, toks, stop_consumed, shaped_words, bool(py_mark)
                )
            ):
                masking_stopped = True
                pending.extend(deferred_python_bodies)
                deferred_python_bodies = []

            if toks:
                yield (
                    " ".join(toks), toks, lexed, shaped_words, redirects,
                    (anchor, seg_index),
                )
                if lexed:
                    # The payload extraction runs whatever the counter holds
                    # (mcp-bridge-args-json-exec-guard D7): a payload that is
                    # not blank is queued while the counter is above zero and
                    # takes one; with the counter at zero it is not queued, and
                    # the scan-budget ask is held until the queue is drained
                    # (FR12), instead of the payload being skipped silently.
                    quoted_marked = (
                        quoted_segments[seg_index][0]
                        if seg_index < len(quoted_segments)
                        else None
                    )
                    shaped_marked_words, marked_redirects = _shape_parallel(
                        marked, len(words_only), lead
                    )
                    payload_toks = shaped_marked_words + marked_redirects
                    if quoted_marked is not None:
                        shaped_quoted_words, quoted_redirects = _shape_parallel(
                            quoted_marked, len(words_only), lead
                        )
                        quoted_payload_toks = shaped_quoted_words + quoted_redirects
                    else:
                        quoted_payload_toks = None
                    payload, payload_word, extra, extra_word = (
                        extract_shell_payload_anchored(
                            payload_toks, lexed, quoted_payload_toks,
                            word_count=len(shaped_marked_words),
                            source_text=marked_chunk.text,
                        )
                    )
                    # A segment of several here-strings has two candidates
                    # (destructive-guard-multi-herestring FR5): the first
                    # here-string's body, then the body of the last one that
                    # feeds stdin. The first is taken like any other payload,
                    # against the counter as it stands. The additional one
                    # takes no count while a base-derived payload of the
                    # command remains to be found or counted: it is parked,
                    # and the loop head above queues it once the queue holds
                    # nothing else. A blank candidate takes no count and
                    # holds no ask.
                    for body, body_word, additional in (
                        (payload, payload_word, False),
                        (extra, extra_word, True),
                    ):
                        if body and body.strip():
                            queued = (
                                body,
                                anchor
                                + (
                                    (
                                        seg_index,
                                        _token_index(marked, body_word),
                                        0,
                                    ),
                                ),
                                None,
                                derived_mark,
                            )
                            if additional and not extras_released:
                                parked_extras.append(queued)
                            elif budget[0] > 0:
                                budget[0] -= 1
                                pending.append(queued)
                            else:
                                asks.hold_scan_budget()
                                continue
                            # C4: a candidate handed on contributes to the
                            # command-wide sink flag as a chunk of its own.
                            if not command_sink_seen:
                                payload_spans.extend(
                                    _payload_source_spans(
                                        marked_chunk, payload_toks, body_word
                                    )
                                )
                # The `--args-json` step of this statement: one call per
                # statement yielded, all of its bookkeeping in the
                # collaborator (mcp-bridge-args-json-exec-guard NFR5).
                _queue_args_json_chunks(
                    shaped_words, marked_chunk, marked, lexed, anchor, seg_index,
                    derived_mark, pending, scan, asks,
                )
        # C4: the chunk's statements are walked, so the payload argument words
        # are known. The chunk contributes its text, heredoc bodies and
        # payload arguments left out, to the command-wide sink flag, until
        # the flag is up (every payload contributes as a chunk of its own).
        if not command_sink_seen:
            command_sink_seen = _chunk_holds_sink(chunk, payload_spans)
        # Bodies made undetermined by a substitution construct wait for that
        # flag: with the flag up and a construct seen, they are queued.
        if command_sink_seen and (override_seen or editor_seen) and awaiting_sink_bodies:
            pending.extend(awaiting_sink_bodies)
            awaiting_sink_bodies = []
        # The unclosed command forms of this chunk: every level of a nest of
        # them is scanned as a chunk of nearly the whole text, so a deep nest
        # spends the scan budget above on copies of one text, in time that
        # grows with the budget's multiple of the length. When the forms of
        # this chunk alone add up to more than the budget has left, the budget
        # is bound to run out on them: end the scan now, after the statements
        # of this chunk have been yielded (the caller has them all, so a deny
        # they earned is not lost to the answer), instead of scanning the
        # copies one after the other until the budget says so. The answer is
        # the same scan-budget ask, either emitted at once or handed over as
        # the early stop (EARLY_STOP); a form that is not nested deep enough
        # to get there is scanned as before.
        if scan.scanned + unclosed_form_chars > scan.budget:
            if early_stop is None:
                ask_scan_budget_exceeded()
            early_stop.append(SCAN_BUDGET_ASK)
            return
    # The queue is drained: the asks held on the way (the `--args-json` step's
    # and the payload counter's) are settled now, so a deny found while the
    # queue was processed is not weakened (mcp-bridge-args-json-exec-guard D6).
    asks.settle(early_stop)


def tokens(segment):
    """Best-effort tokenization of SEGMENT into words, the parse-failure
    path of _lex_layout() and nothing else. The words come from the same
    masked view the layout pass reads (destructive-guard-unified-lexer FR1-FR3,
    FR5, FR7): a `#` comment is dropped only where the lexer sees one, text
    hidden inside an ANSI-C quote, a parameter or arithmetic expansion is
    given back unchanged, and the raw text never reaches a comment-stripping
    tokenizer. Falls back to whitespace only when the view does not tokenize
    either (an unclosed quote, a trailing backslash)."""
    try:
        return [str(tok) for tok, _start, _end in _tokenize_marked(
            _MarkedText.plain(segment), layout=False
        )]
    except ValueError:
        return segment.split()


class _SkippedWords:
    """What the command-word resolution passed over before a statement's
    command word, as _skip_assignments_and_wrappers() collects it for the
    heredoc destination decision (destructive-guard-heredoc-sink-gaps FR6).

    WORDS holds the VAR=value assignments, the WRAPPERS' own names, their
    options and the options' values -- in the order they were read. ENV_SPLIT
    is True when an `env` option among them is -S/--split-string in any
    spelling. mise/asdf `exec` words are not collected: they name tool
    specs, not a program the heredoc could be handed to.
    """

    __slots__ = ("words", "env_split")

    def __init__(self):
        self.words = []
        self.env_split = False


def _env_split_option(opt):
    """Whether OPT -- one option word read after `env` -- is `env`'s
    -S/--split-string in any spelling (FR6): `-S`, `-Sbash`, `-S'sh -s'`,
    `-iS` and `-iSbash` (a short-option cluster), `--split-string`,
    `--split-string=...`, and an abbreviation of the long option (GNU env
    accepts any unambiguous prefix). Inside a short-option cluster, `u` and
    `C` take the rest of the word as their value, so a `S` after either is
    that value, not the option.
    """
    if opt.startswith("--"):
        name = opt[2:].split("=", 1)[0]
        return bool(name) and "split-string".startswith(name)
    for ch in opt[1:]:
        if ch == "S":
            return True
        if ch in "uC":
            return False
    return False


def _skip_assignments_and_wrappers(toks, start=0, end=None, skipped=None):
    """Advance past VAR=value assignments, WRAPPERS (and their value-taking
    options), and mise/asdf `exec` prefixes — the skip loop head() has
    always applied, minus its `.substitution_only` handling.

    START and END bound the scan to TOKS[START:END] and the returned index
    is then an index into TOKS itself (the default, START=0 / END=None,
    scans all of TOKS exactly as before). SKIPPED, when given, is a
    _SkippedWords this scan adds the words it passes over to (the
    assignments, the wrapper names, their options and option values) --
    the FR6 skipped-word sink check reads it. Collecting changes nothing
    about where the scan stops.

    Factored out of _skip_to_command_word() (task0001) so that the
    grouping/case-aware scan in statements() (_shape_leading()) can
    interleave this same skip with its own — a subshell wrapping a WRAPPER
    (`( sudo rm -rf /home/user/x )`), or a reserved word introducing a
    VAR=value prefix (`then HOME=/home/user/y`) — WITHOUT also consuming
    a `.substitution_only` token: that token must survive intact at the
    front of the shaped remainder statements() produces, so main()'s
    separate, unchanged call to _skip_to_command_word() on the shaped
    tokens still finds it and still drives route_substitution_headed_
    statement() exactly as it does for an unwrapped statement (see
    _shape_leading()'s docstring).

    Returns the index in TOKS where this stops — START (0 by default) when
    TOKS[START] itself doesn't match anything here (including when it is
    `.substitution_only`, which this function does not look at all).
    """
    i = start
    n = len(toks) if end is None else min(end, len(toks))
    # Whether the wrapper just passed is `env`: its operands are `NAME=value`
    # words whatever NAME holds (`env 'BASH_FUNC_f%%=() { :; }' bash -c ...`
    # imports a function), not only the identifier names a shell reads as an
    # assignment (mcp-bridge-function-shadow TS-6).
    after_env = False
    while i < n:
        t = toks[i]
        if ASSIGNMENT_PREFIX.match(t) or (
            after_env
            and not getattr(t, "is_operator", False)
            and t.find("=") >= 0
        ):  # VAR=value prefix (env's option scan has already ended here, so a
            # leading `-` word, e.g. after `--`, is still an assignment)
            if skipped is not None:
                skipped.words.append(t)
            i += 1
            continue
        if t in WRAPPERS:
            after_env = t == "env"
            if skipped is not None:
                skipped.words.append(t)
            i += 1
            value_flags = WRAPPER_VALUE_FLAGS.get(t, set())
            while i < n:
                a = toks[i]
                if a == "--":
                    i += 1
                    break
                if a == "-" or not a.startswith("-"):
                    break
                i += 1
                if skipped is not None:
                    skipped.words.append(a)
                    if t == "env" and _env_split_option(a):
                        skipped.env_split = True
                if a in value_flags:
                    i += 1  # consume the option's value token
                    if skipped is not None and i - 1 < n:
                        skipped.words.append(toks[i - 1])
            continue
        if t in ("mise", "asdf") and i + 1 < n and toks[i + 1] == "exec":
            i += 2
            while i < n and toks[i] != "--":
                i += 1
            i += 1  # step past the `--`
            continue
        break
    return i


def _skip_to_command_word(toks):
    """Advance past VAR=value assignments, WRAPPERS (and their value-taking
    options), and mise/asdf `exec` prefixes (_skip_assignments_and_
    wrappers()) — exactly the skip loop head() has always applied —
    additionally tracking whether a `.substitution_only` token (an argument
    built entirely from a command substitution) was skipped along the way
    (task0001 FR1/FR2/FR3, AS-2).

    Any grouping/case/reserved-word syntax at command position (task0001
    FR1/FR2) has already been stripped upstream, in statement shaping
    (statements(), via _shape_leading()) — see that function's docstring —
    before this function ever sees the tokens; it does not look for such
    syntax itself, exactly as before this task.

    Returns (index, saw_substitution, last_substitution_tok). INDEX is where
    the scan stops: either a real candidate token, or len(TOKS) when none
    remains — head() turns this into its own (word, args) return unchanged.
    SAW_SUBSTITUTION and LAST_SUBSTITUTION_TOK feed the "statically unknown
    command word" classification in main() (task0002 FR11:
    LAST_SUBSTITUTION_TOK is the `.substitution_only` token closest to the
    stop index, whose `.raw_substitution_body` route_substitution_headed_
    statement() reads as evidence; None when no such token was skipped).
    head() itself ignores both, so its own return shape and behaviour are
    unchanged by this refactor.
    """
    i = 0
    n = len(toks)
    saw_substitution = False
    last_substitution_tok = None
    while i < n:
        t = toks[i]
        if getattr(t, "substitution_only", False):
            saw_substitution = True
            last_substitution_tok = t
            i += 1
            continue
        advance = _skip_assignments_and_wrappers(toks[i:])
        if advance:
            i += advance
            continue
        break
    return i, saw_substitution, last_substitution_tok


def head(toks):
    """Return (command word, remaining args), skipping assignments/wrappers.

    Mirrored in failed-run-cleanup-guard.py's own head() — keep both in sync.
    That mirror does not know about `Tok.substitution_only`; the skip added
    here for it, AND the "statically unknown command word" classification
    and its route into route_substitution_headed_statement() built on top
    of it in main() (task0001 FR1/FR2/FR3; task0002 FR11/FR13 rebuilt that
    routing around read command-name evidence rather than remainder shape),
    are local to this file and do not change the shape of this function's
    return value, which stays the 2-tuple both files already agree on. The
    grouping/case-aware skip that now runs upstream of this function, in
    statement shaping (statements(), via _shape_leading()) — subshells,
    brace groups, reserved words, case patterns, function definitions
    (task0001 FR1/FR2/FR3) — is, the same as `.substitution_only`, local to
    this file: that mirror's own head() has no grouping awareness at all,
    and stays that way. This function itself needs no change for that
    upstream stripping: main()'s own call passes SHAPED_WORDS, which
    statement shaping (statements(), via _shape_leading()) has already
    stripped of that vocabulary. _deferral_head()'s call passes words
    narrowed by strip_grouping_prefix() instead — deliberately, per that
    function's own docstring, a strictly narrower strip than
    _shape_leading()'s — so a leading case pattern or reserved word can
    still reach this function unstripped on that path; this function
    itself does not look for such syntax either way.

    A token flagged `.substitution_only` (an argument built entirely from a
    command substitution, task0001 Design Part 1) sits where a command name
    or wrapper token would be, but its real text is unknown statically — it
    can expand to nothing. Skipping it here lets a real command word that
    follows it still be found and checked.
    """
    i, _, _ = _skip_to_command_word(toks)
    if i >= len(toks):
        return None, []
    return os.path.basename(toks[i]), toks[i + 1 :]


# Reserved words that carry no command of their own wherever they sit at
# command position (task0001 FR2): the `if`/`while`/`until` family and its
# body-introducing counterparts, `!`, and the two bare closers/terminators
# that never need CASE_STACK to be recognised (unlike `)`, `esac`, and a
# case pattern, which do — see _shape_leading()). `case`, `esac`, `for`,
# and `select` are handled separately in _shape_leading() itself, since
# each needs more than a single-token skip.
RESERVED_SKIP_WORDS = frozenset(
    {"if", "then", "elif", "else", "while", "until", "do", "!", "fi", "done"}
)


def _split_fused_closer_redirects(toks):
    """Split an unquoted operator token that STARTS with a run of one or
    more `)` into one closer token per `)`, then classify whatever text
    remains after that run (task0001 FR3, generalised by task0004
    postcondition 5 to a run of any length, not just one): a leading `(`
    in the remainder becomes its own subshell-opener token (also split one
    per `(`, in case more than one follows), and — once every leading
    closer/opener character has been peeled off — anything still left
    (typically a real redirect operator: `)>`, `)>>`, `)>|`, `)>&`, `)2>`,
    `))>`, `)(` and similar) is kept as a single token, unchanged, so
    split_redirects() can still match it against REDIRECT as a whole. The
    `|` or `&` of `)>|` / `)>&` reaches this function already inside the
    token: _lex_layout() keeps it there instead of ending the statement.

    shlex's punctuation_chars fuses ANY run of contiguous punctuation
    characters into one raw token regardless of which characters they are,
    and lex_segments()'s own fused-token splitter only re-splits a run
    whose characters fall in two different SEGMENT_CHARS/non-SEGMENT_CHARS
    buckets (needed so a `;`-adjacent operator like `;>` still separates
    correctly) — `)`, `(`, and a redirect's own characters (`>`, `<`, `&`)
    all land in the SAME bucket (none is a SEGMENT_CHARS separator), so
    they survive lex_segments() as one token, and split_redirects() — which
    matches REDIRECT against a token's WHOLE text — never recognises `)>`
    or `))>` as a redirect at all, and `_shape_leading()` never recognises
    a run like `))` or `)(` as more than one closer/opener. Without this
    split, `(cp /tmp/x ~/.claude/settings.json)>/dev/null` reads `)>/dev/
    null` as one ordinary (non-redirect) word, and `( (rm -rf /tmp/x))`
    reads its trailing `))` as one ordinary (non-closer) word too.

    A token that STARTS with `()` and is longer than `()` -- a function's
    parenthesis pair fused to its body (`f()(`, `f()((`, `f()(<&`;
    destructive-guard-grouping-deferred-fixes task0008, FR4) -- comes out as
    a `()` token first and then the remainder, split by the rules above as if
    it were a token of its own: a remainder made only of `(` stays one token
    (as a fused `((` does), and one like `(<` or `(<&` comes apart into the
    opener and the redirect. So the body opener that follows a `()` is read
    the way it is when a blank separates the two. An unquoted `()` token and
    a `((` token always come out unsplit.

    Applied to a statement's full token list before redirects are pulled
    out and before _shape_leading() scans it, so a fused closer/opener run
    is already clean by the time redirect-separation and closer-recognition
    (leading or case-pattern-closing) run.
    """
    out = []
    for t in toks:
        # A function's `()` fused to what follows it (`f()(`, `f()(<&0`): the
        # `()` comes out whole, and the remainder is read as a token of its
        # own, so a body opener stays an opener (a run of `(` only stays one
        # token, as `((` does) and a redirect after it comes apart from it.
        # A run of fused `()` pairs is peeled one pair per pass of this loop,
        # not by recursion, so its length is not bounded by the interpreter's
        # recursion limit.
        while (
            getattr(t, "is_operator", False)
            and len(t) > len(FUNC_SIGNATURE)
            and t.startswith(FUNC_SIGNATURE)
        ):
            out.append(Tok(FUNC_SIGNATURE, True))
            t = Tok(t[len(FUNC_SIGNATURE):], True)
        if not (
            getattr(t, "is_operator", False)
            and len(t) > 1
            and (t[0] == ")" or (t[0] == "(" and t != FUNC_SIGNATURE and t.lstrip("(")))
        ):
            out.append(t)
            continue
        rest = t
        while rest and rest[0] == ")":
            out.append(Tok(")", True))
            rest = rest[1:]
        while rest and rest[0] == "(":
            out.append(Tok("(", True))
            rest = rest[1:]
        if rest:
            out.append(Tok(rest, True))
    return out


def _is_function_name(tok):
    """Whether TOK is read as the NAME of a function definition (task0003
    FR5): a word that is unquoted, holds no `$` and is not an assignment word
    (`NAME=...`). A hyphenated name (`clean-up`) qualifies, and so does a
    word made of digits only (`123`; destructive-guard-grouping-deferred-fixes
    task0007, FR5: bash in its default mode defines and calls such a
    function), as does any other word bash takes as a name in its default
    (non-POSIX) mode that none of those three rules excludes. An operator
    token never does.

    The predicate looks at the word alone, so a caller confirms the definition
    before it acts on a name: a parenthesis pair and a body opener follow the
    word (_function_head_end()), or the word comes after `function`
    (_shape_leading()). A digits-only word that neither holds for stays an
    ordinary word (`echo 123`, `123 ()` with no body). One predicate serves
    both spellings of a definition head: `NAME ()` / `NAME ( )`
    (_function_head_end()) and `function NAME` with or without a parenthesis
    pair (_shape_leading()). IDENT and FUNC_SIGNATURE keep their values,
    because other readers (strip_grouping_prefix()) still use them.
    """
    if not tok or getattr(tok, "is_operator", False) or getattr(tok, "quoted", False):
        return False
    if "$" in tok:
        return False
    return not ASSIGNMENT_PREFIX.match(tok)


def _paren_pair_end(toks, j):
    """The index just past the parenthesis pair of a function head that
    starts at TOKS[J] (task0003 FR4), or None when none starts there: one
    unquoted `()` operator token, or an operator `(` token and an operator `)`
    token with or without a blank between them. A quoted `()` word
    (`echo '()' {`) is no operator, so it never is a pair."""
    n = len(toks)
    if j >= n or not getattr(toks[j], "is_operator", False):
        return None
    if toks[j] == FUNC_SIGNATURE:
        return j + 1
    if (
        toks[j] == "("
        and j + 1 < n
        and toks[j + 1] == ")"
        and getattr(toks[j + 1], "is_operator", False)
    ):
        return j + 2
    return None


def _function_body_opens(toks, k):
    """Whether TOKS[K] opens the body of a function definition (task0003
    FR4): an unquoted `{` (brace body) or an operator token made of `(` only
    (subshell body; a fused `((` is read the same fail-closed way
    _shape_leading() reads one at command position)."""
    if k >= len(toks):
        return False
    t = toks[k]
    if getattr(t, "is_operator", False):
        return set(t) == {"("}
    return t == "{" and not getattr(t, "quoted", False)


def _function_head_end(toks, i):
    """The index of the body opener when TOKS[I] is the NAME of a function
    definition head `NAME ()` / `NAME ( )` followed by a body (task0003 FR4,
    FR5), else None. The head's own tokens are NAME and the parenthesis pair;
    the body opener stays for the scan to read next."""
    if not _is_function_name(toks[i]):
        return None
    k = _paren_pair_end(toks, i + 1)
    if k is not None and _function_body_opens(toks, k):
        return k
    return None


def _is_plain_word(tok):
    """Whether the word token TOK carries neither a quote nor a backslash
    escape (destructive-guard-grouping-deferred-fixes task0001, FR1/FR2). Only
    such a word can act as the reserved word `case`, `esac`, `time` or `!`:
    bash reads `\\case`, `'esac'` and `"time"` as ordinary words. A token
    that is no Tok (a fallback word) has neither mark and is plain."""
    return not getattr(tok, "quoted", False) and not getattr(tok, "escaped", False)


# A list operator ends the statement it follows: `||`, `&&`, `;` and `&`. The
# case item terminators (`;;`, `;&`, `;|`, `;;&`), `|` and `|&` are not among
# them.
_CASE_ITEM_TERMINATOR_OR_LIST_OPERATOR = re.compile(r";;&|;[;&|]|&&|\|&|\|\||[;&|]")
_CASE_LIST_OPERATORS = frozenset({"||", "&&", ";", "&"})


def _sep_has_list_operator(sep):
    """Whether SEP, the separator text that ended a statement (None for the
    last statement of a chunk), holds a `||`, `&&`, `;` or `&` that is no case
    item terminator. The text is read left to right, the longest operator
    first, the way the lexer pass reads it, so `;;&`, `;&` and `;|` are item
    terminators, `|&` is a pipe, and `&&` is one operator."""
    if not sep:
        return False
    return any(
        piece in _CASE_LIST_OPERATORS
        for piece in _CASE_ITEM_TERMINATOR_OR_LIST_OPERATOR.findall(sep)
    )


def _drop_open_case_pattern(case_stack, sep):
    """A case pattern that the statement just shaped left open -- the top of
    CASE_STACK is "pattern_first" or "pattern_rest" -- is dropped when that
    statement ended at a list operator (`||`, `&&`, `;` or `&`) before the
    pattern's closing `)` (destructive-guard-grouping-deferred-fixes task0001,
    FR1 item 4): a pattern holds words and `|` only, so what follows the
    operator is a command, and the next statement is read at command
    position. The case item terminators keep the handling the callers give
    them (a "body" frame turns back to "pattern_first"), and so do `|` and the
    newline, which a pattern may be split across. Called by every statement
    loop that carries CASE_STACK, right after its item-terminator flip, and
    the lexer pass drops its own pattern state at the same operators."""
    if (
        case_stack
        and case_stack[-1] in ("pattern_first", "pattern_rest")
        and _sep_has_list_operator(sep)
    ):
        case_stack.pop()


def _shape_leading(toks, case_stack, tail=False):
    """Advance past every construct that can sit at command position:
    grouping and compound-construct syntax (task0001 FR1/FR2 — the
    subshell opener `(` as an unquoted operator token only, the
    brace-group opener `{`, the reserved words in RESERVED_SKIP_WORDS, a
    case pattern, and a function-definition prefix), interleaved with the
    existing VAR=value/WRAPPERS/mise-asdf skip
    (_skip_assignments_and_wrappers()) so a combination like `then
    HOME=/home/user/y` or `( sudo rm -rf /home/user/x )` unwraps fully
    (task0001 "Nested and combined forms unwrap fully").

    Deliberately does NOT call _skip_to_command_word() and does NOT look at
    `.substitution_only` itself: a `.substitution_only` token never matches
    any check here (its text is SUBSTITUTION_STANDIN, `$(...)`, matching
    neither a reserved word nor `(`/`{`/`)`/`}` nor IDENT), so it always
    stops this scan and survives, untouched, as the first token of the
    shaped remainder — exactly where main()'s own, separate call to
    _skip_to_command_word() (on that shaped remainder, unchanged from
    before this task) expects to find it, so route_substitution_headed_
    statement() keeps working for a command name hidden behind grouping
    exactly as it does for an unwrapped statement.

    A WORD token equal by text alone to `case`/`esac`/a RESERVED_SKIP_WORDS
    entry/`for`/`select`/`function` is treated as that keyword only when
    `.quoted` is False (task0004 postcondition 3, 7): `.is_operator` cannot
    tell a bare `case` apart from a quoted `"case"` the way it does for `(`/
    `)`, since neither ever enters the punctuation-sticky lexer state — see
    Tok's own docstring. `{`/`}` get the same guard for the same reason,
    even though nothing pins a quoted-brace case today.

    `case`/`esac` recognition at command position (top is `None`/"body"
    below) is additionally FAIL-CLOSED on a preceding command wrapper or
    VAR=value prefix (task0004 postcondition 3): `command case x in ...`,
    `sudo case x in ...`, and `FOO=bar case x in ...` never open a case
    construct — in each, `case` is the wrapped/assigned command's own NAME,
    not the keyword — because a real shell only recognises `case` as a
    reserved word when it is literally the first word of the command, and
    `command`/`sudo`/`env`/the rest of WRAPPERS (unlike a real shell
    keyword) do not change what the NEXT word means the way `time`/`!` do.
    `time` and `!` are shell keywords in their own right and MAY precede a
    real `case` (`time case x in ...` opens one, same as bare `case`).
    CASE_BLOCKED tracks this: set True whenever the wrapper/assignment skip
    below consumes at least one VAR=value token or one WRAPPERS entry other
    than a plain `time`, read by the `case`/`esac` check of every later token
    of the simple command (see the task0001 paragraph below); entering a
    case-pattern state (`top` no longer `None`/"body")
    always clears it, since a stale block from tokens before the construct
    started must never leak into pattern content.

    destructive-guard-grouping-deferred-fixes task0001 (FR1, FR2) tightens
    that reading in three ways. A word acts as `case`, `esac`, `time` or `!`
    only when it is plain -- neither `.quoted` nor `.escaped`
    (_is_plain_word()): `\\case` and `\\esac` are ordinary words, so an escaped
    `esac` is pattern text in every pattern position, and an escaped `case`
    opens nothing. A quoted or escaped `time` is a command name: the skip
    below still passes over it (so what follows it stays exposed to the
    checks, as before), but it blocks `case` like any other wrapper. And the
    block holds for the rest of the simple command: a `!`, a reserved word or
    a second `time` after a wrapper or assignment never lifts it, so
    `command ! case x in ...` opens no case. An escaped `!` or reserved word
    is still skipped, and blocks `case` the same way. The caller's separator
    handling (_drop_open_case_pattern()) drops a pattern left open at `||`,
    `&&`, `;` or `&`.

    destructive-guard-grouping-deferred-fixes task0007 (FR1 item 3, FR5)
    tightens two more readings. A group opener lifts no block: once a
    wrapper, an assignment, or a quoted or escaped `time`, `!` or reserved
    word has blocked `case`, no later token of that simple command lifts the
    block, and that includes `{`, an escaped `{` and an operator `(`. After
    such a word bash reads `{` as an ordinary argument and an operator `(` is
    a syntax error, so `command { case x in ...`, `FOO=1 { case x in ...`,
    `command \\{ case x in ...` and `command ( case x in ...` open no case. The
    scan still passes over the `{` and the `(` as before, so the commands
    after them stay exposed to the checks. A `{` or `(` that no blocking word
    precedes finds nothing blocked, so `{ case x in ...` and `( case x in ...`
    still open a case. The block ends with the statement and at the body of a
    function definition, which is a command of its own. And a function
    definition head -- a name, a parenthesis pair, a body opener -- is read
    before the wrapper and assignment skip, so a definition named like a
    wrapper (`env() { ...; }`, `command ( ) ( ... )`) is a definition whose
    body is checked, not a wrapper that is skipped; a wrapper that no
    parenthesis pair and body opener follow is skipped as before.

    CASE_STACK (task0001 "Case patterns") is a list of per-case-construct
    stage strings, carried by the caller across every statement of one
    chunk (reset per chunk — case context does not cross a substitution
    body, here-doc body, or `-c`/eval/here-string payload boundary, each of
    which is its own chunk): "await_subject" (just saw `case`, next token
    is the subject word), "await_in" (subject consumed, next token is
    expected to be `in`), "pattern_first" (the FIRST word of a pattern
    position — right after `in`, or right after an item terminator via the
    caller's `;;`/`;&`/`;|` flip below), "pattern_rest" (reading pattern
    text past that first word — task0004 postcondition 4, distinguished
    from "pattern_first" because `esac` closes the case ONLY at the first-
    word position, never here), and "body" (past a pattern's closing `)`;
    ordinary command-position scanning resumes, including recognising a
    NESTED `case`).

    In "pattern_first", `esac` closes the whole construct (pop) UNLESS it
    is immediately followed by the pattern closer `)` (a real operator
    token) — that shape (`esac)`) means the pattern's literal text IS the
    string `esac`, so it is read as opaque pattern content instead
    (transition to "pattern_rest") and the following `)` still closes the
    pattern normally on the next token — OR unless the token is quoted
    (`.quoted`, task0002 Component 3: "A quoted esac... never closes it"),
    which reads as pattern text on that footing alone, regardless of what
    follows it — the FIRST alternative of a `|`-split pattern (`'esac'|x)
    ...`) has nothing of its own immediately after it (the `|` ends this
    statement, same as any pipe-split pattern; see below), so only the
    quoting test, not the closer-adjacency one, keeps it from closing
    there. `esac` reached in "pattern_rest" — a LATER alternative after a
    pipe-split, or any word past the first — is always opaque content,
    never a closer regardless of quoting (task0004 postcondition 4). A
    case statement with no items at all,
    `case x in esac`, is still valid: "pattern_first" with nothing after
    `esac`, which is not "followed by `)`" and so pops. The caller
    (statements()) additionally flips a "body" frame to "pattern_first"
    (a genuine new first-word position) when the statement's own trailing
    separator contains `;;`, `;&`, or `;|` (task0004 postcondition 2) — a
    pattern can itself be split across statements by `|` (segment-split,
    like a pipe) or by a newline, in which case the "pattern_first"/
    "pattern_rest" distinction the FIRST such statement reached simply
    carries over unchanged into the next one (see this function's
    per-statement scope: a pattern that continues into the NEXT statement
    leaves CASE_STACK's top at whichever pattern state this scan reached
    when it hit the end of TOKS without finding the closing `)`).

    TAIL (round 2 deferred, task0001, FR2) says the statement begins at or
    after the chunk's tail start (see _statements_in_tail()): a `case` word is
    then no keyword and opens no case construct -- it is the statement's
    command word, as the lexer reads it after a tail source -- so a line bash
    runs is never taken for a case pattern. A construct opened before the tail
    is read, and closed by its `esac`, as ever: nothing here changes how
    CASE_STACK is read.

    Returns the index in TOKS where the scan stops: either the token that
    starts the shaped remainder, or len(TOKS) when every token in this
    statement was consumed as pure syntax (no command here — task0001 FR2
    "closers... carry no command of their own", and the `for`/`select`
    header, whose WORDS are never a command either).
    """
    i, n = 0, len(toks)
    case_blocked = False
    while i < n:
        top = case_stack[-1] if case_stack else None
        t = toks[i]

        if top in ("await_subject", "await_in", "pattern_first", "pattern_rest"):
            case_blocked = False  # a stale block never leaks into a pattern
            if top == "await_subject":
                case_stack[-1] = "await_in"
                i += 1
                continue
            if top == "await_in":
                case_stack[-1] = "pattern_first"
                i += 1  # the subject WORD does not need its own text read
                continue
            if top == "pattern_first":
                followed_by_closer = (
                    i + 1 < n
                    and toks[i + 1] == ")"
                    and getattr(toks[i + 1], "is_operator", False)
                )
                if t == "esac" and _is_plain_word(t) and not followed_by_closer:
                    case_stack.pop()
                    i += 1
                    continue
                if t == ")" and getattr(t, "is_operator", False):
                    case_stack[-1] = "body"
                    i += 1
                    continue
                case_stack[-1] = "pattern_rest"  # first word read; esac now inert
                i += 1
                continue
            # top == "pattern_rest": opaque content until a real `)` closes
            # it. `esac` here is always pattern text (task0004 FR4).
            if t == ")" and getattr(t, "is_operator", False):
                case_stack[-1] = "body"
                i += 1
                continue
            i += 1
            continue

        # top is "body" or CASE_STACK is empty: ordinary command-position
        # scanning, interleaved with the existing assignment/wrapper skip.
        #
        # A function definition head (task0003 FR4, FR5; task0007 FR5) -- a
        # name, a parenthesis pair, then a body opener -- is read before that
        # skip, so a definition named like a wrapper (`env() {`, `command ( ) {`)
        # is a definition and not a wrapper that is skipped. The head is
        # skipped and the body opener (`{`, or a subshell `(`) is picked up
        # next round, so a body is shaped and checked as written. The body is
        # a command of its own, so no block set before the head reaches it.
        body = _function_head_end(toks, i)
        if body is not None:
            case_blocked = False
            i = body  # `NAME() {`, `NAME ( ) (`, ...
            continue
        advance = _skip_assignments_and_wrappers(toks[i:])
        if advance:
            consumed = toks[i : i + advance]
            if any(
                ASSIGNMENT_PREFIX.match(c)
                or (c in WRAPPERS and (c != "time" or not _is_plain_word(c)))
                for c in consumed
            ):
                # A quoted or escaped `time` is a command name, not the
                # reserved word, so it blocks like any other wrapper.
                case_blocked = True
            i += advance
            continue

        # The block, once set, holds for the rest of the simple command: after
        # a wrapper or an assignment no word is a reserved word any more, so
        # neither `!` nor a second `time` lifts it (FR1 item 3). It ends at a
        # group opener below, where the scan reads a command position again.
        blocked = case_blocked
        quoted = getattr(t, "quoted", False)
        plain = _is_plain_word(t)
        if t == "esac" and case_stack and not blocked and plain:
            case_stack.pop()
            i += 1
            continue
        if t == "case" and not blocked and plain and not tail:
            case_stack.append("await_subject")
            i += 1
            continue
        if t in RESERVED_SKIP_WORDS and not quoted:
            if not plain:
                # `\!`, `\then` and the like are read as the reserved word
                # for the words that follow, as before, but are no keyword
                # for `case`: the rest of the simple command is arguments.
                case_blocked = True
            i += 1
            continue
        if t == "}" and not quoted:
            i += 1
            continue
        if t == ")" and getattr(t, "is_operator", False):
            i += 1  # a bare closer with nothing (recognised) open — FR3
            continue
        if (
            t in ("for", "select")
            and not quoted
            and i + 2 < n
            and toks[i + 2] == "in"
        ):
            i = n  # the header's WORDS are never a command (FR2)
            continue
        if (
            getattr(t, "is_operator", False)
            and len(t) >= 1
            and set(t) == {"("}
        ):
            # `(` or a fused run `((`: each is a subshell opener, so the
            # text after it is read as a command (fail-closed for `((`
            # arithmetic: its body is inspected too). A block set earlier in
            # this simple command stays: after a wrapper or an assignment the
            # `(` is a syntax error, so it opens no command position (task0007
            # FR1 item 3).
            i += 1
            continue
        if t == "{" and not quoted:
            # Passed over as ever; after a wrapper or an assignment it is an
            # ordinary argument, and it lifts no block (task0007 FR1 item 3).
            i += 1
            continue
        # `function NAME` (task0003 FR4, FR5): the head is skipped and the body
        # opener (`{`, or a subshell `(`) is picked up next round, so a body
        # is shaped and checked as written. The body is a command of its own,
        # so no block set before the head reaches it.
        if t == "function" and not quoted and i + 1 < n and _is_function_name(toks[i + 1]):
            pair_end = _paren_pair_end(toks, i + 2)
            if pair_end is not None and _function_body_opens(toks, pair_end):
                case_blocked = False
                i = pair_end  # `function NAME() {`, `function NAME ( ) (`
                continue
            if _function_body_opens(toks, i + 2):
                case_blocked = False
                i += 2  # `function NAME {`, `function NAME (`
                continue
        break
    return i


def _deferral_head(words):
    """Like head(), but a wrapper token spelled with an absolute/relative
    path (`/usr/bin/sudo`) is normalized to its basename before the wrapper
    check, matching failed-run-cleanup-guard.py's own basename-based wrapper
    detection. Only feeds the deferral computation in main() — head() itself,
    and every other caller of it, still compares raw tokens, so no existing
    deny/ask verdict changes because of this.
    """
    normalized = list(words)
    i = 0
    n = len(normalized)
    while i < n:
        t = normalized[i]
        if ASSIGNMENT_PREFIX.match(t):
            i += 1
            continue
        basename = os.path.basename(t) if os.path.sep in t else t
        if basename in WRAPPERS:
            normalized[i] = basename
            i += 1
            value_flags = WRAPPER_VALUE_FLAGS.get(basename, set())
            while i < n:
                a = normalized[i]
                if a == "--":
                    i += 1
                    break
                if a == "-" or not a.startswith("-"):
                    break
                i += 1
                if a in value_flags:
                    i += 1  # consume the option's value token
            continue
        if t in ("mise", "asdf") and i + 1 < n and normalized[i + 1] == "exec":
            i += 2
            while i < n and normalized[i] != "--":
                i += 1
            i += 1  # step past the `--`
            continue
        break
    return head(normalized)


def _expand_short_clusters(args):
    """Split a clustered short-option token (`-dr`) into its individual
    letters (`-d`, `-r`), the same expansion failed-run-cleanup-guard.py's
    own classify() applies, so a flag bundled into a cluster is still found
    by has(). `--` stops expansion (options after it are operands, not
    flags) and `--long` spellings are left untouched. Only used by
    matches_target_shape()'s S2 shape match; check_git()'s own has()/
    short_flags() calls are untouched, so no existing verdict changes.
    """
    out = []
    stop = False
    for a in args:
        if stop or not re.fullmatch(r"-[A-Za-z]+", a):
            out.append(a)
        else:
            out.extend(f"-{c}" for c in a[1:])
        if a == "--":
            stop = True
    return out


def git_subcommand(args):
    """Strip git's global options and return (subcommand, its args).

    Mirrored in failed-run-cleanup-guard.py's own git_subcommand() (used
    inside its classify()) — keep both in sync. That mirror does not know
    about `Tok.substitution_only`; the skip added here for it is local to
    this file and does not change the shape of the return value, which
    stays the 2-tuple both files already agree on. The same holds for the
    git route (FR2, main(), route_substitution_headed_statement()): offering
    an ARGS list that starts beyond a statically-unknown command word —
    rather than always starting right after a literal `git` token — is a
    caller-side change in main(), not a change to this function's own
    signature or behaviour. task0001 first built that route on the
    remainder's own shape; task0002 rebuilt it around statically read
    command-name evidence (read_command_name_evidence(),
    route_substitution_headed_statement()) and folded the dispatch into one
    function. Both the routing logic and the evidence reader it calls are
    equally local to this file — the mirror carries neither.

    A token flagged `.substitution_only` sitting where a global option or
    the subcommand itself would be is skipped, the same reasoning head()
    applies to a command-position substitution.
    """
    i = 0
    while i < len(args):
        a = args[i]
        if getattr(a, "substitution_only", False):
            i += 1
            continue
        if a in ("-C", "-c", "--git-dir", "--work-tree", "--namespace"):
            i += 2
            continue
        if a.startswith("--git-dir=") or a.startswith("--work-tree="):
            i += 1
            continue
        if a.startswith("-"):
            i += 1
            continue
        return a, args[i + 1 :]
    return None, []


def has(args, *flags):
    return any(a in flags for a in args)


def short_flags(args):
    """Letters of clustered short flags, e.g. `-rf` -> {'r','f'}."""
    out = set()
    for a in args:
        if a.startswith("-") and not a.startswith("--"):
            out.update(a[1:])
    return out


# Option words each resolver head accepts between the head and NAME, in the
# only order they are accepted. Every word is compared exactly.
_RESOLVER_OPTION_RUNS = {
    "which": ((), ("-a",), ("--",), ("-a", "--")),
    "command": (("-v",), ("-v", "--")),
    "printf": ((),),
}


def read_command_name_evidence(raw_body):
    """Read a command name out of RAW_BODY, or return None ("unreadable")
    when it cannot be read (task0002 FR11; narrowed to resolver forms by
    destructive-guard-resolver-only-evidence).

    RAW_BODY is the raw text of the substitution that sat at a statement's
    command-word position — recovered by _strip_unresolved_marks()'s
    occurrence-order mapping (see that function's docstring) and carried on
    the skipped token as `.raw_substitution_body` — or None when that
    mapping could not attribute a single raw occurrence to the token (no
    substitution reachable, several concatenated into one whole word, or
    nesting left the raw extent indeterminable; see that docstring for each
    case).

    String processing only: no substitution is evaluated, no subprocess is
    launched, no path is resolved or stat-ed, nothing is read from the
    filesystem (R1, NFR1). A body is evidence only when it is a resolver
    form that prints the name of the command to run — a body in which an
    rm/git word appears as some other command's own argument (`dirname
    /opt/rm`, `ls -d /usr/bin/rm`, `echo rm`) must not produce a route entry.

    Reading, in order:
    1. RAW_BODY is None, or empty/whitespace-only once stripped: unreadable.
       Bash removes backslash-newline before it reads, so the pairs
       (continuation lines) are taken out of RAW_BODY first: `r\\<newline>m`
       is the word `rm`. A backslash that is itself escaped does not start a
       continuation.
    2. Leading and trailing whitespace, newlines included, is dropped.
    3. A body that still holds a newline is unreadable.
    4. The body is split into words on spaces and tabs only; a run of spaces
       and tabs is one separator and no other character separates words.
    5. The words must be one of these resolver forms, where NAME is exactly
       one word. Every other word is compared exactly; a different option
       word, a different order, a second operand, a path-form `command` or
       `printf`, or any other head is unreadable:
         which NAME, which -a NAME, which -- NAME, which -a -- NAME
           (the head is `which`, or a word containing `/` whose last path
           segment is exactly `which`; with both options only the order
           `-a --` is read)
         command -v NAME, command -v -- NAME
         printf NAME
    6. NAME begins with `-`: unreadable — a real shell could never use an
       option spelling as a command name.
    7. Otherwise, the last path segment of NAME (`os.path.basename`) — an
       absolute or relative path (`/usr/bin/rm`) reads the same as the bare
       name, matching how a real shell would resolve it. A last segment that
       comes out empty (NAME ended in a path separator, naming no file) is
       unreadable too.
    """
    if raw_body is None:
        return None
    body = _ESCAPE_OR_CONTINUATION.sub(
        lambda m: "" if m.group(1) is not None else m.group(), raw_body
    ).strip()
    if not body or "\n" in body:
        return None
    words = [w for w in re.split(r"[ \t]+", body) if w]
    head = words[0]
    if "/" in head and os.path.basename(head) == "which":
        head = "which"
    runs = _RESOLVER_OPTION_RUNS.get(head)
    if runs is None:
        return None
    operands = words[1:]
    for run in runs:
        if len(operands) == len(run) + 1 and tuple(operands[:-1]) == run:
            name = operands[-1]
            break
    else:
        return None
    if name.startswith("-"):
        return None
    return os.path.basename(name) or None


def route_substitution_headed_statement(
    remainder, raw_body, segment, anchor, note_rm_invocation
):
    """The single entry point for a statement whose command-word position
    held a substitution token that _skip_to_command_word() skipped
    (task0002 FR1/FR2/FR3/FR11/FR13 — supersedes task0001's shape-based
    pre-gates, both removed: the dash-leading pre-gate and the recursion-
    AND-force-AND-operand pre-screen _rm_route_candidate() used to apply).

    ANCHOR is the origin position of that substitution token — the token
    whose body was read as command-name evidence — which is where this rm
    invocation sits in the original command string (token_position()).
    NOTE_RM_INVOCATION is main()'s registration callback: called once with
    ANCHOR, only on the branch that actually reaches check_rm(), so a
    substitution-headed statement that evidences "git" or nothing readable
    is never an rm invocation. The callback only RECORDS the invocation:
    this function never assigns or consumes an ordinal, because ordinals are
    assigned only after the whole command is scanned (main()). The rm
    invocation this route establishes is the statement's one rm invocation:
    when the statement's written command word is also `rm` (`$(printf rm)
    rm -rf x`), main() does not run the plain route for it, so the statement
    gets one ordinal across both routes. The written `rm` word, when there
    is one, is the first operand of REMAINDER and is numbered and judged as
    such.

    REMAINDER is the statement's own tokens from that skip point onward —
    exactly what would be `args` for the plain spelling of the read command
    name (task0001 FR1/FR2, AS-3), written command word included. RAW_BODY
    is the raw text of the substitution that sat there (see
    read_command_name_evidence()). SEGMENT is passed through to check_git()
    unchanged, matching its existing signature.

    Returns check_rm()'s own list of records for main() to pool (D6) when
    evidence reads as "rm"; calls check_git() when evidence reads as "git"
    (an `ask` it reaches is held, hold_ask(), and the call returns; a `deny`
    still decide()s and exits directly); returns [] — no route entered, no
    decision — when evidence reads as anything else, or is
    unreadable (R4:
    falls open, never `ask`; a fallback `ask` would demote to `deny`
    unattended and halt normal operation, NFR3). Two forms are therefore
    left `allow` by design and declared as this hook's out-of-scope range
    rather than treated as an oversight (FR7): a substitution-headed form
    whose command name cannot be read this way, and (unrelated to this
    function — see extract_shell_payload()) a form whose substitution
    *result* becomes the script body.

    R2/R3: the command name read here is the ONLY entry condition — the
    remaining tokens' flag shape is never consulted to decide whether to
    enter a route. Once entered, REMAINDER is handed to the existing shape
    matcher completely unfiltered; no route-side floor is added, so the
    matcher's own threshold and its own safe-route exceptions decide
    exactly as they do for the plain spelling of the same command (R6,
    NFR7) — this is what makes the substitution-headed spelling never
    stricter than the plain one hold by construction rather than by
    inspection. R5: no new tier, no new reason id — whatever the matcher
    returns is what is returned or decided.
    """
    name = read_command_name_evidence(raw_body)
    if name == "rm":
        note_rm_invocation(anchor)
        return check_rm(remainder, anchor)
    if name == "git":
        check_git(remainder, segment)
    return []


def check_git(args, segment):
    sub, rest = git_subcommand(args)
    if sub is None:
        return

    if sub == "push":
        if has(rest, "--force", "-f") or any(
            a.startswith("--force-with-lease") for a in rest
        ):
            decide("deny", "git-force-push", "force push はリモート履歴を巻き戻す。")
        if has(rest, "--delete", "-d") or any(
            a.startswith(":") and len(a) > 1 for a in rest
        ):
            decide("deny", "git-remote-delete", "リモートブランチ/タグの削除。")
        if has(rest, "--mirror"):
            decide(
                "deny", "git-force-push", "`--mirror` はリモートの ref を丸ごと置き換える。"
            )

    if sub == "tag" and has(rest, "-d", "--delete"):
        decide("deny", "git-tag-delete", "タグの削除。")

    if sub == "branch" and (
        has(rest, "-D") or (has(rest, "-d", "--delete") and has(rest, "--force"))
    ):
        decide(
            "deny",
            "git-branch-force-delete",
            "未マージのブランチを強制削除する（`-D`）。到達不能なコミットが残る。",
        )

    if sub == "reset" and has(rest, "--hard"):
        target = [a for a in rest if not a.startswith("-")]
        if len(target) == 1 and EM_WORKFLOW_REF.match(target[0]):
            return  # em-workflow exit-4 recovery — worktree resync, nothing lost
        decide(
            "deny",
            "git-reset-hard",
            "`reset --hard` は未コミットの変更を復元不能に捨てる。"
            "個別ファイルなら `git checkout -- <path>` を使う。",
        )

    if sub == "clean" and (short_flags(rest) & {"f", "x"} or has(rest, "--force")):
        decide(
            "deny",
            "git-clean",
            "`git clean` は untracked ファイルを削除する。stash では復元できない。",
        )

    if sub in ("checkout", "restore"):
        targets = [a for a in rest if not a.startswith("-")]
        if "." in targets or (sub == "restore" and not targets):
            decide(
                "deny",
                "git-discard-tree",
                f"`git {sub} .` は作業ツリー全体の変更を捨てる。パスを個別に指定する。",
            )

    if sub == "stash" and rest[:1] and rest[0] in ("drop", "clear"):
        decide(
            "deny",
            "git-stash-drop",
            "stash の破棄。linked worktree は stash を共有するので影響範囲が広い。",
        )

    if sub == "worktree" and rest[:1] == ["remove"] and has(rest, "--force", "-f"):
        decide(
            "deny",
            "git-worktree-force-remove",
            "`--force` 付きの worktree 削除は未コミットの変更ごと消す。",
        )

    if sub == "commit":
        if has(rest, "--no-verify", "-n"):
            decide(
                "deny",
                "git-no-verify",
                "`--no-verify` は pre-commit フックを飛ばす。"
                "このマシンでは gitleaks のシークレット検査がそこに載っている。",
            )
        if has(rest, "--amend"):
            hold_ask(
                "git-amend",
                "`--amend` は既存コミットを書き換える。push 済みかどうかは"
                "コマンドだけでは判定できない。",
            )

    if sub in ("filter-branch", "filter-repo"):
        decide("deny", "git-history-rewrite", "履歴の一括書き換え。")

    if (sub == "reflog" and has(rest, "--expire=now")) or (
        sub == "gc" and has(rest, "--prune=now")
    ):
        decide(
            "deny",
            "git-reflog-expire",
            "reflog/到達不能オブジェクトの即時破棄。復旧手段がなくなる。",
        )


_GIO = None


def gio_available():
    """Whether `gio` is on PATH. Probed once, and only on a deny path."""
    global _GIO
    if _GIO is None:
        _GIO = shutil.which("gio") is not None
    return _GIO


DELETION_PLACEHOLDER = "<対象>"

# The gio-versus-mv branch selection below (gio on PATH, target under HOME,
# control characters in the target) is unchanged by task0001; only the
# rendering of the chosen alternative changed — a fixed placeholder stands in
# for the target instead of the target's own text (FR4).


def deletion_alternative(target):
    """A concrete command TEMPLATE to offer in place of the delete being
    refused — never the target's own text (task0001 FR4): the caller already
    designates the target by position (rm_target_designation()), so this
    function only needs to pick WHICH template applies.

    `gio trash` is the good outcome: it records the original path and the
    deletion time under ~/.local/share/Trash, so the file can be restored from
    the desktop trash. The trash cannot span filesystems, though, so it only
    works below $HOME — outside that, and when gio is not installed at all,
    the honest suggestion is a move to somewhere the file survives.

    The point is that the agent can read this, rewrite the command itself and
    keep going. `gio trash` and `mv` are not `rm`, so neither comes back here.
    """
    path = os.path.abspath(os.path.expanduser(target))
    home = os.path.expanduser("~")
    if any(ord(c) < 0x20 or ord(c) == 0x7F for c in path):
        return "パスに制御文字が含まれているため、安全な代替コマンドを提示できない。手動で確認する。"
    if not gio_available():
        return f"`mv -- {DELETION_PLACEHOLDER} /tmp/` で退避する（gio が無いのでゴミ箱は使えない）。"
    if path == home or path.startswith(home + os.sep):
        return f"`gio trash -- {DELETION_PLACEHOLDER}` に書き換える（復元情報が残り、ゴミ箱から戻せる）。"
    return (
        f"`mv -- {DELETION_PLACEHOLDER} /tmp/` で退避する"
        f"（$HOME の外はゴミ箱がファイルシステムをまたげないので `gio trash` は失敗する）。"
    )


def _is_dotglob_component(component):
    """Whether COMPONENT both starts with `.` and carries a glob wildcard —
    the one shape a glob component can use to reach a parent reference
    (`.*` matches `..`; a bare `*` cannot, since shell globbing skips
    dotfiles). Excluded from the safe-root exception wherever it appears
    below a matching root — see safe_delete_target().
    """
    return component.startswith(".") and bool(GLOB_CHARS.search(component))


def _has_parent_ref_component(token):
    """Whether TOKEN's path, split on `/`, contains a literal `..` segment.

    Checked on the RAW token, before normalize_candidate() folds `..` away —
    folding a parent reference past an unresolved glob component is not
    trustworthy (the glob's actual match is unknown at check time), so
    check_rm() judges this combination unresolvable instead of trusting the
    fold.
    """
    return ".." in token.split("/")


def safe_delete_target(normalized):
    """Whether NORMALIZED — already home-expanded and lexically folded by
    normalize_candidate() — is contained in a safe root, per the two-class
    vocabulary in SAFE_DELETE_BUILD_ARTIFACTS / SAFE_DELETE_SCRATCH_ROOTS_*.
    Pure string comparison; the filesystem is never consulted.
    """
    if normalized.startswith("/"):
        for root in SAFE_DELETE_SCRATCH_ROOTS_ABS:
            if normalized == root:
                return False  # the root itself is never safe
            if normalized.startswith(root + "/"):
                rest = normalized[len(root) + 1 :].split("/")
                return not any(_is_dotglob_component(c) for c in rest)
        return False
    parts = normalized.split("/")
    head, rest = parts[0], parts[1:]
    if head in SAFE_DELETE_BUILD_ARTIFACTS:
        return not any(_is_dotglob_component(c) for c in rest)
    if head in SAFE_DELETE_SCRATCH_ROOTS_REL:
        if not rest:
            return False  # the root itself is never safe
        return not any(_is_dotglob_component(c) for c in rest)
    return False


# Tier ranking for D6's cross-target/cross-segment selection: `deny` outranks
# `ask`, `ask` outranks the implicit `allow` of no decision at all.
DECISION_RANK = {"allow": 0, "ask": 1, "deny": 2}

# The root/home shape check_rm() denies outright, matched against the RAW
# token before anything else — see check_rm()'s docstring, step 2.
RM_ROOT_SHAPE = re.compile(r"/+|/\*|~|~/|\$HOME/?")


def rm_target_designation(invocation_ordinal, target_number, substitution_only=False):
    """A hook-authored designation naming a target's POSITION instead of its
    text (task0001 FR4, "Target designation" contract): the
    INVOCATION_ORDINALth `rm` invocation of the command (1-based) and the
    TARGET_NUMBERth operand of that invocation (1-based). Both are positions
    in the ORIGINAL command string read left to right, not the order the
    hook happened to reach them:

    - The ordinal of an rm invocation is assigned only after the whole
      command is scanned, by sorting every invocation's anchor token by its
      origin position in the original command string (statements()): the
      written `rm` command word for a plain invocation, the substitution
      token for a substitution-headed one (route_substitution_headed_
      statement()). A statement is one invocation however many routes judge
      it — a statement reaching both the substitution route and the plain
      route gets one ordinal — and an rm inside a substitution body, a
      `-c` / eval / here-string payload or a heredoc body is ordered by
      where that text was written. render_rm_decisions() calls this function
      once the ordinals exist.
    - The number of a target is its operand position in that invocation's
      own operand list (check_rm()): before the first `--`, a word starting
      with `-` is an option and is not counted; the first `--` itself is not
      counted; after it every word is counted, `-`-leading words and further
      `--` included, and a dash-leading operand after `--` is judged like
      any other operand (check_rm()). A word that is operator syntax is
      never counted.

    Two different targets never receive the same designation: a target is
    identified by (invocation, operand position), and each invocation has its
    own ordinal. Both are pure functions of the command text, so the same
    command always yields the same designation for the same target (NFR2).

    Contains no character taken from the target, with one exception: a
    target built entirely from command substitution (SUBSTITUTION_ONLY, the
    token's `.substitution_only`) may show the fixed stand-in the hook
    already writes for that case
    (SUBSTITUTION_STANDIN, SPEC.md a3) next to the position — that text is
    hook-authored and constant, never copied from the target. That suffix
    uses ASCII square brackets rather than the full-width parentheses every
    caller below wraps the whole designation in, so the two never nest into
    an unreadable "（…（…）…）" when both apply to the same target.
    """
    designation = f"{invocation_ordinal}番目のrmの{target_number}番目の対象"
    if substitution_only:
        designation += f"[`{SUBSTITUTION_STANDIN}`]"
    return designation


# Message forms of one judged rm target (_RmRecord.form).
RM_FORM_ROOT = "root"
RM_FORM_EXPANSION = "expansion"
RM_FORM_GLOB_PARENT = "glob-parent"
RM_FORM_GLOB = "glob"
RM_FORM_LOST_EVIDENCE = "lost-evidence"
RM_FORM_OUTSIDE_SCRATCH = "outside-scratch"


class _RmRecord:
    """One judged rm target's decision, before any numbering or rendering:
    its TIER and RULE, the ANCHOR (origin position) of the rm invocation it
    belongs to, its operand NUMBER within that invocation, and exactly what
    its single-target message needs — FORM (which message applies), ROOT_
    TOKEN (the raw token, `rm-root` only), SUBSTITUTION_ONLY (whether the
    designation shows the fixed stand-in) and TEMPLATE (the deletion
    alternative text of a plain rm-recursive target, else None). It holds no
    ordinal and no rendered text: both exist only after the whole command is
    scanned (render_rm_decisions())."""

    __slots__ = (
        "tier", "rule", "anchor", "number", "form", "root_token",
        "substitution_only", "template",
    )

    def __init__(
        self, tier, rule, anchor, number, form, root_token=None,
        substitution_only=False, template=None,
    ):
        self.tier = tier
        self.rule = rule
        self.anchor = anchor
        self.number = number
        self.form = form
        self.root_token = root_token
        self.substitution_only = substitution_only
        self.template = template


def _number_rm_operands(args):
    """[(operand number, token)] for ARGS, the operand basis of one rm
    invocation, numbered left to right with the `--` rule: before the first
    `--` a word starting with `-` is an option and is not counted (a lone `-`
    included); the first `--` itself is not counted; after it every word is
    counted — words starting with `-` and further `--` included. A word that
    is operator syntax (`.is_operator`) is never counted, anywhere."""
    numbered = []
    count = 0
    options_ended = False
    for a in args:
        if getattr(a, "is_operator", False):
            continue
        if not options_ended:
            if a == "--":
                options_ended = True
                continue
            if a.startswith("-"):
                continue
        count += 1
        numbered.append((count, a))
    return numbered


def _rm_single_target_message(record, designation):
    """The single-target reason text of RECORD, byte-for-byte what the hook
    wrote for the same target when it named a position (A5)."""
    form = record.form
    if form == RM_FORM_ROOT:
        return f"削除対象が `{record.root_token}` — ホーム/ルート全体に届く。"
    if form == RM_FORM_EXPANSION:
        return (
            f"再帰削除の対象（{designation}）が変数/コマンド置換で、影響範囲を静的に確定できない。"
            f"展開後の実パスをコマンドに直接書いて撃ち直すと確認不要になる。"
        )
    if form == RM_FORM_GLOB_PARENT:
        return (
            f"再帰削除の対象（{designation}）はグロブと親参照(`..`)が混在し、"
            f"グロブの展開結果によって実際の削除範囲が変わるため静的に確定できない。"
            f"展開後の実パスをコマンドに直接書いて撃ち直すと確認不要になる。"
        )
    if form == RM_FORM_GLOB:
        return (
            f"再帰削除の対象（{designation}）がグロブで、影響範囲を静的に確定できない。"
            f"展開後の実パスをコマンドに直接書いて撃ち直すと確認不要になる。"
        )
    if form == RM_FORM_LOST_EVIDENCE:
        return (
            f"`rm -r` の対象（{designation}）は一部がコマンド置換によるもので、"
            f"実際の削除範囲を静的に確定できない。置換を展開した実パスを"
            f"コマンドに直接書いて撃ち直す。"
        )
    return f"`rm -r` の対象（{designation}）はスクラッチ領域の外。{record.template}"


def render_rm_decisions(invocations, records):
    """Number and render the rm decisions of a fully scanned command: the
    point where ordinals exist at all.

    INVOCATIONS is the anchor (origin position) of every rm invocation main()
    established — including one that produced no record — and RECORDS every
    _RmRecord check_rm() collected. Every invocation gets an ordinal, 1..n in
    ascending anchor order, i.e. in the order the anchor tokens stand in the
    original command string. Records with the same (invocation, operand
    number) are the same token judged the same way and collapse into one.
    Returns [(tier, rule, name, message, template)], ascending by (ordinal,
    operand number), for strongest_rm_decision(): NAME is the designation
    (rm_target_designation()) — or the raw token for an `rm-root` record —
    MESSAGE the single-target reason text, and TEMPLATE the deletion
    alternative for a plain rm-recursive target (None for every other form).
    """
    ordinal_of = {
        anchor: ordinal
        for ordinal, anchor in enumerate(sorted(set(invocations)), start=1)
    }
    unique = {}
    for record in records:
        unique.setdefault((record.anchor, record.number), record)
    rendered = []
    for record in sorted(
        unique.values(), key=lambda r: (ordinal_of[r.anchor], r.number)
    ):
        designation = rm_target_designation(
            ordinal_of[record.anchor], record.number, record.substitution_only
        )
        name = record.root_token if record.form == RM_FORM_ROOT else designation
        template = record.template if record.form == RM_FORM_OUTSIDE_SCRATCH else None
        rendered.append(
            (
                record.tier,
                record.rule,
                name,
                _rm_single_target_message(record, designation),
                template,
            )
        )
    return rendered


def check_rm(args, anchor):
    """Return the decision every target of one `rm` invocation warrants, as
    a list of _RmRecord — never emits, never exits, never assigns an
    ordinal. A check that emitted the first decision it reached let an
    `ask` on an early target end the scan, so a later target — or, once the
    caller folds multiple calls together, a later segment — that warranted
    `deny` was approved along with it (D6). Collecting every target's
    decision here, uncollapsed, is what lets the caller (main()) evaluate
    every target of every segment before picking the strongest one and
    emitting once.

    ARGS is the invocation's operand basis: the REMAINDER of a
    substitution-headed statement (its written `rm` word, when present, is
    its first operand), or the ARGS of a plain `rm` command word. ANCHOR is
    the invocation's origin position (token_position() of the written `rm`
    word, or of the substitution token on the substitution route) and goes
    into every record: it, not an ordinal, is what ties a target to its
    invocation, because ordinals exist only after the whole command is
    scanned (render_rm_decisions(), which also renders the designations and
    messages). Each record carries its target's operand number, counted by
    _number_rm_operands(): before the first `--` a word starting with `-` is
    an option and is not counted, the first `--` is not counted, and after it
    every word is counted, `-`-leading words and further `--` included. The
    set of targets JUDGED is the set of counted operands — every operand
    _number_rm_operands() counts, operator syntax never being counted — so
    a dash-leading operand after `--` is judged like any other target; a
    dash-leading word before the first `--` is an option, neither counted
    nor judged. The `rm-root` decision keeps naming its RAW token verbatim
    (SPEC.md a2, fixed RM_ROOT_SHAPE vocabulary only, never free text).

    Per target, in this order (IMPLEMENTATION.md "Recursive-delete check"),
    unchanged from before D6 except that each step now APPENDS instead of
    deciding:

    1. Zero targets — empty list, unchanged.
    2. Root/home target (RM_ROOT_SHAPE) — judged on the RAW token, before
       anything below; reused unchanged so its `rm-root` reason id
       survives. A target already decided here is skipped by the
       remaining steps, matching the priority a single early decide() call
       used to give it.
    3. Unresolved — a variable expansion or command substitution still
       present in the token (UNRESOLVED_EXPANSION), a positional/special
       parameter form (UNRESOLVED_PARAM), a tilde form the normalizer does
       not expand (UNRESOLVED_TILDE), or a token whose value is entirely
       fabricated because the word it stands in for was built solely from
       one or more command substitutions with nothing else in it
       (`.substitution_only`, task0001 Design Part 1/3) — is unresolvable
       regardless of how it looks, and never reaches the safe exception.
       There is no path text to normalize for a `.substitution_only` target,
       so it is judged here, before step 4, on the same footing as the
       other three shapes; it shares their sentence because the sentence
       already covers both a variable expansion and a command substitution.
       A glob mixed with a literal `..` component is unresolvable for the
       same reason folding cannot be trusted there
       (_has_parent_ref_component()) — a PURE glob is not caught here; see
       step 6.
    4. Lexical normalization (normalize_candidate()) — filesystem-free — of
       the target as bash passes it to `rm`: a `\\r` at its end, which the
       word matching disregards (_disregard_trailing_cr()), is part of it
       here (_as_bash_receives(), task0008). `build\\r` is therefore not the
       build artifact `build`, and `/tmp/x\\r` is still below `/tmp`.
    5. A relative target still starting with `..` after normalization has
       nowhere left to fold and is not safe; it falls straight through to
       step 7 exactly as containment failure would, so no separate branch
       is needed for it.
    6. Component-wise containment (safe_delete_target()) against the
       normalized target — SKIPPED when the lexing layer marked this
       token's text as evidence it lost to a substitution adjacent to other
       text in the same word (`.unresolved`, D7): folding a parent
       reference past that residue is not trustworthy, so it must not be
       allowed to land in the safe exception. A pure glob (no expansion, no
       parent reference, no lost evidence) still reaches this step and can
       still land in the safe exception (e.g. `dist/*`).
    7. Otherwise: a glob remaining in the RAW token is still unresolved
       (ask); anything else is a genuine recursive delete (deny) — the same
       tier a `.unresolved` target with no glob has always reached here,
       including the pre-existing pinned `deny` for a substitution-adjacent
       shape (task0001's `$(pwd)/build`); task0003 leaves this tier alone.
       The REASON differs for a `.unresolved` target, though (task0003
       Design Part 2): step 6 already established that its safe-root
       exception was suppressed because evidence was LOST, not because its
       real text actually sits outside every safe root, so the message
       states the substitution fact — part of the target comes from a
       command substitution and its range cannot be confirmed statically —
       instead of an assertion about position that may not hold for this
       input. A target with no lost evidence keeps the original wording,
       verbatim.
    """
    flags = short_flags(args)
    recursive = "r" in flags or "R" in flags or has(args, "--recursive")
    # A bare, unquoted grouping token (a subshell's trailing `)`, say, in
    # `(rm -rf $X)` with nothing after it) tokenizes as its own word and
    # lands in ARGS with no leading `-`, same shape as a real target —
    # `.is_operator` (Tok, set by the tracking lexer) is what tells the two
    # apart; a quoted `")"` is a real word and never carries it, and
    # _number_rm_operands() never counts it. Evaluating every target now that
    # D6 no longer exits on the first decision would otherwise let this
    # artifact outvote a real target under it. A target is every counted
    # operand, so a dash-leading operand after `--` is judged like any other
    # target; a dash-leading word before the first `--` is an option and is
    # not counted.
    targets = _number_rm_operands(args)

    if not targets:
        return []

    records = []
    root_hit = set()
    for number, t in targets:
        if RM_ROOT_SHAPE.fullmatch(t):
            records.append(
                _RmRecord(
                    "deny", "rm-root", anchor, number, RM_FORM_ROOT,
                    root_token=str(t),
                )
            )
            root_hit.add(t)
    if not recursive:
        return records

    for number, t in targets:
        if t in root_hit:
            continue
        substitution_only = getattr(t, "substitution_only", False)
        unresolved = getattr(t, "unresolved", False)
        if (
            substitution_only
            or UNRESOLVED_EXPANSION.search(t)
            or UNRESOLVED_PARAM.search(t)
            or UNRESOLVED_TILDE.search(t)
        ):
            records.append(
                _RmRecord(
                    "ask", "rm-unresolvable", anchor, number, RM_FORM_EXPANSION,
                    substitution_only=substitution_only,
                )
            )
            continue
        if GLOB_CHARS.search(t) and _has_parent_ref_component(t):
            records.append(
                _RmRecord(
                    "ask", "rm-unresolvable", anchor, number, RM_FORM_GLOB_PARENT
                )
            )
            continue
        # The exception reads the target as bash passes it to `rm`, a trailing
        # `\r` included (task0008): `build\r` is not the build artifact
        # `build`. Every check above and below may go without it, because
        # they lead to ask or deny only.
        normalized = normalize_candidate(_as_bash_receives(t))
        if not unresolved and safe_delete_target(normalized):
            continue
        if GLOB_CHARS.search(t):
            records.append(
                _RmRecord("ask", "rm-unresolvable", anchor, number, RM_FORM_GLOB)
            )
            continue
        if unresolved:
            # task0003 Design Part 2: this target reached `deny` because its
            # safe-root exception was suppressed by lost evidence (step 6),
            # not because its real text is actually outside every safe root
            # — that may or may not be true, and the old wording below
            # asserted it regardless. State the fact that IS true instead.
            records.append(
                _RmRecord(
                    "deny", "rm-recursive", anchor, number, RM_FORM_LOST_EVIDENCE
                )
            )
        else:
            records.append(
                _RmRecord(
                    "deny", "rm-recursive", anchor, number, RM_FORM_OUTSIDE_SCRATCH,
                    template=deletion_alternative(t),
                )
            )
    return records


def strongest_rm_decision(decisions):
    """Pick the strongest decision across every (tier, rule, name, message,
    template) tuple render_rm_decisions() produced — possibly pooled across
    several `rm` invocations in different segments of one compound command,
    already ascending by (ordinal, operand number) — and return (tier, rule,
    message) for main() to emit, or None when nothing was collected (D6).
    The winning tier is the highest rank; the rule is `rm-root` when any
    winner is `rm-root` (the same priority a single target used to get from
    being checked first, before D6 separated evaluation from emission), else
    the winners' common rule.

    One winner: its single-target message is the reason, unchanged (A5). Two
    or more: the combined reason is a lead statement that several targets
    reached the same decision strength, one entry per winner in the winners'
    order, and a closing instruction to rewrite each target into a safe form
    and retry. An entry starts with the winner's NAME — its designation
    (rm_target_designation()), or the raw RM_ROOT_SHAPE token for `rm-root`
    (SPEC.md a2), not repeated when an earlier entry already has that name —
    and, for a plain rm-recursive winner (the one whose single-target message
    carries a deletion template), is followed immediately by that same
    template, so every plain rm-recursive designation is paired with its
    template and the next entry's name follows it. `rm-root`,
    `rm-unresolvable` and rm-recursive-with-lost-evidence winners have no
    template and get none. Each designation appears exactly once (the
    records were already collapsed per invocation and operand number), and no
    character of any target's text reaches the reason (task0001 FR4):
    templates carry the fixed placeholder, never the target.
    """
    if not decisions:
        return None
    top_rank = max(DECISION_RANK[d[0]] for d in decisions)
    winners = [d for d in decisions if DECISION_RANK[d[0]] == top_rank]
    tier = winners[0][0]
    rule = next((d[1] for d in winners if d[1] == "rm-root"), winners[0][1])
    if len(winners) == 1:
        return tier, rule, winners[0][3]
    entries = []
    named = set()
    for _, _, name, _, template in winners:
        if name in named:
            continue
        named.add(name)
        entries.append(f"{name} — {template}" if template else f"{name}。")
    listing = " ".join(entries)
    return (
        tier,
        rule,
        f"再帰削除の複数対象が同じ強さの判定に達した: {listing} "
        f"それぞれ個別に安全な経路へ書き換えて撃ち直すと確認不要になる。",
    )


def check_file_destruction(word, args, segment):
    if word == "shred":
        decide("deny", "shred", "`shred` は上書き消去で復元できない。")
    if word == "dd" and any(a.startswith("of=") for a in args):
        decide("deny", "dd-write", "`dd of=` は対象を直接上書きする。")
    if word == "truncate" and has(args, "-s", "--size"):
        decide("deny", "truncate", "`truncate` は既存ファイルを切り詰める。")
    if word == "mkfs" or word.startswith("mkfs."):
        decide("deny", "mkfs", "ファイルシステムの作成はデバイス上の全データを消す。")
    if word == "find" and (has(args, "-delete") or "rm" in args):
        decide(
            "deny",
            "find-delete",
            "`find` による一括削除は対象一覧を事前に確認できない。"
            "`find` で列挙してから個別に消す。",
        )
    if word == "rsync" and has(args, "--delete", "--delete-after", "--delete-before"):
        decide("deny", "rsync-delete", "`rsync --delete` は宛先にしかないファイルを消す。")
    if word in ("tar", "unzip") and has(args, "-o", "--overwrite"):
        hold_ask(
            "archive-overwrite", "アーカイブ展開が既存ファイルを無条件で上書きする。"
        )


def redirect_write_targets(redirects):
    """Return the target-side token of each write-shaped redirect in REDIRECTS.

    REDIRECTS is split_redirects()'s flat token list: an optional leading fd
    digit, then an operator token, then its target, repeated in order. An
    operator starting with `<` is normally an input form (plain redirect,
    here-doc, here-string, fd-dup-input) and contributes nothing — that data
    is read, not written, and must stay out of the write-target set. The one
    exception is `<>`, which opens its target for both reading and writing;
    its target does enter the result. Every other operator's target enters
    the result too, including the bare descriptor number that is the
    "target" of a descriptor-duplicating redirect (`2>&1`); it is not a
    path, but neither detection pattern below will match it.
    """
    out = []
    i = 0
    while i < len(redirects):
        t = redirects[i]
        if REDIRECT.fullmatch(t):
            is_readwrite = READWRITE_REDIRECT.fullmatch(t) is not None
            if (not t.startswith("<") or is_readwrite) and i + 1 < len(redirects):
                out.append(redirects[i + 1])
            i += 2
        else:
            i += 1  # a leading fd digit belonging to the next operator
    return out


def flag_destinations(args):
    """Return the values of target-directory flags (TARGET_DIR_FLAGS) among
    ARGS, covering every GNU getopt spelling: a separate token (`-t DIR`),
    the value-attached short form (`-tDIR`), a short-option cluster
    (`-rt DIR` / `-rtDIR`), the attached `=` form
    (`--target-directory=DIR`), and unambiguous long-option abbreviations
    (`--target-dir DIR`). The flag's own token never enters the result —
    only its value does.
    """
    out = []
    i = 0
    while i < len(args):
        a = args[i]
        if a.startswith("--"):
            name, sep, val = a.partition("=")
            if len(name) > 2 and "--target-directory".startswith(name):
                if sep:
                    out.append(val)
                    i += 1
                    continue
                if i + 1 < len(args):
                    out.append(args[i + 1])
                i += 2
                continue
            i += 1
            continue
        if a.startswith("-") and len(a) > 1 and "t" in a[1:]:
            idx = a.index("t", 1)
            rest = a[idx + 1 :]
            if rest:
                out.append(rest)
                i += 1
                continue
            if i + 1 < len(args):
                out.append(args[i + 1])
            i += 2
            continue
        i += 1
    return out


def flag_value_destinations(word, args):
    """Return the values of WORD's flag-carried destination flags (per
    FLAG_DEST_FLAGS) among ARGS, covering every spelling GNU-style tools
    accept: a separate token (`-d DIR`), the value-attached short form
    (`-dDIR`, possibly at the tail of a short-option cluster) and the
    attached `=` long form (`--output=FILE`). Mirrors
    flag_destinations()'s handling of `-t`/`--target-directory`, restricted
    to the flag spellings WORD actually accepts.
    """
    flags = FLAG_DEST_FLAGS.get(word)
    if not flags:
        return []
    short_chars = {
        f[1] for f in flags if len(f) == 2 and f.startswith("-") and not f.startswith("--")
    }
    out = []
    i = 0
    while i < len(args):
        a = args[i]
        if a in flags:
            if i + 1 < len(args):
                out.append(args[i + 1])
            i += 2
            continue
        matched = False
        for f in flags:
            if f.startswith("--") and a.startswith(f + "="):
                out.append(a.split("=", 1)[1])
                matched = True
                break
        if matched:
            i += 1
            continue
        if short_chars and a.startswith("-") and not a.startswith("--") and len(a) > 1:
            hit = next((c for c in a[1:] if c in short_chars), None)
            if hit is not None:
                idx = a.index(hit, 1)
                rest = a[idx + 1 :]
                if rest:
                    out.append(rest)
                    i += 1
                    continue
                if i + 1 < len(args):
                    out.append(args[i + 1])
                i += 2
                continue
        i += 1
    return out


# tar's short options that take a value: the rest of the same cluster when
# there is one, otherwise the next word (GNU tar's `-b -C -f -F -g -H -I -K -L
# -N -T -V -X`). The first of them in a cluster owns everything after it.
_TAR_VALUE_LETTERS = "bCfFgHIKLNTVX"

# tar's own value-taking short flag for `-C`/`--directory`. The extract-mode
# scan of a short-option cluster stops at this character, so a directory value
# attached to `-C` (`-Cxtra`) is never misread as the `-x` extract flag merely
# because the VALUE text starts with the letter x.
_TAR_DIR_SHORT_FLAG = "C"

# The operation modes tar's long options name, each with the letter it stands
# for (`x` extract, `c` create, `r` append, `u` update). A long option written
# as `--` plus any non-empty prefix of one of these words, with no `=`, names
# the mode, even when the prefix is also a prefix of another long option (the
# stricter direction).
_TAR_LONG_MODES = (
    ("extract", "x"),
    ("get", "x"),
    ("create", "c"),
    ("append", "r"),
    ("update", "u"),
)

# The shortest prefix of `--remove-files` that no other tar long option shares
# (`--rem`; `--re` and `--r` are ambiguous, and tar refuses an ambiguous
# option).
_TAR_REMOVE_FILES_MIN_PREFIX = 3

# The GNU tar long options that require a value, by full name. Written with
# `=` the value is in the same word; written without it, the NEXT word is the
# value whatever it looks like (`--exclude --` makes `--` the pattern), so the
# reader consumes that word (_tar_value_long_option()).
_TAR_VALUE_LONG_OPTIONS = (
    "add-file", "after-date", "blocking-factor", "checkpoint-action",
    "directory", "exclude", "exclude-from", "exclude-ignore",
    "exclude-ignore-recursive", "exclude-tag", "exclude-tag-all",
    "exclude-tag-under", "file", "files-from", "format", "group", "group-map",
    "hole-detection", "index-file", "info-script", "label", "level",
    "listed-incremental", "mode", "mtime", "new-volume-script", "newer",
    "newer-mtime", "owner", "owner-map", "pax-option", "quote-chars",
    "quoting-style", "record-size", "rmt-command", "rsh-command", "sort",
    "sparse-version", "starting-file", "strip-components", "suffix",
    "tape-length", "to-command", "transform", "use-compress-program",
    "volno-file", "warning", "xattrs-exclude", "xattrs-include", "xform",
)

# The long options that take no value, or only one written after `=`, whose full
# name is also the beginning of a name in _TAR_VALUE_LONG_OPTIONS: written as
# they are, they name themselves and not that longer option.
_TAR_PLAIN_LONG_OPTIONS = ("checkpoint", "sparse")


def _tar_value_long_option(name):
    """The value-taking long option that NAME (the text of a `--NAME` word
    before any `=`) names, or None. NAME is a full name of
    _TAR_VALUE_LONG_OPTIONS, or an abbreviation that is the prefix of exactly
    one option among those, the mode words (_TAR_LONG_MODES) and
    `--remove-files`; an abbreviation that is the prefix of more than one of
    them is ambiguous, and tar refuses an ambiguous option, so it names none
    and consumes nothing."""
    if name in _TAR_VALUE_LONG_OPTIONS:
        return name
    if name in _TAR_PLAIN_LONG_OPTIONS:
        return None
    named = [option for option in _TAR_VALUE_LONG_OPTIONS if option.startswith(name)]
    others = [word for word, _letter in _TAR_LONG_MODES if word.startswith(name)]
    if "remove-files".startswith(name):
        others.append("remove-files")
    if len(named) == 1 and not others:
        return named[0]
    return None


class _TarOptionsWord(str):
    """A word that a TAR_OPTIONS assignment supplies: one of the blank-split
    words of the assigned value, read as if it came before the statement's own
    arguments. tar_read() tells these words from the statement's own ones,
    because the traditional option letters (`tar cf a.tar`) are the first
    argument of the statement itself."""

    __slots__ = ()


def _tar_rooted(operand):
    """Whether OPERAND names its location by itself (absolute, or anchored at
    a home or variable expansion), so no `-C` directory is joined to it."""
    return operand.startswith(("/", "~", "$"))


def _tar_join(directory, operand):
    """OPERAND read relative to DIRECTORY: the two joined with one slash, or
    OPERAND as it stands when DIRECTORY is None or OPERAND names its location
    by itself (_tar_rooted())."""
    if directory is None or _tar_rooted(operand):
        return operand
    return directory.rstrip("/") + "/" + operand


class _TarReading:
    """What tar_read() found in the arguments of one tar statement."""

    __slots__ = (
        "modes", "remove_files", "directories", "archives", "operands",
        "index_files", "_current",
    )

    def __init__(self):
        # Mode letters: `x` extract, `c` create, `r` append, `u` update.
        self.modes = set()
        self.remove_files = False
        # The directory every `-C` / `--directory` value (and its
        # abbreviations) names: a relative value joined to the effective
        # directory in force before it, as GNU tar resolves it.
        self.directories = []
        # The values of `-f` / `--file`; a single `-` is standard input or
        # output, not a path.
        self.archives = []
        # The file operands, a relative one joined to the effective directory
        # in force before it.
        self.operands = []
        # The values of `--index-file`: the file the verbose listing is
        # written to.
        self.index_files = []
        # The effective directory: None until a `-C` / `--directory` is read.
        self._current = None

    def add_directory(self, value):
        value = _tar_join(self._current, value)
        self.directories.append(value)
        self._current = value

    def add_archive(self, value):
        if value != "-":
            self.archives.append(value)

    def add_operand(self, value):
        if value == "-":
            return
        self.operands.append(_tar_join(self._current, value))

    def add_valued(self, letter, value):
        """The value of the short option LETTER (None when none follows)."""
        if value is None:
            return
        if letter == _TAR_DIR_SHORT_FLAG:
            self.add_directory(value)
        elif letter == "f":
            self.add_archive(value)

    def add_long_valued(self, option, value):
        """The value of the long option OPTION, a name of
        _TAR_VALUE_LONG_OPTIONS. The ones this reading has no use for
        (`--exclude`, `--files-from`, ...) only consume it."""
        if option == "directory":
            self.add_directory(value)
        elif option == "file":
            self.add_archive(value)
        elif option == "index-file":
            self.index_files.append(value)


def tar_read(args):
    """Read the arguments of one tar statement: its operation modes, whether
    it removes files after adding them, the directory values (`-C` /
    `--directory`), the archive values (`-f` / `--file`), the index-file
    values (`--index-file`) and the file operands. Each tar statement is
    judged from its own ARGS only; a caller passing one side of a pipeline
    gets that side's own answer.

    Modes. A long option written as `--` plus a non-empty prefix of
    `extract`, `get`, `create`, `append` or `update`, with no `=`, names that
    mode (_TAR_LONG_MODES). A short-option cluster contributes `x` for an `x`
    before any `C` (`-C`'s own value is the REST of that cluster, so a
    directory name starting with `x` is never read as `-x`), and `c` / `r` /
    `u` for those letters before the first value-taking letter, which owns the
    rest of the cluster (`-f/tmp/b.tar` has no `r` or `c` of its own). The
    traditional form, a first argument that does not start with a dash, is
    read letter by letter: its `x` anywhere, its `c` / `r` / `u` anywhere, and
    its value-taking letters take the following words one each, in letter
    order (`tar cfC a.tar dir`).

    Values. `-C`, `--directory` and every prefix of `--directory` (a prefix
    that GNU tar cannot settle is read as `--directory`) give a directory
    value, in a cluster, as a separate word, or after `=`. `-f` and `--file`
    give an archive value in the same spellings. A directory value that is
    relative is joined to the effective directory in force before it (the
    previous directory value, joined the same way), as GNU tar resolves a
    chain of `-C` options: the joined path is what is recorded, and every
    later file operand is joined to it. An absolute or home-relative value
    replaces the effective directory, and the values before it stay recorded.
    A long option of _TAR_VALUE_LONG_OPTIONS (by full name or by a prefix
    that is unique, _tar_value_long_option()) takes the next word as its value
    when it is written without `=`, and that word is never read as an option,
    as `--` or as an operand; `--index-file` gives an index-file value. An
    abbreviation that is ambiguous consumes nothing. Everything after a
    literal `--` is an operand. `--remove-files` and its unique prefixes
    (`--rem` and longer) set remove_files.

    ARGS may begin with words of TAR_OPTIONS (_TarOptionsWord), which are read
    as options written before the statement's own arguments; the traditional
    form is then the first word of the statement itself.
    """
    reading = _TarReading()
    count = len(args)
    own = 0
    while own < count and isinstance(args[own], _TarOptionsWord):
        own += 1
    i = 0
    while i < count:
        if i == own and not args[i].startswith("-"):
            letters = args[i]
            if "x" in letters:
                reading.modes.add("x")
            reading.modes.update(c for c in letters if c in "cru")
            i += 1
            for letter in letters:
                if letter in _TAR_VALUE_LETTERS:
                    value = args[i] if i < count else None
                    i += 1
                    reading.add_valued(letter, value)
            continue
        a = args[i]
        i += 1
        if a == "--":
            for rest in args[i:]:
                reading.add_operand(rest)
            break
        if a.startswith("--"):
            name, sep, value = a[2:].partition("=")
            if not name:
                continue
            if not sep:
                for word, letter in _TAR_LONG_MODES:
                    if word.startswith(name):
                        reading.modes.add(letter)
            option = _tar_value_long_option(name)
            if option is None and "directory".startswith(name):
                option = "directory"
            if option is not None:
                if not sep:
                    value = args[i] if i < count else None
                    i += 1
                if value is not None:
                    reading.add_long_valued(option, value)
            elif (
                not sep
                and len(name) >= _TAR_REMOVE_FILES_MIN_PREFIX
                and "remove-files".startswith(name)
            ):
                reading.remove_files = True
            continue
        if a.startswith("-") and len(a) > 1:
            letters = a[1:]
            for c in letters:
                if c == "x":
                    reading.modes.add("x")
                if c == _TAR_DIR_SHORT_FLAG:
                    break
            for index, c in enumerate(letters):
                if c in _TAR_VALUE_LETTERS:
                    value = letters[index + 1 :]
                    if not value:
                        value = args[i] if i < count else None
                        i += 1
                    reading.add_valued(c, value)
                    break
                if c in "cru":
                    reading.modes.add(c)
            continue
        reading.add_operand(a)
    return reading


def tar_write_targets(args, tar_options=False):
    """The paths one tar statement writes to, from its ARGS (tar_read()).

    - Every index-file value (`--index-file`): the verbose listing is written
      there, whatever the mode.
    - Extract mode: every directory value.
    - `--remove-files` (or a unique prefix of it): every directory value and
      every operand, a relative operand joined to the effective directory in
      force before it. These are write targets for the self-modification and
      transcript-write checks only; no recursive-delete decision comes of
      them.
    - Create, append or update mode: every archive value (`-f` / `--file`) in
      every spelling. A single `-` is standard output, not a path.

    TAR_OPTIONS is a statement's way of adding options this reading cannot
    see. When TAR_OPTIONS reaches the statement (TAR_OPTIONS is true), its mode
    and its `--remove-files` are unknown, so every directory value, every
    archive value and every operand is a write target, on top of what the
    options written in the statement already name. The options a statically
    written TAR_OPTIONS value holds are read as well: the caller puts them, as
    _TarOptionsWord items, at the front of ARGS.
    """
    reading = tar_read(args)
    targets = list(reading.index_files)
    if tar_options or reading.remove_files or "x" in reading.modes:
        targets += reading.directories
    if tar_options or reading.remove_files:
        targets += reading.operands
    if tar_options or reading.modes & {"c", "r", "u"}:
        targets += reading.archives
    return targets


def strip_value_tokens(word, args):
    """Return WORD's positional arguments from ARGS, dropping any token that
    is actually the value of one of WORD's VALUE_TAKING_FLAGS rather than a
    positional argument — so the last remaining entry is the real
    destination for `cp`/`ln`/`rsync`.

    "Positional argument" is decided in exactly one place (here): a token
    that does not start with `-`, is not itself a value-taking flag, and
    does not immediately follow one. This covers a value-taking flag given
    as its own token (`-S .bak`, `--exclude foo`) and as the trailing letter
    of a short-option cluster (`-vS .bak` — `S` is the last letter, so the
    next token is its value per getopt rules). Anything after a literal `--`
    is positional even if it looks like a flag.
    """
    value_flags = VALUE_TAKING_FLAGS.get(word)
    if not value_flags:
        return [a for a in args if not a.startswith("-")]
    short_value_chars = {
        f[1] for f in value_flags if len(f) == 2 and f.startswith("-") and not f.startswith("--")
    }
    result = []
    consumed_next = False
    seen_dashdash = False
    for a in args:
        if consumed_next:
            consumed_next = False
            continue
        if not seen_dashdash and a == "--":
            seen_dashdash = True
            continue
        if seen_dashdash:
            result.append(a)
            continue
        if a in value_flags:
            consumed_next = True
            continue
        if (
            a.startswith("-")
            and not a.startswith("--")
            and len(a) > 2
            and a[-1] in short_value_chars
        ):
            consumed_next = True
            continue
        if not a.startswith("-"):
            result.append(a)
    return result


def write_targets(word, args, redirects, tar_options=False):
    """Assemble the set of paths this segment writes to.

    Sources, unioned (task plan Part 1 and Part 2):

    - the target side of every write-shaped redirect (append and plain
      output alike; input forms are already excluded upstream)
    - every non-flag argument of an in-place writer (`tee`, `truncate`,
      `shred`, `install`, `patch`), or of `sed` invoked with an in-place
      flag — the flag itself, including its attached-value and
      empty-suffix forms (`-i.bak`, `-i''`), always starts with `-` and is
      excluded by the same non-flag filter
    - the destination of a file-manipulating command: the LAST non-flag
      argument only for `cp`/`ln` (their destination is positional and
      their source is genuinely only read), every non-flag argument for
      `mv`/`rm`/`chmod`/`chown` — a move unlinks each source it names, so a
      source is written to exactly as much as the destination is
    - for `cp`/`mv`/`ln`/`install`, the value of a target-directory flag
      (`-t DIR` / `--target-directory=DIR`). For `cp`/`ln`/`install`, this
      flag and the positional-last destination are mutually exclusive per
      GNU's own grammar: once `-t`/`--target-directory` is given, every
      non-flag argument is a source, not a destination, so the
      positional-last rule is skipped entirely in that case. `mv` still
      unlinks every source it names regardless of `-t`, so its non-flag
      arguments remain targets either way.
    - the last non-flag argument for `rsync`, and for `git` only the last
      positional argument of `git clone` (covers `git clone URL DEST`;
      other git subcommands are not treated as write-target-bearing here)
    - the paths a `tar` statement writes to (tar_write_targets(): the `-C`/
      `--directory` value in extract mode, the directory values and operands
      of `--remove-files`, the `-f`/`--file` value in create, append and
      update mode, every directory and archive value when TAR_OPTIONS reaches
      the statement); unconditionally the value of `unzip -d`, `curl -o`/
      `--output`, `wget -O`/`--output-document`

    Before taking the last non-flag argument as the destination for `cp`/
    `ln`/`rsync`, value-taking options of theirs (`-S`/`--suffix`, `-t`/
    `--target-directory` for `cp`/`ln`; `--exclude`/`--include`/`--filter`/
    `-e`/`--rsh` for `rsync`) have their value token removed from the
    candidate list — including when the flag is the trailing letter of a
    short-option cluster (`-vS .bak`) — so that value is never mistaken for
    the destination.

    A member need not be a path — a bare descriptor number or `/dev/null`
    passes through untouched; only the two detection patterns decide
    whether a member matters.
    """
    targets = redirect_write_targets(redirects)
    non_flags = [a for a in args if not a.startswith("-")]

    flag_dests = (
        flag_destinations(args) if word in ("cp", "mv", "ln", "install") else []
    )

    if word == "install":
        # install は INPLACE_WRITERS の一員だが、cp/ln 同様 -t/--target-directory
        # が与えられた時点で宛先は既に決まっており、非フラグ引数は全てソース。
        # フラグが無ければ従来どおり最後の非フラグ引数だけが宛先で、先行する
        # 引数（コピー元）は読むだけ。
        # 値取りフラグ（-m 644 等）の値は位置引数ではない。除いてから
        # 末尾を取らないと、フラグ後置形で宛先を取り違える。
        positional = strip_value_tokens(word, args)
        if not flag_dests and positional:
            targets = targets + [positional[-1]]
    elif word in INPLACE_WRITERS or (
        word == "sed"
        and any(a.startswith("-i") or a.startswith("--in-place") for a in args)
    ):
        targets = targets + non_flags
    elif word in ("cp", "ln"):
        if flag_dests:
            # -t DIR / --target-directory=DIR は「宛先は既に決まっている」
            # という文法を表す。この場合すべての非フラグ引数はソースであり、
            # positional-last 規則を重ねて宛先扱いしてはいけない。
            pass
        else:
            positional = strip_value_tokens(word, args)
            if positional:
                targets = targets + [positional[-1]]
    elif word in ("mv", "rm", "chmod", "chown"):
        targets = targets + non_flags
    elif word == "rsync":
        positional = strip_value_tokens(word, args)
        if positional:
            targets = targets + [positional[-1]]
    elif word == "git":
        # git の文法は git_subcommand() が既に持っている。宛先が位置引数に
        # 現れるサブコマンドだけを write target として扱う。全サブコマンドの
        # 末尾引数を宛先扱いすると、`git log -- <path>` や `-m` のメッセージ
        # 本文まで書き込み先として照合される。
        sub, rest = git_subcommand(args)
        if sub == "clone":
            positional = [a for a in rest if not a.startswith("-")]
            if len(positional) >= 2:
                targets = targets + [positional[-1]]

    if word in ("cp", "mv", "ln", "install"):
        targets = targets + flag_dests

    # tar's write targets depend on its operation mode (tar_write_targets());
    # every other FLAG_DEST_FLAGS command's destination flag is unconditional.
    if word == "tar":
        targets = targets + tar_write_targets(args, tar_options)
    else:
        targets = targets + flag_value_destinations(word, args)

    return targets


HOME_VAR = re.compile(r"^(?:\$\{HOME\}|\$HOME)")


def normalize_candidate(target):
    """Expand deterministic home forms and lexically normalize TARGET.

    Only static, filesystem-free transformations: `~`, `$HOME`, and
    `${HOME}` are replaced with the real HOME (known at hook-start, not
    resolved via the filesystem), then the result is run through
    os.path.normpath to collapse `..`/`.`/duplicate slashes lexically —
    no os.path.realpath, no stat, no subprocess.
    """
    home = os.path.expanduser("~")
    expanded = target
    if expanded == "~" or expanded.startswith("~/"):
        expanded = home + expanded[1:]
    elif HOME_VAR.match(expanded):
        expanded = HOME_VAR.sub(home, expanded, count=1)
    normalized = os.path.normpath(expanded)
    # os.path.normpath is POSIX-compliant and preserves a leading `//`.
    # `/home/...` and `//home/...` are the same location, so this spelling
    # difference must not slip past the SELF_CONFIG boundary.
    return re.sub(r"^//(?=[^/])", "/", normalized)


# The leading segments that anchor an operand at the home directory. They are
# the two home forms SELF_CONFIG matches on a raw operand.
HOME_ANCHOR_SEGMENTS = ("~", "$HOME")


def fold_parent_refs(operand):
    """The `..`-folded form of OPERAND, or None once the fold has left the
    protected area.

    Computed from the operand string alone: `.` and empty segments are
    dropped and each `..` removes the segment before it, lexically. Nothing
    is expanded -- `~` and `$HOME` stay as they are, a leading one being the
    anchor of the form -- and the filesystem is never consulted.

    When a `..` consumes that leading `~` / `$HOME` anchor the folded form is
    outside the protected area whatever segments follow, so the result is
    None, which matches nothing. A later literal `~` or `$HOME` segment is
    not an expansion and cannot rebuild a home-anchored form. A `..` with
    nothing before it is kept in a relative form and dropped in an absolute
    one, as os.path.normpath does.
    """
    absolute = operand.startswith("/")
    kept = []
    for segment in operand.split("/"):
        if segment in ("", "."):
            continue
        if segment != "..":
            kept.append(segment)
            continue
        if kept and kept[-1] != "..":
            if len(kept) == 1 and kept[0] in HOME_ANCHOR_SEGMENTS and not absolute:
                return None
            kept.pop()
        elif not absolute:
            kept.append(segment)
    return ("/" if absolute else "") + "/".join(kept)


def check_self_modification(word, args, redirects, segment, lexed, tar_options=False):
    """Ask/deny only when an assembled write TARGET matches a protected path.

    Matching used to run over the whole segment text, so a command that
    merely READ a protected path — `grep -rn foo ~/.claude/skills/
    2>/dev/null`, say — was asked about as though it wrote there: the
    `2>/dev/null` made the old `writes` boolean true, and the segment text
    still contained `~/.claude/skills/` for SELF_CONFIG to match against.
    Testing the write-target set instead of the whole segment fixes that
    without touching either pattern's own definition.

    When LEXED is False (the parse-failure fallback), token provenance is
    unavailable, so the assembled target set cannot be trusted — falls back
    to matching the two patterns against the whole segment text instead,
    but only when a `writes` boolean (write-form redirect / INPLACE_WRITERS /
    `sed -i` / rm・mv・cp・ln・chmod・chown) is true, the same gate this
    judgment always had on this fallback path before the write-target set
    existed. The gate also holds for a statement whose command word is tar,
    one of the commands of FLAG_DEST_FLAGS (unzip, curl, wget), rsync, or
    `git clone`: those write to a destination the lexed path reads from the
    write-target set, and a complete line of one of them before a line that
    fails to lex must not go unchecked (bash runs the complete line before it
    reports the syntax error). The whole-segment match then decides, as it
    does for the other writers, so a tar statement that merely names a
    protected path (a create from it, say) is asked about too.

    Each candidate is also checked in its normalized form (`~`/`$HOME`/
    `${HOME}` expanded, `..` segments collapsed lexically) so equivalent
    spellings of a protected path are not missed.

    The `ask` for a protected path is held (hold_ask()), once per call, and
    the remaining candidates are still checked, so a transcript path among
    them earns its `deny` all the same.

    TAR_OPTIONS says that a TAR_OPTIONS assignment of the same command string
    reaches this statement (main() decides); write_targets() reads it only
    for a `tar` statement. ARGS of such a statement begin with the options the
    assigned values hold (main() puts them there).
    """
    asked = False
    if lexed:
        candidates = write_targets(word, args, redirects, tar_options)
    else:
        writes = (
            any(REDIRECT.fullmatch(t) and not t.startswith("<") for t in redirects)
            or word in INPLACE_WRITERS
            or (word == "sed" and any(a.startswith("-i") for a in args))
            or word in ("rm", "mv", "cp", "ln", "chmod", "chown")
            or word == "tar"
            or word in FLAG_DEST_FLAGS
            or word == "rsync"
            or (word == "git" and git_subcommand(args)[0] == "clone")
        )
        candidates = [segment] if writes else []
    for target in candidates:
        normalized = normalize_candidate(target)
        if not asked and (
            SELF_CONFIG.search(target) or SELF_CONFIG.search(normalized)
        ):
            asked = True
            hold_ask(
                "self-modification",
                "Claude Code 自身の設定（settings / hooks / rules / agents / skills）への書き込み。"
                "権限やガードの挙動が変わるので、ユーザーの意図を確認する。",
            )
        if TRANSCRIPT.search(target) or TRANSCRIPT.search(normalized):
            decide(
                "deny",
                "transcript-write",
                "セッション transcript（~/.claude/projects/**/*.jsonl）への書き込み。"
                "これはハーネスが管理する状態で、書き換えると以降の判定すべてに影響する。"
                "読み取りは通常運用なので制限しない。",
            )


# Statements that change what a later command in the same command string would
# act on: the directory it runs in (cd, pushd, popd) or the environment it
# reads (GH_REPO, GH_HOST, ...). A statement that is allowed because of its own
# tokens and the working directory would otherwise be sidestepped by writing
# the same thing as a separate statement; changes_context() reports the fact to
# the exception module (see MERGE_EXCEPTION_MODULE), which ends the exception
# when it holds.
CONTEXT_COMMANDS = frozenset(
    {"cd", "pushd", "popd", "export", "declare", "typeset", "readonly", "unset",
     "alias", "source", "."}
)

# The one exception to the ask on a PR merge (em-workflow's unattended merge
# skill, IMPLEMENTATION.md C9) is decided by the module named here, which sits
# next to this file: the command form it recognises, the working directory it
# requires and its policy on other statements all live there. This file passes
# it what it already computes (a statement's tokens, the payload's working
# directory, the statement count and the context-change fact) and holds none of
# that rule itself.
MERGE_EXCEPTION_MODULE = "merge_pr_allow.py"
MERGE_EXCEPTION_FUNCTIONS = ("allows_statement", "keeps_exception")

# The loaded module, or None when it could not be loaded. An empty list means
# it has not been tried yet.
_merge_exception_cache = []


def load_merge_exception():
    """The module named by MERGE_EXCEPTION_MODULE that sits next to the
    destructive-guard.py file actually running, or None.

    A copy of this file checked elsewhere uses its own sibling. The module is
    loaded straight from its path (it is not put on sys.path or in
    sys.modules) and no bytecode cache is written for it. A module that is
    missing, raises while loading (SystemExit included) or lacks the functions
    named in MERGE_EXCEPTION_FUNCTIONS gives None, and then no statement has
    the exception: every PR merge keeps its ask. No other verdict depends on
    the module, and the hook does not fail."""
    if _merge_exception_cache:
        return _merge_exception_cache[0]
    module = None
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), MERGE_EXCEPTION_MODULE
        )
        spec = importlib.util.spec_from_file_location("merge_pr_allow", path)
        candidate = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(candidate)
        if all(callable(getattr(candidate, n, None)) for n in MERGE_EXCEPTION_FUNCTIONS):
            module = candidate
    except (Exception, SystemExit):
        module = None
    finally:
        sys.dont_write_bytecode = saved
    _merge_exception_cache.append(module)
    return module


def exception_allows(exception, toks, lexed, cwd):
    """Whether EXCEPTION (the loaded module, or None) lets one statement
    through. A module that fails while judging gives False."""
    if exception is None:
        return False
    try:
        return bool(exception.allows_statement(toks, lexed, cwd))
    except Exception:
        return False


def exception_stands(exception, statement_count, context_changed):
    """Whether the exception stands for the command as a whole, after one of
    its statements got it. A module that fails while judging gives False (the
    command asks)."""
    try:
        return bool(exception.keeps_exception(statement_count, context_changed))
    except Exception:
        return False


def changes_context(word, toks, words):
    """Whether one statement changes the directory or the environment that a
    later command of the same command string would run in: a CONTEXT_COMMANDS
    word, a statement made only of VAR=value assignments, or the definition
    of a shell function (one named `gh` would stand in for the command).
    WORDS is TOKS without its redirects."""
    if _defines_function(words, len(words)):
        return True
    if word is None:
        return any(
            ASSIGNMENT_PREFIX.match(t) and not getattr(t, "is_operator", False)
            for t in toks
        )
    return word in CONTEXT_COMMANDS


def check_external(word, args, segment, merge_allowed=False):
    if word == "gh":
        positional = []
        skip_value = False
        for a in args:
            if skip_value:
                skip_value = False
                continue
            if a in ("--repo", "-R", "--hostname"):
                skip_value = True
                continue
            if a.startswith("-"):
                continue
            positional.append(a)
        sub = " ".join(positional)[:40]
        if re.match(r"^(repo|release|secret|ssh-key|gpg-key)\s+delete", sub):
            decide("deny", "gh-delete", f"`gh {sub}` はリモート側で不可逆。")
        if re.match(r"^secret\s+set", sub):
            decide("deny", "gh-secret-set", "リポジトリ secret の書き換え。")
        if re.match(r"^pr\s+merge", sub) and not merge_allowed:
            hold_ask("gh-pr-merge", "PR のマージは他者から見える不可逆な操作。")
    if word in ("npm", "pnpm", "yarn") and "publish" in args:
        decide("deny", "package-publish", "パッケージの公開は取り消せない。")
    if word == "cargo" and "publish" in args:
        decide("deny", "package-publish", "crates.io への公開は取り消せない。")
    if word in ("docker", "podman"):
        joined = " ".join(args)
        if re.search(r"\b(system\s+prune|volume\s+rm|volume\s+prune)\b", joined):
            decide(
                "deny",
                "container-prune",
                "ボリューム/未使用リソースの一括削除は他プロジェクトにも及ぶ。",
            )
    if word == "systemctl" and not has(args, "--user"):
        if any(a in ("stop", "disable", "mask") for a in args):
            hold_ask(
                "systemctl-system",
                "system スコープの unit を止める/無効化する操作。"
                "`--user` を付け忘れていないか確認する。",
            )
    if word == "gcloud":
        joined = " ".join(args)
        if re.search(
            r"\b(delete|remove-iam-policy-binding|add-iam-policy-binding)\b", joined
        ):
            hold_ask(
                "cloud-iam",
                "クラウド側のリソース削除または IAM 変更。ローカルでは取り消せない。",
            )
    if word == "kubectl" and any(a in ("delete", "drain", "cordon") for a in args):
        hold_ask("kubectl-destructive", "クラスタ上のリソースに対する破壊的操作。")
    if word == "terraform" and any(a in ("destroy", "apply") for a in args):
        hold_ask("terraform", "インフラへの適用/破棄。")
    if word == "aws":
        joined = " ".join(args)
        if re.search(r"\b(rm|rb|delete-\w+|terminate-\w+)\b", joined):
            hold_ask("cloud-delete", "AWS リソースの削除。")
    if word == "ssh":
        # `ssh host` alone is interactive; `ssh host '<cmd>'` runs remotely.
        remote = [a for a in args if not a.startswith("-")]
        if len(remote) >= 2:
            hold_ask(
                "remote-exec",
                "リモートホスト上でのコマンド実行。手元のガードはリモート側には届かない。",
            )


def check_pipe_to_shell(segment):
    if re.search(
        r"\b(curl|wget)\b[^|]*\|\s*(sudo\s+)?(sh|bash|zsh|python\d?)\b", segment
    ):
        decide(
            "deny",
            "curl-pipe-shell",
            "ダウンロードしたスクリプトを検証せずに実行する形。"
            "一度ファイルに落として内容を確認してから実行する。",
        )


def check_bypass(segment, toks):
    for t in toks:
        if t in BYPASS_FLAGS:
            decide("deny", "safety-bypass", f"`{t}` は安全機構を明示的に外すフラグ。")
    if BYPASS_TOKEN.search(segment):
        decide(
            "deny",
            "safety-bypass",
            "名前自体が安全装置の解除を示す環境変数/フラグが含まれている。",
        )


def check_permissions(word, args):
    if word == "chmod":
        if any(a in ("777", "-R777", "a+rwx") for a in args) or (
            has(args, "-R", "--recursive")
            and any(re.fullmatch(r"[0-7]{3,4}", a) for a in args)
        ):
            hold_ask("chmod-broad", "広い、または再帰的なパーミッション変更。")
    if word == "chown" and has(args, "-R", "--recursive"):
        hold_ask("chown-recursive", "再帰的な所有者変更。")


# A bare function-signature token: shlex's punctuation_chars fuses adjacent
# punctuation into one token, so `f()` arrives as two tokens (the name, then
# this) rather than three.
FUNC_SIGNATURE = "()"
IDENT = re.compile(r"^[A-Za-z_]\w*$")


def strip_grouping_prefix(toks):
    """Strip leading grouping-construct tokens so the statement's REAL head —
    the invocation nested one level in — is what matches_target_shape()
    judges (IMPLEMENTATION.md "Guard parity vocabulary" / task0004's D7
    grouping-construct list): a subshell's bare `(`, a brace group's bare
    `{`, or a function signature (`NAME` then the fused `()` then `{`) that
    defines and, in the same command, invokes its body.

    Repeated so nested combinations (a function defined inside a subshell,
    etc.) unwrap fully. Trailing closers (`)`, `}`) are left exactly where
    they are — every extraction this feeds (S1/S2/S3's operand search) takes
    the FIRST matching token from what follows, so a closer sitting after
    the real operand never changes the result, and stripping it here would
    only add code with no observable effect.

    Only ever feeds the deferral check in main(): it strips its own smaller
    grouping-construct vocabulary (no reserved words, no case patterns) from
    the UNSHAPED tokens statements() yields, so this function's own
    behaviour and the deferral verdicts it drives are unchanged by task0001.
    check_git()/check_rm()/the other destructive checks no longer keep
    calling head() on those unstripped tokens, though — since task0001,
    they read the SEPARATELY grouping/case-aware SHAPED tokens statements()
    also yields (see that function's docstring and _shape_leading()), so a
    subshell- or brace-wrapped destructive command IS now examined by those
    checks, unlike before this task.
    """
    toks = list(toks)
    changed = True
    while toks and changed:
        changed = False
        if toks[0] in ("(", "{"):
            toks = toks[1:]
            changed = True
        elif (
            len(toks) >= 3
            and IDENT.match(toks[0])
            and toks[1] == FUNC_SIGNATURE
            and toks[2] == "{"
        ):
            toks = toks[3:]
            changed = True
    return toks


def _seg_matches(seg, literal):
    """Whether a branch-name path segment matches LITERAL exactly, or is
    dynamic (see DYNAMIC above) — used by matches_target_shape()'s S2 branch
    segment check.
    """
    return seg == literal or bool(DYNAMIC.search(seg))


def matches_target_shape(word, args, cwd):
    """Whether (WORD, ARGS) is a real invocation of failed-run-cleanup-guard's
    target shapes S1/S2/S3 (IMPLEMENTATION.md "Target invocation shapes
    (S1/S2/S3)", decision D2): a `git worktree remove`, a `git branch`
    deletion carrying a non-force flag (`-d`/`--delete`), or a `gh pr
    create`. That other hook owns the verdict for these; this hook's own
    checks below still run against them, but its trailing blanket `allow` is
    not returned for them, as with KILL_WORDS above.

    WORD/ARGS are already the product of head()/split_redirects() over one
    lexed statement from statements(), the same quote-aware decomposition
    check_git()/check_external() judge on — never a raw substring scan of
    the command text. A mention inside quotes, a here-doc body not aimed at
    a shell sink, or a commit message never surfaces as a `git`/`gh`
    invocation of its own, so it is not matched here either, exactly as the
    other hook's own classifier stays silent for those same mentions.

    The caller (main()) passes WORD/ARGS already unwrapped by
    strip_grouping_prefix(): a statement whose real head sits one level
    inside a subshell, a brace group, or a function signature defined and
    invoked in the same command is matched on that real head, not on the
    grouping token — matching the new guard's own recursion into those same
    constructs (D7's grouping-construct vocabulary).

    S1 does not exclude the `--force` spelling: a forced worktree removal is
    already denied outright by check_git() before main()'s loop can reach
    the trailing allow, so the distinction has no observable effect, and
    S1's own definition draws none either. S2 DOES exclude `-D`/`--force`,
    matching its definition exactly — harmless for the same reason (also
    denied earlier), but this keeps the shape match an honest statement of
    S2 as specified rather than relying on that other rule firing first.

    Narrowed to only the shapes failed-run-cleanup-guard.py can actually
    judge, so unrelated worktree removals / branch deletions do not lose
    their blanket allow and fall through to the auto mode classifier every
    time. A trailing dynamic token (`$`, backtick, `${`, a variable-name
    sigil, `*`, `?`, `[`) is treated as matching, since its resolved value
    is unknown here and the other hook is the one that judges it at run
    time — the same unresolvable-marker character set failed-run-cleanup-
    guard.py's own DYNAMIC regex uses, bracket-glob spelling included (D7).
    S1: only when the operand's last path segment (after stripping a
    trailing `/`) is literally `integration`, or is dynamic.
    S2: only when the branch name's first segment is `em-workflow` (or
    dynamic) AND its last segment is `integration` (or dynamic).
    S3: only when CWD's path segments contain the consecutive run
    `.claude/worktrees/em-workflow/<feature>/integration`, matching the
    window failed-run-cleanup-guard.py's own resolve_pr_create() judges.

    When the operand/branch-name token is missing entirely (S1's `rest[1:]`
    or S2's filtered `rest` has nothing left), that is treated as matching
    too, not as out of scope: a real `git worktree remove`/`git branch -d`
    is never genuinely pathless, so an empty tail here only happens when
    statements()'s command-substitution hoisting already lifted the whole
    operand out of this statement's own token list before this function
    ever saw it (its body is re-scanned separately, as its own statement).
    Treating the gap itself as unresolved mirrors the trailing-dynamic-token
    rule above rather than adding a new one.
    """

    if word == "git":
        sub, rest = git_subcommand(args)
        if sub == "worktree" and rest[:1] == ["remove"]:
            operand = next((a for a in rest[1:] if not a.startswith("-")), None)
            if operand is None:
                return True
            last = operand.rstrip("/").rsplit("/", 1)[-1]
            return last == "integration" or bool(DYNAMIC.search(operand))
        if sub == "branch":
            expanded_rest = _expand_short_clusters(rest)
            if has(expanded_rest, "-d", "--delete") and not (
                has(expanded_rest, "-D") or has(expanded_rest, "--force")
            ):
                operands = [a for a in rest if not a.startswith("-")]
                if not operands:
                    return True
                for name in operands:
                    if DYNAMIC.search(name):
                        return True
                    parts = name.split("/")
                    if len(parts) == 3 and _seg_matches(
                        parts[0], "em-workflow"
                    ) and _seg_matches(parts[-1], "integration"):
                        return True
        return False
    if word == "gh":
        # `-R`/`--repo` take a value token of their own (`gh -R owner/repo pr
        # create`); without skipping it, the repo spelling is mistaken for
        # the first positional and `pr create` is missed.
        # This positional-argument extraction mirrors the one in
        # failed-run-cleanup-guard.py's own classify() (its `gh pr create`
        # detection, S3) — keep both in sync.
        positional = []
        skip_next = False
        for a in args:
            if skip_next:
                skip_next = False
                continue
            if a in ("-R", "--repo"):
                skip_next = True
                continue
            if a.startswith("--repo="):
                continue
            if a.startswith("-"):
                continue
            positional.append(a)
        if positional[:2] != ["pr", "create"]:
            return False
        segs = [s for s in cwd.split("/") if s]
        window = [".claude", "worktrees", "em-workflow"]
        for i in range(len(segs) - 4):
            if (
                segs[i : i + 3] == window
                and segs[i + 4] == "integration"
            ):
                return True
        return False
    return False


def rm_protected_operand_numbers(args):
    """The set of operand numbers, as _number_rm_operands() numbers them on
    ARGS, of the deletion operands of the rm invocation whose operand basis is
    ARGS (check_rm()'s ARGS: the rm's own arguments, or the REMAINDER of a
    substitution-headed statement) that match the protected self-config
    pattern. An operand matches when its normalized form
    (normalize_candidate(): HOME expanded, then folded) matches, or when its
    raw form matches AND its `..`-folded form (fold_parent_refs(): `~` and
    `$HOME` not expanded) also matches. A raw-form match alone no longer
    counts: `~/.claude/skills/../../valuable` matches the raw form but names
    `~/valuable`, so it is not protected, while `~/.claude/skills/../hooks/x`
    folds to `~/.claude/hooks/x` and stays protected. The folded form does not
    match once a `..` consumes the leading `~` / `$HOME` anchor, whatever
    segments follow. The folded form is computed from the operand string
    alone, with no filesystem access. check_self_modification() itself is
    unchanged and still matches a write target on its raw or normalized form,
    so its `ask` for such an operand stands; this function only decides which
    operands stay out of the recursive-delete check. The operands are the
    counted operands that do not start with `-`, whatever the statement's
    LEXED flag; a redirect target is not among them. That operand set is a
    subset of the set check_rm() judges: check_rm() also judges a
    dash-leading operand after `--`, which is never a protected operand.
    The set is empty when no operand matches. The numbers are the operand
    numbers that check_rm() puts on its records for the same ARGS, so a record
    belongs to a protected operand exactly when its number is in the set. The
    function has no side effects: the same ARGS always give the same set."""
    protected = set()
    for number, operand in _number_rm_operands(args):
        if operand.startswith("-"):
            continue
        if SELF_CONFIG.search(normalize_candidate(operand)):
            protected.add(number)
        elif SELF_CONFIG.search(operand):
            folded = fold_parent_refs(operand)
            if folded is not None and SELF_CONFIG.search(folded):
                protected.add(number)
    return protected


def has_qualifying_rm_operand(args, records, protected):
    """Whether the rm invocation whose operand basis is ARGS has a qualifying
    operand (rm-home-parent-ref-recursive-deny): a deletion target -- a
    counted operand, as _number_rm_operands() numbers them, that does not
    start with `-`, the same operand set rm_protected_operand_numbers() reads
    and a subset of the set check_rm() judges (check_rm() also judges a
    dash-leading operand after `--`, which is never a qualifying operand) --
    that meets all three conditions. (a) Its raw form matches SELF_CONFIG.
    (b) Its number is not in PROTECTED, the set rm_protected_operand_numbers()
    returns for ARGS: once `..` is folded it is no longer a protected
    self-config path.
    (c) RECORDS, the rm records of the same invocation as check_rm() or
    route_substitution_headed_statement() returned them, before the protected
    operands were filtered out, hold a record with the reason id
    `rm-unresolvable` and that operand number: the operand holds an expansion
    the hook cannot settle statically. ARGS, RECORDS and PROTECTED must come
    from the same basis, so that the operand numbers mean the same thing in all
    three. main() uses the answer to let the statement's self-modification
    `ask` yield to the rm `ask`. The function has no side effects and no
    file-system access: `$HOME` and `~` are not expanded with the hook's HOME,
    and the same inputs always give the same answer. The work is linear in the
    number of operands plus the number of records."""
    unresolvable = {r.number for r in records if r.rule == "rm-unresolvable"}
    if not unresolvable:
        return False
    for number, operand in _number_rm_operands(args):
        if (
            number in unresolvable
            and number not in protected
            and not operand.startswith("-")
            and SELF_CONFIG.search(operand)
        ):
            return True
    return False


def scanned_statements(command, unsettled, early_stop):
    """statements() for main(): the same statements, and when the scan ends
    early the reason is recorded instead of raised. A scan-budget overrun is
    appended to EARLY_STOP by statements() itself; a lexer budget overrun or an
    unmatched subscript that escapes the iteration (LexBudgetExceeded, which
    LexUnmatchedSubscript is a kind of) ends it here, and its `ask`
    (lex_unsettled_ask()) goes to EARLY_STOP. Either way no further statement
    is yielded, and the statements already yielded stand. Only what is raised
    while statements() runs is caught: the checks main() runs on a yielded
    statement are outside this generator."""
    try:
        yield from statements(command, unsettled, early_stop)
    except LexBudgetExceeded as exc:
        early_stop.append(lex_unsettled_ask(exc))


# `TAR_OPTIONS=value` / `TAR_OPTIONS+=value` as one word.
TAR_OPTIONS_ASSIGNMENT = re.compile(r"^TAR_OPTIONS\+?=")

# The builtins whose operands are assignments (`export TAR_OPTIONS=...`).
TAR_OPTIONS_BUILTINS = ("export", "declare", "typeset", "readonly", "local")


def tar_options_assignments(toks, lexed, shaped_words):
    """The TAR_OPTIONS assignments a statement makes, as a list with one item
    per assignment: the options its statically written value holds, split on
    blanks (_TarOptionsWord items, so the value of `TAR_OPTIONS=` is the empty
    list). An empty result means the statement assigns nothing.

    A statement assigns TAR_OPTIONS through a `TAR_OPTIONS=value` /
    `TAR_OPTIONS+=value` word that statement shaping consumed as an assignment
    or as an `env` environment operand ahead of the command word, or through
    an operand of export / declare / typeset / readonly / local
    (TAR_OPTIONS_BUILTINS). The words are read the way
    _skipped_words_make_undetermined() reads the words skipped before a
    command word (_collect_skipped_words()): from the statement's own words
    with the redirect operators and their targets taken out, so the file name
    of a redirect (`< TAR_OPTIONS=x tar ...`) is never read as an assignment.
    A statement that is only the assignment counts. TOKS are the statement's
    words as lexed (LEXED says whether the lexer read them) and SHAPED_WORDS
    the command it runs. Read from the statement's own words alone: a value
    set outside the command string is not seen.
    """
    if not any("TAR_OPTIONS" in t for t in toks):
        return []  # an assignment word holds the name as written
    fused = _split_fused_closer_redirects(toks) if lexed else toks
    words_only, _redirects = split_redirects(fused, lexed)
    lead = _token_index(words_only, shaped_words[0]) if shaped_words else len(words_only)
    skipped = _SkippedWords()
    _collect_skipped_words(words_only, lead, skipped)
    skip_index, _saw, _tok = _skip_to_command_word(shaped_words)
    _collect_skipped_words(shaped_words, skip_index, skipped)
    assigned = [w for w in skipped.words if TAR_OPTIONS_ASSIGNMENT.match(w)]
    word, args = head(shaped_words)
    if word in TAR_OPTIONS_BUILTINS:
        assigned += [a for a in args if TAR_OPTIONS_ASSIGNMENT.match(a)]
    return [[_TarOptionsWord(o) for o in w.partition("=")[2].split()] for w in assigned]


class _TarOptionsScope:
    """Which tar statements of one command string a TAR_OPTIONS assignment
    reaches (task0005 FR8 item 3), and which options it hands them (task0009).
    One instance belongs to one judgment.

    A statement is identified by its ORIGIN, the (anchor, statement index)
    pair statements() yields: statements of one chunk share the anchor and
    the index follows the written order, while chunks (a payload, a
    substitution body) are reached in a stack order unrelated to where they
    were written. Within one chunk the order of an assignment and a tar
    statement can be told; across chunks it cannot, and then the tar
    statement counts as reached (the stricter direction).

    assign() records the options of a statement's assignments. reaches()
    answers for a tar statement when it is yielded: None when no assignment
    reaches it, else the options of every assignment that does, in the order
    they were recorded. A statement the scan has not seen an assignment for
    is kept, and assign() hands it back, with its options so far, whenever an
    assignment of another chunk comes later, so that the caller can judge it
    again as reached.
    """

    def __init__(self):
        self._assigned = []
        self._waiting = []

    def _options_reaching(self, origin):
        """The option lists of the recorded assignments that reach the tar
        statement at ORIGIN: those of another chunk, and those of the same
        chunk written no later than the statement itself (its own included)."""
        return [
            words
            for assigned_at, words in self._assigned
            if assigned_at[0] != origin[0] or assigned_at[1] <= origin[1]
        ]

    def assign(self, origin, words):
        """Record that the statement at ORIGIN assigns TAR_OPTIONS the options
        WORDS (all its assignments' options, in order). Returns (record,
        options) for every kept tar statement of another chunk it reaches."""
        self._assigned.append((origin, words))
        return [
            (record, [w for ws in self._options_reaching(o) for w in ws])
            for o, record in self._waiting
            if o[0] != origin[0]
        ]

    def reaches(self, origin, record):
        """The options TAR_OPTIONS hands the tar statement at ORIGIN (a list,
        empty when the assigned values are empty), or None when no assignment
        reaches it. When none does, RECORD (what a later judgment needs) is
        kept."""
        reaching = self._options_reaching(origin)
        if not reaching:
            self._waiting.append((origin, record))
            return None
        return [w for ws in reaching for w in ws]


def main(payload):
    """The hook's judgment of one PreToolUse payload under the lexer reading
    in force (_lex_extglob). It always ends in decide() or in sys.exit(0) (the
    hook has no decision to give). run() reads the payload and combines the
    judgments under the two readings."""
    global _held_asks
    if payload.get("tool_name") != "Bash":
        sys.exit(0)
    command = (payload.get("tool_input") or {}).get("command", "")
    if not command.strip():
        sys.exit(0)
    cwd = payload.get("cwd") or ""

    # Whether the command string matches the KILL_WORDS search, which makes
    # kill-guard.py the owner of the verdict. The blanket `allow` at the end is
    # then withheld, but the destructive checks below still run for the rest
    # of a compound command — `pkill -f x; rm -rf /home/user/y` must still
    # be denied for its `rm` half. See KILL_WORDS above.
    defer_to_kill_guard = any(
        re.search(rf"(^|[^\w./-]){w}([^\w./-]|$)", command) for w in KILL_WORDS
    )

    # Whether failed-run-cleanup-guard.py owns the verdict for this command
    # (decision D2). Unlike defer_to_kill_guard above, this is NOT a raw
    # substring scan of COMMAND — the D2 narrowness requirement means a
    # mention inside quotes or a here-doc body must keep its blanket allow,
    # so this is set from matches_target_shape() inside the loop below, over
    # each statement's already quote-resolved WORD/ARGS. See
    # matches_target_shape() for the full rationale.
    defer_to_new_guard = False

    # Judged on the whole command string, not per segment: `statements()`
    # splits on `|`, so a `curl … | sh` pipeline is never one unit inside the
    # loop below and the check would never fire.
    check_pipe_to_shell(command)

    # The statement loop below collects; it emits nothing except the `deny` of
    # a non-rm check, which ends the scan at once. Everything else waits for
    # the one resolution step after the loop
    # (destructive-guard-mixed-rm-precedence). What is collected:
    #  - RM_RECORDS: every rm target of every segment, pooled across possibly
    #    several `rm` invocations in one compound command (D6). check_rm()
    #    does not decide for itself;
    #  - HELD_ASKS: the `ask` of every non-rm check (hold_ask()), in the order
    #    reached. No `ask` ends the scan, so a segment's `rm` that comes after
    #    one still gets to contribute a `deny`, as one before it does;
    #  - EARLY_STOP: the `ask` that ended the scan before the statements ran
    #    out (a scan-budget overrun, a lexer budget overrun, an unmatched
    #    subscript), which scanned_statements() reports.
    # The state belongs to this one judgment: run() may judge the same
    # payload twice, once per lexer reading, and each judgment starts empty.
    rm_records = []
    held_asks = []
    early_stop = []
    # rm-home-parent-ref-recursive-deny: the positions in HELD_ASKS of the
    # self-modification asks that yield to the rm `ask` at the resolution step,
    # those a statement holds when its own rm has a qualifying operand
    # (has_qualifying_rm_operand()). The held entries themselves are not
    # rewritten; only the resolution step reads this set.
    yields_to_rm_ask = set()

    # destructive-guard-rm-reason-positions: the anchor of every rm
    # invocation the loop below establishes — the origin position (see
    # statements()) of the invocation's anchor token: the written `rm`
    # command word for a plain invocation, the substitution token for a
    # substitution-headed one. No ordinal is handed out while the loop runs:
    # statements() reaches chunks in a stack order unrelated to where they
    # were written, so an ordinal given on arrival would not name the
    # invocation's place in the original command string. Ordinals are
    # assigned after the whole command is scanned, in ascending anchor order
    # (render_rm_decisions()), which is the left-to-right order of the
    # original command string; the same command text always yields the same
    # anchors and so the same ordinals (NFR2). A statement is ONE invocation:
    # a statement whose substitution evidence reads `rm` and whose written
    # command word is also `rm` is judged once, on the substitution route,
    # and gets one ordinal across both routes.
    rm_invocations = []

    # The chunks derived from the command that could not be read for want of
    # a subscript's `]` (statements() leaves them out and reports them here).
    unsettled = []

    # The exception to the PR merge ask (see MERGE_EXCEPTION_MODULE) is
    # judged per statement: one the module lets through is not asked about,
    # and the rest of the command is judged as usual, so a dangerous statement
    # beside it still decides. After the loop the module says whether the
    # exception stands for the command as a whole, given the statement count
    # and `context_changed` (a statement changed the directory or environment
    # a later one would run in); when it does not, the merge falls back to its
    # `ask`. Without the module there is no exception.
    merge_exception = load_merge_exception()
    tar_scope = _TarOptionsScope()
    merge_allowed_seen = False
    context_changed = False
    statement_count = 0

    _held_asks = held_asks
    try:
        for (
            segment, toks, lexed, shaped_words, shaped_redirects, origin
        ) in scanned_statements(command, unsettled, early_stop):
            statement_count += 1
            check_bypass(segment, toks)

            # task0005 FR8: a TAR_OPTIONS assignment of this command string
            # may change a tar statement's mode, so the statement is judged by
            # tar_write_targets() as reached by it. Statements are yielded
            # chunk by chunk, so an assignment can come after the tar
            # statement it reaches: the tar statements kept by tar_scope are
            # judged again here, before this statement's own checks. The
            # options a statically written value holds (task0009) are read as
            # written before the tar statement's own arguments, which is how
            # GNU tar reads TAR_OPTIONS, so a file, directory, index-file,
            # remove-files or mode option written in the value takes effect
            # as it would on the command line.
            tar_assigns = tar_options_assignments(toks, lexed, shaped_words)
            if tar_assigns:
                for kept, tar_words in tar_scope.assign(
                    origin, [w for words in tar_assigns for w in words]
                ):
                    kept_word, kept_args, *kept_rest = kept
                    check_self_modification(
                        kept_word, [*tar_words, *kept_args], *kept_rest, True
                    )

            # task0001 D1: every check below reads SHAPED_WORDS/SHAPED_REDIRECTS
            # — statements()'s grouping/case-aware unwrap of TOKS (see that
            # function's docstring and _shape_leading()) — so a command sitting
            # behind a subshell, a brace group, a reserved word, a case pattern,
            # or a function definition is judged exactly as the same command
            # written alone. The deferral computation below deliberately keeps
            # using the UNSHAPED words instead; see its own comment.
            word, args = head(shaped_words)
            # The options a reaching TAR_OPTIONS assignment holds are read as
            # written before the statement's own arguments (task0009).
            tar_words = (
                tar_scope.reaches(
                    origin, (word, args, shaped_redirects, segment, lexed)
                )
                if word == "tar"
                else None
            )
            tar_options = tar_words is not None
            held_before = len(held_asks)
            # `> ~/.claude/settings.json` のようにコマンド語を持たない純リダイレクト
            # 文も対象を切り詰める。word が無くても redirects だけで判定する。
            check_self_modification(
                word or "",
                [*tar_words, *args] if tar_options else args,
                shaped_redirects,
                segment,
                lexed,
                tar_options,
            )
            # The exclusion (destructive-guard-mixed-rm-precedence, per target
            # by mixed-rm-self-config-deny): when THIS statement reached the
            # self-modification `ask` (held above like any other non-rm `ask`)
            # and a deletion operand of ITS OWN rm invocation is a protected
            # path, the records of that operand alone are left out of the pool
            # below, so that `rm -rf ~/.claude/skills/foo` keeps its
            # self-modification `ask` instead of being denied as a recursive
            # delete. The unit is the target: the other targets of the same
            # rm stay in the pool, and a deny of theirs wins over the held
            # ask. A match only in a redirect target, another write source, or
            # another statement (a substitution body, a payload, a heredoc
            # body) leaves every record in. The invocation keeps its place in
            # rm_invocations, so ordinals and target numbers still count the
            # left-out targets. A qualifying operand is not left out: a
            # deletion target of the same rm whose raw form matches the
            # protected self-config pattern, which is not protected once `..`
            # is folded, and whose records hold rm-unresolvable (it holds an
            # expansion that cannot be settled statically,
            # has_qualifying_rm_operand()). Its records stay in the pool, and
            # it makes this statement's self-modification `ask` yield to the
            # rm `ask` at the resolution step below, so the verdict names the
            # rm-unresolvable operand and not the self-modification of the
            # protected path beside it. The unit is still the target: an rm
            # `deny` of the other targets wins over both asks as before.
            self_modification_asked = any(
                rule == "self-modification"
                for _tier, rule, _reason in held_asks[held_before:]
            )
            # The positions in held_asks of the self-modification asks this
            # statement added: the ones that yield when it has a qualifying
            # operand. Other asks of the statement are not among them.
            self_modification_slots = [
                index
                for index in range(held_before, len(held_asks))
                if held_asks[index][1] == "self-modification"
            ]

            # task0001 FR1/FR2/FR3 (AS-2), rebuilt by task0002 FR1/FR2/FR3/FR11/
            # FR13: a statement whose command word is a `.substitution_only`
            # token — skipped by head() above to reach WORD/ARGS — has a
            # command name that is statically unknown. WORD/ARGS themselves are
            # untouched by this classification — a statement whose command word
            # was found directly (no substitution skip at all) never reaches
            # route_substitution_headed_statement(), leaving the WORD == "git" /
            # "rm" dispatch below, and every substitution-free command's
            # verdict, unchanged (AC-12). The single entry point below reads a
            # command name statically out of the skipped substitution's own raw
            # text and hands the remaining tokens to the EXISTING rm/git shape
            # matchers on that evidence alone — never on the remainder's flag
            # shape (D2, superseding task0001's dash pre-gate and recursion-AND-
            # force-AND-operand pre-screen, both removed) — reusing the
            # matchers' own verdict tier and reason id verbatim (R5: no new
            # stage, no new reason id, no verdict produced by the
            # classification itself).
            skip_index, saw_substitution, substitution_tok = _skip_to_command_word(
                shaped_words
            )
            # Whether the substitution route established this statement's rm
            # invocation (the evidence read `rm`): then the plain route below
            # must not judge it a second time, whatever its written command
            # word is.
            substitution_headed_rm = False
            if saw_substitution:
                invocations_before = len(rm_invocations)
                records = route_substitution_headed_statement(
                    shaped_words[skip_index:],
                    getattr(substitution_tok, "raw_substitution_body", None),
                    segment,
                    token_position(origin, toks, substitution_tok),
                    rm_invocations.append,
                )
                substitution_headed_rm = len(rm_invocations) > invocations_before
                if self_modification_asked and substitution_headed_rm:
                    left_out = rm_protected_operand_numbers(shaped_words[skip_index:])
                    if has_qualifying_rm_operand(
                        shaped_words[skip_index:], records, left_out
                    ):
                        yields_to_rm_ask.update(self_modification_slots)
                    records = [r for r in records if r.number not in left_out]
                rm_records.extend(records)

            # The deferral is judged on the statement's REAL head — leading
            # grouping tokens (subshell `(`, brace group `{`, a function
            # signature) stripped first (D7) — over the UNSHAPED words TOKS
            # itself produces (task0001: deliberately not SHAPED_WORDS above;
            # the deferral's own, narrower grouping-construct vocabulary —
            # strip_grouping_prefix(), unchanged by this task — and its pinned
            # verdicts stay exactly as they were; see that function's
            # docstring). A subshell's `(` is itself WORD when ungrouped
            # ("(" != "git"), so this must run even when WORD is None or not
            # "git"/"gh"; it is placed before the `continue` below for that
            # reason.
            words, _ = split_redirects(toks, lexed)
            gword, gargs = _deferral_head(strip_grouping_prefix(words))
            if matches_target_shape(gword, gargs, cwd):
                defer_to_new_guard = True

            context_changed = context_changed or changes_context(word, toks, words)

            if word is None:
                continue

            if word == "git":
                check_git(args, segment)
            elif word == "rm":
                if not substitution_headed_rm:
                    rm_anchor = token_position(origin, toks, shaped_words[skip_index])
                    rm_invocations.append(rm_anchor)
                    records = check_rm(args, rm_anchor)
                    if self_modification_asked:
                        left_out = rm_protected_operand_numbers(args)
                        if has_qualifying_rm_operand(args, records, left_out):
                            yields_to_rm_ask.update(self_modification_slots)
                        records = [r for r in records if r.number not in left_out]
                    rm_records.extend(records)
            else:
                merge_allowed = exception_allows(merge_exception, toks, lexed, cwd)
                merge_allowed_seen = merge_allowed_seen or merge_allowed
                check_file_destruction(word, args, segment)
                check_external(word, args, segment, merge_allowed)
                check_permissions(word, args)
    finally:
        _held_asks = None

    # One resolution step ends every judgment: a normal end, an early stop, an
    # unreadable chunk and the deferral to the sibling guards alike. Every
    # verdict goes through decide(), which alone applies the CLAUDE_BATCH
    # demotion, after the choice made here. A non-rm `deny` reached in the
    # loop has already left at once (A2). The choice, in order:
    #  1. the strongest rm decision when it is a `deny` (rm-root when any
    #     winner is, else rm-recursive), whatever the order of the segments
    #     and whatever held ask stands beside it. Its reason is the rm reason
    #     alone: no text of any other check, no demotion sentence;
    #  2. the first held ask -- except that a self-modification `ask` held by
    #     a statement whose own rm has a qualifying operand
    #     (has_qualifying_rm_operand(): a deletion target whose raw form
    #     matches the protected self-config pattern, which is not protected
    #     once `..` is folded, and which is rm-unresolvable) yields to the rm
    #     `ask` when it is the first held ask. The verdict is then the rm
    #     `ask` the pool gives (the one of step 6), reason id rm-unresolvable,
    #     and not the self-modification `ask`. The asks of other statements
    #     keep their rank;
    #  3. the early-stop ask;
    #  4. the ask of a chunk that could not be read, after a normal end;
    #  5. the PR merge fallback ask;
    #  6. the rm `ask`;
    #  7. otherwise the final allow / silence below.
    # The rm records of the targets that a statement's own rm names as a
    # protected self-config path were left out in the loop, with the
    # self-modification `ask` of that statement competing as an ordinary held
    # ask, so they take no part in this choice. The unit left out is the
    # target: the other targets of the same rm stay in the pool and take part
    # in this choice, so a deny of theirs wins and its reason is built from
    # the pooled winners only.
    top = strongest_rm_decision(render_rm_decisions(rm_invocations, rm_records))
    if top is not None and top[0] == "deny":
        decide(*top)
    if held_asks:
        if 0 in yields_to_rm_ask and top is not None and top[0] == "ask":
            decide(*top)
        decide(*held_asks[0])
    if early_stop:
        decide("ask", *early_stop[0])
    if unsettled:
        # A chunk was left unread: the verdict is the `ask` of an unsettled
        # text, unless what was read earned a `deny` (above).
        decide("ask", *lex_unsettled_ask(unsettled[0]))
    if merge_allowed_seen and not exception_stands(
        merge_exception, statement_count, context_changed
    ):
        decide(
            "ask",
            "gh-pr-merge",
            "PR のマージは他者から見える不可逆な操作。"
            "同じコマンドの中に作業ディレクトリか環境変数を変える文があるので、"
            "正規形でも許可しない。",
        )
    if top is not None:
        decide(*top)

    if ALLOW_NON_DESTRUCTIVE and not defer_to_kill_guard and not defer_to_new_guard:
        decide("allow", None, "破壊的なパターンに一致しない。")
    sys.exit(0)


# How strict a judgment is, for keeping the stricter of two (_stricter()). The
# hook staying silent (no output) ranks above `allow` and below `ask`.
_OUTCOME_RANK = {"allow": 0, "ask": 2, "deny": 3}


def _outcome_rank(output):
    if output is None:
        return 1
    return _OUTCOME_RANK[output["hookSpecificOutput"]["permissionDecision"]]


def _judge_under(payload, extglob):
    """main() under the lexer reading EXTGLOB (P14), its decision held back:
    returns the output decide() would have printed, or None when main() ended
    without one. A text lex_shell() could not settle -- within its linear work
    bound, or for lack of a subscript's `]` -- gets an `ask` (the scan-budget
    one, or ask_unmatched_subscript()), never an `allow`
    (destructive-guard-unified-lexer D4, NFR3). Such an overrun in the
    statement loop is weighed by main() itself, against the rm decisions and
    the held asks (scanned_statements()); the handler here answers what
    escapes main() from outside that loop. Any other exception that escapes
    main() gets the `ask` `internal-error`."""
    global _capture_decisions, _lex_extglob
    _capture_decisions = True
    _lex_extglob = extglob
    _lex_ext_seen.clear()
    try:
        try:
            main(payload)
        except LexBudgetExceeded as exc:
            ask_lex_unsettled(exc)
        except Exception as exc:
            # An error the judgment did not expect (RecursionError included)
            # gets an `ask`, never the exit status of a crash, which the
            # harness reads as no decision and lets the command run.
            decide(
                "ask",
                "internal-error",
                f"判定中に想定外のエラー（{type(exc).__name__}）が起きたため、"
                f"コマンドの安全性を確定できない。",
            )
    except _Decided as decided:
        return decided.output
    except SystemExit:
        return None
    finally:
        _capture_decisions = False
        _lex_extglob = False
        _lex_ext_units.append(_count_extglob_units())
    return None


# The parse-unit counts (_count_extglob_units()) of the readings run() judged.
_lex_ext_units = []


def run():
    """The hook's entry point: reads the payload and judges it with main()."""
    global _lex_extglob_met, _lex_unreadable_met, _capture_decisions
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)  # fail-open: a malformed payload is not our problem

    # Whether bash accepts an extended-glob parenthesis inside an array
    # depends on `shopt -s extglob`, which the hook cannot know (P14). The
    # command is judged with the option off; when a map it read met such a
    # parenthesis (_lex_extglob_met, raised by lex_shell() from the map's
    # fact) it is judged with the option on as well, and the stricter of the
    # two verdicts stands, so every line bash would run as a command under
    # either reading is judged as one. Only the verdicts are compared here:
    # which `<<` is a here-document operator stays the lexer's call, under
    # each reading. The flags and the unit counts are those of this judgment
    # alone: they all start empty here.
    _lex_extglob_met = False
    _lex_unreadable_met = False
    del _lex_ext_units[:]
    outcome = _judge_under(payload, False)
    if _lex_extglob_met:
        other = _judge_under(payload, True)
        if _outcome_rank(other) > _outcome_rank(outcome):
            outcome = other
        # The option may be switched mid-command, so neither fixed reading is
        # reliable when extended-glob parentheses were met in more than one
        # parse unit (in either reading): settle it with an `ask`, never an
        # `allow`. Decided structurally, not by looking for the words
        # `shopt` / `extglob`, which quoting can split. The `ask` goes through
        # decide(), so an unattended run downgrades it to `deny`.
        if max(_lex_ext_units) > 1 and _outcome_rank(outcome) < _OUTCOME_RANK["ask"]:
            _capture_decisions = True
            try:
                decide(
                    "ask",
                    "extglob-switch",
                    "extglob を途中で切り替えており、拡張パターンの括弧の"
                    "解釈を確定できない。",
                )
            except _Decided as decided:
                outcome = decided.output
            finally:
                _capture_decisions = False
    # A map read under either reading held a real here-document operator
    # whose delimiter word cannot be read (P16): its lines up to the
    # delimiter line, which bash skips, cannot be placed, so the verdict is
    # never an `allow`. A `deny` found on the lines read as commands stands.
    if _lex_unreadable_met and _outcome_rank(outcome) < _OUTCOME_RANK["ask"]:
        _capture_decisions = True
        try:
            ask_unreadable_heredoc_delimiter()
        except _Decided as decided:
            outcome = decided.output
        finally:
            _capture_decisions = False
    if outcome is not None:
        json.dump(outcome, sys.stdout)
    sys.exit(0)


if __name__ == "__main__":
    run()
