"""PROraspil.by compatible multi-material cost calculator (BYN)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

from .catalog import EdgeCode, SheetMaterialSpec, TARIFFS, get_edge
from .cutting import CuttingPlan
from .schema import FurnitureSpec, PanelDef, WorkshopSettings


@dataclass
class CostLineItem:
    category: str
    material_code: str
    label: str
    quantity: float
    unit: str
    unit_price_byn: float
    total_byn: float


@dataclass
class MaterialSummary:
    material: SheetMaterialSpec
    panels: List[PanelDef]
    plan: CuttingPlan
    billed_area_m2: float
    billed_note: str
    straight_cut_m: float
    edge_meters_by_code: Dict[EdgeCode, float]
    gluing_area_m2: float
    groove_meters: float
    hinge_holes: int
    line_items: List[CostLineItem] = field(default_factory=list)
    subtotal_byn: float = 0.0


@dataclass
class OrderEstimate:
    materials: List[MaterialSummary]
    hardware_items: List[CostLineItem]
    sheets_and_services_total_byn: float
    hardware_total_byn: float
    grand_total_byn: float

    @property
    def all_line_items(self) -> List[CostLineItem]:
        items: List[CostLineItem] = []
        for m in self.materials:
            items.extend(m.line_items)
        items.extend(self.hardware_items)
        return items


def _r2(val: float) -> float:
    return round(val + 1e-12, 2)


def _r3(val: float) -> float:
    return round(val + 1e-12, 3)


def calculate_material_summary(
    material: SheetMaterialSpec,
    panels: List[PanelDef],
    plan: CuttingPlan,
    workshop: WorkshopSettings,
) -> MaterialSummary:
    full_sheet_m2 = (material.sheet_length_mm * material.sheet_width_mm) / 1_000_000.0
    effective_rule = (
        material.sale_mode
        if workshop.billing_rule == "workshop_auto"
        else workshop.billing_rule
    )

    if not plan.sheets:
        billed_m2 = 0.0
        billed_note = "Нет деталей"
    elif effective_rule == "strips":
        full_before = max(0, len(plan.sheets) - 1)
        last_occ = plan.sheets[-1].occupied_width_mm
        last_m2 = (material.sheet_length_mm * last_occ) / 1_000_000.0
        billed_m2 = full_before * full_sheet_m2 + last_m2
        if full_before > 0:
            billed_note = f"{full_before} цел. л. + полоса {int(round(last_occ))}×{material.sheet_length_mm} мм"
        else:
            rem = max(0, int(round(material.sheet_width_mm - last_occ)))
            billed_note = (
                f"Полоса {int(round(last_occ))}×{material.sheet_length_mm} мм "
                f"(остаток {rem} мм не оплачивается)"
            )
    elif effective_rule == "half_sheet":
        full_before = max(0, len(plan.sheets) - 1)
        last_occ = plan.sheets[-1].occupied_width_mm
        units = full_before + (0.5 if last_occ <= material.sheet_width_mm / 2.0 else 1.0)
        billed_m2 = units * full_sheet_m2
        billed_note = f"Кратно 0.5 листа: {units} л."
    else:
        billed_m2 = len(plan.sheets) * full_sheet_m2
        billed_note = f"Целыми листами: {len(plan.sheets)} л."

    billed_m2 = _r2(billed_m2)

    edge_mm: Dict[EdgeCode, float] = {
        "none": 0.0,
        "0.4/22": 0.0,
        "1/22": 0.0,
        "2/22": 0.0,
        "2/42": 0.0,
    }
    gluing_m2 = 0.0
    groove_m = 0.0
    hinge_holes = 0
    perimeter_cut_m = 0.0

    for p in panels:
        layers = 2 if p.gluing36 else 1
        perimeter_cut_m += ((2.0 * (p.length_x_mm + p.width_y_mm)) / 1000.0) * p.qty * layers
        if p.gluing36:
            gluing_m2 += (p.length_x_mm * p.width_y_mm / 1_000_000.0) * p.qty
        if p.groove_x:
            groove_m += (p.length_x_mm / 1000.0) * p.qty
        if p.hinge_holes > 0:
            hinge_holes += p.hinge_holes * p.qty

        # Edge banding billed along finished side length (once per glued 36 mm pair!)
        for ec, side_mm in (
            (p.edges.x1, p.length_x_mm),
            (p.edges.x2, p.length_x_mm),
            (p.edges.y1, p.width_y_mm),
            (p.edges.y2, p.width_y_mm),
        ):
            if ec != "none":
                edge_mm[ec] += side_mm * p.qty

    edge_m: Dict[EdgeCode, float] = {k: _r2(v / 1000.0) for k, v in edge_mm.items()}
    cut_m = _r2(
        plan.total_cut_meters
        if workshop.cut_length_rule == "nesting_cuts"
        else perimeter_cut_m
    )
    gluing_m2 = _r2(gluing_m2)
    groove_m = _r2(groove_m)

    line_items: List[CostLineItem] = []

    if billed_m2 > 0:
        line_items.append(
            CostLineItem(
                category="Материал",
                material_code=material.code,
                label=f"{material.code} {material.name}, {int(material.thickness_mm)} мм ({billed_note})",
                quantity=billed_m2,
                unit="м²",
                unit_price_byn=material.price_per_m2_byn,
                total_byn=_r2(billed_m2 * material.price_per_m2_byn),
            )
        )

    if cut_m > 0:
        line_items.append(
            CostLineItem(
                category="Распил",
                material_code=material.code,
                label=f"Распил {material.code} ({int(material.thickness_mm)} мм, по резам карты раскроя)",
                quantity=cut_m,
                unit="м.п.",
                unit_price_byn=material.cut_price_per_m_byn,
                total_byn=_r2(cut_m * material.cut_price_per_m_byn),
            )
        )

    for ec in ("0.4/22", "1/22", "2/22", "2/42"):
        qty_m = edge_m[ec]  # type: ignore[index]
        if qty_m > 0:
            espec = get_edge(ec)
            line_items.append(
                CostLineItem(
                    category="Кромление",
                    material_code=material.code,
                    label=f"Оклейка кромкой {espec.label} ({material.code})",
                    quantity=qty_m,
                    unit="м.п.",
                    unit_price_byn=espec.price_per_m_byn,
                    total_byn=_r2(qty_m * espec.price_per_m_byn),
                )
            )

    if gluing_m2 > 0 and material.gluing_price_per_m2_byn > 0:
        t = int(material.thickness_mm)
        line_items.append(
            CostLineItem(
                category="Доп. операции",
                material_code=material.code,
                label=f"Склейка / сращивание плит {t}+{t} мм ({material.code})",
                quantity=gluing_m2,
                unit="м²",
                unit_price_byn=material.gluing_price_per_m2_byn,
                total_byn=_r2(gluing_m2 * material.gluing_price_per_m2_byn),
            )
        )

    if groove_m > 0:
        line_items.append(
            CostLineItem(
                category="Доп. операции",
                material_code=material.code,
                label=f"Паз под ДВП/ХДФ ({material.code})",
                quantity=groove_m,
                unit="м.п.",
                unit_price_byn=TARIFFS["groove_dvp"],
                total_byn=_r2(groove_m * TARIFFS["groove_dvp"]),
            )
        )

    if hinge_holes > 0:
        line_items.append(
            CostLineItem(
                category="Доп. операции",
                material_code=material.code,
                label=f"Присадка чашек петель d35 ({material.code})",
                quantity=float(hinge_holes),
                unit="шт.",
                unit_price_byn=TARIFFS["hinge_hole_35"],
                total_byn=_r2(hinge_holes * TARIFFS["hinge_hole_35"]),
            )
        )

    subtotal = _r2(sum(i.total_byn for i in line_items))
    return MaterialSummary(
        material=material,
        panels=panels,
        plan=plan,
        billed_area_m2=billed_m2,
        billed_note=billed_note,
        straight_cut_m=cut_m,
        edge_meters_by_code=edge_m,
        gluing_area_m2=gluing_m2,
        groove_meters=groove_m,
        hinge_holes=hinge_holes,
        line_items=line_items,
        subtotal_byn=subtotal,
    )


def build_order_estimate(
    spec: FurnitureSpec,
    plans_by_material: Dict[str, CuttingPlan],
) -> OrderEstimate:
    mats_used = spec.materials_used()
    summaries: List[MaterialSummary] = []
    for mat_id, mat_spec in mats_used.items():
        mat_panels = [p for p in spec.panels if p.material_id == mat_id]
        plan = plans_by_material[mat_id]
        summaries.append(calculate_material_summary(mat_spec, mat_panels, plan, spec.workshop))

    hw_lines: List[CostLineItem] = []
    for hw in spec.hardware:
        total = _r2(hw.qty * hw.unit_price_byn)
        hw_lines.append(
            CostLineItem(
                category="Фурнитура",
                material_code=hw.code,
                label=f"{hw.name} ({hw.spec})" if hw.spec else hw.name,
                quantity=float(hw.qty),
                unit=hw.unit,
                unit_price_byn=hw.unit_price_byn,
                total_byn=total,
            )
        )

    sheets_total = _r2(sum(s.subtotal_byn for s in summaries))
    hw_total = _r2(sum(h.total_byn for h in hw_lines))
    return OrderEstimate(
        materials=summaries,
        hardware_items=hw_lines,
        sheets_and_services_total_byn=sheets_total,
        hardware_total_byn=hw_total,
        grand_total_byn=_r2(sheets_total + hw_total),
    )
