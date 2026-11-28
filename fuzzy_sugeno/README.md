# 3. Fuzzy Sugeno

| # | Bukti yang diminta | Status | Lokasi yang tersedia / tindak lanjut |
|---:|---|---|---|
| 1 | Literatur dasar pemilihan metode Sugeno | Belum ditemukan | Implementasi metode ada, tetapi rujukan literatur dan alasan pemilihan belum ditemukan. |
| 2 | Grafik fungsi keanggotaan | Sebagian | Fungsi `trap` dan `fuzzifikasi` ada di `fuzzysugeno.py`; grafik belum tersedia. |
| 3 | Tabel 26 aturan fuzzy | Sebagian | Konstanta `ATURAN` di `fuzzysugeno.py` berisi 26 aturan; tabel terformat untuk laporan belum ditemukan. |
| 4 | Contoh perhitungan manual dari input hingga output | Belum ditemukan | Tes otomatis memeriksa perilaku, tetapi contoh hitung manual bertahap belum ditemukan. |
| 5 | Skenario pengujian keputusan fuzzy | Sebagian | Skenario unit test ada di `../integrasi_dan_demonstrasi/vestcare_web/library/suara-natural-ai/uji_fuzzy_sugeno.py`, termasuk aturan, jarak, dan ultrasonik; ringkasan hasil per skenario belum disusun. |
| 6 | Perbandingan keputusan sistem dengan acuan | Belum ditemukan | Belum ditemukan tabel acuan/label pembanding dan hasil ukur kesesuaiannya. |

Kode utama yang dipakai backend ada di `fuzzysugeno.py`. Penghubung impor untuk
backend ada di `../integrasi_dan_demonstrasi/vestcare_web/fuzzy_bridge.py`
dan root `fuzzy_bridge.py`. Pustaka audio
`../integrasi_dan_demonstrasi/vestcare_web/library/fuzzy_sugeno.py` memiliki
implementasi berbeda, jadi jangan menganggap keduanya identik.
