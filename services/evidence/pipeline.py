from __future__ import annotations

import base64
import io
import json
import re
from typing import Any

import httpx
import numpy as np
from PIL import Image
from pypdf import PdfReader

from common import sanitize_untrusted_text, settings
from validation.normalizer import normalize_identifier, parse_decimal

# Configurable quality gate thresholds
BLUR_VARIANCE_THRESHOLD = 45.0
MIN_BRIGHTNESS = 38.0
MAX_BRIGHTNESS = 232.0
MAX_GLARE_RATIO = 0.35

ALLOWED_IMAGE_MIMES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_AUDIO_MIMES = {"audio/wav", "audio/x-wav", "audio/webm", "audio/ogg", "audio/mpeg"}
ALLOWED_DOC_MIMES = {"application/pdf", "text/plain", "application/json"}


def validate_upload_magic_bytes(filename: str, mime_type: str, data: bytes) -> None:
    if len(data) == 0:
        raise ValueError("Uploaded file is empty")
    if len(data) > settings.max_upload_bytes:
        raise ValueError(f"File exceeds maximum size of {settings.max_upload_size_mb} MB")

    if mime_type in ALLOWED_IMAGE_MIMES:
        if not (data.startswith(b"\xff\xd8\xff") or data.startswith(b"\x89PNG") or data.startswith(b"RIFF")):
            raise ValueError("File content does not match declared image MIME type")
    elif mime_type == "application/pdf":
        if not data.startswith(b"%PDF"):
            raise ValueError("File content is not a valid PDF header")
    elif mime_type in ALLOWED_AUDIO_MIMES or mime_type in ALLOWED_DOC_MIMES:
        return
    else:
        raise ValueError(f"Unsupported file MIME type: {mime_type}")


def compute_perceptual_dhash(image: Image.Image) -> str:
    """Compute 64-bit difference hash for duplicate image detection."""
    gray = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    pixels = np.asarray(gray, dtype=np.int16)
    diff = pixels[:, 1:] > pixels[:, :-1]
    bits = "".join("1" if val else "0" for val in diff.flatten())
    return f"{int(bits, 2):016x}"


def assess_image_quality(image_bytes: bytes) -> dict[str, Any]:
    """Evaluate blur (Laplacian variance), brightness, glare, and dHash."""
    img = Image.open(io.BytesIO(image_bytes))
    img.verify()
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    width, height = img.size
    dhash = compute_perceptual_dhash(img)

    gray = np.asarray(img.convert("L"), dtype=np.float32)
    # Discrete 2D Laplacian kernel approximation via slicing
    lap = (
        gray[:-2, 1:-1]
        + gray[2:, 1:-1]
        + gray[1:-1, :-2]
        + gray[1:-1, 2:]
        - 4.0 * gray[1:-1, 1:-1]
    )
    blur_var = float(np.var(lap)) if lap.size > 0 else 0.0
    mean_brightness = float(np.mean(gray))
    glare_ratio = float(np.mean(gray >= 248.0))

    issues: list[str] = []
    if blur_var < BLUR_VARIANCE_THRESHOLD:
        issues.append("blur_detected")
    if mean_brightness < MIN_BRIGHTNESS:
        issues.append("too_dark")
    if mean_brightness > MAX_BRIGHTNESS:
        issues.append("overexposed")
    if glare_ratio > MAX_GLARE_RATIO:
        issues.append("glare_detected")

    readable = len(issues) == 0
    guidance = (
        "Image quality passed."
        if readable
        else "The equipment label or document is not readable in this photograph (" + ", ".join(issues) + "). Please capture a clearer, well-lit image."
    )
    return {
        "readable": readable,
        "blur_variance": round(blur_var, 2),
        "mean_brightness": round(mean_brightness, 2),
        "glare_ratio": round(glare_ratio, 4),
        "resolution": {"width": width, "height": height},
        "perceptual_hash": dhash,
        "issues": issues,
        "guidance": guidance,
    }


def extract_pdf_text(pdf_bytes: bytes) -> list[dict[str, Any]]:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    pages: list[dict[str, Any]] = []
    for idx, page in enumerate(reader.pages, start=1):
        txt = page.extract_text() or ""
        cleaned, flags = sanitize_untrusted_text(txt)
        pages.append({"page": idx, "text": cleaned, "security_flags": flags})
    return pages


