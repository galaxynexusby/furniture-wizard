"""Schema, loader, and 3D collision/bounds validator for furniture_spec v1 JSON."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .catalog import EdgeCode, SheetMaterialSpec, get_edge, get_material


@dataclass(frozen=True)
class EdgeAssignment:
    x1: EdgeCode = "none"  # Front / top long edge along X
    x2: EdgeCode = "none"  # Back / bottom long edge along X
    y1: EdgeCode = "none"  # Left / bottom short edge along Y
    y2: EdgeCode = "none"  # Right / top short edge along Y

    def as_dict(self) -> Dict[str, str]:
        return {"x1": self.x1, "x2": self.x2, "y1": self.y1, "y2": self.y2}


@dataclass(frozen=True)
class Placement3D:
    """World-space placement of one board or glued layer.

    Axes mapping maps local component axes (X=length along grain, Y=width, Z=thickness)
    to world axes (+x/+y/+z). For example:
      - Horizontal panel: local_to_world=("x", "y", "z"), size=[L, W, T]
      - Vertical side panel (grain vertical Z): local_to_world=("z", "y", "x"), size=[T, W, L]
      - Front-facing panel (grain horizontal X): local_to_world=("x", "z", "y"), size=[L, T, W]
    """

    instance_id: str
    origin_mm: Tuple[float, float, float]
    axes: Tuple[str, str, str] = ("x", "y", "z")
    layer_index: int = 1  # 1 or 2 for glued 18+18 panels
    phase: str = "massing"
    group_name: Optional[str] = None

    def world_box_mm(
        self, length_x_mm: float, width_y_mm: float, thickness_z_mm: float
    ) -> Tuple[float, float, float, float, float, float]:
        local_dims = [length_x_mm, width_y_mm, thickness_z_mm]
        span = {"x": 0.0, "y": 0.0, "z": 0.0}
        for axis_name, dim in zip(self.axes, local_dims):
            clean = axis_name.lstrip("+-").lower()
            span[clean] = dim
        ox, oy, oz = self.origin_mm
        return (ox, oy, oz, ox + span["x"], oy + span["y"], oz + span["z"])


@dataclass
class PanelDef:
    code: str
    name: str
    role: str  # carcass_glued_36 | carcass | facade | drawer_box | back_hdf | drawer_bottom_hdf
    material_id: str
    length_x_mm: float
    width_y_mm: float
    thickness_z_mm: float
    qty: int
    edges: EdgeAssignment
    gluing36: bool = False
    groove_x: bool = False
    hinge_holes: int = 0
    note: str = ""
    placements: List[Placement3D] = field(default_factory=list)

    @property
    def total_blank_layers(self) -> int:
        return self.qty * (2 if self.gluing36 else 1)

    def blank_cut_size_mm(self, subtract_edge: bool = True) -> Tuple[float, float]:
        if not subtract_edge:
            return (round(self.length_x_mm, 1), round(self.width_y_mm, 1))
        deduct_x = get_edge(self.edges.y1).thickness_mm + get_edge(self.edges.y2).thickness_mm
        deduct_y = get_edge(self.edges.x1).thickness_mm + get_edge(self.edges.x2).thickness_mm
        bx = max(1.0, round(self.length_x_mm - deduct_x, 1))
        by = max(1.0, round(self.width_y_mm - deduct_y, 1))
        return (bx, by)


@dataclass
class HardwareItem:
    code: str
    name: str
    category: str
    qty: int
    unit: str
    spec: str
    unit_price_byn: float = 0.0
    note: str = ""
    placements_3d: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class VisualOnlyBox:
    name: str
    origin_mm: Tuple[float, float, float]
    size_mm: Tuple[float, float, float]
    rgb: Tuple[int, int, int]
    phase: str = "facade_detail"


@dataclass
class WorkshopSettings:
    kerf_mm: float = 4.0
    trim_mm: float = 10.0
    min_part_mm: float = 70.0
    subtract_edge_from_blank: bool = True
    allow_rotate_no_grain: bool = True
    billing_rule: str = "workshop_auto"  # workshop_auto | strips | half_sheet | full_sheet
    cut_length_rule: str = "nesting_cuts"  # nesting_cuts | part_perimeter


@dataclass
class FurnitureSpec:
    schema_version: int
    project_id: str
    title: str
    order_number: str
    customer_note: str
    overall_body_mm: Tuple[float, float, float]
    overall_with_hardware_mm: Tuple[float, float, float]
    workshop: WorkshopSettings
    panels: List[PanelDef]
    hardware: List[HardwareItem]
    visual_only: List[VisualOnlyBox] = field(default_factory=list)
    assembly_steps: List[str] = field(default_factory=list)

    def materials_used(self) -> Dict[str, SheetMaterialSpec]:
        out: Dict[str, SheetMaterialSpec] = {}
        for p in self.panels:
            out[p.material_id] = get_material(p.material_id)
        return out


def load_spec(path: str | Path) -> FurnitureSpec:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if raw.get("schema_version") != 1:
        raise ValueError(f"Unsupported schema_version: {raw.get('schema_version')!r}")

    ws_raw = raw.get("workshop", {})
    workshop = WorkshopSettings(
        kerf_mm=float(ws_raw.get("kerf_mm", 4.0)),
        trim_mm=float(ws_raw.get("trim_mm", 10.0)),
        min_part_mm=float(ws_raw.get("min_part_mm", 70.0)),
        subtract_edge_from_blank=bool(ws_raw.get("subtract_edge_from_blank", True)),
        allow_rotate_no_grain=bool(ws_raw.get("allow_rotate_no_grain", True)),
        billing_rule=str(ws_raw.get("billing_rule", "workshop_auto")),
        cut_length_rule=str(ws_raw.get("cut_length_rule", "nesting_cuts")),
    )

    panels: List[PanelDef] = []
    for p in raw["panels"]:
        mat = get_material(p["material_id"])
        er = p.get("edges", {})
        edges = EdgeAssignment(
            x1=get_edge(er.get("x1", "none")).code,
            x2=get_edge(er.get("x2", "none")).code,
            y1=get_edge(er.get("y1", "none")).code,
            y2=get_edge(er.get("y2", "none")).code,
        )
        placements = [
            Placement3D(
                instance_id=pl["instance_id"],
                origin_mm=(
                    float(pl["origin_mm"][0]),
                    float(pl["origin_mm"][1]),
                    float(pl["origin_mm"][2]),
                ),
                axes=(pl["axes"][0], pl["axes"][1], pl["axes"][2]),
                layer_index=int(pl.get("layer_index", 1)),
                phase=str(pl.get("phase", "massing")),
                group_name=pl.get("group_name"),
            )
            for pl in p.get("placements", [])
        ]
        thickness = float(p.get("thickness_z_mm", mat.thickness_mm))
        panels.append(
            PanelDef(
                code=str(p["code"]),
                name=str(p["name"]),
                role=str(p["role"]),
                material_id=str(p["material_id"]),
                length_x_mm=float(p["length_x_mm"]),
                width_y_mm=float(p["width_y_mm"]),
                thickness_z_mm=thickness,
                qty=int(p["qty"]),
                edges=edges,
                gluing36=bool(p.get("gluing36", False)),
                groove_x=bool(p.get("groove_x", False)),
                hinge_holes=int(p.get("hinge_holes", 0)),
                note=str(p.get("note", "")),
                placements=placements,
            )
        )

    hardware = [
        HardwareItem(
            code=str(h["code"]),
            name=str(h["name"]),
            category=str(h["category"]),
            qty=int(h["qty"]),
            unit=str(h.get("unit", "шт.")),
            spec=str(h.get("spec", "")),
            unit_price_byn=float(h.get("unit_price_byn", 0.0)),
            note=str(h.get("note", "")),
            placements_3d=list(h.get("placements_3d", [])),
        )
        for h in raw.get("hardware", [])
    ]

    visual_only = [
        VisualOnlyBox(
            name=str(v["name"]),
            origin_mm=(
                float(v["origin_mm"][0]),
                float(v["origin_mm"][1]),
                float(v["origin_mm"][2]),
            ),
            size_mm=(
                float(v["size_mm"][0]),
                float(v["size_mm"][1]),
                float(v["size_mm"][2]),
            ),
            rgb=(int(v["rgb"][0]), int(v["rgb"][1]), int(v["rgb"][2])),
            phase=str(v.get("phase", "facade_detail")),
        )
        for v in raw.get("visual_only", [])
    ]

    body_mm = raw["overall_body_mm"]
    hw_mm = raw.get("overall_with_hardware_mm", body_mm)
    return FurnitureSpec(
        schema_version=1,
        project_id=str(raw["project_id"]),
        title=str(raw["title"]),
        order_number=str(raw.get("order_number", raw["project_id"])),
        customer_note=str(raw.get("customer_note", "")),
        overall_body_mm=(float(body_mm[0]), float(body_mm[1]), float(body_mm[2])),
        overall_with_hardware_mm=(float(hw_mm[0]), float(hw_mm[1]), float(hw_mm[2])),
        workshop=workshop,
        panels=panels,
        hardware=hardware,
        visual_only=visual_only,
        assembly_steps=[str(s) for s in raw.get("assembly_steps", [])],
    )


def _boxes_overlap_strict(
    a: Tuple[float, float, float, float, float, float],
    b: Tuple[float, float, float, float, float, float],
    eps: float = 0.05,
) -> Tuple[bool, Tuple[float, float, float]]:
    ox = min(a[3], b[3]) - max(a[0], b[0])
    oy = min(a[4], b[4]) - max(a[1], b[1])
    oz = min(a[5], b[5]) - max(a[2], b[2])
    return (ox > eps and oy > eps and oz > eps, (round(ox, 2), round(oy, 2), round(oz, 2)))


def verify_3d_geometry(spec: FurnitureSpec) -> Dict[str, Any]:
    """Validate placement counts, zero panel/hardware collisions, and overall bounds."""
    errors: List[str] = []
    warnings: List[str] = []
    boxes: List[Tuple[str, Tuple[float, float, float, float, float, float]]] = []

    for p in spec.panels:
        mat = get_material(p.material_id)
        if abs(p.thickness_z_mm - mat.thickness_mm) > 0.01:
            errors.append(
                f"{p.code} ({p.name}): thickness {p.thickness_z_mm} != material {mat.thickness_mm}"
            )
        expected_placements = p.total_blank_layers
        if len(p.placements) != expected_placements:
            errors.append(
                f"{p.code} ({p.name}): expected {expected_placements} 3D placements "
                f"(qty={p.qty}, gluing36={p.gluing36}), got {len(p.placements)}"
            )
        if p.gluing36:
            for side, ec in p.edges.as_dict().items():
                if ec in ("0.4/22", "1/22", "2/22"):
                    warnings.append(
                        f"{p.code}: gluing36 panel uses narrow edge {ec} on {side}; usually 2/42"
                    )
        else:
            for side, ec in p.edges.as_dict().items():
                if ec == "2/42":
                    errors.append(f"{p.code}: wide edge 2/42 on non-glued panel ({side})")

        for pl in p.placements:
            wb = pl.world_box_mm(p.length_x_mm, p.width_y_mm, p.thickness_z_mm)
            boxes.append((f"{p.code}:{pl.instance_id}", wb))

    body_xs = [b[0] for _, b in boxes] + [b[3] for _, b in boxes]
    body_ys = [b[1] for _, b in boxes] + [b[4] for _, b in boxes]
    body_zs = [b[2] for _, b in boxes] + [b[5] for _, b in boxes]
    body_span = (
        round(max(body_xs) - min(body_xs), 2),
        round(max(body_ys) - min(body_ys), 2),
        round(max(body_zs) - min(body_zs), 2),
    )

    if any(abs(a - b) > 0.2 for a, b in zip(body_span, spec.overall_body_mm)):
        errors.append(
            f"Panel body span {body_span} mm does not match overall_body_mm {spec.overall_body_mm}"
        )

    # Check pairwise panel overlaps
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            ov, depths = _boxes_overlap_strict(boxes[i][1], boxes[j][1])
            if ov:
                errors.append(
                    f"3D collision between {boxes[i][0]} and {boxes[j][0]}: overlap {depths} mm"
                )

    # Include 3D hardware boxes for total span & collision checks against panels
    hw_boxes: List[Tuple[str, Tuple[float, float, float, float, float, float]]] = []
    for hw in spec.hardware:
        for idx, pl in enumerate(hw.placements_3d):
            ox, oy, oz = (float(c) for c in pl["origin_mm"])
            sx, sy, sz = (float(c) for c in pl["size_mm"])
            hw_box = (ox, oy, oz, ox + sx, oy + sy, oz + sz)
            hw_name = f"{hw.code}:{pl.get('name', idx + 1)}"
            hw_boxes.append((hw_name, hw_box))
            for pname, pbox in boxes:
                ov, depths = _boxes_overlap_strict(hw_box, pbox)
                if ov:
                    errors.append(
                        f"3D collision between hardware {hw_name} and panel {pname}: overlap {depths} mm"
                    )

    all_boxes = boxes + hw_boxes
    all_xs = [b[0] for _, b in all_boxes] + [b[3] for _, b in all_boxes]
    all_ys = [b[1] for _, b in all_boxes] + [b[4] for _, b in all_boxes]
    all_zs = [b[2] for _, b in all_boxes] + [b[5] for _, b in all_boxes]
    total_span = (
        round(max(all_xs) - min(all_xs), 2),
        round(max(all_ys) - min(all_ys), 2),
        round(max(all_zs) - min(all_zs), 2),
    )
    if any(abs(a - b) > 0.2 for a, b in zip(total_span, spec.overall_with_hardware_mm)):
        errors.append(
            f"Total span {total_span} mm does not match overall_with_hardware_mm "
            f"{spec.overall_with_hardware_mm}"
        )

    return {
        "ok": len(errors) == 0,
        "panel_count_3d": len(boxes),
        "hardware_count_3d": len(hw_boxes),
        "body_span_mm": list(body_span),
        "total_span_mm": list(total_span),
        "errors": errors,
        "warnings": warnings,
    }
