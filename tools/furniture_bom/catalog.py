"""Full Egger decor catalog (21 decors from PROraspil.by), HDF sheets, edges, and tariffs (BYN)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Literal

EdgeCode = Literal["none", "0.4/22", "1/22", "2/22", "2/42"]
SaleMode = Literal["strips", "half_sheet", "full_sheet"]
MaterialKind = Literal["ldsp", "mdf", "hdf", "solid"]


@dataclass(frozen=True)
class EdgeSpec:
    code: EdgeCode
    label: str
    short_label: str
    thickness_mm: float
    width_mm: int
    price_per_m_byn: float
    bazis_name: str
    rgb: tuple[int, int, int]
    proraspil_code: Literal["none", "1/22", "2/22", "2/42"]


@dataclass(frozen=True)
class SheetMaterialSpec:
    id: str
    code: str
    name: str
    kind: MaterialKind
    thickness_mm: float
    sheet_length_mm: int
    sheet_width_mm: int
    has_grain: bool
    price_per_m2_byn: float
    sale_mode: SaleMode
    rgb: tuple[int, int, int]
    swatch_hex: str
    swatch_secondary_hex: str
    cut_price_per_m_byn: float = 0.90
    gluing_price_per_m2_byn: float = 8.00


TARIFFS: Dict[str, float] = {
    # <raspil-tariffs-start>
    "cut18": 0.90,
    "curved_cut18": 1.50,
    "edge_04_22": 3.80,
    "edge_1_22": 3.80,
    "edge_2_22": 6.00,
    "edge_2_42": 12.00,
    "gluing_36": 8.00,
    "groove_dvp": 1.20,
    "hinge_hole_35": 1.00,
    "rounding": 10.00,
    # <raspil-tariffs-end>
    "hdf_cut": 0.90,
}

EDGE_SPECS: Dict[EdgeCode, EdgeSpec] = {
    # <raspil-edges-start>
    "none": EdgeSpec("none", "Без кромки", "", 0.0, 0, 0.0, "", (200, 200, 200), "none"),
    "0.4/22": EdgeSpec("0.4/22", "ПВХ 0.4/22", "0.4мм", 0.4, 22, 3.80, "ПВХ 0.4/22", (150, 118, 86), "1/22"),
    "1/22": EdgeSpec("1/22", "ПВХ/ABS 1/22", "1мм", 1.0, 22, 3.80, "ПВХ 1/22", (162, 126, 90), "1/22"),
    "2/22": EdgeSpec("2/22", "ПВХ/ABS 2/22", "2мм", 2.0, 22, 6.00, "ПВХ 2/22", (140, 102, 68), "2/22"),
    "2/42": EdgeSpec("2/42", "ПВХ/ABS 2/42 (36 мм)", "2/42мм", 2.0, 42, 12.00, "ПВХ 2/42", (122, 86, 54), "2/42"),
    # <raspil-edges-end>
}


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    s = h.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _egger(
    id_: str,
    code: str,
    name: str,
    price: float,
    has_grain: bool,
    hex1: str,
    hex2: str,
    sale_mode: SaleMode = "strips",
) -> SheetMaterialSpec:
    return SheetMaterialSpec(
        id=id_,
        code=code,
        name=name,
        kind="ldsp",
        thickness_mm=18.0,
        sheet_length_mm=2800,
        sheet_width_mm=2070,
        has_grain=has_grain,
        price_per_m2_byn=price,
        sale_mode=sale_mode,
        rgb=_hex_to_rgb(hex1),
        swatch_hex=hex1,
        swatch_secondary_hex=hex2,
    )


SHEET_MATERIALS: Dict[str, SheetMaterialSpec] = {
    # <raspil-decors-start>
    "egger_w908_18": _egger("egger_w908_18", "W908 ST2", "Белый базовый", 25.00, False, "#F6F7F8", "#E7ECEF"),
    "egger_w1000_18": _egger("egger_w1000_18", "W1000 ST9", "Белый премиум", 30.00, False, "#FAF9F6", "#EDEBE6"),
    "egger_u708_18": _egger("egger_u708_18", "U708 ST9", "Светло-серый", 30.00, False, "#D7D7D2", "#C5C5BF"),
    "egger_u999_18": _egger("egger_u999_18", "U999 ST2", "Черный", 30.00, False, "#26282A", "#18191B"),
    "egger_h1145_18": _egger("egger_h1145_18", "H1145 ST10", "Дуб Бардолино натуральный", 30.00, True, "#C49E74", "#977956"),
    "egger_h3734_18": _egger("egger_h3734_18", "H3734 ST9", "Орех Дижон натуральный", 30.00, True, "#8D6849", "#6F4E34"),
    "egger_u732_18": _egger("egger_u732_18", "U732 ST9", "Серый пыльный", 31.00, False, "#8B8D8E", "#757778"),
    "egger_u702_18": _egger("egger_u702_18", "U702 ST9", "Кашемир серый", 31.00, False, "#C9BFB7", "#B3A8A0"),
    "egger_h1277_18": _egger("egger_h1277_18", "H1277 ST9", "Акация лэйклэнд светлая", 31.00, True, "#CBB393", "#B39977"),
    "egger_h3860_18": _egger("egger_h3860_18", "H3860 ST9", "Клен сахарный шампань", 33.00, True, "#DFC9A6", "#C8AF88"),
    "egger_h1487_18": _egger("egger_h1487_18", "H1487 ST22", "Пихта Брамберг", 33.00, True, "#9D7D5C", "#7D6042"),
    "egger_h1113_18": _egger("egger_h1113_18", "H1113 ST10", "Дуб канзас коричневый", 33.00, True, "#7C5E44", "#5E4530"),
    "egger_h3398_18": _egger("egger_h3398_18", "H3398 ST12", "Дуб Кендал коньяк", 33.00, True, "#9A6B43", "#7B5230"),
    "egger_h3433_18": _egger("egger_h3433_18", "H3433 ST22", "Сосна Аланд полярная", 35.50, True, "#E7E1D6", "#D2C9BA"),
    "egger_h1401_18": _egger("egger_h1401_18", "H1401 ST22", "Сосна Касцина", 35.50, True, "#DDD4C4", "#C5B9A5"),
    "egger_h3430_18": _egger("egger_h3430_18", "H3430 ST22", "Сосна Аланд белая", 35.50, True, "#EFECE6", "#DDD7CD", sale_mode="half_sheet"),
    "egger_h1199_18": _egger("egger_h1199_18", "H1199 ST12", "Дуб термо черно-коричневый", 35.50, True, "#3D322C", "#29211D"),
    "egger_f186_18": _egger("egger_f186_18", "F186 ST9", "Бетон Чикаго светло-серый", 36.00, False, "#B6B8B6", "#9B9E9C"),
    "egger_h3303_18": _egger("egger_h3303_18", "H3303 ST10", "Дуб Гамильтон натуральный", 37.50, True, "#B98E5C", "#966E41"),
    "egger_h3730_18": _egger("egger_h3730_18", "H3730 ST10", "Дуб Гикори натуральный", 37.50, True, "#C29B6C", "#A17C4F"),
    "egger_h3331_18": _egger("egger_h3331_18", "H3331 ST10", "Дуб Небраска натуральный", 37.50, True, "#AD8457", "#8B663D"),
    # <raspil-decors-end>
    # HDF back / drawer bottom stock
    "hdf_white_4": SheetMaterialSpec(
        id="hdf_white_4",
        code="HDF 4",
        name="ХДФ 4 мм ламинированный белый/крем",
        kind="hdf",
        thickness_mm=4.0,
        sheet_length_mm=2800,
        sheet_width_mm=2070,
        has_grain=False,
        price_per_m2_byn=12.00,
        sale_mode="strips",
        rgb=(234, 224, 208),
        swatch_hex="#EAE0D0",
        swatch_secondary_hex="#D4C6B0",
        cut_price_per_m_byn=0.90,
        gluing_price_per_m2_byn=0.0,
    ),
}


def get_edge(code: str) -> EdgeSpec:
    if code not in EDGE_SPECS:
        raise ValueError(f"Unknown edge code: {code!r}. Allowed: {sorted(EDGE_SPECS)}")
    return EDGE_SPECS[code]  # type: ignore[index]


def get_material(material_id: str) -> SheetMaterialSpec:
    if material_id not in SHEET_MATERIALS:
        raise ValueError(
            f"Unknown material_id: {material_id!r}. Allowed: {sorted(SHEET_MATERIALS)}"
        )
    return SHEET_MATERIALS[material_id]
