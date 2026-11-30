# VestCare - Sistem Deteksi dan Peringatan

VestCare menggunakan model segmentasi YOLO untuk mendeteksi objek di lingkungan jalan. Hasil deteksi diproses oleh logika Sugeno, pelacak gerak, dan sistem peringatan suara. Backend menyediakan REST API dan antarmuka web; perangkat ESP32 dapat mengirim frame dan telemetri ke server.

## Model yang Digunakan

API memakai checkpoint run lengkap `evaluasi_performa/hasil_training/runs/semua_kelas_yolo26n_20261128_151503/weights/best.pt` secara default. Run ini selesai 100 epoch; `args.yaml` mencatat `device: 0`, dan log training mencatat NVIDIA GeForce RTX 3050 6GB Laptop GPU. `results.csv` serta seluruh grafik dan hasil evaluasi yang tersedia sudah disalin ke folder run tersebut. `algoritma_yolo/models/best.pt` tidak ditimpa. `VEST_MODEL_PATH` dapat digunakan untuk memilih model lain secara eksplisit.

Ringkasan arsitektur checkpoint segmentasi:

| Atribut | Nilai |
|---|---|
| Arsitektur/tugas | YOLO26n-seg, segmentasi instance |
| Jumlah layer | 310 |
| Parameter | 3.085.506 |
| Komputasi | 10,4 GFLOPs pada input 640 |
| Resolusi inferensi default | 512 |
| Kelas dalam checkpoint API | 6 (5 kelas target + kelas internal) |

Pemetaan kelas dataset dan training saat ini:

| ID | Nama |
|---:|---|
| 0 | pohon |
| 1 | lubang |
| 2 | orang |
| 3 | motor |
| 4 | mobil |

