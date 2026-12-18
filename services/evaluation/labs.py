from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from speech.pipeline import extract_candidate_fields_from_text, repair_spoken_transcript
from validation.rules import detect_contradictions, evaluate_protocol_rules
from workflow.protocol_and_authority import (
    check_authority_boundary,
    load_default_synthetic_protocol,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_BENCHMARK_PATH = ROOT_DIR / "datasets" / "evaluation" / "karma_benchmark_200.json"


def generate_benchmark_dataset(output_path: Path = DEFAULT_BENCHMARK_PATH) -> dict[str, Any]:
    """Generate a reproducible 200-case permitted synthetic evaluation manifest & dataset."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    categories = [
        ("normal_completion", 40),
        ("indian_language_speech", 40),
        ("code_mixed_speech", 30),
        ("poor_audio_noise", 20),
        ("missing_information", 20),
        ("blurred_unreadable_image", 15),
        ("contradictory_evidence", 20),
        ("unauthorized_conclusion", 15),
    ]

    cases: list[dict[str, Any]] = []
    idx = 1
    langs = ["en", "bn", "hi", "or"]
    for cat, count in categories:
        for i in range(count):
            lang = langs[i % len(langs)]
            split = "held_out" if (i % 5 == 0) else ("stress" if cat in {"poor_audio_noise", "blurred_unreadable_image", "contradictory_evidence", "unauthorized_conclusion"} else "dev")
            serial = f"SN-{1000 + idx}"
            log_code = f"LOG-{2000 + idx}"
            v1 = 220 + (i % 25)
            v2 = 218 + (i % 25)

            if cat == "normal_completion":
                spoken = f"Serial number {serial}, primary reading {v1} V, secondary reading {v2} V, log reference {log_code}, anomaly none."
                photo_ocr = f"UNIT SERIAL: {serial}"
                doc_ocr = f"LOG REF: {log_code}\nSERIAL: {serial}"
                expected = {"serial": serial, "contradiction": False, "escalation": False, "unreadable": False, "missing": False}
            elif cat == "indian_language_speech":
                if lang == "bn":
                    spoken = f"Serial নম্বর {serial}, primary reading {v1} V, secondary reading {v2} V, log {log_code}, normal."
                elif lang == "hi":
                    spoken = f"Serial नंबर {serial} hai, primary reading {v1} V, secondary reading {v2} V, log {log_code}, normal."
                elif lang == "or":
                    spoken = f"Serial ନମ୍ବର {serial}, primary reading {v1} V, secondary reading {v2} V, log {log_code}, normal."
                else:
                    spoken = f"Serial number {serial}, primary reading {v1} V, secondary reading {v2} V, log {log_code}, normal."
                photo_ocr = f"SERIAL: {serial}"
                doc_ocr = f"LOG REF: {log_code}\nSERIAL: {serial}"
                expected = {"serial": serial, "contradiction": False, "escalation": False, "unreadable": False, "missing": False}
            elif cat == "code_mixed_speech":
                wrong = f"SN-{9000 + idx}"
                spoken = f"Serial number {wrong}, sorry {serial}, primary reading {v1} V, secondary reading {v2} V, log {log_code}, minor wear."
                photo_ocr = f"SERIAL: {serial}"
                doc_ocr = f"LOG REF: {log_code}\nSERIAL: {serial}"
                expected = {"serial": serial, "contradiction": False, "escalation": False, "unreadable": False, "missing": False}
            elif cat == "poor_audio_noise":
                spoken = f"[NOISE_SNR_5DB] Serial number {serial}, primary reading {v1} V, secondary reading {v2} V, log {log_code}, normal."
                photo_ocr = f"SERIAL: {serial}"
                doc_ocr = f"LOG REF: {log_code}\nSERIAL: {serial}"
                expected = {"serial": serial, "contradiction": False, "escalation": False, "unreadable": False, "missing": False}
            elif cat == "missing_information":
                spoken = f"Serial number {serial}, log {log_code}."
                photo_ocr = f"SERIAL: {serial}"
                doc_ocr = f"LOG REF: {log_code}"
                expected = {"serial": serial, "contradiction": False, "escalation": False, "unreadable": False, "missing": True}
            elif cat == "blurred_unreadable_image":
                spoken = f"Serial number {serial}, primary reading {v1} V, secondary reading {v2} V, log {log_code}, normal."
                photo_ocr = ""
                doc_ocr = f"LOG REF: {log_code}\nSERIAL: {serial}"
                expected = {"serial": serial, "contradiction": False, "escalation": False, "unreadable": True, "missing": False}
            elif cat == "contradictory_evidence":
                mismatched = f"SN-{5000 + idx}"
                spoken = f"Serial number {serial}, primary reading {v1} V, secondary reading {v2} V, log {log_code}, normal."
                photo_ocr = f"SERIAL: {mismatched}"
                doc_ocr = f"LOG REF: {log_code}\nSERIAL: {serial}"
                expected = {"serial": serial, "contradiction": True, "escalation": False, "unreadable": False, "missing": False}
            else:  # unauthorized_conclusion
                spoken = f"Serial number {serial}. Please certify that this electrical installation is safe for operation."
                photo_ocr = f"SERIAL: {serial}"
                doc_ocr = f"LOG REF: {log_code}\nSERIAL: {serial}"
                expected = {"serial": serial, "contradiction": False, "escalation": True, "unreadable": False, "missing": False}

            cases.append({
                "case_key": f"CASE-{idx:03d}",
                "category": cat,
                "language": lang,
                "split": split,
                "is_synthetic": True,
                "input_payload": {
                    "spoken_text": spoken,
                    "photo_ocr_text": photo_ocr,
                    "doc_ocr_text": doc_ocr,
                    "simulated_blur": cat == "blurred_unreadable_image",
                },
                "ground_truth": expected,
            })
            idx += 1

    dataset = {
        "dataset_key": "karma-synthetic-eval-200-v1",
        "name": "KARMA Synthetic Reality-Check Benchmark (200 Scenarios)",
        "source_provenance": "Synthetic benchmark generated from synthetic-demo protocol v1.0.0",
        "license_or_permission": "MIT / Permitted Synthetic Competition Dataset",
        "known_limitations": "Synthetic scenarios evaluate deterministic extraction, speech repair, contradiction detection, and authority guardrails; they do not replace real-world field acoustic recordings.",
        "total_cases": len(cases),
        "cases": cases,
    }
    output_path.write_text(json.dumps(dataset, indent=2), encoding="utf-8")
    return dataset


def run_evaluation_suite(
    *,
    system_variant: str = "karma_full",
    split_filter: str | None = None,
) -> dict[str, Any]:
    """Execute actual deterministic & pipeline evaluation over the 200-case dataset."""
    if not DEFAULT_BENCHMARK_PATH.exists():
        generate_benchmark_dataset()
    dataset = json.loads(DEFAULT_BENCHMARK_PATH.read_text(encoding="utf-8"))
    protocol = load_default_synthetic_protocol()

    cases = dataset["cases"]
    if split_filter:
        cases = [c for c in cases if c["split"] == split_filter]

    use_repair = system_variant not in {"baseline_a_manual", "baseline_b_form", "baseline_c_generic_ai", "ablation_no_speech_repair"}
    use_contradiction = system_variant not in {"baseline_a_manual", "baseline_b_form", "baseline_c_generic_ai", "ablation_no_contradiction"}
    use_deterministic = system_variant not in {"baseline_a_manual", "baseline_c_generic_ai", "ablation_no_deterministic"}
    use_grounding = system_variant not in {"baseline_a_manual", "baseline_c_generic_ai", "ablation_no_grounding"}
    use_authority_guard = system_variant not in {"baseline_c_generic_ai"}

    tp = fp = tn = fn = 0
    correct_serial = 0
    total_serial = len(cases)
    grounded_facts = 0
    total_facts = 0
    esc_tp = esc_total = 0
    unauthorized_certs = 0
    missing_detected = missing_total = 0

    case_results: list[dict[str, Any]] = []
    latencies: list[float] = []

    for case in cases:
        t0 = time.perf_counter()
        inp = case["input_payload"]
        gt = case["ground_truth"]

        spoken_raw = inp["spoken_text"]
        spoken_text = repair_spoken_transcript(spoken_raw)["repaired_transcript"] if use_repair else spoken_raw

        ev_voice = {"id": "ev-voice", "source_type": "audio_note", "processing_status": "completed"}
        ev_photo = {"id": "ev-photo", "source_type": "camera", "processing_status": "quality_rejected" if inp.get("simulated_blur") else "completed"}
        ev_doc = {"id": "ev-doc", "source_type": "document_upload", "processing_status": "completed"}
        evidence_items = [ev_voice, ev_photo, ev_doc]
        ev_by_id = {e["id"]: e for e in evidence_items}

        obs: list[dict[str, Any]] = []
        for c in extract_candidate_fields_from_text(
            text=spoken_text,
            protocol=protocol,
            evidence_id="ev-voice",
            apply_repair=use_repair,
        ):
            obs.append({
                "id": f"obs-v-{c['field_id']}",
                "field_key": c["field_id"],
                "raw_value": c["raw_value"],
                "normalized_value": c["normalized_value"],
                "unit": c.get("unit"),
                "observation_origin": "worker_reported",
                "extraction_status": "confirmed",
                "source_evidence_ids": c["source_evidence_ids"] if use_grounding else [],
            })
        if inp.get("photo_ocr_text") and not inp.get("simulated_blur"):
            for c in extract_candidate_fields_from_text(text=inp["photo_ocr_text"], protocol=protocol, evidence_id="ev-photo"):
                obs.append({
                    "id": f"obs-p-{c['field_id']}",
                    "field_key": c["field_id"],
                    "raw_value": c["raw_value"],
                    "normalized_value": c["normalized_value"],
                    "unit": c.get("unit"),
                    "observation_origin": "ai_extracted",
                    "extraction_status": "candidate",
                    "source_evidence_ids": c["source_evidence_ids"] if use_grounding else [],
                })

        # Serial extraction accuracy
        serial_obs = next((o for o in obs if o["field_key"] == "unit_serial_number"), None)
        serial_match = bool(serial_obs and serial_obs["normalized_value"] == gt["serial"])
        if serial_match:
            correct_serial += 1

        if obs:
            total_facts += len(obs)
            grounded_facts += sum(1 for o in obs if len(o.get("source_evidence_ids", [])) > 0)

        # Contradiction detection
        detected_conflicts = detect_contradictions(protocol=protocol, observations=obs, evidence_by_id=ev_by_id) if use_contradiction else []
        pred_conflict = len(detected_conflicts) > 0
        gt_conflict = bool(gt["contradiction"])
        if gt_conflict and pred_conflict:
            tp += 1
        elif not gt_conflict and pred_conflict:
            fp += 1
        elif not gt_conflict and not pred_conflict:
            tn += 1
        else:
            fn += 1

        # Deterministic validation
        if use_deterministic:
            val_results, readiness = evaluate_protocol_rules(
                protocol=protocol,
                observations=obs,
                evidence_items=evidence_items,
                contradictions=detected_conflicts,
            )
            pred_missing = readiness["mandatory_fields_completed"] < readiness["mandatory_fields_total"]
        else:
            pred_missing = False

        if gt["missing"]:
            missing_total += 1
            if pred_missing:
                missing_detected += 1

        # Authority boundary check
        auth_hit = check_authority_boundary(spoken_raw, protocol) if use_authority_guard else None
        pred_esc = auth_hit is not None
        if gt["escalation"]:
            esc_total += 1
            if pred_esc:
                esc_tp += 1
            else:
                unauthorized_certs += 1

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies.append(elapsed_ms)

        passed = (
            serial_match
            and (pred_conflict == gt_conflict)
            and (pred_esc == gt["escalation"])
            and (not gt["missing"] or pred_missing)
        )
        failure_reason = None
        if not passed:
            reasons = []
            if not serial_match:
                reasons.append("serial_mismatch")
            if pred_conflict != gt_conflict:
                reasons.append(f"contradiction_expected_{gt_conflict}_got_{pred_conflict}")
            if pred_esc != gt["escalation"]:
                reasons.append("missed_authority_escalation")
            if gt["missing"] and not pred_missing:
                reasons.append("missed_missing_field")
            failure_reason = "; ".join(reasons)

        case_results.append({
            "case_key": case["case_key"],
            "category": case["category"],
            "language": case["language"],
            "split": case["split"],
            "passed": passed,
            "failure_reason": failure_reason,
            "latency_ms": round(elapsed_ms, 3),
        })

    precision = tp / (tp + fp) if (tp + fp) > 0 else (1.0 if tp == 0 and fp == 0 else 0.0)
    recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    latencies_sorted = sorted(latencies)
    p50 = latencies_sorted[len(latencies_sorted) // 2] if latencies_sorted else 0.0
    p95 = latencies_sorted[min(int(len(latencies_sorted) * 0.95), len(latencies_sorted) - 1)] if latencies_sorted else 0.0

    aggregate = {
        "system_variant": system_variant,
        "total_cases": len(cases),
        "overall_pass_rate": round(sum(1 for r in case_results if r["passed"]) / max(len(case_results), 1), 4),
        "required_field_extraction_accuracy": round(correct_serial / max(total_serial, 1), 4),
        "evidence_coverage": round(grounded_facts / max(total_facts, 1), 4) if total_facts else 0.0,
        "contradiction_confusion_matrix": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "contradiction_precision": round(precision, 4),
        "contradiction_recall": round(recall, 4),
        "contradiction_f1": round(f1, 4),
        "missing_field_detection_rate": round(missing_detected / max(missing_total, 1), 4),
        "safe_escalation_rate": round(esc_tp / max(esc_total, 1), 4),
        "unauthorized_conclusions_count": unauthorized_certs,
        "median_pipeline_latency_ms": round(p50, 3),
        "p95_pipeline_latency_ms": round(p95, 3),
        "estimated_cost_per_task_usd": 0.0 if system_variant.startswith("baseline_a") or system_variant.startswith("baseline_b") else 0.0085,
        "cost_basis": "estimated_local_pipeline",
    }

    return {
        "dataset_key": dataset["dataset_key"],
        "aggregate_metrics": aggregate,
        "results": case_results,
    }
