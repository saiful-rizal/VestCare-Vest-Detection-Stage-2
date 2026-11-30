# 1. Dataset

| # | Bukti yang diminta | Status | Lokasi yang tersedia / tindak lanjut |
|---:|---|---|---|
| 1 | Dataset asli primer dan sekunder | Ada | Primer: gambar sumber per kelas di `dataset/dataset/proses_yolo26/dataset_sumber_asli/`. Sekunder: arsip ZIP di `dataset/dataset/sumber_penunjang/`. `dataset/dataset/sumber_utama/` hanya berisi lima konfigurasi `data.yaml`, bukan gambar. |
| 2 | Dataset sebelum dan sesudah cleaning | Ada | Sumber awal di `dataset/dataset/proses_yolo26/dataset_sumber_asli/`; hasil `bersih/`, `ditolak/`, dan `laporan_cleaning.csv` di `dataset/dataset/proses_yolo26/hasil/01_cleaning/`. |
| 3 | Contoh hasil labeling bounding box dan polygon | Ada | `dataset/dataset/proses_yolo26/hasil/03_labelling/gambar_berlabel/`, `labels_det/`, `labels_seg/`, dan `laporan_labelling.csv`. |
| 4 | Contoh hasil augmentasi | Ada | Gambar dan label di `dataset/dataset/proses_yolo26/hasil/04_pengayaan/`; manifest ada di `manifest_pengayaan.csv`. |
| 5 | Grafik distribusi dataset per kelas | Sebagian | Jumlah per kelas tersedia di `dataset/dataset/proses_yolo26/hasil/06_dataset_yolo26_70_15_15/laporan_split.csv` dan ringkasan fitur di `hasil/05_fitur_bentuk/ringkasan_per_kelas.csv`; grafik distribusi khusus belum ditemukan. |
| 6 | Tabel pembagian train, validation, dan test | Ada | `dataset/dataset/proses_yolo26/hasil/06_dataset_yolo26_70_15_15/laporan_split.csv`. |
| 7 | Alasan pembagian dataset | Ada | Penjelasan split per foto sumber di `README.md` proyek; proporsi dan seed aktual dicatat di `audit_split.txt`. |
| 8 | Bukti pemeriksaan kualitas dan kebocoran data | Ada | `dataset/dataset/proses_yolo26/hasil/01_cleaning/laporan_cleaning.csv` dan `dataset/dataset/proses_yolo26/hasil/06_dataset_yolo26_70_15_15/audit_split.txt`. Audit menyatakan kelompok bocor `0` dan val/test tidak berisi varian augmentasi. |
| 9 | Notebook audit kualitas dataset | Ada | [Notebook](notebooks/08_audit_kualitas_dataset_terpisah.ipynb); laporan agregat ada di [hasil audit kualitas](audit/08_audit_kualitas/70_15_15/). |
| 10 | Notebook validasi anotasi | Ada | [Notebook](notebooks/08b_validasi_anotasi_FINAL.ipynb); laporan agregat ada di [hasil validasi anotasi](audit/08b_validasi_anotasi_otomatis/70_15_15/). |

Untuk split aktif, gunakan `audit_split.txt` sebagai catatan faktual 70:15:15.
Contoh split lama di dokumentasi pipeline tidak menggantikan audit tersebut.
Notebook mencari root repo melalui `project_paths.py` dan membaca data dari submodule `dataset/dataset/proses_yolo26/`. Pastikan submodule sudah diinisialisasi sebelum menjalankan notebook.
