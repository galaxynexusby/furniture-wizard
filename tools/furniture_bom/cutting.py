"""Multi-heuristic 2D guillotine sheet cutting optimizer with sub-strip stacking.

Inspired by free-cut-list-optimizer and PROraspil.by strip-billing rules:
- Enforces strict 2-stage / 3-stage guillotine cuts (panel saw / Altendorf compatible).
- Supports 2-level vertical sub-stacking inside horizontal strips (e.g., two 195 mm drawer
  parts stacked vertically inside one 400 mm strip with exact kerf separation).
- Enforces saw kerf (default 4 mm), perimeter sheet trim (default 10 mm), grain locking,
  and edge-banding thickness deduction.
- Runs multiple sorting & packing heuristics and selects the best feasible layout by
  (sheets_count, billed_strip_width_mm, cut_lines_meters).
- Strictly verifies every generated layout (zero overlaps, kerf, trim, bounds, grain).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

from .catalog import SheetMaterialSpec
from .schema import EdgeAssignment, PanelDef, WorkshopSettings


@dataclass(frozen=True)
class BlankRequest:
    panel_code: str
    panel_name: str
    material_id: str
    instance_label: str
    finished_x_mm: float
    finished_y_mm: float
    cut_x_mm: float
    cut_y_mm: float
    edges: EdgeAssignment
    is_gluing_second_layer: bool = False


@dataclass
class PlacedBlank:
    panel_code: str
    panel_name: str
    instance_label: str
    sheet_index: int
    strip_index: int
    x_mm: float
    y_mm: float
    placed_len_mm: float  # along sheet X (2800 mm)
    placed_wid_mm: float  # along sheet Y (2070 mm)
    finished_x_mm: float
    finished_y_mm: float
    rotated: bool
    edges: EdgeAssignment
    is_gluing_second_layer: bool = False


@dataclass
class StripColumn:
    """A vertical stack of 1 or more blanks inside a horizontal strip (3-stage guillotine)."""

    x_start_mm: float
    width_x_mm: float
    used_y_mm: float = 0.0
    blanks: List[PlacedBlank] = field(default_factory=list)


@dataclass
class HorizontalStrip:
    strip_index: int
    y_start_mm: float
    height_y_mm: float
    used_x_mm: float = 0.0
    columns: List[StripColumn] = field(default_factory=list)

    @property
    def blanks(self) -> List[PlacedBlank]:
        return [b for col in self.columns for b in col.blanks]


@dataclass
class SheetLayout:
    sheet_index: int
    material: SheetMaterialSpec
    trim_mm: float
    kerf_mm: float
    strips: List[HorizontalStrip] = field(default_factory=list)
    occupied_width_mm: float = 0.0
    cut_lines_meters: float = 0.0
    parts_area_m2: float = 0.0

    @property
    def usable_length_mm(self) -> float:
        return self.material.sheet_length_mm - 2.0 * self.trim_mm

    @property
    def usable_width_mm(self) -> float:
        return self.material.sheet_width_mm - 2.0 * self.trim_mm

    @property
    def blanks(self) -> List[PlacedBlank]:
        return [b for s in self.strips for b in s.blanks]


@dataclass
class CuttingPlan:
    material: SheetMaterialSpec
    heuristic_name: str
    sheets: List[SheetLayout]
    total_blanks: int
    net_parts_area_m2: float
    total_cut_meters: float
    billed_width_last_sheet_mm: float
    efficiency_pct: float
    heuristic_comparisons: List[Dict[str, object]] = field(default_factory=list)


def expand_panel_blanks(
    panels: List[PanelDef], workshop: WorkshopSettings
) -> List[BlankRequest]:
    blanks: List[BlankRequest] = []
    for p in panels:
        bx, by = p.blank_cut_size_mm(workshop.subtract_edge_from_blank)
        for i in range(p.qty):
            suffix = f".{i + 1}" if p.qty > 1 else ""
            blanks.append(
                BlankRequest(
                    panel_code=p.code,
                    panel_name=p.name,
                    material_id=p.material_id,
                    instance_label=f"{p.code}{suffix}" + (" (слой 1)" if p.gluing36 else ""),
                    finished_x_mm=p.length_x_mm,
                    finished_y_mm=p.width_y_mm,
                    cut_x_mm=bx,
                    cut_y_mm=by,
                    edges=p.edges,
                    is_gluing_second_layer=False,
                )
            )
            if p.gluing36:
                blanks.append(
                    BlankRequest(
                        panel_code=p.code,
                        panel_name=p.name,
                        material_id=p.material_id,
                        instance_label=f"{p.code}{suffix} (слой 2)",
                        finished_x_mm=p.length_x_mm,
                        finished_y_mm=p.width_y_mm,
                        cut_x_mm=bx,
                        cut_y_mm=by,
                        edges=p.edges,
                        is_gluing_second_layer=True,
                    )
                )
    return blanks


def _orient_options(
    req: BlankRequest,
    usable_len: float,
    usable_wid: float,
    can_rotate: bool,
    orient_mode: str,
) -> List[Tuple[float, float, bool]]:
    opts: List[Tuple[float, float, bool]] = []
    if req.cut_x_mm <= usable_len and req.cut_y_mm <= usable_wid:
        opts.append((req.cut_x_mm, req.cut_y_mm, False))
    if can_rotate and abs(req.cut_x_mm - req.cut_y_mm) > 0.01:
        if req.cut_y_mm <= usable_len and req.cut_x_mm <= usable_wid:
            opts.append((req.cut_y_mm, req.cut_x_mm, True))
    if len(opts) == 2:
        if orient_mode == "long_x":
            opts.sort(key=lambda o: (-o[0], o[1]))
        elif orient_mode == "tall_y":
            opts.sort(key=lambda o: (-o[1], o[0]))
        else:
            opts.sort(key=lambda o: (o[1], -o[0]))
    return opts


def _finalize_sheets(sheets: List[SheetLayout], kerf_mm: float, trim_mm: float) -> None:
    for sheet in sheets:
        if not sheet.strips:
            sheet.occupied_width_mm = 0.0
            sheet.cut_lines_meters = 0.0
            sheet.parts_area_m2 = 0.0
            continue

        last_strip = sheet.strips[-1]
        raw_occ = min(
            float(sheet.material.sheet_width_mm),
            round(last_strip.y_start_mm + last_strip.height_y_mm + trim_mm, 1),
        )
        sheet.occupied_width_mm = raw_occ

        cut_mm = 0.0
        # 1) Perimeter trim cuts
        if trim_mm > 0:
            cut_mm += sheet.material.sheet_length_mm + raw_occ * 2.0
        # 2) Rip cuts dividing horizontal strips across sheet length
        cut_mm += len(sheet.strips) * sheet.material.sheet_length_mm
        # 3) Crosscuts separating columns inside each strip + sub-cuts inside multi-row columns
        for strip in sheet.strips:
            cut_mm += len(strip.columns) * strip.height_y_mm
            for col in strip.columns:
                if len(col.blanks) > 1:
                    # Horizontal cuts between stacked blanks in the column
                    cut_mm += (len(col.blanks) - 1) * col.width_x_mm
                for b in col.blanks:
                    if b.placed_len_mm < col.width_x_mm - 0.05:
                        cut_mm += b.placed_wid_mm
                if col.used_y_mm < strip.height_y_mm - 0.05:
                    cut_mm += col.width_x_mm

        sheet.cut_lines_meters = round(cut_mm / 1000.0, 2)
        sheet.parts_area_m2 = round(
            sum(b.placed_len_mm * b.placed_wid_mm for b in sheet.blanks) / 1_000_000.0, 4
        )


def _run_guillotine_heuristic(
    blanks: List[BlankRequest],
    material: SheetMaterialSpec,
    workshop: WorkshopSettings,
    sort_key: Callable[[BlankRequest], Tuple[float, ...]],
    best_fit_strip: bool,
    allow_sub_stack: bool,
    orient_mode: str,
) -> List[SheetLayout]:
    usable_len = material.sheet_length_mm - 2.0 * workshop.trim_mm
    usable_wid = material.sheet_width_mm - 2.0 * workshop.trim_mm
    can_rotate = (not material.has_grain) and workshop.allow_rotate_no_grain
    kerf = workshop.kerf_mm
    trim = workshop.trim_mm

    ordered = sorted(blanks, key=sort_key)
    sheets: List[SheetLayout] = []

    for req in ordered:
        orientations = _orient_options(req, usable_len, usable_wid, can_rotate, orient_mode)
        if not orientations:
            raise ValueError(
                f"Part {req.panel_code} ({req.cut_x_mm}x{req.cut_y_mm} mm) does not fit "
                f"on {material.code} usable area {usable_len}x{usable_wid} mm"
            )

        placed = False

        # Candidate evaluation: try stacking in existing column first (zero extra strip length!),
        # then placing as new column in an existing strip, preferring minimum height waste.
        best_choice: Optional[Tuple[Tuple[float, ...], Callable[[], None]]] = None

        for sheet in sheets:
            for strip in sheet.strips:
                # 1) Try vertical sub-stacking inside an existing column of this strip
                if allow_sub_stack:
                    for col in strip.columns:
                        for plen, pwid, rot in orientations:
                            needed_y = pwid + kerf
                            if (
                                plen <= col.width_x_mm + 1e-6
                                and col.used_y_mm + needed_y <= strip.height_y_mm + 1e-6
                            ):
                                waste_x = col.width_x_mm - plen
                                rem_y = strip.height_y_mm - (col.used_y_mm + needed_y)
                                score = (0.0, float(sheet.sheet_index), waste_x, rem_y)
                                if best_choice is None or score < best_choice[0]:
                                    def _commit_stack(
                                        _s=sheet, _st=strip, _c=col, _pl=plen, _pw=pwid, _r=rot, _rq=req
                                    ) -> None:
                                        y_pos = _st.y_start_mm + _c.used_y_mm + kerf
                                        _c.blanks.append(
                                            PlacedBlank(
                                                panel_code=_rq.panel_code,
                                                panel_name=_rq.panel_name,
                                                instance_label=_rq.instance_label,
                                                sheet_index=_s.sheet_index,
                                                strip_index=_st.strip_index,
                                                x_mm=round(_c.x_start_mm, 2),
                                                y_mm=round(y_pos, 2),
                                                placed_len_mm=_pl,
                                                placed_wid_mm=_pw,
                                                finished_x_mm=_rq.finished_x_mm,
                                                finished_y_mm=_rq.finished_y_mm,
                                                rotated=_r,
                                                edges=_rq.edges,
                                                is_gluing_second_layer=_rq.is_gluing_second_layer,
                                            )
                                        )
                                        _c.used_y_mm = round(_c.used_y_mm + kerf + _pw, 2)

                                    best_choice = (score, _commit_stack)
                                    if not best_fit_strip:
                                        break
                        if best_choice is not None and not best_fit_strip:
                            break

                # 2) Try placing as a new column inside this existing strip
                for plen, pwid, rot in orientations:
                    needed_x = plen if not strip.columns else (plen + kerf)
                    if (
                        pwid <= strip.height_y_mm + 1e-6
                        and strip.used_x_mm + needed_x <= sheet.usable_length_mm + 1e-6
                    ):
                        height_gap = strip.height_y_mm - pwid
                        rem_x = sheet.usable_length_mm - (strip.used_x_mm + needed_x)
                        score = (
                            1.0,
                            float(sheet.sheet_index),
                            height_gap if best_fit_strip else float(strip.strip_index),
                            rem_x,
                        )
                        if best_choice is None or score < best_choice[0]:
                            def _commit_col(
                                _s=sheet, _st=strip, _pl=plen, _pw=pwid, _r=rot, _rq=req
                            ) -> None:
                                x_pos = (
                                    trim if not _st.columns else (trim + _st.used_x_mm + kerf)
                                )
                                pb = PlacedBlank(
                                    panel_code=_rq.panel_code,
                                    panel_name=_rq.panel_name,
                                    instance_label=_rq.instance_label,
                                    sheet_index=_s.sheet_index,
                                    strip_index=_st.strip_index,
                                    x_mm=round(x_pos, 2),
                                    y_mm=round(_st.y_start_mm, 2),
                                    placed_len_mm=_pl,
                                    placed_wid_mm=_pw,
                                    finished_x_mm=_rq.finished_x_mm,
                                    finished_y_mm=_rq.finished_y_mm,
                                    rotated=_r,
                                    edges=_rq.edges,
                                    is_gluing_second_layer=_rq.is_gluing_second_layer,
                                )
                                _st.columns.append(
                                    StripColumn(
                                        x_start_mm=round(x_pos, 2),
                                        width_x_mm=_pl,
                                        used_y_mm=_pw,
                                        blanks=[pb],
                                    )
                                )
                                _st.used_x_mm = round(
                                    _pl if len(_st.columns) == 1 else (_st.used_x_mm + kerf + _pl),
                                    2,
                                )

                            best_choice = (score, _commit_col)
                            if not best_fit_strip:
                                break
                if best_choice is not None and not best_fit_strip:
                    break
            if best_choice is not None and not best_fit_strip:
                break

        if best_choice is not None:
            best_choice[1]()
            placed = True

        # 3) Open a new horizontal strip on an existing sheet
        if not placed:
            plen, pwid, rot = orientations[0]
            for sheet in sheets:
                if not sheet.strips:
                    next_y = trim
                else:
                    last = sheet.strips[-1]
                    next_y = round(last.y_start_mm + last.height_y_mm + kerf, 2)
                if next_y + pwid <= material.sheet_width_mm - trim + 1e-6:
                    st_idx = len(sheet.strips) + 1
                    pb = PlacedBlank(
                        panel_code=req.panel_code,
                        panel_name=req.panel_name,
                        instance_label=req.instance_label,
                        sheet_index=sheet.sheet_index,
                        strip_index=st_idx,
                        x_mm=round(trim, 2),
                        y_mm=next_y,
                        placed_len_mm=plen,
                        placed_wid_mm=pwid,
                        finished_x_mm=req.finished_x_mm,
                        finished_y_mm=req.finished_y_mm,
                        rotated=rot,
                        edges=req.edges,
                        is_gluing_second_layer=req.is_gluing_second_layer,
                    )
                    sheet.strips.append(
                        HorizontalStrip(
                            strip_index=st_idx,
                            y_start_mm=next_y,
                            height_y_mm=pwid,
                            used_x_mm=plen,
                            columns=[
                                StripColumn(
                                    x_start_mm=round(trim, 2),
                                    width_x_mm=plen,
                                    used_y_mm=pwid,
                                    blanks=[pb],
                                )
                            ],
                        )
                    )
                    placed = True
                    break

        # 4) Open a new sheet
        if not placed:
            plen, pwid, rot = orientations[0]
            sh_idx = len(sheets) + 1
            pb = PlacedBlank(
                panel_code=req.panel_code,
                panel_name=req.panel_name,
                instance_label=req.instance_label,
                sheet_index=sh_idx,
                strip_index=1,
                x_mm=round(trim, 2),
                y_mm=round(trim, 2),
                placed_len_mm=plen,
                placed_wid_mm=pwid,
                finished_x_mm=req.finished_x_mm,
                finished_y_mm=req.finished_y_mm,
                rotated=rot,
                edges=req.edges,
                is_gluing_second_layer=req.is_gluing_second_layer,
            )
            sheets.append(
                SheetLayout(
                    sheet_index=sh_idx,
                    material=material,
                    trim_mm=trim,
                    kerf_mm=kerf,
                    strips=[
                        HorizontalStrip(
                            strip_index=1,
                            y_start_mm=round(trim, 2),
                            height_y_mm=pwid,
                            used_x_mm=plen,
                            columns=[
                                StripColumn(
                                    x_start_mm=round(trim, 2),
                                    width_x_mm=plen,
                                    used_y_mm=pwid,
                                    blanks=[pb],
                                )
                            ],
                        )
                    ],
                )
            )

    _finalize_sheets(sheets, kerf, trim)
    return sheets


def verify_cutting_plan(plan: CuttingPlan, expected_blanks: int, workshop: WorkshopSettings) -> None:
    """Assert strict geometric and saw-cutting invariants on a CuttingPlan."""
    placed_all = [b for s in plan.sheets for b in s.blanks]
    if len(placed_all) != expected_blanks:
        raise AssertionError(f"Expected {expected_blanks} placed blanks, got {len(placed_all)}")

    mat = plan.material
    trim = workshop.trim_mm
    kerf = workshop.kerf_mm

    for sheet in plan.sheets:
        blanks = sheet.blanks
        for b in blanks:
            if mat.has_grain and b.rotated:
                raise AssertionError(f"Grain violation: {b.instance_label} rotated on {mat.code}")
            if b.x_mm < trim - 0.05 or b.y_mm < trim - 0.05:
                raise AssertionError(f"Trim violation on {b.instance_label}: ({b.x_mm}, {b.y_mm})")
            if b.x_mm + b.placed_len_mm > mat.sheet_length_mm - trim + 0.05:
                raise AssertionError(f"Right bound overflow on {b.instance_label}")
            if b.y_mm + b.placed_wid_mm > mat.sheet_width_mm - trim + 0.05:
                raise AssertionError(f"Bottom bound overflow on {b.instance_label}")

        # Verify pairwise separation >= kerf along at least one axis (zero overlap + kerf room)
        for i in range(len(blanks)):
            for j in range(i + 1, len(blanks)):
                a, b = blanks[i], blanks[j]
                gap_x = max(b.x_mm - (a.x_mm + a.placed_len_mm), a.x_mm - (b.x_mm + b.placed_len_mm))
                gap_y = max(b.y_mm - (a.y_mm + a.placed_wid_mm), a.y_mm - (b.y_mm + b.placed_wid_mm))
                if gap_x < kerf - 0.05 and gap_y < kerf - 0.05:
                    raise AssertionError(
                        f"Overlap/kerf violation on sheet {sheet.sheet_index} between "
                        f"{a.instance_label} and {b.instance_label}: gap_x={gap_x:.2f}, gap_y={gap_y:.2f}"
                    )


def optimize_material_cutting(
    panels: List[PanelDef], material: SheetMaterialSpec, workshop: WorkshopSettings
) -> CuttingPlan:
    blanks = expand_panel_blanks(panels, workshop)
    if not blanks:
        return CuttingPlan(
            material=material,
            heuristic_name="empty",
            sheets=[],
            total_blanks=0,
            net_parts_area_m2=0.0,
            total_cut_meters=0.0,
            billed_width_last_sheet_mm=0.0,
            efficiency_pct=0.0,
        )

    heuristics: List[Tuple[str, Callable[[BlankRequest], Tuple[float, ...]], bool, bool, str]] = [
        ("BFDH_SubStack_LongX", lambda b: (-b.cut_y_mm, -b.cut_x_mm), True, True, "long_x"),
        ("FFDH_SubStack_LongX", lambda b: (-b.cut_y_mm, -b.cut_x_mm), False, True, "long_x"),
        ("AreaDesc_SubStack_LongX", lambda b: (-(b.cut_x_mm * b.cut_y_mm), -b.cut_y_mm), True, True, "long_x"),
        ("MaxSideDesc_SubStack", lambda b: (-max(b.cut_x_mm, b.cut_y_mm), -min(b.cut_x_mm, b.cut_y_mm)), True, True, "long_x"),
        ("BFDH_SubStack_TallStrip", lambda b: (-max(b.cut_x_mm, b.cut_y_mm), -min(b.cut_x_mm, b.cut_y_mm)), True, True, "tall_y"),
        ("BFDH_SubStack_ShortY", lambda b: (-min(b.cut_x_mm, b.cut_y_mm), -max(b.cut_x_mm, b.cut_y_mm)), True, True, "short_y"),
        ("Classic_FFDH_SingleRow", lambda b: (-b.cut_y_mm, -b.cut_x_mm), False, False, "long_x"),
    ]

    best_plan: Optional[CuttingPlan] = None
    best_score: Optional[Tuple[int, float, float]] = None
    comparisons: List[Dict[str, object]] = []

    net_area_m2 = round(
        sum(b.cut_x_mm * b.cut_y_mm for b in blanks) / 1_000_000.0, 4
    )

    for name, key_fn, best_fit, sub_stack, orient_mode in heuristics:
        sheets = _run_guillotine_heuristic(
            blanks, material, workshop, key_fn, best_fit, sub_stack, orient_mode
        )
        last_occ = sheets[-1].occupied_width_mm if sheets else 0.0
        total_cuts = round(sum(s.cut_lines_meters for s in sheets), 2)
        billed_area_m2 = (
            (len(sheets) - 1) * (material.sheet_length_mm * material.sheet_width_mm / 1_000_000.0)
            + (material.sheet_length_mm * last_occ / 1_000_000.0)
        )
        eff = round((net_area_m2 / max(0.001, billed_area_m2)) * 100.0, 1)

        candidate = CuttingPlan(
            material=material,
            heuristic_name=name,
            sheets=sheets,
            total_blanks=len(blanks),
            net_parts_area_m2=net_area_m2,
            total_cut_meters=total_cuts,
            billed_width_last_sheet_mm=last_occ,
            efficiency_pct=eff,
        )
        verify_cutting_plan(candidate, len(blanks), workshop)

        comparisons.append(
            {
                "heuristic": name,
                "sheets": len(sheets),
                "occupied_width_mm": last_occ,
                "cut_meters": total_cuts,
                "efficiency_pct": eff,
            }
        )
        score = (len(sheets), last_occ, total_cuts)
        if best_score is None or score < best_score:
            best_score = score
            best_plan = candidate

    assert best_plan is not None
    best_plan.heuristic_comparisons = comparisons
    return best_plan
