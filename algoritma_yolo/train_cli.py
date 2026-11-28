import argparse
import csv
import json
import math
import os
from pathlib import Path
import sys
import traceback
from datetime import datetime
from typing import Any, cast


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from project_paths import (
    COMPLETE_TRAINING_RUN,
    COMPLETE_TRAINING_SEGMENT_MODEL,
    DATASET_DIR,
    RESULTS_DIR,
)

DEFAULT_DATASET = (
    DATASET_DIR
    / "proses_yolo26"
    / "hasil"
    / "06_dataset_yolo26_70_15_15"
)
DEFAULT_OUTPUT = RESULTS_DIR / "runs"
TASKS = {
    "detect": ("det", "yolo26n.pt", "box"),
    "segment": ("seg", "yolo26n-seg.pt", "seg"),
}
DEFAULT_IMGSZ = 512
DEFAULT_BATCH = 4
DEFAULT_PATIENCE = 50
DEFAULT_WORKERS = 0
ULTRALYTICS_DEFAULT_FIELDS = (
    "optimizer",
    "lr0",
    "lrf",
    "momentum",
    "weight_decay",
    "warmup_epochs",
    "warmup_momentum",
    "warmup_bias_lr",
    "box",
    "cls",
    "dfl",
    "hsv_h",
    "hsv_s",
    "hsv_v",
    "degrees",
    "translate",
    "scale",
    "fliplr",
    "mosaic",
    "mixup",
    "close_mosaic",
    "amp",
)
HYPERPARAMETER_LABELS = {
    "optimizer": "Pengoptimal",
    "lr0": "Laju pembelajaran awal",
    "lrf": "Faktor laju pembelajaran akhir",
    "momentum": "Momentum",
    "weight_decay": "Pengurangan bobot",
    "warmup_epochs": "Putaran pelatihan pemanasan",
    "warmup_momentum": "Momentum pemanasan",
    "warmup_bias_lr": "Laju bias saat pemanasan",
    "box": "Bobot kerugian kotak",
    "cls": "Bobot kerugian kelas",
    "dfl": "Bobot kerugian distribusi",
    "hsv_h": "Variasi rona warna",
    "hsv_s": "Variasi kejenuhan warna",
    "hsv_v": "Variasi kecerahan",
    "degrees": "Rentang rotasi gambar",
    "translate": "Rentang pergeseran gambar",
    "scale": "Rentang perubahan ukuran",
    "fliplr": "Peluang pembalikan mendatar",
    "mosaic": "Peluang penggabungan empat gambar",
    "mixup": "Peluang pencampuran gambar",
    "close_mosaic": "Putaran sebelum penggabungan gambar dihentikan",
    "amp": "Presisi campuran otomatis",
}
SYSTEM_RUN_LABELS = {
    "task": "Jenis tugas",
    "epochs": "Jumlah putaran pelatihan maksimum",
    "imgsz": "Resolusi gambar",
    "batch": "Jumlah gambar per kelompok",
    "patience": "Batas penghentian dini",
    "workers": "Jumlah pekerja pemuat data",
    "device": "Perangkat komputasi",
    "optimizer": "Pengoptimal",
    "seed": "Benih pengacakan",
    "deterministic": "Pengulangan hasil yang konsisten",
    "lr0": "Laju pembelajaran awal",
    "lrf": "Faktor laju pembelajaran akhir",
    "momentum": "Momentum",
    "weight_decay": "Pengurangan bobot",
    "warmup_epochs": "Putaran pelatihan pemanasan",
    "warmup_momentum": "Momentum pemanasan",
    "warmup_bias_lr": "Laju bias saat pemanasan",
    "box": "Bobot kerugian kotak",
    "cls": "Bobot kerugian kelas",
    "dfl": "Bobot kerugian distribusi",
    "mosaic": "Peluang penggabungan empat gambar",
    "mixup": "Peluang pencampuran gambar",
    "degrees": "Rentang rotasi gambar",
    "translate": "Rentang pergeseran gambar",
    "scale": "Rentang perubahan ukuran",
    "amp": "Presisi campuran otomatis",
}


