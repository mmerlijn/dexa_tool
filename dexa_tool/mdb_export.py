import csv
import subprocess
from pathlib import Path

NEEDED_COLUMNS: dict[str, list[str]] = {
    "PATIENT": [
        "PATIENT_KEY", "LAST_NAME", "BIRTHDATE", "SEX", "HEIGHT",
        "WEIGHT", "ETHNICITY", "IDENTIFIER1", "IDENTIFIER2",
    ],
    "ScanAnalysis": ["PATIENT_KEY", "SCANID", "SCAN_DATE", "K", "D0"],
    "Hip": [
        "PATIENT_KEY", "SCANID", "SCAN_DATE", "NECK_AREA", "NECK_BMC",
        "TROCH_AREA", "TROCH_BMC", "INTER_AREA", "INTER_BMC",
        "HTOT_AREA", "HTOT_BMC", "ROI_TYPE", "K", "D0",
    ],
    "Spine": [
        "PATIENT_KEY", "SCANID", "SCAN_DATE", "L1_AREA", "L1_BMC",
        "L2_AREA", "L2_BMC", "L3_AREA", "L3_BMC", "L4_AREA", "L4_BMC",
        "K", "D0",
    ],
}


def export_filtered_csv(exe_path: str, mdb_path: Path, table: str, dest_csv: Path) -> list[dict[str, str]]:
    proc = subprocess.run(
        [exe_path, str(mdb_path), table],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    wanted = NEEDED_COLUMNS[table]
    reader = csv.DictReader(proc.stdout.splitlines())
    keep_cols = [c for c in wanted if c in (reader.fieldnames or [])]
    rows = [{col: (row.get(col) or "").strip() for col in keep_cols} for row in reader]

    dest_csv.parent.mkdir(parents=True, exist_ok=True)
    with dest_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=keep_cols)
        writer.writeheader()
        writer.writerows(rows)
    return rows