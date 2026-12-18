from __future__ import annotations

import io
import re
import time
import wave
from dataclasses import dataclass
from typing import Any

import httpx
import numpy as np

from common import settings
from validation.normalizer import normalize_identifier, normalize_unit, parse_decimal

# Allowlisted voice commands (spoken instructions can NEVER override official protocol rules)
_COMMAND_PATTERNS: list[tuple[str, re.Pattern[str], dict[str, Any]]] = [
    ("repeat", re.compile(r"\b(repeat( that)?|say again|dobara|abar bolo|phir se)\b", re.IGNORECASE), {}),
    ("speak_slowly", re.compile(r"\b(speak slow(ly)?|slower|dheere|aste)\b", re.IGNORECASE), {"speech_rate": 0.8}),
    ("switch_language_bn", re.compile(r"\b(switch to bengali|bangla|bengali)\b", re.IGNORECASE), {"language": "bn"}),
    ("switch_language_hi", re.compile(r"\b(switch to hindi|hindi)\b", re.IGNORECASE), {"language": "hi"}),
    ("switch_language_or", re.compile(r"\b(switch to odia|odia|oriya)\b", re.IGNORECASE), {"language": "or"}),
    ("switch_language_en", re.compile(r"\b(switch to english|english)\b", re.IGNORECASE), {"language": "en"}),
    ("correct_previous", re.compile(r"\b(correct (my )?previous|change previous|galat tha|bhul hoyeche)\b", re.IGNORECASE), {}),
    ("take_photo", re.compile(r"\b(take (a )?photo(graph)?|open camera|photo tulbo|photo khicho)\b", re.IGNORECASE), {}),
    ("show_pending", re.compile(r"\b(show pending|what( is|'s) missing|kya baki hai|ki baki ache)\b", re.IGNORECASE), {}),
    ("pause_task", re.compile(r"\b(pause( the)? task)\b", re.IGNORECASE), {}),
    ("resume_task", re.compile(r"\b(resume( the)? task)\b", re.IGNORECASE), {}),
    ("submit_review", re.compile(r"\b(send( this)? for review|submit( for)? review)\b", re.IGNORECASE), {}),
]


def parse_allowlisted_command(text: str) -> dict[str, Any] | None:
    cleaned = (text or "").strip()
    if not cleaned:
        return None
    for cmd_name, pattern, params in _COMMAND_PATTERNS:
        if pattern.search(cleaned):
            return {"command": cmd_name, "params": params}
    return None


def analyze_wav_audio(audio_bytes: bytes) -> dict[str, Any]:
    """Compute audio quality indicators (duration, RMS, SNR estimate, clipping)."""
    try:
        with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
            frames = wf.readframes(wf.getnframes())
            sample_rate = wf.getframerate()
            sampwidth = wf.getsampwidth()
            channels = wf.getnchannels()
            n_frames = wf.getnframes()
        duration_ms = int((n_frames / max(sample_rate, 1)) * 1000)
        dtype = np.int16 if sampwidth == 2 else np.uint8
        samples = np.frombuffer(frames, dtype=dtype).astype(np.float32)
        if channels > 1:
            samples = samples.reshape(-1, channels).mean(axis=1)
        if dtype == np.int16:
            samples = samples / 32768.0
        else:
            samples = (samples - 128.0) / 128.0
        if samples.size == 0:
            return {"valid": False, "reason": "Empty audio buffer", "duration_ms": 0}
        peak = float(np.max(np.abs(samples)))
        rms = float(np.sqrt(np.mean(samples ** 2)))
        clipping_ratio = float(np.mean(np.abs(samples) >= 0.98))
        noise_floor = float(np.percentile(np.abs(samples), 15)) + 1e-6
        snr_db = round(20.0 * float(np.log10(max(rms, 1e-6) / noise_floor)), 2)
        is_silent = rms < 0.005
        is_clipped = clipping_ratio > 0.05
        is_noisy = snr_db < 6.0 and not is_silent
        return {
            "valid": not is_silent,
            "duration_ms": duration_ms,
            "sample_rate_hz": sample_rate,
            "rms": round(rms, 4),
            "peak": round(peak, 4),
            "snr_db": snr_db,
            "clipping_detected": is_clipped,
            "noisy_detected": is_noisy,
            "silent_detected": is_silent,
            "quality_status": "poor_audio" if (is_silent or is_clipped or is_noisy) else "acceptable",
        }
    except Exception:
        # Non-WAV formats (e.g., WebM/Opus from browser MediaRecorder) pass basic size check
        return {
            "valid": len(audio_bytes) > 0,
            "duration_ms": None,
            "sample_rate_hz": None,
            "snr_db": None,
            "clipping_detected": False,
            "noisy_detected": False,
            "silent_detected": len(audio_bytes) == 0,
            "quality_status": "acceptable" if len(audio_bytes) > 0 else "poor_audio",
        }