class Tee:
    def __init__(self, console, log_file):
        self.console = console
        self.log_file = log_file

    def write(self, text):
        self.console.write(text)
        self.log_file.write(text)
        return len(text)

    def flush(self):
        self.console.flush()
        self.log_file.flush()

    def isatty(self):
        return self.console.isatty()

    def fileno(self):
        return self.console.fileno()

    @property
    def encoding(self):
        return self.console.encoding


class IndonesianArgumentDefaultsHelpFormatter(argparse.ArgumentDefaultsHelpFormatter):
    def _get_help_string(self, action):
        help_string = super()._get_help_string(action)
        if help_string is None:
            return None
        return help_string.replace("(default:", "(nilai awal:")

    def start_section(self, heading):
        if heading == "options":
            heading = "pilihan"
        super().start_section(heading)


class IndonesianArgumentParser(argparse.ArgumentParser):
    def format_help(self):
        help_text = super().format_help()
        return (
            help_text.replace("(nilai awal: auto)", "(nilai awal: otomatis)")
            .replace(
                "(nilai awal: both)",
                "(nilai awal: deteksi dan segmentasi)",
            )
            .replace("(nilai awal: False)", "(nilai awal: tidak)")
        )


def parse_args(argv=None):
    parser = IndonesianArgumentParser(
        description="Latih model YOLO deteksi dan segmentasi pada dataset VestCare.",
        formatter_class=IndonesianArgumentDefaultsHelpFormatter,
        add_help=False,
    )
    parser.add_argument(
        "-h",
        "--help",
        action="help",
        help="tampilkan keterangan ini lalu keluar",
    )
    parser.add_argument(
        "-t",
        "--task",
        choices=("both", "detect", "segment"),
        default="both",
        help="jenis pelatihan: deteksi dan segmentasi, deteksi saja, atau segmentasi saja",
    )
    parser.add_argument(
        "-D",
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET,
        help="folder kumpulan data 70:15:15 yang berisi det/ dan seg/",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="folder induk untuk hasil pelatihan dan evaluasi",
    )
    parser.add_argument(
        "-e", "--epochs", type=int, default=100, help="jumlah putaran pelatihan maksimum"
    )
    parser.add_argument(
        "-i",
        "--imgsz",
        type=int,
        default=DEFAULT_IMGSZ,
        help="resolusi gambar; nilai awal mengikuti pelatihan GPU yang tersimpan",
    )
    parser.add_argument(
        "-b",
        "--batch",
        type=int,
        default=DEFAULT_BATCH,
        help="jumlah gambar per kelompok; nilai awal mengikuti pelatihan GPU yang tersimpan",
    )
    parser.add_argument(
        "-p",
        "--patience",
        type=int,
        default=DEFAULT_PATIENCE,
        help="jumlah putaran tanpa peningkatan sebelum penghentian dini",
    )
    parser.add_argument(
        "-w",
        "--workers",
        type=int,
        default=DEFAULT_WORKERS,
        help="jumlah pekerja pemuat data",
    )
    parser.add_argument(
        "-d",
        "--device",
        default="auto",
        help="perangkat komputasi, misalnya 0 untuk GPU pertama atau cpu",
    )
    parser.add_argument(
        "-s",
        "--summary-only",
        action="store_true",
        help="tampilkan ringkasan model tanpa memulai pelatihan",
    )
    args = parser.parse_args(argv)
    if args.epochs < 1 or args.imgsz < 1 or args.batch < 1 or args.workers < 0:
        parser.error(
            "jumlah putaran, resolusi gambar, dan jumlah gambar per kelompok "
            "harus sekurang-kurangnya 1; pekerja data tidak boleh negatif"
        )
    if args.patience < 0:
        parser.error("batas penghentian dini tidak boleh negatif")
    return args


