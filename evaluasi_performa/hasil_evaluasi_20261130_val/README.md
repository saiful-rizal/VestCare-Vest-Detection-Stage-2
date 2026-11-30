# Evaluasi YOLO26n-seg — validation

## Protokol

- Tanggal run: 30 November 2026.
- Split: `val` (**157 gambar**); ini bukan hasil test independen.
- Model: checkpoint `best.pt` dari eksperimen `yolo26n_seed0` pada perbandingan YOLO11n/YOLO26n.
- Kelas: pohon, lubang, orang, motor, mobil.
- Resolusi evaluasi: 512 × 512; batch: 1.
- Confidence `0.25` digunakan untuk metrik custom tingkat-gambar. Metrik objek mengikuti protokol validasi Ultralytics; jangan samakan dengan metrik tingkat-gambar.
- Waktu: rata-rata 87.47 ms/gambar (sekitar 11.4 FPS), diukur pada mesin yang menjalankan evaluasi; spesifikasi perangkat tidak tercatat.

## Metrik keseluruhan

| Jenis prediksi | Precision | Recall | F1 | mAP50 | mAP50–95 |
|---|---:|---:|---:|---:|---:|
| Bounding box | 61.45% | 61.54% | 61.49% | 57.81% | 32.18% |
| Mask segmentasi | 49.80% | 58.26% | 53.70% | 48.42% | 25.58% |

Metrik tingkat-gambar (kehadiran kelas, confidence ≥ 0.25): exact-match **140/157
(89.17%)**, precision mikro **92.90%**, recall mikro **91.72%**, F1 mikro **92.31%**.
Ini metrik custom dan bukan mAP atau akurasi deteksi objek.

## Per kelas

Rincian box/mask tersedia di `per_kelas.csv`; rincian hitungan tingkat-gambar ada di
`tingkat_gambar_per_kelas.csv`. Kelas `orang` memiliki mAP50–95 mask 5.96% dan box
10.79%; kelas ini perlu perhatian khusus. Hasil ini hanya berlaku untuk split val
dan checkpoint tersebut.

## Berkas

- `ringkasan_val.json`: ringkasan numerik tanpa path lokal.
- `per_kelas.csv`, `per_varian.csv`, `tingkat_gambar_per_kelas.csv`: tabel agregat.
- `kecepatan.json`: pengukuran waktu untuk 100 gambar, batch 1.
- `grafik/1_ringkasan_total.png` hingga `grafik/4_tingkat_gambar.png`: grafik metrik.
- `grafik/5_kerangka_pertanggungjawaban.png`: kerangka metodologis dan sitasi.

Contoh gambar prediksi, nama file sumber, dan log mentah tidak disertakan dalam paket
publik ini. Validasi pada split test dan pengukuran pada perangkat target masih perlu
dilaporkan sebelum mengklaim generalisasi atau kesiapan deployment.

## Referensi

1. Sapkota, R., Cheppally, R. H., Sharda, A., & Karkee, M. (2026). *YOLO26: Key
   Architectural Enhancements and Performance Benchmarking for Real-Time Object
   Detection*. arXiv:2509.25164v5.
   https://doi.org/10.48550/arXiv.2509.25164
2. Chakrabarty, S. (2026). *YOLO26: An Analysis of NMS-Free End to End Framework for
   Real-Time Object Detection*. arXiv:2601.12882v2. Artikel ini merupakan tinjauan
   sekunder atas dokumentasi dan benchmark publik, bukan evaluasi independen VestCare.
   https://doi.org/10.48550/arXiv.2601.12882

Benchmark pada artikel adalah konteks literatur dan bukan hasil eksperimen VestCare.
