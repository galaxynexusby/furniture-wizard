"""Exporters for PROraspil.by XLSX, OpenCutList CSV, BAZIS-Raskroy XML, SVG/HTML maps, and MD spec."""

from __future__ import annotations

import csv
import html
from datetime import datetime
from pathlib import Path
from typing import Dict, List
from xml.sax.saxutils import escape as xml_escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from .catalog import EdgeCode, SheetMaterialSpec, get_edge
from .cutting import CuttingPlan, PlacedBlank, SheetLayout
from .pricing import MaterialSummary, OrderEstimate
from .schema import FurnitureSpec, PanelDef

BAZIS_PLAIN_EDGE_GUID = "{5F07E058-1810-4848-ACE4-33BE7EF0C93E}"


def _fmt_num(val: float) -> str:
    if abs(val - round(val)) < 1e-6:
        return str(int(round(val)))
    return f"{val:.1f}"


def _format_edge_for_blank(code: EdgeCode) -> str:
    if code == "none":
        return ""
    return get_edge(code).short_label


def _build_proraspil_row_note(p: PanelDef, thickness_mm: int) -> str:
    notes: List[str] = [p.code]
    if p.gluing36:
        notes.append(f"склейка {thickness_mm}+{thickness_mm}")
    if p.groove_x:
        notes.append("паз ДВП")
    if p.hinge_holes > 0:
        notes.append(f"петли d35: {p.hinge_holes} шт.")
    if p.note.strip():
        notes.append(p.note.strip())
    return "; ".join(notes)


# ---------------------------------------------------------------------------
# 1. PROraspil.by Excel Order Blank (.xlsx)
# ---------------------------------------------------------------------------


