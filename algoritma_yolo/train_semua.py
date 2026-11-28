import csv
import json
import logging
import math
import os
import sys
import subprocess
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import shutil
import zipfile
from typing import Any, Optional, TextIO, TypedDict, cast

import torch
import yaml
from ultralytics import YOLO
from ultralytics.utils import LOGGER

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from project_paths import (
    ALGORITHM_DIR,
    DATASET_CONFIG,
    DATASET_DIR,
    EVALUATION_DIR,
    MODELS_DIR as PROJECT_MODELS_DIR,
    RESULTS_DIR,
)

MODEL = "yolo26n-seg.pt"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}



DATASETS = [
    ("lubang", DATASET_DIR / "proses_yolo26" / "hasil" / "06_dataset_yolo26_70_15_15" / "seg" / "data.yaml"),
    ("mobil", DATASET_DIR / "proses_yolo26" / "hasil" / "06_dataset_yolo26_70_15_15" / "seg" / "data.yaml"),
    ("motor", DATASET_DIR / "proses_yolo26" / "hasil" / "06_dataset_yolo26_70_15_15" / "seg" / "data.yaml"),
    ("orang", DATASET_DIR / "proses_yolo26" / "hasil" / "06_dataset_yolo26_70_15_15" / "seg" / "data.yaml"),
    ("pohon", DATASET_DIR / "proses_yolo26" / "hasil" / "06_dataset_yolo26_70_15_15" / "seg" / "data.yaml"),
]
EXPECTED_CLASSES = {
    0: "pohon",
    1: "lubang",
    2: "orang",
    3: "motor",
    4: "mobil",
}
SUPPORT_CLASS_ID = len(EXPECTED_CLASSES)
SUPPORT_CLASS_NAME = "__non_target_internal__"
TRAINING_CLASSES = {**EXPECTED_CLASSES, SUPPORT_CLASS_ID: SUPPORT_CLASS_NAME}
SUPPORTING_DATASET_DIR = DATASET_DIR / "sumber_penunjang"

EPOCHS = 100
IMGSZ = 512
BATCH = 4
WORKERS = 0
DEVICE = "0"
PROJECT = str(RESULTS_DIR / "runs")
EXIST_OK = False

PATIENCE = 50
MIN_METRIK_PER_KELAS = 0.98
METRIK_TARGET = ("box_p", "box_map50", "mask_p", "mask_map50")
SEED_LATIH = 0
DETERMINISTIC = True
CACHE = False
AMP = True

OPTIMIZER = "AdamW"
LR0 = 0.001
LRF = 0.01
MOMENTUM = 0.937
WEIGHT_DECAY = 0.0005
LABEL_SMOOTHING = 0.1
WARMUP_EPOCHS = 3.0
WARMUP_MOMENTUM = 0.8
WARMUP_BIAS_LR = 0.1
BOX = 7.5
CLS = 0.5
DFL = 1.5

HSV_H = 0.015
HSV_S = 0.7
HSV_V = 0.4
DEGREES = 10.0
TRANSLATE = 0.1
SCALE = 0.5
SHEAR = 0.0
FLIPUD = 0.0
FLIPLR = 0.5
MOSAIC = 1.0
MIXUP = 0.0
MODELS_DIR = PROJECT_MODELS_DIR
MODELS_DIR.mkdir(parents=True, exist_ok=True)

JsonRecord = dict[str, Any]


class ImageGroup(TypedDict):
    images: list[Path]
    classes: set[int]


def _baca_kelas(raw_names: Any, source: str | Path) -> dict[int, str]:
    if isinstance(raw_names, list):
        if not all(isinstance(name, str) for name in cast(list[Any], raw_names)):
            raise ValueError(f"Daftar kelas tidak valid di {source}")
        return dict(enumerate(cast(list[str], raw_names)))
    if isinstance(raw_names, dict):
        return {
            int(class_id): str(name)
            for class_id, name in cast(dict[Any, Any], raw_names).items()
        }
    raise ValueError(f"Daftar kelas tidak valid di {source}")


class Tee:
    pass

    def __init__(self, *streams: TextIO) -> None:
        self.streams: tuple[TextIO, ...] = streams

    def write(self, text: str) -> int:
        for stream in self.streams:
            stream.write(text)
        return len(text)

    def flush(self) -> None:
        for stream in self.streams:
            stream.flush()

    def isatty(self) -> bool:
        return any(stream.isatty() for stream in self.streams)

    def fileno(self) -> int:
        return self.streams[0].fileno()

    @property
    def encoding(self) -> str:
        return self.streams[0].encoding or "utf-8"


@contextmanager
def capture_console(log_path: str | Path) -> Generator[None, None, None]:
    pass
    original_stdout = sys.stdout
    original_stderr = sys.stderr
    handlers: list[tuple[logging.StreamHandler[TextIO], TextIO]] = []
    for raw_handler in LOGGER.handlers:
        if isinstance(raw_handler, logging.StreamHandler):
            handler = cast(logging.StreamHandler[TextIO], raw_handler)
            handlers.append((handler, handler.stream))

    with Path(log_path).open("w", encoding="utf-8", buffering=1) as log_file:
        stdout = Tee(original_stdout, log_file)
        stderr = Tee(original_stderr, log_file)
        sys.stdout = stdout
        sys.stderr = stderr
        for handler, _ in handlers:
            handler.setStream(cast(TextIO, stdout))
        try:
            yield
        finally:
            stdout.flush()
            stderr.flush()
            sys.stdout = original_stdout
            sys.stderr = original_stderr
            for handler, stream in handlers:
                handler.setStream(stream)


def _siapkan_gambar_penunjang(output_dir: Path) -> list[Path]:
    pass
    archives = sorted(SUPPORTING_DATASET_DIR.glob("*.zip"))
    if not archives:
        raise FileNotFoundError(
            f"Arsip dataset penunjang tidak ditemukan: {SUPPORTING_DATASET_DIR}"
        )

    image_dir = output_dir / "images" / "train"
    label_dir = output_dir / "labels" / "train"
    image_dir.mkdir(parents=True, exist_ok=True)
    label_dir.mkdir(parents=True, exist_ok=True)
    staged_images: list[Path] = []
    seen_targets: set[Path] = set()

    for archive_path in archives:
        with zipfile.ZipFile(archive_path) as archive:
            data_member = next(
                (name for name in archive.namelist() if name.lower() == "data.yaml"),
                None,
            )
            if data_member is None:
                raise ValueError(f"data.yaml tidak ditemukan di {archive_path}")
            data: Any = yaml.safe_load(archive.read(data_member)) or {}
            if not isinstance(data, dict):
                raise ValueError(f"Daftar kelas tidak valid di {archive_path}")
            names = _baca_kelas(cast(JsonRecord, data).get("names"), archive_path)

            target_name = archive_path.stem.removeprefix("dataset_")
            target_ids: list[int] = [
                class_id for class_id, name in names.items() if name == target_name
            ]
            if len(target_ids) != 1:
                raise ValueError(
                    f"Kelas '{target_name}' tidak cocok dengan data.yaml di {archive_path}"
                )
            target_id = target_ids[0]
            image_members = sorted(
                name for name in archive.namelist()
                if name.lower().startswith("images/train/")
                and Path(name).suffix.lower() in IMAGE_EXTENSIONS
            )
            if not image_members:
                raise ValueError(f"Tidak ada gambar train di {archive_path}")

            for member in image_members:
                relative_image = Path(member)
                relative_label = relative_image.with_suffix(".txt")
                label_member = f"labels/train/{relative_label.name}"
                if label_member not in archive.namelist():
                    raise FileNotFoundError(
                        f"Label untuk gambar {member} tidak ditemukan di {archive_path}"
                    )

                remapped_lines: list[str] = []
                for line in archive.read(label_member).decode("utf-8-sig").splitlines():
                    fields = line.split()
                    if not fields:
                        continue
                    class_id = int(float(fields[0]))
                    if class_id != target_id:
                        raise ValueError(
                            f"Label kelas {class_id} bukan '{target_name}' di "
                            f"{archive_path}:{label_member}"
                        )
                    fields[0] = str(SUPPORT_CLASS_ID)
                    remapped_lines.append(" ".join(fields))
                if not remapped_lines:
                    raise ValueError(
                        f"Label kosong untuk gambar {member} di {archive_path}"
                    )

                staged_name = f"{archive_path.stem}_{relative_image.name}"
                image_target = image_dir / staged_name
                label_target = label_dir / f"{Path(staged_name).stem}.txt"
                if image_target in seen_targets:
                    raise ValueError(f"Nama gambar penunjang duplikat: {staged_name}")
                seen_targets.add(image_target)
                image_target.write_bytes(archive.read(member))
                label_target.write_text(
                    "\n".join(remapped_lines) + "\n", encoding="utf-8"
                )
                staged_images.append(image_target.resolve())

    return staged_images