# Self-correction & code-mixed Voice Repair Engine
_SELF_CORRECTION_RE = re.compile(
    r"(?P<old>[a-zA-Z0-9\.\-]+)\s*(?:,|\s)+(?:sorry|no|actually|correction|nahi|na|bhul|maaf)\s*(?:,|\s)+(?P<new>[a-zA-Z0-9\.\-]+)",
    re.IGNORECASE,
)

_LANG_HINTS: dict[str, list[str]] = {
    "bn": ["hoyni", "tulchi", "korechi", "amar", "dhanyabad", "chhabbish", "panchish", "নম্বর", "ছবি"],
    "hi": ["kar liya", "hai", "nahi", "bhai", "number", "galat", "reading", "दिख", "नंबर"],
    "or": ["karichi", "achhi", "nuhan", "photo", "ସଂଖ୍ୟା", "ନମ୍ବର"],
}


def detect_language_tag(text: str, preferred: str = "en") -> str:
    lowered = text.lower()
    if any("\u0980" <= ch <= "\u09FF" for ch in text):
        return "bn-en" if re.search(r"[a-zA-Z]{2,}", text) else "bn"
    if any("\u0900" <= ch <= "\u097F" for ch in text):
        return "hi-en" if re.search(r"[a-zA-Z]{2,}", text) else "hi"
    if any("\u0B00" <= ch <= "\u0B7F" for ch in text):
        return "or-en" if re.search(r"[a-zA-Z]{2,}", text) else "or"

    hits = [lang for lang, cues in _LANG_HINTS.items() if any(c in lowered for c in cues)]
    if len(hits) > 1:
        return "-".join(sorted(hits)) + "-en"
    if len(hits) == 1:
        return f"{hits[0]}-en"
    return preferred


def repair_spoken_transcript(raw_transcript: str) -> dict[str, Any]:
    """Detect spoken self-corrections and preserve original transcript lineage."""
    cleaned = raw_transcript.strip()
    repairs: list[dict[str, str]] = []
    repaired_text = cleaned

    for match in _SELF_CORRECTION_RE.finditer(cleaned):
        old_val = match.group("old")
        new_val = match.group("new")
        repairs.append({"superseded": old_val, "repaired": new_val, "reason": "speaker_self_correction"})
        repaired_text = repaired_text.replace(match.group(0), new_val, 1)

    return {
        "raw_transcript": raw_transcript,
        "repaired_transcript": repaired_text,
        "self_corrections": repairs,
        "detected_language": detect_language_tag(cleaned),
    }


