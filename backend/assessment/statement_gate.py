"""The deterministic gate on a statement's claim, quote and key phrase.

Every check here is a string test, so the gate costs no model call. It runs when a
statement is grounded and returns the names of the checks that failed. The names
are recorded on the statement (``gate``) and logged whether or not anything is
blocked: the caps are measured first (owner decision 11 C) and enforced only when
``ENFORCE_STATEMENT_CAPS`` is switched on.

With enforcement on, a statement that fails gets one retry (the model is told
which checks failed and asked for a shorter one) and is then rejected with the
reasons. The numbers below are the numbers the prompt tells the model
(``prompts.CLAIM_RULES``).
"""

from __future__ import annotations

import re
import unicodedata

#: The ONE switch. False: failures are recorded and logged, nothing is blocked.
#: True: a failing statement gets one retry, then is rejected with its reasons.
ENFORCE_STATEMENT_CAPS = False

CLAIM_MAX_WORDS = 25
CLAIM_MAX_CHARS = 200
BRACKET_MAX_WORDS = 8
QUOTE_MAX_SENTENCES = 2
QUOTE_MAX_CHARS = 400
KEY_TEXT_MAX_CHARS = 240

#: A claim that opens with one of these cannot be read without its sentence.
PRONOUN_STARTS = frozenset({
    "this", "these", "that", "those", "it", "its", "they", "their", "such",
})

_TOKEN_EDGE = ".,;:()[]{}\"'“”‘’"
_BRACKETED = re.compile(r"\[([^\]]*)\]")


def norm(text: str) -> str:
    """Case, spacing and dash variants removed; digits and letters untouched."""
    t = unicodedata.normalize("NFKC", text or "").lower()
    t = t.replace("\u2212", "-").replace("\u2013", "-").replace("\u2014", "-")
    return " ".join(t.split())


#: A name, not a measurement: starts with a letter, has digits and no comparison
#: sign (IRAK4, TAK1, CYP3A4, IL-1β), or a chemical locant (1,4-Naphthoquinone).
#: "p<0.05" and "n=12" carry a sign, so they stay measurements.
_IDENTIFIER = re.compile(r"^(?:[^\W\d_][^\s=<>≤≥~≈]*|\d+(?:,\d+)+-[^\W\d_].*)$")


def digit_tokens(claim: str) -> list[str]:
    """Whitespace tokens of the claim that carry a measured digit, edge punctuation
    trimmed. Gene, protein and chemical names that contain digits are left out."""
    out = []
    for raw in claim.split():
        tok = raw.strip(_TOKEN_EDGE)
        if tok and any(c.isdigit() for c in tok) and not _IDENTIFIER.match(tok):
            out.append(tok)
    return out


def starts_with_pronoun(claim: str) -> bool:
    words = (claim or "").split()
    return bool(words) and words[0].strip(_TOKEN_EDGE).lower() in PRONOUN_STARTS


def sentence_count(quote: str) -> int:
    from backend.assessment.span_canonical import sentence_bounds
    return sum(1 for a, b in sentence_bounds(quote) if quote[a:b].strip())


def locate_key(quote: str, key_text: str | None) -> tuple[int, int] | None:
    """Offsets of ``key_text`` inside ``quote`` (end exclusive), or None.

    Exact match first, then a case-insensitive one. Either way the offsets index
    the stored quote, so the card can cut the real text at them.
    """
    key = (key_text or "").strip()
    if not key or not quote:
        return None
    i = quote.find(key)
    if i < 0:
        i = quote.lower().find(key.lower())
    return (i, i + len(key)) if i >= 0 else None


def _has_number(quote: str, token: str) -> bool:
    """``token`` occurs in ``quote`` as a whole number: "5" is not found in "45",
    "2.5" or "5.1", and "3.5" is not found in "13.5"."""
    return re.search(rf"(?<!\d)(?<!\d[.,]){re.escape(token)}(?!\d)(?![.,]\d)", quote) is not None


def check_statement(
    claim: str, quote: str, *, key_text: str | None = None,
    table_ref: dict | None = None, is_table: bool = False,
    row_text: str = "", table_texts: tuple[str, ...] | list[str] = (),
) -> list[str]:
    """The names of the checks this statement fails, in a fixed order.

    ``is_table`` marks a quote taken from a table row. It is then one cell, named
    by ``table_ref`` (``row_label``, ``column_header``, ``cell_value``), and each
    of the three is looked up in the indexed table: the row label and the value in
    the row the quote came from (``row_text``), the header anywhere in the table
    (``table_texts``). A table row is not a sentence, so the sentence and length
    caps on the quote do not apply to it.
    """
    claim = (claim or "").strip()
    quote = quote or ""
    failed: list[str] = []

    if len(claim.split()) > CLAIM_MAX_WORDS or len(claim) > CLAIM_MAX_CHARS:
        failed.append("claim_too_long")
    if starts_with_pronoun(claim):
        failed.append("claim_pronoun_start")
    if sum(len(b.split()) for b in _BRACKETED.findall(claim)) > BRACKET_MAX_WORDS:
        failed.append("claim_bracket_too_long")
    nq = norm(quote)
    if any(not _has_number(nq, norm(t)) for t in digit_tokens(claim)):
        failed.append("claim_number_not_in_quote")

    if not is_table:
        if sentence_count(quote) > QUOTE_MAX_SENTENCES:
            failed.append("quote_too_many_sentences")
        if len(quote) > QUOTE_MAX_CHARS:
            failed.append("quote_too_long")

    if key_text:
        if len(key_text) > KEY_TEXT_MAX_CHARS:
            failed.append("key_text_too_long")
        if locate_key(quote, key_text) is None:
            failed.append("key_text_not_in_quote")

    if is_table:
        failed.extend(_table_failures(table_ref, row_text, table_texts))
    return failed


def _table_failures(ref: dict | None, row_text: str, table_texts) -> list[str]:
    if not isinstance(ref, dict) or not all(
            str(ref.get(k) or "").strip()
            for k in ("row_label", "column_header", "cell_value")):
        return ["table_cell_missing"]
    row = norm(row_text)
    table = norm(" ".join(table_texts))
    failed = []
    if norm(str(ref["row_label"])) not in row:
        failed.append("table_row_label_not_found")
    if norm(str(ref["column_header"])) not in table:
        failed.append("table_column_header_not_found")
    if norm(str(ref["cell_value"])) not in row:
        failed.append("table_cell_value_not_found")
    return failed


def blocks(failed: list[str]) -> bool:
    """True when these failures stop the statement (only with enforcement on)."""
    return ENFORCE_STATEMENT_CAPS and bool(failed)
