"""
JATS XML parser and paragraph chunker.
Every chunk carries an addressable provenance span (section_xpath, paragraph_index,
char offsets). No quote can appear in output without a stored span.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from lxml import etree

from backend.assessment.paper_context import PassageSpan, QuotableChunk, SectionType

log = logging.getLogger(__name__)

_STRIP_TAGS = frozenset({"xref", "italic", "bold", "sup", "sub", "named-content", "ext-link"})


def _localname(tag) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.split("}")[-1] if "}" in tag else tag


def infer_section_type(section_title: str | None) -> str:
    """Map a JATS section title to a SectionType value (section-tagged chunking)."""
    t = (section_title or "").lower()
    if "method" in t or "material" in t or "experimental" in t:
        return "Methods"
    if "result" in t or "finding" in t:
        return "Results"
    if "discussion" in t:
        return "Discussion"
    if "conclusion" in t or "summary" in t:
        return "Conclusion"
    return "Other"


@dataclass
class Paragraph:
    pmcid: str
    section_xpath: str
    section_title: str
    paragraph_index: int
    text: str
    unit_kind: str = "paragraph"   # "paragraph" | "table" | "figure"
    section_type: str = "Other"    # Methods | Results | Discussion | Conclusion | Table | Figure | Other
    char_count: int = field(init=False)
    #: (start, end) of every sentence in ``text``, computed once here at chunk time.
    #:
    #: This is the span vocabulary the extraction contract speaks in: a model names
    #: a sentence range and the server reconstructs the quote from its own offsets,
    #: rather than the model transcribing a quote the server then has to find again.
    #: Computing it once per paragraph also means the boundaries cannot differ
    #: between the prompt the model read and the span the server stores.
    sentence_offsets: list[tuple[int, int]] = field(init=False, default_factory=list)

    def __post_init__(self) -> None:
        self.char_count = len(self.text)
        # Tables and figures are deliberately NOT sentence-split: their evidence is
        # a cell or a caption clause, finer than a sentence, and the existing
        # character cut is informative there. They keep the character vocabulary.
        if self.unit_kind == "paragraph":
            try:
                from backend.assessment.span_canonical import sentence_bounds
                self.sentence_offsets = sentence_bounds(self.text)
            except Exception:   # noqa: BLE001 — chunking must never fail on this
                self.sentence_offsets = [(0, len(self.text))]
        else:
            self.sentence_offsets = [(0, len(self.text))]

    def sentence_span(self, first: int, last: int | None = None) -> tuple[int, int] | None:
        """Character offsets covering sentences ``first``..``last`` inclusive.

        The server-side half of the sentence vocabulary: the model says which
        sentences carry the claim, this turns that into a span. Returns None when
        the indices do not exist, which is a rejection the caller must record —
        an out-of-range sentence index is the sentence-vocabulary equivalent of a
        quote that could not be found.
        """
        bounds = self.sentence_offsets or [(0, len(self.text))]
        if last is None:
            last = first
        if first < 0 or last < first or last >= len(bounds):
            return None
        start = bounds[first][0]
        end = bounds[last][1]
        # Trim trailing whitespace the segmenter attaches to a sentence, so the
        # reconstructed quote never ends in a space.
        while end > start and self.text[end - 1].isspace():
            end -= 1
        return (start, end)

    def quote_for_sentences(self, first: int, last: int | None = None) -> str | None:
        """The verbatim quote for a sentence range, read from this paragraph."""
        span = self.sentence_span(first, last)
        return self.text[span[0]:span[1]] if span else None

    def span_for_quote(self, quote: str) -> tuple[int, int] | None:
        """Return (char_start, char_end) of quote in text, or None if not found.

        Tries, in order: exact match, case-insensitive match, a whitespace-
        normalised match, and finally a fuzzy re-anchoring tier. Every tier returns
        offsets into the ORIGINAL text, so the span is always a real substring of
        self.text. Callers must store ``self.text[start:end]`` as the verbatim
        quote (never the model's near-miss wording) to keep the no-quote-without-
        span invariant exact.
        """
        idx = self.text.find(quote)
        if idx != -1:
            return (idx, idx + len(quote))

        # Case-insensitive for minor normalisation differences.
        lower = self.text.lower()
        idx = lower.find(quote.lower())
        if idx != -1:
            return (idx, idx + len(quote))

        # Whitespace-normalised match: collapse runs of whitespace in both the
        # paragraph and the quote, find on the normalised forms, then map the
        # normalised offsets back to offsets in the original text.
        span = self._span_via_normalised_whitespace(quote)
        if span is not None:
            return span

        # Fuzzy re-anchoring: rescue near-miss quotes (a dropped/added word, a
        # smart-quote, a hyphen) by aligning the quote to the closest real
        # substring and accepting only above a high similarity threshold.
        return self._span_via_fuzzy(quote)

    def _span_via_normalised_whitespace(self, quote: str) -> tuple[int, int] | None:
        # Build a normalised version of self.text and an index map from each
        # normalised char position to the original char position.
        norm_chars: list[str] = []
        norm_to_orig: list[int] = []
        prev_ws = False
        for i, ch in enumerate(self.text):
            if ch.isspace():
                if prev_ws:
                    continue
                norm_chars.append(" ")
                norm_to_orig.append(i)
                prev_ws = True
            else:
                norm_chars.append(ch)
                norm_to_orig.append(i)
                prev_ws = False
        norm_text = "".join(norm_chars)

        norm_quote = re.sub(r"\s+", " ", quote).strip()
        if not norm_quote:
            return None

        pos = norm_text.lower().find(norm_quote.lower())
        if pos == -1:
            return None

        start_orig = norm_to_orig[pos]
        end_norm = pos + len(norm_quote) - 1
        end_orig = norm_to_orig[end_norm] + 1
        # Invariant: must map to a real substring of the original text.
        if start_orig < 0 or end_orig > len(self.text) or start_orig >= end_orig:
            return None
        return (start_orig, end_orig)

    # Minimum quote length (chars) eligible for fuzzy re-anchoring, and the
    # minimum similarity between the model's quote and the aligned real substring.
    _FUZZY_MIN_LEN = 16
    _FUZZY_MIN_RATIO = 0.90

    def _span_via_fuzzy(self, quote: str) -> tuple[int, int] | None:
        """Align a near-miss quote to the closest contiguous region of the text.

        Returns offsets into the ORIGINAL text spanning from the first to the last
        matching block between the (normalised) quote and the text, accepted only
        when that real substring is ≥ ``_FUZZY_MIN_RATIO`` similar to the quote.
        Short quotes are not eligible (too risky to fuzzy-match). The caller stores
        the real substring, so no fabricated text can enter the evidence base.
        """
        import difflib

        norm_quote = re.sub(r"\s+", " ", quote).strip()
        if len(norm_quote) < self._FUZZY_MIN_LEN:
            return None

        sm = difflib.SequenceMatcher(a=self.text, b=norm_quote, autojunk=False)
        blocks = [b for b in sm.get_matching_blocks() if b.size > 0]
        if not blocks:
            return None
        start = blocks[0].a
        end = blocks[-1].a + blocks[-1].size
        if start < 0 or end > len(self.text) or start >= end:
            return None

        candidate = self.text[start:end]
        # Guard against pathological over-long spans (alignment gone wrong).
        if len(candidate) > max(len(norm_quote) * 3, 400):
            return None
        ratio = difflib.SequenceMatcher(
            a=re.sub(r"\s+", " ", candidate).strip().lower(),
            b=norm_quote.lower(),
            autojunk=False,
        ).ratio()
        if ratio >= self._FUZZY_MIN_RATIO:
            return (start, end)
        return None


class JatsChunker:
    """Parse JATS fullTextXML into addressable paragraphs."""

    BODY_SECTIONS = [
        "body", "front/article-meta", "back/ref-list",
    ]

    def chunk(self, pmcid: str, xml_text: str) -> list[Paragraph]:
        try:
            root = etree.fromstring(xml_text.encode("utf-8"))
        except etree.XMLSyntaxError as exc:
            log.warning("JATS parse error for %s: %s", pmcid, exc.__class__.__name__)
            return []

        paragraphs: list[Paragraph] = []
        para_idx = 0

        body = root.find(".//body")
        if body is None:
            body = root

        for sec_el in body.iter("sec"):
            sec_xpath = self._xpath_of(sec_el, root)
            title_el = sec_el.find("title")
            sec_title = title_el.text.strip() if title_el is not None and title_el.text else ""
            sec_type = infer_section_type(sec_title)
            for p_el in sec_el.findall("p"):
                text = self._element_text(p_el)
                if len(text.strip()) < 20:
                    continue
                paragraphs.append(Paragraph(
                    pmcid=pmcid,
                    section_xpath=sec_xpath,
                    section_title=sec_title,
                    paragraph_index=para_idx,
                    text=text,
                    section_type=sec_type,
                ))
                para_idx += 1

        # Fallback: top-level <p> elements not inside <sec>
        for p_el in body.findall("p"):
            text = self._element_text(p_el)
            if len(text.strip()) < 20:
                continue
            paragraphs.append(Paragraph(
                pmcid=pmcid,
                section_xpath="body",
                section_title="",
                paragraph_index=para_idx,
                text=text,
            ))
            para_idx += 1

        # Tables and figure captions carry the BMD/dose/incidence numbers used by
        # empirical-support concordance (design §3). Emit them as spannable units so
        # those values can be grounded verbatim — preserving no-quote-without-span.
        para_idx = self._chunk_tables_and_figures(root, pmcid, paragraphs, para_idx)
        # The abstract usually states the headline dose-response / temporal claim, so
        # it must be quotable too. Emitted LAST so body paragraphs keep the indices they
        # had before abstracts were indexed — stored spans and reused statement-bank
        # entries point at (pmcid, paragraph_index), and renumbering would break them.
        # Readers order the abstract first via full_text.render_paper_block().
        para_idx = self._chunk_abstract(root, pmcid, paragraphs, para_idx)

        log.debug("Chunked %s → %d paragraphs", pmcid, len(paragraphs))
        return paragraphs

    def _chunk_abstract(
        self, root: etree._Element, pmcid: str, paragraphs: list["Paragraph"], para_idx: int
    ) -> int:
        """Emit abstract paragraphs as spannable units.

        Covers plain ``<abstract><p>``, structured ``<abstract><sec><title>/<p>`` and
        typed abstracts (``abstract-type="author-summary"`` and similar), which are
        separate elements in JATS.
        """
        for abstract_el in root.iter("abstract"):
            a_type = (abstract_el.get("abstract-type") or "").strip()
            label = a_type.replace("-", " ").title() if a_type else "Abstract"
            xpath = f"front/article-meta/abstract[@abstract-type='{a_type}']" if a_type \
                else "front/article-meta/abstract"
            # structured abstracts: one unit per labelled section, keeping its heading
            sections = abstract_el.findall("sec")
            if sections:
                for sec_el in sections:
                    title_el = sec_el.find("title")
                    sec_title = (title_el.text or "").strip() if title_el is not None else ""
                    for p_el in sec_el.findall("p"):
                        text = self._element_text(p_el)
                        if len(text.strip()) < 20:
                            continue
                        paragraphs.append(Paragraph(
                            pmcid=pmcid,
                            section_xpath=xpath,
                            section_title=f"{label} — {sec_title}" if sec_title else label,
                            paragraph_index=para_idx,
                            text=text,
                            section_type=infer_section_type(sec_title or label),
                        ))
                        para_idx += 1
                continue
            for p_el in abstract_el.findall("p"):
                text = self._element_text(p_el)
                if len(text.strip()) < 20:
                    continue
                paragraphs.append(Paragraph(
                    pmcid=pmcid,
                    section_xpath=xpath,
                    section_title=label,
                    paragraph_index=para_idx,
                    text=text,
                    section_type=infer_section_type(label),
                ))
                para_idx += 1
        return para_idx

    def _chunk_tables_and_figures(
        self, root: etree._Element, pmcid: str, paragraphs: list["Paragraph"], para_idx: int
    ) -> int:
        # <table-wrap>: caption + each row's cells as separate spannable units.
        for tw in root.iter("table-wrap"):
            tw_xpath = self._xpath_of(tw, root)
            label = self._first_text(tw, "label")
            caption_el = tw.find("caption")
            caption = self._element_text(caption_el) if caption_el is not None else ""
            cap_text = " ".join(t for t in (label, caption) if t).strip()
            if len(cap_text) >= 8:
                paragraphs.append(Paragraph(
                    pmcid=pmcid, section_xpath=tw_xpath,
                    section_title=label or "Table", paragraph_index=para_idx,
                    text=cap_text, unit_kind="table", section_type="Table",
                ))
                para_idx += 1
            # Each table row → one unit (keeps dose/incidence values localised).
            for row in tw.iter("tr"):
                cells = [self._element_text(c) for c in row if _localname(c.tag) in ("td", "th")]
                row_text = " | ".join(c for c in cells if c).strip()
                if len(row_text) >= 8:
                    paragraphs.append(Paragraph(
                        pmcid=pmcid, section_xpath=tw_xpath,
                        section_title=label or "Table", paragraph_index=para_idx,
                        text=row_text, unit_kind="table", section_type="Table",
                    ))
                    para_idx += 1

        # <fig>: caption text as a spannable unit.
        for fig in root.iter("fig"):
            fig_xpath = self._xpath_of(fig, root)
            label = self._first_text(fig, "label")
            caption_el = fig.find("caption")
            caption = self._element_text(caption_el) if caption_el is not None else ""
            fig_text = " ".join(t for t in (label, caption) if t).strip()
            if len(fig_text) >= 8:
                paragraphs.append(Paragraph(
                    pmcid=pmcid, section_xpath=fig_xpath,
                    section_title=label or "Figure", paragraph_index=para_idx,
                    text=fig_text, unit_kind="figure", section_type="Figure",
                ))
                para_idx += 1
        return para_idx

    @staticmethod
    def _first_text(el: etree._Element, tag: str) -> str:
        child = el.find(tag)
        return (child.text or "").strip() if child is not None and child.text else ""

    @staticmethod
    def _element_text(el: etree._Element) -> str:
        """Extract readable text, collapsing inline markup."""
        parts = []
        if el.text:
            parts.append(el.text)
        for child in el:
            if child.tag in _STRIP_TAGS or (
                isinstance(child.tag, str) and child.tag.split("}")[-1] in _STRIP_TAGS
            ):
                if child.text:
                    parts.append(child.text)
            else:
                parts.append(JatsChunker._element_text(child))
            if child.tail:
                parts.append(child.tail)
        text = " ".join(parts)
        return re.sub(r"\s+", " ", text).strip()

    @staticmethod
    def _xpath_of(el: etree._Element, root: etree._Element) -> str:
        """Approximate XPath for provenance (not for re-querying, just for display)."""
        parts = []
        current = el
        while current is not None and current is not root:
            parent = current.getparent()
            if parent is None:
                break
            tag = current.tag.split("}")[-1] if "}" in current.tag else current.tag
            siblings = [c for c in parent if c.tag == current.tag]
            if len(siblings) > 1:
                idx = siblings.index(current) + 1
                parts.append(f"{tag}[{idx}]")
            else:
                parts.append(tag)
            current = parent
        parts.reverse()
        return "/".join(parts) or "body"

    def chunk_with_section_tags(self, pmcid: str, xml_text: str) -> list[QuotableChunk]:
        """Parse JATS XML and emit quotable chunks tagged by section type.

        Includes <sec><p>, <table-wrap>, and <fig> elements, each tagged with
        the inferred section type (Methods, Results, Discussion, etc.).
        """
        try:
            root = etree.fromstring(xml_text.encode("utf-8"))
        except etree.XMLSyntaxError as exc:
            log.warning("JATS parse error for %s: %s", pmcid, exc.__class__.__name__)
            return []

        chunks: list[QuotableChunk] = []
        position = 0

        # Helper: map section title to SectionType
        def infer_section_type(section_title: str) -> SectionType:
            title_lower = (section_title or "").lower()
            if "method" in title_lower:
                return SectionType.METHODS
            elif "result" in title_lower:
                return SectionType.RESULTS
            elif "discussion" in title_lower:
                return SectionType.DISCUSSION
            elif "conclusion" in title_lower:
                return SectionType.CONCLUSION
            else:
                return SectionType.OTHER

        # Traverse <body> sections
        body = root.find(".//body")
        if body is None:
            body = root

        for sec_elem in body.findall(".//sec"):
            # Get section title
            title_elem = sec_elem.find("title")
            section_title = (
                title_elem.text.strip() if title_elem is not None and title_elem.text else "Untitled"
            )
            current_section_type = infer_section_type(section_title)
            sec_xpath = self._xpath_of(sec_elem, root)

            # Extract paragraphs in this section
            for para_idx, para_elem in enumerate(sec_elem.findall("p")):
                para_text = self._element_text(para_elem)
                if para_text and len(para_text.strip()) >= 20:
                    chunk = QuotableChunk(
                        id=f"{pmcid}:{current_section_type.value}.p{position}",
                        text=para_text,
                        section_type=current_section_type,
                        span=PassageSpan(
                            pmcid=pmcid,
                            section_xpath=sec_xpath,
                            paragraph_index=para_idx,
                            char_start=0,
                            char_end=len(para_text),
                            verbatim_quote=para_text[:100],  # store first 100 chars
                        ),
                        position=position,
                    )
                    chunks.append(chunk)
                    position += 1

            # Extract tables
            for table_wrap in sec_elem.findall("table-wrap"):
                caption_elem = table_wrap.find("caption")
                caption = (
                    self._element_text(caption_elem) if caption_elem is not None else ""
                )
                label_elem = table_wrap.find("label")
                label = label_elem.text.strip() if label_elem is not None and label_elem.text else ""

                # Table caption
                cap_text = " ".join(t for t in (label, caption) if t).strip()
                if len(cap_text) >= 8:
                    tw_xpath = self._xpath_of(table_wrap, root)
                    chunk = QuotableChunk(
                        id=f"{pmcid}:{current_section_type.value}.table{position}",
                        text=cap_text,
                        section_type=SectionType.TABLE,
                        span=PassageSpan(
                            pmcid=pmcid,
                            section_xpath=tw_xpath,
                            paragraph_index=0,
                            char_start=0,
                            char_end=len(cap_text),
                            verbatim_quote=cap_text[:100],
                        ),
                        position=position,
                    )
                    chunks.append(chunk)
                    position += 1

                # Table rows
                table_elem = table_wrap.find("table")
                if table_elem is not None:
                    row_idx = 0
                    for row in table_elem.iter("tr"):
                        cells = [
                            self._element_text(c)
                            for c in row
                            if _localname(c.tag) in ("td", "th")
                        ]
                        row_text = " | ".join(c for c in cells if c).strip()
                        if len(row_text) >= 8:
                            chunk = QuotableChunk(
                                id=f"{pmcid}:{current_section_type.value}.table-row{position}",
                                text=row_text,
                                section_type=SectionType.TABLE,
                                span=PassageSpan(
                                    pmcid=pmcid,
                                    section_xpath=tw_xpath,
                                    paragraph_index=row_idx,
                                    char_start=0,
                                    char_end=len(row_text),
                                    verbatim_quote=row_text[:100],
                                ),
                                position=position,
                            )
                            chunks.append(chunk)
                            position += 1
                            row_idx += 1

            # Extract figures
            for fig in sec_elem.findall("fig"):
                caption_elem = fig.find("caption")
                caption = (
                    self._element_text(caption_elem) if caption_elem is not None else ""
                )
                label_elem = fig.find("label")
                label = label_elem.text.strip() if label_elem is not None and label_elem.text else ""

                fig_text = " ".join(t for t in (label, caption) if t).strip()
                if len(fig_text) >= 8:
                    fig_xpath = self._xpath_of(fig, root)
                    chunk = QuotableChunk(
                        id=f"{pmcid}:{current_section_type.value}.fig{position}",
                        text=f"Figure caption: {fig_text}",
                        section_type=SectionType.FIGURE,
                        span=PassageSpan(
                            pmcid=pmcid,
                            section_xpath=fig_xpath,
                            paragraph_index=0,
                            char_start=0,
                            char_end=len(fig_text),
                            verbatim_quote=fig_text[:100],
                        ),
                        position=position,
                    )
                    chunks.append(chunk)
                    position += 1

        log.debug("Chunked %s with section tags → %d chunks", pmcid, len(chunks))
        return chunks