def buat_data_gabungan(run_name: Optional[str] = None) -> Path:
    pass
    data_yaml_paths = list(dict.fromkeys(path for _, path in DATASETS))
    if not data_yaml_paths:
        raise ValueError("DAFTAR DATASETS kosong.")

    split_images: dict[str, set[Path]] = {"train": set(), "val": set(), "test": set()}
    run_name = run_name or f"training_{datetime.now():%Y%m%d_%H%M%S_%f}"
    split_dir = RESULTS_DIR / "runs" / "dataset_splits" / run_name
    split_dir.mkdir(parents=True, exist_ok=True)

    for split in ("train", "val", "test"):
        (split_dir / "images" / split).mkdir(parents=True, exist_ok=True)
        (split_dir / "labels" / split).mkdir(parents=True, exist_ok=True)

    for data_yaml in data_yaml_paths:
        if not data_yaml.is_file():
            raise FileNotFoundError(f"data.yaml untuk dataset tidak ditemukan: {data_yaml}")
        with data_yaml.open(encoding="utf-8") as file:
            raw_data: Any = yaml.safe_load(file) or {}
        if not isinstance(raw_data, dict):
            raise ValueError(f"Konfigurasi dataset tidak valid di {data_yaml}")
        data = cast(JsonRecord, raw_data)
        names = _baca_kelas(data.get("names"), data_yaml)
        if set(names.values()) != set(EXPECTED_CLASSES.values()):
            raise ValueError(
                f"Kelas di {data_yaml} adalah {names}; harus berisi "
                f"{sorted(EXPECTED_CLASSES.values())}"
            )
        canonical_ids = {name: class_id for class_id, name in EXPECTED_CLASSES.items()}
        source_to_canonical = {
            source_id: canonical_ids[name]
            for source_id, name in names.items()
        }

        root = Path(data.get("path", data_yaml.parent))
        if not root.is_absolute():
            root = data_yaml.parent / root
        root = root.resolve()
        for split in ("train", "val", "test"):
            raw_source = data.get(split)
            if raw_source is None:
                raise FileNotFoundError(
                    f"Split '{split}' tidak tersedia di data.yaml preset: {data_yaml}"
                )
            sources = raw_source if isinstance(raw_source, list) else [raw_source]
            for source in sources:
                source_path = Path(str(source))
                if not source_path.is_absolute():
                    source_path = root / source_path
                source_path = source_path.resolve()
                if source_path.is_file():
                    lines = [
                        line.strip() for line in source_path.read_text(encoding="utf-8").splitlines()
                        if line.strip()
                    ]
                    if source_path.suffix.lower() == ".txt":
                        for line in lines:
                            image = Path(line)
                            if not image.is_absolute():
                                image = source_path.parent / image
                            split_images[split].add(image.resolve())
                elif source_path.is_dir():
                    split_images[split].update(
                        image.resolve() for image in sorted(source_path.rglob("*"))
                        if image.is_file() and image.suffix.lower() in IMAGE_EXTENSIONS
                    )
                else:
                    raise FileNotFoundError(
                        f"Path split '{split}' tidak ditemukan: {source_path}"
                    )

        for split in ("train", "val", "test"):
            split_source_images = set(split_images[split])
            for image in sorted(split_source_images):
                staged_name = f"{data_yaml.parent.parent.name}__{image.name}"
                staged_image = split_dir / "images" / split / staged_name
                staged_label = split_dir / "labels" / split / f"{Path(staged_name).stem}.txt"
                staged_image.parent.mkdir(parents=True, exist_ok=True)
                if staged_image.exists():
                    continue
                try:
                    os.link(image, staged_image)
                except OSError:
                    shutil.copy2(image, staged_image)

                label_parts = list(image.parts)
                source_label: Optional[Path] = None
                for index in range(len(label_parts) - 2, -1, -1):
                    if label_parts[index] == "images":
                        label_parts[index] = "labels"
                        source_label = Path(*label_parts).with_suffix(".txt")
                        break
                if source_label is None:
                    source_label = image.parent.parent / "labels" / f"{image.stem}.txt"
                if not source_label.is_file():
                    raise FileNotFoundError(f"Label tidak ditemukan untuk {image}: {source_label}")

                remapped_lines: list[str] = []
                for line in source_label.read_text(encoding="utf-8-sig").splitlines():
                    fields = line.split()
                    if not fields:
                        continue
                    try:
                        source_id = int(float(fields[0]))
                    except ValueError as exc:
                        raise ValueError(f"Class ID rusak di {source_label}: {line}") from exc
                    if source_id not in source_to_canonical:
                        raise ValueError(
                            f"Class ID {source_id} tidak ada di pemetaan {names}: {source_label}"
                        )
                    fields[0] = str(source_to_canonical[source_id])
                    remapped_lines.append(" ".join(fields))
                staged_label.write_text(
                    "\n".join(remapped_lines) + ("\n" if remapped_lines else ""),
                    encoding="utf-8",
                )

    train_images = sorted(
        image for image in (split_dir / "images" / "train").iterdir()
        if image.is_file() and image.suffix.lower() in IMAGE_EXTENSIONS
    )
    val_images = sorted(
        image for image in (split_dir / "images" / "val").iterdir()
        if image.is_file() and image.suffix.lower() in IMAGE_EXTENSIONS
    )
    test_images = sorted(
        image for image in (split_dir / "images" / "test").iterdir()
        if image.is_file() and image.suffix.lower() in IMAGE_EXTENSIONS
    )
    if not train_images or not val_images or not test_images:
        raise ValueError("Dataset harus memiliki gambar pada semua split train, val, dan test.")

    supporting_images = _siapkan_gambar_penunjang(split_dir / "supporting")
    train_images.extend(supporting_images)

    train_manifest = split_dir / "train.txt"
    val_manifest = split_dir / "val.txt"
    test_manifest = split_dir / "test.txt"
    train_manifest.write_text(
        "".join(f"{image.as_posix()}\n" for image in sorted(train_images)),
        encoding="utf-8",
    )
    val_manifest.write_text(
        "".join(f"{image.as_posix()}\n" for image in sorted(val_images)),
        encoding="utf-8",
    )
    test_manifest.write_text(
        "".join(f"{image.as_posix()}\n" for image in sorted(test_images)),
        encoding="utf-8",
    )

    config_path = DATASET_CONFIG
    config: JsonRecord = {
        "path": ROOT.as_posix(),
        "train": train_manifest.as_posix(),
        "val": val_manifest.as_posix(),
        "test": test_manifest.as_posix(),
        "names": TRAINING_CLASSES,
    }
    with config_path.open("w", encoding="utf-8") as file:
        yaml.safe_dump(config, file, sort_keys=False, allow_unicode=True)
    return config_path


