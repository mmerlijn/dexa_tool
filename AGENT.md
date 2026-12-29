# AGENT.md

 Richtlijnen voor AI-agents die wijzigingen aanbrengen in **DexaTool**.

## Architectuur
- `main.py` — Startpunt van de applicatie.
- `dexa_tool/`
  - `__init__.py` — Pakketmarkering.
  - `config.py` — Laden/valideren van `config.ini` (`AppConfig`) en logger-setup (`dexa_gui.log`).
  - `formatters.py` — Hulpfuncties voor opmaak en timestamps.
  - `mdb_export.py` — Export/conversie van `.mdb` naar `.json`.
  - `converter.py` — Aanvullende conversielogica.
  - `converter_dicom.py` — DICOM-detectie, PNG-conversie, bijsnijden bij hoogte < 1500 (`(11, 174, 1170, 1060)`) en unieke bestandsnaamgeving (`generated_png` in metadata).
  - `uploader.py` — API-calls (`post_json`, `post_dicom_batch`), multipart-veld `images[]`, `metadata`-JSON, `finalize_file`.
  - `pipeline.py` — Orkestratie van de 4 stappen, chunking van DICOM-batches, per-batch finaliseren en opruimen van `tmp/dicom_png` in `finally:`.
  - `gui.py` — Tkinter-GUI (`DexaApp`), achtergrondthread/queue-logging, **Format en verstuur** en **Open log** (`notepad.exe`).

## Kritieke afspraken (niet breken)
1. **Multipart-contract met Laravel 13:**
   - DICOM-PNG's gaan als herhaalde multipart-parts onder de veldnaam `images[]`.
   - Metadata gaat als JSON-string in `data["metadata"]` met `generated_png` gelijk aan de exacte PNG-bestandsnaam.
   - Header `User-Agent: DexaDataUploader` behouden.
2. **Unieke DICOM-bestandsnamen:**
   - Gebruik geen `Path.stem` (kapt af op eerste punt bij `SC.1.2.840...`). Houd naamgeving + hash synchroon tussen bestand en metadata.
3. **Veilig finaliseren:**
   - Finaliseer bronbestanden pas **na** een succesvolle batch-response (`200 OK`) van de betreffende chunk.
4. **Log-discipline:**
   - Houd `pipeline.py` en `uploader.py` gericht op stappen, serverresponsen (inclusief mismatches) en fouten; vermijd ruis-dumps in productie.
5. **Tijdelijke map:**
   - `shutil.rmtree(png_tmp_dir, ignore_errors=True)` moet in `finally:` blijven staan voor productie-builds.

## Werkwijze bij aanpassingen
- Behoud de modulaire scheiding tussen GUI (`gui.py`), orkestratie (`pipeline.py`) en I/O (`uploader.py`, `converter_dicom.py`).
- Controleer bij wijzigingen aan `AppConfig` altijd backwards-compatibility met bestaande `config.ini`-bestanden (defaults/fallbacks).
- Verifieer na wijzigingen: syntax/imports, een testrun met meerdere DICOM's met gelijk prefix, en de build (`pyinstaller`).

## Dicom to PNG
 - Indien afbeelding hoogte minder is dan 1500 moet de afbeelding bijgesneden worden -> crop_box = (11, 174, 1170, 1060)
 - Volgende velden moeten uit Dicom worden uitgelezen: PatientName, PatientID, PatientBirthDate, BodyPartExamined, SOPInstanceUID, AccessionNumber, Modality, StudyDate, StudyTime
 - De uitgelezen Dicom data moet geplaats worden in 'metadata' hetgeen moet worden meegstuurd naar de server.

## mdb naar CSV naar json
- Belangrijke velden uit mdb zijn:
    - ScanAnalysis: SCAN_DATE, K, D0
    - PATIENT: LAST_NAME, BIRTHDATE, SEX, HEIGHT, WEIGHT, ETHNICITY, IDENTIFIER1, IDENTIFIER2
    - HIP: NECK_AREA, NECK_BMC, TROCH_AREA, TROCH_BMC, INTER_AREA, INTER_BMC, HTOT_AREA, HTOT_BMC, ROI_TYPE
    - SPINE: L1_AREA, L1_BMC, L2_AREA, L2_BMC, L3_AREA, L3_BMC, L4_AREA, L4_BMC
- Store in:
	    data = {'naam': LAST_NAME, 'gebdat': BIRTHDATE.strftime("%Y-%m-%d"), 'sexe': SEX, 'lengte': HEIGHT,'gewicht': WEIGHT,'etniciteit': ETHNICITY, 'identifier1': IDENTIFIER1, 'identifier2': IDENTIFIER2, 'scandatum': SCAN_DATE.strftime("%Y-%m-%d"),
		'neckarea':Hip.NECK_AREA, 'neckbmc':Hip.NECK_BMC, 'trocharea':Hip.TROCH_AREA, 'trochbmc':Hip.TROCH_BMC, 'interarea': Hip.INTER_AREA, 'interbmc':Hip.INTER_BMC, 'totalarea':Hip.HTOT_AREA, 'totalbmc':Hip.HTOT_BMC, 'heuplr': Hip.ROI_TYPE (3=>'R',2=>'L'), 'heup_k_waarde':ScanAnalysis.K, 'heup_d_waarde':ScanAnalysis.D0,
		'l1area':Spine.L1_AREA, 'l1bmc':Spine.L1_BMC, 'l2area':Spine.L2_AREA, 'l2bmc':Spine.L2_BMC, 'l3area':Spine.L3_AREA, 'l3bmc':Spine.L3_BMC, 'l4area':Spine.L4_AREA, 'l4bmc':Spine.L4_BMC, 'spine_k_waarde': ScanAnalysis.K, 'spine_d_waarde':ScanAnalysis.D0}
 - Alle data velden worden samengevoegd in een array [] en dat is de inhoud van .json file
 - Van elke patiënt is maar 1 data regel aanwezig. Bij meer gegevens altijd de laatste gebruiken.