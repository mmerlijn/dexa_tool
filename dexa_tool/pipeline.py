import queue
from pathlib import Path

from dexa_tool.config import load_config, setup_logger
from dexa_tool.copy import copy_incoming_files
from dexa_tool.converter import mdb_naar_json_in_watch
from dexa_tool.uploader import finalize_file, is_dicom, post_dicom, post_json, post_dicom_batches
import shutil
from dexa_tool.converter_dicom import DicomPngResult, convert_dicom_to_png

from dexa_tool.config import AppConfig
from dexa_tool.converter_dicom import DicomPngResult, convert_dicom_to_png
from dexa_tool.uploader import finalize_file, is_dicom, post_dicom_batch, post_json


def _chunk_dicom_results(
    items: list[DicomPngResult],
    batch_size: int,
) -> list[list[DicomPngResult]]:
    size = batch_size if batch_size > 0 else len(items)
    return [items[i : i + size] for i in range(0, len(items), size)]

def format_en_verstuur(ini_path: Path, log_queue: queue.Queue[str] | None = None) -> tuple[int, int]:
    cfg = load_config(ini_path)
    logger = setup_logger(cfg, log_queue)

    if cfg.incoming_dir is not None:
        try:
            copied = copy_incoming_files(cfg.incoming_dir, cfg.watch_dir)
        except (OSError, ValueError):
            logger.exception("Kopiëren van incoming_dir naar watch_dir mislukt.")
            raise
        logger.info("%d bestand(en) van incoming_dir naar watch_dir gekopieerd.", copied)

    for d in (cfg.watch_dir, cfg.done_dir, cfg.tmp_dir, cfg.log_dir):
        d.mkdir(parents=True, exist_ok=True)

    items = sorted(p for p in cfg.watch_dir.iterdir() if p.is_file())
    mdb_files = [p for p in items if p.suffix.lower() == ".mdb"]
    dicom_files = [p for p in items if p.suffix.lower() != ".json" and is_dicom(p)]

    ok_count = 0
    err_count = 0

    for mdb_path in mdb_files:
        try:
            json_path = mdb_naar_json_in_watch(cfg, mdb_path)
            logger.info("MDB geconverteerd: %s -> %s", mdb_path.name, json_path.name)
            finalize_file(cfg, mdb_path, cfg.delete_mdb_after_processing)
        except Exception as exc:
            err_count += 1
            logger.error("MDB-conversie mislukt (%s): %s", mdb_path.name, exc)

    json_files = sorted(p for p in cfg.watch_dir.iterdir() if p.is_file() and p.suffix.lower() == ".json")
    for json_path in json_files:
        try:
            response_text = post_json(cfg, json_path)
            if response_text:
                logger.info("DEXA data succesvol verzonden: %s: %s", json_path.name, response_text)
            else:
                logger.info("DEXA data succesvol verzonden: %s", json_path.name)
            finalize_file(cfg, json_path, delete_after=True)
            ok_count += 1
        except Exception as exc:
            err_count += 1
            logger.error("JSON upload mislukt (%s): %s", json_path.name, exc)

    png_tmp_dir = cfg.tmp_dir / "dicom_png"
    converted: list[DicomPngResult] = []
    try:
        for dcm_path in dicom_files:
            try:
                res = convert_dicom_to_png(dcm_path, png_tmp_dir)
                converted.append(res)
            except Exception as exc:
                err_count += 1
                logger.error("DICOM-conversie mislukt (%s): %s", dcm_path.name, exc)
        if not converted:
            logger.info("Geen geconverteerde DICOM-PNG's om te versturen.")
        else:
            # --- HIER KOMT HET DICOM-GEDEELTE ---
            batches = _chunk_dicom_results(converted, cfg.dicom_batch_size)
            total_batches = len(batches)
            for batch_idx, batch in enumerate(batches, start=1):
                logger.info(
                    "DICOM batch %d/%d versturen (%d bestanden)...",
                    batch_idx,
                    total_batches,
                    len(batch),
                )
                try:
                    ok = post_dicom_batch(cfg, batch, logger)
                except Exception as exc:
                    ok = False
                    logger.error("DICOM batch %d/%d mislukt: %s", batch_idx, total_batches, exc)
                if not ok:
                    err_count += len(batch)
                    logger.warning(
                        "Batch %d/%d niet gefinaliseerd; %d bronbestand(en) blijven in watch_dir.",
                        batch_idx,
                        total_batches,
                        len(batch),
                    )
                    continue
                for item in dict.fromkeys(r.dicom_path for r in batch):
                    try:
                        finalize_file(cfg, item, delete_after=True)
                        ok_count += 1
                    except Exception as exc:
                        err_count += 1
                        logger.error("Finaliseren mislukt (%s): %s", item.name, exc)
            # --- EINDE DICOM-GEDEELTE ---
    finally:
        shutil.rmtree(png_tmp_dir, ignore_errors=True)





#    if converted:
#        try:
#            if post_dicom_batches(cfg, converted, logger,
#                                  batch_size=cfg.dicom_batch_size):
#                for res in converted:
#                    finalize_file(cfg, res.dicom_path, cfg.delete_dicom_after_processing)
#                    ok_count += 1
#            else:
#                err_count += len(converted)
#        except Exception as exc:
#            err_count += len(converted)
#            logger.error("DICOM upload mislukt: %s", exc)
#        finally:
#            # Verwijder de tijdelijke PNG-bestanden
#            shutil.rmtree(png_tmp_dir, ignore_errors=True)

    logger.info("Klaar: %d verstuurd, %d fout(en).", ok_count, err_count)
    return ok_count, err_count