def export_proraspil_xlsx(
    spec: FurnitureSpec,
    estimate: OrderEstimate,
    out_path: str | Path,
) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    # Remove default sheet after creating ours
    default_ws = wb.active

    thin_side = Side(style="thin", color="FF666666")
    thin_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    header_fill = PatternFill(start_color="FFE5EBF0", end_color="FFE5EBF0", fill_type="solid")
    accent_fill = PatternFill(start_color="FFF4EFE8", end_color="FFF4EFE8", fill_type="solid")
    date_str = datetime.now().strftime("%d.%m.%Y")

    # Create one PROraspil blank worksheet per LDSP/MDF sheet material (exact Docs/blank.xls columns A..K)
    ldsp_summaries = [m for m in estimate.materials if m.material.kind in ("ldsp", "mdf")]
    for idx, msum in enumerate(ldsp_summaries):
        mat = msum.material
        sheet_title = (
            "Бланк единичных заказов"
            if len(ldsp_summaries) == 1
            else f"Бланк {idx + 1} ({mat.code[:14]})"
        )[:31]
        ws = wb.create_sheet(title=sheet_title)
        col_widths = [6, 32, 11, 4, 11, 9, 9, 9, 9, 9, 36]
        for col_i, w in enumerate(col_widths, start=1):
            ws.column_dimensions[chr(64 + col_i)].width = w

        ws.merge_cells("A1:E1")
        ws["A1"] = "PROraspil.by"
        ws["A1"].font = Font(bold=True, size=14)

        ws.merge_cells("F1:K1")
        ws["F1"] = f"Бланк заказа — {spec.title}"
        ws["F1"].font = Font(bold=True, size=13)
        ws["F1"].alignment = Alignment(horizontal="right")

        header_fields = [
            ("Заказ №", spec.order_number),
            ("От (дата)", date_str),
            ("Изделие:", f"{spec.title} ({int(spec.overall_body_mm[0])}×{int(spec.overall_body_mm[1])}×{int(spec.overall_body_mm[2])} мм)"),
            ("Контактный тел.:", "Указать при заказе"),
            ("Адрес:", "Самовывоз: Уручская 19, пав. 451 (ЦРСМ Уручье)"),
            ("Материал:", f"ЛДСП Egger {int(mat.thickness_mm)} мм"),
            ("Цвет:", f"{mat.code} {mat.name}"),
            ("Кромка:", "ПВХ/ABS в цвет декора (по сторонам в таблице; склейка 36 мм — кромка 2/42)"),
        ]
        for r_off, (label, val) in enumerate(header_fields):
            r = 2 + r_off
            ws.merge_cells(f"A{r}:B{r}")
            ws[f"A{r}"] = label
            ws[f"A{r}"].font = Font(bold=True, size=10)
            ws.merge_cells(f"C{r}:K{r}")
            ws[f"C{r}"] = val
            ws[f"C{r}"].font = Font(size=10)

        h1, h2 = 11, 12
        ws.merge_cells(f"A{h1}:A{h2}")
        ws[f"A{h1}"] = "№"
        ws.merge_cells(f"B{h1}:B{h2}")
        ws[f"B{h1}"] = "Наименование детали"
        ws.merge_cells(f"C{h1}:E{h1}")
        ws[f"C{h1}"] = "Размер детали (мм)"
        ws[f"C{h2}"] = "X"
        ws[f"D{h2}"] = "х"
        ws[f"E{h2}"] = "Y"
        ws.merge_cells(f"F{h1}:F{h2}")
        ws[f"F{h1}"] = "Кол-во"
        ws.merge_cells(f"G{h1}:J{h1}")
        ws[f"G{h1}"] = "Оклейка кромкой"
        ws[f"G{h2}"] = "X1"
        ws[f"H{h2}"] = "X2"
        ws[f"I{h2}"] = "Y1"
        ws[f"J{h2}"] = "Y2"
        ws.merge_cells(f"K{h1}:K{h2}")
        ws[f"K{h1}"] = "Примечание"

        for r in (h1, h2):
            for c in range(1, 12):
                cell = ws.cell(r, c)
                cell.border = thin_border
                cell.font = Font(bold=True, size=10)
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                cell.fill = header_fill

        total_rows = max(18, len(msum.panels))
        for i in range(total_rows):
            r = h2 + 1 + i
            p = msum.panels[i] if i < len(msum.panels) else None
            ws.cell(r, 1, i + 1)
            ws.cell(r, 2, p.name if p else "")
            ws.cell(r, 3, f"{_fmt_num(p.length_x_mm)}мм" if p else "")
            ws.cell(r, 4, "х")
            ws.cell(r, 5, f"{_fmt_num(p.width_y_mm)}мм" if p else "")
            ws.cell(r, 6, p.qty if p else "")
            ws.cell(r, 7, _format_edge_for_blank(p.edges.x1) if p else "")
            ws.cell(r, 8, _format_edge_for_blank(p.edges.x2) if p else "")
            ws.cell(r, 9, _format_edge_for_blank(p.edges.y1) if p else "")
            ws.cell(r, 10, _format_edge_for_blank(p.edges.y2) if p else "")
            ws.cell(r, 11, _build_proraspil_row_note(p, int(mat.thickness_mm)) if p else "")

            for c in range(1, 12):
                cell = ws.cell(r, c)
                cell.border = thin_border
                cell.font = Font(size=10)
                cell.alignment = Alignment(
                    horizontal="left" if c in (2, 11) else "center",
                    vertical="center",
                    wrap_text=c in (2, 11),
                )
            if p and p.gluing36:
                for c in range(1, 12):
                    ws.cell(r, c).fill = accent_fill

        rule_r = h2 + total_rows + 2
        ws.merge_cells(f"A{rule_r}:K{rule_r + 2}")
        ws[f"A{rule_r}"] = (
            "В бланке первая цифра X указывается вдоль текстуры, Y — поперёк текстуры. "
            "Все размеры в мм — готовые (конечные с учётом кромки). "
            f"Расчёт по материалу {mat.code}: {msum.subtotal_byn:.2f} BYN "
            f"({len(msum.plan.sheets)} л., {msum.billed_note}, {msum.plan.total_blanks} заготовок 18 мм, "
            f"эффективность раскроя {msum.plan.efficiency_pct}%)."
        )
        ws[f"A{rule_r}"].alignment = Alignment(wrap_text=True, vertical="top")
        ws[f"A{rule_r}"].font = Font(italic=True, size=9)

    # Cost & Cutting Summary sheet
    ws_cost = wb.create_sheet(title="Смета и раскрой")
    for col_i, w in enumerate([16, 16, 54, 12, 10, 14, 16], start=1):
        ws_cost.column_dimensions[chr(64 + col_i)].width = w

    ws_cost.append(["Категория", "Код", "Позиция расчёта", "Кол-во", "Ед.", "Тариф, BYN", "Сумма, BYN"])
    for c in range(1, 8):
        cell = ws_cost.cell(1, c)
        cell.font = Font(bold=True, size=10)
        cell.fill = header_fill
        cell.border = thin_border
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for item in estimate.all_line_items:
        ws_cost.append(
            [
                item.category,
                item.material_code,
                item.label,
                item.quantity,
                item.unit,
                item.unit_price_byn,
                item.total_byn,
            ]
        )
        r = ws_cost.max_row
        for c in range(1, 8):
            cell = ws_cost.cell(r, c)
            cell.border = thin_border
            cell.font = Font(size=10)
            cell.alignment = Alignment(
                horizontal="left" if c in (1, 3) else "right" if c in (4, 6, 7) else "center",
                vertical="center",
                wrap_text=(c == 3),
            )

    for label, amount in (
        ("ИТОГО плитные материалы, распил, кромление и склейка (PROraspil.by)", estimate.sheets_and_services_total_byn),
        ("ИТОГО ориентировочно по фурнитуре и крепежу", estimate.hardware_total_byn),
        ("ВСЕГО ПО ПРОЕКТУ (предварительно, BYN)", estimate.grand_total_byn),
    ):
        ws_cost.append(["", "", label, "", "", "", amount])
        r = ws_cost.max_row
        for c in range(1, 8):
            cell = ws_cost.cell(r, c)
            cell.border = thin_border
            cell.font = Font(bold=True, size=10)
            cell.fill = accent_fill if "ВСЕГО" in label else header_fill

    # Sheet 3: HDF & Hardware BOM
    ws_hw = wb.create_sheet(title="ХДФ и фурнитура")
    for col_i, w in enumerate([10, 36, 18, 10, 10, 44], start=1):
        ws_hw.column_dimensions[chr(64 + col_i)].width = w

    ws_hw.append(["Код", "Наименование", "Параметры / размер", "Кол-во", "Ед.", "Примечание"])
    for c in range(1, 7):
        cell = ws_hw.cell(1, c)
        cell.font = Font(bold=True, size=10)
        cell.fill = header_fill
        cell.border = thin_border

    for msum in estimate.materials:
        if msum.material.kind == "hdf":
            for p in msum.panels:
                ws_hw.append(
                    [
                        p.code,
                        p.name,
                        f"{_fmt_num(p.length_x_mm)}×{_fmt_num(p.width_y_mm)}×{_fmt_num(p.thickness_z_mm)} мм",
                        p.qty,
                        "шт.",
                        f"{msum.material.name}. {p.note}".strip(),
                    ]
                )
                r = ws_hw.max_row
                for c in range(1, 7):
                    ws_hw.cell(r, c).border = thin_border

    for hw in spec.hardware:
        ws_hw.append([hw.code, hw.name, hw.spec, hw.qty, hw.unit, hw.note])
        r = ws_hw.max_row
        for c in range(1, 7):
            cell = ws_hw.cell(r, c)
            cell.border = thin_border
            cell.alignment = Alignment(
                horizontal="center" if c in (1, 4, 5) else "left",
                vertical="center",
                wrap_text=(c in (2, 3, 6)),
            )

    wb.remove(default_ws)
    wb.save(out_path)
    return out_path


# ---------------------------------------------------------------------------
# 2. OpenCutList-compatible CSV (UTF-8-BOM, semicolon-delimited)
# ---------------------------------------------------------------------------


