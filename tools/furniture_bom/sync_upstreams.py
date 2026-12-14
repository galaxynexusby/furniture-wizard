"""Check and synchronize upstream dependencies for furniture-wizard into PR-ready changes."""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .catalog import EDGE_SPECS, SHEET_MATERIALS, TARIFFS

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = ROOT / "tools" / "upstreams.json"
CATALOG_PY = ROOT / "tools" / "furniture_bom" / "catalog.py"
BUILDER_RB = ROOT / "tools" / "furniture_bom" / "sketchup_ruby" / "furniture_spec_builder.rb"
EXTENSIONS_DIR = ROOT / "tools" / "extensions"


@dataclass(frozen=True)
class RaspilDecor:
    material_id: str
    code: str
    name: str
    price_per_m2: float
    has_grain: bool
    sheet_length_mm: int
    sheet_width_mm: int
    swatch_hex: str
    swatch_secondary_hex: str
    sale_mode: str


def _gh_cli_api(endpoint: str) -> Optional[Any]:
    gh = shutil.which("gh")
    if not gh:
        return None
    try:
        out = subprocess.check_output([gh, "api", endpoint], stderr=subprocess.DEVNULL)
        return json.loads(out.decode("utf-8"))
    except Exception:
        return None


def github_get_json(endpoint: str, token: Optional[str] = None) -> Tuple[Optional[Any], str]:
    url = f"https://api.github.com/{endpoint.lstrip('/')}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "furniture-wizard-upstream-sync/1.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8")), "ok"
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403, 404) and not token:
            via_gh = _gh_cli_api(endpoint)
            if via_gh is not None:
                return via_gh, "ok_gh"
            return None, f"http_{exc.code}"
        if exc.code in (401, 403, 404):
            return None, f"http_{exc.code}"
        raise
    except Exception as exc:
        return None, f"error:{exc}"


def download_bytes(url: str, token: Optional[str] = None) -> bytes:
    headers = {"User-Agent": "furniture-wizard-upstream-sync/1.0"}
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def parse_raspil_catalog_ts(ts_text: str) -> Tuple[Dict[str, float], List[RaspilDecor]]:
    """Extract TARIFFS and EGGER_DECORS from raspil-by/src/lib/catalog.ts."""
    m_tariffs = re.search(r"export const TARIFFS\s*=\s*\{(.*?)\}\s*as const", ts_text, re.S)
    tariffs: Dict[str, float] = {}
    if m_tariffs:
        for k, v in re.findall(r"([a-zA-Z0-9_]+)\s*:\s*([0-9]+(?:\.[0-9]+)?)", m_tariffs.group(1)):
            tariffs[k] = float(v)

    if "export const EGGER_DECORS" not in ts_text:
        raise ValueError("EGGER_DECORS array not found in catalog.ts")

    after_decors = ts_text.split("export const EGGER_DECORS", 1)[1]
    raw_items = re.split(r"\n\s*\{\s*\n\s*id\s*:", after_decors)
    decors: List[RaspilDecor] = []
    for raw in raw_items[1:]:
        m_id = re.match(r'\s*"([^"]+)"', raw)
        if not m_id:
            continue
        ts_id = m_id.group(1)
        prefix = ts_id.split("-")[0].lower()
        mat_id = f"egger_{prefix}_18"

        def _str(field: str, default: str = "") -> str:
            m = re.search(rf'{field}\s*:\s*"([^"]*)"', raw)
            return m.group(1) if m else default

        def _num(field: str, default: float) -> float:
            m = re.search(rf"{field}\s*:\s*([0-9]+(?:\.[0-9]+)?)", raw)
            return float(m.group(1)) if m else default

        def _bool(field: str, default: bool) -> bool:
            m = re.search(rf"{field}\s*:\s*(true|false)", raw)
            return (m.group(1) == "true") if m else default

        sale_mode = _str("saleMode", "strips")
        if sale_mode not in ("strips", "half_sheet", "full_sheet"):
            sale_mode = "strips"

        decors.append(
            RaspilDecor(
                material_id=mat_id,
                code=_str("code", prefix.upper()),
                name=_str("name", prefix.upper()),
                price_per_m2=_num("pricePerM2", 30.0),
                has_grain=_bool("hasGrain", False),
                sheet_length_mm=int(_num("sheetLengthMm", 2800)),
                sheet_width_mm=int(_num("sheetWidthMm", 2070)),
                swatch_hex=_str("swatchPrimary", "#D0C8BE"),
                swatch_secondary_hex=_str("swatchSecondary", "#B8AEA2"),
                sale_mode=sale_mode,
            )
        )
    return tariffs, decors