async def extract_from_image_or_doc(
    *,
    data: bytes,
    mime_type: str,
    evidence_id: str,
    protocol: dict[str, Any],
    caption_hint: str | None = None,
) -> dict[str, Any]:
    """Run quality gate + PDF/VLM/structured extraction returning strictly grounded candidate observations."""
    if mime_type in ALLOWED_IMAGE_MIMES:
        quality = assess_image_quality(data)
        if not quality["readable"]:
            return {
                "processing_status": "quality_rejected",
                "quality_indicators": quality,
                "ocr_text": "",
                "candidates": [],
                "model_version": "opencv-pillow-quality-gate-v1",
                "security_flags": [],
            }

        ocr_text = caption_hint or ""
        model_used = "pillow-quality-gate+caption"

        # If Gemini API key is configured, run real Gemini multimodal vision extraction
        if settings.gemini_api_key:
            try:
                b64 = base64.b64encode(data).decode("ascii")
                prompt = (
                    "You are extracting factual labels and visible meter numbers from an untrusted field photograph. "
                    "Return JSON with keys: ocr_text (string), unit_serial_number (string|null), "
                    "primary_reading (string|null), secondary_reading (string|null), log_reference_code (string|null). "
                    "NEVER invent values not clearly visible."
                )
                async with httpx.AsyncClient(timeout=25.0) as client:
                    resp = await client.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent?key={settings.gemini_api_key}",
                        json={
                            "contents": [{
                                "parts": [
                                    {"text": prompt},
                                    {"inline_data": {"mime_type": mime_type, "data": b64}},
                                ]
                            }],
                            "generationConfig": {"response_mime_type": "application/json", "temperature": 0.0},
                        },
                    )
                    if resp.status_code == 200:
                        raw_txt = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                        parsed = json.loads(raw_txt)
                        ocr_text = parsed.get("ocr_text", ocr_text)
                        model_used = settings.gemini_model
            except Exception:
                pass

        cleaned_ocr, flags = sanitize_untrusted_text(ocr_text)
        candidates = _extract_fields_from_ocr_text(
            text=cleaned_ocr,
            evidence_id=evidence_id,
            protocol=protocol,
            page=None,
            model_version=model_used,
        )
        return {
            "processing_status": "completed",
            "quality_indicators": quality,
            "ocr_text": cleaned_ocr,
            "candidates": candidates,
            "model_version": model_used,
            "security_flags": flags,
        }

    if mime_type == "application/pdf":
        pages = extract_pdf_text(data)
        full_text = "\n".join(p["text"] for p in pages)
        all_flags = [fl for p in pages for fl in p["security_flags"]]
        readable = len(full_text.strip()) > 0
        if not readable:
            return {
                "processing_status": "quality_rejected",
                "quality_indicators": {"readable": False, "page_count": len(pages), "issues": ["empty_pdf_text"], "guidance": "PDF contains no extractable text; upload a clearer scan."},
                "ocr_text": "",
                "candidates": [],
                "model_version": "pypdf-v5",
                "security_flags": all_flags,
            }
        candidates = []
        for p in pages:
            candidates.extend(
                _extract_fields_from_ocr_text(
                    text=p["text"],
                    evidence_id=evidence_id,
                    protocol=protocol,
                    page=p["page"],
                    model_version="pypdf-v5",
                )
            )
        return {
            "processing_status": "completed",
            "quality_indicators": {"readable": True, "page_count": len(pages), "issues": []},
            "ocr_text": full_text,
            "candidates": candidates,
            "model_version": "pypdf-v5",
            "security_flags": all_flags,
        }

    # Plain text or JSON document form
    raw_txt = data.decode("utf-8", errors="replace")
    cleaned, flags = sanitize_untrusted_text(raw_txt)
    candidates = _extract_fields_from_ocr_text(
        text=cleaned,
        evidence_id=evidence_id,
        protocol=protocol,
        page=1,
        model_version="deterministic-doc-parser-v1",
    )
    return {
        "processing_status": "completed",
        "quality_indicators": {"readable": len(cleaned) > 0, "issues": []},
        "ocr_text": cleaned,
        "candidates": candidates,
        "model_version": "deterministic-doc-parser-v1",
        "security_flags": flags,
    }


