---
name: furniture-sketchup-bom
description: >-
  Use this skill when designing cabinet furniture (ЛДСП/МДФ/ХДФ: TV stands, cabinets,
  wardrobes, desks, shelves, kitchens) in SketchUp with OpenCutList-compatible components
  and generating a complete manufacturing package: PROraspil.by Excel order blank (.xlsx),
  OpenCutList CSV, BAZIS-Raskroy XML (windows-1251), multi-heuristic 2D guillotine cutting
  maps (SVG + printable HTML with labels), hardware BOM, and 3D collision/SKP verification.
---

# Furniture SketchUp + OpenCutList + Production BOM Workflow

Enforces a **Single Source of Truth (`model_spec.json`)** workflow so the editable 3D SketchUp
model (`.skp`), OpenCutList BOM, and workshop cutting/order documents never drift out of sync.

## Prerequisites & Workspace Tools

- For an **interactive guided intake interview** when a user drops a raw sketch without specifying materials, facade style, hardware, or output mode, activate [furniture-wizard](../furniture-wizard/SKILL.md) first!
- Managed SketchUp modeling skill (`professional-sketchup-modeling`) and live `adai-sketchup_sketchup` MCP.
- Reusable Python BOM/cutting/export toolkit: `tools/furniture_bom/`
- Reusable OpenCutList Ruby builder & extractor:
  - `tools/furniture_bom/sketchup_ruby/furniture_spec_builder.rb`
  - `tools/furniture_bom/sketchup_ruby/extract_active_model_bom.rb`
- OpenCutList v7.1.0 installer (optional for viewing BOM inside SketchUp GUI):
  `tools/extensions/install_opencutlist.ps1`

## Mandatory Workflow (Every Furniture Project)

### Step 1 — Derive Exact Cabinetmaking Spec (`model_spec.json`)
Create `<project_dir>/model_spec.json` following [tv_stand_spec.example.json](./examples/tv_stand_spec.example.json) and the dimensional rules in [cabinetmaking-standards.md](./references/cabinetmaking-standards.md):
- Standard board thickness `18 mm` (Egger LDSP `2800 × 2070 mm`) and `4 mm` HDF.
- Thick `36 mm` slabs MUST be modeled as **two `18 mm` glued layers** (`gluing36: true`, 2 placements) so sheets and OpenCutList count both 18 mm blanks while edge banding `2/42` and gluing area are billed once.
- Inset drawer fronts use `2 mm` perimeter reveals (`4 mm` center split) and `2 mm` front recess (`Y = 2..20`).
- Ball-bearing telescopic drawer boxes use **exact `26 mm` width clearance** (`13 mm` per side) from bay inner walls (`box_width = bay_inner_width - 26`).
- Every panel specifies exact edge codes (`none | 0.4/22 | 1/22 | 2/22 | 2/42`) on `x1, x2, y1, y2`.

### Step 2 — Pre-flight 3D Collision & Cutting Validation
Before launching SketchUp, run the Python generator to catch any 3D overlap, dimension mismatch, or sheet overflow in < 1 second:
```powershell
python -m tools.furniture_bom.generate_production_pack "<project_dir>\model_spec.json" --out "<project_dir>\production"
```
Fix any collision or warning before proceeding.

### Step 3 — Build OpenCutList-Ready `.skp` via Managed MCP
Follow [opencutlist-conventions.md](./references/opencutlist-conventions.md):
1. Call `sketchup_runtime(action="startup")` and `sketchup_project_begin(...)`.
2. In Ruby phase scripts, load `<workspace_root>/tools/furniture_bom/sketchup_ruby/furniture_spec_builder.rb` (using forward slashes for Ruby `load`) and build every panel via `FurnitureSpecBuilder` as a right-handed (`det = +1`) `Sketchup::ComponentInstance` in canonical local axes (`X` = grain length, `Y` = width, `Z` = thickness).
3. Paint edge faces with OpenCutList `TYPE_EDGE (4)` materials; assign `TYPE_SHEET_GOOD (2)` to panel instances; assign `TYPE_HARDWARE (5)` to hardware; isolate decorative shadow strips on tag `Visual_Only`.
4. Visually inspect every phase (`review_sheet`, `front`, `perspective`, `side`, `plan`, `underside`).
5. In the final `finish` phase, load `<workspace_root>/tools/furniture_bom/sketchup_ruby/extract_active_model_bom.rb` and run `FurnitureBOMExtractor.collect_instances(context['project_root'].entities)` so the sealed evidence JSON records live SketchUp component and OpenCutList material counts.
6. Save final `.skp` via `sketchup_project_finish`.

### Step 4 — Generate Verified Production Pack
Re-run the generator with both `--audit` and `--evidence` from the final SketchUp checkpoint so `verification_report.json` proves 1:1 agreement between `model_spec.json` and the live `.skp` file:
```powershell
python -m tools.furniture_bom.generate_production_pack `
  "<project_dir>\model_spec.json" `
  --out "<project_dir>\production" `
  --audit "<final_audit_json>" `
  --evidence "<final_evidence_json>"
```

### Step 5 — Verify All Outputs & Tests
Confirm `verification_report.json` reports `"ok": true` across `spec_3d_geometry`, `skp_audit`, and `skp_live_bom_readback`, and run the workspace test suite:
```powershell
python -m pytest tools/furniture_bom/tests/ -v
```
See [export-formats.md](./references/export-formats.md) for output file specifications.
