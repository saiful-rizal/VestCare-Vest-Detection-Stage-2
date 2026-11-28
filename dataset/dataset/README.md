# Kumpulan Dataset VestCare

Folder ini mengumpulkan dataset berdasarkan sumbernya. Isinya **belum digabungkan atau diubah**:

| Folder | Isi |
|---|---|
| `proses_yolo26/` | Repositori pipeline, data sumber, hasil olah, dan dataset YOLO |
| `sumber_utama/` | Lima konfigurasi `data.yaml` per kelas dari `data/datasets/utama/`; folder ini tidak berisi gambar |
| `sumber_penunjang/` | Arsip dataset penunjang yang sebelumnya berada di `data/datasets/penunjang/` |

Dataset aktif untuk training deteksi dan segmentasi berada di:

```text
proses_yolo26/hasil/06_dataset_yolo26_70_15_15/{det,seg}/
```

Konfigurasi kelas dan split ada di `data.yaml` masing-masing. Urutan kelasnya:
`0 pohon`, `1 lubang`, `2 orang`, `3 motor`, `4 mobil`.

Jangan gunakan konfigurasi di `sumber_utama/` sebagai dataset siap latih sebelum
folder gambar yang dirujuk tersedia. Dataset aktif yang sudah memiliki gambar,
label, dan split adalah dataset di `proses_yolo26/hasil/`.