Model menghasilkan prediksi kelas dan bounding box, serta koefisien mask untuk segmentasi objek. Ukuran dan detail layer dapat berbeda menurut checkpoint; gunakan perintah terminal di bagian [Melihat struktur model](#melihat-struktur-model-di-terminal) untuk membaca checkpoint yang tersedia.

Checkpoint default API memakai urutan `0 pohon, 1 mobil, 2 motor, 3 orang, 4 lubang, 5 __non_target_internal__`; aplikasi mendukung pemetaan kelas tersebut. Dataset saat ini memakai urutan lima kelas yang tercantum di atas. Evaluator `start_eval.py` tetap menggunakan checkpoint perbandingan RTX 3050 yang cocok dengan dataset lima kelas; evaluasi penuh terhadap checkpoint enam kelas tidak dijalankan ulang.

### Training

Jalankan `python start_train.py` dari root proyek untuk memulai pelatihan
deteksi dan segmentasi. Gunakan `--task detect` atau `--task segment` untuk
memilih satu jenis tugas saja. Opsi `--summary-only` menampilkan arsitektur,
kelas kumpulan data, jumlah parameter, perkiraan komputasi, bentuk keluaran
setiap lapisan, dan susunan modul tanpa memulai pelatihan.
Ringkasan menggunakan arsitektur YOLO26n untuk deteksi atau YOLO26n-seg untuk
segmentasi, disesuaikan dengan lima kelas kumpulan data aktif. Ringkasan juga
menampilkan konfigurasi perintah, nilai bawaan pustaka Ultralytics, serta nilai
pelatihan sistem yang tersimpan sebagai rujukan model aplikasi secara terpisah.

| Nilai | Nilai awal |
|---|---|
| Jenis tugas (`task`) | Deteksi dan segmentasi |
| Bobot awal | `yolo26n.pt` dan `yolo26n-seg.pt` |
| Kumpulan data (`dataset`) | `dataset/dataset/proses_yolo26/hasil/06_dataset_yolo26_70_15_15/` |
| Resolusi gambar (`imgsz`) | 512 |
| Gambar per kelompok (`batch`) | 4 |
| Putaran pelatihan maksimum (`epochs`) | 100 |
| Batas penghentian dini (`patience`) | 50 |
| Pekerja pemuat data (`workers`) | 0 |
| Perangkat (`device`) | Otomatis |
| Benih pengacakan (`seed`) | 0 |
| Pembagian data (`split`) | 70% latih / 15% validasi / 15% uji |

Setiap proses memeriksa pembagian data, lalu menyimpan bobot dan hasil evaluasi
validasi serta uji di `evaluasi_performa/hasil_training/runs/`. Hasil mencakup
metrik keseluruhan dan per kelas dalam berkas CSV/JSON, grafik, konfigurasi, dan
`train.log`. Metrik per kelas untuk data validasi dan uji juga dicetak ke
terminal. Pelatihan tidak mengganti bobot model aplikasi; periksa hasil evaluasi
dan `model.names` sebelum memasang bobot baru. Opsi `-h` menampilkan semua
pilihan dan nilai awalnya. Skrip pelatihan lama dan skrip pembanding tidak dapat
memulai pelatihan secara langsung; gunakan peluncur dari root proyek.

## Dataset dan Pembagian Data

### Dataset sumber

Preset dataset yang tercatat untuk training berada di:

```text
dataset/dataset/proses_yolo26/hasil/06_dataset_yolo26_70_15_15/{det,seg}/data.yaml
```

Preset tersebut mendeklarasikan pembagian **70:15:15** untuk **train:val:test**. Pada berkas dataset yang ada saat dokumentasi diperbarui, jumlah file gambar di folder split adalah:

| Folder sumber | File gambar |
|---|---:|
| `images/train` | 2.062 |
| `images/val` | 157 |
| `images/test` | 157 |

Angka file tidak sama dengan rasio foto asli: variasi hasil pengayaan/augmentasi berada di train, sedangkan val dan test berisi foto asli. README pipeline dataset juga menjelaskan bahwa split dilakukan per foto sumber.

Dokumentasi sebelumnya menyebut preset yang sama untuk task deteksi dan
segmentasi tanpa membagi ulang train menjadi validation. Implementasi `train.py`
tidak tersedia untuk memverifikasi perilaku tersebut.

Pipeline terpisah `train_semua.py` membentuk data training gabungan dengan cara:

1. Membaca langsung seluruh bagian **train**, **val**, dan **test** dari preset sumber.
2. Tidak membagi ulang data train menjadi validation.
3. Menambahkan gambar penunjang hanya ke data train.
4. Membuat manifest `train.txt`, `val.txt`, dan `test.txt` di `evaluasi_performa/hasil_training/runs/dataset_splits/<nama-run>/`, lalu menulis konfigurasi `dataset/dataset_gabungan.yaml`.
5. Mengevaluasi checkpoint terbaik pada split **val** dan **test** yang independen.

Untuk membuat atau membaca preset dataset 70:15:15, lihat `dataset/dataset/proses_yolo26/scripts/06_dataset_yolo26.py` dan `dataset/dataset/proses_yolo26/README.md`. Skrip preset opsional 70:20:10 adalah `dataset/dataset/proses_yolo26/scripts/06b_dataset_yolo26_70_20_10.py`; preset itu bukan yang dirujuk `train_semua.py` saat ini.

## Hasil Training dan Evaluasi

Run lengkap yang dipakai API berada di `evaluasi_performa/hasil_training/runs/semua_kelas_yolo26n_20261128_151503/`. Folder itu berisi `weights/best.pt`, `weights/last.pt`, `args.yaml`, `results.csv` hingga epoch 100, matriks konfusi, kurva akurasi/PR/F1, gambar batch, serta hasil evaluasi val dan test beserta lognya. Log training yang ditemukan disalin ke `logs/training_semua_20261128_151503_233419.log`; rekaman log itu sendiri hanya sampai epoch 5/100, sedangkan CSV dan evaluasi tersimpan lengkap.

`start_eval.py` tetap memakai checkpoint YOLO26n-seg perbandingan GPU RTX 3050 untuk evaluasi dataset lima kelas. Gunakan `--model` untuk memilih checkpoint lain secara eksplisit. Checkpoint run lengkap enam kelas dipakai oleh API; jangan gunakan evaluator lima kelas untuknya tanpa pemetaan dataset yang sesuai.

## Alur Sistem

1. Model YOLO memprediksi kelas, confidence, bounding box, dan mask.
2. `fuzzy_sugeno/fuzzysugeno.py` memvalidasi kelas, menganalisis urgensi/jarak, dan melacak pergerakan objek.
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

Atur `VEST_API_KEY` di `.env` dengan nilai acak minimal 32 karakter. Jangan commit atau membagikan nilai rahasia. Variabel lain seperti `VEST_MODEL_PATH`, `VEST_IMGSZ`, `VEST_CONF`, dan konfigurasi Supabase bersifat opsional; nilai default ada di `integrasi_dan_demonstrasi/vestcare_web/server_rest_api.py`.

Bangun dashboard React dari root proyek sebelum menjalankan server lokal:

```powershell
npm --prefix integrasi_dan_demonstrasi/vestcare_web/web/react ci
npm --prefix integrasi_dan_demonstrasi/vestcare_web/web/react run build
```

Jalankan server:

```powershell
python -m vestcare_web.server
```

Dokumentasi API tersedia di `http://127.0.0.1:8080/docs`. Port default adalah `8080`; server juga dapat menggunakan variabel `PORT` atau `VEST_PORT`.

### Training dan Evaluasi

Jalankan ringkasan konfigurasi tanpa memulai training, atau mulai training penuh:

```powershell
python start_train.py -h
python start_train.py
python start_train.py -t detect
python start_train.py -t segment
python start_train.py -s -t detect
python start_train.py -s -t segment
python start_train.py -e 100 -b 8 -w 4
python start_train.py -d 0
```

Gunakan `-d 0` jika CUDA tersedia, atau `-d cpu` untuk menjalankan training di
CPU. Opsi panjang tetap tersedia, misalnya `--task detect`. Hasil tersimpan di
`evaluasi_performa/hasil_training/runs`; checkpoint serving tidak ditimpa.

Evaluasi memakai `start_eval.py`. Opsi dataset dan split dapat dilihat dengan:

```powershell
python start_eval.py --help
python evaluasi_performa/start_eval.py --help
```

Untuk menampilkan checklist pertanggungjawaban dan membuat diagram tanpa
menjalankan evaluasi model:

```powershell
python start_eval.py --panduan --hasil eval_panduan
```

Perintah ini mencetak daftar di terminal dan menyimpan `daftar_pertanggungjawaban.txt`
serta `grafik/5_kerangka_pertanggungjawaban.png` di folder yang ditentukan.

Secara default evaluasi memakai `dataset/dataset_gabungan.yaml`, split `val`, dan checkpoint YOLO26n-seg hasil run GPU RTX 3050. Untuk split test, gunakan `--split test`. Jika perlu memilih checkpoint lain secara eksplisit, gunakan `--model <path-best.pt>`; urutan kelas checkpoint harus sama dengan dataset.

## Melihat Struktur Model di Terminal

Aktifkan virtual environment terlebih dahulu, lalu jalankan dari root proyek.

Ringkasan parameter dan FLOPs untuk model PyTorch:

```powershell
python -c "from ultralytics import YOLO; YOLO(r'evaluasi_performa/hasil_training/runs/semua_kelas_yolo26n_20261128_151503/weights/best.pt').info(detailed=True, verbose=True)"
```

Struktur modul PyTorch:

```powershell
python -c "from ultralytics import YOLO; print(YOLO(r'evaluasi_performa/hasil_training/runs/semua_kelas_yolo26n_20261128_151503/weights/best.pt'))"
```

`info()` Ultralytics hanya berlaku untuk model PyTorch `.pt`; metode tersebut tidak mendukung model ONNX. Untuk melihat input/output ONNX, pasang paket tambahan di virtual environment:

```powershell
python -m pip install onnx onnxruntime
python -c "import onnxruntime as ort; s=ort.InferenceSession(r'algoritma_yolo/models/best.onnx', providers=['CPUExecutionProvider']); print('Input:', [(i.name,i.shape,i.type) for i in s.get_inputs()]); print('Output:', [(o.name,o.shape,o.type) for o in s.get_outputs()])"
```

## Model ONNX

`algoritma_yolo/models/best.onnx` adalah model ekspor untuk inferensi ONNX. Informasi file dan graph yang tersedia:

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
yolo predict model=algoritma_yolo/models/best.onnx source=gambar.jpg imgsz=512 conf=0.25
```

## Berkas Proyek Penting

| Berkas/folder | Fungsi |
|---|---|
| `evaluasi_performa/hasil_training/runs/semua_kelas_yolo26n_20261128_151503/weights/best.pt` | Bobot PyTorch default API dari run lengkap |
| `evaluasi_performa/hasil_training/runs/semua_kelas_yolo26n_20261128_151503/results.csv` | Metrik training yang sudah tersimpan |
| `evaluasi_performa/perbandingan_yolo11n-yolo26n/hasil/07_perbandingan_model/70_15_15/seg/yolo26n_seed0/weights/best.pt` | Checkpoint terpisah untuk evaluasi lima kelas GPU RTX 3050 |
| `algoritma_yolo/models/best.pt` | Bobot lama yang dipertahankan dan tidak ditimpa |
| `algoritma_yolo/models/best.onnx` | Ekspor ONNX |
| `start_train.py` | Entry point training dari root proyek |
| `algoritma_yolo/train_cli.py` | CLI training, validasi dataset, dan evaluasi |
| `evaluasi_performa/start_eval.py` | Evaluasi model |
| `dataset/split_dataset.py` | Validasi dan pemisahan dataset |
| `dataset/dataset_gabungan.yaml` | Konfigurasi dataset evaluasi |
| `fuzzy_sugeno/fuzzysugeno.py` | Mesin fuzzy utama |
| `integrasi_dan_demonstrasi/vestcare_web/` | Frontend, backend, library, dan migrasi Supabase |
| `dataset/dataset/` | Dataset sumber, pipeline, dan hasil olah; lihat `README.md` di folder tersebut |
| `integrasi_dan_demonstrasi/hardware/arduino/` | Firmware perangkat |
| `PETA_PROYEK.md` | Peta struktur proyek berbahasa Indonesia |
| `PETA_PROYEK.md` | Peta bukti 37 butir checklist pengujian |
