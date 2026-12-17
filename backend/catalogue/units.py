"""
Units of measurement for the methods catalogue: one curated list, UCUM codes with UO terms.

A unit is stored as its UCUM code (Unified Code for Units of Measure), the code system that FHIR, LOINC
and most laboratory systems already use. Beside it the list carries the Units of
Measurement Ontology term (UO, an OBO Foundry ontology) so that values from different
papers compare and group. The UO id is not stored on the method row: it is read from
this list, so a corrected mapping reaches every row at once.

UO ids were checked against the OBO release ``uo.obo`` (data-version 2026-10-12,
http://purl.obolibrary.org/obo/uo.obo) by looking up each id and comparing its name
with the unit. A unit with no UO term of its own has ``uo=""``; no identifier is
guessed. Those units are ng/L, pg/L, ug/kg, ug/(kg.d), IU/mL, IU/L, pmol/min,
nmol/min, pmol/(min.mg), nmol/(min.mg), the arbitrary unit and the fold change.

A unit that is not in the list is kept as flagged free text (``<field>_free = true``),
the way an unresolved ontology term is kept elsewhere (``endpoint_is_free_text``).
The list never converts a value from one unit to another.
"""

from __future__ import annotations

import re
from typing import NamedTuple


class Unit(NamedTuple):
    ucum: str
    label: str
    uo: str
    group: str
    aliases: tuple[str, ...] = ()


#: Dimension groups, in the order the picker shows them.
GROUPS: dict[str, str] = {
    "molar_concentration": "Concentration, molar",
    "mass_concentration": "Concentration, mass per volume",
    "amount": "Amount of substance",
    "mass": "Mass",
    "volume": "Volume",
    "time": "Time",
    "temperature": "Temperature",
    "percent_ratio": "Percent, ratio, fold",
    "dose": "Dose",
    "count": "Counts and cell numbers",
    "activity": "Activity and rate",
    "signal": "Instrument signal",
    "length": "Length",
    "area": "Area",
    "electrical": "Electrical",
}

