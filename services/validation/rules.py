from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from validation.calc import evaluate_decimal_formula
from validation.normalizer import convert_unit, normalize_identifier, normalize_unit, parse_decimal


def detect_contradictions(
    *,
    protocol: dict[str, Any],
    observations: list[dict[str, Any]],
    evidence_by_id: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Detect cross-modal, cross-observation, and unit contradictions deterministically."""
    field_defs = {
        f["id"]: f
        for step in protocol.get("steps", [])
        for f in step.get("fields", [])
    }

    active_obs = [
        o for o in observations
        if o.get("extraction_status") in ("candidate", "confirmed")
    ]
    by_field: dict[str, list[dict[str, Any]]] = {}
    for obs in active_obs:
        by_field.setdefault(obs["field_key"], []).append(obs)

    contradictions: list[dict[str, Any]] = []
    for field_key, obs_list in by_field.items():
        if len(obs_list) < 2:
            continue

        fdef = field_defs.get(field_key, {})
        exact = bool(fdef.get("exact_match_required"))

        normalized_values: list[tuple[dict[str, Any], str]] = []
        units_seen: set[str] = set()
        for obs in obs_list:
            val = str(obs.get("normalized_value") or obs.get("raw_value") or "").strip()
            if exact:
                val = normalize_identifier(val)
            normalized_values.append((obs, val))
            if obs.get("unit"):
                units_seen.add(normalize_unit(obs["unit"]) or obs["unit"])

        distinct_vals = {v for _, v in normalized_values if v != ""}
        # Check unit compatibility for numeric fields
        incompatible_units = False
        if len(units_seen) > 1 and fdef.get("type") in ("number", "decimal"):
            base_unit = fdef.get("unit") or next(iter(units_seen))
            converted_vals: set[str] = set()
            for obs, val in normalized_values:
                try:
                    dec = parse_decimal(val)
                    conv = convert_unit(dec, obs.get("unit") or base_unit, base_unit)
                    converted_vals.add(str(conv.normalize()))
                except ValueError:
                    incompatible_units = True
            if not incompatible_units:
                distinct_vals = converted_vals

        if len(distinct_vals) > 1 or incompatible_units:
            # Summarize conflicting sources clearly
            summary_parts = []
            member_ids = []
            for obs, val in normalized_values:
                ev_ids = obs.get("source_evidence_ids") or []
                src_label = obs.get("observation_origin", "unknown")
                if ev_ids:
                    ev = evidence_by_id.get(ev_ids[0])
                    if ev:
                        src_label = ev.get("source_type", src_label)
                summary_parts.append(f"{src_label}: '{val}{' ' + obs['unit'] if obs.get('unit') else ''}'")
                member_ids.append(obs["id"])

            severity = "blocking" if (exact or fdef.get("required")) else "major"
            reason = (
                f"Incompatible units detected ({', '.join(sorted(units_seen))})"
                if incompatible_units
                else f"Conflicting values across observations ({' vs '.join(summary_parts)})"
            )
            contradictions.append({
                "field_key": field_key,
                "severity": severity,
                "status": "open",
                "description": reason,
                "member_observation_ids": member_ids,
            })

    return contradictions


def evaluate_protocol_rules(
    *,
    protocol: dict[str, Any],
    observations: list[dict[str, Any]],
    evidence_items: list[dict[str, Any]],
    contradictions: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run deterministic validation rules & calculations without allowing LLM overrides."""
    now_iso = datetime.now(timezone.utc).isoformat()
    field_defs = {
        f["id"]: f
        for step in protocol.get("steps", [])
        for f in step.get("fields", [])
    }

    active_obs = [
        o for o in observations
        if o.get("extraction_status") in ("confirmed", "candidate")
    ]
    # Prefer latest confirmed observation per field
    latest_by_field: dict[str, dict[str, Any]] = {}
    for obs in active_obs:
        fk = obs["field_key"]
        prev = latest_by_field.get(fk)
        if prev is None or (obs.get("extraction_status") == "confirmed" and prev.get("extraction_status") != "confirmed") or obs.get("created_at", "") >= prev.get("created_at", ""):
            latest_by_field[fk] = obs

    open_contradiction_fields = {
        c["field_key"] for c in contradictions if c.get("status") in ("open", "awaiting_clarification")
    }
    valid_evidence_ids = {
        e["id"] for e in evidence_items if e.get("processing_status") != "quality_rejected"
    }

    results: list[dict[str, Any]] = []
    calculated_values: dict[str, Any] = {}

    for rule in protocol.get("rules", []):
        rule_id = rule["id"]
        rule_ver = rule.get("version", "1.0.0")
        rtype = rule["type"]
        field_key = rule.get("field")

        if field_key and field_key in open_contradiction_fields:
            results.append({
                "rule_key": rule_id,
                "rule_version": rule_ver,
                "input_field_keys": [field_key],
                "input_values": {field_key: latest_by_field.get(field_key, {}).get("normalized_value")},
                "supporting_evidence_ids": latest_by_field.get(field_key, {}).get("source_evidence_ids", []),
                "result_status": "requires_clarification",
                "explanation": f"Rule {rule_id} cannot pass because '{field_key}' has an unresolved contradiction.",
                "failure_reason": "Unresolved cross-modal contradiction.",
                "corrective_action": f"Resolve contradiction on '{field_key}' via clarification or clearer evidence.",
                "executed_at": now_iso,
            })
            continue

        if rtype == "required":
            obs = latest_by_field.get(field_key)
            ev_ids = [eid for eid in (obs or {}).get("source_evidence_ids", []) if eid in valid_evidence_ids]
            needs_ev = bool(field_defs.get(field_key, {}).get("evidence_required", True))
            if not obs or obs.get("normalized_value") in (None, ""):
                results.append({
                    "rule_key": rule_id,
                    "rule_version": rule_ver,
                    "input_field_keys": [field_key],
                    "input_values": {},
                    "supporting_evidence_ids": [],
                    "result_status": "insufficient_evidence",
                    "explanation": f"Rule {rule_id} could not pass because required observation '{field_key}' is missing.",
                    "failure_reason": "Missing mandatory field.",
                    "corrective_action": f"Provide '{field_key}' with supporting evidence.",
                    "executed_at": now_iso,
                })
            elif needs_ev and not ev_ids:
                results.append({
                    "rule_key": rule_id,
                    "rule_version": rule_ver,
                    "input_field_keys": [field_key],
                    "input_values": {field_key: obs.get("normalized_value")},
                    "supporting_evidence_ids": [],
                    "result_status": "insufficient_evidence",
                    "explanation": f"Rule {rule_id} failed evidence check: '{field_key}' lacks valid supporting evidence.",
                    "failure_reason": "Missing valid supporting evidence.",
                    "corrective_action": "Upload or capture readable supporting evidence.",
                    "executed_at": now_iso,
                })
            else:
                results.append({
                    "rule_key": rule_id,
                    "rule_version": rule_ver,
                    "input_field_keys": [field_key],
                    "input_values": {field_key: obs.get("normalized_value")},
                    "supporting_evidence_ids": ev_ids,
                    "result_status": "passed",
                    "explanation": f"Required field '{field_key}' is present and grounded in {len(ev_ids)} evidence item(s).",
                    "failure_reason": None,
                    "corrective_action": None,
                    "executed_at": now_iso,
                })

        elif rtype == "cross_modal_consistency":
            obs_for_field = [o for o in active_obs if o["field_key"] == field_key]
            distinct_ev = {eid for o in obs_for_field for eid in o.get("source_evidence_ids", []) if eid in valid_evidence_ids}
            if not obs_for_field:
                results.append({
                    "rule_key": rule_id,
                    "rule_version": rule_ver,
                    "input_field_keys": [field_key],
                    "input_values": {},
                    "supporting_evidence_ids": [],
                    "result_status": "insufficient_evidence",
                    "explanation": f"Rule {rule_id} could not be evaluated because '{field_key}' has no observations.",
                    "failure_reason": "No observations captured.",
                    "corrective_action": f"Record '{field_key}' across required modalities.",
                    "executed_at": now_iso,
                })
            elif len(distinct_ev) < 2:
                results.append({
                    "rule_key": rule_id,
                    "rule_version": rule_ver,
                    "input_field_keys": [field_key],
                    "input_values": {field_key: latest_by_field[field_key].get("normalized_value")},
                    "supporting_evidence_ids": list(distinct_ev),
                    "result_status": "insufficient_evidence",
                    "explanation": f"Rule {rule_id} requires cross-modal corroboration (>=2 distinct evidence items) for '{field_key}'.",
                    "failure_reason": "Only one evidence source recorded.",
                    "corrective_action": "Provide corroborating photo or document evidence.",
                    "executed_at": now_iso,
                })
            else:
                results.append({
                    "rule_key": rule_id,
                    "rule_version": rule_ver,
                    "input_field_keys": [field_key],
                    "input_values": {field_key: latest_by_field[field_key].get("normalized_value")},
                    "supporting_evidence_ids": list(distinct_ev),
                    "result_status": "passed",
                    "explanation": f"All {len(distinct_ev)} evidence sources agree on '{field_key}' ({latest_by_field[field_key].get('normalized_value')}).",
                    "failure_reason": None,
                    "corrective_action": None,
                    "executed_at": now_iso,
                })

        elif rtype == "range":
            obs = latest_by_field.get(field_key)
            if not obs or obs.get("normalized_value") in (None, ""):
                results.append({
                    "rule_key": rule_id,
                    "rule_version": rule_ver,
                    "input_field_keys": [field_key],
                    "input_values": {},
                    "supporting_evidence_ids": [],
                    "result_status": "insufficient_evidence",
                    "explanation": f"Rule {rule_id} could not be evaluated because '{field_key}' is missing.",
                    "failure_reason": "Missing observation.",
                    "corrective_action": f"Record '{field_key}'.",
                    "executed_at": now_iso,
                })
                continue
            try:
                val = parse_decimal(obs["normalized_value"])
                target_unit = rule.get("unit")
                val = convert_unit(val, obs.get("unit") or target_unit, target_unit)
                min_v = Decimal(str(rule["min"])) if "min" in rule else None
                max_v = Decimal(str(rule["max"])) if "max" in rule else None
                in_range = (min_v is None or val >= min_v) and (max_v is None or val <= max_v)
                results.append({
                    "rule_key": rule_id,
                    "rule_version": rule_ver,
                    "input_field_keys": [field_key],
                    "input_values": {field_key: f"{val} {target_unit or ''}".strip()},
                    "supporting_evidence_ids": obs.get("source_evidence_ids", []),
                    "result_status": "passed" if in_range else "failed",
                    "explanation": (
                        f"'{field_key}' = {val} {target_unit or ''} is within [{min_v}, {max_v}]."
                        if in_range
                        else f"'{field_key}' = {val} {target_unit or ''} is outside permitted bounds [{min_v}, {max_v}]."
                    ),
                    "failure_reason": None if in_range else "Value out of range.",
                    "corrective_action": None if in_range else "Verify reading or escalate to qualified reviewer.",
                    "executed_at": now_iso,
                })
            except ValueError as exc:
                results.append({
                    "rule_key": rule_id,
                    "rule_version": rule_ver,
                    "input_field_keys": [field_key],
                    "input_values": {field_key: obs.get("normalized_value")},
                    "supporting_evidence_ids": obs.get("source_evidence_ids", []),
                    "result_status": "failed",
                    "explanation": f"Rule {rule_id} error: {exc}",
                    "failure_reason": str(exc),
                    "corrective_action": "Confirm numeric value and unit.",
                    "executed_at": now_iso,
                })

        elif rtype == "calculation":
            formula = rule.get("formula", "")
            decimal_vars: dict[str, Decimal] = {}
            missing_vars: list[str] = []
            used_ev: list[str] = []
            for fk, fdef in field_defs.items():
                if fdef.get("type") in ("number", "decimal") and fk in formula:
                    obs = latest_by_field.get(fk)
                    if not obs or obs.get("normalized_value") in (None, ""):
                        missing_vars.append(fk)
                    else:
                        try:
                            val = parse_decimal(obs["normalized_value"])
                            target_unit = rule.get("unit") or fdef.get("unit")
                            if target_unit and obs.get("unit"):
                                val = convert_unit(val, obs["unit"], target_unit)
                            decimal_vars[fk] = val
                            used_ev.extend(obs.get("source_evidence_ids", []))
                        except ValueError:
                            missing_vars.append(fk)

            if missing_vars:
                results.append({
                    "rule_key": rule_id,
                    "rule_version": rule_ver,
                    "input_field_keys": missing_vars,
                    "input_values": {k: str(v) for k, v in decimal_vars.items()},
                    "supporting_evidence_ids": list(set(used_ev)),
                    "result_status": "insufficient_evidence",
                    "explanation": f"Calculation {rule_id} ({field_key}) awaits input(s): {', '.join(missing_vars)}.",
                    "failure_reason": "Missing calculation inputs.",
                    "corrective_action": f"Provide {', '.join(missing_vars)}.",
                    "executed_at": now_iso,
                })
            else:
                try:
                    calc_val = evaluate_decimal_formula(formula, decimal_vars)
                    calculated_values[field_key] = {
                        "value": str(calc_val),
                        "unit": rule.get("unit"),
                        "formula": formula,
                        "inputs": {k: str(v) for k, v in decimal_vars.items()},
                    }
                    results.append({
                        "rule_key": rule_id,
                        "rule_version": rule_ver,
                        "input_field_keys": list(decimal_vars.keys()),
                        "input_values": {k: str(v) for k, v in decimal_vars.items()},
                        "supporting_evidence_ids": list(set(used_ev)),
                        "result_status": "passed",
                        "explanation": f"Calculated {field_key} = {calc_val} {rule.get('unit') or ''} using '{formula}'.".strip(),
                        "failure_reason": None,
                        "corrective_action": None,
                        "executed_at": now_iso,
                    })
                except Exception as exc:
                    results.append({
                        "rule_key": rule_id,
                        "rule_version": rule_ver,
                        "input_field_keys": list(decimal_vars.keys()),
                        "input_values": {k: str(v) for k, v in decimal_vars.items()},
                        "supporting_evidence_ids": list(set(used_ev)),
                        "result_status": "failed",
                        "explanation": f"Calculation error in {rule_id}: {exc}",
                        "failure_reason": str(exc),
                        "corrective_action": "Check input measurements.",
                        "executed_at": now_iso,
                    })

        elif rtype == "escalation_trigger":
            obs = latest_by_field.get(field_key)
            trigger_vals = {v.lower() for v in rule.get("allowed_values", [])}
            if not obs:
                results.append({
                    "rule_key": rule_id,
                    "rule_version": rule_ver,
                    "input_field_keys": [field_key],
                    "input_values": {},
                    "supporting_evidence_ids": [],
                    "result_status": "not_evaluated",
                    "explanation": f"Escalation check {rule_id} pending '{field_key}'.",
                    "failure_reason": None,
                    "corrective_action": None,
                    "executed_at": now_iso,
                })
            elif str(obs.get("normalized_value", "")).lower() in trigger_vals:
                results.append({
                    "rule_key": rule_id,
                    "rule_version": rule_ver,
                    "input_field_keys": [field_key],
                    "input_values": {field_key: obs.get("normalized_value")},
                    "supporting_evidence_ids": obs.get("source_evidence_ids", []),
                    "result_status": "requires_expert_review",
                    "explanation": f"Rule {rule_id} triggered expert review because '{field_key}' = '{obs.get('normalized_value')}'.",
                    "failure_reason": "Protocol escalation condition matched.",
                    "corrective_action": "Escalate dossier to qualified professional reviewer.",
                    "executed_at": now_iso,
                })
            else:
                results.append({
                    "rule_key": rule_id,
                    "rule_version": rule_ver,
                    "input_field_keys": [field_key],
                    "input_values": {field_key: obs.get("normalized_value")},
                    "supporting_evidence_ids": obs.get("source_evidence_ids", []),
                    "result_status": "passed",
                    "explanation": f"No automatic escalation triggered by '{field_key}' = '{obs.get('normalized_value')}'.",
                    "failure_reason": None,
                    "corrective_action": None,
                    "executed_at": now_iso,
                })

    # Compute documentation readiness (explicitly NOT a safety score)
    mandatory_fields = [f["id"] for s in protocol.get("steps", []) for f in s.get("fields", []) if f.get("required")]
    completed_fields = [fid for fid in mandatory_fields if fid in latest_by_field and latest_by_field[fid].get("normalized_value") not in (None, "")]
    passed_rules = sum(1 for r in results if r["result_status"] == "passed")
    failed_rules = sum(1 for r in results if r["result_status"] == "failed")
    blocking_conflicts = sum(1 for c in contradictions if c.get("status") in ("open", "awaiting_clarification") and c.get("severity") in ("blocking", "major"))

    readiness = {
        "assessment_type": "documentation_readiness_only",
        "mandatory_fields_completed": len(completed_fields),
        "mandatory_fields_total": len(mandatory_fields),
        "field_completion_ratio": round(len(completed_fields) / max(len(mandatory_fields), 1), 4),
        "rules_passed": passed_rules,
        "rules_total": len(results),
        "rules_failed": failed_rules,
        "blocking_contradictions": blocking_conflicts,
        "calculated_values": calculated_values,
        "ready_for_submission": len(completed_fields) == len(mandatory_fields) and blocking_conflicts == 0,
    }
    return results, readiness