def _replace_marker_block(text: str, start_marker: str, end_marker: str, new_body: str) -> str:
    pattern = re.compile(
        rf"([ \t]*{re.escape(start_marker)}\r?\n)(.*?)([ \t]*{re.escape(end_marker)})",
        re.S,
    )
    m = pattern.search(text)
    if not m:
        raise ValueError(f"Markers {start_marker!r}..{end_marker!r} not found")
    eol = "\r\n" if "\r\n" in text else "\n"
    body = new_body.rstrip("\r\n").replace("\n", eol) + eol
    return text[: m.start(2)] + body + text[m.start(3) :]


def _hex_to_rgb(hex_str: str) -> tuple[int, int, int]:
    s = hex_str.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _ascii_ruby_name(decor: RaspilDecor, existing_names: Dict[str, str]) -> str:
    if decor.material_id in existing_names:
        return existing_names[decor.material_id]
    return f"Egger {decor.code} 18mm"


def apply_raspil_catalog_sync(
    ts_text: str,
    catalog_py_path: Path = CATALOG_PY,
    builder_rb_path: Path = BUILDER_RB,
    dry_run: bool = False,
) -> List[str]:
    """Compare and optionally update catalog.py + furniture_spec_builder.rb from catalog.ts."""
    ts_tariffs, ts_decors = parse_raspil_catalog_ts(ts_text)
    changes: List[str] = []

    new_tariffs = dict(TARIFFS)
    tariff_map = {
        "cut18": "cut18",
        "curvedCut18": "curved_cut18",
        "edge1x22": "edge_1_22",
        "edge2x22": "edge_2_22",
        "edge2x42": "edge_2_42",
        "gluing": "gluing_36",
        "grooveDvp": "groove_dvp",
        "hingeHole35": "hinge_hole_35",
        "rounding": "rounding",
    }
    for ts_k, py_k in tariff_map.items():
        if ts_k in ts_tariffs and ts_tariffs[ts_k] != new_tariffs.get(py_k):
            changes.append(f"Tariff `{py_k}`: {new_tariffs.get(py_k)} -> {ts_tariffs[ts_k]:.2f} BYN")
            new_tariffs[py_k] = ts_tariffs[ts_k]
    if "edge1x22" in ts_tariffs and ts_tariffs["edge1x22"] != new_tariffs.get("edge_04_22"):
        changes.append(f"Tariff `edge_04_22`: {new_tariffs.get('edge_04_22')} -> {ts_tariffs['edge1x22']:.2f} BYN")
        new_tariffs["edge_04_22"] = ts_tariffs["edge1x22"]

    merged_decors: List[RaspilDecor] = []
    for d in ts_decors:
        cur = SHEET_MATERIALS.get(d.material_id)
        if cur is None:
            changes.append(f"New Egger decor `{d.material_id}` ({d.code} — {d.name}, {d.price_per_m2:.2f} BYN/m2)")
            merged_decors.append(d)
            continue

        # Preserve curated display swatch for existing decors unless missing; sync functional/pricing fields
        if cur.price_per_m2_byn != d.price_per_m2:
            changes.append(f"Price `{d.material_id}` ({d.code}): {cur.price_per_m2_byn:.2f} -> {d.price_per_m2:.2f} BYN/m2")
        if cur.has_grain != d.has_grain:
            changes.append(f"Grain `{d.material_id}`: {cur.has_grain} -> {d.has_grain}")
        if cur.sale_mode != d.sale_mode:
            changes.append(f"Sale mode `{d.material_id}`: {cur.sale_mode} -> {d.sale_mode}")
        if cur.name != d.name or cur.code != d.code:
            changes.append(f"Metadata `{d.material_id}`: {cur.code} {cur.name} -> {d.code} {d.name}")

        merged_decors.append(
            RaspilDecor(
                material_id=d.material_id,
                code=d.code,
                name=d.name,
                price_per_m2=d.price_per_m2,
                has_grain=d.has_grain,
                sheet_length_mm=d.sheet_length_mm,
                sheet_width_mm=d.sheet_width_mm,
                swatch_hex=cur.swatch_hex,
                swatch_secondary_hex=cur.swatch_secondary_hex,
                sale_mode=d.sale_mode,
            )
        )

    if not changes or dry_run:
        return changes

    # Rebuild Python catalog.py synced sections
    py_text = catalog_py_path.read_text(encoding="utf-8")
    tariff_lines = [
        f'    "{k}": {new_tariffs[k]:.2f},'
        for k in ("cut18", "curved_cut18", "edge_04_22", "edge_1_22", "edge_2_22", "edge_2_42", "gluing_36", "groove_dvp", "hinge_hole_35", "rounding")
    ]
    py_text = _replace_marker_block(py_text, "# <raspil-tariffs-start>", "# <raspil-tariffs-end>", "\n".join(tariff_lines))

    edge_price_map = {
        "none": 0.0,
        "0.4/22": new_tariffs["edge_04_22"],
        "1/22": new_tariffs["edge_1_22"],
        "2/22": new_tariffs["edge_2_22"],
        "2/42": new_tariffs["edge_2_42"],
    }
    edge_lines = []
    for code_key in ("none", "0.4/22", "1/22", "2/22", "2/42"):
        es = EDGE_SPECS[code_key]
        p = edge_price_map[code_key]
        edge_lines.append(
            f'    "{es.code}": EdgeSpec("{es.code}", "{es.label}", "{es.short_label}", '
            f'{es.thickness_mm}, {es.width_mm}, {p:.2f}, "{es.bazis_name}", {es.rgb}, "{es.proraspil_code}"),'
        )
    py_text = _replace_marker_block(py_text, "# <raspil-edges-start>", "# <raspil-edges-end>", "\n".join(edge_lines))

    decor_lines = []
    for d in merged_decors:
        extra = f', sale_mode="{d.sale_mode}"' if d.sale_mode != "strips" else ""
        decor_lines.append(
            f'    "{d.material_id}": _egger("{d.material_id}", "{d.code}", "{d.name}", '
            f'{d.price_per_m2:.2f}, {d.has_grain}, "{d.swatch_hex}", "{d.swatch_secondary_hex}"{extra}),'
        )
    py_text = _replace_marker_block(py_text, "# <raspil-decors-start>", "# <raspil-decors-end>", "\n".join(decor_lines))
    catalog_py_path.write_text(py_text, encoding="utf-8")

    # Rebuild Ruby MATERIAL_CATALOG synced section
    rb_text = builder_rb_path.read_text(encoding="utf-8")
    existing_rb_names: Dict[str, str] = {}
    for m in re.finditer(r"'(egger_[a-z0-9_]+)'\s*=>\s*\{\s*'name'\s*=>\s*'([^']+)'", rb_text):
        existing_rb_names[m.group(1)] = m.group(2)

    rb_lines = []
    for d in merged_decors:
        rb_name = _ascii_ruby_name(d, existing_rb_names)
        rgb = list(_hex_to_rgb(d.swatch_hex))
        grained = "true" if d.has_grain else "false"
        sz = f"{d.sheet_length_mm}mm x {d.sheet_width_mm}mm"
        rb_lines.append(
            f"    '{d.material_id}' => {{ 'name' => '{rb_name}', 'rgb' => {rgb!r}, "
            f"'thickness' => '18mm', 'std_sizes' => '{sz}', 'grained' => {grained} }},"
        )
    rb_text = _replace_marker_block(rb_text, "# <raspil-decors-start>", "# <raspil-decors-end>", "\n".join(rb_lines))
    builder_rb_path.write_text(rb_text, encoding="utf-8")
    return changes


