# 5. Integrasi dan Demonstrasi

| # | Bukti yang diminta | Status | Lokasi yang tersedia / tindak lanjut |
|---:|---|---|---|
| 1 | Diagram arsitektur sistem keseluruhan | Belum ditemukan | Komponen sistem ada di source code, tetapi diagram arsitektur belum ditemukan. |
| 2 | Flowchart alur data | Belum ditemukan | Belum ditemukan flowchart tersimpan. |
| 3 | Bukti stream kamera dan sensor ultrasonik | Sebagian | Implementasi ada di `vestcare_web/server_rest_api.py` dan firmware `hardware/arduino/esp32_s3/esp32_s3.ino`; rekaman/screenshot uji langsung belum ditemukan. |
| 4 | Kode integrasi YOLO dan Fuzzy Sugeno | Ada | `vestcare_web/server_rest_api.py`, shim `vestcare_web/fuzzy_bridge.py` (mesin utama di `../fuzzy_sugeno/fuzzysugeno.py`), dan contoh `vestcare_web/library/suara-natural-ai/contoh_integrasi.py`. |
| 5 | Prompt Gemini dan contoh respons jika digunakan | Sebagian | Integrasi opsional ada di `vestcare_web/library/suara-natural-ai/llm.py`; arsip prompt dan respons uji yang disetujui belum ditemukan. |
| 6 | Spesifikasi perangkat dan server | Sebagian | Spesifikasi eksperimen perangkat lunak/GPU tercatat di `../evaluasi_performa/perbandingan_yolo11n-yolo26n/README.md`; firmware dan catatan board ada di `hardware/arduino/esp32_s3/`. Ringkasan spesifikasi gabungan belum ditemukan. |
| 7 | Pengujian dashboard, speaker, dan buzzer | Sebagian | Source dashboard ada di `vestcare_web/web/react/`; tes audio ada di `vestcare_web/library/suara-natural-ai/uji_suara.py`; bukti uji hardware terintegrasi belum ditemukan. |
| 8 | Video cadangan demonstrasi | Belum ditemukan | Berkas video demonstrasi tidak ditemukan. |

Jangan menyimpan rahasia dari `hardware/arduino/esp32_s3/secrets.h` ke dalam
paket bukti. Gunakan berkas contoh dan sensor data yang sudah disamarkan.