def validate_dataset(dataset, tasks):
    audit = dataset / "audit_split.txt"
    if not audit.is_file():
        raise FileNotFoundError(
            f"Berkas pemeriksaan pembagian data tidak ditemukan: {audit}. "
            "Buat kumpulan data dengan "
            "`python dataset/dataset/proses_yolo26/scripts/06_dataset_yolo26.py`."
        )
    audit_text = audit.read_text(encoding="utf-8")
    required_audit = (
        "preset=70-15-15",
        "seed=0",
        "kelompok bocor (ada di >1 sisi): 0",
    )
    missing = [line for line in required_audit if line not in audit_text]
    if missing:
        raise ValueError(
            f"Berkas pemeriksaan pembagian data tidak cocok atau tidak lengkap: {audit}"
        )

    for task in tasks:
        mode = TASKS[task][0]
        data_yaml = dataset / mode / "data.yaml"
        if not data_yaml.is_file():
            raise FileNotFoundError(f"Berkas kumpulan data tidak ditemukan: {data_yaml}")
        for split in ("train", "val", "test"):
            images = dataset / mode / "images" / split
            labels = dataset / mode / "labels" / split
            split_label = {"train": "latih", "val": "validasi", "test": "uji"}[split]
            if not images.is_dir() or not labels.is_dir():
                raise FileNotFoundError(
                    f"Folder gambar atau label untuk data {split_label} "
                    f"tidak ditemukan di {dataset / mode}"
                )
            if not any(images.iterdir()):
                raise ValueError(f"Tidak ada gambar untuk data {split_label} di {images}")


def as_float(value):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def load_class_names(data_yaml):
    import yaml

    data = yaml.safe_load(data_yaml.read_text(encoding="utf-8"))
    raw_names = data.get("names") if isinstance(data, dict) else None
    if isinstance(raw_names, list):
        names = dict(enumerate(raw_names))
    elif isinstance(raw_names, dict):
        names = {int(index): name for index, name in raw_names.items()}
    else:
        raise ValueError(
            f"Berkas kumpulan data tidak mencantumkan nama kelas: {data_yaml}"
        )
    if not names or sorted(names) != list(range(len(names))):
        raise ValueError(f"Nomor kelas di {data_yaml} harus berurutan mulai dari 0.")
    if not all(isinstance(name, str) for name in names.values()):
        raise ValueError(f"Nama kelas di {data_yaml} harus berupa teks.")
    return {index: str(name) for index, name in names.items()}


def build_summary_model(checkpoint, task, data_yaml):
    import copy

    from ultralytics import YOLO
    from ultralytics.nn.tasks import DetectionModel, SegmentationModel

    names = load_class_names(data_yaml)
    yolo = YOLO(checkpoint)
    model = yolo.model
    if not isinstance(model, (DetectionModel, SegmentationModel)):
        raise TypeError(
            f"Berkas bobot tidak memuat model YOLO yang didukung: {checkpoint}"
        )
    raw_yaml = model.yaml
    if not isinstance(raw_yaml, dict):
        raise TypeError(f"Konfigurasi arsitektur tidak tersedia: {checkpoint}")
    model_yaml = cast(dict[str, Any], copy.deepcopy(raw_yaml))
    model_yaml["nc"] = len(names)
    if task == "detect":
        network = DetectionModel(model_yaml, ch=3, verbose=False)  # type: ignore[arg-type]
    else:
        network = SegmentationModel(model_yaml, ch=3, verbose=False)  # type: ignore[arg-type]
    network.names = names
    yolo.model = network
    yolo.task = task
    return yolo, names