def check_or_sync(
    manifest_path: Path = DEFAULT_MANIFEST,
    apply: bool = False,
    local_raspil_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    gh_token = os.environ.get("GITHUB_TOKEN") or None
    raspil_token = os.environ.get("RASPIL_BY_TOKEN") or gh_token

    report: Dict[str, Any] = {"updates_found": False, "changes_applied": [], "checks": {}}

    # 1. OpenCutList latest GitHub release
    ocl_cfg = manifest["opencutlist"]
    rel_data, rel_status = github_get_json(f"repos/{ocl_cfg['repo']}/releases/latest", gh_token)
    if rel_data:
        tag = rel_data.get("tag_name", "")
        rbz_asset = next((a for a in rel_data.get("assets", []) if a.get("name", "").endswith(".rbz")), None)
        asset_name = rbz_asset["name"] if rbz_asset else ""
        needs_ocl = bool(rbz_asset and (tag != ocl_cfg["current_tag"] or asset_name != ocl_cfg["rbz_filename"]))
        report["checks"]["opencutlist"] = {
            "status": "update_available" if needs_ocl else "up_to_date",
            "current": ocl_cfg["current_tag"],
            "latest": tag,
            "asset": asset_name,
        }
        if needs_ocl:
            report["updates_found"] = True
            if apply and rbz_asset:
                old_tag = ocl_cfg["current_tag"]
                raw_rbz = download_bytes(rbz_asset["browser_download_url"], gh_token)
                with zipfile.ZipFile(io.BytesIO(raw_rbz), "r") as zf:
                    if "ladb_opencutlist.rb" not in zf.namelist():
                        raise RuntimeError(f"Downloaded OpenCutList archive {asset_name} missing ladb_opencutlist.rb")
                for old_rbz in EXTENSIONS_DIR.glob("ladb_opencutlist-*.rbz"):
                    old_rbz.unlink()
                (EXTENSIONS_DIR / asset_name).write_bytes(raw_rbz)
                ocl_cfg["current_tag"] = tag
                ocl_cfg["rbz_filename"] = asset_name
                report["changes_applied"].append(f"OpenCutList updated: {old_tag} -> {tag} ({asset_name})")
    else:
        report["checks"]["opencutlist"] = {"status": rel_status}

    # 2. raspil-by Egger catalog + tariffs
    rcfg = manifest["raspil_by"]
    ts_text: Optional[str] = None
    remote_sha: Optional[str] = None
    raspil_status = "unknown"

    if local_raspil_dir:
        local_ts = local_raspil_dir / "src" / "lib" / "catalog.ts"
        if local_ts.exists():
            ts_text = local_ts.read_text(encoding="utf-8")
            raspil_status = "ok_local"
    if ts_text is None:
        rdata, r_stat = github_get_json(
            f"repos/{rcfg['repo']}/contents/src/lib/catalog.ts?ref={rcfg['branch']}",
            raspil_token,
        )
        if rdata and "content" in rdata:
            remote_sha = rdata.get("sha")
            ts_text = base64.b64decode(rdata["content"]).decode("utf-8")
            raspil_status = "ok_remote"
        else:
            raspil_status = f"skipped ({r_stat}: set RASPIL_BY_TOKEN for private repo access)"

    if ts_text is not None:
        cat_changes = apply_raspil_catalog_sync(ts_text, dry_run=not apply)
        sha_changed = bool(remote_sha and remote_sha != rcfg["files"].get("src/lib/catalog.ts"))
        if cat_changes:
            report["updates_found"] = True
            report["checks"]["raspil_by"] = {
                "status": "update_available",
                "source": raspil_status,
                "changes": cat_changes,
            }
            if apply:
                report["changes_applied"].extend(cat_changes)
        else:
            report["checks"]["raspil_by"] = {
                "status": "up_to_date",
                "source": raspil_status,
                "sha_changed_without_catalog_diff": sha_changed,
            }
        if apply and remote_sha and sha_changed:
            rcfg["files"]["src/lib/catalog.ts"] = remote_sha
    else:
        report["checks"]["raspil_by"] = {"status": raspil_status}

    # 3. dowelcraft BAZIS-Raskroy XML specification monitor
    dcfg = manifest["dowelcraft"]
    dowel_updates: List[str] = []
    for rel_path, old_sha in list(dcfg["files"].items()):
        cdata, c_stat = github_get_json(f"repos/{dcfg['repo']}/contents/{rel_path}?ref={dcfg['branch']}", gh_token)
        if not cdata:
            dowel_updates.append(f"{rel_path}: {c_stat}")
            continue
        new_sha = cdata.get("sha", "")
        if new_sha and new_sha != old_sha:
            report["updates_found"] = True
            msg = f"`shoman4eg/dowelcraft` modified `{rel_path}` (`{old_sha[:7]}` -> `{new_sha[:7]}`) — review `tools/furniture_bom/exporters.py` BAZIS XML schema"
            dowel_updates.append(msg)
            if apply:
                dcfg["files"][rel_path] = new_sha
                report["changes_applied"].append(msg)
    report["checks"]["dowelcraft"] = {
        "status": "update_available" if any("->" in u for u in dowel_updates) else "up_to_date",
        "details": dowel_updates,
    }

    # 4. adai-sketchup upstream ahead check
    acfg = manifest["adai_sketchup"]
    fork_owner = acfg["repo"].split("/")[0]
    up_owner = acfg["upstream_repo"].split("/")[0]
    br = acfg["branch"]
    cmp_data, cmp_stat = github_get_json(
        f"repos/{acfg['repo']}/compare/{fork_owner}:{br}...{up_owner}:{br}",
        gh_token,
    )
    if cmp_data:
        ahead_by = int(cmp_data.get("ahead_by", 0))
        commits = [c["commit"]["message"].splitlines()[0] for c in cmp_data.get("commits", [])[:5]]
        report["checks"]["adai_sketchup"] = {
            "status": "upstream_ahead" if ahead_by > 0 else "up_to_date",
            "upstream_ahead_by": ahead_by,
            "commits": commits,
        }
    else:
        report["checks"]["adai_sketchup"] = {"status": cmp_stat}

    if apply and report["changes_applied"]:
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return report


def format_report_md(report: Dict[str, Any]) -> str:
    lines = ["## Upstream Dependency Sync Report", ""]
    if report["changes_applied"]:
        lines.append("### Applied Changes in This PR")
        for item in report["changes_applied"]:
            lines.append(f"- {item}")
        lines.append("")

    lines.append("### Dependency Status")
    for name, info in report["checks"].items():
        lines.append(f"- **{name}**: `{info.get('status')}`")
        for detail in info.get("changes", []) + info.get("details", []) + info.get("commits", []):
            lines.append(f"  - {detail}")
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check/sync external furniture-wizard upstreams")
    parser.add_argument("--apply", action="store_true", help="Download/update tracked files cleanly")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--local-raspil-dir", type=Path, default=None)
    parser.add_argument("--report-md", type=Path, default=None)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(argv)

    rep = check_or_sync(manifest_path=args.manifest, apply=args.apply, local_raspil_dir=args.local_raspil_dir)
    md = format_report_md(rep)
    if args.report_md:
        args.report_md.write_text(md, encoding="utf-8")
    if args.json_out:
        args.json_out.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
