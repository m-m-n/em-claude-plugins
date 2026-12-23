"""Tests for task0006 (batch-nonterminal-turn-result): a credential carried in
a URL is a secret portion, its path component included, and is replaced by the
fixed placeholder. The rule lives in the last bullet of `## Field values` of
`em-workflow/references/batch-terminal-line.md`, the bullet that defines the
single secret-portion redaction exception.

Covers task0006 Acceptance Criteria
(feature-docs/batch-nonterminal-turn-result/tasks/task0006.md):

- AC-1 (TS-8, TM-1): the exception bullet keeps "One named exception, and
  only one", "exactly that portion is replaced by a fixed placeholder", the
  precedence of `## Responsibility boundary`'s confidentiality rule, "never a
  count or a pointer substitution" and "never applies to a path", and states
  four things: a path there and in `## Responsibility boundary` means a
  file-system path (`_assert_path_means_file_system_path`); a URL is not a
  path in this sense (`_assert_url_is_not_a_path`); a credential carried in
  any part of a URL, its path component included, is a secret portion
  (`_assert_url_credential_is_secret_portion`); and exactly that portion is
  replaced by the fixed placeholder
  (`_assert_exactly_that_portion_is_replaced`). It names the webhook URL
  whose path segments are the credential as an example
  (`_assert_webhook_example_stated`) and adds no second exception
  (`_assert_no_second_exception`). The kept statements are checked
  by `_assert_kept_statements`.
- AC-2 (TS-8): a forged SSOT whose exception bullet is the pre-change bullet,
  captured verbatim in `PRE_CHANGE_EXCEPTION_BULLET`, is rejected; so is a
  forged bullet that exempts URLs from the exception
  (`_assert_no_url_exemption`). Each forged bullet is shown to keep the
  unchanged anchors (non-vacuity).
- AC-3: `## Purpose`, `## Result format`,
  `## Responsibility boundary` and `## Result on a non-terminal turn` are
  byte-identical to the pinned text, checked through pinned digests
  (`_assert_unchanged_sections`) that are shown to be sensitive to a
  one-character change. The existing pins in
  `tests/test_batch_stop_contract.py` and
  `tests/test_nonterminal_result_contract.py` run in the same suite.
- AC-4 is the whole-suite regression floor and has no module of its own.

emit-batch-result-script/task0002 addendum: the document no longer has
`## Escaping`, so its pin is gone, and `## Result format` and
`## Result on a non-terminal turn` are rewritten on purpose, so their digests
are recomputed from the new text. The exception bullet (the subject of AC-1
and AC-2) is untouched by that task. `TestUnchangedSections` keeps its method
names, because records cite them.

Matcher -> negative-proof / non-vacuity inventory:

- `_assert_kept_statements`, the four statement matchers,
  `_assert_no_second_exception` and `_assert_no_url_exemption`:
  `TestRealBullet` (non-vacuity), `TestPreChangeBulletRejected`,
  `TestUrlExemptionRejected`, `TestStatementRemovalRejected` and
  `TestStatementMutationRejected`.
- bullet extraction: `TestBulletExtraction`.
- `_assert_unchanged_sections`: `TestUnchangedSections`.
- the import checker: `TestOwnImports`.

The module re-declares every literal locally and imports no other test
module.
"""

import ast
import hashlib
import re
import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
SSOT_PATH = REPO_ROOT / "em-workflow" / "references" / "batch-terminal-line.md"

FIELD_VALUES_HEADING = "Field values"
EXCEPTION_OPENING = "One named exception, and only one"

# --- The statements the bullet keeps and adds ------------------------------

KEPT_STATEMENTS = (
    "One named exception, and only one: where an item's text carries a secret, "
    "exactly that portion is replaced by a fixed placeholder.",
    "the confidentiality rule of `## Responsibility boundary` taking "
    "precedence over the in-full rule above",
    "it is a redaction, never a count or a pointer substitution",
    "it never applies to a path.",
)