def _baca_gambar_split(source: str | Path, root: Path) -> list[Path]:
    pass
    path = Path(source)
    if not path.is_absolute():
        path = root / path
    path = path.resolve()
    if path.is_file():
        return [
            (Path(line.strip()) if Path(line.strip()).is_absolute() else path.parent / line.strip()).resolve()
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    if path.is_dir():
        return sorted(
            image.resolve() for image in path.iterdir()
            if image.is_file() and image.suffix.lower() in IMAGE_EXTENSIONS
        )
    raise FileNotFoundError(f"Path dataset tidak ditemukan: {path}")


def informasi_dataset(data_yaml: Path) -> JsonRecord:
    pass
    with Path(data_yaml).open(encoding="utf-8") as file:
        raw_data: Any = yaml.safe_load(file)
    if not isinstance(raw_data, dict):
        raise ValueError(f"Konfigurasi dataset tidak valid di {data_yaml}")
    data = cast(JsonRecord, raw_data)

    info: JsonRecord = {}
    image_sets: dict[str, set[Path]] = {}
    for split in ("train", "val", "test"):
        raw_sources: Any = data.get(split, "images")
        sources: list[Any] = (
            cast(list[Any], raw_sources) if isinstance(raw_sources, list) else [raw_sources]
        )
        if not all(isinstance(source, (str, Path)) for source in sources):
            raise ValueError(f"Path split '{split}' tidak valid di {data_yaml}")
        sources = cast(list[str | Path], sources)
        root = Path(data.get("path", Path(data_yaml).parent))
        images: set[Path] = {
            image
            for source in sources
            for image in _baca_gambar_split(source, root)
        }
        image_sets[split] = images
        info[split] = {
            "image_count": len(images),
            "sources": [str(source) for source in sources],
        }

    info["train_val_image_overlap_count"] = len(image_sets["train"] & image_sets["val"])
    info["train_test_image_overlap_count"] = len(image_sets["train"] & image_sets["test"])
    info["val_test_image_overlap_count"] = len(image_sets["val"] & image_sets["test"])
    return info


def angka_json(value: Any) -> Optional[float]:
    pass
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def ringkasan_metrik(results: Any) -> JsonRecord:
    pass
    names = results.names
    class_names = _baca_kelas(names, "hasil evaluasi")
    summary_by_name: dict[str, JsonRecord] = {
        str(row["Class"]): cast(JsonRecord, row)
        for row in results.summary(decimals=6)
    }
    mask_by_name: dict[str, tuple[Any, ...]] = {}
    mask_map75_by_name: dict[str, Any] = {}
    for position, class_id in enumerate(results.seg.ap_class_index):
        values = results.seg.class_result(position)
        mask_by_name[class_names[class_id]] = values
        mask_map75_by_name[class_names[class_id]] = results.seg.all_ap[position][5]

    per_class: list[JsonRecord] = []
    for class_id, class_name in sorted(EXPECTED_CLASSES.items()):
        row = summary_by_name.get(class_name, {})
        mask = mask_by_name.get(class_name)
        per_class.append({
            "class_id": int(class_id),
            "class_name": class_name,
            "images": int(row.get("Images", 0)),
            "instances": int(row.get("Instances", 0)),
            "box_precision": angka_json(row.get("Box-P")),
            "box_recall": angka_json(row.get("Box-R")),
            "box_f1": angka_json(row.get("Box-F1")),
            "box_map50": angka_json(row.get("mAP50")),
            "box_map75": angka_json(row.get("mAP75")),
            "box_map50_95": angka_json(row.get("mAP50-95")),
            "mask_precision": angka_json(row.get("Mask-P")),
            "mask_recall": angka_json(row.get("Mask-R")),
            "mask_f1": angka_json(row.get("Mask-F1")),
            "mask_map50": angka_json(mask[2]) if mask else None,
            "mask_map75": angka_json(mask_map75_by_name.get(class_name)),
            "mask_map50_95": angka_json(mask[3]) if mask else None,
        })

    overall: JsonRecord = {
        key: angka_json(value)
        for key, value in results.results_dict.items()
    }
    return {
        "overall": overall,
        "per_class": per_class,
        "speed_ms_per_image": {
            key: angka_json(value) for key, value in results.speed.items()
        },
    }


def _simpan_flowchart_backbone(reports_dir: Path) -> tuple[Path, Path, Path]:
    flowchart_path = reports_dir / "alur_backbone.md"
    flowchart_path.write_text(
        """# Alur backbone dan training VestCare

- Model: `yolo26n-seg.pt`
- Ukuran input training: `512 x 512 x 3`

![Flowchart backbone VestCare](alur_backbone.png)

```mermaid
flowchart LR
    I["Input 512x512x3"] --> C1["Conv P1/2"]
    C1 --> C2["Conv P2/4"]
    C2 --> B2["C3k2 P2/4"]
    B2 --> C3["Conv P3/8"]
    C3 --> B3["C3k2 P3/8"]
    B3 --> C4["Conv P4/16"]
    C4 --> B4["C3k2 P4/16"]
    B4 --> C5["Conv P5/32"]
    C5 --> B5["C3k2 P5/32"]
    B5 --> S["SPPF"]
    S --> A["C2PSA"]
    B3 -. "fitur P3" .-> N["Neck"]
    B4 -. "fitur P4" .-> N
    A -. "fitur P5" .-> N
    N --> H["Head segmentasi"]
    H --> O["Kelas, kotak, dan mask"]
    O --> L["Loss terhadap label"]
    L --> U["Backpropagation + AdamW"]
    U --> E{"Epoch selesai?"}
    E -- "Belum" --> I
    E -- "Ya" --> W["Pilih best.pt"]
    W --> V["Evaluasi akhir"]
    V --> Q{"Quality gate tercapai?"}
    Q -- "Ya" --> D["Pasang bobot baru"]
    Q -- "Tidak" --> R["Pertahankan bobot layanan lama"]
```

## Pengertian dan fungsi blok backbone

| Blok | Pengertian | Fungsi pada alur |
|---|---|---|
| Conv P1/2 | Konvolusi 3x3 dengan stride 2. | Mengambil fitur dasar seperti tepi dan tekstur; resolusi menjadi setengah. |
| Conv P2/4 | Konvolusi 3x3 dengan stride 2. | Memperkaya fitur awal dan menurunkan resolusi menjadi seperempat input. |
| C3k2 P2/4 | Blok ekstraksi fitur berbasis bottleneck C3k2. | Mengolah pola awal dan meneruskan fitur ke tahap berikutnya. |
| Conv P3/8 | Konvolusi 3x3 dengan stride 2. | Menurunkan resolusi ke skala P3/8. |
| C3k2 P3/8 | Blok ekstraksi fitur C3k2 pada skala P3. | Memperkuat fitur objek kecil; keluarannya menjadi salah satu masukan neck. |
| Conv P4/16 | Konvolusi 3x3 dengan stride 2. | Menurunkan resolusi ke skala P4/16. |
| C3k2 P4/16 | Blok ekstraksi fitur C3k2 pada skala P4. | Memperkuat fitur objek sedang; keluarannya menjadi masukan neck. |
| Conv P5/32 | Konvolusi 3x3 dengan stride 2. | Menurunkan resolusi ke skala P5/32 untuk konteks yang lebih luas. |
| C3k2 P5/32 | Blok ekstraksi fitur C3k2 pada skala P5. | Memperkuat fitur semantik objek besar sebelum SPPF. |
| SPPF | Spatial Pyramid Pooling - Fast, dengan pooling bertingkat. | Menggabungkan konteks dari area/reseptif yang lebih luas secara efisien. |
| C2PSA | Blok C2 dengan perhatian spasial. | Memberi bobot lebih pada area fitur penting sebelum fitur P5 diteruskan ke neck. |

Skala P3, P4, dan P5 masing-masing memiliki stride 8, 16, dan 32 terhadap input. Skala nano (`n`) menyesuaikan jumlah pengulangan blok dan kanal. Neck menerima fitur dari C3k2 P3, C3k2 P4, dan C2PSA P5.

### Alur training sampai evaluasi

![Alur training sampai evaluasi](alur_training_evaluasi.png)

```mermaid
flowchart LR
    A["Mulai dan catat log"] --> B["Gabungkan dataset dan buat split train/val"]
    B --> C["Periksa kelas dan pastikan train/val tidak overlap"]
    C --> D["Training YOLO26n-seg di GPU"]
    D --> E["Pilih weights/best.pt"]
    E --> F["Validasi model.val pada split val"]
    F --> G["Evaluasi detail melalui start_eval.py"]
    G --> H["Quality gate: 4 metrik x 5 kelas >= 98%"]
    H --> I{"Semua target lulus?"}
    I -- "Ya" --> J["Pasang best.pt secara atomik; restart API"]
    I -- "Tidak" --> K["Pertahankan model layanan lama; exit code 2"]
    J --> L["Simpan laporan, grafik, CSV, dan log"]
    K --> L
```

- Dataset utama dibagi per kelompok gambar; data penunjang hanya ditambahkan ke train.
- Training memakai ukuran gambar 512, batch 4, tanpa worker tambahan, seed 0, deterministic, maksimum 100 epoch, GPU 0, AdamW, dan patience 50.
- Evaluasi detail memakai split `val`. Quality gate memeriksa `box_p`, `box_map50`, `mask_p`, dan `mask_map50` untuk setiap kelas target; semua nilai harus minimal 98%.
- Jika quality gate gagal, model layanan yang lama tidak diganti.
""",
        encoding="utf-8",
    )

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch, Rectangle

    image_path = reports_dir / "alur_backbone.png"
    figure: Any
    axis: Any
    figure, axis = plt.subplots(figsize=(24, 14))
    axis.set_xlim(0, 1)
    axis.set_ylim(0, 1)
    axis.set_axis_off()
    axis.text(
        0.5,
        0.975,
        "ALUR BACKBONE YOLO26N-SEG DAN FUNGSI SETIAP BLOK",
        transform=axis.transAxes,
        ha="center",
        va="center",
        fontsize=19,
        fontweight="bold",
        color="#17324d",
    )

    def add_box(
        x: float,
        y: float,
        width: float,
        height: float,
        label: str,
        color: str,
        fontsize: float = 9,
    ) -> None:
        shape = FancyBboxPatch(
            (x, y),
            width,
            height,
            boxstyle="round,pad=0.003",
            transform=axis.transAxes,
            facecolor=color,
            edgecolor="#36566f",
            linewidth=1.2,
        )
        axis.add_patch(shape)
        axis.text(
            x + width / 2,
            y + height / 2,
            label,
            transform=axis.transAxes,
            ha="center",
            va="center",
            fontsize=fontsize,
            color="#17324d",
        )

    def add_arrow(start: tuple[float, float], end: tuple[float, float]) -> None:
        axis.annotate(
            "",
            xy=end,
            xytext=start,
            xycoords="axes fraction",
            textcoords="axes fraction",
            arrowprops={"arrowstyle": "->", "color": "#36566f", "linewidth": 1.6},
        )

    backbone_nodes = [
        ("INPUT", "RGB\n512x512x3", "#e7f1fb"),
        ("CONV", "P1/2\nstride 2\nfitur dasar", "#e8f5e9"),
        ("CONV", "P2/4\nstride 2\nfitur awal", "#e8f5e9"),
        ("C3k2", "P2/4\nolah pola\nawal", "#d9efdf"),
        ("CONV", "P3/8\ndownsample\nstride 2", "#e8f5e9"),
        ("C3k2", "P3/8\nfitur objek\nkecil", "#d9efdf"),
        ("CONV", "P4/16\ndownsample\nstride 2", "#e8f5e9"),
        ("C3k2", "P4/16\nfitur objek\nsedang", "#d9efdf"),
        ("CONV", "P5/32\ndownsample\nstride 2", "#e8f5e9"),
        ("C3k2", "P5/32\nfitur objek\nbesar", "#d9efdf"),
        ("SPPF", "pooling\nkonteks\nmulti-skala", "#fff1df"),
        ("C2PSA", "perhatian\nfitur penting", "#fce8e6"),
        ("KELUARAN", "fitur P3\nP4 dan P5\nke neck", "#e7f1fb"),
    ]
    node_width = 0.069
    node_gap = 0.00525
    node_y = 0.79
    node_height = 0.14
    start_x = 0.02
    for index, (title, detail, color) in enumerate(backbone_nodes):
        x = start_x + index * (node_width + node_gap)
        add_box(
            x,
            node_y,
            node_width,
            node_height,
            f"{title}\n{detail}",
            color,
            7.1,
        )
        if index < len(backbone_nodes) - 1:
            add_arrow((x + node_width, node_y + node_height / 2), (x + node_width + node_gap, node_y + node_height / 2))

    axis.text(
        0.5,
        0.75,
        "Fitur yang diambil menuju neck: keluaran C3k2 P3/8, C3k2 P4/16, dan C2PSA P5/32.",
        transform=axis.transAxes,
        ha="center",
        va="center",
        fontsize=10,
        color="#36566f",
    )
    axis.text(
        0.5,
        0.695,
        "PENGERTIAN DAN FUNGSI SETIAP BLOK BACKBONE",
        transform=axis.transAxes,
        ha="center",
        va="center",
        fontsize=12,
        fontweight="bold",
        color="#17324d",
    )

    explanations = [
        ("Conv P1/2", "Konvolusi 3x3,\nstride 2.", "Ambil tepi/tekstur awal;\nresolusi menjadi 1/2."),
        ("Conv P2/4", "Konvolusi 3x3,\nstride 2.", "Perkaya fitur awal;\nresolusi menjadi 1/4."),
        ("C3k2 P2/4", "Blok ekstraksi fitur\nberbasis bottleneck.", "Olah pola awal dan\nteruskan fitur."),
        ("Conv P3/8", "Konvolusi 3x3,\nstride 2.", "Turunkan resolusi\nke skala P3/8."),
        ("C3k2 P3/8", "Blok ekstraksi fitur\npada skala P3.", "Perkuat fitur objek kecil;\nfitur P3 ke neck."),
        ("Conv P4/16", "Konvolusi 3x3,\nstride 2.", "Turunkan resolusi\nke skala P4/16."),
        ("C3k2 P4/16", "Blok ekstraksi fitur\npada skala P4.", "Perkuat fitur objek sedang;\nfitur P4 ke neck."),
        ("Conv P5/32", "Konvolusi 3x3,\nstride 2.", "Turunkan resolusi ke P5;\nkonteks menjadi lebih luas."),
        ("C3k2 P5/32", "Blok ekstraksi fitur\npada skala P5.", "Perkuat fitur semantik\nobjek besar."),
        ("SPPF", "Spatial Pyramid Pooling\n- Fast.", "Gabungkan konteks lokal\nhingga area yang lebih luas."),
        ("C2PSA", "Blok C2 dengan\nperhatian spasial.", "Timbang area penting;\nteruskan fitur P5 ke neck."),
    ]

    def add_table(x: float, y_top: float, rows: list[tuple[str, str, str]]) -> None:
        column_widths = (0.105, 0.16, 0.205)
        row_height = 0.044
        header_height = 0.036
        headers = ("Blok", "Pengertian", "Fungsi dalam sistem")
        x_positions = (x, x + column_widths[0], x + column_widths[0] + column_widths[1])

        def add_cell(
            cell_x: float,
            cell_y: float,
            cell_width: float,
            cell_height: float,
            text: str,
            header: bool,
            shaded: bool,
        ) -> None:
            cell = Rectangle(
                (cell_x, cell_y),
                cell_width,
                cell_height,
                transform=axis.transAxes,
                facecolor="#dce8f1" if header else ("#f4f8fb" if shaded else "#ffffff"),
                edgecolor="#9bb0c0",
                linewidth=0.65,
            )
            axis.add_patch(cell)
            axis.text(
                cell_x + 0.004,
                cell_y + cell_height / 2,
                text,
                transform=axis.transAxes,
                ha="left",
                va="center",
                fontsize=7.1 if not header else 7.5,
                fontweight="bold" if header else "normal",
                color="#17324d",
            )

        for column, header in enumerate(headers):
            add_cell(x_positions[column], y_top - header_height, column_widths[column], header_height, header, True, False)
        for row_index, row in enumerate(rows):
            y = y_top - header_height - (row_index + 1) * row_height
            for column, value in enumerate(row):
                add_cell(x_positions[column], y, column_widths[column], row_height, value, False, row_index % 2 == 1)

    add_table(0.02, 0.655, explanations[:6])
    add_table(0.51, 0.655, explanations[6:])

    axis.text(
        0.5,
        0.325,
        "LANJUTAN ALUR: NECK, HEAD SEGMENTASI, DAN TRAINING",
        transform=axis.transAxes,
        ha="center",
        va="center",
        fontsize=12,
        fontweight="bold",
        color="#17324d",
    )
    training_nodes = [
        ("NECK", "gabungkan fitur\nP3/P4/P5", "#f0eafa"),
        ("HEAD SEGMENTASI", "proses fitur\nmulti-skala", "#fff1df"),
        ("PREDIKSI", "kelas, kotak,\ndan mask", "#e7f1fb"),
        ("LOSS", "bandingkan hasil\ndengan label", "#fff8d9"),
        ("UPDATE BOBOT", "backpropagation\n+ AdamW", "#fce8e6"),
        ("ULANGI EPOCH", "sampai training\nselesai", "#f4f8fb"),
        ("BEST.PT + EVALUASI", "quality gate:\npasang / tahan", "#e8f5e9"),
    ]
    train_width = 0.128
    train_gap = 0.01066
    train_y = 0.17
    train_height = 0.105
    train_start_x = 0.02
    for index, (title, detail, color) in enumerate(training_nodes):
        x = train_start_x + index * (train_width + train_gap)
        add_box(x, train_y, train_width, train_height, f"{title}\n{detail}", color, 8)
        if index < len(training_nodes) - 1:
            add_arrow(
                (x + train_width, train_y + train_height / 2),
                (x + train_width + train_gap, train_y + train_height / 2),
            )

    axis.text(
        0.5,
        0.09,
        "Catatan: P3/P4/P5 memiliki stride 8/16/32 terhadap input. Skala nano (n) menyesuaikan jumlah blok dan kanal.",
        transform=axis.transAxes,
        ha="center",
        va="center",
        fontsize=10,
        color="#36566f",
    )

    figure.savefig(image_path, dpi=180, bbox_inches="tight")
    plt.close(figure)

    training_image_path = reports_dir / "alur_training_evaluasi.png"
    training_figure: Any
    training_axis: Any
    training_figure, training_axis = plt.subplots(figsize=(24, 12))
    training_axis.set_xlim(0, 1)
    training_axis.set_ylim(0, 1)
    training_axis.set_axis_off()
    training_axis.text(
        0.5,
        0.95,
        "ALUR TRAINING SAMPAI EVALUASI YOLO26N-SEG",
        transform=training_axis.transAxes,
        ha="center",
        va="center",
        fontsize=19,
        fontweight="bold",
        color="#17324d",
    )

    def add_training_box(
        x: float,
        y: float,
        width: float,
        height: float,
        label: str,
        color: str,
        fontsize: float = 8,
    ) -> None:
        shape = FancyBboxPatch(
            (x, y),
            width,
            height,
            boxstyle="round,pad=0.004",
            transform=training_axis.transAxes,
            facecolor=color,
            edgecolor="#36566f",
            linewidth=1.3,
        )
        training_axis.add_patch(shape)
        training_axis.text(
            x + width / 2,
            y + height / 2,
            label,
            transform=training_axis.transAxes,
            ha="center",
            va="center",
            fontsize=fontsize,
            color="#17324d",
        )

    def add_training_arrow(
        start: tuple[float, float], end: tuple[float, float]
    ) -> None:
        training_axis.annotate(
            "",
            xy=end,
            xytext=start,
            xycoords="axes fraction",
            textcoords="axes fraction",
            arrowprops={"arrowstyle": "->", "color": "#36566f", "linewidth": 1.6},
        )

    training_steps = [
        ("MULAI + LOG\nBuat nama run;\nrekam console ke log", "#e7f1fb"),
        (
            "SIAPKAN DATA\nGabungkan 5 dataset;\nsplit per grup;\ndata penunjang hanya train",
            "#e8f5e9",
        ),
        (
            "CEK DATA\nSemua 5 kelas ada di\ntrain dan val;\ntidak ada gambar overlap",
            "#e8f5e9",
        ),
        (
            "TRAIN YOLO26N-SEG\nGPU 0; gambar 512; batch 4;\nworkers 0; seed 0; maks. 100 epoch;\nAdamW; patience 50",
            "#f0eafa",
        ),
        (
            "PILIH BEST.PT\nGunakan checkpoint terbaik;\nbaca riwayat epoch\ndari results.csv",
            "#e7f1fb",
        ),
        (
            "VALIDASI model.val\nbest.pt pada split val;\nsimpan metrik, plot,\ndan prediksi evaluasi",
            "#fff1df",
        ),
        (
            "EVALUASI DETAIL\nJalankan start_eval.py\npada split val; hasilkan\nCSV, JSON, grafik, dan log",
            "#fff1df",
        ),
        (
            "QUALITY GATE\nbox_p, box_map50,\nmask_p, mask_map50;\nsemua 5 kelas >= 98%",
            "#fff8d9",
        ),
    ]
    step_width = 0.1125
    step_gap = 0.012
    step_start_x = 0.008
    step_y = 0.56
    step_height = 0.22
    for index, (label, color) in enumerate(training_steps):
        x = step_start_x + index * (step_width + step_gap)
        add_training_box(x, step_y, step_width, step_height, label, color)
        if index < len(training_steps) - 1:
            add_training_arrow(
                (x + step_width, step_y + step_height / 2),
                (x + step_width + step_gap, step_y + step_height / 2),
            )

    gate_center = step_start_x + 7 * (step_width + step_gap) + step_width / 2
    add_training_box(
        0.08,
        0.30,
        0.39,
        0.13,
        "LULUS / YA\nPasang best.pt secara atomik ke algoritma_yolo/models/best.pt;\nrestart API agar memuat bobot baru.",
        "#e8f5e9",
        8,
    )
    add_training_box(
        0.53,
        0.30,
        0.39,
        0.13,
        "GAGAL / TIDAK\nPertahankan bobot layanan lama;\nprogram berakhir dengan exit code 2.",
        "#fce8e6",
        8,
    )
    add_training_arrow((gate_center, step_y), (0.275, 0.43))
    add_training_arrow((gate_center, step_y), (0.725, 0.43))

    add_training_box(
        0.14,
        0.105,
        0.72,
        0.10,
        "SIMPAN HASIL\nreports/: JSON, TXT, CSV, dan training.log | "
        "evaluation/final/: laporan, grafik, dan log evaluasi",
        "#e7f1fb",
        9,
    )
    add_training_arrow((0.275, 0.30), (0.40, 0.205))
    add_training_arrow((0.725, 0.30), (0.60, 0.205))
    training_figure.savefig(
        training_image_path,
        dpi=180,
        bbox_inches="tight",
    )
    plt.close(training_figure)
    return flowchart_path, image_path, training_image_path


def simpan_laporan(run_dir: Path, report: JsonRecord) -> None:
    pass
    run_dir = Path(run_dir)
    reports_dir = Path(run_dir) / "reports"
    raw_dir = Path(run_dir) / "raw"
    reports_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    (
        flowchart_path,
        flowchart_image_path,
        training_flowchart_image_path,
    ) = _simpan_flowchart_backbone(reports_dir)

    for source_name in ("results.csv", "args.yaml"):
        source = run_dir / source_name
        if source.is_file():
            shutil.copy2(source, raw_dir / source_name)

    report["artifacts"] = {
        "raw_dir": str(raw_dir),
        "reports_dir": str(reports_dir),
        "training_metrics_csv": str(run_dir / "results.csv"),
        "raw_training_metrics_csv": str(raw_dir / "results.csv"),
        "training_log": str(run_dir / "training.log"),
        "raw_training_log": str(raw_dir / "training.log"),
        "epoch_metrics_plot": str(run_dir / "results.png"),
        "validation_plots_dir": str(run_dir / "evaluation" / "val"),
        "detailed_evaluation_dir": report.get("detailed_evaluation_dir"),
        "best_checkpoint": report.get("checkpoint_best"),
        "backbone_flowchart": str(flowchart_path),
        "backbone_flowchart_image": str(flowchart_image_path),
        "training_evaluation_flowchart": str(flowchart_path),
        "training_evaluation_flowchart_image": str(training_flowchart_image_path),
    }

    (reports_dir / "training_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )

    lines = [
        "LAPORAN TRAINING YOLO SEGMENTASI",
        f"Model: {report['model']}",
        f"Epoch selesai: {report['training']['epochs_completed']} / {report['training']['epochs_requested']}",
        f"Gambar train: {report['dataset']['train']['image_count']}",
        f"Gambar val: {report['dataset']['val']['image_count']}",
    ]
    if report["dataset"]["train_val_image_overlap_count"]:
        lines.append("PERINGATAN: sumber train dan val memiliki gambar yang sama.")
    target = report.get("quality_gate")
    if target:
        lines.extend([
            "",
            f"TARGET PER KELAS: {'LULUS' if target['passed'] else 'BELUM LULUS'}",
            f"Ambang semua metrik: {target['threshold']:.2%}",
            f"Metrik wajib: {', '.join(target['metrics'])}",
            f"Bobot aktif diganti: {'ya' if target.get('deployed') else 'tidak'}",
            f"Laporan, grafik, dan log evaluasi: {target['report_dir']}",
        ])
        lines.extend([
            "",
            f"{'Kelas':<12}{'Box P':>10}{'Box mAP50':>12}"
            f"{'Mask P':>10}{'Mask mAP50':>12}",
        ])

        def format_target_metric(value: Any) -> str:
            return f"{value:.4f}" if value is not None else "n/a"

        for class_name, metrics in target["per_class"].items():
            lines.append(
                f"{class_name:<12}"
                f"{format_target_metric(metrics['box_p']):>10}"
                f"{format_target_metric(metrics['box_map50']):>12}"
                f"{format_target_metric(metrics['mask_p']):>10}"
                f"{format_target_metric(metrics['mask_map50']):>12}"
            )
    for split, result in report["validation"].items():
        lines.extend(["", f"HASIL VALIDASI SPLIT {split.upper()}"])
        lines.extend(f"{key}: {value}" for key, value in result["overall"].items())
        lines.extend([
            "",
            f"{'Kelas':<12}{'Box P':>9}{'Box R':>9}{'Box F1':>9}{'Box mAP50':>12}"
            f"{'Box mAP50-95':>15}{'Mask P':>9}{'Mask R':>9}{'Mask F1':>9}"
            f"{'Mask mAP50':>12}{'Mask mAP50-95':>15}",
        ])
        for row in result["per_class"]:
            def format_metric(value: Any) -> str:
                return f"{value:.4f}" if isinstance(value, (int, float)) else "n/a"

            lines.append(
                f"{row['class_name']:<12}"
                f"{format_metric(row['box_precision']):>9}"
                f"{format_metric(row['box_recall']):>9}"
                f"{format_metric(row['box_f1']):>9}"
                f"{format_metric(row['box_map50']):>12}"
                f"{format_metric(row['box_map50_95']):>15}"
                f"{format_metric(row['mask_precision']):>9}"
                f"{format_metric(row['mask_recall']):>9}"
                f"{format_metric(row['mask_f1']):>9}"
                f"{format_metric(row['mask_map50']):>12}"
                f"{format_metric(row['mask_map50_95']):>15}"
            )
        lines.append(f"CSV detail per kelas: {split}_class_metrics.csv.")
    (reports_dir / "training_report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    for split, result in report["validation"].items():
        class_rows = result["per_class"]
        if not class_rows:
            continue
        csv_path = reports_dir / f"{split}_class_metrics.csv"
        with csv_path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(class_rows[0]))
            writer.writeheader()
            writer.writerows(class_rows)

    plot_files = sorted(
        str(path) for path in run_dir.glob("*.png")
    )
    (reports_dir / "artifacts.json").write_text(
        json.dumps(
            {
                **report["artifacts"],
                "training_plots": plot_files,
                "validation_reports": [
                    str(path) for path in sorted(reports_dir.glob("*_class_metrics.csv"))
                ],
            },
            ensure_ascii=False,
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )


def periksa_target(rows: list[JsonRecord], report_dir: Path) -> JsonRecord:
    metrics_by_class: dict[str, dict[str, Optional[float]]] = {
        str(row["kelas"]): {
            metric: angka_json(row.get(metric))
            for metric in METRIK_TARGET
        }
        for row in rows
    }
    if (
        len(metrics_by_class) != len(rows)
        or set(metrics_by_class) != set(EXPECTED_CLASSES.values())
    ):
        raise ValueError(
            f"Hasil evaluasi tidak mencakup semua kelas: {sorted(metrics_by_class)}"
        )

    failures: list[JsonRecord] = [
        {
            "kelas": class_name,
            "metrik": metric,
            "nilai": value,
            "ambang": MIN_METRIK_PER_KELAS,
        }
        for class_name, metrics in metrics_by_class.items()
        for metric, value in metrics.items()
        if value is None or value < MIN_METRIK_PER_KELAS
    ]
    passed = not failures
    print(
        f"\n[TARGET] {'LULUS' if passed else 'BELUM LULUS'}: "
        f"{len(METRIK_TARGET)} metrik x {len(metrics_by_class)} kelas "
        f"harus >= {MIN_METRIK_PER_KELAS:.0%}."
    )
    if failures:
        for failure in failures:
            value = failure["nilai"]
            shown = "n/a" if value is None else f"{value:.2%}"
            print(
                f"[TARGET] {failure['kelas']} {failure['metrik']}: "
                f"{shown} (target {MIN_METRIK_PER_KELAS:.0%})"
            )
    return {
        "passed": passed,
        "threshold": MIN_METRIK_PER_KELAS,
        "metrics": list(METRIK_TARGET),
        "per_class": metrics_by_class,
        "failures": failures,
        "report_dir": str(report_dir),
    }


def evaluasi_laporan(best: Path, data_yaml: Path, run_dir: Path) -> JsonRecord:
    pass
    output_dir = Path(run_dir) / "evaluation" / "final"
    command = [
        sys.executable,
        str(EVALUATION_DIR / "start_eval.py"),
        "--dataset", str(data_yaml),
        "--split", "val",
        "--model", str(best),
        "--out", str(output_dir),
        "--imgsz", str(IMGSZ),
        "--batch", "1",
        "--device", DEVICE,
    ]
    process = subprocess.Popen(
        command,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if process.stdout is None:
        raise RuntimeError("Tidak dapat membaca keluaran proses evaluasi.")
    for line in process.stdout:
        print(line, end="")
    return_code = process.wait()
    if return_code:
        raise subprocess.CalledProcessError(return_code, command)

    required_outputs = (
        output_dir / "per_kelas.csv",
        output_dir / "ringkasan_test.json",
        output_dir / "laporan_akurasi.txt",
        output_dir / "grafik" / "1_ringkasan_total.png",
        output_dir / "grafik" / "2_per_kelas.png",
    )
    missing = [str(path) for path in required_outputs if not path.is_file()]
    if not list(output_dir.glob("evaluation_*.log")):
        missing.append(str(output_dir / "evaluation_*.log"))
    if missing:
        raise FileNotFoundError(
            "Laporan evaluasi belum lengkap: " + ", ".join(missing)
        )

    with (output_dir / "per_kelas.csv").open(
        encoding="utf-8-sig", newline=""
    ) as file:
        rows = [cast(JsonRecord, row) for row in csv.DictReader(file)]
    return periksa_target(rows, output_dir)


def pasang_model(best: Path) -> Path:
    pass
    serving_model = MODELS_DIR / "best.pt"
    temporary_model = MODELS_DIR / f".best-{datetime.now():%Y%m%d%H%M%S%f}.tmp"
    try:
        shutil.copy2(best, temporary_model)
        temporary_model.replace(serving_model)
    finally:
        temporary_model.unlink(missing_ok=True)
    print(f"[INFO] Bobot lolos target dipasang: {serving_model}")
    return serving_model


def bersihkan_hasil_lama(run_dir: Path, log_path: Path) -> None:
    pass
    run_dir = Path(run_dir).resolve()
    old_run = (
        RESULTS_DIR / "runs" / "segment" / "runs" / "semua_kelas_yolo26n"
    ).resolve()
    expected_parent = (RESULTS_DIR / "runs" / "segment" / "runs").resolve()
    if old_run != run_dir and old_run.parent == expected_parent and old_run.is_dir():
        shutil.rmtree(old_run)
        print(f"[INFO] Hasil training/evaluasi lama dihapus: {old_run}")

    duplicate_model = MODELS_DIR / "best_semua_kelas.pt"
    if duplicate_model.is_file():
        duplicate_model.unlink()
        print(f"[INFO] Checkpoint duplikat dihapus: {duplicate_model}")

    current_log = Path(log_path).resolve()
    for old_log in (RESULTS_DIR / "logs").glob("training_semua_*.log"):
        if old_log.resolve() != current_log and old_log.is_file():
            old_log.unlink()
            print(f"[INFO] Log training lama dihapus: {old_log}")


def tampilkan_ringkasan_model(*, require_config: bool = False) -> None:
    print("=" * 70)
    print("MODEL ARCHITECTURE SUMMARY - VestCare YOLO26n-seg")
    print("=" * 70)
    print()
    print("Model type: YOLO26n-seg (Segmentation)")
    print("Task: Segmentasi dengan 5 kelas vestcare + 1 kelas internal")
    print("Input size: 512 x 512 x 3 (RGB)")
    print()

    cfg_path = ALGORITHM_DIR / "cfg" / "yolo26n-seg-semua-c3k.yaml"
    if not cfg_path.is_file():
        if require_config:
            raise FileNotFoundError(f"Konfigurasi arsitektur tidak ditemukan: {cfg_path}")
        print(f"[PERINGATAN] Konfigurasi arsitektur tidak ditemukan: {cfg_path}")
        return

    with cfg_path.open(encoding="utf-8") as file:
        cfg = yaml.safe_load(file)
    if not isinstance(cfg, dict):
        raise ValueError(f"Konfigurasi arsitektur tidak valid: {cfg_path}")

    print("BACKBONE LAYERS:")
    print("-" * 70)
    for layer_cfg in cfg.get("backbone", []):
        layer_type = layer_cfg[2] if len(layer_cfg) > 2 else "Unknown"
        layer_args = layer_cfg[3] if len(layer_cfg) > 3 else []
        repeats = layer_cfg[1] if len(layer_cfg) > 1 else 1
        details = f" {layer_args}" if layer_args else ""
        print(f"  - {layer_type} x{repeats}{details}")

    print()
    print("HEAD LAYERS:")
    print("-" * 70)
    for layer_cfg in cfg.get("head", []):
        layer_type = layer_cfg[2] if len(layer_cfg) > 2 else "Unknown"
        layer_args = layer_cfg[3] if len(layer_cfg) > 3 else []
        details = f" {layer_args}" if layer_args else ""
        print(f"  - {layer_type}{details}")

    print()
    print("OUTPUT HEADS:")
    print("   - Classification: 5 classes + 1 internal (non-target)")
    print("   - Bounding box: 4 coordinates (x, y, w, h)")
    print("   - Mask segmentation: Output mask per kelas")
    print()
    print("=" * 70)


def latih(data_yaml: Path, run_name: str) -> tuple[Path, Path]:
    if not torch.cuda.is_available():
        raise RuntimeError(
            "Training ini dikonfigurasi untuk GPU, tetapi CUDA tidak tersedia pada "
            "interpreter Python aktif. Jalankan dengan .venv\\Scripts\\python.exe."
        )

    print("\n" + "=" * 60)
    print("[INFO] Melatih satu model dengan gabungan semua dataset dan kelas")
    print(f"[INFO] Dataset config : {data_yaml}")
    print(f"[INFO] Jumlah kelas keluaran: {len(EXPECTED_CLASSES)}")
    print(f"[INFO] Kelas internal penolak objek: {SUPPORT_CLASS_NAME}")
    print(f"[INFO] model          : {MODEL}")
    print(f"[INFO] device         : {DEVICE}")
    print(f"[INFO] GPU            : {torch.cuda.get_device_name(int(DEVICE))}")
    print(
        f"[INFO] Resolusi       : {IMGSZ}px | batch: {BATCH} | "
        f"workers: {WORKERS} | epoch maks: {EPOCHS}"
    )
    print("=" * 60 + "\n")

    model: Any = YOLO(MODEL)

    tampilkan_ringkasan_model()
    print("Siap melatih model...\n")

    model.train(
        data=str(data_yaml),
        model=MODEL,
        epochs=EPOCHS,
        imgsz=IMGSZ,
        batch=BATCH,
        workers=WORKERS,
        device=DEVICE,
        project=PROJECT,
        name=run_name,
        task="segment",
        exist_ok=EXIST_OK,
        verbose=True,
        patience=PATIENCE,
        seed=SEED_LATIH,
        deterministic=DETERMINISTIC,
        cache=CACHE,
        amp=AMP,
        optimizer=OPTIMIZER,
        lr0=LR0,
        lrf=LRF,
        momentum=MOMENTUM,
        weight_decay=WEIGHT_DECAY,
        label_smoothing=LABEL_SMOOTHING,
        warmup_epochs=WARMUP_EPOCHS,
        warmup_momentum=WARMUP_MOMENTUM,
        warmup_bias_lr=WARMUP_BIAS_LR,
        box=BOX,
        cls=CLS,
        dfl=DFL,
        hsv_h=HSV_H,
        hsv_s=HSV_S,
        hsv_v=HSV_V,
        degrees=DEGREES,
        translate=TRANSLATE,
        scale=SCALE,
        shear=SHEAR,
        flipud=FLIPUD,
        fliplr=FLIPLR,
        mosaic=MOSAIC,
        mixup=MIXUP,
    )

    trainer = getattr(model, "trainer", None)
    save_dir = getattr(trainer, "save_dir", None)
    if not isinstance(save_dir, (str, Path)):
        raise RuntimeError("Trainer YOLO tidak menyediakan direktori hasil training.")
    run_dir = Path(save_dir)
    best = run_dir / "weights" / "best.pt"
    if not best.is_file():
        raise FileNotFoundError(f"best.pt tidak ditemukan setelah training: {best}")
    return run_dir.resolve(), best.resolve()


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description="Training segmentasi dengan gabungan dataset VestCare."
    )
    parser.add_argument(
        "--summary-only",
        action="store_true",
        help="tampilkan ringkasan arsitektur tanpa memulai training",
    )
    args = parser.parse_args(argv)
    if args.summary_only:
        tampilkan_ringkasan_model(require_config=True)
        return 0

    log_dir = RESULTS_DIR / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"training_semua_{datetime.now():%Y%m%d_%H%M%S_%f}.log"
    run_name = f"semua_kelas_yolo26n_{datetime.now():%Y%m%d_%H%M%S}"
    run_dir: Optional[Path] = None
    exit_code = 0
    try:
        with capture_console(log_path):
            data_yaml = buat_data_gabungan(run_name)
            dataset: JsonRecord = informasi_dataset(data_yaml)
            print(f"[INFO] Menggabungkan {len(DATASETS)} dataset utama ke satu proses training.")
            print(
                f"[INFO] Kelas keluaran: {', '.join(EXPECTED_CLASSES.values())} | "
                f"train: {dataset['train']['image_count']} gambar | "
                f"val: {dataset['val']['image_count']} gambar | "
                f"test: {dataset['test']['image_count']} gambar"
            )
            if dataset["train_val_image_overlap_count"]:
                raise ValueError(
                    "Data train dan val beririsan sebanyak "
                    f"{dataset['train_val_image_overlap_count']} gambar."
                )
            if dataset["train_test_image_overlap_count"] or dataset["val_test_image_overlap_count"]:
                raise ValueError("Dataset train/val/test memiliki gambar yang saling bertumpang.")

            run_dir, best = latih(data_yaml, run_name)
            results_csv = run_dir / "results.csv"
            with results_csv.open(encoding="utf-8-sig", newline="") as file:
                history = [cast(JsonRecord, row) for row in csv.DictReader(file)]
            if not history:
                raise ValueError(f"Tidak ada riwayat metrik training di {results_csv}")

            report: JsonRecord = {
                "model": MODEL,
                "checkpoint_best": str(best),
                "dataset_config": str(data_yaml),
                "dataset": dataset,
                "classes": EXPECTED_CLASSES,
                "training": {
                    "epochs_requested": EPOCHS,
                    "epochs_completed": len(history),
                    "last_epoch": history[-1].get("epoch"),
                    "last_epoch_metrics": history[-1],
                    "results_csv": str(results_csv),
                    "args_yaml": str(run_dir / "args.yaml"),
                },
                "validation": {},
                "console_log": str(run_dir / "training.log"),
            }
            simpan_laporan(run_dir, report)

            validation_model: Any = YOLO(str(best))
            for split in ("val", "test"):
                print(f"\n[INFO] Evaluasi checkpoint terbaik pada split {split}...")
                results: Any = validation_model.val(
                    data=str(data_yaml),
                    split=split,
                    imgsz=IMGSZ,
                    batch=BATCH,
                    workers=WORKERS,
                    device=DEVICE,
                    project=str(run_dir / "evaluation"),
                    name=split,
                    task="segment",
                    exist_ok=True,
                    verbose=True,
                    plots=True,
                    save_json=True,
                    save_txt=True,
                    save_conf=True,
                    classes=sorted(EXPECTED_CLASSES),
                )
                report["validation"][split] = ringkasan_metrik(results)
                report["validation"][split]["artifacts_dir"] = str(
                    run_dir / "evaluation" / split
                )
                simpan_laporan(run_dir, report)
                print(
                    (run_dir / "reports" / "training_report.txt")
                    .read_text(encoding="utf-8")
                )

            report["quality_gate"] = evaluasi_laporan(best, data_yaml, run_dir)
            report["detailed_evaluation_dir"] = report["quality_gate"]["report_dir"]
            report["quality_gate"]["deployed"] = False
            if report["quality_gate"]["passed"]:
                pasang_model(best)
                report["quality_gate"]["deployed"] = True
                report["quality_gate"]["serving_model"] = str(MODELS_DIR / "best.pt")
                print(
                    "[INFO] Restart server_rest_api.py agar server memuat bobot baru."
                )
            else:
                exit_code = 2
                report["quality_gate"]["serving_model"] = str(MODELS_DIR / "best.pt")
                print(
                    "[PERINGATAN] Target 98% belum tercapai. Model layanan lama "
                    "dipertahankan; periksa laporan per kelas dan anotasi yang salah."
                )
            simpan_laporan(run_dir, report)
            bersihkan_hasil_lama(run_dir, log_path)
            print(f"\n[INFO] Laporan lengkap: {run_dir / 'reports'}")
            print(f"[INFO] Laporan evaluasi, grafik, dan log: {run_dir / 'evaluation' / 'final'}")
            print(f"[INFO] Log mentah: {log_path}")
            print(f"[INFO] Bobot akhir ada di: {MODELS_DIR}")
    finally:
        if run_dir is not None and log_path.is_file():
            run_dir = Path(run_dir)
            shutil.copy2(log_path, run_dir / "training.log")
            raw_dir = run_dir / "raw"
            raw_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(log_path, raw_dir / "training.log")
            artifacts_file = run_dir / "reports" / "artifacts.json"
            if artifacts_file.is_file():
                artifacts = json.loads(artifacts_file.read_text(encoding="utf-8"))
                artifacts["training_log"] = str(run_dir / "training.log")
                artifacts["raw_training_log"] = str(raw_dir / "training.log")
                artifacts_file.write_text(
                    json.dumps(artifacts, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
    return exit_code


if __name__ == "__main__":
    raise SystemExit("Training hanya dijalankan melalui `python start_train.py` dari root proyek.")
