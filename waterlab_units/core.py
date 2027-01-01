"""Do not infer measurement basis, estimate missing values or assess safety."""
from decimal import Decimal
import re
from typing import Any
import unicodedata

# Exact, bounded grammar. No thousands/grouping separators or OCR corrections.
NUM = r"[+-]?(?:[0-9]+(?:[.,][0-9]+)?|[.,][0-9]+)"
FLAGS = {"<": "lt", ">": "gt", "<=": "le", ">=": "ge",
         "≤": "le", "≥": "ge", "=": "eq"}
MISSING = {"", "-", "—", "n/a", "na", "unknown", "неизвестно", "нет данных"}


def _decimal(token: str) -> str:
    """Retain decimal precision including significant trailing zeroes."""
    return format(Decimal(token.replace(",", ".")), "f")


def parse_value(raw: Any) -> tuple[dict, list[str]]:
    """Parse a single value without inventing inclusive bounds or precision."""
    base = {"kind": "unknown", "value": None, "lower": None, "upper": None,
            "uncertainty": None, "operator": None}
    if raw is None:
        return base, ["value_missing"]
    if isinstance(raw, bool) or not isinstance(raw, (str, int, float)):
        return base, ["value_invalid_type"]
    s = str(raw).strip().replace("−", "-")
    if len(s) > 256:
        return base, ["value_unparsed"]
    if s.casefold() in MISSING:
        return base, ["value_missing"]
    m = re.fullmatch(rf"({NUM})\s*(?:±|\+/-)\s*({NUM})", s)
    if m:
        v, u = map(_decimal, m.groups())
        if Decimal(u) < 0:
            return base, ["uncertainty_negative"]
        return {**base, "kind": "uncertain", "value": v, "uncertainty": u}, []
    m = re.fullmatch(rf"({NUM})\s*[-–—]\s*({NUM})", s)
    if m:
        lo, hi = map(_decimal, m.groups())
        if Decimal(lo) > Decimal(hi):
            return base, ["range_reversed"]
        return {**base, "kind": "range", "lower": lo, "upper": hi}, []
    m = re.fullmatch(rf"(<=|>=|≤|≥|<|>|=)?\s*({NUM})", s)
    if m:
        op = FLAGS.get(m[1], "eq")
        v = _decimal(m[2])
        if op == "eq":
            return {**base, "kind": "exact", "value": v, "operator": op}, []
        endpoint = "upper" if op in ("lt", "le") else "lower"
        return {**base, "kind": "bound", endpoint: v, "operator": op}, []
    return base, ["value_unparsed"]


def _unit_token(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    s = s.replace("³", "3").replace("₂", "2").replace("₃", "3").replace("₄", "4")
    s = s.replace("⁺", "+").replace("⁻", "-")
    s = re.sub(r"\s+", "", s)
    # Map textual spelling, but never silently turn SI mega (M) into milli (m).
    return (s.replace("мг", "mg").replace("дм", "dm")
             .replace("ммоль", "mmol").replace("л", "L")
             .replace("О", "O").replace("ℓ", "L"))


def _mass_unit(token: str) -> tuple[str | None, str | None]:
    m = re.fullmatch(r"mg(N|O2|NH3|NH4\+?|NO2-?|NO3-?)?/(?:L|l|dm3|dm\^3)", token)
    if not m:
        return None, None
    basis = m[1]
    return "mg/L", (basis.rstrip("+-") if basis else None)


# No hardness-scale conversions; explicit scales remain distinct.
HARDNESS = {"°Ж": "°Ж", "°ж": "°Ж", "°dH": "°dH", "°fH": "°fH",
            "°eH": "°eH", "mmol/L": "mmol/L", "mmol/l": "mmol/L",
            "mmol/dm3": "mmol/L", "mmol/dm^3": "mmol/L"}
GENERIC = {"°", "degree", "degrees", "deg", "град", "град.", "градусы"}
SPECIES = r"(NH3|NH4\+?|NO2-?|NO3-?)"
NUTRIENT = re.compile(r"nitrat|nitrit|ammon|nitrogen|азот|нитрат|нитрит|аммиа|аммони|NH[34]|NO[23]", re.I)


def _basis_label(name: str) -> set[str]:
    s = name.replace("₂", "2").replace("₃", "3").replace("₄", "4")
    s = s.replace("⁺", "+").replace("⁻", "-")
    found = set()
    if re.search(r"\bas\s+N\b|\bпо\s+азоту\b|\bв\s+пересч[её]те\s+на\s+азот\b|(?:NH[34]|NO[23])-N\b", s, re.I):
        found.add("N")
    for m in re.finditer(r"\b(?:as|по)\s+" + SPECIES + r"(?=\W|$)", s, re.I):
        found.add(m[1].upper().rstrip("+-"))
    if re.search(r"\bas\s+O2\b", s, re.I):
        found.add("O2")
    return found


def normalize_record(record: dict, *, row: int | None = None) -> dict:
    """Return original row plus machine-readable normalization and warnings.

    Required conventional input keys: indicator, result, unit. Unknown fields
    are retained under original; optional source/method information stays there.
    """
    if not isinstance(record, dict):
        raise TypeError("record must be a mapping")
    name = record.get("indicator")
    rawunit = record.get("unit")
    parsed, warnings = parse_value(record.get("result"))
    if isinstance(record.get("result"), float):
        warnings.append("numeric_float_input_use_string_for_exact_precision")
    if not isinstance(name, str) or not name.strip():
        warnings.append("indicator_missing_or_invalid")
        name = ""
    unit = basis = None
    transformations = []
    if not isinstance(rawunit, str) or not rawunit.strip():
        warnings.append("unit_missing_or_invalid")
    else:
        token = _unit_token(rawunit)
        unit, basis = _mass_unit(token)
        if unit:
            evidence = _basis_label(name)
            if basis:
                evidence.add(basis)
            if len(evidence) > 1:
                warnings.append("basis_conflict")
                basis = None
            elif evidence:
                basis = next(iter(evidence))
            if basis:
                unit = f"mg {basis}/L"
            elif NUTRIENT.search(name) and "basis_conflict" not in warnings:
                warnings.append("nutrient_basis_unspecified")
            if "/" in token and token.split("/", 1)[1] in ("dm3", "dm^3"):
                transformations.append("volume_identity_1L_equals_1dm3")
        elif token in HARDNESS:
            unit = HARDNESS[token]
            if token.startswith("mmol"):
                warnings.append("amount_basis_not_equivalent_hardness")
        elif token.casefold() in GENERIC:
            warnings.append("degree_scale_unspecified")
        elif token in {"pH", "рН", "ЕМФ", "NTU", "FNU"}:
            unit = {"рН": "pH"}.get(token, token)
        else:
            warnings.append("unit_unrecognized")
        if unit and rawunit.strip() != unit:
            transformations.append("unit_notation_normalized")
    return {
        "original": dict(record),
        "normalized": {**parsed, "unit": unit, "basis": basis},
        "provenance": {"row": row, "transformations": transformations},
        "warnings": warnings,
    }