SENTENCE_FILE_SYSTEM_PATH = (
    "A path, here and in `## Responsibility boundary`'s \"beyond paths\", "
    "means a file-system path."
)
SENTENCE_URL_NOT_A_PATH = "A URL is not a path in this sense."
SENTENCE_URL_CREDENTIAL = (
    "A credential carried in any part of a URL, its path component included, "
    "is a secret portion under this exception, whether it sits in the path, "
    "the query or the user information."
)
SENTENCE_PLACEHOLDER = "Exactly that portion is replaced by the fixed placeholder."
SENTENCE_EXAMPLE = (
    "A webhook URL whose path segments are the credential is one example."
)
SENTENCE_NO_SECOND_EXCEPTION = (
    "This adds no second exception: the case falls under the one exception "
    "above."
)

ADDED_SENTENCES = (
    SENTENCE_FILE_SYSTEM_PATH,
    SENTENCE_URL_NOT_A_PATH,
    SENTENCE_URL_CREDENTIAL,
    SENTENCE_PLACEHOLDER,
    SENTENCE_EXAMPLE,
    SENTENCE_NO_SECOND_EXCEPTION,
)

# The only sentences that may mention a URL (or a webhook): any other one is a
# statement this module does not know, which could exempt URLs.
URL_SENTENCES = (
    SENTENCE_URL_NOT_A_PATH,
    SENTENCE_URL_CREDENTIAL,
    SENTENCE_EXAMPLE,
)

# --- Pre-change wording, verbatim from the base commit. Used only to forge an
# SSOT that still carries the old bullet, as the negative proof of AC-2. -----

PRE_CHANGE_EXCEPTION_BULLET = (
    "- One named exception, and only one: where an item's text carries a\n"
    "  secret, exactly that portion is replaced by a fixed placeholder. This is\n"
    "  the confidentiality rule of `## Responsibility boundary` taking\n"
    "  precedence over the in-full rule above; it is a redaction, never a count\n"
    "  or a pointer substitution, and it never applies to a path."
)

# --- Pinned digests of the sections that must stay byte-identical (AC-3,
# IMPLEMENTATION.md SC5), computed from the base commit's SSOT over each
# section body (the text after its heading line up to the next level-2
# heading). Recompute a digest from the new text when a later change edits
# its region on purpose; never delete it. -----------------------------------

UNCHANGED_SECTION_DIGESTS = {
    "Purpose": "sha256:838d6da869b69608be78a5a8450490d15b2865ebf2ba86d8f8049fbf2e15f4f5",
    # Refresh note: recomputed from the current document because
    # emit-batch-result-script/task0002 rewrote `## Result format` to the
    # emission rule and trimmed `## Result on a non-terminal turn`.
    # Update note (batch-result-doc-test-drift/task0002): `## Result format`
    # recomputed again because the four derivation sentences of its
    # `stop_point` list were removed; the script gives the `state` and the
    # `reason` of each value.
    # Update note (git-binding-change-stop/task0003): `## Result format`
    # recomputed again because the `stop_point` list gained
    # `git-binding-changed` (20 values, 15 coverage stop points); nothing else
    # of the section changed.
    "Result format": "sha256:8dd48695c2f1c5571ec4ce37f9ed2189e0371f89ad15612cef750e16e7c26730",
    "Responsibility boundary": "sha256:63409dfbcc02547e2195872f8b8344c647670fcd34139766e28fd1964c36fa61",
    "Result on a non-terminal turn": "sha256:2d078b0227c9227bfce1c5e075b5b03ccb6ea95758a1a933bb2a4accd3daa245",
}


# --- Document readers ------------------------------------------------------