def extract_candidate_fields_from_text(
    *,
    text: str,
    protocol: dict[str, Any],
    evidence_id: str,
    apply_repair: bool = True,
) -> list[dict[str, Any]]:
    """Deterministic + pattern-based candidate field extractor grounded to evidence_id."""
    if not evidence_id:
        raise ValueError("evidence_id is required to ground extracted fields")

    if apply_repair:
        repair_info = repair_spoken_transcript(text)
        target_text = repair_info["repaired_transcript"]
    else:
        target_text = text.strip()
    candidates: list[dict[str, Any]] = []

    field_defs = {
        f["id"]: f
        for s in protocol.get("steps", [])
        for f in s.get("fields", [])
    }

    # Serial number extraction (EN, BN, HI, OR cues)
    if "unit_serial_number" in field_defs:
        serial_match = re.search(
            r"(?:serial(?:\s*(?:number|no|num|id))?|sn|নম্বর|नंबर|ନମ୍ବର)\s*(?:is|hai|hoche|ra|:|=)?\s*([A-Za-z0-9\-]{3,24})",
            target_text,
            re.IGNORECASE,
        )
        if serial_match:
            raw_val = serial_match.group(1)
            candidates.append({
                "field_id": "unit_serial_number",
                "raw_value": raw_val,
                "normalized_value": normalize_identifier(raw_val),
                "unit": None,
                "source_evidence_ids": [evidence_id],
                "source_location": {"audio_start_ms": 0, "audio_end_ms": None},
                "confidence": None,
                "confidence_method": "unavailable",
                "requires_confirmation": False,
                "extraction_status": "candidate",
                "limitations": ["Extracted from spoken/text turn; corroborating nameplate photo required."],
            })

    # Log reference code extraction
    if "log_reference_code" in field_defs:
        log_match = re.search(
            r"(?:log(?:\s*(?:ref|reference|code|id))?|sheet)\s*(?:is|hai|:|=)?\s*([A-Za-z0-9\-]{3,24})",
            target_text,
            re.IGNORECASE,
        )
        if log_match:
            raw_val = log_match.group(1)
            candidates.append({
                "field_id": "log_reference_code",
                "raw_value": raw_val,
                "normalized_value": normalize_identifier(raw_val),
                "unit": None,
                "source_evidence_ids": [evidence_id],
                "source_location": {},
                "confidence": None,
                "confidence_method": "unavailable",
                "requires_confirmation": False,
                "extraction_status": "candidate",
                "limitations": [],
            })

    # Primary / Secondary readings with unit ambiguity detection
    for fk, cue in [("primary_reading", r"(?:primary(?:\s*reading)?|voltage\s*1|reading\s*1)"), ("secondary_reading", r"(?:secondary(?:\s*reading)?|voltage\s*2|reading\s*2)")]:
        if fk in field_defs:
            m = re.search(
                rf"{cue}\s*(?:is|hai|:|=)?\s*(\d+(?:\.\d+)?)\s*(millivolts?|volts?|mV|V|mm|cm)?",
                target_text,
                re.IGNORECASE,
            )
            if m:
                raw_num = m.group(1)
                raw_unit = m.group(2)
                norm_unit = normalize_unit(raw_unit)
                fdef = field_defs[fk]
                allowed_units = fdef.get("allowed_units") or []
                needs_confirm = bool(fdef.get("requires_confirmation")) or (bool(allowed_units) and norm_unit is None)
                limitations = []
                if norm_unit is None and allowed_units:
                    limitations.append(f"Unit not stated; confirm whether value is {' or '.join(allowed_units)}.")
                candidates.append({
                    "field_id": fk,
                    "raw_value": f"{raw_num} {raw_unit or ''}".strip(),
                    "normalized_value": str(parse_decimal(raw_num)),
                    "unit": norm_unit,
                    "source_evidence_ids": [evidence_id],
                    "source_location": {},
                    "confidence": None,
                    "confidence_method": "unavailable",
                    "requires_confirmation": needs_confirm,
                    "extraction_status": "candidate",
                    "limitations": limitations,
                })

    # Anomaly enum extraction
    if "anomaly_reported" in field_defs:
        lowered = target_text.lower()
        enum_val = None
        if any(k in lowered for k in ["specialist", "damage", "burn", "spark", "crack", "unsafe"]):
            enum_val = "requires_specialist_inspection"
        elif "label" in lowered and "damag" in lowered:
            enum_val = "label_damaged"
        elif "minor wear" in lowered or "wear" in lowered:
            enum_val = "minor_wear"
        elif "no anomaly" in lowered or "none" in lowered or "normal" in lowered:
            enum_val = "none"
        if enum_val:
            candidates.append({
                "field_id": "anomaly_reported",
                "raw_value": enum_val,
                "normalized_value": enum_val,
                "unit": None,
                "source_evidence_ids": [evidence_id],
                "source_location": {},
                "confidence": None,
                "confidence_method": "unavailable",
                "requires_confirmation": False,
                "extraction_status": "candidate",
                "limitations": [],
            })

    return candidates


