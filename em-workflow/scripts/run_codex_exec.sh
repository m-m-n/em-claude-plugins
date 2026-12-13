#!/usr/bin/env bash
# run_codex_exec.sh - Codex CLI wrapper script (em-workflow plugin SSOT)
#
# Usage:
#   run_codex_exec.sh readonly  "prompt"           # Review/analysis (no file changes)
#   run_codex_exec.sh readwrite "prompt"           # Code generation (file changes allowed)
#   run_codex_exec.sh readonly  -C /path "prompt"  # With working directory
#   run_codex_exec.sh readonly  --output-schema schema.json "prompt"
#   run_codex_exec.sh readonly  -m gpt-6-astra "prompt"
#   run_codex_exec.sh readonly  --effort high "prompt"
#
# Options passed through to codex exec:
#   -C DIR             Set working directory
#   --output-schema F  Pass JSON Schema for structured output
#   -m MODEL           Pass `-m MODEL` to codex exec verbatim. Omitted, Codex
#                      resolves its recommended default model.
#   --effort LEVEL     Set the reasoning effort of the launch: LEVEL must match
#                      ^[a-z]+$ and becomes the model_reasoning_effort -c
#                      override. Accepted in both modes. A later --effort
#                      replaces an earlier one.
#
# Model: --ignore-user-config skips ~/.codex/config.toml (auth is kept), so
# with no -m flag Codex resolves its recommended default model (auto-track).
# -m names the model explicitly instead.
# Timeout and flags are read from references/codex-cli.yaml.
# Reasoning effort: readonly (review) mode defaults to xhigh via a -c override;
# readwrite mode defaults to the model's own effort. --effort LEVEL replaces
# that default in either mode.
#
# `codex exec` is launched exactly once per invocation of this script. Its
# own exit code is this script's exit code, except that exceeding the
# configured timeout below yields exit code 124 together with one stderr
# diagnostic. Nothing about the launch's own output shapes what happens
# next -- there is no response-shape recognition of any kind here.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_FILE="${SCRIPT_DIR}/../references/codex-cli.yaml"

# --- Parse codex-cli.yaml ---
if [[ ! -f "$CONFIG_FILE" ]]; then
  echo "ERROR: Config file not found: $CONFIG_FILE" >&2
  exit 1
fi

# Simple YAML parser using grep/sed (no external dependencies)
parse_yaml_value() {
  local key="$1"
  grep "^${key}:" "$CONFIG_FILE" | sed "s/^${key}: *//" | tr -d '"' | tr -d "'"
}

TIMEOUT="$(parse_yaml_value 'timeout')"

# Succeeds when $1 is one or more lowercase ASCII letters, a-z, and nothing
# else. LC_ALL=C pins the range to ASCII whatever locale the caller runs in.
is_effort_word() {
  local LC_ALL=C
  [[ "$1" =~ ^[a-z]+$ ]]
}

# --- Parse arguments ---
if [[ $# -lt 2 ]]; then
  echo "Usage: run_codex_exec.sh <readonly|readwrite> [-C DIR] [--output-schema F] [-m MODEL] [--effort LEVEL] \"prompt\"" >&2
  exit 1
fi

MODE="$1"
shift

# Validate mode
case "$MODE" in
  readonly)
    SANDBOX_FLAG=(-s read-only)
    EFFORT_FLAG=(-c 'model_reasoning_effort="xhigh"')
    PROMPT_CONSTRAINT="IMPORTANT: Do NOT modify, create, or delete any files. Provide analysis and recommendations only."
    ;;
  readwrite)
    SANDBOX_FLAG=(-s workspace-write)
    EFFORT_FLAG=()
    PROMPT_CONSTRAINT=""
    ;;
  *)
    echo "ERROR: Invalid mode '$MODE'. Use 'readonly' or 'readwrite'." >&2
    exit 1
    ;;
esac