def export_opencutlist_csv(spec: FurnitureSpec, out_path: str | Path) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "number",
        "name",
        "count",
        "cutting_length",
        "cutting_width",
        "cutting_thickness",
        "bbox_length",
        "bbox_width",
        "bbox_thickness",
        "final_area",
        "material_type",
        "material_name",
        "edge_ymin",
        "edge_ymax",
        "edge_xmin",
        "edge_xmax",
        "tags",
        "description",
    ]
    mats = spec.materials_used()

    with out_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        for p in spec.panels:
            mat = mats[p.material_id]
            bx, by = p.blank_cut_size_mm(spec.workshop.subtract_edge_from_blank)
            area_m2 = round((p.length_x_mm * p.width_y_mm) / 1_000_000.0 * p.total_blank_layers, 3)
            writer.writerow(
                {
                    "number": p.code,
                    "name": p.name + (" (заготовка 18+18 мм)" if p.gluing36 else ""),
                    "count": p.total_blank_layers,
                    "cutting_length": f"{_fmt_num(bx)} mm",
                    "cutting_width": f"{_fmt_num(by)} mm",
                    "cutting_thickness": f"{_fmt_num(p.thickness_z_mm)} mm",
                    "bbox_length": f"{_fmt_num(p.length_x_mm)} mm",
                    "bbox_width": f"{_fmt_num(p.width_y_mm)} mm",
                    "bbox_thickness": f"{_fmt_num(p.thickness_z_mm)} mm",
                    "final_area": f"{area_m2:.3f} m2",
                    "material_type": "Sheet Good",
                    "material_name": f"{mat.code} {mat.name} ({int(mat.thickness_mm)}mm)",
                    "edge_ymin": get_edge(p.edges.x1).label if p.edges.x1 != "none" else "",
                    "edge_ymax": get_edge(p.edges.x2).label if p.edges.x2 != "none" else "",
                    "edge_xmin": get_edge(p.edges.y1).label if p.edges.y1 != "none" else "",
                    "edge_xmax": get_edge(p.edges.y2).label if p.edges.y2 != "none" else "",
                    "tags": p.role + (",gluing36" if p.gluing36 else ""),
                    "description": p.note,
                }
            )
        for hw in spec.hardware:
            writer.writerow(
                {
                    "number": hw.code,
                    "name": hw.name,
                    "count": hw.qty,
                    "cutting_length": "",
                    "cutting_width": "",
                    "cutting_thickness": "",
                    "bbox_length": "",
                    "bbox_width": "",
                    "bbox_thickness": "",
                    "final_area": "",
                    "material_type": "Hardware",
                    "material_name": hw.category,
                    "edge_ymin": "",
                    "edge_ymax": "",
                    "edge_xmin": "",
                    "edge_xmax": "",
                    "tags": "hardware",
                    "description": f"{hw.spec}. {hw.note}".strip(". "),
                }
            )
    return out_path


# ---------------------------------------------------------------------------
# 3. BAZIS-Raskroy XML (windows-1251, CRLF, compliant with dowelcraft spec)
# ---------------------------------------------------------------------------


def _bazis_core_mat_xml(mat: SheetMaterialSpec, indent: str, tag: str = "MATERIALCORE") -> List[str]:
    name = xml_escape(f"{mat.code} {mat.name} ({int(mat.thickness_mm)} мм)")
    code = xml_escape(mat.code)
    textured = "true" if mat.has_grain else "false"
    i2 = indent + "  "
    i3 = i2 + "  "
    i4 = i3 + "  "
    return [
        f"{indent}<{tag}>",
        f"{i2}<NAME>{name}</NAME>",
        f"{i2}<CODE>{code}</CODE>",
        f"{i2}<PATH>",
        f"{i3}<QTY>0</QTY>",
        f"{i2}</PATH>",
        f"{i2}<THICKNESS>{_fmt_num(mat.thickness_mm)}</THICKNESS>",
        f"{i2}<isotropic>false</isotropic>",
        f"{i2}<SUPPLIER></SUPPLIER>",
        f"{i2}<PRICE>",
        f"{i3}<VALUE>0</VALUE>",
        f"{i3}<CURRENCY>Белорусский рубль</CURRENCY>",
        f"{i3}<SIGN>BYN</SIGN>",
        f"{i2}</PRICE>",
        f"{i2}<MESUREUNIT>1</MESUREUNIT>",
        f"{i2}<OVERRUN>1</OVERRUN>",
        f"{i2}<APPEARANCEEDGE>{name}</APPEARANCEEDGE>",
        f"{i2}<APPEARANCEFACE>{name}</APPEARANCEFACE>",
        f"{i2}<APPEARANCEBACK>{name}</APPEARANCEBACK>",
        f"{i2}<SHEETDATA>",
        f"{i3}<RECTANGLE>",
        f"{i4}<LENGTH>{mat.sheet_length_mm}</LENGTH>",
        f"{i4}<WIDTH>{mat.sheet_width_mm}</WIDTH>",
        f"{i3}</RECTANGLE>",
        f"{i3}<DENSITY>1</DENSITY>",
        f"{i3}<TEXTURED>{textured}</TEXTURED>",
        f"{i2}</SHEETDATA>",
        f"{indent}</{tag}>",
    ]


def _bazis_edge_mat_xml(ec: EdgeCode, indent: str, tag: str = "MATERIALOUTER") -> List[str]:
    es = get_edge(ec)
    name = xml_escape(es.bazis_name)
    i2 = indent + "  "
    i3 = i2 + "  "
    i4 = i3 + "  "
    return [
        f"{indent}<{tag}>",
        f"{i2}<NAME>{name}</NAME>",
        f"{i2}<CODE>{xml_escape(es.code)}</CODE>",
        f"{i2}<PATH>",
        f"{i3}<QTY>0</QTY>",
        f"{i2}</PATH>",
        f"{i2}<THICKNESS>{_fmt_num(es.thickness_mm)}</THICKNESS>",
        f"{i2}<isotropic>false</isotropic>",
        f"{i2}<SUPPLIER></SUPPLIER>",
        f"{i2}<PRICE>",
        f"{i3}<VALUE>0</VALUE>",
        f"{i3}<CURRENCY>Белорусский рубль</CURRENCY>",
        f"{i3}<SIGN>BYN</SIGN>",
        f"{i2}</PRICE>",
        f"{i2}<MESUREUNIT>1</MESUREUNIT>",
        f"{i2}<OVERRUN>1</OVERRUN>",
        f"{i2}<APPEARANCE>{name}</APPEARANCE>",
        f"{i2}<SHEETDATA>",
        f"{i3}<RECTANGLE>",
        f"{i4}<LENGTH>0</LENGTH>",
        f"{i4}<WIDTH>0</WIDTH>",
        f"{i3}</RECTANGLE>",
        f"{i3}<DENSITY>1</DENSITY>",
        f"{i3}<TEXTURED>false</TEXTURED>",
        f"{i2}</SHEETDATA>",
        f"{indent}</{tag}>",
    ]


