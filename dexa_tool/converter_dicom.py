from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np
import pydicom
from PIL import Image
import hashlib
import re
CROP_BOX: tuple[int, int, int, int] = (11, 174, 1170, 1060)
HEIGHT_THRESHOLD: int = 1500


@dataclass
class DicomPngResult:
    dicom_path: Path
    png_path: Path
    patient_name: str
    patient_id: str
    patient_birthdate: str
    body_part: str
    instance_uid: str
    accession_number: str
    modality: str
    study_date: str
    study_time: str

    def to_meta_dict(self) -> dict[str, str]:
        return {
            "generated_png": self.png_path.name,
            "patient_name": self.patient_name,
            "patient_id": self.patient_id,
            "patient_birthdate": self.patient_birthdate,
            "body_part": self.body_part,
            "instance_uid": self.instance_uid,
            "accession_number": self.accession_number,
            "modality": self.modality,
            "study_date": self.study_date,
            "study_time": self.study_time,
        }
def _safe_png_stem(dicom_path: Path) -> str:
    raw_stem = dicom_path.name[: -len(dicom_path.suffix)] if dicom_path.suffix else dicom_path.name
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", raw_stem)
    # Voeg een korte hash toe om padlengte-limieten op Windows te vermijden bij extreem lange UID's
    digest = hashlib.sha1(dicom_path.name.encode("utf-8")).hexdigest()[:8]
    return f"{safe[:120]}_{digest}"

def _tag_str(ds: pydicom.Dataset, tag: str) -> str:
    val = getattr(ds, tag, "")
    if val is None:
        return ""
    return str(val).strip()


def _to_uint8_image(ds: pydicom.Dataset) -> Image.Image:
    arr = ds.pixel_array.astype(np.float32)

    # Rescale slope / intercept indien aanwezig
    slope = float(getattr(ds, "RescaleSlope", 1.0) or 1.0)
    intercept = float(getattr(ds, "RescaleIntercept", 0.0) or 0.0)
    arr = arr * slope + intercept

    # Bij multi-frame DICOM eerste frame nemen
    if arr.ndim == 3 and arr.shape[-1] not in (3, 4):
        arr = arr[0]

    # Normaliseren naar 0..255
    vmin = float(arr.min())
    vmax = float(arr.max())
    if vmax > vmin:
        arr = (arr - vmin) / (vmax - vmin) * 255.0
    else:
        arr = np.zeros_like(arr)

    img_u8 = np.clip(arr, 0, 255).astype(np.uint8)

    if img_u8.ndim == 2:
        img = Image.fromarray(img_u8, mode="L")
    else:
        img = Image.fromarray(img_u8)

    photometric = _tag_str(ds, "PhotometricInterpretation").upper()
    if photometric == "MONOCHROME1" and img.mode == "L":
        img = Image.eval(img, lambda px: 255 - px)

    return img.convert("RGB")


def convert_dicom_to_png(dicom_path: Path, out_dir: Path) -> DicomPngResult:
    ds = pydicom.dcmread(dicom_path)
    img = _to_uint8_image(ds)

    _, height = img.size
    if height < HEIGHT_THRESHOLD:
        # Clamp crop_box veilig binnen de afbeeldingsgrenzen voor het geval een scan kleiner is
        left, top, right, bottom = CROP_BOX
        box = (
            max(0, left),
            max(0, top),
            min(img.width, right),
            min(img.height, bottom),
        )
        if box[2] > box[0] and box[3] > box[1]:
            img = img.crop(box)

    out_dir.mkdir(parents=True, exist_ok=True)
    png_path = out_dir / f"{_safe_png_stem(dicom_path)}.png"
    img.save(png_path, format="PNG")

    return DicomPngResult(
        dicom_path=dicom_path,
        png_path=png_path,
        patient_name=_tag_str(ds, "PatientName"),
        patient_id=_tag_str(ds, "PatientID"),
        patient_birthdate=_tag_str(ds, "PatientBirthDate"),
        body_part=_tag_str(ds, "BodyPartExamined"),
        instance_uid=_tag_str(ds, "SOPInstanceUID"),
        accession_number=_tag_str(ds, "AccessionNumber"),
        modality=_tag_str(ds, "Modality"),
        study_date=_tag_str(ds, "StudyDate"),
        study_time=_tag_str(ds, "StudyTime"),
    )


def format_log_timestamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")