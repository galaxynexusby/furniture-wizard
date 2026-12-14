"""End-to-end test suite for furniture_bom toolkit, exporters, SKP cross-check, and skill assets."""

from __future__ import annotations

import copy
import csv
import json
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import openpyxl
import pytest
import yaml

from tools.furniture_bom.cutting import optimize_material_cutting, verify_cutting_plan
from tools.furniture_bom.generate_production_pack import run_production_pack
from tools.furniture_bom.pricing import build_order_estimate
from tools.furniture_bom.schema import load_spec, verify_3d_geometry

ROOT = Path(__file__).resolve().parents[3]
TV_SPEC = ROOT / "tv_stand_sketch" / "model_spec.json"
TV_PROD = ROOT / "tv_stand_sketch" / "production"
TV_AUDIT = (
    ROOT
    / "tv_stand_sketch"
    / "ocl_build"
    / "managed-evidence"
    / "ev_06_mxitem49_bb3810"
    / "audit.json"
)
SKILL_DIR = ROOT / ".agents" / "skills" / "furniture-sketchup-bom"
_OCL_CANDIDATES = sorted((ROOT / "tools" / "extensions").glob("ladb_opencutlist-*.rbz"))
OCL_RBZ = _OCL_CANDIDATES[-1] if _OCL_CANDIDATES else (ROOT / "tools" / "extensions" / "ladb_opencutlist-missing.rbz")


def test_tv_stand_3d_geometry_zero_collisions_and_exact_clearances() -> None:
    spec = load_spec(TV_SPEC)
    rep = verify_3d_geometry(spec)
    assert rep["ok"] is True, f"Geometry errors: {rep['errors']}"
    assert rep["errors"] == []
    assert rep["warnings"] == []
    assert rep["panel_count_3d"] == 25
    assert rep["hardware_count_3d"] == 18
    assert rep["body_span_mm"] == [1400.0, 400.0, 600.0]
    assert rep["total_span_mm"] == [1400.0, 422.0, 600.0]

    # Verify exact 13 mm telescopic slide clearance on BOTH sides of BOTH drawer boxes
    by_code = {p.code: p for p in spec.panels}
    d01_boxes = [
        pl.world_box_mm(by_code["D01"].length_x_mm, by_code["D01"].width_y_mm, by_code["D01"].thickness_z_mm)
        for pl in by_code["D01"].placements
    ]
    # Left bay inner walls: X=318..841; Right bay inner walls: X=859..1382
    left_box_xmin = min(b[0] for b in d01_boxes[:2])
    left_box_xmax = max(b[3] for b in d01_boxes[:2])
    right_box_xmin = min(b[0] for b in d01_boxes[2:])
    right_box_xmax = max(b[3] for b in d01_boxes[2:])

    assert left_box_xmin - 318.0 == pytest.approx(13.0)
    assert 841.0 - left_box_xmax == pytest.approx(13.0)
    assert right_box_xmin - 859.0 == pytest.approx(13.0)
    assert 1382.0 - right_box_xmax == pytest.approx(13.0)


def test_collision_detector_catches_overlapping_panels() -> None:
    spec = load_spec(TV_SPEC)
    bad = copy.deepcopy(spec)
    # Shift P07 shelf 10 mm left so it penetrates Left_Side_Layer2 (X=18..36)
    p07 = next(p for p in bad.panels if p.code == "P07")
    old_pl = p07.placements[0]
    from tools.furniture_bom.schema import Placement3D

    p07.placements[0] = Placement3D(
        instance_id=old_pl.instance_id,
        origin_mm=(26.0, old_pl.origin_mm[1], old_pl.origin_mm[2]),
        axes=old_pl.axes,
        layer_index=old_pl.layer_index,
        phase=old_pl.phase,
    )
    rep = verify_3d_geometry(bad)
    assert rep["ok"] is False
    assert any("3D collision" in e and "P07" in e for e in rep["errors"])