def _bazis_board_edge_xml(tag: str, index: int, ec: EdgeCode, indent: str) -> List[str]:
    i2 = indent + "  "
    i3 = i2 + "  "
    lines = [
        f"{indent}<{tag}>",
        f"{i2}<INDEX>{index}</INDEX>",
        f"{i2}<GUID>{BAZIS_PLAIN_EDGE_GUID}</GUID>",
        f"{i2}<NAME>Гладкий торец</NAME>",
        f"{i2}<PARAM>",
        f"{i3}<QTY>0</QTY>",
        f"{i2}</PARAM>",
    ]
    if ec != "none":
        lines.extend(_bazis_edge_mat_xml(ec, i2, tag="MATERIAL"))
    lines.extend(
        [
            f"{i2}<TEXTUREANG>0</TEXTUREANG>",
            f"{i2}<MATERIALTYPE>EDGE_MATERIAL</MATERIALTYPE>",
            f"{i2}<ROTATE>false</ROTATE>",
            f"{indent}</{tag}>",
        ]
    )
    return lines


def export_bazis_raskroy_xml(spec: FurnitureSpec, out_path: str | Path) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    mats = spec.materials_used()
    used_edges: List[EdgeCode] = []
    for p in spec.panels:
        for ec in (p.edges.x1, p.edges.x2, p.edges.y1, p.edges.y2):
            if ec != "none" and ec not in used_edges:
                used_edges.append(ec)

    # Expand every board individually (BAZIS-Raskroy rule: QTY=1 per BOARDSMP, 2 blanks for gluing36)
    boards_expanded: List[tuple[PanelDef, int, bool]] = []
    for p in spec.panels:
        for idx in range(p.qty):
            boards_expanded.append((p, idx + 1, False))
            if p.gluing36:
                boards_expanded.append((p, idx + 1, True))

    lines: List[str] = [
        '<?xml version="1.0" encoding="windows-1251"?>',
        f'<PROJECT version="2" subver="7" name="{xml_escape(spec.title)}" code="{xml_escape(spec.order_number)}">',
        "  <MATERIALROOTNODE>",
        "    <COREBOARDMAT>",
        f"      <QTY>{len(mats)}</QTY>",
    ]
    for mat in mats.values():
        lines.extend(_bazis_core_mat_xml(mat, "      ", tag="MATERIALCORE"))
    lines.extend(
        [
            "    </COREBOARDMAT>",
            "    <EDGEBOARDMAT>",
            f"      <QTY>{len(used_edges)}</QTY>",
        ]
    )
    for ec in used_edges:
        lines.extend(_bazis_edge_mat_xml(ec, "      ", tag="MATERIALOUTER"))
    lines.extend(
        [
            "    </EDGEBOARDMAT>",
            "  </MATERIALROOTNODE>",
            "  <BOARDROOTNODE>",
            "    <SMPBOARDS>",
            f"      <QTY>{len(boards_expanded)}</QTY>",
        ]
    )

    for p, inst_i, is_layer2 in boards_expanded:
        mat = mats[p.material_id]
        bx, by = p.blank_cut_size_mm(spec.workshop.subtract_edge_from_blank)
        sx = p.length_x_mm
        sy = p.width_y_mm
        sq_m2 = (bx * by) / 1_000_000.0
        suffix = f" #{inst_i}" if p.qty > 1 else ""
        layer_tag = " (слой 2)" if is_layer2 else (" (слой 1)" if p.gluing36 else "")
        bname = xml_escape(f"{p.name}{suffix}{layer_tag}")
        bcode = xml_escape(f"{p.code}{f'.{inst_i}' if p.qty > 1 else ''}{'B' if is_layer2 else ('A' if p.gluing36 else '')}")
        perim = 2.0 * (sx + sy)

        # Edge banding on glued pairs applies to the finished glued assembly (show on layer 1 only in BAZIS)
        ex1: EdgeCode = "none" if is_layer2 else p.edges.x1
        ex2: EdgeCode = "none" if is_layer2 else p.edges.x2
        ey1: EdgeCode = "none" if is_layer2 else p.edges.y1
        ey2: EdgeCode = "none" if is_layer2 else p.edges.y2

        lines.extend(
            [
                "      <BOARDSMP>",
                f"        <NAME>{bname}</NAME>",
                f"        <CODE>{bcode}</CODE>",
                "        <QTY>1</QTY>",
                f"        <SIZEX>{_fmt_num(sx)}</SIZEX>",
                f"        <SIZEY>{_fmt_num(sy)}</SIZEY>",
                f"        <THICKNESS>{_fmt_num(p.thickness_z_mm)}</THICKNESS>",
                f"        <BLANKSIZEX>{_fmt_num(bx)}</BLANKSIZEX>",
                f"        <BLANKSIZEY>{_fmt_num(by)}</BLANKSIZEY>",
            ]
        )
        lines.extend(_bazis_core_mat_xml(mat, "        ", tag="BOARDMATERIALCORE"))
        if mat.has_grain:
            lines.append("        <TEXTUREANG>0</TEXTUREANG>")
        lines.extend(
            [
                f"        <COREMATERIALSQUARE>{sq_m2:.3f}</COREMATERIALSQUARE>",
                f"        <LENGTHCORECUTTING>{_fmt_num(bx)}</LENGTHCORECUTTING>",
                f"        <WIDTHCORECUTTING>{_fmt_num(by)}</WIDTHCORECUTTING>",
                "        <NOTCH><QTY>0</QTY></NOTCH>",
                "        <MILLING><QTY>0</QTY></MILLING>",
                "        <SAWCUT><QTY>0</QTY></SAWCUT>",
                "        <SAWCUT_1><QTY>0</QTY></SAWCUT_1>",
                "        <BOARDCONTOUR>",
                "          <ITEMSEXT>",
                "            <QTY>4</QTY>",
                f"            <PERIMETER>{_fmt_num(perim)}</PERIMETER>",
            ]
        )
        # 4 contour segments matching dowelcraft winding: 0=BOT(X1), 1=LEFT(Y1), 2=TOP(X2), 3=RIGHT(Y2)
        segs = [
            (0, sx, (sx, 0), (0, 0)),
            (1, sy, (0, 0), (0, sy)),
            (2, sx, (0, sy), (sx, sy)),
            (3, sy, (sx, sy), (sx, 0)),
        ]
        for s_idx, s_len, (x0, y0), (x1, y1) in segs:
            lines.extend(
                [
                    "            <CONTITEMPLINE>",
                    f"              <INDEX>{s_idx}</INDEX>",
                    f"              <PERIMETER>{_fmt_num(s_len)}</PERIMETER>",
                    "              <BODY>",
                    f"                <VERTEXPLINE><INDEX>0</INDEX><X>{_fmt_num(x0)}</X><Y>{_fmt_num(y0)}</Y><Z>0</Z></VERTEXPLINE>",
                    f"                <VERTEXPLINE><INDEX>1</INDEX><X>{_fmt_num(x1)}</X><Y>{_fmt_num(y1)}</Y><Z>0</Z></VERTEXPLINE>",
                    "              </BODY>",
                    "            </CONTITEMPLINE>",
                ]
            )
        lines.extend(
            [
                "          </ITEMSEXT>",
                "        </BOARDCONTOUR>",
                "        <DRILLING>",
                "          <FACEDRILLING><QTY>0</QTY></FACEDRILLING>",
                "          <BACKDRILLING><QTY>0</QTY></BACKDRILLING>",
                "          <EDGEDRILLING><QTY>0</QTY></EDGEDRILLING>",
                "        </DRILLING>",
            ]
        )
        lines.extend(_bazis_board_edge_xml("EDGEBOT", 0, ex1, "        "))
        lines.extend(_bazis_board_edge_xml("EDGELEFT", 1, ey1, "        "))
        lines.extend(_bazis_board_edge_xml("EDGETOP", 2, ex2, "        "))
        lines.extend(_bazis_board_edge_xml("EDGERIGHT", 3, ey2, "        "))
        lines.append("      </BOARDSMP>")

    lines.extend(
        [
            "    </SMPBOARDS>",
            "    <FIGBOARDS><QTY>0</QTY></FIGBOARDS>",
            "    <BENTBOARDS><QTY>0</QTY></BENTBOARDS>",
            "  </BOARDROOTNODE>",
            "  <BINDINGROOTNODE>",
            "    <AXISSYM><QTY>0</QTY></AXISSYM>",
            "    <FASTENINGANGLES><QTY>0</QTY></FASTENINGANGLES>",
            "    <ARBITRARYBND><QTY>0</QTY></ARBITRARYBND>",
            "    <COMPANENTRYBND><QTY>0</QTY></COMPANENTRYBND>",
            "  </BINDINGROOTNODE>",
            "</PROJECT>",
        ]
    )

    xml_text = "\r\n".join(lines) + "\r\n"
    out_path.write_bytes(xml_text.encode("cp1251", errors="replace"))
    return out_path


