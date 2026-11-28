from pathlib import Path


ROOT = Path(__file__).resolve().parent
DATASET_AREA_DIR = ROOT / "dataset"
DATASET_DIR = DATASET_AREA_DIR / "dataset"
DATASET_CONFIG = DATASET_AREA_DIR / "dataset_gabungan.yaml"
ALGORITHM_DIR = ROOT / "algoritma_yolo"
MODELS_DIR = ALGORITHM_DIR / "models"
EVALUATION_DIR = ROOT / "evaluasi_performa"
RESULTS_DIR = EVALUATION_DIR / "hasil_training"
COMPARISON_DIR = EVALUATION_DIR / "perbandingan_yolo11n-yolo26n"
RTX3050_SEGMENT_MODEL = (
    COMPARISON_DIR
    / "hasil"
    / "07_perbandingan_model"
    / "70_15_15"
    / "seg"
    / "yolo26n_seed0"
    / "weights"
    / "best.pt"
)
COMPLETE_TRAINING_RUN = (
    RESULTS_DIR / "runs" / "semua_kelas_yolo26n_20261128_151503"
)
COMPLETE_TRAINING_SEGMENT_MODEL = (
    COMPLETE_TRAINING_RUN / "weights" / "best.pt"
)
INTEGRATION_DIR = ROOT / "integrasi_dan_demonstrasi"
WEB_DIR = INTEGRATION_DIR / "vestcare_web"
