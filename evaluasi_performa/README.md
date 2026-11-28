# 4. Evaluasi Performa

| # | Bukti yang diminta | Status | Lokasi yang tersedia / tindak lanjut |
|---:|---|---|---|
| 1 | Confusion matrix | Ada | Hasil test segmentasi YOLO11n-seg dan YOLO26n-seg ada di `perbandingan_yolo11n-yolo26n/grafik/test/{yolo11n_seed0,yolo26n_seed0}/`. |
| 2 | Precision, recall, F1-score, IoU, dan mAP | Sebagian | Precision/recall/F1/mAP tersedia di `perbandingan_yolo11n-yolo26n/hasil/07_perbandingan_model/70_15_15/` dan grafik PR/F1; metrik IoU terpisah serta evaluasi detect belum ditemukan. |
| 3 | Grafik training dan validation loss | Ada | `results.png` pada folder run YOLO11n-seg dan YOLO26n-seg di `perbandingan_yolo11n-yolo26n/hasil/07_perbandingan_model/70_15_15/seg/`. |
| 4 | Hasil pengujian masing-masing kelas | Ada | `perbandingan_per_kelas_lengkap.csv` dan tabel per kelas di `perbandingan_yolo11n-yolo26n/README.md`. |
| 5 | Evaluasi estimasi jarak | Sebagian | Batas estimasi diuji di `../integrasi_dan_demonstrasi/vestcare_web/library/suara-natural-ai/uji_fuzzy_sugeno.py`; evaluasi terhadap jarak ground-truth belum ditemukan. |
| 6 | Evaluasi ketepatan peringatan | Sebagian | Ada unit test logika fuzzy/peringatan, tetapi belum ditemukan data berlabel dan laporan akurasi peringatan. |
| 7 | Pengukuran latensi dan FPS | Sebagian | Laporan perbandingan mencatat waktu inferensi ms/gambar, sekaligus menyatakan pengukuran tidak konsisten; pengukuran FPS terkontrol belum ditemukan. |

Laporan perbandingan yang tersedia hanya untuk **segmentasi**, memakai satu seed.
Folder run terbaru `hasil_training/runs/segmentasi_yolo26n_20261128_211419/` belum
memiliki hasil akhir saat dipetakan; jangan gabungkan log parsialnya dengan laporan
perbandingan sebagai satu eksperimen.