# ---------------------------------------------------------------------------
# 4. Vector SVG Cutting Maps + Printable HTML Report with Labels (Бирки)
# ---------------------------------------------------------------------------


def _edge_stroke_color(code: EdgeCode) -> tuple[str, float]:
    if code == "2/42":
        return ("#B91C1C", 14.0)  # Deep red for 36mm 2/42
    if code == "2/22":
        return ("#D97706", 11.0)  # Amber/orange for 2/22
    if code in ("1/22", "0.4/22"):
        return ("#2563EB", 7.0)  # Blue for 1/22 or 0.4/22
    return ("", 0.0)


def _render_blank_svg(b: PlacedBlank, mat: SheetMaterialSpec) -> List[str]:
    fill = "#F3E5D0" if mat.kind == "ldsp" and mat.has_grain else ("#FFFFFF" if mat.kind == "ldsp" else "#EFE8DC")
    if b.is_gluing_second_layer:
        fill = "#EAD2B3"
    x, y, w, h = b.x_mm, b.y_mm, b.placed_len_mm, b.placed_wid_mm
    parts: List[str] = [
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
        f'fill="{fill}" stroke="#2A2622" stroke-width="4" />'
    ]

    # Map logical edges to placed orientation
    top_e = b.edges.y1 if b.rotated else b.edges.x1
    bot_e = b.edges.y2 if b.rotated else b.edges.x2
    left_e = b.edges.x2 if b.rotated else b.edges.y1
    right_e = b.edges.x1 if b.rotated else b.edges.y2

    inset = 9.0
    for side, ec in (("top", top_e), ("bottom", bot_e), ("left", left_e), ("right", right_e)):
        if ec == "none" or b.is_gluing_second_layer:
            continue
        col, sw = _edge_stroke_color(ec)
        if side == "top":
            parts.append(f'<line x1="{x + 6:.1f}" y1="{y + inset:.1f}" x2="{x + w - 6:.1f}" y2="{y + inset:.1f}" stroke="{col}" stroke-width="{sw}" />')
        elif side == "bottom":
            parts.append(f'<line x1="{x + 6:.1f}" y1="{y + h - inset:.1f}" x2="{x + w - 6:.1f}" y2="{y + h - inset:.1f}" stroke="{col}" stroke-width="{sw}" />')
        elif side == "left":
            parts.append(f'<line x1="{x + inset:.1f}" y1="{y + 6:.1f}" x2="{x + inset:.1f}" y2="{y + h - 6:.1f}" stroke="{col}" stroke-width="{sw}" />')
        elif side == "right":
            parts.append(f'<line x1="{x + w - inset:.1f}" y1="{y + 6:.1f}" x2="{x + w - inset:.1f}" y2="{y + h - 6:.1f}" stroke="{col}" stroke-width="{sw}" />')

    cx = x + w / 2.0
    cy = y + h / 2.0
    font_main = min(46.0, max(24.0, min(w, h) * 0.22))
    font_sub = min(32.0, max(18.0, font_main * 0.72))
    dim_str = f"{_fmt_num(w)}×{_fmt_num(h)}" + (" ↻" if b.rotated else "")
    parts.append(
        f'<text x="{cx:.1f}" y="{cy - font_sub * 0.35:.1f}" text-anchor="middle" '
        f'font-family="Segoe UI, Arial, sans-serif" font-size="{font_main:.0f}" font-weight="700" fill="#1F1C18">'
        f"{html.escape(b.instance_label)}</text>"
    )
    parts.append(
        f'<text x="{cx:.1f}" y="{cy + font_sub * 0.95:.1f}" text-anchor="middle" '
        f'font-family="Consolas, monospace" font-size="{font_sub:.0f}" fill="#4A443C">'
        f"{html.escape(dim_str)}</text>"
    )
    return parts


