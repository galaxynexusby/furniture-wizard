# Cabinetmaking Dimensional Standards (LDSP 18 mm / HDF 4 mm)

Apply these defaults unless the client sketch or workshop explicitly specifies otherwise.

## 1. Sheet Stock & Cutting Allowances (PROraspil.by / Minsk Egger Standard)
- **Standard LDSP sheet**: `2800 × 2070 × 18 mm` (`5.796 m²`).
- **Perimeter trim (`trim_mm`)**: `10 mm` per edge → usable sheet area `2780 × 2050 mm`.
- **Saw kerf (`kerf_mm`)**: `4 mm` (Altendorf panel saw).
- **Minimum part dimension (`min_part_mm`)**: `70 mm`.
- **Edge-banding deduction (`subtract_edge_from_blank = true`)**:
  - `blank_X = finished_X - thickness(edge_Y1) - thickness(edge_Y2)`
  - `blank_Y = finished_Y - thickness(edge_X1) - thickness(edge_X2)`

## 2. Thick 36 mm Glued Panels (`18 + 18 mm`)
- Cut **two identical `18 mm` blanks** on the `18 mm` LDSP sheet (`gluing36: true`).
- Glue flat (`8.00 BYN/m²` billed once per glued face area), trim, then edge-band with **PVC `2/42`** (`12.00 BYN/m`, billed once along the finished glued perimeter).
- In SketchUp, model both `18 mm` layers as stacked `ComponentInstance`s (`layer_index: 1` with edge faces painted; `layer_index: 2` without duplicate edge painting) so OpenCutList counts both `18 mm` blanks without double-counting edge banding.

## 3. Inset vs Overlay Drawer & Door Clearances
- **Inset fronts (вкладные фасады)**:
  - Outer perimeter reveal: `2 mm` top, `2 mm` bottom, `2 mm` left/right.
  - Center reveal between adjacent fronts: `3–4 mm`.
  - Front setback behind carcass front plane: `2 mm` (`Y = 2..20` for `18 mm` front).
  - Center divider setback from front plane: `22 mm` (`2 mm` recess + `18 mm` front + `2 mm` clearance).
- **Overlay fronts (накладные фасады)**:
  - Subtract `3–4 mm` total from bay width per door/drawer so adjacent edges maintain a `3 mm` gap.

## 4. Ball-Bearing Telescopic Drawer Boxes (Full Extension)
- Standard 45 mm height ball-bearing slide thickness: `12.7 mm` → reserve **`13 mm` per side (`26 mm` total)** between bay inner walls and drawer box exterior.
  - `box_outer_width = bay_inner_width - 26 mm`
  - `box_inner_front_back_width = box_outer_width - 2 × board_thickness` (e.g., `497 - 36 = 461 mm` for 18 mm boards).
- Slide lengths come in `50 mm` steps (`250, 300, 350, 400, 450, 500 mm`). Choose the longest standard slide leaving `≥ 20 mm` rear clearance behind the box inside the carcass.
- For **inset fronts**, mount cabinet-side slides **`20 mm` recessed** from the carcass front edge (`18 mm` front + `2 mm` setback).
- **Handle screws**: when a handle bolts through both an `18 mm` front and an `18 mm` inner drawer box front (`36 mm` total), ALWAYS specify **`M4 × 40 mm`** screws instead of stock `M4 × 22 mm` screws.

## 5. Back Panels & Drawer Bottoms (`4 mm` HDF)
- **Inset rear HDF** (flush inside `4 mm` rear setback): `inner_width × inner_height`.
- **Surface-nailed rear HDF** (DIY-friendly): `(outer_width - 4) × (outer_height - 4)`.
- **Surface-nailed drawer bottom HDF**: `(box_outer_width - 2) × (box_depth - 2)` so edges never protrude.