def test_edge_deductions_and_gluing36_billing() -> None:
    spec = load_spec(TV_SPEC)
    by_code = {p.code: p for p in spec.panels}

    # P01: 850x400 with 2/42 on x1, y1, y2 -> cut X = 850 - 2 - 2 = 846, cut Y = 400 - 2 = 398
    assert by_code["P01"].blank_cut_size_mm(True) == (846.0, 398.0)
    assert by_code["P01"].total_blank_layers == 2

    # F01: 528x360 with 2/22 all around -> cut X = 524, cut Y = 356
    assert by_code["F01"].blank_cut_size_mm(True) == (524.0, 356.0)

    mats = spec.materials_used()
    plans = {
        mid: optimize_material_cutting([p for p in spec.panels if p.material_id == mid], m, spec.workshop)
        for mid, m in mats.items()
    }
    est = build_order_estimate(spec, plans)
    oak_sum = next(m for m in est.materials if m.material.id == "egger_h1145_18")
    # Gluing area = 0.85*0.40 + 0.564*0.40 = 0.34 + 0.2256 = 0.5656 -> 0.57 m2 (billed ONCE per glued pair!)
    assert oak_sum.gluing_area_m2 == pytest.approx(0.57, abs=0.01)
    # 2/42 edge meters: P01(0.85+0.4+0.4=1.65) + P02(0.564+0.564+0.4=1.528) = 3.178 -> 3.18 m
    assert oak_sum.edge_meters_by_code["2/42"] == pytest.approx(3.18, abs=0.01)


def test_multi_heuristic_guillotine_improves_over_single_row_and_obeys_invariants() -> None:
    spec = load_spec(TV_SPEC)
    mats = spec.materials_used()
    for mid, m in mats.items():
        mpanels = [p for p in spec.panels if p.material_id == mid]
        plan = optimize_material_cutting(mpanels, m, spec.workshop)
        expected_blanks = sum(p.total_blank_layers for p in mpanels)
        verify_cutting_plan(plan, expected_blanks, spec.workshop)
        assert len(plan.sheets) == 1
        classic = next(c for c in plan.heuristic_comparisons if c["heuristic"] == "Classic_FFDH_SingleRow")
        assert plan.billed_width_last_sheet_mm <= float(classic["occupied_width_mm"])

    # Specifically verify sub-stacking saves strip width on white 18 mm (2 facades + 8 drawer box parts)
    w_panels = [p for p in spec.panels if p.material_id == "egger_w1000_18"]
    w_plan = optimize_material_cutting(w_panels, mats["egger_w1000_18"], spec.workshop)
    w_classic = next(c for c in w_plan.heuristic_comparisons if c["heuristic"] == "Classic_FFDH_SingleRow")
    assert w_plan.billed_width_last_sheet_mm < float(w_classic["occupied_width_mm"])


def test_production_pack_exports_round_trip(tmp_path: Path) -> None:
    summary = run_production_pack(TV_SPEC, tmp_path, audit_json=TV_AUDIT if TV_AUDIT.exists() else None)
    assert summary["ok"] is True

    # 1. PROraspil XLSX verification
    wb = openpyxl.load_workbook(tmp_path / "PROraspil_order_blank.xlsx")
    assert len(wb.sheetnames) == 4  # 2 LDSP blanks + Смета и раскрой + ХДФ и фурнитура
    assert "Смета и раскрой" in wb.sheetnames
    assert "ХДФ и фурнитура" in wb.sheetnames
    ws1 = wb.worksheets[0]
    assert ws1["A1"].value == "PROraspil.by"
    assert ws1["C12"].value == "X"
    assert ws1["G12"].value == "X1"
    assert ws1["B13"].value is not None

    # 2. OpenCutList CSV verification (UTF-8-BOM + semicolon + exact columns + 25 sheet layers)
    csv_bytes = (tmp_path / "opencutlist_parts.csv").read_bytes()
    assert csv_bytes.startswith(b"\xef\xbb\xbf")
    with (tmp_path / "opencutlist_parts.csv").open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    sheet_rows = [r for r in rows if r["material_type"] == "Sheet Good"]
    hw_rows = [r for r in rows if r["material_type"] == "Hardware"]
    assert sum(int(r["count"]) for r in sheet_rows) == 25
    assert len(hw_rows) == 9

    # 3. BAZIS-Raskroy XML verification (windows-1251 + CRLF + exact schema)
    xml_bytes = (tmp_path / "bazis_raskroy.xml").read_bytes()
    assert b"\r\n" in xml_bytes
    xml_text = xml_bytes.decode("cp1251")
    root = ET.fromstring(xml_text.replace("windows-1251", "utf-8"))
    assert root.tag == "PROJECT"
    assert root.attrib["version"] == "2"
    assert root.attrib["subver"] == "7"
    assert root.findtext("./MATERIALROOTNODE/COREBOARDMAT/QTY") == "3"
    assert root.findtext("./BOARDROOTNODE/SMPBOARDS/QTY") == "25"
    boards = root.findall("./BOARDROOTNODE/SMPBOARDS/BOARDSMP")
    assert len(boards) == 25
    # Verify grained oak boards carry TEXTUREANG=0 while white/HDF omit TEXTUREANG
    oak_boards = [b for b in boards if "H1145" in (b.findtext("./BOARDMATERIALCORE/NAME") or "")]
    white_boards = [b for b in boards if "W1000" in (b.findtext("./BOARDMATERIALCORE/NAME") or "")]
    assert len(oak_boards) == 12
    assert len(white_boards) == 10
    assert all(b.findtext("TEXTUREANG") == "0" for b in oak_boards)
    assert all(b.find("TEXTUREANG") is None for b in white_boards)

    # 4. SVG maps + HTML report with 25 stickers
    for mid in ("egger_h1145_18", "egger_w1000_18", "hdf_white_4"):
        svg_path = tmp_path / f"cutting_map_{mid}.svg"
        assert svg_path.exists()
        svg_root = ET.fromstring(svg_path.read_text(encoding="utf-8"))
        assert svg_root.tag.endswith("svg")
    html_text = (tmp_path / "cutting_report.html").read_text(encoding="utf-8")
    assert html_text.count('class="sticker"') == 25


