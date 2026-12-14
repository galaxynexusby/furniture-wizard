"""CLI to validate a furniture_spec v1 JSON and emit the full production package."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict

from .cutting import CuttingPlan, optimize_material_cutting
from .exporters import (
    export_bazis_raskroy_xml,
    export_cutting_maps_and_html,
    export_opencutlist_csv,
    export_proraspil_xlsx,
    export_specification_md,
)
from .pricing import build_order_estimate
from .schema import load_spec
from .verify_skp import verify_against_skp_audit


def run_production_pack(
    spec_path: str | Path,
    out_dir: str | Path,
    audit_json: str | Path | None = None,
    extracted_bom: str | Path | None = None,
    evidence_json: str | Path | None = None,
) -> Dict[str, object]:
    spec_path = Path(spec_path).resolve()
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    spec = load_spec(spec_path)
    verification = verify_against_skp_audit(spec, audit_json, extracted_bom, evidence_json)
    if not verification["checks"]["spec_3d_geometry"]["ok"]:
        raise RuntimeError(
            "3D geometry validation failed:\n"
            + "\n".join(verification["checks"]["spec_3d_geometry"]["errors"])
        )

    mats = spec.materials_used()
    plans: Dict[str, CuttingPlan] = {}
    for mat_id, mat_spec in mats.items():
        mat_panels = [p for p in spec.panels if p.material_id == mat_id]
        plans[mat_id] = optimize_material_cutting(mat_panels, mat_spec, spec.workshop)

    estimate = build_order_estimate(spec, plans)

    xlsx_path = export_proraspil_xlsx(spec, estimate, out_dir / "PROraspil_order_blank.xlsx")
    csv_path = export_opencutlist_csv(spec, out_dir / "opencutlist_parts.csv")
    xml_path = export_bazis_raskroy_xml(spec, out_dir / "bazis_raskroy.xml")
    md_path = export_specification_md(spec, estimate, out_dir / "specification.md")
    map_paths = export_cutting_maps_and_html(spec, estimate, out_dir)

    summary = {
        "ok": verification["ok"],
        "project_id": spec.project_id,
        "title": spec.title,
        "spec_path": str(spec_path),
        "output_dir": str(out_dir),
        "verification": verification,
        "totals_byn": {
            "sheets_and_services": estimate.sheets_and_services_total_byn,
            "hardware_estimate": estimate.hardware_total_byn,
            "grand_total": estimate.grand_total_byn,
        },
        "materials": [
            {
                "material_id": m.material.id,
                "code": m.material.code,
                "name": m.material.name,
                "sheets": len(m.plan.sheets),
                "total_blanks": m.plan.total_blanks,
                "heuristic": m.plan.heuristic_name,
                "occupied_width_mm": m.plan.billed_width_last_sheet_mm,
                "billed_area_m2": m.billed_area_m2,
                "cut_meters": m.straight_cut_m,
                "efficiency_pct": m.plan.efficiency_pct,
                "subtotal_byn": m.subtotal_byn,
            }
            for m in estimate.materials
        ],
        "files": {
            "proraspil_xlsx": str(xlsx_path),
            "opencutlist_csv": str(csv_path),
            "bazis_raskroy_xml": str(xml_path),
            "specification_md": str(md_path),
            **{k: str(v) for k, v in map_paths.items()},
        },
    }

    report_path = out_dir / "verification_report.json"
    report_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    summary["files"]["verification_report"] = str(report_path)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate furniture BOM, PROraspil.by XLSX, OpenCutList CSV, BAZIS-Raskroy XML, and SVG/HTML cutting maps."
    )
    parser.add_argument("spec", help="Path to furniture_spec v1 JSON file")
    parser.add_argument("--out", required=True, help="Output production directory")
    parser.add_argument("--audit", default=None, help="Optional SketchUp audit.json for 3D cross-verification")
    parser.add_argument("--extracted-bom", default=None, help="Optional active_bom.json extracted from SketchUp")
    parser.add_argument("--evidence", default=None, help="Optional managed MCP evidence JSON with live BOM readback")
    args = parser.parse_args(argv)

    summary = run_production_pack(args.spec, args.out, args.audit, args.extracted_bom, args.evidence)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
