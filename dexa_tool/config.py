import configparser
import logging
import queue
import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass
class AppConfig:
    watch_dir: Path
    done_dir: Path
    tmp_dir: Path
    log_dir: Path
    mdb_export_exe: str
    api_url_dicom: str
    api_url_dexa: str
    code: str
    verify_ssl: bool
    timeout_sec: float = 30.0
    log_enabled: bool = True
    delete_dicom_after_processing: bool = True
    delete_mdb_after_processing: bool = True
    delete_log_on_start: bool = True
    store_done: bool = True
    cutoff_yy: int = 15
    dicom_batch_size: int = 12
    incoming_dir: Path | None = None


def load_config(ini_path: Path) -> AppConfig:
    cp = configparser.ConfigParser(inline_comment_prefixes=("#", ";"))
    cp.read(ini_path, encoding="utf-8")

    paths = cp["PATHS"]
    server = cp["SERVER"]
    settings = cp["SETTINGS"]

    exe_cfg = paths.get("mdb_export_exe", r"C:\mdbtools\mdb-export.exe").strip()
    exe_resolved = exe_cfg if Path(exe_cfg).exists() else (shutil.which("mdb-export.exe") or exe_cfg)
    incoming_dir = paths.get("incoming_dir")
    if incoming_dir is not None and not incoming_dir.strip():
        raise ValueError("incoming_dir mag niet leeg zijn.")

    return AppConfig(
        watch_dir=Path(paths["watch_dir"]),
        done_dir=Path(paths["done_dir"]),
        tmp_dir=Path(paths["tmp_dir"]),
        log_dir=Path(paths["log_dir"]),
        mdb_export_exe=exe_resolved,
        api_url_dicom=server["api_url_dicom"].strip(),
        api_url_dexa=server["api_url_dexa"].strip(),
        code=server.get("code", "").strip(),
        verify_ssl=server.getboolean("verify_ssl", fallback=True),
        timeout_sec=server.getfloat("timeout_sec", fallback=30.0),
        log_enabled=settings.getboolean("log", fallback=True),
        delete_dicom_after_processing=settings.getboolean("delete_dicom_after_processing", fallback=True),
        delete_mdb_after_processing=settings.getboolean("delete_mdb_after_processing", fallback=True),
        delete_log_on_start=settings.getboolean("delete_log_on_start", fallback=True),
        store_done=settings.getboolean("store_done", fallback=True),
        cutoff_yy=settings.getint("cutoff_yy", fallback=15),
        dicom_batch_size=settings.getint("dicom_batch_size", fallback=12),
        incoming_dir=Path(incoming_dir.strip()) if incoming_dir is not None else None,
    )


class _QueueHandler(logging.Handler):
    def __init__(self, log_queue: queue.Queue[str]) -> None:
        super().__init__()
        self.log_queue = log_queue

    def emit(self, record: logging.LogRecord) -> None:
        self.log_queue.put(self.format(record))


def setup_logger(cfg: AppConfig, log_queue: queue.Queue[str] | None = None) -> logging.Logger:
    logger = logging.getLogger("dexa_tool")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.propagate = False

    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    if log_queue is not None:
        q_handler = _QueueHandler(log_queue)
        q_handler.setFormatter(formatter)
        logger.addHandler(q_handler)

    if cfg.log_enabled:
        cfg.log_dir.mkdir(parents=True, exist_ok=True)
        log_file = cfg.log_dir / "dexa_gui.log"
        if cfg.delete_log_on_start and log_file.exists():
            log_file.unlink()
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setFormatter(formatter)
        logger.addHandler(fh)

    return logger