def test_saved_production_verification_report_and_workspace_skill() -> None:
    # Verify actual generated verification_report.json in tv_stand_sketch/production/
    vrep = json.loads((TV_PROD / "verification_report.json").read_text(encoding="utf-8"))
    assert vrep["ok"] is True
    assert vrep["verification"]["checks"]["spec_3d_geometry"]["ok"] is True
    assert vrep["verification"]["checks"]["skp_audit"]["status"] == "pass"
    assert vrep["verification"]["checks"]["skp_live_bom_readback"]["status"] == "pass"

    # Verify workspace skill frontmatter & files
    skill_md = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    assert skill_md.startswith("---\n")
    fm = yaml.safe_load(skill_md.split("---", 2)[1])
    assert fm["name"] == "furniture-sketchup-bom"
    assert len(fm["description"]) > 40
    assert (SKILL_DIR / "references" / "cabinetmaking-standards.md").exists()
    assert (SKILL_DIR / "references" / "opencutlist-conventions.md").exists()
    assert (SKILL_DIR / "references" / "export-formats.md").exists()
    assert (SKILL_DIR / "examples" / "tv_stand_spec.example.json").exists()

    # Verify OpenCutList RBZ archive integrity
    assert OCL_RBZ.exists()
    with zipfile.ZipFile(OCL_RBZ, "r") as zf:
        names = set(zf.namelist())
        assert "ladb_opencutlist.rb" in names


def test_furniture_wizard_skill_and_python_ruby_catalog_parity() -> None:
    import re
    from tools.furniture_bom.catalog import SHEET_MATERIALS

    wizard_dir = ROOT / ".agents" / "skills" / "furniture-wizard"
    wizard_md = (wizard_dir / "SKILL.md").read_text(encoding="utf-8")
    assert wizard_md.startswith("---\n")
    fm = yaml.safe_load(wizard_md.split("---", 2)[1])
    assert fm["name"] == "furniture-wizard"
    assert len(fm["description"]) > 40
    assert "ask_question" in wizard_md
    assert (wizard_dir / "references" / "interview-questions.md").exists()

    assert "Dynamic Components" in wizard_md
    iq_text = (wizard_dir / "references" / "interview-questions.md").read_text(encoding="utf-8")
    assert "Динамические компоненты в SketchUp" in iq_text
    ocl_conv = (SKILL_DIR / "references" / "opencutlist-conventions.md").read_text(encoding="utf-8")
    assert "su_dynamiccomponents" in ocl_conv

    # Verify all PROraspil.by Egger decors + HDF exist in BOTH catalog.py AND furniture_spec_builder.rb
    assert len(SHEET_MATERIALS) >= 22
    rb_text = (ROOT / "tools" / "furniture_bom" / "sketchup_ruby" / "furniture_spec_builder.rb").read_text(
        encoding="utf-8"
    )
    rb_ids = set(re.findall(r"'(egger_[a-z0-9_]+|hdf_[a-z0-9_]+)'\s*=>", rb_text))
    assert rb_ids == set(SHEET_MATERIALS.keys())


