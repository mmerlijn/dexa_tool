from datetime import date, datetime


def format_scan_datum(waarde: str | None) -> str | None:
    if not waarde:
        return None
    s = waarde.strip().split(" ")[0]
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    parts = s.split("/")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        maand, dag, yy = (int(p) for p in parts)
        jaar = (2000 + yy) if yy <= 80 else (1900 + yy)
        try:
            return date(jaar, maand, dag).strftime("%Y-%m-%d")
        except ValueError:
            return s
    return s


def format_geboortedatum(
    waarde: str | None,
    cutoff_yy: int = 15,
    referentie_datum: date | None = None,
) -> str | None:
    if not waarde:
        return None
    s = waarde.strip().split(" ")[0]
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    parts = s.split("/")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        maand, dag, yy = (int(p) for p in parts)
        jaar = (2000 + yy) if yy <= cutoff_yy else (1900 + yy)
        try:
            dt = date(jaar, maand, dag)
        except ValueError:
            return s
        if referentie_datum and dt > referentie_datum:
            dt = date(jaar - 100, maand, dag)
        return dt.strftime("%Y-%m-%d")
    return s


def format_gewicht(waarde: str | None) -> float | None:
    if not waarde:
        return None
    s = waarde.strip().replace(",", ".")
    if not s:
        return None
    try:
        return round(float(s), 1)
    except ValueError:
        return None


def vertaal_roi_type(waarde: str | None) -> str | None:
    return {"3": "R", "2": "L"}.get((waarde or "").strip())


def heeft_getallen(row: dict[str, str], velden: list[str]) -> bool:
    for veld in velden:
        val = (row.get(veld) or "").strip().replace(",", ".")
        if not val:
            continue
        try:
            float(val)
            return True
        except ValueError:
            continue
    return False