_HEADING_RE = re.compile(r"^## (.+?)\s*$", re.MULTILINE)
_BULLET_RE = re.compile(r"^- ", re.MULTILINE)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=\.)\s+(?=[A-Z`])")
_URL_WORD_RE = re.compile(r"\burls?\b|\bwebhooks?\b", re.IGNORECASE)


def _ssot_text():
    return SSOT_PATH.read_text(encoding="utf-8")


def _normalize(text):
    """Collapses whitespace runs (line wraps included) to one space."""
    return re.sub(r"\s+", " ", text).strip()


def _digest(text):
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def _section_spans(text):
    """Level-2 heading text -> (start, end) of its body, the text after the
    heading line up to the next level-2 heading. Dict order is document
    order."""
    matches = list(_HEADING_RE.finditer(text))
    spans = {}
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        spans[match.group(1)] = (match.end(), end)
    return spans


def _sections(text):
    return {name: text[start:end] for name, (start, end) in _section_spans(text).items()}


def _exception_bullet_span(text):
    """(start, end) of the redaction-exception bullet inside the whole
    document: the last top-level bullet of `## Field values`, which must open
    with the exception's opening words and be the only bullet that does. The
    span ends at the bullet's last non-whitespace character."""
    spans = _section_spans(text)
    if FIELD_VALUES_HEADING not in spans:
        raise AssertionError("no `## Field values` section")
    body_start, body_end = spans[FIELD_VALUES_HEADING]
    body = text[body_start:body_end]
    starts = [m.start() for m in _BULLET_RE.finditer(body)]
    if not starts:
        raise AssertionError("`## Field values` has no top-level bullet")
    opening = f"- {EXCEPTION_OPENING}"
    openers = [s for s in starts if body.startswith(opening, s)]
    if len(openers) != 1:
        raise AssertionError(
            f"expected exactly one bullet opening with {EXCEPTION_OPENING!r}, "
            f"found {len(openers)}"
        )
    if openers[0] != starts[-1]:
        raise AssertionError("the exception bullet is not the last bullet")
    bullet = body[starts[-1]:]
    return body_start + starts[-1], body_start + starts[-1] + len(bullet.rstrip())


def _exception_bullet(text):
    start, end = _exception_bullet_span(text)
    return text[start:end]


def _replace_exception_bullet(text, replacement):
    start, end = _exception_bullet_span(text)
    return text[:start] + replacement + text[end:]


def _sentences(bullet):
    """The bullet's sentences, whitespace-normalized, bullet marker dropped."""
    normalized = _normalize(bullet)
    if normalized.startswith("- "):
        normalized = normalized[2:]
    return _SENTENCE_SPLIT_RE.split(normalized)


# --- Matchers --------------------------------------------------------------


def _assert_kept_statements(test, bullet):
    """AC-1: the statements the bullet already held stay."""
    normalized = _normalize(bullet)
    for statement in KEPT_STATEMENTS:
        test.assertIn(statement, normalized)


def _assert_path_means_file_system_path(test, bullet):
    """AC-1 (1): a path, in this bullet and in `## Responsibility boundary`'s
    "beyond paths", means a file-system path."""
    test.assertIn(SENTENCE_FILE_SYSTEM_PATH, _sentences(bullet))


def _assert_url_is_not_a_path(test, bullet):
    """AC-1 (2): a URL is not a path in this sense."""
    test.assertIn(SENTENCE_URL_NOT_A_PATH, _sentences(bullet))


def _assert_url_credential_is_secret_portion(test, bullet):
    """AC-1 (3): a credential carried in any part of a URL, its path
    component included, is a secret portion under the exception."""
    test.assertIn(SENTENCE_URL_CREDENTIAL, _sentences(bullet))


def _assert_exactly_that_portion_is_replaced(test, bullet):
    """AC-1 (4): exactly the credential-bearing portion is replaced by the
    fixed placeholder. The sentence must follow the credential sentence
    directly, so that "that portion" cannot refer to anything else."""
    normalized = _normalize(bullet)
    test.assertIn(
        SENTENCE_URL_CREDENTIAL + " " + SENTENCE_PLACEHOLDER, normalized
    )


def _assert_webhook_example_stated(test, bullet):
    """The example the design names: a webhook URL whose path segments are
    the credential."""
    test.assertIn(SENTENCE_EXAMPLE, _sentences(bullet))


def _assert_no_second_exception(test, bullet):
    """The case falls under the one exception; no second one is added."""
    test.assertIn(SENTENCE_NO_SECOND_EXCEPTION, _sentences(bullet))


def _assert_no_url_exemption(test, bullet):
    """AC-2: no sentence outside the three known ones mentions a URL or a
    webhook, and no sentence exempts anything. A forged sentence that exempts
    URLs from the exception therefore fails here even when every statement
    above is still present."""
    for sentence in _sentences(bullet):
        if _URL_WORD_RE.search(sentence):
            test.assertIn(sentence, URL_SENTENCES)
        test.assertNotIn("exempt", sentence.lower())


def _assert_url_credential_clarification_stated(test, bullet):
    _assert_kept_statements(test, bullet)
    _assert_path_means_file_system_path(test, bullet)
    _assert_url_is_not_a_path(test, bullet)
    _assert_url_credential_is_secret_portion(test, bullet)
    _assert_exactly_that_portion_is_replaced(test, bullet)
    _assert_webhook_example_stated(test, bullet)
    _assert_no_second_exception(test, bullet)
    _assert_no_url_exemption(test, bullet)


STATEMENT_MATCHERS = {
    "file-system-path": _assert_path_means_file_system_path,
    "url-is-not-a-path": _assert_url_is_not_a_path,
    "url-credential-is-a-secret-portion": _assert_url_credential_is_secret_portion,
    "exactly-that-portion-is-replaced": _assert_exactly_that_portion_is_replaced,
}


def _assert_unchanged_sections(test, ssot_text):
    """AC-3: each section the task must not touch still hashes to the digest
    pinned from the base commit."""
    sections = _sections(ssot_text)
    for name, digest in UNCHANGED_SECTION_DIGESTS.items():
        test.assertIn(name, sections)
        test.assertEqual(_digest(sections[name]), digest, f"{name} changed")


# --- Forging helpers -------------------------------------------------------


def _one_character_change(text):
    """`text` with the single character at its midpoint replaced."""
    i = len(text) // 2
    replacement = "x" if text[i] != "x" else "y"
    return text[:i] + replacement + text[i + 1:]


def _bullet_without(bullet, sentence):
    """`bullet`'s sentences with `sentence` dropped, rejoined into one
    bullet line. Raises when the sentence is not present."""
    sentences = _sentences(bullet)
    if sentence not in sentences:
        raise AssertionError(f"sentence not present: {sentence!r}")
    kept = [s for s in sentences if s != sentence]
    return "- " + " ".join(kept)


def _bullet_with_replacement(bullet, sentence, replacement):
    sentences = _sentences(bullet)
    if sentence not in sentences:
        raise AssertionError(f"sentence not present: {sentence!r}")
    return "- " + " ".join(replacement if s == sentence else s for s in sentences)


# --- Tests -----------------------------------------------------------------


class TestBulletExtraction(unittest.TestCase):
    """The extraction that every later test relies on."""

    @classmethod
    def setUpClass(cls):
        cls.text = _ssot_text()

    def test_real_ssot_exception_bullet_is_the_last_field_values_bullet(self):
        bullet = _exception_bullet(self.text)
        self.assertTrue(bullet.startswith(f"- {EXCEPTION_OPENING}"))
        body = _sections(self.text)[FIELD_VALUES_HEADING]
        self.assertTrue(body.rstrip().endswith(bullet))

    def test_bullet_is_not_empty_and_is_a_single_bullet(self):
        bullet = _exception_bullet(self.text)
        self.assertGreater(len(_normalize(bullet)), len(EXCEPTION_OPENING))
        self.assertEqual(len(_BULLET_RE.findall(bullet)), 1)

    def test_extraction_raises_when_the_bullet_is_missing(self):
        forged = self.text.replace(EXCEPTION_OPENING, "Some other opening")
        self.assertNotEqual(forged, self.text)
        with self.assertRaises(AssertionError):
            _exception_bullet(forged)

    def test_extraction_raises_when_two_bullets_open_with_the_anchor(self):
        bullet = _exception_bullet(self.text)
        forged = self.text.replace(bullet, bullet + "\n" + bullet)
        self.assertNotEqual(forged, self.text)
        with self.assertRaises(AssertionError):
            _exception_bullet(forged)

    def test_extraction_raises_when_the_bullet_is_not_last(self):
        bullet = _exception_bullet(self.text)
        forged = self.text.replace(bullet, bullet + "\n- `extra` -- a later bullet.")
        self.assertNotEqual(forged, self.text)
        with self.assertRaises(AssertionError):
            _exception_bullet(forged)

    def test_replace_exception_bullet_round_trips(self):
        bullet = _exception_bullet(self.text)
        self.assertEqual(_replace_exception_bullet(self.text, bullet), self.text)

    def test_sentence_splitter_reads_each_added_sentence_whole(self):
        forged = "- " + " ".join(ADDED_SENTENCES)
        self.assertEqual(_sentences(forged), list(ADDED_SENTENCES))


class TestRealBullet(unittest.TestCase):
    """AC-1: the real bullet states the four things, keeps what it held, and
    adds no second exception. The negative proofs follow in the later
    classes; this class is their non-vacuity guard."""

    @classmethod
    def setUpClass(cls):
        cls.bullet = _exception_bullet(_ssot_text())

    def test_ac1_keeps_the_statements_it_held(self):
        _assert_kept_statements(self, self.bullet)

    def test_ac1_a_path_means_a_file_system_path(self):
        _assert_path_means_file_system_path(self, self.bullet)

    def test_ac1_a_url_is_not_a_path_in_this_sense(self):
        _assert_url_is_not_a_path(self, self.bullet)

    def test_ac1_a_credential_in_any_part_of_a_url_is_a_secret_portion(self):
        _assert_url_credential_is_secret_portion(self, self.bullet)

    def test_ac1_exactly_that_portion_is_replaced_by_the_fixed_placeholder(self):
        _assert_exactly_that_portion_is_replaced(self, self.bullet)

    def test_ac1_adds_no_second_exception(self):
        _assert_no_second_exception(self, self.bullet)

    def test_ac2_does_not_exempt_urls(self):
        _assert_no_url_exemption(self, self.bullet)

    def test_ac1_states_the_example_of_a_webhook_url(self):
        _assert_webhook_example_stated(self, self.bullet)

    def test_ac1_the_bullet_names_one_exception_only_once(self):
        self.assertEqual(_normalize(self.bullet).count("One named exception"), 1)

    def test_the_whole_clarification_is_accepted(self):
        _assert_url_credential_clarification_stated(self, self.bullet)

    def test_the_added_sentences_are_all_present_once(self):
        sentences = _sentences(self.bullet)
        for sentence in ADDED_SENTENCES:
            with self.subTest(sentence=sentence):
                self.assertEqual(sentences.count(sentence), 1)


class TestPreChangeBulletRejected(unittest.TestCase):
    """AC-2: an SSOT whose exception bullet is the pre-change bullet is
    rejected."""

    @classmethod
    def setUpClass(cls):
        cls.text = _ssot_text()
        cls.forged_text = _replace_exception_bullet(
            cls.text, PRE_CHANGE_EXCEPTION_BULLET
        )
        cls.forged_bullet = _exception_bullet(cls.forged_text)

    def test_the_forged_ssot_differs_from_the_real_one(self):
        self.assertNotEqual(self.forged_text, self.text)

    def test_the_forged_bullet_is_the_pre_change_bullet_verbatim(self):
        self.assertEqual(self.forged_bullet, PRE_CHANGE_EXCEPTION_BULLET)

    def test_the_forged_bullet_keeps_the_unchanged_anchors(self):
        # Non-vacuity: the forgery fails below because of the missing
        # clarification, not because the kept statements went missing.
        _assert_kept_statements(self, self.forged_bullet)
        _assert_no_url_exemption(self, self.forged_bullet)

    def test_the_whole_clarification_rejects_the_forged_bullet(self):
        with self.assertRaises(AssertionError):
            _assert_url_credential_clarification_stated(self, self.forged_bullet)

    def test_each_statement_matcher_rejects_the_forged_bullet(self):
        for name, matcher in STATEMENT_MATCHERS.items():
            with self.subTest(statement=name):
                with self.assertRaises(AssertionError):
                    matcher(self, self.forged_bullet)

    def test_the_second_exception_matcher_rejects_the_forged_bullet(self):
        with self.assertRaises(AssertionError):
            _assert_no_second_exception(self, self.forged_bullet)


class TestUrlExemptionRejected(unittest.TestCase):
    """AC-2: a forged bullet that exempts URLs from the exception is
    rejected."""

    @classmethod
    def setUpClass(cls):
        cls.real = _exception_bullet(_ssot_text())

    def _forgeries(self):
        return {
            "real-bullet-plus-an-exemption": (
                self.real
                + " A URL is exempt from this exception: a credential in a URL "
                "is never redacted."
            ),
            "real-bullet-plus-a-never-applies-sentence": (
                self.real + " This exception never applies to a URL."
            ),
            "real-bullet-plus-a-webhook-exemption": (
                self.real + " A webhook address is left as it is."
            ),
            "pre-change-bullet-plus-url-as-a-path": (
                PRE_CHANGE_EXCEPTION_BULLET
                + " A URL is a path in this sense, so this exception never "
                "applies to a URL."
            ),
            "url-is-a-path-replaces-the-not-a-path-sentence": (
                _bullet_with_replacement(
                    self.real,
                    SENTENCE_URL_NOT_A_PATH,
                    "A URL is a path in this sense.",
                )
            ),
            "credential-sentence-replaced-by-an-exemption": (
                _bullet_with_replacement(
                    self.real,
                    SENTENCE_URL_CREDENTIAL,
                    "A credential carried in a URL is not a secret portion "
                    "under this exception.",
                )
            ),
        }

    def test_each_forged_bullet_differs_from_the_real_one(self):
        for name, forged in self._forgeries().items():
            with self.subTest(forgery=name):
                self.assertNotEqual(forged, self.real)

    def test_each_forged_bullet_keeps_the_unchanged_anchors(self):
        # Non-vacuity: the kept statements are all still present, so the
        # rejection below is the exemption's doing.
        for name, forged in self._forgeries().items():
            with self.subTest(forgery=name):
                _assert_kept_statements(self, forged)

    def test_the_exemption_matcher_accepts_the_real_bullet(self):
        _assert_no_url_exemption(self, self.real)

    def test_each_forged_bullet_is_rejected(self):
        for name, forged in self._forgeries().items():
            with self.subTest(forgery=name):
                with self.assertRaises(AssertionError):
                    _assert_url_credential_clarification_stated(self, forged)

    def test_the_exemption_matcher_alone_rejects_a_bullet_that_states_everything(self):
        # The first three forgeries keep all four statements and the
        # no-second-exception sentence; only `_assert_no_url_exemption` can
        # catch them.
        for name in (
            "real-bullet-plus-an-exemption",
            "real-bullet-plus-a-never-applies-sentence",
            "real-bullet-plus-a-webhook-exemption",
        ):
            forged = self._forgeries()[name]
            with self.subTest(forgery=name):
                _assert_path_means_file_system_path(self, forged)
                _assert_url_is_not_a_path(self, forged)
                _assert_url_credential_is_secret_portion(self, forged)
                _assert_exactly_that_portion_is_replaced(self, forged)
                with self.assertRaises(AssertionError):
                    _assert_no_url_exemption(self, forged)


class TestStatementRemovalRejected(unittest.TestCase):
    """AC-1: dropping any one added sentence from the real bullet is caught
    by the matcher of that statement."""

    REMOVALS = {
        SENTENCE_FILE_SYSTEM_PATH: _assert_path_means_file_system_path,
        SENTENCE_URL_NOT_A_PATH: _assert_url_is_not_a_path,
        SENTENCE_URL_CREDENTIAL: _assert_url_credential_is_secret_portion,
        SENTENCE_PLACEHOLDER: _assert_exactly_that_portion_is_replaced,
        SENTENCE_EXAMPLE: _assert_webhook_example_stated,
        SENTENCE_NO_SECOND_EXCEPTION: _assert_no_second_exception,
    }

    @classmethod
    def setUpClass(cls):
        cls.real = _exception_bullet(_ssot_text())

    def test_each_removal_is_rejected_by_its_matcher(self):
        for sentence, matcher in self.REMOVALS.items():
            forged = _bullet_without(self.real, sentence)
            with self.subTest(removed=sentence):
                self.assertNotEqual(forged, self.real)
                matcher(self, self.real)  # non-vacuity: accepted before
                with self.assertRaises(AssertionError):
                    matcher(self, forged)

    def test_each_removal_is_rejected_by_the_whole_clarification(self):
        for sentence in ADDED_SENTENCES:
            forged = _bullet_without(self.real, sentence)
            with self.subTest(removed=sentence):
                with self.assertRaises(AssertionError):
                    _assert_url_credential_clarification_stated(self, forged)

    def test_each_removal_keeps_the_kept_statements(self):
        for sentence in ADDED_SENTENCES:
            forged = _bullet_without(self.real, sentence)
            with self.subTest(removed=sentence):
                _assert_kept_statements(self, forged)

    def test_removing_a_kept_statement_is_rejected(self):
        for statement in KEPT_STATEMENTS:
            forged = _normalize(self.real).replace(statement, "", 1)
            with self.subTest(removed=statement):
                self.assertNotEqual(forged, _normalize(self.real))
                with self.assertRaises(AssertionError):
                    _assert_kept_statements(self, forged)


class TestStatementMutationRejected(unittest.TestCase):
    """AC-1: a sentence that is present but states something else is
    rejected."""

    @classmethod
    def setUpClass(cls):
        cls.real = _exception_bullet(_ssot_text())

    def _mutations(self):
        return {
            "path-widened-to-a-url": (
                SENTENCE_FILE_SYSTEM_PATH,
                "A path, here and in `## Responsibility boundary`'s \"beyond "
                "paths\", means a file-system path or a URL.",
                _assert_path_means_file_system_path,
            ),
            "path-no-longer-names-the-responsibility-boundary": (
                SENTENCE_FILE_SYSTEM_PATH,
                "A path means a file-system path.",
                _assert_path_means_file_system_path,
            ),
            "url-is-a-path": (
                SENTENCE_URL_NOT_A_PATH,
                "A URL is a path in this sense.",
                _assert_url_is_not_a_path,
            ),
            "credential-only-in-the-query": (
                SENTENCE_URL_CREDENTIAL,
                "A credential carried in the query of a URL is a secret "
                "portion under this exception.",
                _assert_url_credential_is_secret_portion,
            ),
            "credential-path-component-excluded": (
                SENTENCE_URL_CREDENTIAL,
                "A credential carried in any part of a URL, its path "
                "component excluded, is a secret portion under this "
                "exception, whether it sits in the query or the user "
                "information.",
                _assert_url_credential_is_secret_portion,
            ),
            "whole-url-replaced": (
                SENTENCE_PLACEHOLDER,
                "The whole URL is replaced by the fixed placeholder.",
                _assert_exactly_that_portion_is_replaced,
            ),
            "replaced-by-a-count": (
                SENTENCE_PLACEHOLDER,
                "Exactly that portion is replaced by a count.",
                _assert_exactly_that_portion_is_replaced,
            ),
            "second-exception-added": (
                SENTENCE_NO_SECOND_EXCEPTION,
                "This adds a second exception for URLs.",
                _assert_no_second_exception,
            ),
        }

    def test_each_mutated_bullet_differs_from_the_real_one(self):
        for name, (sentence, replacement, _matcher) in self._mutations().items():
            forged = _bullet_with_replacement(self.real, sentence, replacement)
            with self.subTest(mutation=name):
                self.assertNotEqual(forged, self.real)

    def test_each_mutation_is_rejected_by_its_matcher(self):
        for name, (sentence, replacement, matcher) in self._mutations().items():
            forged = _bullet_with_replacement(self.real, sentence, replacement)
            with self.subTest(mutation=name):
                matcher(self, self.real)  # non-vacuity: accepted before
                with self.assertRaises(AssertionError):
                    matcher(self, forged)

    def test_each_mutated_bullet_keeps_the_kept_statements(self):
        for name, (sentence, replacement, _matcher) in self._mutations().items():
            forged = _bullet_with_replacement(self.real, sentence, replacement)
            with self.subTest(mutation=name):
                _assert_kept_statements(self, forged)


class TestUnchangedSections(unittest.TestCase):
    """AC-3: the sections the task must not touch are byte-identical to the
    base commit."""

    @classmethod
    def setUpClass(cls):
        cls.text = _ssot_text()

    def test_every_pinned_section_exists_in_the_real_ssot(self):
        sections = _sections(self.text)
        for name in UNCHANGED_SECTION_DIGESTS:
            with self.subTest(section=name):
                self.assertIn(name, sections)
                self.assertGreater(len(sections[name].strip()), 0)

    def test_ac3_the_real_ssot_matches_the_pinned_digests(self):
        _assert_unchanged_sections(self, self.text)

    def test_the_five_sections_of_ac3_are_the_ones_pinned(self):
        # `## Escaping` left the document (emit-batch-result-script/task0002),
        # so four sections are pinned; the name of this method is kept
        # because records cite it.
        self.assertEqual(
            sorted(UNCHANGED_SECTION_DIGESTS),
            sorted(
                [
                    "Purpose",
                    "Result format",
                    "Responsibility boundary",
                    "Result on a non-terminal turn",
                ]
            ),
        )
        self.assertNotIn("Escaping", _sections(self.text))

    def test_the_digest_is_sensitive_to_a_one_character_change(self):
        sections = _sections(self.text)
        for name, digest in UNCHANGED_SECTION_DIGESTS.items():
            changed = _one_character_change(sections[name])
            with self.subTest(section=name):
                self.assertEqual(len(changed), len(sections[name]))
                self.assertNotEqual(changed, sections[name])
                self.assertEqual(_digest(sections[name]), digest)
                self.assertNotEqual(_digest(changed), digest)

    def test_a_one_character_change_in_a_pinned_section_is_rejected(self):
        spans = _section_spans(self.text)
        for name in UNCHANGED_SECTION_DIGESTS:
            start, end = spans[name]
            body = self.text[start:end]
            forged = self.text[:start] + _one_character_change(body) + self.text[end:]
            with self.subTest(section=name):
                self.assertNotEqual(forged, self.text)
                with self.assertRaises(AssertionError):
                    _assert_unchanged_sections(self, forged)

    def test_a_missing_section_is_rejected(self):
        forged = self.text.replace(
            "## Result on a non-terminal turn\n", "## Renamed section\n"
        )
        self.assertNotEqual(forged, self.text)
        with self.assertRaises(AssertionError):
            _assert_unchanged_sections(self, forged)

    def test_editing_the_exception_bullet_leaves_the_pinned_sections_alone(self):
        forged = _replace_exception_bullet(self.text, PRE_CHANGE_EXCEPTION_BULLET)
        self.assertNotEqual(forged, self.text)
        _assert_unchanged_sections(self, forged)


# --- Import self-check ------------------------------------------------------

_STDLIB_MODULES = set(sys.stdlib_module_names) | set(sys.builtin_module_names)


def _imported_top_level_modules(source):
    tree = ast.parse(source)
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                modules.add("." * node.level + (node.module or ""))
            elif node.module:
                modules.add(node.module.split(".")[0])
    return modules


def _disallowed_imports(source):
    """Imports other than the standard library, and any import of another
    test module (absolute `test_*` / `tests` names or relative)."""
    return {
        name
        for name in _imported_top_level_modules(source)
        if name.startswith(".")
        or name == "tests"
        or name.startswith("test_")
        or name not in _STDLIB_MODULES
    }


class TestOwnImports(unittest.TestCase):
    """This module imports the standard library only, and no other test
    module."""

    def test_this_modules_own_source_has_no_disallowed_import(self):
        source = Path(__file__).read_text(encoding="utf-8")
        self.assertIn("hashlib", _imported_top_level_modules(source))  # non-vacuity
        self.assertEqual(_disallowed_imports(source), set())

    def test_checker_accepts_a_stdlib_only_source(self):
        self.assertEqual(
            _disallowed_imports("import re\nfrom pathlib import Path\n"), set()
        )

    def test_checker_rejects_a_third_party_import(self):
        self.assertEqual(_disallowed_imports("import yaml\n"), {"yaml"})

    def test_checker_rejects_an_import_of_another_test_module(self):
        for forged in (
            "import test_nonterminal_result_contract\n",
            "from test_batch_stop_contract import _sections\n",
            "from tests import test_batch_stop_contract\n",
            "from . import helper\n",
        ):
            with self.subTest(source=forged):
                self.assertNotEqual(_disallowed_imports(forged), set())


if __name__ == "__main__":
    unittest.main()
