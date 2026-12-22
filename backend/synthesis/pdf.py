"""
NA-15: print-ready output, and the server-side PDF engine behind OD-16.

Two things, and the order matters.

**Print-ready HTML is the primary path.** Every exported page already carries
an ``@media print`` block with an A4 page box; this module adds the one thing
NA-15 names that the page did not have — the **source sha256, visible on the
printed page**, in a running footer so it survives the page break. A printed
assessment with no checksum cannot be matched back to the snapshot it was read
from, and a PDF is the form in which an assessment is most often circulated
without its bundle.

**The server-side engine is EXPECTED.** OD-16 accepted the dependency and
OD7E-06 was answered A on 2026-12-11: the engine goes in the image. WeasyPrint
is therefore a declared dependency in ``pyproject.toml``, pinned exactly, and
in a correctly built image :func:`engine_status` reports ``available: True``.

Detection stays, because a declared dependency is not the same as a present
one. WeasyPrint is not importable by a pure ``pip install`` on a bare image:
it renders through Pango and Cairo, which are system libraries, and a
container that does not carry them fails at import, not at call time. A bare
developer checkout is the same case. So the absence is still detected and
still produces a refusal naming what is missing rather than a 500 — but it is
now reported as a **misconfigured environment**, not as an accepted optional
state. :data:`ENGINE_IS_EXPECTED` is what distinguishes the two, and
``status["expected"]`` carries it to every caller.

The system libraries are listed in :data:`SYSTEM_PACKAGES` and recorded, with
the licence each package declares, in ``docs/legal/IMAGE_COMPONENTS.md``. A test holds those
two in agreement, because this repository has no image build for them to drift
from: see the note that accompanied this change.
"""

from __future__ import annotations

import logging
import re

log = logging.getLogger(__name__)

#: True from OD7E-06 (answered A, 2026-12-11). The engine is a declared
#: dependency, so its absence is an environment that was not built to spec,
#: not a choice this installation made.
ENGINE_IS_EXPECTED: bool = True

#: What a Debian-family image needs for WeasyPrint to import. Named here so the
#: refusal, the documentation and the image build cannot drift apart;
#: ``docs/legal/IMAGE_COMPONENTS.md`` carries the same list with each package's declared
#: licence, and a test asserts the two agree.
#:
#: ``libharfbuzz0b`` is listed explicitly even though Pango depends on it:
#: HarfBuzz is loaded directly by the renderer, and naming it stops an image
#: acquiring a Pango built against a shaper nobody chose.
SYSTEM_PACKAGES: tuple[str, ...] = (
    "libpango-1.0-0", "libpangoft2-1.0-0", "libcairo2", "libgdk-pixbuf-2.0-0",
    "libharfbuzz0b", "libffi-dev", "shared-mime-info", "fonts-dejavu-core",
)

#: What the image now carries, and what carrying it costs. Before OD7E-06 was
#: answered this note was a decision aid: here is what the engine WOULD cost.
#: The decision is taken, so it now states a cost the image HAS, and the
#: obligation that comes with it. The two facts are unchanged — the size and
#: the widened surface are properties of the libraries, not of the decision.
IMAGE_COST_NOTE = (
    "WeasyPrint itself is a pure-Python wheel. Its renderer is not: Pango, "
    "Cairo, HarfBuzz and gdk-pixbuf are system libraries, and with their "
    "dependencies and the DejaVu core fonts they add roughly 60-90 MB to a "
    "slim Debian image. The image carries them from OD7E-06. That widens the "
    "base image's security surface and the widening is now permanent: Cairo, "
    "Pango and HarfBuzz are C libraries that parse fonts and images, and they "
    "carry CVEs on their own release cadence, independent of the Python "
    "dependency pins. Rebuilding the image on a base-image security update is "
    "therefore part of operating Ponder, not an occasional task.")


class PdfEngineUnavailable(RuntimeError):
    """No server-side PDF engine is installed. Carries what is missing."""


