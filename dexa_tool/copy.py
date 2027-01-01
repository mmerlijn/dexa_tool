import shutil
import tempfile
from pathlib import Path


def copy_incoming_files(incoming_dir: Path, watch_dir: Path) -> int:
    if incoming_dir.resolve() == watch_dir.resolve():
        raise ValueError("incoming_dir en watch_dir mogen niet dezelfde map zijn.")
    if not incoming_dir.is_dir():
        raise FileNotFoundError(f"incoming_dir bestaat niet of is geen map: {incoming_dir}")

    watch_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    for source in sorted(incoming_dir.iterdir()):
        if not source.is_file():
            continue

        destination = watch_dir / source.name
        with tempfile.TemporaryDirectory(prefix=".dexa-copy-", dir=watch_dir) as tmp_dir:
            temporary_file = Path(tmp_dir) / source.name
            with source.open("rb") as src, temporary_file.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            temporary_file.replace(destination)
        source.unlink()
        count += 1
    return count