def render_sheet_svg(sheet: SheetLayout, title_prefix: str = "") -> str:
    mat = sheet.material
    sw = mat.sheet_length_mm
    sh = mat.sheet_width_mm
    pad_top = 130
    pad_x = 60
    pad_bot = 80
    vb_w = sw + 2 * pad_x
    vb_h = sh + pad_top + pad_bot

    lines: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vb_w} {vb_h}" width="100%" style="max-width:1100px;height:auto;background:#FAFAF8;border:1px solid #D6D3CD;border-radius:8px;">',
        f'<text x="{pad_x}" y="52" font-family="Segoe UI, Arial, sans-serif" font-size="42" font-weight="700" fill="#18181B">'
        f'{html.escape(f"{title_prefix}Лист {sheet.sheet_index}: {mat.code} {mat.name} ({int(mat.thickness_mm)} мм)")}</text>',
        f'<text x="{pad_x}" y="98" font-family="Segoe UI, Arial, sans-serif" font-size="30" fill="#52525B">'
        f'Формат {sw}×{sh} мм | Опиловка {int(sheet.trim_mm)} мм | Пропил {int(sheet.kerf_mm)} мм | '
        f'Занято по ширине: {int(round(sheet.occupied_width_mm))} мм | Рез: {sheet.cut_lines_meters:.2f} м.п. | '
        f'{"Текстура вдоль X →" if mat.has_grain else "Без направления текстуры (поворот 90° разрешён)"}</text>',
        f'<g transform="translate({pad_x},{pad_top})">',
        # Full stock sheet
        f'<rect x="0" y="0" width="{sw}" height="{sh}" fill="#E4E4E7" stroke="#3F3F46" stroke-width="6" />',
        # Billed strip zone
        f'<rect x="0" y="0" width="{sw}" height="{sheet.occupied_width_mm:.1f}" fill="#D6D3CD" opacity="0.7" />',
        # Usable area inside trim
        f'<rect x="{sheet.trim_mm}" y="{sheet.trim_mm}" width="{sheet.usable_length_mm}" height="{sheet.usable_width_mm}" '
        f'fill="none" stroke="#71717A" stroke-width="3" stroke-dasharray="18,12" />',
        # Unbilled free remainder line
        f'<line x1="0" y1="{sheet.occupied_width_mm:.1f}" x2="{sw}" y2="{sheet.occupied_width_mm:.1f}" '
        f'stroke="#16A34A" stroke-width="6" stroke-dasharray="22,12" />',
    ]

    rem = sh - sheet.occupied_width_mm
    if rem > 120:
        lines.append(
            f'<text x="{sw / 2:.1f}" y="{sheet.occupied_width_mm + rem / 2:.1f}" text-anchor="middle" '
            f'font-family="Segoe UI, Arial, sans-serif" font-size="44" fill="#15803D">'
            f'Свободный остаток листа: {sw} × {int(round(rem))} мм</text>'
        )

    # Strip boundary lines
    for strip in sheet.strips:
        y_end = strip.y_start_mm + strip.height_y_mm
        lines.append(
            f'<line x1="{sheet.trim_mm}" y1="{y_end:.1f}" x2="{sw - sheet.trim_mm}" y2="{y_end:.1f}" '
            f'stroke="#64748B" stroke-width="3" stroke-dasharray="10,10" />'
        )
        for b in strip.blanks:
            lines.extend(_render_blank_svg(b, mat))

    # Axis ruler labels
    lines.append(
        f'<text x="{sw / 2:.1f}" y="{sh + 52}" text-anchor="middle" font-family="Consolas, monospace" font-size="32" fill="#3F3F46">'
        f'Длина листа X = {sw} мм {"(вдоль текстуры →)" if mat.has_grain else ""}</text>'
    )
    lines.append("</g></svg>")
    return "\n".join(lines)