@dataclass
class ASRResult:
    transcript: str
    provider: str
    model: str
    detected_language: str
    latency_ms: int
    estimated_cost_usd: float
    cost_basis: str
    confidence: float | None
    confidence_method: str


async def transcribe_audio_with_adapter(
    *,
    audio_bytes: bytes,
    filename: str,
    language_hint: str = "en",
    fallback_transcript: str | None = None,
) -> ASRResult:
    """Provider-independent ASR adapter supporting Sarvam, OpenAI Whisper, Gemini, or safe local fallback."""
    t0 = time.perf_counter()

    # 1. Sarvam AI (Indian languages & code-mixed speech)
    if settings.sarvam_api_key and not fallback_transcript:
        try:
            lang_map = {"bn": "bn-IN", "hi": "hi-IN", "or": "od-IN", "en": "en-IN"}
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    "https://api.sarvam.ai/speech-to-text",
                    headers={"api-subscription-key": settings.sarvam_api_key},
                    files={"file": (filename, audio_bytes, "audio/wav")},
                    data={"language_code": lang_map.get(language_hint, "unknown"), "model": "saarika:v2"},
                )
                if resp.status_code == 200:
                    body = resp.json()
                    latency_ms = int((time.perf_counter() - t0) * 1000)
                    transcript = body.get("transcript", "")
                    return ASRResult(
                        transcript=transcript,
                        provider="sarvam",
                        model="saarika:v2",
                        detected_language=detect_language_tag(transcript, language_hint),
                        latency_ms=latency_ms,
                        estimated_cost_usd=0.004,
                        cost_basis="estimated",
                        confidence=None,
                        confidence_method="unavailable",
                    )
        except Exception:
            pass

    # 2. OpenAI Whisper fallback if configured
    if settings.openai_api_key and not fallback_transcript:
        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                    files={"file": (filename, audio_bytes)},
                    data={"model": settings.whisper_model},
                )
                if resp.status_code == 200:
                    transcript = resp.json().get("text", "")
                    latency_ms = int((time.perf_counter() - t0) * 1000)
                    return ASRResult(
                        transcript=transcript,
                        provider="openai_whisper",
                        model=settings.whisper_model,
                        detected_language=detect_language_tag(transcript, language_hint),
                        latency_ms=latency_ms,
                        estimated_cost_usd=0.003,
                        cost_basis="estimated",
                        confidence=None,
                        confidence_method="unavailable",
                        )
        except Exception:
            pass

    latency_ms = int((time.perf_counter() - t0) * 1000)
    # Browser Web Speech API or text fallback transcript passed alongside audio recording
    transcript = (fallback_transcript or "").strip()
    return ASRResult(
        transcript=transcript,
        provider="client_speech_or_fallback" if transcript else "unavailable",
        model="browser_webspeech_v1" if transcript else "none",
        detected_language=detect_language_tag(transcript, language_hint),
        latency_ms=latency_ms,
        estimated_cost_usd=0.0,
        cost_basis="estimated",
        confidence=None,
        confidence_method="unavailable",
    )
