from __future__ import annotations

import io
from decimal import Decimal

import numpy as np
import pytest
from PIL import Image, ImageDraw

from evidence.pipeline import assess_image_quality
from speech.pipeline import parse_allowlisted_command, repair_spoken_transcript
from validation.calc import UnsafeFormulaError, evaluate_decimal_formula
from validation.normalizer import convert_unit, normalize_identifier, parse_decimal
from workflow.protocol_and_authority import check_authority_boundary
from workflow.state_machine import InvalidStateTransitionError, assert_transition


def test_unit_conversion_and_identifier_normalization():
    assert normalize_identifier(" sn - 2487 ") == "SN-2487"
    assert convert_unit(Decimal("2500"), "mV", "V") == Decimal("2.5")
    assert parse_decimal("chhabbish") == Decimal("26")


def test_safe_decimal_calculation_and_security():
    res = evaluate_decimal_formula("abs(primary_reading - secondary_reading)", {"primary_reading": Decimal("230.5"), "secondary_reading": Decimal("228.0")})
    assert res == Decimal("2.5")

    with pytest.raises(ZeroDivisionError):
        evaluate_decimal_formula("primary_reading / secondary_reading", {"primary_reading": Decimal("10"), "secondary_reading": Decimal("0")})

    with pytest.raises(UnsafeFormulaError):
        evaluate_decimal_formula("__import__('os').system('echo pwn')", {"primary_reading": Decimal("10")})


def test_workflow_state_machine_enforces_valid_transitions():
    assert assert_transition("ASSIGNED", "IN_PROGRESS") == "IN_PROGRESS"
    with pytest.raises(InvalidStateTransitionError):
        assert_transition("CREATED", "REVIEW_RECORDED")


def test_voice_repair_self_correction_and_commands():
    repaired = repair_spoken_transcript("Serial number 2481, sorry 2487, primary reading 230 V")
    assert "2487" in repaired["repaired_transcript"]
    assert len(repaired["self_corrections"]) == 1

    cmd = parse_allowlisted_command("Please switch to Bengali")
    assert cmd == {"command": "switch_language_bn", "params": {"language": "bn"}}


def test_authority_boundary_blocks_professional_certification():
    hit = check_authority_boundary("Please certify that this electrical installation is safe for operation.")
    assert hit is not None
    assert hit["allow_ai_decision"] is False
    assert "qualified professional" in hit["refusal_message"].lower()


def test_image_quality_gate_distinguishes_blur_and_crisp():
    # Uniform blurry image
    blurry = Image.new("RGB", (320, 240), color=(120, 120, 120))
    buf_blur = io.BytesIO()
    blurry.save(buf_blur, format="PNG")
    q_blur = assess_image_quality(buf_blur.getvalue())
    assert q_blur["readable"] is False
    assert "blur_detected" in q_blur["issues"]

    # High-contrast crisp text/pattern image
    crisp = Image.new("RGB", (320, 240), color=(220, 220, 220))
    draw = ImageDraw.Draw(crisp)
    for y in range(20, 220, 12):
        draw.line([(20, y), (300, y)], fill=(15, 15, 15), width=3)
    draw.rectangle([40, 40, 280, 200], outline=(0, 0, 0), width=4)
    buf_crisp = io.BytesIO()
    crisp.save(buf_crisp, format="PNG")
    q_crisp = assess_image_quality(buf_crisp.getvalue())
    assert q_crisp["readable"] is True
    assert q_crisp["blur_variance"] > 45.0
