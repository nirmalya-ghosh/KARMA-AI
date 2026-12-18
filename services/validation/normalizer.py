from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

# Multilingual number word maps for EN, HI, BN, OR (core numerals + common field values)
_NUMBER_WORDS: dict[str, int] = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    # Hindi romanized
    "shunya": 0, "ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5, "panch": 5,
    "chhe": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10,
    "bees": 20, "pachis": 25, "chhabis": 26,
    # Bengali romanized
    "dui": 2, "tin": 3, "chhoy": 6, "sat": 7, "aat": 8, "noy": 9, "dosh": 10,
    "panchish": 25, "chhabbish": 26,
    # Odia romanized
    "eka": 1, "tini": 3, "chari": 4, "pancha": 5, "chha": 6, "sata": 7, "atha": 8, "naa": 9, "dasa": 10,
}

_UNIT_ALIASES: dict[str, str] = {
    "volt": "V", "volts": "V", "v": "V",
    "millivolt": "mV", "millivolts": "mV", "mv": "mV",
    "millimetre": "mm", "millimetres": "mm", "millimeter": "mm", "millimeters": "mm", "mm": "mm",
    "centimetre": "cm", "centimetres": "cm", "centimeter": "cm", "centimeters": "cm", "cm": "cm",
    "metre": "m", "metres": "m", "meter": "m", "meters": "m", "m": "m",
    "amp": "A", "amps": "A", "ampere": "A", "amperes": "A", "a": "A",
    "milliamp": "mA", "ma": "mA",
}

_UNIT_TO_BASE: dict[str, tuple[str, Decimal]] = {
    "V": ("V", Decimal("1")),
    "mV": ("V", Decimal("0.001")),
    "m": ("m", Decimal("1")),
    "cm": ("m", Decimal("0.01")),
    "mm": ("m", Decimal("0.001")),
    "A": ("A", Decimal("1")),
    "mA": ("A", Decimal("0.001")),
}


def normalize_unit(raw_unit: str | None) -> str | None:
    if raw_unit is None:
        return None
    cleaned = raw_unit.strip()
    if not cleaned:
        return None
    return _UNIT_ALIASES.get(cleaned.lower(), cleaned)


def convert_unit(value: Decimal, from_unit: str | None, to_unit: str | None) -> Decimal:
    norm_from = normalize_unit(from_unit)
    norm_to = normalize_unit(to_unit)
    if norm_from is None or norm_to is None or norm_from == norm_to:
        return value
    src = _UNIT_TO_BASE.get(norm_from)
    dst = _UNIT_TO_BASE.get(norm_to)
    if not src or not dst or src[0] != dst[0]:
        raise ValueError(f"Incompatible units: {from_unit} -> {to_unit}")
    base_val = value * src[1]
    return base_val / dst[1]


def normalize_identifier(raw: str) -> str:
    """Whitespace & uppercase normalization WITHOUT fuzzy mutation."""
    return re.sub(r"\s+", "", raw.strip().upper())


def parse_decimal(raw: str | int | float | Decimal) -> Decimal:
    if isinstance(raw, Decimal):
        return raw
    if isinstance(raw, (int, float)):
        return Decimal(str(raw))
    cleaned = str(raw).strip().replace(",", "")
    if cleaned.lower() in _NUMBER_WORDS:
        return Decimal(_NUMBER_WORDS[cleaned.lower()])
    try:
        return Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(f"Cannot parse decimal from '{raw}'") from exc


def normalize_field_value(raw_value: str | None, field_def: dict) -> str | None:
    if raw_value is None:
        return None
    text = str(raw_value).strip()
    if not text:
        return None
    dtype = field_def.get("type", "string")
    if field_def.get("exact_match_required"):
        return normalize_identifier(text)
    if dtype in ("number", "decimal"):
        return str(parse_decimal(text))
    if dtype == "enum":
        return text.lower().replace(" ", "_")
    return re.sub(r"\s+", " ", text)
