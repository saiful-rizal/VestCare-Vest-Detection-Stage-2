# 2. Algoritma YOLO

| # | Bukti yang diminta | Status | Lokasi yang tersedia / tindak lanjut |
|---:|---|---|---|
| 1 | Dasar pemilihan YOLO26n dari jurnal | Belum ditemukan | Kode training dan eksperimen ada, tetapi daftar jurnal/literatur dan alasan pemilihan yang mengutip sumber belum ditemukan. |
| 2 | Tabel eksperimen perbandingan model YOLO | Ada | `../evaluasi_performa/perbandingan_yolo11n-yolo26n/README.md` dan tabel di `../evaluasi_performa/perbandingan_yolo11n-yolo26n/hasil/07_perbandingan_model/70_15_15/`. Perbandingan ini khusus segmentasi dan satu seed. |
| 3 | Arsitektur YOLO11n | Sebagian | Artefak eksperimen YOLO11n-seg ada di `../evaluasi_performa/perbandingan_yolo11n-yolo26n/hasil/07_perbandingan_model/70_15_15/seg/yolo11n_seed0/`; diagram arsitektur YOLO11n dan varian deteksi belum ditemukan. |
| 4 | Arsitektur YOLO26n detect dan segment | Sebagian | Pipeline segmentasi ada di `train_semua.py`; ringkasan arsitektur tersedia melalui opsi `--summary-only` pada entry point root. |
| 5 | Diagram internal seluruh blok | Belum ditemukan | Belum ada diagram blok model tersimpan. |
| 6 | Excel simulasi perhitungan CNN | Belum ditemukan | Berkas Excel (`.xlsx`) tidak ditemukan. |
| 7 | Perhitungan dimensi tensor setiap layer | Sebagian | Ringkasan arsitektur di `train_semua.py` mencantumkan konfigurasi layer; hasil dimensi tensor belum disimpan sebagai laporan. |
| 8 | Perhitungan parameter dan FLOPs | Sebagian | Parameter/FLOPs segmentasi tercatat di laporan perbandingan; ringkasan konfigurasi training belum mengarsipkan hasilnya. |

Dari root proyek, jalankan `python start_train.py -s` untuk melihat jumlah
parameter, perkiraan komputasi, bentuk keluaran setiap lapisan, dan susunan
modul tanpa memulai pelatihan. Ringkasan juga memuat nilai perintah pelatihan,
nilai bawaan Ultralytics, dan nilai dari berkas konfigurasi model aplikasi yang
tersimpan. Jalankan `python start_train.py` untuk memulai pelatihan; terminal
dan berkas hasil akan menyertakan metrik setiap kelas.