# Parse optional flags
WORKDIR_FLAG=()
SCHEMA_FLAG=()
MODEL_FLAG=()
EFFORT_LEVEL=""
while [[ "${1:-}" == -* ]]; do
  case "$1" in
    -C)
      if [[ $# -lt 3 ]]; then
        echo "ERROR: -C requires a directory argument" >&2
        exit 1
      fi
      WORKDIR_FLAG=(-C "$2")
      shift 2
      ;;
    --output-schema)
      if [[ $# -lt 3 ]]; then
        echo "ERROR: --output-schema requires a file argument" >&2
        exit 1
      fi
      SCHEMA_FLAG=(--output-schema "$2")
      shift 2
      ;;
    -m)
      if [[ $# -lt 3 ]]; then
        echo "ERROR: -m requires a model argument" >&2
        exit 1
      fi
      MODEL_FLAG=(-m "$2")
      shift 2
      ;;
    --effort)
      if [[ $# -lt 3 ]]; then
        echo "ERROR: --effort requires an effort argument" >&2
        exit 1
      fi
      # The value is embedded in a TOML override below, so it is checked first.
      # The message never echoes it, so it stays one line whatever it holds.
      if ! is_effort_word "$2"; then
        echo 'ERROR: --effort value must match ^[a-z]+$' >&2
        exit 1
      fi
      EFFORT_LEVEL="$2"
      shift 2
      ;;
    *)
      echo "ERROR: Unknown flag '$1'" >&2
      exit 1
      ;;
  esac
done

# --effort replaces the mode's effort choice (the xhigh pair in readonly,
# nothing in readwrite); the pair keeps its place in the launch below.
if [[ -n "$EFFORT_LEVEL" ]]; then
  EFFORT_FLAG=(-c "model_reasoning_effort=\"${EFFORT_LEVEL}\"")
fi

# Remaining argument is the prompt
if [[ $# -lt 1 ]]; then
  echo "ERROR: No prompt provided" >&2
  exit 1
fi

PROMPT="$1"

# --- Build final prompt ---
if [[ -n "$PROMPT_CONSTRAINT" ]]; then
  FULL_PROMPT="${PROMPT_CONSTRAINT}

${PROMPT}"
else
  FULL_PROMPT="$PROMPT"
fi

# --- OpenTelemetry ---
# --ignore-user-config also drops the user's [otel] section, so when
# CODEX_OTLP_ENDPOINT is set the exporter is passed as -c overrides instead.
# The value is used verbatim as the OTLP/HTTP logs URL (e.g.
# http://127.0.0.1:4318/v1/logs); codex does not append /v1/logs itself.
OTEL_FLAG=()
if [[ -n "${CODEX_OTLP_ENDPOINT:-}" ]]; then
  OTEL_FLAG=(
    -c 'otel.environment="local"'
    -c "otel.exporter={otlp-http={endpoint=\"${CODEX_OTLP_ENDPOINT}\",protocol=\"binary\"}}"
  )
fi

# --- Interactive-guard hook ---
# Every launch registers scripts/codex-hook-interactive-guard.py (the copy next
# to this wrapper) as a PreToolUse hook for Bash tool calls. A hook given by
# -c has no persisted trust (Codex reports it as untrusted), so
# --dangerously-bypass-hook-trust is what lets it run. That flag lifts the
# hook-trust gate for every hook Codex loads, so what matters is which
# configuration layers Codex loads. Observed on Codex 0.160.0
# (feature-docs/codex-repo-hook-trust/HOOK-TRUST-FINDINGS.md): the hook
# tables of the working directory's .codex/config.toml and its
# .codex/hooks.json (and those of the directories above it up to the project
# root) are loaded only when the user-level Codex configuration marks the
# project trusted -- or, on a launch that reads the user-level configuration,
# when the sandbox is writable, because Codex then marks an unmarked project
# trusted itself.
# Every launch carries --ignore-user-config, so no trust entry is read and
# repository hooks do not run in either mode; that flag is written into the
# launch below, as is --ignore-rules. The wrapper's own PreToolUse registration
# here still fires and runs alongside any repository PreToolUse hook.
# The path is derived from this script's own location, never from the caller's
# working directory. The wrapper does not check that the file exists: when it
# is missing, Codex runs the Bash call unguarded (fail-open by design).
#
# Codex 0.160.0 runs the hook command through a POSIX shell, so the absolute
# path is single-quoted for the shell first, and the resulting command is then
# written as a TOML basic string. Both layers round-trip any path, including
# one with spaces, quotes, backslashes or other shell metacharacters.

# Prints $1 single-quoted for a POSIX shell.
shell_single_quote() {
  local rest="$1" out="'" q="'"
  while [[ "$rest" == *"$q"* ]]; do
    out+="${rest%%"$q"*}'\\''"
    rest="${rest#*"$q"}"
  done
  out+="${rest}'"
  printf '%s' "$out"
}

# Prints $1 as a TOML basic string, surrounding double quotes included.
# Backslash and double quote are escaped; control characters become \uXXXX.
toml_basic_string() {
  local s="$1" out="" c code i
  local LC_ALL=C
  for (( i = 0; i < ${#s}; i++ )); do
    c="${s:i:1}"
    case "$c" in
      '\') out+='\\' ;;
      '"') out+='\"' ;;
      *)
        printf -v code '%d' "'$c"
        if (( code < 32 || code == 127 )); then
          printf -v c '\\u%04X' "$code"
        fi
        out+="$c"
        ;;
    esac
  done
  printf '"%s"' "$out"
}

HOOK_SCRIPT="${SCRIPT_DIR}/codex-hook-interactive-guard.py"
HOOK_COMMAND="python3 $(shell_single_quote "$HOOK_SCRIPT")"

# --- Stop hook ---
# Every launch also registers scripts/codex-hook-tty-reaper.py (the copy next
# to this wrapper) as a Stop hook. When a Codex turn ends, the hook stops the
# processes of this launch whose standard input is a terminal (/dev/pts/*), so
# a command that Codex left running on a terminal does not outlive the turn.
# The hook's one argument is this wrapper's own process ID, the anchor it uses
# to tell which processes belong to this launch. It is $$, the main shell,
# which waits on the launch and so stays an ancestor of the hook for the whole
# launch -- never $BASHPID, which names whichever subshell evaluates it. For
# the same reason this wrapper starts no other process that lives at the same
# time as the `codex exec` launch below.
# The path and the encoding are those of the interactive-guard registration
# above (derived from this script's own location, single-quoted for the shell,
# then written as a TOML basic string); the anchor is plain decimal digits. The
# group has no matcher, and the single --dangerously-bypass-hook-trust below
# covers this hook as well. The wrapper does not check that the file exists:
# when it is missing, nothing is reaped and the launch is otherwise unchanged.
STOP_HOOK_SCRIPT="${SCRIPT_DIR}/codex-hook-tty-reaper.py"
STOP_HOOK_COMMAND="python3 $(shell_single_quote "$STOP_HOOK_SCRIPT") $$"

HOOK_FLAG=(
  -c "hooks.PreToolUse=[{matcher=\"Bash\", hooks=[{type=\"command\", command=$(toml_basic_string "$HOOK_COMMAND")}]}]"
  -c "hooks.Stop=[{hooks=[{type=\"command\", command=$(toml_basic_string "$STOP_HOOK_COMMAND")}]}]"
  --dangerously-bypass-hook-trust
)

OUTFILE="$(mktemp)"
ERRFILE="$(mktemp)"
trap 'rm -f "$OUTFILE" "$ERRFILE"' EXIT

# Writes stdout to $OUTFILE and stderr to $ERRFILE separately, rather than
# into one combined stream: the underlying CLI writes a large banner to
# its diagnostic stream on every run, and interleaving it would place
# banner text inside a schema-constrained JSON reply. The two are
# concatenated stdout-first below, once the launch has completed.
#
# stdin is redirected from /dev/null so `codex exec` does not block reading
# additional input when invoked under a parent that leaves stdin as an open
# pipe (e.g. Claude Code's Bash tool). Without this, codex prints
# "Reading additional input from stdin..." and hangs until EOF, producing
# non-deterministic timeouts when multiple reviewers run in parallel.
# The `|| exit_code=$?` guard is required: under `set -e` an unguarded
# non-zero exit (e.g. timeout's 124) would terminate the script before the
# diagnostic below ever runs.
# --ignore-rules: the reviewed repository is untrusted input, but without
# this flag codex loads project-local execpolicy `.rules` from the workdir,
# letting the repo under review configure the reviewer's own execution
# policy. Trade-off (deliberate, personal-use premise): user-level `.rules`
# are skipped too — there is no flag that ignores only project rules.
# --ignore-user-config and --ignore-rules are written into the launch below
# for every mode and every combination of flags; nothing switches them off.
exit_code=0
timeout "$TIMEOUT" codex exec \
  --color never \
  --skip-git-repo-check \
  --ignore-rules \
  "${SANDBOX_FLAG[@]}" \
  "${EFFORT_FLAG[@]}" \
  "${WORKDIR_FLAG[@]}" \
  "${SCHEMA_FLAG[@]}" \
  "${MODEL_FLAG[@]}" \
  --ignore-user-config \
  "${OTEL_FLAG[@]}" \
  "${HOOK_FLAG[@]}" \
  "$FULL_PROMPT" </dev/null > "$OUTFILE" 2> "$ERRFILE" || exit_code=$?

if [[ $exit_code -eq 124 ]]; then
  cat "$OUTFILE" "$ERRFILE"
  echo "CODEX_TIMEOUT: Codex did not respond within ${TIMEOUT} seconds" >&2
  exit 124
fi

cat "$OUTFILE" "$ERRFILE"
exit $exit_code
