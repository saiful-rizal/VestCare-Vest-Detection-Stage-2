# Peta Persiapan Pengujian Sistem Cerdas

Dokumen ini mengikuti lima kelompok checklist pengujian: Dataset, Algoritma
YOLO, Fuzzy Sugeno, Evaluasi Performa, serta Integrasi dan Demonstrasi. Total
terpetakan 37 butir. Folder bukti berada di root repositori dengan nama tanpa
nomor.

Ini adalah **peta bukti**, bukan salinan. Dataset, model, kode, dan laporan tetap
di lokasi sumbernya agar tidak menggandakan data besar atau merusak referensi
program. Setiap kategori mencatat lokasi bukti yang ada dan bahan yang masih
perlu disiapkan.

## Status

- **Ada**: berkas atau hasil yang diminta ditemukan.
- **Sebagian**: kode/data tersedia, tetapi bukti presentasi atau pengukuran belum lengkap.
- **Belum ditemukan**: belum ada berkas yang sesuai di repositori saat pemetaan.

## Kelompok

| Folder | Butir | Peta |
|---|---:|---|
| `dataset/` | 8 | [Bukti dataset](dataset/README.md) |
| `algoritma_yolo/` | 8 | [Bukti algoritma YOLO](algoritma_yolo/README.md) |
| `fuzzy_sugeno/` | 6 | [Bukti Fuzzy Sugeno](fuzzy_sugeno/README.md) |
| `evaluasi_performa/` | 7 | [Bukti evaluasi performa](evaluasi_performa/README.md) |
| `integrasi_dan_demonstrasi/` | 8 | [Bukti integrasi dan demonstrasi](integrasi_dan_demonstrasi/README.md) |

## Catatan hasil

- Dataset aktif memiliki audit split 70:15:15 dan melaporkan nol kelompok foto
  yang bocor antar-split.
- Artefak perbandingan YOLO yang tersedia adalah eksperimen **segmentasi**
  YOLO11n-seg dan YOLO26n-seg dengan satu seed; jangan dianggap sebagai evaluasi
  deteksi atau hasil training terbaru.
- Run training tidak lengkap yang sebelumnya tercatat sudah dihapus; dataset
  sumbernya tetap dipertahankan.
- Diagram, simulasi Excel, pengukuran akurasi peringatan, dan video demonstrasi
  tidak dibuat karena belum ditemukan berkas sumbernya.
