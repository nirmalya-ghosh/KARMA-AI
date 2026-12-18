from __future__ import annotations

import csv
import io
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from common import sha256_json, utc_now_iso


def build_dossier_payload(
    *,
    dossier_id: str,
    version_number: int,
    task: dict[str, Any],
    protocol: dict[str, Any],
    evidence_items: list[dict[str, Any]],
    observations: list[dict[str, Any]],
    validation_results: list[dict[str, Any]],
    readiness: dict[str, Any],
    contradictions: list[dict[str, Any]],
    clarifications: list[dict[str, Any]],
    escalations: list[dict[str, Any]],
    reviews: list[dict[str, Any]],
    audit_events: list[dict[str, Any]],
    worker_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble the 24-section structured Task-Completion Quality Dossier strictly from persisted state."""
    generated_at = utc_now_iso()

    active_obs = [o for o in observations if o.get("extraction_status") in ("confirmed", "candidate")]
    superseded_obs = [o for o in observations if o.get("extraction_status") == "superseded"]

    evidence_manifest = [
        {
            "evidence_id": e["id"],
            "step_key": e.get("step_key"),
            "source_type": e["source_type"],
            "mime_type": e["mime_type"],
            "file_size_bytes": e["file_size_bytes"],
            "content_hash": e["content_hash"],
            "perceptual_hash": e.get("perceptual_hash"),
            "processing_status": e["processing_status"],
            "captured_at": e.get("captured_at"),
        }
        for e in evidence_items
    ]
    manifest_hash = sha256_json(evidence_manifest)

    missing_fields = [
        f["id"]
        for s in protocol.get("steps", [])
        for f in s.get("fields", [])
        if f.get("required") and f["id"] not in {o["field_key"] for o in active_obs}
    ]
    unreadable_evidence = [e for e in evidence_items if e.get("processing_status") == "quality_rejected"]

    checklist_results = []
    for step in sorted(protocol.get("steps", []), key=lambda s: s.get("step_order", 0)):
        step_obs = [o for o in active_obs if any(f["id"] == o["field_key"] for f in step.get("fields", []))]
        step_ev = [e for e in evidence_items if e.get("step_key") == step["id"]]
        checklist_results.append({
            "step_id": step["id"],
            "title": step["title"],
            "required": step.get("required", True),
            "captured_fields": len(step_obs),
            "total_fields": len(step.get("fields", [])),
            "evidence_count": len([e for e in step_ev if e.get("processing_status") != "quality_rejected"]),
            "status": "complete" if len(step_obs) >= len([f for f in step.get("fields", []) if f.get("required")]) else "incomplete",
        })

    # Executive summary strictly grounded in counts (never fabricates safety claims)
    open_conflicts = [c for c in contradictions if c.get("status") in ("open", "awaiting_clarification")]
    exec_summary = (
        f"Documentation status: {task['lifecycle_state']}. "
        f"{readiness.get('mandatory_fields_completed', 0)}/{readiness.get('mandatory_fields_total', 0)} mandatory fields recorded; "
        f"{len(evidence_items)} evidence item(s) captured; "
        f"{len(open_conflicts)} unresolved contradiction(s); "
        f"{len(escalations)} professional escalation(s). "
        "This dossier summarizes evidence quality and protocol compliance only and does not certify professional safety."
    )

    payload: dict[str, Any] = {
        "1_dossier_id": dossier_id,
        "2_task_id": task["id"],
        "3_protocol": {
            "protocol_id": protocol["protocol_id"],
            "version": protocol["version"],
            "title": protocol["title"],
            "source_type": protocol.get("source_type", "synthetic"),
        },
        "4_task_metadata": {
            "task_code": task["task_code"],
            "title": task["title"],
            "description": task.get("description"),
            "version_number": version_number,
        },
        "5_worker_information": worker_info or {"note": "Redacted or restricted"},
        "6_task_completion_status": task["lifecycle_state"],
        "7_executive_documentation_summary": exec_summary,
        "8_checklist_results": checklist_results,
        "9_required_observations": [
            {
                "observation_id": o["id"],
                "field_key": o["field_key"],
                "raw_value": o.get("raw_value"),
                "normalized_value": o.get("normalized_value"),
                "unit": o.get("unit"),
                "origin": o["observation_origin"],
                "status": o["extraction_status"],
                "evidence_ids": o.get("source_evidence_ids", []),
            }
            for o in active_obs
        ],
        "10_extracted_field_values": {o["field_key"]: o.get("normalized_value") for o in active_obs},
        "11_supporting_evidence_references": evidence_manifest,
        "12_validation_results": validation_results,
        "13_supplied_calculations": readiness.get("calculated_values", {}),
        "14_contradictions": contradictions,
        "15_missing_information": missing_fields,
        "16_unreadable_evidence": [
            {"evidence_id": e["id"], "issues": e.get("quality_indicators", {}).get("issues", [])}
            for e in unreadable_evidence
        ],
        "17_clarification_history": {
            "requests": clarifications,
            "superseded_observations": superseded_obs,
        },
        "18_confidence_and_uncertainty": {
            "readiness": readiness,
            "observation_confidence_methods": [
                {
                    "field_key": o["field_key"],
                    "confidence": o.get("confidence"),
                    "confidence_method": o.get("confidence_method", "unavailable"),
                }
                for o in active_obs
            ],
        },
        "19_escalation_requirements": escalations,
        "20_reviewer_notes": reviews,
        "21_audit_summary": {
            "total_events": len(audit_events),
            "latest_event_hash": audit_events[-1]["event_hash"] if audit_events else None,
        },
        "22_evidence_appendix": {
            "evidence_manifest_hash": manifest_hash,
            "integrity_note": "SHA-256 hashes verify byte-level integrity since capture and do not independently establish physical truth.",
        },
        "23_report_generation_timestamp": generated_at,
        "24_applicable_limitations": [
            f"Protocol source_type: {protocol.get('source_type', 'synthetic')}.",
            "KARMA AI assesses documentation completeness and evidence consistency only; it does not make professional safety, medical, engineering, legal, or financial decisions.",
        ],
    }

    content_hash = sha256_json(payload)
    return {
        "dossier_payload": payload,
        "content_hash": content_hash,
        "evidence_manifest": evidence_manifest,
        "evidence_manifest_hash": manifest_hash,
        "generated_at": generated_at,
    }


def export_dossier_csv(dossier_payload: dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Section", "Key", "Value", "Status", "Evidence_IDs"])

    for obs in dossier_payload.get("9_required_observations", []):
        writer.writerow([
            "observation",
            obs["field_key"],
            f"{obs.get('normalized_value') or ''} {obs.get('unit') or ''}".strip(),
            obs["status"],
            ";".join(obs.get("evidence_ids", [])),
        ])
    for vr in dossier_payload.get("12_validation_results", []):
        writer.writerow([
            "validation",
            vr["rule_key"],
            vr["explanation"],
            vr["result_status"],
            ";".join(vr.get("supporting_evidence_ids", [])),
        ])
    for c in dossier_payload.get("14_contradictions", []):
        writer.writerow([
            "contradiction",
            c["field_key"],
            c["description"],
            f"{c['severity']}:{c['status']}",
            "",
        ])
    return buf.getvalue()


def render_dossier_pdf(dossier_payload: dict[str, Any], content_hash: str) -> bytes:
    """Generate an accessible enterprise PDF dossier using ReportLab (zero unauthorized EY branding)."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        title=f"KARMA AI Dossier {dossier_payload['1_dossier_id']}",
        author="KARMA AI Reporting Engine",
    )
    styles = getSampleStyleSheet()
    elements: list[Any] = []

    proto = dossier_payload["3_protocol"]
    is_synthetic = proto.get("source_type") == "synthetic"

    elements.append(Paragraph("<b>KARMA AI — Task-Completion Quality Dossier</b>", styles["Title"]))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph("<i>Knowledge-Assisted Reality and Multimodal Assessment</i>", styles["Normal"]))
    elements.append(Spacer(1, 12))

    if is_synthetic:
        elements.append(
            Paragraph(
                "<b>NOTICE (SYNTHETIC DEMO PROTOCOL):</b> This dossier was generated using a clearly labeled synthetic demonstration protocol, not an official organizer-issued EY task pack.",
                styles["BodyText"],
            )
        )
        elements.append(Spacer(1, 10))

    meta_rows = [
        ["Dossier ID", dossier_payload["1_dossier_id"]],
        ["Task Code / ID", f"{dossier_payload['4_task_metadata']['task_code']} ({dossier_payload['2_task_id']})"],
        ["Protocol", f"{proto['title']} ({proto['protocol_id']} v{proto['version']}, {proto['source_type']})"],
        ["Lifecycle Status", dossier_payload["6_task_completion_status"]],
        ["Generated At (UTC)", dossier_payload["23_report_generation_timestamp"]],
        ["Content SHA-256", content_hash[:32] + "..."],
        ["Manifest SHA-256", dossier_payload["22_evidence_appendix"]["evidence_manifest_hash"][:32] + "..."],
    ]
    meta_table = Table(meta_rows, colWidths=[140, 340])
    meta_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F0F4F8")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCE4EC")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    elements.append(meta_table)
    elements.append(Spacer(1, 14))

    elements.append(Paragraph("<b>Executive Documentation Summary</b>", styles["Heading2"]))
    elements.append(Paragraph(dossier_payload["7_executive_documentation_summary"], styles["BodyText"]))
    elements.append(Spacer(1, 12))

    # Observations table
    elements.append(Paragraph("<b>Captured & Grounded Observations</b>", styles["Heading2"]))
    obs_rows = [["Field", "Value", "Origin", "Status", "Evidence Count"]]
    for o in dossier_payload.get("9_required_observations", []):
        obs_rows.append([
            o["field_key"],
            f"{o.get('normalized_value') or ''} {o.get('unit') or ''}".strip(),
            o["origin"],
            o["status"],
            str(len(o.get("evidence_ids", []))),
        ])
    if len(obs_rows) == 1:
        obs_rows.append(["(None)", "-", "-", "-", "0"])
    obs_table = Table(obs_rows, colWidths=[115, 115, 95, 75, 80])
    obs_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0D1520")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCE4EC")),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
    ]))
    elements.append(obs_table)
    elements.append(Spacer(1, 12))

    # Validation summary
    elements.append(Paragraph("<b>Deterministic Validation Results</b>", styles["Heading2"]))
    val_rows = [["Rule", "Status", "Explanation"]]
    for vr in dossier_payload.get("12_validation_results", []):
        val_rows.append([vr["rule_key"], vr["result_status"], vr["explanation"][:110]])
    if len(val_rows) == 1:
        val_rows.append(["(None)", "-", "Validation not yet executed"])
    val_table = Table(val_rows, colWidths=[80, 110, 290])
    val_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0D1520")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCE4EC")),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
    ]))
    elements.append(val_table)
    elements.append(Spacer(1, 12))

    # Unresolved issues & escalations
    elements.append(Paragraph("<b>Unresolved Contradictions, Missing Items & Escalations</b>", styles["Heading2"]))
    missing = dossier_payload.get("15_missing_information", [])
    conflicts = dossier_payload.get("14_contradictions", [])
    escs = dossier_payload.get("19_escalation_requirements", [])
    elements.append(Paragraph(f"Missing mandatory fields: {', '.join(missing) if missing else 'None'}", styles["BodyText"]))
    elements.append(Paragraph(f"Contradictions recorded: {len(conflicts)}", styles["BodyText"]))
    elements.append(Paragraph(f"Professional escalations: {len(escs)}", styles["BodyText"]))
    elements.append(Spacer(1, 12))

    elements.append(Paragraph("<b>Limitations & Responsibility Disclaimer</b>", styles["Heading2"]))
    for lim in dossier_payload.get("24_applicable_limitations", []):
        elements.append(Paragraph(f"• {lim}", styles["BodyText"]))
    elements.append(Paragraph(f"• {dossier_payload['22_evidence_appendix']['integrity_note']}", styles["BodyText"]))

    doc.build(elements)
    return buffer.getvalue()
