import json
import logging
import shutil
from pathlib import Path
from typing import Sequence

import pydicom
import requests

from dexa_tool.config import AppConfig
from dexa_tool.converter_dicom import DicomPngResult, format_log_timestamp


def is_dicom(path: Path) -> bool:
    try:
        pydicom.dcmread(path, stop_before_pixels=True)
        return True
    except Exception:
        return False


def post_json(cfg: AppConfig, json_path: Path) -> None:
    headers = {"X-Api-Code": cfg.code} if cfg.code else {}
    with json_path.open("rb") as f:
        resp = requests.post(
            f"{cfg.api_url_dexa}/{cfg.code}",
            headers=headers,
            files={"file": (json_path.name, f, "application/json")},
            timeout=cfg.timeout_sec,
            verify=cfg.verify_ssl,
        )
    resp.raise_for_status()
    return resp.text.strip()


def post_dicom(cfg: AppConfig, dicom_path: Path) -> None:
    pydicom.dcmread(dicom_path, stop_before_pixels=True)
    headers = {"X-Api-Code": cfg.code} if cfg.code else {}
    with dicom_path.open("rb") as f:
        resp = requests.post(
            f"{cfg.api_url_dicom}/{cfg.code}",
            headers=headers,
            files={"file": (dicom_path.name, f, "application/octet-stream")},
            timeout=cfg.timeout_sec,
            verify=cfg.verify_ssl,
        )
    resp.raise_for_status()


def _build_dicom_endpoint(cfg: AppConfig) -> str:
    base = cfg.api_url_dicom.rstrip("/")
    code = cfg.code.strip().lstrip("/")
    return f"{base}/{code}" if code else base

def _chunked(seq: Sequence[DicomPngResult], size: int) -> list[Sequence[DicomPngResult]]:
    if size <= 0:
        return [seq]
    return [seq[i : i + size] for i in range(0, len(seq), size)]

def post_dicom_batches(
    cfg: AppConfig,
    items: Sequence[DicomPngResult],
    logger: logging.Logger,
) -> tuple[int, int]:
    """Stuurt items in batches. Retourneert (geslaagde_items, mislukte_items)."""
    if not items:
        return (0, 0)

    chunks = _chunked(items, cfg.dicom_batch_size)
    ok_items = 0
    failed_items = 0

    for idx, chunk in enumerate(chunks, start=1):
        logger.info("DICOM batch %d/%d versturen (%d bestanden)...", idx, len(chunks), len(chunk))
        if post_dicom_batch(cfg, chunk, logger):
            ok_items += len(chunk)
        else:
            failed_items += len(chunk)

    return (ok_items, failed_items)

def post_dicom_batch(
    cfg: AppConfig,
    items: Sequence[DicomPngResult],
    logger: logging.Logger,
) -> bool:
    if not items:
        return True

    url = _build_dicom_endpoint(cfg)
    headers = {"User-Agent": "DexaDataUploader"}
    metadata_list = [item.to_meta_dict() for item in items]

    file_handles = []
    try:
        files = []
        for item in items:
            fh = item.png_path.open("rb")
            file_handles.append(fh)
            files.append(("images[]", (item.png_path.name, fh, "image/png")))

        resp = requests.post(
            url,
            headers=headers,
            files=files,
            data={"metadata": json.dumps(metadata_list, ensure_ascii=False)},
            verify=cfg.verify_ssl,
            timeout=cfg.timeout_sec,
        )
    finally:
        for fh in file_handles:
            fh.close()

    if resp.status_code == 200:
        ts = format_log_timestamp()
        for item in items:
            logger.info(
                "succesvol verzonden: %s %s %s %s",
                ts,
                item.patient_name,
                item.patient_birthdate,
                item.body_part,
            )
        server_text = resp.text.strip()
        if server_text:
            logger.info("Server response (DICOM batch): %s", server_text)
        return True

    logger.error("Server fout: %s %s", resp.status_code, resp.text)
    return False


def finalize_file(cfg: AppConfig, path: Path, delete_after: bool) -> None:
    if cfg.store_done:
        cfg.done_dir.mkdir(parents=True, exist_ok=True)
        dest = cfg.done_dir / path.name
        if delete_after:
            shutil.move(str(path), str(dest))
        else:
            shutil.copy2(str(path), str(dest))
    elif delete_after and path.exists():
        path.unlink()