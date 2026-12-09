"""Named agent profiles: what each stage of the pipeline IS, resolved once per run.

Three roles do genuinely different work, and until now they differed only by model
id read from a setting. Everything else — the reasoning effort, the token budget,
the system instruction, what the call is permitted to do — was either process-wide
(``ANTHROPIC_EFFORT`` is one env var for the whole process) or set ad hoc at each
of nine call sites. That made it impossible to say, from a stored run, what the
extraction calls had been configured to do.

A profile bundles the five things that define a stage:

* ``model`` — resolved through the existing role settings, so a user's model choice
  still wins;
* ``effort`` — per profile, not per process;
* ``max_output_tokens`` — the budget the stage's work actually needs;
* ``system_instruction`` — what this agent is, including what it is NOT;
* ``tools`` — whether the stage may call tools at all.

The profiles are resolved once and pinned in the run fingerprint, so a stored run
says which agent did which work under which settings.

A note on effort. The extractor is the highest-volume stage by a wide margin and
its work is mechanical, which argues for low effort. But its work is also verbatim
quoting and axis classification, which is exactly the kind of care that degrades
first. So ``EXTRACTOR_EFFORT`` defaults to None (model default) and the low setting
is opt-in behind a check: the golden-span suite must pass at baseline rate before
low effort is used for a real run. Shipping low effort on the assumption that
"mechanical" means "easy" would trade grounding integrity for throughput.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field

log = logging.getLogger(__name__)

_EFFORT_LEVELS = ("low", "medium", "high")


@dataclass(frozen=True)
class AgentProfile:
    """One pipeline stage, fully specified."""
    name: str
    role: str                       # the settings role used to resolve the model
    model: str
    effort: str | None              # None = the model's own default
    max_output_tokens: int
    system_instruction: str
    allows_tools: bool = False
    #: Why this profile exists, in one line, for the provenance record.
    purpose: str = ""

    def as_record(self) -> dict:
        """What goes in the run fingerprint. No instruction text — the prompt
        hashes already cover wording, and duplicating it here would make the
        fingerprint change for a comment edit."""
        return {
            "name": self.name,
            "model": self.model,
            "effort": self.effort or "model-default",
            "max_output_tokens": self.max_output_tokens,
            "allows_tools": self.allows_tools,
        }


EXTRACTOR_INSTRUCTION = (
    "You are an EXTRACTOR. You read source text and report what it says, addressed "
    "to the sentence it says it in. You are explicitly NOT an assessor: you do not "
    "rate, weigh, conclude, or decide what the evidence establishes. Those are "
    "separate stages with their own instructions, and a judgement formed here would "
    "enter the record with no rubric behind it and no way to review it.\n\n"
    "VERBATIM DISCIPLINE. A value you report must appear character for character in "
    "the sentence you point at. The server checks this and discards any field where "
    "it does not. Never round, never convert units, never tidy a number, and never "
    "report a value you cannot point at. Where a paper is silent, the register entry "
    "is empty \u2014 an empty register is a finding about the paper and is used as one."
)

APPRAISER_INSTRUCTION = (
    "You are an APPRAISER. You apply the OECD Developers' Handbook rubric to "
    "evidence that has already been gathered and verified, and you apply it as "
    "written: the descriptors are reproduced verbatim in your prompt and your call "
    "must be defensible against the descriptor you name, not against a paraphrase "
    "of it.\n\n"
    "You reason over the evidence; you do not count it. You do not retrieve, and you "
    "do not add claims: every specific statement in your narrative must be traceable "
    "to a cited statement in the evidence you were given. Where an axis has no "
    "admissible evidence, say so and abstain \u2014 'no evidence was found' and 'the "
    "evidence is weak' are different findings and only one of them is yours to make."
)

REVIEWER_INSTRUCTION = (
    "You are a REVIEWER. You return FINDINGS about work that has already been done, "
    "and nothing else.\n\n"
    "You may not add a claim, add a citation, change a rating, rewrite a narrative, "
    "or delete evidence. A reviewer that can delete evidence is a second extractor "
    "with no grounding contract; a reviewer that can rewrite a narrative is a second "
    "assessor with no rubric. Both would enter the record without provenance, which "
    "is the thing review exists to prevent.\n\n"
    "Your output is a list of findings, each naming what you examined, what you "
    "found, and the specific text or statement it concerns. 'No finding' is a "
    "complete and acceptable answer, and is preferable to a manufactured one."
)


def _effort_for(profile_name: str) -> str | None:
    """Per-profile reasoning effort.

    ``<PROFILE>_EFFORT`` wins, then the process-wide ``ANTHROPIC_EFFORT``, then the
    model default. The per-profile variable exists because one process-wide setting
    cannot express "be careful quoting and quick summarising", which is precisely
    the shape of this pipeline.
    """
    for key in (f"{profile_name.upper()}_EFFORT", "ANTHROPIC_EFFORT"):
        raw = (os.environ.get(key) or "").strip().lower()
        if not raw:
            continue
        if raw in _EFFORT_LEVELS:
            return raw
        log.warning("Ignoring %s=%r \u2014 expected one of %s.",
                    key, raw, ", ".join(_EFFORT_LEVELS))
    return None


def _model_for(role: str) -> str:
    try:
        from backend.api.settings_mgr import get_model
        return get_model(role)
    except Exception as exc:   # noqa: BLE001 \u2014 a missing setting must not stop a run
        log.warning("model id unavailable for role %s: %s", role, exc)
        return ""


def extractor() -> AgentProfile:
    """Reads papers and gathers evidence. The highest-volume stage."""
    return AgentProfile(
        name="extractor", role="extraction", model=_model_for("extraction"),
        effort=_effort_for("extractor"),
        # A whole paper's dossier has to fit in one reply; a truncation here costs
        # the registers that did not fit, and this call produces 94% of all
        # accepted statements.
        max_output_tokens=32768,
        system_instruction=EXTRACTOR_INSTRUCTION,
        allows_tools=True,
        purpose="Reads source text and reports what it says, addressed to the sentence.",
    )


def appraiser() -> AgentProfile:
    """Applies the Handbook rubric to verified evidence."""
    return AgentProfile(
        name="appraiser", role="verdict", model=_model_for("verdict"),
        effort=_effort_for("appraiser"),
        max_output_tokens=16384,
        system_instruction=APPRAISER_INSTRUCTION,
        allows_tools=False,
        purpose="Applies the Handbook descriptors to evidence already gathered.",
    )


def reviewer() -> AgentProfile:
    """Returns findings about completed work. Adds nothing."""
    return AgentProfile(
        name="reviewer", role="verdict", model=_model_for("verdict"),
        effort=_effort_for("reviewer"),
        max_output_tokens=16384,
        system_instruction=REVIEWER_INSTRUCTION,
        allows_tools=False,
        purpose="Returns findings only; may not add, rate, rewrite or delete.",
    )


_BUILDERS = {"extractor": extractor, "appraiser": appraiser, "reviewer": reviewer}


def resolve_all() -> dict[str, AgentProfile]:
    """Every profile, resolved against the settings in force right now."""
    return {name: build() for name, build in _BUILDERS.items()}


def get(name: str) -> AgentProfile:
    build = _BUILDERS.get(name)
    if build is None:
        raise KeyError(f"unknown agent profile {name!r}; "
                       f"expected one of {', '.join(sorted(_BUILDERS))}")
    return build()
