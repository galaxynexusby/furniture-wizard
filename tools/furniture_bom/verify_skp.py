"""Cross-verification of SketchUp audit.json / live evidence readback against model_spec.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from .schema import FurnitureSpec, verify_3d_geometry


def verify_against_skp_audit(
    spec: FurnitureSpec,
    audit_json_path: Optional[str | Path] = None,
    extracted_bom_path: Optional[str | Path] = None,
    evidence_json_path: Optional[str | Path] = None,
) -> Dict[str, Any]:
    geo_report = verify_3d_geometry(spec)
    checks: Dict[str, Any] = {
        "spec_3d_geometry": geo_report,
        "skp_audit": {"status": "not_run"},
        "skp_live_bom_readback": {"status": "not_run"},
        "skp_extracted_bom": {"status": "not_run"},
    }
    overall_ok = bool(geo_report["ok"])

    if audit_json_path is not None and Path(audit_json_path).exists():
        audit = json.loads(Path(audit_json_path).read_text(encoding="utf-8"))
        span_mm = audit.get("scale_diagnostics", {}).get("span_mm", [])
        expected = list(spec.overall_with_hardware_mm)
        audit_errors: List[str] = []
        if len(span_mm) == 3:
            for axis, got, exp in zip(("X", "Y", "Z"), span_mm, expected):
                if abs(float(got) - float(exp)) > 1.0:
                    audit_errors.append(
                        f"SKP audit span {axis}={got} mm != spec {exp} mm"
                    )
        else:
            audit_errors.append("Missing scale_diagnostics.span_mm in audit.json")

        comp_count = int(audit.get("root", {}).get("counts", {}).get("component_instances", 0))
        expected_panel_instances = sum(p.total_blank_layers for p in spec.panels)
        if comp_count < expected_panel_instances:
            audit_errors.append(
                f"SKP has {comp_count} component_instances, expected >= {expected_panel_instances} "
                f"(OpenCutList requires ComponentInstance for every panel)"
            )

        checks["skp_audit"] = {
            "status": "pass" if not audit_errors else "fail",
            "audit_path": str(audit_json_path),
            "skp_span_mm": span_mm,
            "expected_span_mm": expected,
            "component_instances": comp_count,
            "expected_min_component_instances": expected_panel_instances,
            "errors": audit_errors,
        }
        if audit_errors:
            overall_ok = False

    if evidence_json_path is not None and Path(evidence_json_path).exists():
        ev = json.loads(Path(evidence_json_path).read_text(encoding="utf-8"))
        br = ev.get("build_result", {}).get("build_result", {})
        ev_errors: List[str] = []
        counts_by_code = br.get("panel_counts_by_code", {})
        if not counts_by_code:
            ev_errors.append("No panel_counts_by_code in live SketchUp evidence build_result")
        else:
            for p in spec.panels:
                got = int(counts_by_code.get(p.code, 0))
                if got != p.total_blank_layers:
                    ev_errors.append(
                        f"Live SKP panel {p.code}: got {got}, expected {p.total_blank_layers}"
                    )
        ocl_mats = br.get("ocl_materials", {})
        expected_sheet_mats = len(spec.materials_used())
        if int(ocl_mats.get("sheet_good", 0)) < expected_sheet_mats:
            ev_errors.append(
                f"Live SKP has {ocl_mats.get('sheet_good', 0)} OpenCutList Sheet Good materials, "
                f"expected >= {expected_sheet_mats}"
            )
        if int(ocl_mats.get("edge", 0)) < 1:
            ev_errors.append("Live SKP has 0 OpenCutList Edge materials")

        checks["skp_live_bom_readback"] = {
            "status": "pass" if not ev_errors else "fail",
            "evidence_path": str(evidence_json_path),
            "panel_component_instances": br.get("panel_component_instances"),
            "hardware_component_instances": br.get("hardware_component_instances"),
            "panel_counts_by_code": counts_by_code,
            "ocl_materials": ocl_mats,
            "errors": ev_errors,
        }
        if ev_errors:
            overall_ok = False

    if extracted_bom_path is not None and Path(extracted_bom_path).exists():
        ext = json.loads(Path(extracted_bom_path).read_text(encoding="utf-8"))
        ext_errors: List[str] = []
        ext_by_code: Dict[str, int] = {}
        for row in ext.get("panels", []):
            code = str(row["code"])
            ext_by_code[code] = ext_by_code.get(code, 0) + int(row.get("qty", 1))
        for p in spec.panels:
            got_q = ext_by_code.get(p.code, 0)
            if got_q != p.total_blank_layers:
                ext_errors.append(
                    f"Extracted BOM {p.code}: got {got_q} layers, expected {p.total_blank_layers}"
                )
        checks["skp_extracted_bom"] = {
            "status": "pass" if not ext_errors else "fail",
            "path": str(extracted_bom_path),
            "errors": ext_errors,
        }
        if ext_errors:
            overall_ok = False

    return {"ok": overall_ok, "checks": checks}
