# 4. Evaluasi Performa

## Daftar pertanggungjawaban eksperimen

Gunakan daftar ini sebagai kerangka laporan. Isi dengan bukti dari run yang sama;
jangan mengisi hasil yang tidak diukur atau menyamakan benchmark publik dengan hasil
VestCare.

1. **Tujuan dan ruang lingkup:** masalah yang diukur, skenario pemakaian, kelas target,
   jenis tugas (deteksi/segmentasi), batas keberhasilan, serta alasan pemilihan model.
2. **Dataset dan izin:** asal data, pemilik, lisensi/izin, tanggal pengumpulan,
   persetujuan privasi bila relevan, kriteria inklusi/eksklusi, dan jumlah gambar serta
   instance per kelas.
3. **Anotasi dan mutu label:** definisi setiap kelas, panduan bounding box/mask,
   penanganan objek terpotong/tertutup/ambigu, alat dan versi anotasi, pemeriksaan
   konsistensi, serta sampel label yang diaudit.
4. **Pembagian data dan kebocoran:** jumlah dan proporsi train/val/test, unit pembagian
   (foto sumber/video/kelompok), seed, daftar atau hash berkas, pemeriksaan duplikasi,
   dan bukti bahwa varian/augmentasi satu sumber tidak menyeberang split.
5. **Preprocessing dan augmentasi:** ukuran input, resize/letterbox, normalisasi,
   format warna, transformasi yang dipakai, probabilitas/batas augmentasi, serta
   kepastian bahwa augmentasi hanya diterapkan pada train.
6. **Model dan training:** varian/ukuran model dan tugas, sumber checkpoint awal,
   konfigurasi serta versi library, optimizer, learning rate, epoch, batch, image size,
   seed, perangkat, durasi, log loss, penghentian dini, dan alasan memilih `best.pt`.
7. **Protokol evaluasi:** split yang digunakan (nyatakan val atau test), checkpoint,
   confidence dan IoU, batch/resolusi/perangkat, rumus metrik, jumlah sampel, dan
   apakah hasil merupakan satu run atau rerata beberapa seed.
8. **Hasil dan kesalahan:** precision, recall, F1, mAP50 dan mAP50–95 per kelas untuk
   box/mask; confusion matrix, false positive/negative, contoh benar/salah, serta
   metrik per varian/kondisi bila relevan.
9. **Interpretasi metrik:** jelaskan bahwa P/R/mAP YOLO menilai objek dengan pencocokan
   IoU, sedangkan metrik tingkat-gambar menilai hadir/tidaknya kelas. Laporkan rumus
   hitungan yang dipakai; jangan menyebut exact-match gambar sebagai mAP atau akurasi
   objek.
10. **Reproduksibilitas dan artefak:** perintah, commit/versi kode, environment dan
    versi library, YAML dataset, konfigurasi training, checkpoint, log, CSV/JSON,
    grafik, dan lokasi berkas input/output.
11. **Deployment dan keterbatasan:** latensi (ms/gambar), FPS, ukuran model, format
    ekspor, perangkat dan kondisi pengukuran, ambang confidence, kelas/kondisi lemah,
    batas penggunaan, pemantauan, serta kriteria rollback atau evaluasi ulang.
12. **Keterkaitan literatur:** jelaskan bagian yang menjadi konteks dari artikel dan
    bagian yang benar-benar diuji pada dataset VestCare. Artikel kedua merupakan
    tinjauan sekunder atas sumber publik; jangan menyajikannya sebagai replikasi
    independen atau klaim performa VestCare.

## Referensi YOLO26

- Sapkota, R., Cheppally, R. H., Sharda, A., & Karkee, M. (2026). *YOLO26: Key
  Architectural Enhancements and Performance Benchmarking for Real-Time Object
  Detection*. arXiv:2509.25164v5. DOI:
  [10.48550/arXiv.2509.25164](https://doi.org/10.48550/arXiv.2509.25164).
- Chakrabarty, S. (2026). *YOLO26: An Analysis of NMS-Free End to End Framework for
  Real-Time Object Detection*. arXiv:2601.12882v2. DOI:
  [10.48550/arXiv.2601.12882](https://doi.org/10.48550/arXiv.2601.12882).
  Artikel ini menyatakan bahwa analisisnya merangkum dokumentasi dan benchmark publik
  Ultralytics.

Kedua artikel memberi **konteks literatur** tentang arsitektur, inferensi end-to-end,
benchmark, dan trade-off deployment. Hasil pengukuran pada dataset, checkpoint, dan
perangkat VestCare tetap harus dilaporkan sebagai eksperimen proyek tersendiri.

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

## Menjalankan evaluasi

Dari direktori root proyek, cetak daftar pertanggungjawaban dan buat diagram
berdasarkan konteks kedua artikel tanpa menjalankan training atau evaluasi model:

```powershell
python start_eval.py --panduan --hasil eval_panduan
```

Daftar dicetak ke terminal dan disimpan sebagai
`eval_panduan/daftar_pertanggungjawaban.txt`; diagram ada di
`eval_panduan/grafik/5_kerangka_pertanggungjawaban.png`.

Untuk menghitung hasil model aktual dan menyimpan grafik evaluasi ke folder `eval`:

```powershell
python start_eval.py --hasil eval
```

Perintah tersebut menampilkan precision, recall, F1, mAP, dan perhitungan TP/FP/FN
di terminal; laporan lengkap juga disimpan di folder output. Grafik metrik aktual
serta diagram kerangka pertanggungjawaban dengan referensi artikel dihasilkan di
`eval/grafik/`. Diagram tersebut adalah ringkasan metodologis, bukan gambar atau
benchmark yang disalin dari artikel.

Artefak utama:

- `eval/laporan_akurasi.txt`: hasil dan perhitungan yang dicetak ke terminal.
- `eval/ringkasan_test.json`: konfigurasi evaluasi, hasil, dan sitasi.
- `eval/per_kelas.csv` dan `eval/per_varian.csv`: tabel rinci.
- `eval/kesalahan_gambar.csv` serta contoh prediksi: audit kesalahan.
- `eval/grafik/1_ringkasan_total.png` dan `2_per_kelas.png`: metrik box/mask.
- `eval/grafik/3_per_varian.png` dan `4_tingkat_gambar.png`: grafik tambahan bila
  data yang dibutuhkan tersedia.
- `eval/grafik/5_kerangka_pertanggungjawaban.png`: diagram kerangka literatur dan
  bukti yang perlu dilaporkan.

Untuk mengevaluasi split test, tambahkan `--split test`; jangan memilih hasil val
sebagai klaim test. Contoh:

```powershell
python start_eval.py --split test --hasil eval_test
```
