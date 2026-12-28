import json
import shutil
from datetime import date
from pathlib import Path
from typing import Any

from dexa_tool.config import AppConfig
from dexa_tool.formatters import (
    format_geboortedatum,
    format_gewicht,
    format_scan_datum,
    heeft_getallen,
    vertaal_roi_type,
)
from dexa_tool.mdb_export import NEEDED_COLUMNS, export_filtered_csv

HIP_FIELDS = [
    "NECK_AREA", "NECK_BMC", "TROCH_AREA", "TROCH_BMC",
    "INTER_AREA", "INTER_BMC", "HTOT_AREA", "HTOT_BMC",
]
SPINE_FIELDS = [
    "L1_AREA", "L1_BMC", "L2_AREA", "L2_BMC",
    "L3_AREA", "L3_BMC", "L4_AREA", "L4_BMC",
]


def build_records_from_tables(
    tables_data: dict[str, list[dict[str, str]]],
    cutoff_yy: int = 15,
) -> list[dict[str, Any]]:
    patients = {r["PATIENT_KEY"]: r for r in tables_data.get("PATIENT", []) if r.get("PATIENT_KEY")}
    scan_by_patient = {r["PATIENT_KEY"]: r for r in tables_data.get("ScanAnalysis", []) if r.get("PATIENT_KEY")}
    hip_by_patient = {
        r["PATIENT_KEY"]: r for r in tables_data.get("Hip", [])
        if r.get("PATIENT_KEY") and heeft_getallen(r, HIP_FIELDS)
    }
    spine_by_patient = {
        r["PATIENT_KEY"]: r for r in tables_data.get("Spine", [])
        if r.get("PATIENT_KEY") and heeft_getallen(r, SPINE_FIELDS)
    }

    by_patient: dict[str, dict[str, Any]] = {}
    all_keys = list(dict.fromkeys(
        list(scan_by_patient.keys()) + list(hip_by_patient.keys()) + list(spine_by_patient.keys())
    ))

    for pk in all_keys:
        pat = patients.get(pk, {})
        sa = scan_by_patient.get(pk, {})
        hip = hip_by_patient.get(pk, {})
        spine = spine_by_patient.get(pk, {})
        if not hip and not spine:
            continue

        scan_datum = (
            format_scan_datum(sa.get("SCAN_DATE"))
            or format_scan_datum(hip.get("SCAN_DATE"))
            or format_scan_datum(spine.get("SCAN_DATE"))
        )
        ref_date = date.fromisoformat(scan_datum) if scan_datum else None
        k_val, d0_val = sa.get("K") or "", sa.get("D0") or ""

        by_patient[pk] = {
            "naam": pat.get("LAST_NAME") or None,
            "gebdat": format_geboortedatum(pat.get("BIRTHDATE"), cutoff_yy, ref_date),
            "sexe": pat.get("SEX") or None,
            "lengte": pat.get("HEIGHT") or None,
            "gewicht": format_gewicht(pat.get("WEIGHT")),
            "etniciteit": pat.get("ETHNICITY") or None,
            "identifier1": pat.get("IDENTIFIER1") or None,
            "identifier2": pat.get("IDENTIFIER2") or None,
            "scandatum": scan_datum,
            "neckarea": hip.get("NECK_AREA") or None,
            "neckbmc": hip.get("NECK_BMC") or None,
            "trocharea": hip.get("TROCH_AREA") or None,
            "trochbmc": hip.get("TROCH_BMC") or None,
            "interarea": hip.get("INTER_AREA") or None,
            "interbmc": hip.get("INTER_BMC") or None,
            "totalarea": hip.get("HTOT_AREA") or None,
            "totalbmc": hip.get("HTOT_BMC") or None,
            "heuplr": vertaal_roi_type(hip.get("ROI_TYPE")),
            "heup_k_waarde": hip.get("K") or k_val or None,
            "heup_d_waarde": hip.get("D0") or d0_val or None,
            "l1area": spine.get("L1_AREA") or None,
            "l1bmc": spine.get("L1_BMC") or None,
            "l2area": spine.get("L2_AREA") or None,
            "l2bmc": spine.get("L2_BMC") or None,
            "l3area": spine.get("L3_AREA") or None,
            "l3bmc": spine.get("L3_BMC") or None,
            "l4area": spine.get("L4_AREA") or None,
            "l4bmc": spine.get("L4_BMC") or None,
            "spine_k_waarde": spine.get("K") or k_val or None,
            "spine_d_waarde": spine.get("D0") or d0_val or None,
        }

    return list(by_patient.values())


def mdb_naar_json_in_watch(cfg: AppConfig, mdb_path: Path) -> Path:
    csv_tmp_dir = cfg.tmp_dir / mdb_path.stem
    out_json = cfg.watch_dir / f"{mdb_path.stem}.json"
    try:
        tables_data = {
            table: export_filtered_csv(cfg.mdb_export_exe, mdb_path, table, csv_tmp_dir / f"{table}.csv")
            for table in NEEDED_COLUMNS
        }
        records = build_records_from_tables(tables_data, cutoff_yy=cfg.cutoff_yy)
        out_json.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
        return out_json
    finally:
        if csv_tmp_dir.exists():
            shutil.rmtree(csv_tmp_dir, ignore_errors=True)