_U = Unit
UNITS: tuple[Unit, ...] = (
    _U("mol/L", "mol/L (M)", "UO:0000062", "molar_concentration", ("M", "molar")),
    _U("mmol/L", "mmol/L (mM)", "UO:0000063", "molar_concentration", ("mM", "millimolar")),
    _U("umol/L", "µmol/L (µM)", "UO:0000064", "molar_concentration", ("uM", "micromolar")),
    _U("nmol/L", "nmol/L (nM)", "UO:0000065", "molar_concentration", ("nM", "nanomolar")),
    _U("pmol/L", "pmol/L (pM)", "UO:0000066", "molar_concentration", ("pM", "picomolar")),
    _U("fmol/L", "fmol/L (fM)", "UO:0000073", "molar_concentration", ("fM", "femtomolar")),

    _U("g/L", "g/L", "UO:0000175", "mass_concentration"),
    _U("g/dL", "g/dL", "UO:0000208", "mass_concentration"),
    _U("g/mL", "g/mL", "UO:0000173", "mass_concentration"),
    _U("mg/mL", "mg/mL", "UO:0000176", "mass_concentration"),
    _U("mg/L", "mg/L", "UO:0000273", "mass_concentration"),
    _U("mg/dL", "mg/dL", "UO:0010067", "mass_concentration"),
    _U("ug/mL", "µg/mL", "UO:0000274", "mass_concentration"),
    _U("ug/L", "µg/L", "UO:0000301", "mass_concentration"),
    _U("ug/dL", "µg/dL", "UO:0010068", "mass_concentration"),
    _U("ug/uL", "µg/µL", "UO:0010072", "mass_concentration"),
    _U("ng/mL", "ng/mL", "UO:0000275", "mass_concentration"),
    _U("ng/uL", "ng/µL", "UO:0010050", "mass_concentration"),
    _U("ng/L", "ng/L", "", "mass_concentration"),
    _U("pg/mL", "pg/mL", "UO:0010070", "mass_concentration"),
    _U("pg/L", "pg/L", "", "mass_concentration"),

    _U("mol", "mol", "UO:0000013", "amount"),
    _U("mmol", "mmol", "UO:0000040", "amount"),
    _U("umol", "µmol", "UO:0000039", "amount"),
    _U("nmol", "nmol", "UO:0000041", "amount"),
    _U("pmol", "pmol", "UO:0000042", "amount"),
    _U("fmol", "fmol", "UO:0000043", "amount"),
    _U("amol", "amol", "UO:0000044", "amount"),

    _U("kg", "kg", "UO:0000009", "mass"),
    _U("g", "g", "UO:0000021", "mass"),
    _U("mg", "mg", "UO:0000022", "mass"),
    _U("ug", "µg", "UO:0000023", "mass"),
    _U("ng", "ng", "UO:0000024", "mass"),
    _U("pg", "pg", "UO:0000025", "mass"),
    _U("fg", "fg", "UO:0000026", "mass"),

    _U("L", "L", "UO:0000099", "volume", ("litre", "liter")),
    _U("dL", "dL", "UO:0000209", "volume"),
    _U("mL", "mL", "UO:0000098", "volume"),
    _U("uL", "µL", "UO:0000101", "volume"),
    _U("nL", "nL", "UO:0000102", "volume"),
    _U("pL", "pL", "UO:0000103", "volume"),
    _U("fL", "fL", "UO:0000104", "volume"),

    _U("ps", "ps", "UO:0000030", "time"),
    _U("ns", "ns", "UO:0000150", "time"),
    _U("us", "µs", "UO:0000029", "time"),
    _U("ms", "ms", "UO:0000028", "time", ("millisecond", "milliseconds")),
    _U("s", "s", "UO:0000010", "time", ("sec", "secs", "second", "seconds")),
    _U("min", "min", "UO:0000031", "time", ("mins", "minute", "minutes")),
    _U("h", "h", "UO:0000032", "time", ("hr", "hrs", "hour", "hours")),
    _U("d", "d", "UO:0000033", "time", ("day", "days")),
    _U("wk", "wk", "UO:0000034", "time", ("week", "weeks")),
    _U("mo", "mo", "UO:0000035", "time", ("month", "months")),
    _U("a", "a", "UO:0000036", "time", ("y", "yr", "yrs", "year", "years")),

    _U("Cel", "°C", "UO:0000027", "temperature", ("°C", "degC", "deg C", "celsius")),
    _U("K", "K", "UO:0000012", "temperature", ("kelvin",)),
    _U("[degF]", "°F", "UO:0000195", "temperature", ("°F", "degF", "fahrenheit")),

    _U("%", "%", "UO:0000187", "percent_ratio", ("percent", "per cent", "pct")),
    _U("%{w/w}", "% (w/w)", "UO:0000163", "percent_ratio", ("% w/w", "%w/w", "% (w/w)")),
    _U("%{w/v}", "% (w/v)", "UO:0000164", "percent_ratio", ("% w/v", "%w/v", "% (w/v)")),
    _U("%{v/v}", "% (v/v)", "UO:0000165", "percent_ratio", ("% v/v", "%v/v", "% (v/v)")),
    _U("[ppm]", "ppm", "UO:0000169", "percent_ratio"),
    _U("[ppb]", "ppb", "UO:0000170", "percent_ratio"),
    _U("1", "ratio (no unit)", "UO:0010006", "percent_ratio", ("ratio", "dimensionless")),
    _U("{fold}", "fold", "", "percent_ratio", ("x", "-fold", "fold change", "fold-change")),

    _U("mg/kg", "mg/kg body weight", "UO:0000308", "dose", ("mg/kg bw", "mg/kg body weight")),
    _U("mg/(kg.d)", "mg/kg body weight/day", "UO:0000311", "dose",
       ("mg/kg/d", "mg/kg/day", "mg/kg bw/d", "mg/kg bw/day", "mg/kg-day", "mg/kg bw per day",
        "mg/kg body weight/day")),
    _U("ug/kg", "µg/kg body weight", "", "dose", ("ug/kg bw", "ug/kg body weight")),
    _U("ug/(kg.d)", "µg/kg body weight/day", "", "dose",
       ("ug/kg/d", "ug/kg/day", "ug/kg bw/d", "ug/kg bw/day")),
    _U("mg/m2", "mg/m²", "UO:0000309", "dose"),
    _U("ug/cm2", "µg/cm²", "UO:0010071", "dose"),
    _U("mL/kg", "mL/kg body weight", "UO:0000198", "dose", ("ml/kg bw",)),

    _U("{cells}", "cells", "UO:0010073", "count", ("cell", "cells", "cell number")),
    _U("{cells}/mL", "cells/mL", "UO:0000201", "count", ("cells/mL", "cells per mL")),
    _U("{cells}/uL", "cells/µL", "UO:0000316", "count", ("cells/uL", "cells per uL")),
    _U("{cells}/{well}", "cells/well", "UO:0000317", "count", ("cells/well", "cells per well")),
    _U("[CFU]/mL", "CFU/mL", "UO:0000213", "count", ("cfu/ml",)),
    _U("[PFU]/mL", "PFU/mL", "UO:0000215", "count", ("pfu/ml",)),
    _U("{count}", "count", "UO:0000189", "count", ("counts",)),

    _U("U/mL", "U/mL (enzyme units per mL)", "UO:0000178", "activity"),
    _U("mU/mL", "mU/mL", "UO:0000279", "activity"),
    _U("U/L", "U/L", "UO:0000179", "activity"),
    _U("[IU]/mL", "IU/mL", "", "activity", ("iu/ml",)),
    _U("[IU]/L", "IU/L", "", "activity", ("iu/l",)),
    _U("pmol/min", "pmol/min", "", "activity"),
    _U("nmol/min", "nmol/min", "", "activity"),
    _U("pmol/(min.mg)", "pmol/min/mg protein", "", "activity",
       ("pmol/min/mg", "pmol/min/mg protein")),
    _U("nmol/(min.mg)", "nmol/min/mg protein", "", "activity",
       ("nmol/min/mg", "nmol/min/mg protein")),

    _U("{RLU}", "RLU (relative light units)", "UO:0000313", "signal", ("rlu",)),
    _U("{RFU}", "RFU (relative fluorescence units)", "UO:0000314", "signal", ("rfu",)),
    _U("{OD}", "absorbance (OD)", "UO:0000269", "signal", ("od", "au", "absorbance")),
    _U("{cpm}", "counts per minute", "UO:0000148", "signal", ("cpm",)),
    _U("{dpm}", "disintegrations per minute", "UO:0000147", "signal", ("dpm",)),
    _U("[arb'U]", "arbitrary units", "", "signal", ("a.u.", "arbitrary units", "arbitrary unit")),

    _U("nm", "nm", "UO:0000018", "length"),
    _U("um", "µm", "UO:0000017", "length"),
    _U("mm", "mm", "UO:0000016", "length"),
    _U("cm", "cm", "UO:0000015", "length"),
    _U("m", "m", "UO:0000008", "length"),

    _U("um2", "µm²", "UO:0010001", "area"),
    _U("mm2", "mm²", "UO:0000082", "area"),
    _U("cm2", "cm²", "UO:0000081", "area"),

    _U("mV", "mV", "UO:0000247", "electrical"),
    _U("Hz", "Hz", "UO:0000106", "electrical", ("hertz",)),
)