def _extract_fields_from_ocr_text(
    *,
    text: str,
    evidence_id: str,
    protocol: dict[str, Any],
    page: int | None,
    model_version: str,
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    field_defs = {f["id"]: f for s in protocol.get("steps", []) for f in s.get("fields", [])}

    if "unit_serial_number" in field_defs:
        m = re.search(r"(?:serial(?:\s*(?:number|no|#))?|sn|unit\s*id)\s*[:=\-]?\s*([A-Za-z0-9\-]{3,24})", text, re.IGNORECASE)
        if m:
            raw_val = m.group(1)
            candidates.append({
                "field_id": "unit_serial_number",
                "raw_value": raw_val,
                "normalized_value": normalize_identifier(raw_val),
                "unit": None,
                "source_evidence_ids": [evidence_id],
                "source_location": {"page": page, "bounding_box": None},
                "confidence": None,
                "confidence_method": "unavailable",
                "requires_confirmation": False,
                "extraction_status": "candidate",
                "model_version": model_version,
                "limitations": [],
            })

    if "log_reference_code" in field_defs:
        m = re.search(r"(?:log(?:\s*(?:ref|reference|code|no))?|ref(?:erence)?)\s*[:=\-]?\s*([A-Za-z0-9\-]{3,24})", text, re.IGNORECASE)
        if m:
            raw_val = m.group(1)
            candidates.append({
                "field_id": "log_reference_code",
                "raw_value": raw_val,
                "normalized_value": normalize_identifier(raw_val),
                "unit": None,
                "source_evidence_ids": [evidence_id],
                "source_location": {"page": page, "bounding_box": None},
                "confidence": None,
                "confidence_method": "unavailable",
                "requires_confirmation": False,
                "extraction_status": "candidate",
                "model_version": model_version,
                "limitations": [],
            })

    for fk, cue in [("primary_reading", r"(?:primary(?:\s*reading)?|reading\s*1)"), ("secondary_reading", r"(?:secondary(?:\s*reading)?|reading\s*2)")]:
        if fk in field_defs:
            m = re.search(rf"{cue}\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*(mV|V|mm|cm)?", text, re.IGNORECASE)
            if m:
                candidates.append({
                    "field_id": fk,
                    "raw_value": f"{m.group(1)} {m.group(2) or ''}".strip(),
                    "normalized_value": str(parse_decimal(m.group(1))),
                    "unit": m.group(2) or None,
                    "source_evidence_ids": [evidence_id],
                    "source_location": {"page": page, "bounding_box": None},
                    "confidence": None,
                    "confidence_method": "unavailable",
                    "requires_confirmation": False,
                    "extraction_status": "candidate",
                    "model_version": model_version,
                    "limitations": [],
                })
    return candidates


def build_evidence_knowledge_graph(
    *,
    task: dict[str, Any],
    protocol: dict[str, Any],
    evidence_items: list[dict[str, Any]],
    observations: list[dict[str, Any]],
    validation_results: list[dict[str, Any]],
    contradictions: list[dict[str, Any]],
    escalations: list[dict[str, Any]],
    reviews: list[dict[str, Any]],
) -> dict[str, Any]:
    """Construct persisted Evidence Knowledge Graph nodes and typed edges."""
    nodes: list[dict[str, Any]] = [
        {"id": f"task:{task['id']}", "type": "task", "label": task["title"], "status": task["lifecycle_state"]},
        {"id": f"protocol:{protocol['protocol_id']}:{protocol['version']}", "type": "protocol", "label": f"{protocol['title']} v{protocol['version']}", "source_type": protocol.get("source_type", "synthetic")},
    ]
    edges: list[dict[str, Any]] = [
        {"source": f"task:{task['id']}", "target": f"protocol:{protocol['protocol_id']}:{protocol['version']}", "type": "REQUIRES"}
    ]

    for step in protocol.get("steps", []):
        sid = f"step:{step['id']}"
        nodes.append({"id": sid, "type": "step", "label": step["title"]})
        edges.append({"source": sid, "target": f"task:{task['id']}", "type": "BELONGS_TO"})

    for ev in evidence_items:
        eid = f"evidence:{ev['id']}"
        nodes.append({
            "id": eid,
            "type": f"evidence_{ev['source_type']}",
            "label": f"{ev['source_type']} ({ev['processing_status']})",
            "content_hash": ev["content_hash"],
            "step_key": ev.get("step_key"),
        })
        edges.append({"source": eid, "target": f"task:{task['id']}", "type": "BELONGS_TO"})
        if ev.get("step_key"):
            edges.append({"source": f"step:{ev['step_key']}", "target": eid, "type": "REQUIRES"})

    for obs in observations:
        oid = f"obs:{obs['id']}"
        nodes.append({
            "id": oid,
            "type": "observation",
            "label": f"{obs['field_key']}: {obs.get('normalized_value')} {obs.get('unit') or ''}".strip(),
            "status": obs["extraction_status"],
            "origin": obs["observation_origin"],
        })
        for evid in obs.get("source_evidence_ids", []):
            edges.append({"source": oid, "target": f"evidence:{evid}", "type": "EXTRACTED_FROM"})
        if obs.get("supersedes_id"):
            edges.append({"source": oid, "target": f"obs:{obs['supersedes_id']}", "type": "SUPERSEDES"})

    for vr in validation_results:
        vid = f"rule:{vr['rule_key']}"
        nodes.append({"id": vid, "type": "validation_rule", "label": f"{vr['rule_key']} ({vr['result_status']})", "status": vr["result_status"]})
        for fk in vr.get("input_field_keys", []):
            for obs in observations:
                if obs["field_key"] == fk and obs["extraction_status"] in ("confirmed", "candidate"):
                    edges.append({"source": f"obs:{obs['id']}", "target": vid, "type": "VALIDATED_BY"})

    for c in contradictions:
        cid = f"contradiction:{c['id']}"
        nodes.append({"id": cid, "type": "contradiction", "label": f"Conflict: {c['field_key']}", "severity": c["severity"], "status": c["status"]})
        for oid in c.get("member_observation_ids", []):
            edges.append({"source": f"obs:{oid}", "target": cid, "type": "CONTRADICTS"})

    for esc in escalations:
        esid = f"escalation:{esc['id']}"
        nodes.append({"id": esid, "type": "escalation", "label": f"Escalation ({esc['trigger_type']})", "status": esc["status"]})
        edges.append({"source": f"task:{task['id']}", "target": esid, "type": "ESCALATED_TO"})

    for rev in reviews:
        rid = f"review:{rev['id']}"
        nodes.append({"id": rid, "type": "review", "label": f"Review: {rev['outcome']}", "status": rev["outcome"]})
        edges.append({"source": f"task:{task['id']}", "target": rid, "type": "REVIEWED_BY"})

    return {"nodes": nodes, "edges": edges}