def engine_status() -> dict[str, object]:
    """Whether a PDF can be rendered here, and what is missing when it cannot."""
    try:
        import weasyprint  # noqa: F401
    except (ImportError, OSError) as exc:
        # One branch for both. ImportError is a missing wheel; OSError is the
        # Pango/Cairo failure mode, where the wheel imports and the shared
        # library underneath it does not. They are the same fault to an
        # operator — the environment was not built to spec — and splitting
        # them produced two payloads that had to be kept identical by hand.
        return {
            "available": False,
            "expected": ENGINE_IS_EXPECTED,
            "engine": "weasyprint",
            "reason": str(exc),
            "missing_system_library": _missing_library(str(exc)),
            "system_packages": list(SYSTEM_PACKAGES),
            "cost": IMAGE_COST_NOTE,
            "note": (
                "WeasyPrint is a declared dependency of Ponder (OD7E-06) and a "
                "correctly built image carries it. This installation does not, "
                "so it was not built to specification: install the system "
                "packages above and reinstall the pinned wheel. A bare "
                "developer checkout reaches this path legitimately; a "
                "deployment should not."),
        }
    return {"available": True,
            "expected": ENGINE_IS_EXPECTED,
            "engine": "weasyprint",
            "version": getattr(weasyprint, "__version__", "unknown"),
            "cost": IMAGE_COST_NOTE}


_LIB_RX = re.compile(r"(lib[\w.+-]+\.so[\w.]*)")


def _missing_library(message: str) -> str:
    m = _LIB_RX.search(message or "")
    if m:
        return m.group(1)
    low = (message or "").lower()
    for name in ("pango", "cairo", "gobject", "gdk"):
        if name in low:
            return name
    return ""


def render_pdf(html: str) -> bytes:
    """Render print-ready HTML to PDF, or refuse with the dependency named."""
    status = engine_status()
    if not status["available"]:
        raise PdfEngineUnavailable(
            "No server-side PDF engine is installed here. Ponder renders PDF "
            f"through WeasyPrint, which needs the system libraries "
            f"{', '.join(SYSTEM_PACKAGES)} "
            f"(missing: {status.get('missing_system_library') or 'unknown'}). "
            f"{IMAGE_COST_NOTE} Until the image carries them, use the "
            "print-ready HTML and your browser's Print to PDF.")
    from weasyprint import HTML

    return HTML(string=html).write_pdf()


# ── the printed checksum ──────────────────────────────────────────────────────

_SHA256 = re.compile(r"[0-9a-fA-F]{64}")


def _record_label(record) -> str:
    """"KER 1685 v1", "KE 77" or "AOP 42": the item and, where it has one, its version."""
    ker = getattr(record, "ker_structure", None)
    if ker is not None:
        label = f"KER {ker.aop_wiki_id or record.ker_id}"
    elif getattr(record, "ke_id", None):
        label = f"KE {record.ke_id}"
    else:
        label = f"AOP {getattr(record, 'aop_id', '')}"
    version = getattr(record, "version", None)
    return f"{label} v{version}" if version else label


def print_footer_css(record) -> str:
    """A running footer carrying the source checksum, on every printed page.

    CSS generated content rather than an element, so it repeats on each page
    without the renderer having to paginate a table.
    """
    from backend.synthesis.export_bundle import provenance_facts

    facts = provenance_facts(record)
    checksum = facts["checksum"]
    # The full checksum stays in the Provenance section; the footer carries 12.
    short = f" · sha256 {checksum[:12]}" if _SHA256.fullmatch(checksum) else ""
    footer = f"Ponder draft, not an AOP-Wiki record · {_record_label(record)}{short}"
    safe = footer.replace("\\", "\\\\").replace('"', '\\"')
    box = "font-size:7.5pt;color:#555;vertical-align:top;padding-top:3mm;"
    return (
        "@media print{@page{"
        '@bottom-left{content:"' + safe + '";' + box + "text-align:left;width:75%;}"
        '@bottom-right{content:"page " counter(page) " of " counter(pages);'
        + box + "text-align:right;white-space:nowrap;}}"
        ".ponder-print-footer{display:none}"
        "}"
        "@media screen{.ponder-print-footer{font-size:.75rem;color:#555;"
        "margin-top:1rem}}"
    )


def print_footer_html(record) -> str:
    """The same line as an element, for renderers with no page-margin boxes.

    A browser's Print to PDF honours ``@bottom-left`` only in some engines, so
    the line is also written into the document once. The print stylesheet hides
    the element where the margin box works, and shows it where it does not.
    """
    from html import escape

    from backend.synthesis.export_bundle import provenance_facts

    facts = provenance_facts(record)
    return ('<p class="ponder-print-footer">Source: '
            f'{escape(facts["source"])} · release {escape(facts["release"])} · '
            f'sha256 {escape(facts["checksum"])}</p>')


__all__ = [
    "ENGINE_IS_EXPECTED", "IMAGE_COST_NOTE", "PdfEngineUnavailable",
    "SYSTEM_PACKAGES",
    "engine_status", "print_footer_css", "print_footer_html", "render_pdf",
]