BY_CODE: dict[str, Unit] = {u.ucum: u for u in UNITS}

#: What a limit of detection, a limit or range of quantification may be measured in.
LIMIT_GROUPS: tuple[str, ...] = (
    "molar_concentration", "mass_concentration", "amount", "mass", "percent_ratio",
    "count", "activity")

#: Unit columns of a method and the groups each accepts (``None`` is any).
UNIT_FIELDS: dict[str, tuple[str, ...] | None] = {
    "lod_unit": LIMIT_GROUPS,
    "loq_unit": LIMIT_GROUPS,
    "uloq_unit": LIMIT_GROUPS,
    "dynamic_range_unit": LIMIT_GROUPS,
    "readout_unit": None,
}

#: The words the interface uses for each unit column in messages.
FIELD_LABELS: dict[str, str] = {
    "lod_unit": "limit of detection", "loq_unit": "limit of quantification",
    "uloq_unit": "upper limit of quantification", "dynamic_range_unit": "dynamic range",
    "readout_unit": "readout",
}

READOUT_SCALES: tuple[str, ...] = (
    "ratio", "interval", "ordinal", "count", "binary", "nominal", "censored")
READOUT_BASES: tuple[str, ...] = ("absolute", "relative_to_control", "other")


def flag_of(field: str) -> str:
    """The column that says a unit column holds flagged free text."""
    return f"{field}_free"


