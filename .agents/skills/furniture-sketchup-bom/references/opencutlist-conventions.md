# OpenCutList Conventions for SketchUp Models

Rules enforced by `tools/furniture_bom/sketchup_ruby/furniture_spec_builder.rb` so generated `.skp` models work out-of-the-box in **OpenCutList v7.x**.

## 1. Component-First Modeling & Local Axes
- Every cuttable board MUST be a `Sketchup::ComponentInstance` (never raw geometry or ungrouped faces).
- Canonical local definition axes:
  - **Local `X` (`0..length_x_mm`)**: grain direction (length).
  - **Local `Y` (`0..width_y_mm`)**: across grain (width).
  - **Local `Z` (`0..thickness_z_mm`)**: board thickness (`18 mm` or `4 mm`).
- All world transformations MUST be strictly right-handed (`det = +1`, pure rotation + translation, zero mirroring) via `FurnitureSpecBuilder.build_rhs_transform` so face normals never invert.

## 2. Native `ladb_opencutlist` Material Attributes
Stored in SketchUp attribute dictionary `'ladb_opencutlist'` on each `Sketchup::Material`:

| Role | `type` | Required Keys |
| :--- | :---: | :--- |
| Sheet Good (ЛДСП / ХДФ) | `2` | `std_thicknesses` (`"18mm"` / `"4mm"`), `std_sizes` (`"2800mm x 2070mm"`), `grained` (`true`/`false`), `length_increase` (`"0mm"`), `width_increase` (`"0mm"`), `edge_decremented` (`false`) |
| Edge Banding (ПВХ) | `4` | `thickness` (`"2mm"` / `"1mm"` / `"0.4mm"`), `std_widths` (`"22mm"` / `"42mm"`), `std_lengths` (`"75m"`), `edge_decremented` (`true`) |
| Hardware (Фурнитура) | `5` | `type = 5` |

## 3. Edge Face Painting
- Assign the **Sheet Good** material to the panel `ComponentInstance` (`instance.material = sheet_mat`).
- Inside the component definition, paint ONLY the narrow perimeter edge faces that receive edge banding using an **Edge (`type = 4`)** material:
  - Normal `-Y` (`y = 0`) → `edges.x1`
  - Normal `+Y` (`y = W`) → `edges.x2`
  - Normal `-X` (`x = 0`) → `edges.y1`
  - Normal `+X` (`x = L`) → `edges.y2`

## 4. Tag / Layer Hygiene
- `Furniture_Panels` — all cuttable sheet goods (LDSP, MDF, HDF).
- `Furniture_Hardware` — handles, slides, pins, brackets (`TYPE_HARDWARE`).
- `Visual_Only` — decorative render aids (e.g., shadow-gap reveal strips) that MUST be hidden/excluded before running OpenCutList.

## 5. Dual Metadata for Automated Readback
Every panel definition and instance also stores `'furniture_bom'` attributes (`code`, `name`, `role`, `material_id`, `length_x_mm`, `width_y_mm`, `thickness_z_mm`, `gluing36`, `edge_x1..y2`, `instance_id`, `layer_index`), read back cleanly by `tools/furniture_bom/sketchup_ruby/extract_active_model_bom.rb`.

## 6. Dynamic Components (`su_dynamiccomponents`) + OpenCutList Compatibility
When interactive doors/drawers are requested in SketchUp:
- **Wrapper assemblies without `furniture_bom.code`**:
  - Wrap each **door** (`F01`/`F02` panel + its `H03` handle) in a dedicated parent `ComponentDefinition` (`Wardrobe_DC_Door_*`) whose local origin `(0, 0, 0)` sits at the **hinge pivot edge** (`+90°` or `-90°` around `+Z` so it swings outward toward `-Y`).
  - Wrap each **drawer** (`F03` front + `H03` handle + `D01`/`D02` box + `B02` HDF bottom) in a shared `ComponentDefinition` (`Wardrobe_DC_Drawer`) so the entire drawer slides together along `-Y`.
  - Keep `furniture_bom` attributes and `ladb_opencutlist` materials on the **leaf board `ComponentInstance`s** inside the wrapper; `FurnitureBOMExtractor` and OpenCutList recurse cleanly through the wrapper without double-counting.
  - Omit floating `Visual_Only` gap reveal strips when dynamic opening is enabled.
- **Required `dynamic_attributes` keys on wrapper `ComponentDefinition`**:
  - Set `_formatversion = 1.0`, `_hasbehaviors = 1.0`, `_has_movetool_behaviors = 1.0`, `_lengthunits = 'CENTIMETERS'`.
  - Drive motion via `openness` (`0.0..100.0`, `_openness_access = 'TEXTBOX'`, `onclick = 'ANIMATESLOW("openness",0,100)'`):
    - **Doors**: `rotz = 0.0`, `_rotz_units = 'DEGREES'`, `_rotz_formula = "(openness/100)*(#{angle_deg})"`.
    - **Drawers**: `y = 0.0`, `_y_units = 'CENTIMETERS'`, `_y_formula = "-(openness/100)*#{slide_cm}"` (e.g., `45` for `450 mm`).
  - Initialize `openness = 0.0` (and `y = 0.0` or `rotz = 0.0`) on each placed wrapper instance so instances animate independently while closed bounds match `model_spec.json`.
