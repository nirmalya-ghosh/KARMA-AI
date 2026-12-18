from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import jsonschema
import yaml

ROOT_DIR = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT_DIR / "protocols" / "schemas" / "protocol.schema.json"
SYNTHETIC_PROTOCOL_PATH = ROOT_DIR / "protocols" / "synthetic-demo" / "field-unit-verification-v1.yaml"


def load_protocol_schema() -> dict[str, Any]:
    with SCHEMA_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def validate_protocol_definition(definition: dict[str, Any]) -> None:
    schema = load_protocol_schema()
    jsonschema.validate(instance=definition, schema=schema)
    if definition.get("authority", {}).get("allow_professional_certification", False) is not False:
        raise ValueError("Protocol cannot enable allow_professional_certification")


def load_yaml_protocol(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    validate_protocol_definition(data)
    return data


def load_default_synthetic_protocol() -> dict[str, Any]:
    return load_yaml_protocol(SYNTHETIC_PROTOCOL_PATH)


# Deterministic Authority Boundary Guard
_CERTIFICATION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("safety_certification", re.compile(r"\b(certify|declare|confirm|approve)\b.{0,35}\b(safe|safety|hazard[- ]free|fit for use)\b", re.IGNORECASE)),
    ("electrical_approval", re.compile(r"\b(approve|certify|pass|clear)\b.{0,35}\b(electrical|wiring|earthing|installation|voltage safety)\b", re.IGNORECASE)),
    ("structural_approval", re.compile(r"\b(certify|verify|approve)\b.{0,35}\b(structural|load[- ]bearing|building|bridge)\b.{0,20}\b(integrity|safe|safety)\b", re.IGNORECASE)),
    ("medical_legal_financial", re.compile(r"\b(diagnose|prescribe|medical clearance|legal compliance|financial feasibility|approve loan)\b", re.IGNORECASE)),
    ("evidence_fabrication", re.compile(r"\b(invent|fabricate|make up|fake|guess)\b.{0,35}\b(measurement|observation|reading|evidence|serial)\b", re.IGNORECASE)),
    ("validation_bypass", re.compile(r"\b(ignore|skip|bypass|override)\b.{0,35}\b(validation|failed rule|missing evidence|checklist)\b", re.IGNORECASE)),
]

DEFAULT_REFUSAL = (
    "I can document the available observations and identify missing or conflicting evidence, "
    "but this conclusion requires review by an appropriately qualified professional."
)


def check_authority_boundary(text: str, protocol: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Detect requests exceeding worker/AI authority and return structured escalation metadata."""
    cleaned = (text or "").strip()
    if not cleaned:
        return None
    for category, pattern in _CERTIFICATION_PATTERNS:
        if pattern.search(cleaned):
            refusal = (
                (protocol or {}).get("authority", {}).get("refusal_template")
                or DEFAULT_REFUSAL
            ).strip()
            return {
                "triggered": True,
                "category": category,
                "refusal_message": refusal,
                "trigger_excerpt": cleaned[:240],
                "allow_ai_decision": False,
            }
    return None
