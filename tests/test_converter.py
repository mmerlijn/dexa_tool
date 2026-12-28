from dexa_tool.converter import build_records_from_tables


def test_bundelt_heup_en_spine_en_negeert_iva():
    tables = {
        "PATIENT": [
            {
                "PATIENT_KEY": "1",
                "LAST_NAME": "Jansen",
                "BIRTHDATE": "5/12/42",
                "SEX": "F",
                "HEIGHT": "168",
                "WEIGHT": "72.36",
                "ETHNICITY": "W",
                "IDENTIFIER1": "ID1",
                "IDENTIFIER2": "ID2",
            }
        ],
        "ScanAnalysis": [
            {"PATIENT_KEY": "1", "SCANID": "S1", "SCAN_DATE": "12/1/24", "K": "1.2", "D0": "0.5"},
        ],
        "Hip": [
            {"PATIENT_KEY": "1", "SCAN_DATE": "12/1/24", "ROI_TYPE": "3", "NECK_AREA": "5.1"},
            {"PATIENT_KEY": "2", "SCAN_DATE": "12/1/24", "ROI_TYPE": "2", "NECK_AREA": ""},  # IVA / leeg
        ],
        "Spine": [
            {"PATIENT_KEY": "1", "SCAN_DATE": "12/1/24", "L1_AREA": "11.2"},
        ],
    }

    records = build_records_from_tables(tables, cutoff_yy=15)
    assert len(records) == 1
    rec = records[0]
    assert rec["gebdat"] == "1942-05-12"
    assert rec["gewicht"] == 72.4
    assert rec["heuplr"] == "R"
    assert rec["neckarea"] == "5.1"
    assert rec["l1area"] == "11.2"