def print_system_training_reference():
    args_path = COMPLETE_TRAINING_RUN / "args.yaml"
    print("\nPelatihan sistem tersimpan sebagai rujukan model aplikasi")
    print(f"Bobot rujukan  : {COMPLETE_TRAINING_SEGMENT_MODEL}")
    print(f"Berkas nilai   : {args_path}")
    if not args_path.is_file():
        print("Berkas nilai pelatihan sistem tidak ditemukan.")
        return

    import yaml

    config = yaml.safe_load(args_path.read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise ValueError(f"Berkas nilai pelatihan sistem tidak sah: {args_path}")
    fields = (
        "task",
        "epochs",
        "imgsz",
        "batch",
        "patience",
        "workers",
        "device",
        "optimizer",
        "seed",
        "deterministic",
        "lr0",
        "lrf",
        "momentum",
        "weight_decay",
        "warmup_epochs",
        "warmup_momentum",
        "warmup_bias_lr",
        "box",
        "cls",
        "dfl",
        "mosaic",
        "mixup",
        "degrees",
        "translate",
        "scale",
        "amp",
    )
    print("Nilai yang tercatat pada berkas konfigurasi:")
    print(f"  Bobot yang tersimpan: {Path(str(config.get('model', ''))).name}")
    for field in fields:
        label = SYSTEM_RUN_LABELS.get(field, field)
        value = config.get(field, "tidak tercatat")
        if field == "task":
            value = {"detect": "deteksi", "segment": "segmentasi"}.get(
                str(value), value
            )
        elif field == "deterministic":
            value = "ya" if value else "tidak"
        print(f"  {label} ({field}): {value}")


def print_training_configuration(args, tasks):
    from ultralytics.utils import DEFAULT_CFG_DICT

    task_names = {"detect": "deteksi", "segment": "segmentasi"}
    print("\nKonfigurasi pelatihan dari perintah ini")
    print(f"Jenis tugas (task): {', '.join(task_names[task] for task in tasks)}")
    print(f"Kumpulan data (dataset): {args.dataset}")
    print("Pembagian data (split): 70% latih / 15% validasi / 15% uji")
    print("Benih pengacakan (seed): 0")
    print("Hasil konsisten (deterministic): ya")
    print(f"Putaran pelatihan maksimum (epochs): {args.epochs}")
    print(f"Resolusi gambar (imgsz): {args.imgsz} x {args.imgsz}")
    print(f"Gambar per kelompok (batch): {args.batch}")
    print(f"Batas penghentian dini (patience): {args.patience}")
    print(f"Pekerja pemuat data (workers): {args.workers}")
    print(
        f"Perangkat komputasi (device): "
        f"{'otomatis' if args.device == 'auto' else args.device}"
    )
    print(f"Folder hasil (output): {args.output}")
    print("Evaluasi (evaluation): data validasi dan data uji")
    for task in tasks:
        mode, checkpoint, _ = TASKS[task]
        data_yaml = args.dataset / mode / "data.yaml"
        names = load_class_names(data_yaml)
        print(f"\nTugas {task_names[task]}")
        print(f"  Bobot awal     : {checkpoint}")
        print(f"  Konfigurasi data: {data_yaml}")
        print(f"  Jumlah kelas   : {len(names)}")
        print(f"  Kelas          : {', '.join(names.values())}")
    print("\nNilai bawaan pustaka Ultralytics yang tidak diubah oleh perintah")
    for field in ULTRALYTICS_DEFAULT_FIELDS:
        label = HYPERPARAMETER_LABELS[field]
        value = DEFAULT_CFG_DICT.get(field, "tidak tersedia")
        if value == "auto":
            value = "otomatis"
        print(f"  {label} ({field}): {value}")
    print_system_training_reference()


def print_model_summary(yolo, checkpoint, task, imgsz, class_names):
    from collections import Counter

    import torch
    from ultralytics.utils.torch_utils import get_flops

    network = yolo.model
    modules = list(network.modules())
    parameters = list(network.parameters())
    activations = (
        torch.nn.SiLU,
        torch.nn.ReLU,
        torch.nn.LeakyReLU,
        torch.nn.GELU,
        torch.nn.Hardswish,
        torch.nn.Mish,
        torch.nn.PReLU,
        torch.nn.Sigmoid,
        torch.nn.Tanh,
    )
    activation_counts = Counter(
        type(module).__name__
        for module in modules
        if isinstance(module, activations)
    )
    batch_norms = [
        module
        for module in modules
        if isinstance(module, torch.nn.modules.batchnorm._BatchNorm)
    ]
    total_params = sum(parameter.numel() for parameter in parameters)
    trainable_params = sum(
        parameter.numel() for parameter in parameters if parameter.requires_grad
    )
    head = network.model[-1]
    backbone_end = len(network.yaml.get("backbone", []))
    head_index = len(network.model) - 1
    stride = torch.as_tensor(getattr(network, "stride", []))
    stride_values = [int(value) for value in stride.tolist()]
    flops = get_flops(network, imgsz)
    component_ranges = (
        ("Ekstraksi fitur", 0, backbone_end - 1),
        ("Penggabungan fitur", backbone_end, head_index - 1),
        ("Prediksi", head_index, head_index),
    )

    task_label = "deteksi" if task == "detect" else "segmentasi"
    print(f"Ringkasan model {task_label}")
    print(f"Bobot awal       : {checkpoint}")
    print(f"Jenis tugas      : {task_label}")
    print(f"Ukuran model     : {network.yaml.get('scale', '-')}")
    print(f"Resolusi masukan : {imgsz} x {imgsz}")
    print(f"Bentuk masukan   : 1 x 3 x {imgsz} x {imgsz}")
    print(f"Jumlah kelas     : {len(class_names)}")
    for index, name in class_names.items():
        print(f"  Kelas {index}         : {name}")
    print(f"Langkah fitur    : {stride_values}")
    print(f"Jumlah lapisan   : {len(network.model)}")
    print("Komponen         :")
    for name, first, last in component_ranges:
        if first <= last:
            print(f"  {name}: lapisan {first}-{last} ({last - first + 1} lapisan)")
    print(f"Jumlah modul     : {len(modules)}")
    print(f"Jumlah parameter : {total_params:,}")
    print(f"Parameter terlatih: {trainable_params:,}")
    print(f"Komputasi        : {flops:.2f} miliar operasi titik-mengambang")
    print(f"Jenis kepala keluaran: {type(head).__name__}")
    head_details = (
        ("nc", "Jumlah kelas"),
        ("nl", "Jumlah tingkat fitur"),
        ("reg_max", "Jumlah tingkat regresi kotak"),
        ("nm", "Jumlah koefisien mask tiap objek"),
        ("npr", "Lebar kanal pembuat purwarupa mask"),
    )
    for attribute, label in head_details:
        if hasattr(head, attribute):
            print(f"  {label}: {getattr(head, attribute)}")
    print(f"Lapisan normalisasi per kelompok: {len(batch_norms)}")
    print("Fungsi aktivasi:")
    if activation_counts:
        for name, count in sorted(activation_counts.items()):
            print(f"  {name}: {count}")
    else:
        print("  Tidak ditemukan")

    def format_shapes(value):
        if isinstance(value, torch.Tensor):
            return str(list(value.shape))
        if isinstance(value, (tuple, list)):
            return "[" + ", ".join(format_shapes(item) for item in value) + "]"
        if isinstance(value, dict):
            return "{" + ", ".join(
                f"{key}: {format_shapes(item)}" for key, item in value.items()
            ) + "}"
        return type(value).__name__

    layer_outputs = {}
    hooks = []
    for index, layer in enumerate(network.model):
        hooks.append(
            layer.register_forward_hook(
                lambda _module, _inputs, output, layer_index=index:
                    layer_outputs.__setitem__(layer_index, format_shapes(output))
            )
        )
    was_training = network.training
    try:
        network.eval()
        parameter = next(network.parameters())
        sample = torch.zeros(1, 3, imgsz, imgsz, device=parameter.device)
        with torch.inference_mode():
            network(sample)
    finally:
        for hook in hooks:
            hook.remove()
        network.train(was_training)

    print("\nRincian lapisan utama")
    print(
        f"{'Nomor':>5}  {'Bagian':<21} {'Sumber':<12} {'Modul':<24} "
        f"{'Parameter':>12}  Bentuk keluaran"
    )
    for index, layer in enumerate(network.model):
        if index < backbone_end:
            component = "Ekstraksi fitur"
        elif index == head_index:
            component = "Prediksi"
        else:
            component = "Penggabungan fitur"
        source = str(getattr(layer, "f", "-"))
        layer_type = getattr(layer, "type", type(layer).__name__)
        layer_params = getattr(
            layer, "np", sum(parameter.numel() for parameter in layer.parameters())
        )
        output_shape = layer_outputs.get(index, "tidak tersedia")
        print(
            f"{index:>3}  {component:<10} {source:<12} {layer_type:<24} "
            f"{layer_params:>12,}  {output_shape}"
        )
    print("\nSusunan modul lengkap")
    print(network)


def show_model_summaries(args):
    tasks = list(TASKS) if args.task == "both" else [args.task]
    for task in tasks:
        mode, checkpoint, _ = TASKS[task]
        data_yaml = args.dataset / mode / "data.yaml"
        if not data_yaml.is_file():
            raise FileNotFoundError(f"Konfigurasi dataset tidak ditemukan: {data_yaml}")
        model, names = build_summary_model(checkpoint, task, data_yaml)
        print_model_summary(model, checkpoint, task, args.imgsz, names)


def metric_rows(result, task, split, names):
    import numpy as np

    group = getattr(result, TASKS[task][2], None)
    if group is None:
        raise RuntimeError(
            f"Metrik {TASKS[task][2]} tidak tersedia untuk tugas {task}."
        )

    precision = as_float(getattr(group, "mp", None))
    recall = as_float(getattr(group, "mr", None))
    overall = {
        "task": task,
        "split": split,
        "precision": precision,
        "recall": recall,
        "map50": as_float(getattr(group, "map50", None)),
        "map50_95": as_float(getattr(group, "map", None)),
    }
    overall["f1"] = (
        2 * precision * recall / (precision + recall)
        if precision is not None and recall is not None and precision + recall
        else None
    )

    def values(attribute):
        raw = getattr(group, attribute, None)
        if raw is None:
            return np.array([])
        if hasattr(raw, "detach"):
            raw = raw.detach().cpu().numpy()
        return np.asarray(raw, dtype=float).reshape(-1)

    precisions = values("p")
    recalls = values("r")
    ap50 = values("ap50")
    ap = getattr(group, "ap", None)
    if ap is None:
        ap = np.array([])
    elif hasattr(ap, "detach"):
        ap = ap.detach().cpu().numpy()
    ap = np.asarray(ap, dtype=float)
    ap = np.mean(ap, axis=1) if ap.ndim == 2 else ap.reshape(-1)

    per_class = []
    for index, name in names.items():
        class_precision = as_float(precisions[index]) if index < len(precisions) else None
        class_recall = as_float(recalls[index]) if index < len(recalls) else None
        f1 = (
            2 * class_precision * class_recall / (class_precision + class_recall)
            if class_precision is not None
            and class_recall is not None
            and class_precision + class_recall
            else None
        )
        per_class.append({
            "task": task,
            "split": split,
            "class": name,
            "precision": class_precision,
            "recall": class_recall,
            "f1": f1,
            "map50": as_float(ap50[index]) if index < len(ap50) else None,
            "map50_95": as_float(ap[index]) if index < len(ap) else None,
        })
    return overall, per_class


def write_csv(path, rows, columns):
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def save_plots(run_dir, overall_rows, class_rows, tasks):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    metric_names = ("precision", "recall", "f1", "map50", "map50_95")
    metric_labels = (
        "Prediksi tepat",
        "Objek sebenarnya ditemukan",
        "Keseimbangan ketepatan dan temuan",
        "Rerata ketepatan tumpang tindih 50%",
        "Rerata ketepatan tumpang tindih 50-95%",
    )
    fig, axes = plt.subplots(
        1, len(tasks), figsize=(7 * len(tasks), 5), squeeze=False
    )
    for axis, task in zip(axes[0], tasks):
        rows = [row for row in overall_rows if row["task"] == task]
        x = np.arange(len(metric_names))
        width = 0.36
        for offset, split in enumerate(("val", "test")):
            row = next((item for item in rows if item["split"] == split), {})
            values = [row.get(metric) or 0 for metric in metric_names]
            split_label = "Validasi" if split == "val" else "Uji"
            axis.bar(x + (offset - 0.5) * width, values, width, label=split_label)
        task_label = "Deteksi" if task == "detect" else "Segmentasi"
        axis.set_title(f"{task_label} - metrik keseluruhan")
        axis.set_ylabel("Nilai")
        axis.set_xticks(x, metric_labels)
        axis.set_ylim(0, 1)
        axis.grid(axis="y", alpha=0.25)
        axis.legend()
    fig.suptitle("Metrik evaluasi akhir: validasi dibanding uji")
    fig.tight_layout()
    fig.savefig(run_dir / "metrics_overall.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    for task in tasks:
        task_rows = [row for row in class_rows if row["task"] == task]
        class_names = list(dict.fromkeys(row["class"] for row in task_rows))
        if not class_names:
            continue
        fig, axes = plt.subplots(
            1, 2, figsize=(max(12, len(class_names) * 2.2), 5), squeeze=False
        )
        for axis, split in zip(axes[0], ("val", "test")):
            rows = {row["class"]: row for row in task_rows if row["split"] == split}
            x = np.arange(len(class_names))
            width = 0.16
            for index, (metric, label) in enumerate(zip(metric_names, metric_labels)):
                y = [rows.get(name, {}).get(metric) or 0 for name in class_names]
                axis.bar(x + (index - 2) * width, y, width, label=label)
            split_label = "Validasi" if split == "val" else "Uji"
            task_label = "Deteksi" if task == "detect" else "Segmentasi"
            axis.set_title(f"{task_label} - {split_label} per kelas")
            axis.set_ylabel("Nilai")
            axis.set_xticks(x, class_names, rotation=25, ha="right")
            axis.set_ylim(0, 1)
            axis.grid(axis="y", alpha=0.25)
            axis.legend(fontsize="small")
        fig.tight_layout()
        fig.savefig(
            run_dir / f"metrics_per_class_{task}.png",
            dpi=160,
            bbox_inches="tight",
        )
        plt.close(fig)


def train(args, run_dir):
    import torch
    from ultralytics import YOLO
    from ultralytics.utils import DEFAULT_CFG_DICT

    tasks = list(TASKS) if args.task == "both" else [args.task]

    overall_rows = []
    class_rows = []
    summary = {
        "seed": 0,
        "split": "70:15:15",
        "dataset": str(args.dataset),
        "tasks": tasks,
        "initial_weights": {
            task: TASKS[task][1]
            for task in tasks
        },
        "data_yaml": {
            task: str(args.dataset / TASKS[task][0] / "data.yaml")
            for task in tasks
        },
        "epochs": args.epochs,
        "imgsz": args.imgsz,
        "batch": args.batch,
        "patience": args.patience,
        "workers": args.workers,
        "device": args.device,
        "deterministic": True,
        "save_period": 10,
        "plots": True,
        "ultralytics_defaults": {
            field: DEFAULT_CFG_DICT.get(field)
            for field in ULTRALYTICS_DEFAULT_FIELDS
        },
        "evaluation_splits": ["val", "test"],
        "runs": {},
    }

    for task in tasks:
        mode, checkpoint, _ = TASKS[task]
        data_yaml = args.dataset / mode / "data.yaml"
        names = load_class_names(data_yaml)
        task_label = "deteksi" if task == "detect" else "segmentasi"
        print(f"\nMemulai pelatihan {task_label}: {checkpoint}", flush=True)
        model = YOLO(checkpoint)
        device = None if args.device == "auto" else args.device
        model.train(
            data=str(data_yaml),
            epochs=args.epochs,
            imgsz=args.imgsz,
            batch=args.batch,
            patience=args.patience,
            seed=0,
            deterministic=True,
            workers=args.workers,
            device=device,
            project=str(run_dir),
            name=f"{task}_train",
            exist_ok=True,
            plots=True,
            save_period=10,
        )

        best_weights = run_dir / f"{task}_train" / "weights" / "best.pt"
        if not best_weights.is_file():
            raise FileNotFoundError(
                f"Pelatihan selesai tetapi bobot terbaik tidak ditemukan: {best_weights}"
            )
        trained_model = YOLO(str(best_weights))
        summary["runs"][task] = {
            "best_weights": str(best_weights.resolve()),
            "evaluation": {},
            "per_class": {},
        }

        for split in ("val", "test"):
            task_label = "deteksi" if task == "detect" else "segmentasi"
            split_label = "validasi" if split == "val" else "uji"
            print(f"\nEvaluasi akhir {task_label}: {split_label}", flush=True)
            result = trained_model.val(
                data=str(data_yaml),
                split=split,
                imgsz=args.imgsz,
                batch=args.batch,
                workers=args.workers,
                device=device,
                project=str(run_dir),
                name=f"{task}_{split}",
                exist_ok=True,
                plots=True,
                verbose=True,
            )
            overall, per_class = metric_rows(result, task, split, names)
            overall_rows.append(overall)
            class_rows.extend(per_class)
            summary["runs"][task]["evaluation"][split] = overall
            summary["runs"][task]["per_class"][split] = per_class
            print(
                f"  Ketepatan prediksi={overall['precision']}, "
                f"proporsi objek nyata yang ditemukan={overall['recall']}, "
                f"keseimbangan ketepatan dan temuan={overall['f1']}, "
                f"rerata ketepatan deteksi pada tumpang tindih 50%={overall['map50']}, "
                "rerata ketepatan deteksi pada tumpang tindih 50-95%="
                f"{overall['map50_95']}",
                flush=True,
            )
            for class_row in per_class:
                print(
                    f"  {class_row['class']}: ketepatan prediksi="
                    f"{class_row['precision']}, "
                    "proporsi objek nyata yang ditemukan="
                    f"{class_row['recall']}, "
                    "keseimbangan ketepatan dan temuan="
                    f"{class_row['f1']}, "
                    "rerata ketepatan deteksi pada tumpang tindih 50%="
                    f"{class_row['map50']}, "
                    "rerata ketepatan deteksi pada tumpang tindih 50-95%="
                    f"{class_row['map50_95']}",
                    flush=True,
                )

    write_csv(
        run_dir / "metrics_overall.csv",
        overall_rows,
        ("task", "split", "precision", "recall", "f1", "map50", "map50_95"),
    )
    write_csv(
        run_dir / "metrics_per_class.csv",
        class_rows,
        ("task", "split", "class", "precision", "recall", "f1", "map50", "map50_95"),
    )
    (run_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    save_plots(run_dir, overall_rows, class_rows, tasks)
    print(f"\nHasil tersimpan: {run_dir}", flush=True)
    for filename in (
        "train.log",
        "metrics_overall.csv",
        "metrics_per_class.csv",
        "summary.json",
        "metrics_overall.png",
    ):
        print(f"  {filename}: {run_dir / filename}", flush=True)


def main(argv=None):
    args = parse_args(argv)
    args.dataset = args.dataset.expanduser().resolve()
    args.output = args.output.expanduser().resolve()
    tasks = list(TASKS) if args.task == "both" else [args.task]

    if args.summary_only:
        for task in tasks:
            data_yaml = args.dataset / TASKS[task][0] / "data.yaml"
            if not data_yaml.is_file():
                raise FileNotFoundError(
                    f"Konfigurasi dataset tidak ditemukan: {data_yaml}"
                )
        print_training_configuration(args, tasks)
        show_model_summaries(args)
        return 0

    validate_dataset(args.dataset, tasks)
    if args.device not in ("auto", "cpu"):
        import torch

        if not torch.cuda.is_available():
            raise RuntimeError(
                f"Device '{args.device}' diminta, tetapi CUDA tidak tersedia pada Python aktif."
            )
    run_dir = args.output / datetime.now().strftime("run_%Y%m%d_%H%M%S_%f")
    run_dir.mkdir(parents=True, exist_ok=False)
    log_path = run_dir / "train.log"
    original_stdout, original_stderr = sys.stdout, sys.stderr
    with log_path.open("w", encoding="utf-8", buffering=1) as log_file:
        sys.stdout = Tee(original_stdout, log_file)
        sys.stderr = Tee(original_stderr, log_file)
        try:
            print_training_configuration(args, tasks)
            print(f"Folder proses    : {run_dir}", flush=True)
            train(args, run_dir)
        except Exception:
            traceback.print_exc()
            raise
        finally:
            sys.stdout.flush()
            sys.stderr.flush()
            sys.stdout, sys.stderr = original_stdout, original_stderr
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
