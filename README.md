# VestCare - Sistem Deteksi dan Peringatan

VestCare menggunakan model segmentasi YOLO untuk mendeteksi objek di lingkungan jalan. Hasil deteksi diproses oleh logika Sugeno, pelacak gerak, dan sistem peringatan suara. Backend menyediakan REST API dan antarmuka web; perangkat ESP32 dapat mengirim frame dan telemetri ke server.

## Model yang Digunakan

Server memuat `models/best.pt` secara default. Ringkasan checkpoint yang tersedia saat dokumentasi ini diperbarui:

| Atribut | Nilai |
|---|---|
| Arsitektur/tugas | YOLO26n-seg, segmentasi instance |
| Jumlah layer | 310 |
| Parameter | 3.084.955 |
| Komputasi | 10,4 GFLOPs |
| Resolusi inferensi default | 512 |
| Kelas dalam checkpoint aktif | 5 |

Pemetaan kelas checkpoint aktif:

| ID | Nama |
|---:|---|
| 0 | pohon |
| 1 | mobil |
| 2 | motor |
| 3 | orang |
| 4 | lubang |

Model menghasilkan prediksi kelas dan bounding box, serta koefisien mask untuk segmentasi objek. Ukuran dan detail layer dapat berbeda menurut checkpoint; gunakan perintah terminal di bagian [Melihat struktur model](#melihat-struktur-model-di-terminal) untuk membaca checkpoint yang tersedia.

### Konfigurasi Training Saat Ini

Konfigurasi di `train_semua.py` menetapkan:

| Parameter | Nilai |
|---|---|
| Bobot awal | `yolo26n-seg.pt` |
| Resolusi | 512 |
| Batch | 4 |
| Maksimum epoch | 100 |
| Optimizer | AdamW |
| Learning rate awal | 0,001 |
| Seed | 0 |
| Device | GPU 0 |
| Patience | 50 |
| Split dataset | 70% train / 15% val / 15% test |

Training memerlukan CUDA/GPU. Skrip akan berhenti dengan pesan error jika CUDA tidak tersedia.

**Perbedaan checkpoint dan konfigurasi training:** checkpoint `models/best.pt` yang ada saat ini mencatat lima kelas. Sementara itu, `train_semua.py` saat ini menambahkan kelas internal `__non_target_internal__` ke konfigurasi training, sehingga hasil training baru dapat memiliki enam kelas. Jangan menganggap nama kelas checkpoint lama otomatis sama dengan hasil training baru; periksa `model.names` setelah training sebelum mengganti model layanan atau mengekspor ONNX.

## Dataset dan Pembagian Data

### Dataset sumber

Preset segmentasi yang digunakan oleh `train_semua.py` berada di:

```text
vestcare-dataset/hasil/06_dataset_yolo26_70_15_15/seg/data.yaml
```

Preset tersebut mendeklarasikan pembagian **70:15:15** untuk **train:val:test**. Pada berkas dataset yang ada saat dokumentasi diperbarui, jumlah file gambar di folder split adalah:

| Folder sumber | File gambar |
|---|---:|
| `images/train` | 2.062 |
| `images/val` | 157 |
| `images/test` | 157 |

Angka file tidak sama dengan rasio foto asli: variasi hasil pengayaan/augmentasi berada di train, sedangkan val dan test berisi foto asli. README pipeline dataset juga menjelaskan bahwa split dilakukan per foto sumber.

### Pembagian yang dilakukan `train_semua.py`

Saat membentuk data training gabungan, skrip:

1. Membaca langsung seluruh bagian **train**, **val**, dan **test** dari preset sumber.
2. Tidak membagi ulang data train menjadi validation.
3. Menambahkan gambar penunjang hanya ke data train.
4. Membuat manifest `train.txt`, `val.txt`, dan `test.txt` di `data/results/runs/dataset_splits/<nama-run>/`, lalu menulis konfigurasi `dataset_gabungan.yaml`.
5. Mengevaluasi checkpoint terbaik pada split **val** dan **test** yang independen.

Untuk membuat atau membaca preset dataset 70:15:15, lihat `vestcare-dataset/scripts/06_dataset_yolo26.py` dan `vestcare-dataset/README.md`. Skrip preset opsional 70:20:10 adalah `vestcare-dataset/scripts/06b_dataset_yolo26_70_20_10.py`; preset itu bukan yang dirujuk `train_semua.py` saat ini.

## Hasil Training dan Evaluasi

Berikut hasil tercatat untuk run `semua_kelas_yolo26n_20261107_154452`. Evaluasi memakai checkpoint terbaik pada **312 gambar validation (`val`)**, dengan lima kelas. Tidak ada evaluasi test independen yang tercatat untuk run ini.

### Ringkasan training

| Ukuran | Hasil |
|---|---:|
| Gambar train | 2.778 |
| Gambar validation | 312 |
| Overlap train-validation | 0 gambar |
| Epoch selesai | 100 / 100 |
| Durasi training tercatat | 29.825,4 detik (sekitar 8 jam 17 menit) |

Loss pada epoch terakhir (epoch 100):

| Loss | Train | Validation |
|---|---:|---:|
| Box | 0,81905 | 1,08035 |
| Segmentasi | 1,19443 | 1,63396 |
| Klasifikasi | 0,48865 | 0,77390 |
| L1 | 0,00821 | 0,01567 |
| Semantik | 0,16891 | 0 |

Loss adalah nilai optimisasi per epoch; gunakan metrik precision/recall/mAP pada bagian berikutnya untuk menilai performa deteksi.

### Metrik keseluruhan

| Jenis prediksi | Precision | Recall | F1 | mAP@0.50 | mAP@0.50:0.95 |
|---|---:|---:|---:|---:|---:|
| Bounding box | 88,51% | 78,06% | 82,95% | 85,41% | 64,77% |
| Mask segmentasi | 89,08% | 78,22% | 83,30% | 84,76% | 61,18% |

`mAP@0.50:0.95` merata-ratakan AP pada ambang IoU 0,50 sampai 0,95. Nilai ini berbeda dari akurasi klasifikasi biasa.

### Metrik bounding box per kelas

| Kelas | Gambar | Instance | Precision | Recall | F1 | mAP@0.50 | mAP@0.50:0.95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| pohon | 76 | 76 | 98,46% | 100,00% | 99,23% | 99,50% | 90,44% |
| mobil | 87 | 269 | 89,77% | 75,05% | 81,75% | 84,56% | 58,57% |
| motor | 61 | 358 | 91,29% | 79,07% | 84,74% | 88,82% | 63,85% |
| orang | 93 | 281 | 85,83% | 73,67% | 79,28% | 80,81% | 58,64% |
| lubang | 60 | 88 | 77,18% | 62,50% | 69,07% | 73,36% | 52,36% |

### Metrik mask segmentasi per kelas

| Kelas | Precision | Recall | F1 | mAP@0.50 | mAP@0.50:0.95 |
|---|---:|---:|---:|---:|---:|
| pohon | 98,52% | 100,00% | 99,26% | 99,50% | 87,80% |
| mobil | 91,53% | 76,37% | 83,27% | 84,49% | 54,16% |
| motor | 94,82% | 81,79% | 87,82% | 91,82% | 58,01% |
| orang | 82,74% | 70,46% | 76,11% | 76,28% | 53,09% |
| lubang | 77,77% | 62,50% | 69,30% | 71,69% | 52,83% |

Jumlah gambar per kelas dapat tumpang tindih karena satu gambar dapat mengandung beberapa kelas. Total instance validasi yang tercatat adalah 1.072.

### Metrik tingkat-gambar dan kecepatan

Pada confidence `0.25`, evaluasi tingkat-gambar mencatat **251 dari 312 gambar benar (80,45%)**. Metrik agregat tingkat-gambar: precision mikro **92,20%**, recall mikro **90,98%**, F1 mikro **91,59%**, dan F1 makro **91,43%**. Ini adalah metrik kustom laporan evaluasi; jangan samakan dengan mAP.

| Kelas | Akurasi gambar | F1 gambar |
|---|---:|---:|
| pohon | 99,36% | 98,67% |
| mobil | 96,47% | 93,99% |
| motor | 98,40% | 96,00% |
| orang | 92,95% | 86,59% |
| lubang | 92,63% | 81,89% |

Kecepatan yang dilaporkan adalah **17,21 ms/gambar (sekitar 58,1 FPS)** untuk batch 1, termasuk preprocessing dan postprocessing, pada perangkat yang menjalankan evaluasi. Kecepatan dapat berbeda pada hardware lain.

### Interpretasi dan artefak

- Hasil terbaik tercatat pada kelas **pohon**; nilai terendah ada pada kelas **lubang**, terutama recall dan mAP mask.
- Laporan quality gate menetapkan target `0.98` untuk precision dan mAP@0.50 setiap kelas. Run ini **tidak lulus** target tersebut, sehingga laporan menyatakan checkpoint tidak dipasang otomatis sebagai model serving.
- Seluruh angka di atas adalah hasil **validation**, bukan hasil test independen. Nama file `ringkasan_test.json` tidak berarti split yang dievaluasi adalah test; isi laporan menyatakan `split: val`.
- Ringkasan arsitektur di laporan training lama berbeda sedikit dari ringkasan checkpoint lokal saat ini. Untuk detail arsitektur `models/best.pt` yang benar-benar tersedia, jalankan perintah pada bagian [Melihat Struktur Model di Terminal](#melihat-struktur-model-di-terminal).

Laporan dan grafik yang menjadi sumber angka:

- [Ringkasan run training](data/results/run_final/README.md)
- [Laporan metrik teks](data/results/run_final/evaluation/final/laporan_akurasi.txt)
- [Data evaluasi JSON](data/results/run_final/evaluation/final/ringkasan_test.json)
- [Metrik training dan quality gate](data/results/run_final/reports/training_report.json)
- [Grafik metrik keseluruhan](data/results/run_final/evaluation/final/grafik/1_ringkasan_total.png)
- [Grafik metrik per kelas](data/results/run_final/evaluation/final/grafik/2_per_kelas.png)
- [Grafik hasil tingkat-gambar](data/results/run_final/evaluation/final/grafik/4_tingkat_gambar.png)
- [Kurva training per epoch](data/results/run_final/results.png)

## Alur Sistem

1. Model YOLO memprediksi kelas, confidence, bounding box, dan mask.
2. `fuzzysugeno.py` memvalidasi kelas, menganalisis urgensi/jarak, dan melacak pergerakan objek.
3. Backend mengirim hasil deteksi dan peringatan suara ke API/dashboard. Perangkat ESP32 dapat mengirim frame dan telemetri.

Level urgensi yang digunakan sistem: `AMAN`, `INFO`, `WASPADA`, dan `BAHAYA`.

## Instalasi dan Menjalankan

Gunakan PowerShell dari direktori root proyek:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Jika PowerShell memblokir aktivasi virtual environment, izinkan skrip hanya untuk sesi terminal ini:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

Atur `VEST_API_KEY` di `.env` dengan nilai acak minimal 32 karakter. Jangan commit atau membagikan nilai rahasia. Variabel lain seperti `VEST_MODEL_PATH`, `VEST_IMGSZ`, `VEST_CONF`, dan konfigurasi Supabase bersifat opsional; nilai default ada di `server_rest_api.py`.

Jalankan server:

```powershell
python server.py
```

Dokumentasi API tersedia di `http://127.0.0.1:8080/docs`. Port default adalah `8080`; server juga dapat menggunakan variabel `PORT` atau `VEST_PORT`.

### Training dan Evaluasi

Jalankan training:

```powershell
python start_train.py
```

`start_train.py` akan menggunakan `.venv\Scripts\python.exe` jika tersedia. Setelah training selesai, skrip dapat memasang bobot yang lolos pemeriksaan ke `models/best.pt`.

Evaluasi memakai `start_eval.py`. Opsi dataset dan split dapat dilihat dengan:

```powershell
python start_eval.py --help
```

Secara default evaluasi menggunakan `dataset/dataset_gabungan.yaml` dan split `val`.
Untuk menampilkan daftar pertanggungjawaban dan membuat diagram tanpa evaluasi model,
jalankan `python start_eval.py --panduan --hasil eval_panduan`. Untuk menguji split
test preset sumber, tentukan dataset dan split secara eksplisit; pastikan kelas pada
dataset cocok dengan kelas model.

## Melihat Struktur Model di Terminal

Aktifkan virtual environment terlebih dahulu, lalu jalankan dari root proyek.

Ringkasan parameter dan FLOPs untuk model PyTorch:

```powershell
python -c "from ultralytics import YOLO; YOLO(r'models/best.pt').info(detailed=True, verbose=True)"
```

Struktur modul PyTorch:

```powershell
python -c "from ultralytics import YOLO; print(YOLO(r'models/best.pt'))"
```

`info()` Ultralytics hanya berlaku untuk model PyTorch `.pt`; metode tersebut tidak mendukung model ONNX. Untuk melihat input/output ONNX, pasang paket tambahan di virtual environment:

```powershell
python -m pip install onnx onnxruntime
python -c "import onnxruntime as ort; s=ort.InferenceSession(r'models/best.onnx', providers=['CPUExecutionProvider']); print('Input:', [(i.name,i.shape,i.type) for i in s.get_inputs()]); print('Output:', [(o.name,o.shape,o.type) for o in s.get_outputs()])"
```

## Model ONNX

`models/best.onnx` adalah model ekspor untuk inferensi ONNX. Informasi file dan graph yang tersedia:

| Atribut | Nilai |
|---|---|
| Ukuran file | 11.069.662 byte (sekitar 11,1 MB) |
| Opset | 18 |
| Node graph ONNX | 416 |
| Initializer | 257 |
| Input | `images`, `[1, 3, 512, 512]`, `float` |
| Output deteksi | `output0`, `[1, 41, 5376]`, `float` |
| Output proto mask | `output1`, `[1, 32, 128, 128]`, `float` |

Output ONNX adalah tensor mentah model; gunakan Ultralytics atau post-processing yang sesuai untuk mengubahnya menjadi deteksi dan mask yang dapat dibaca.

Contoh inferensi dengan Ultralytics:

```powershell
yolo predict model=models/best.onnx source=gambar.jpg imgsz=512 conf=0.25
```

## Berkas Proyek Penting

| Berkas/folder | Fungsi |
|---|---|
| `models/best.pt` | Bobot PyTorch default untuk server |
| `models/best.onnx` | Ekspor ONNX |
| `train_semua.py` | Persiapan data gabungan dan training |
| `start_train.py` | Entry point training |
| `start_eval.py` | Evaluasi model |
| `dataset_gabungan.yaml` | Konfigurasi dataset gabungan yang dibuat oleh training |
| `fuzzysugeno.py` | Analisis urgensi dan pelacakan hasil |
| `server.py` | Entry point server |
| `server_rest_api.py` | REST API, inferensi, dan konfigurasi server |
| `web/` | Frontend/dashboard |
| `hardware/arduino/` | Firmware perangkat |
| `vestcare-dataset/` | Pipeline dan dokumentasi pembuatan dataset |