def uo_of(field: str) -> str:
    """The derived key a row carries for a unit column's ontology term."""
    return f"{field}_uo"


def _fold(text: str) -> str:
    return re.sub(r"[\[\]{}()\s]", "", text.lower())


def normalise(text: str) -> str:
    """A written unit with micro signs as ``u`` and spaces tidied; case is kept."""
    out = (text or "").strip().replace("µ", "u").replace("μ", "u").replace("²", "2")
    return re.sub(r"\s+", " ", re.sub(r"\s*/\s*", "/", out))


def _build_index() -> tuple[dict[str, str], dict[str, set[str]]]:
    exact: dict[str, str] = {}
    folded: dict[str, set[str]] = {}
    for u in UNITS:
        for spelling in (u.ucum, normalise(u.label), *u.aliases):
            exact.setdefault(normalise(spelling), u.ucum)
        for spelling in (u.ucum, normalise(u.label), *u.aliases):
            folded.setdefault(_fold(normalise(spelling)), set()).add(u.ucum)
    return exact, folded


_EXACT, _FOLDED = _build_index()


def resolve(text: str) -> Unit | None:
    """The listed unit a written spelling means, or ``None``.

    An exact spelling wins. Otherwise the spelling is matched ignoring case and
    brackets, and only when that points to one unit: ``nM`` and ``nm`` differ only
    in case, so an unlisted case of either is left unresolved rather than guessed.
    """
    written = normalise(text)
    if not written:
        return None
    if written in _EXACT:
        return BY_CODE[_EXACT[written]]
    hits = _FOLDED.get(_fold(written), set())
    return BY_CODE[next(iter(hits))] if len(hits) == 1 else None


def map_written(text: str) -> tuple[str, bool]:
    """``(value, free)`` for a unit as a paper wrote it: a UCUM code, or flagged free text."""
    written = (text or "").strip()
    if not written:
        return "", False
    unit = resolve(written)
    return (unit.ucum, False) if unit else (written, True)


def check(field: str, value: str, free: bool) -> tuple[str, bool]:
    """Validate a unit a person chose; returns ``(value, free)`` to store.

    A listed unit must be given by its UCUM code and belong to a group the field
    accepts. Anything else must say it is free text, and free text that the list
    already knows is refused so that the list is used.
    """
    what = FIELD_LABELS[field]
    value = (value or "").strip()
    if not value:
        return "", False
    if len(value) > 60:
        raise ValueError(f"the {what} unit is too long")
    if free:
        known = resolve(value)
        if known:
            raise ValueError(f"'{value}' is in the unit list as {known.ucum}; pick it from the list")
        return value, True
    unit = BY_CODE.get(value)
    if unit is None:
        known = resolve(value)
        hint = f"; did you mean {known.ucum}?" if known else ""
        raise ValueError(f"'{value}' is not a unit in the list{hint} "
                         "Pick one, or choose 'Other unit' to type it as free text.")
    allowed = UNIT_FIELDS[field]
    if allowed is not None and unit.group not in allowed:
        raise ValueError(
            f"'{unit.ucum}' is a {GROUPS[unit.group].lower()} unit; the {what} takes "
            + ", ".join(GROUPS[g].lower() for g in allowed))
    return unit.ucum, False


def uo_for(value: str, free: bool) -> str:
    """The UO id of a stored unit; empty for free text, an unknown code or a unit without a term."""
    if free or not value:
        return ""
    unit = BY_CODE.get(value)
    return unit.uo if unit else ""


def as_payload() -> dict:
    """The list as the interface reads it (``GET /catalogue/units``)."""
    return {
        "groups": [{"id": g, "label": label} for g, label in GROUPS.items()],
        "units": [{"ucum": u.ucum, "label": u.label, "uo": u.uo, "group": u.group}
                  for u in UNITS],
        "fields": {f: (list(g) if g is not None else None) for f, g in UNIT_FIELDS.items()},
        "readout_scales": list(READOUT_SCALES),
        "readout_bases": list(READOUT_BASES),
    }