def export_cutting_maps_and_html(
    spec: FurnitureSpec,
    estimate: OrderEstimate,
    out_dir: str | Path,
) -> Dict[str, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written: Dict[str, Path] = {}
    svg_blocks: List[str] = []

    for msum in estimate.materials:
        mat = msum.material
        mat_svgs: List[str] = []
        for sheet in msum.plan.sheets:
            svg_code = render_sheet_svg(sheet)
            fname = (
                f"cutting_map_{mat.id}.svg"
                if len(msum.plan.sheets) == 1
                else f"cutting_map_{mat.id}_sheet{sheet.sheet_index}.svg"
            )
            fpath = out_dir / fname
            fpath.write_text(svg_code, encoding="utf-8")
            written[fname] = fpath
            mat_svgs.append(svg_code)

        comp_rows = "".join(
            f"<tr><td>{html.escape(str(c['heuristic']))}</td>"
            f"<td>{c['sheets']}</td>"
            f"<td>{int(round(float(c['occupied_width_mm'])))} мм</td>"
            f"<td>{float(c['cut_meters']):.2f} м.п.</td>"
            f"<td>{c['efficiency_pct']}%</td></tr>"
            for c in msum.plan.heuristic_comparisons
        )
        svg_blocks.append(
            f"""
            <section class="mat-section">
              <h2>{html.escape(mat.code)} — {html.escape(mat.name)} ({int(mat.thickness_mm)} мм)</h2>
              <p class="meta">
                Алгоритм-победитель: <strong>{html.escape(msum.plan.heuristic_name)}</strong> ·
                Заготовок: <strong>{msum.plan.total_blanks}</strong> ·
                {html.escape(msum.billed_note)} ·
                КИМ по полосе: <strong>{msum.plan.efficiency_pct}%</strong> ·
                Сумма по материалу: <strong>{msum.subtotal_byn:.2f} BYN</strong>
              </p>
              {"".join(mat_svgs)}
              <details>
                <summary>Сравнение {len(msum.plan.heuristic_comparisons)} гильотинных эвристик для {html.escape(mat.code)}</summary>
                <table class="mini">
                  <thead><tr><th>Эвристика</th><th>Листов</th><th>Занятая ширина</th><th>Длина реза</th><th>КИМ</th></tr></thead>
                  <tbody>{comp_rows}</tbody>
                </table>
              </details>
            </section>
            """
        )

    # Build printable sticker labels (Бирки) for every blank
    label_cards: List[str] = []
    mats = spec.materials_used()
    for msum in estimate.materials:
        for sheet in msum.plan.sheets:
            for b in sheet.blanks:
                e_str = " · ".join(
                    f"{k.upper()}:{v}"
                    for k, v in b.edges.as_dict().items()
                    if v != "none"
                ) or "без кромки"
                if b.is_gluing_second_layer:
                    e_str = "слой 2 под склейку 18+18"
                label_cards.append(
                    f"""
                    <div class="sticker">
                      <div class="st-head"><strong>{html.escape(b.instance_label)}</strong><span>{html.escape(msum.material.code)}</span></div>
                      <div class="st-name">{html.escape(b.panel_name)}</div>
                      <div class="st-dim">Готовый: {_fmt_num(b.finished_x_mm)}×{_fmt_num(b.finished_y_mm)} мм · Пил: {_fmt_num(b.placed_len_mm)}×{_fmt_num(b.placed_wid_mm)}</div>
                      <div class="st-edge">Кромка: {html.escape(e_str)}</div>
                    </div>
                    """
                )

    cost_rows = "".join(
        f"<tr><td>{html.escape(i.category)}</td><td>{html.escape(i.label)}</td>"
        f"<td class='num'>{i.quantity} {html.escape(i.unit)}</td>"
        f"<td class='num'>{i.unit_price_byn:.2f}</td>"
        f"<td class='num'><strong>{i.total_byn:.2f}</strong></td></tr>"
        for i in estimate.all_line_items
    )

    html_doc = f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8" />
  <title>Карты раскроя и смета — {html.escape(spec.title)}</title>
  <style>
    body {{ font-family: "Segoe UI", Arial, sans-serif; margin: 24px auto; max-width: 1140px; color: #18181B; background: #FFF; line-height: 1.45; }}
    h1 {{ margin: 0 0 6px; font-size: 24px; }}
    h2 {{ margin: 26px 0 8px; font-size: 18px; border-bottom: 2px solid #E4E4E7; padding-bottom: 4px; }}
    .subtitle {{ color: #52525B; margin: 0 0 18px; font-size: 14px; }}
    .legend {{ display: flex; gap: 18px; flex-wrap: wrap; background: #F4F4F5; padding: 10px 14px; border-radius: 8px; font-size: 13px; margin-bottom: 18px; }}
    .swatch {{ display: inline-block; width: 16px; height: 6px; vertical-align: middle; margin-right: 6px; border-radius: 2px; }}
    .meta {{ font-size: 13px; color: #3F3F46; margin: 4px 0 12px; }}
    table {{ width: 100%; border-collapse: collapse; margin: 12px 0 20px; font-size: 13px; }}
    th, td {{ border: 1px solid #D4D4D8; padding: 6px 8px; text-align: left; }}
    th {{ background: #F4F4F5; }}
    td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    .stickers {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 12px; }}
    .sticker {{ border: 1px dashed #71717A; padding: 8px 10px; border-radius: 4px; font-size: 11px; break-inside: avoid; }}
    .st-head {{ display: flex; justify-content: space-between; font-size: 12px; margin-bottom: 3px; }}
    .st-name {{ font-weight: 600; margin-bottom: 3px; }}
    .st-dim {{ font-family: Consolas, monospace; color: #27272A; }}
    .st-edge {{ color: #52525B; margin-top: 2px; }}
    .mat-section {{ page-break-inside: avoid; margin-bottom: 28px; }}
    details {{ margin-top: 8px; font-size: 12px; color: #52525B; }}
    @media print {{ body {{ margin: 10mm; }} details {{ display: none; }} .page-break {{ page-break-before: always; }} }}
  </style>
</head>
<body>
  <h1>{html.escape(spec.title)} — Карты раскроя и спецификация</h1>
  <p class="subtitle">
    Заказ № {html.escape(spec.order_number)} · Габариты корпуса: {int(spec.overall_body_mm[0])}×{int(spec.overall_body_mm[1])}×{int(spec.overall_body_mm[2])} мм
    (с ручками: {int(spec.overall_with_hardware_mm[0])}×{int(spec.overall_with_hardware_mm[1])}×{int(spec.overall_with_hardware_mm[2])} мм) ·
    Предварительная смета PROraspil.by (плиты+услуги): <strong>{estimate.sheets_and_services_total_byn:.2f} BYN</strong> ·
    Всего с фурнитурой: <strong>{estimate.grand_total_byn:.2f} BYN</strong>
  </p>
  <div class="legend">
    <span><i class="swatch" style="background:#B91C1C"></i>Кромка ПВХ 2/42 (склейка 36 мм)</span>
    <span><i class="swatch" style="background:#D97706"></i>Кромка ПВХ 2/22 (лицевая 2 мм)</span>
    <span><i class="swatch" style="background:#2563EB"></i>Кромка ПВХ 1/22 (техническая)</span>
    <span><i class="swatch" style="background:#16A34A"></i>Граница оплачиваемой полосы</span>
  </div>
  {"".join(svg_blocks)}
  <section class="page-break">
    <h2>Сводная смета (тарифы PROraspil.by, BYN)</h2>
    <table>
      <thead><tr><th>Категория</th><th>Позиция</th><th class="num">Кол-во</th><th class="num">Тариф</th><th class="num">Сумма, BYN</th></tr></thead>
      <tbody>
        {cost_rows}
        <tr><td colspan="4"><strong>ИТОГО плитные материалы + распил + кромление + склейка</strong></td><td class="num"><strong>{estimate.sheets_and_services_total_byn:.2f}</strong></td></tr>
        <tr><td colspan="4"><strong>ВСЕГО с фурнитурой (ориентировочно)</strong></td><td class="num"><strong>{estimate.grand_total_byn:.2f}</strong></td></tr>
      </tbody>
    </table>
  </section>
  <section class="page-break">
    <h2>Бирки на детали для распиловщика и сборки ({len(label_cards)} шт.)</h2>
    <div class="stickers">{"".join(label_cards)}</div>
  </section>
</body>
</html>
"""
    html_path = out_dir / "cutting_report.html"
    html_path.write_text(html_doc, encoding="utf-8")
    written["cutting_report.html"] = html_path
    return written


# ---------------------------------------------------------------------------
# 5. Human-readable Russian Production & Assembly Specification (.md)
# ---------------------------------------------------------------------------


def export_specification_md(
    spec: FurnitureSpec,
    estimate: OrderEstimate,
    out_path: str | Path,
) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines: List[str] = [
        f"# Спецификация и карта раскроя — {spec.title}",
        "",
        f"- **Проект / Заказ:** `{spec.project_id}` / `{spec.order_number}`",
        f"- **Габариты корпуса:** `{int(spec.overall_body_mm[0])} × {int(spec.overall_body_mm[1])} × {int(spec.overall_body_mm[2])} мм` (с ручками: `{int(spec.overall_with_hardware_mm[0])} × {int(spec.overall_with_hardware_mm[1])} × {int(spec.overall_with_hardware_mm[2])} мм`)",
        f"- **Параметры цеха:** пропил `{int(spec.workshop.kerf_mm)} мм`, опиловка листа `{int(spec.workshop.trim_mm)} мм`, автовычет толщины кромки из пильного размера: `{'да' if spec.workshop.subtract_edge_from_blank else 'нет'}`.",
        f"- **Предварительная смета PROraspil.by (материалы + распил + кромка + склейка):** **{estimate.sheets_and_services_total_byn:.2f} BYN**",
        f"- **Ориентировочно фурнитура и крепёж:** **{estimate.hardware_total_byn:.2f} BYN**",
        f"- **Итого по проекту:** **{estimate.grand_total_byn:.2f} BYN**",
        "",
        "## 1. Деталировка по материалам",
        "",
    ]

    for msum in estimate.materials:
        mat = msum.material
        lines.extend(
            [
                f"### {mat.code} — {mat.name} ({int(mat.thickness_mm)} мм)",
                f"- Раскрой: **{len(msum.plan.sheets)} л.** ({msum.billed_note}), алгоритм `{msum.plan.heuristic_name}`, КИМ `{msum.plan.efficiency_pct}%`, рез `{msum.straight_cut_m:.2f} м.п.`, сумма `{msum.subtotal_byn:.2f} BYN`.",
                "",
                "| Код | Деталь | Готовый X×Y, мм | Пил X×Y, мм | Кол-во (загот.) | X1 | X2 | Y1 | Y2 | Примечание |",
                "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |",
            ]
        )
        for p in msum.panels:
            bx, by = p.blank_cut_size_mm(spec.workshop.subtract_edge_from_blank)
            qty_str = f"{p.qty} ({p.total_blank_layers})" if p.gluing36 else str(p.qty)
            lines.append(
                f"| `{p.code}` | {p.name} | {_fmt_num(p.length_x_mm)}×{_fmt_num(p.width_y_mm)} | "
                f"{_fmt_num(bx)}×{_fmt_num(by)} | {qty_str} | "
                f"{_format_edge_for_blank(p.edges.x1) or '—'} | {_format_edge_for_blank(p.edges.x2) or '—'} | "
                f"{_format_edge_for_blank(p.edges.y1) or '—'} | {_format_edge_for_blank(p.edges.y2) or '—'} | "
                f"{_build_proraspil_row_note(p, int(mat.thickness_mm))} |"
            )
        lines.append("")

    lines.extend(
        [
            "## 2. Ведомость фурнитуры и крепежа",
            "",
            "| Код | Наименование | Характеристики | Кол-во | Ед. | Ориент. сумма, BYN | Примечание |",
            "| :--- | :--- | :--- | :---: | :---: | :---: | :--- |",
        ]
    )
    for hw in spec.hardware:
        lines.append(
            f"| `{hw.code}` | {hw.name} | {hw.spec} | {hw.qty} | {hw.unit} | "
            f"{hw.qty * hw.unit_price_byn:.2f} | {hw.note} |"
        )
    lines.append("")

    if spec.assembly_steps:
        lines.extend(["## 3. Порядок сборки", ""])
        for idx, step in enumerate(spec.assembly_steps, start=1):
            lines.append(f"{idx}. {step}")
        lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path
