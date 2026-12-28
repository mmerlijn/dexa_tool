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