def test_portable_kit_assets_and_no_hardcoded_machine_paths() -> None:
    # Ensure skills and tools stay machine-independent across PCs
    self_path = Path(__file__).resolve()
    scan_roots = [
        ROOT / ".agents" / "skills" / "furniture-wizard",
        ROOT / ".agents" / "skills" / "furniture-sketchup-bom",
        ROOT / "tools",
    ]
    forbidden = ("VibeCodingProjects", "C:\\Users\\matan", "C:/Users/matan")
    for base in scan_roots:
        for path in base.rglob("*"):
            if not path.is_file() or "__pycache__" in path.parts or path.resolve() == self_path:
                continue
            if path.suffix.lower() not in {".py", ".rb", ".md", ".ps1", ".json", ".toml"}:
                continue
            text = path.read_text(encoding="utf-8")
            for needle in forbidden:
                assert needle not in text, f"Hardcoded machine path {needle!r} found in {path}"

    # Verify packaging & one-click setup files exist and declare core dependencies
    req_text = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    for pkg in ("openpyxl", "pyyaml", "pytest"):
        assert pkg in req_text

    assert (ROOT / "pyproject.toml").exists()
    assert (ROOT / "README.md").exists()
    assert (ROOT / "README_SETUP.md").exists()
    assert (ROOT / ".gitignore").exists()
    assert (ROOT / ".gitattributes").exists()
    assert (ROOT / ".github" / "workflows" / "ci.yml").exists()
    assert (ROOT / ".github" / "workflows" / "upstream-sync.yml").exists()
    assert (ROOT / "tools" / "upstreams.json").exists()
    assert (ROOT / "tools" / "setup_new_pc.ps1").exists()
    assert (ROOT / "tools" / "sync_all.ps1").exists()
    assert (ROOT / "tools" / "register_sync_task.ps1").exists()
    assert (ROOT / "tools" / "pack_portable_kit.ps1").exists()
    assert "$UpdateAdai" in (ROOT / "tools" / "setup_new_pc.ps1").read_text(encoding="utf-8")


def test_raspil_catalog_sync_updates_python_and_ruby_cleanly(tmp_path: Path) -> None:
    from tools.furniture_bom.sync_upstreams import apply_raspil_catalog_sync

    py_copy = tmp_path / "catalog.py"
    rb_copy = tmp_path / "furniture_spec_builder.rb"
    py_copy.write_text((ROOT / "tools" / "furniture_bom" / "catalog.py").read_text(encoding="utf-8"), encoding="utf-8")
    rb_copy.write_text(
        (ROOT / "tools" / "furniture_bom" / "sketchup_ruby" / "furniture_spec_builder.rb").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    synthetic_ts = """
export const TARIFFS = {
  cut18: 1.05,
  curvedCut18: 1.5,
  edge1x22: 4.1,
  edge2x22: 6.0,
  edge2x42: 12.0,
  rounding: 10.0,
  gluing: 8.5,
  grooveDvp: 1.2,
  hingeHole35: 1.0,
} as const;

export const EGGER_DECORS = [
  {
    id: "w908-st2",
    code: "W908 ST2",
    name: "Белый базовый",
    pricePerM2: 26.5,
    saleMode: "strips",
    sheetLengthMm: 2800,
    sheetWidthMm: 2070,
    hasGrain: false,
    swatchPrimary: "#F6F7F8",
    swatchSecondary: "#E7ECEF",
  },
  {
    id: "h9999-st10",
    code: "H9999 ST10",
    name: "Дуб Тестовый",
    pricePerM2: 39.0,
    saleMode: "strips",
    sheetLengthMm: 2800,
    sheetWidthMm: 2070,
    hasGrain: true,
    swatchPrimary: "#AA8866",
    swatchSecondary: "#886644",
  },
];
"""
    changes = apply_raspil_catalog_sync(synthetic_ts, catalog_py_path=py_copy, builder_rb_path=rb_copy, dry_run=False)
    assert any("cut18" in c for c in changes)
    assert any("egger_w908_18" in c for c in changes)
    assert any("egger_h9999_18" in c for c in changes)

    py_out = py_copy.read_text(encoding="utf-8")
    rb_out = rb_copy.read_text(encoding="utf-8")
    assert '"egger_w908_18": _egger("egger_w908_18", "W908 ST2", "Белый базовый", 26.50,' in py_out
    assert '"egger_h9999_18": _egger("egger_h9999_18", "H9999 ST10", "Дуб Тестовый", 39.00, True,' in py_out
    assert "'egger_h9999_18' => { 'name' => 'Egger H9999 ST10 18mm', 'rgb' => [170, 136, 102]" in rb_out
    assert "'hdf_white_4'" in rb_out


    ocl_ps1 = (ROOT / "tools" / "extensions" / "install_opencutlist.ps1").read_text(encoding="utf-8")
    assert "$AllowMissingProfile" in ocl_ps1
    assert "SketchUp *" in ocl_ps1


