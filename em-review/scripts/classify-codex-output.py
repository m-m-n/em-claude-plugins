#!/usr/bin/env python3
"""classify-codex-output.py -- turn one Codex wrapper run into one result
object.

Usage:
  classify-codex-output.py EXIT_CODE OUTPUT_FILE [MODEL]

  EXIT_CODE    the wrapper's exit code, a decimal integer.
  OUTPUT_FILE  the path of the file that holds the wrapper's output.
  MODEL        the model the orchestrator supplied; empty counts as none.

For every outcome of the classification the script writes exactly one JSON
object and a newline to stdout and exits 0. The object is either Codex's own
JSON object, written exactly as it appears at the start of the output, or one
of five skip objects (fixed literals below; nothing from the output, the
arguments or the environment is written into them). A wrong argument count or
an exit code that is not an integer is the only failure: a usage message on
stderr, a non-zero exit status and nothing on stdout.

The rules run in this order and the first one that matches decides:

  1. EXIT_CODE is 124: the timeout skip. The output file is not read.
  2. A JSON object whose `findings` value is an array stands at the start of
     the output (leading whitespace skipped; whatever follows it is ignored):
     that object, as written.
  3. Otherwise, a line that begins exactly with `ERROR: ` and contains
     `flagged for possible cybersecurity risk`: the cyber_policy refusal skip.
  4. Otherwise, the output contains `usage limit`, `rate limit` or
     `too many requests`: the rate-limit skip. Digits alone never match.
  5. Otherwise, a model was supplied, EXIT_CODE is not 0, and a line that
     begins exactly with `ERROR: ` contains `model is not supported` or
     `unsupported model`, or both `does not exist` and the model name as a
     literal substring: the unsupported-model skip.
  6. Otherwise: the non-JSON skip.

Phrases match without regard to ASCII letter case. The output file is the only
input; a missing file, a directory or a read failure reads as empty output.
Bytes that are not UTF-8 never raise: they make the text around them
unreadable as JSON and nothing more. The script reads no stdin and uses no
network; the same arguments and file give the same stdout.
"""

import json
import re
import sys

TIMEOUT_SKIP = (
    '{"findings": [], "summary": "skipped: codex timed out", "skipped": true, '
    '"skip_reason": "harness_unavailable", "source": "codex"}'
)
CYBER_POLICY_SKIP = (
    '{"findings": [], "summary": "skipped: codex refused by cyber_policy", '
    '"skipped": true, "skip_reason": "cyber_policy_refused", "source": "codex"}'
)
RATE_LIMIT_SKIP = (
    '{"findings": [], "summary": "skipped: codex rate limited", "skipped": true, '
    '"skip_reason": "rate_limited", "source": "codex"}'
)
MODEL_UNSUPPORTED_SKIP = (
    '{"findings": [], "summary": "skipped: codex model unsupported", '
    '"skipped": true, "skip_reason": "harness_unavailable", "source": "codex"}'
)
NON_JSON_SKIP = (
    '{"findings": [], "summary": "skipped: codex returned non-JSON output", '
    '"skipped": true, "skip_reason": "harness_unavailable", "source": "codex"}'
)

USAGE = "usage: classify-codex-output.py EXIT_CODE OUTPUT_FILE [MODEL]\n"

TIMEOUT_EXIT_CODE = 124
ERROR_LINE_PREFIX = "ERROR: "
CYBER_POLICY_PHRASE = "flagged for possible cybersecurity risk"
RATE_LIMIT_PHRASES = ("usage limit", "rate limit", "too many requests")
MODEL_UNSUPPORTED_PHRASES = ("model is not supported", "unsupported model")
DOES_NOT_EXIST_PHRASE = "does not exist"

JSON_WHITESPACE = " \t\n\r"
EXIT_CODE_PATTERN = re.compile(r"-?[0-9]+")
# Bytes that are not UTF-8 decode to lone surrogates in this range, which
# cannot come from any valid UTF-8 text.
UNDECODABLE_PATTERN = re.compile("[\udc80-\udcff]")
ASCII_LOWER = {code: code + 32 for code in range(ord("A"), ord("Z") + 1)}


def _reject_constant(name):
    raise ValueError(f"not standard JSON: {name}")


DECODER = json.JSONDecoder(parse_constant=_reject_constant)


def fold(text):
    """Lowercase the ASCII letters only, so a phrase matches in any case."""
    return text.translate(ASCII_LOWER)


def parse_arguments(argv):
    """(exit code, output path, model or "") or None for a usage error."""
    if len(argv) not in (2, 3) or EXIT_CODE_PATTERN.fullmatch(argv[0]) is None:
        return None
    try:
        exit_code = int(argv[0])
    except ValueError:
        return None
    return exit_code, argv[1], argv[2] if len(argv) == 3 else ""


def read_output(path):
    """The output file as text. A path that cannot be read reads as empty."""
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:
        return ""
    return data.decode("utf-8", errors="surrogateescape")


def read_codex_object(text):
    """The JSON object at the start of `text`, exactly as written there, or
    None when the start holds no JSON object with a `findings` array."""
    start = 0
    while start < len(text) and text[start] in JSON_WHITESPACE:
        start += 1
    if start == len(text) or text[start] != "{":
        return None
    try:
        value, end = DECODER.raw_decode(text, start)
    except (ValueError, RecursionError):
        return None
    if not isinstance(value, dict) or not isinstance(value.get("findings"), list):
        return None
    written = text[start:end]
    if UNDECODABLE_PATTERN.search(written):
        return None
    return written


def error_lines(text):
    """The lines that begin exactly with `ERROR: `, folded to lowercase."""
    return [
        fold(line) for line in text.split("\n") if line.startswith(ERROR_LINE_PREFIX)
    ]


def is_cyber_policy_refusal(lines):
    return any(CYBER_POLICY_PHRASE in line for line in lines)


def is_rate_limited(text):
    folded = fold(text)
    return any(phrase in folded for phrase in RATE_LIMIT_PHRASES)


def is_model_unsupported(lines, model):
    name = fold(model)
    for line in lines:
        if any(phrase in line for phrase in MODEL_UNSUPPORTED_PHRASES):
            return True
        if DOES_NOT_EXIST_PHRASE in line and name in line:
            return True
    return False


def classify(exit_code, path, model):
    if exit_code == TIMEOUT_EXIT_CODE:
        return TIMEOUT_SKIP
    text = read_output(path)
    codex_object = read_codex_object(text)
    if codex_object is not None:
        return codex_object
    lines = error_lines(text)
    if is_cyber_policy_refusal(lines):
        return CYBER_POLICY_SKIP
    if is_rate_limited(text):
        return RATE_LIMIT_SKIP
    if model and exit_code != 0 and is_model_unsupported(lines, model):
        return MODEL_UNSUPPORTED_SKIP
    return NON_JSON_SKIP


def main(argv):
    parsed = parse_arguments(argv)
    if parsed is None:
        sys.stderr.write(USAGE)
        return 2
    exit_code, path, model = parsed
    result = classify(exit_code, path, model)
    sys.stdout.buffer.write(result.encode("utf-8") + b"\n")
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
