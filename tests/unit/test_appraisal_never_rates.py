"""OD-57: no appraisal ever reaches a rating prompt.

The owner answered OD-57 twice over. The first half is that Ponder adopted no
study-quality instrument, removed the constant ``tier="3"`` from the export and
says in the open that no appraisal was performed. The second half is a
structural rule: **no appraisal may ever reach a rating prompt.** A rating that
reads an appraisal is a rating of a rating, and the two can then no longer be
reported as independent readings of the same evidence.

A prose rule is forgotten by the next lane, so it is held mechanically here,
the way ``test_catalogue_import_graph.py`` holds NM-08: the rule is read off
the import graph and off the builders that actually produce a rating prompt,
not off a promise in a docstring.

The appraisal builder lives in the same module as the rating builders, so the
unit guarded is the FUNCTION, not the file.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"
PROMPTS = BACKEND / "assessment" / "prompts.py"
REGISTRY = BACKEND / "assessment" / "prompt_registry.py"
ENGINE = BACKEND / "assessment" / "verdict_engine.py"

#: What an appraisal is called wherever it is produced, stored or quoted.
APPRAISAL_NAMES: tuple[str, ...] = (
    "evidence_appraisal",
    "EvidenceAppraisal",
    "build_evidence_appraisal_prompt",
    "_appraise_axis",
    "study_design_tier",
    "appraisal",
)

#: The builders whose output a model is asked to RATE from. Each produces a
#: level on one of the rated axes, or the overall rollup.
RATING_PROMPT_BUILDERS: tuple[str, ...] = (
    "build_biological_plausibility_prompt",
    "build_empirical_support_prompt",
    "build_quantitative_understanding_prompt",
    "build_overall_woe_prompt",
    "build_qu_subtopic_prompt",
)

#: The appraisal's own builder. Named so the guard can prove it exists and is
#: deliberately excluded, instead of excluding it by accident.
APPRAISAL_BUILDER = "build_evidence_appraisal_prompt"


def _functions(path: Path) -> dict[str, ast.FunctionDef]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {n.name: n for n in tree.body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def _executable_source(node: ast.FunctionDef) -> str:
    """The function's code with its docstring and comments removed.

    A docstring cannot carry a value into a prompt, and this module's own
    builders discuss the appraisal in prose to explain why the two prompts are
    independent. What matters is the code: a string the builder interpolates,
    an attribute it reads, an argument it passes. ``ast.unparse`` of the body
    without its docstring is exactly that and nothing else.
    """
    body = list(node.body)
    if (body and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)):
        body = body[1:]
    return "\n".join(ast.unparse(stmt) for stmt in body)


def test_the_builders_this_guard_names_all_exist():
    """A guard that matches nothing passes vacuously, which is worse than none."""
    present = _functions(PROMPTS)
    missing = [n for n in RATING_PROMPT_BUILDERS + (APPRAISAL_BUILDER,)
               if n not in present]
    assert missing == [], (
        f"these builders are named by the OD-57 guard but no longer exist: "
        f"{missing}. Update RATING_PROMPT_BUILDERS rather than deleting the guard.")


def test_no_rating_prompt_builder_mentions_an_appraisal():
    """Clause 1: an appraisal does not appear in the text a rating is made from."""
    present = _functions(PROMPTS)
    offenders: list[str] = []
    for name in RATING_PROMPT_BUILDERS:
        code = _executable_source(present[name])
        for line in code.splitlines():
            for word in APPRAISAL_NAMES:
                if word in line:
                    offenders.append(f"{name}: {line.strip()[:90]}")
    assert offenders == [], (
        "a rating prompt builder mentions an appraisal (OD-57): "
        + "; ".join(offenders[:5]))


def test_the_appraisal_builder_is_registered_apart_from_the_rated_axes():
    """Clause 2: the registry keeps the appraisal its own prompt, not a rating one."""
    text = REGISTRY.read_text(encoding="utf-8")
    assert 'prompt_id="evidence_appraisal"' in text, (
        "the appraisal is no longer a registered prompt of its own; if it was "
        "folded into a rating prompt, OD-57 is broken")
    for axis in ("biological_plausibility", "empirical_support",
                 "quantitative_understanding", "overall_ker_woe"):
        block = re.search(rf'prompt_id="{axis}".*?\)', text, re.S)
        assert block, f"no registry entry for the {axis} prompt"
        assert "appraisal" not in block.group(0), (
            f"the {axis} rating prompt is registered with an appraisal (OD-57)")


def test_no_rating_call_is_handed_an_appraisal():
    """Clause 3: the appraisal is produced downstream of the rating, never into it."""
    assert ENGINE.exists(), "backend/assessment/verdict_engine.py is missing"
    text = ENGINE.read_text(encoding="utf-8")
    bad = re.findall(r"(?:rate|_rate|rating)[a-z_]*\([^)]*appraisal[^)]*\)", text)
    assert bad == [], (
        "a rating call is being handed an appraisal (OD-57): " + "; ".join(bad[:3]))


def test_the_export_carries_no_constant_quality_tier():
    """The first half of OD-57, held where it was broken: the XML export."""
    builder = BACKEND / "synthesis" / "xml_builder.py"
    text = builder.read_text(encoding="utf-8")
    offenders = [line.strip() for line in text.splitlines()
                 if 'set("tier"' in line and not line.lstrip().startswith("#")]
    assert offenders == [], (
        "the export carries a study-quality tier again (OD-57): " + "; ".join(offenders))
    assert "no_appraisal_statement" in text, (
        "the export no longer declares that no appraisal was performed (OD-57)")
