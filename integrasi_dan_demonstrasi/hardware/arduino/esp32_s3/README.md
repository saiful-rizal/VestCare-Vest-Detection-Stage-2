# VestCare ESP32-S3 N16R8 + OV3660

Sketch ini mengambil frame JPEG dari kamera OV3660 bawaan board ESP32-S3 N16R8.
Frame stream dikirim lewat kanal terpisah ke server, sementara frame untuk
inferensi dikirim ke `POST /deteksi` sebagai multipart form. Hasil deteksi
disimpan sebagai riwayat dan ditampilkan pada dashboard melalui polling
`GET /dashboard/data`.

## Persiapan

- Arduino IDE dengan package board **esp32 by Espressif Systems** versi 4.0.0
  atau lebih baru; sketch memakai CA bundle bawaan ESP32 untuk verifikasi HTTPS.
- Pilih board **ESP32S3 Dev Module** dan aktifkan PSRAM **OPI PSRAM**.
- Pasang library **WiFiManager**. `esp_camera` sudah disertakan pada package
  ESP32 Arduino.
- Komputer server memasang `cloudflared` dan menjalankan `python -m vestcare_web.server` dari root proyek.
- Salin `secrets.h.example` menjadi `secrets.h`, lalu isi
  `VEST_API_KEY` dengan key acak minimal 32 karakter yang sama dengan Railway
  Variable `VEST_API_KEY`. Template sengaja tidak berisi key aktif. Jangan
  commit atau membagikan `secrets.h`; API key tidak dimasukkan lewat portal
  Wi-Fi.
- URL default firmware mengarah ke domain Railway aktif. `VEST_SERVER_URL`
  dapat diisi untuk mengganti server; perubahan URL atau key berlaku setelah
  firmware dibangun dan di-flash ulang. Untuk server lokal di LAN, kosongkan
  `VEST_SERVER_URL` dan set `VEST_USE_LAN_DISCOVERY` ke `1` di `secrets.h`.
  Discovery UDP hanya berfungsi jika perangkat dan server berada di LAN yang
  sama, dan responsnya ditandatangani dengan `VEST_API_KEY`.

Pin kamera menggunakan mapping DVP umum untuk board ESP32-S3 N16R8 yang
kompatibel dengan `CAMERA_MODEL_ESP32S3_EYE`: XCLK GPIO15, SCCB GPIO4/5,
data GPIO8-12 dan 16-18, VSYNC GPIO6, HREF GPIO7, serta PCLK GPIO13.
XCLK disetel ke 20 MHz. Pin kamera tidak boleh dipakai
untuk sensor lain. Sketch membaca sensor ultrasonik lokal pada TRIG GPIO21 dan
ECHO GPIO47; pastikan kedua pin tersedia pada varian board yang digunakan.
Gunakan pembagi tegangan pada pin ECHO HC-SR04 agar sinyal 5 V turun ke 3,3 V
sebelum masuk ke ESP32.

GPS UART1 memakai 9600 baud: hubungkan TX modul GPS ke RX ESP32-S3 GPIO41,
RX modul GPS ke TX ESP32-S3 GPIO42, dan satukan GND. Pastikan tegangan catu
sesuai modul GPS dan sinyal TX GPS tidak melebihi 3,3 V pada pin ESP32.
Penerima mulai membaca GPS sejak boot, sebelum koneksi Wi-Fi. Serial Monitor
115200 baud menampilkan jumlah data UART, NMEA/checksum valid, dan satelit:
`RX=0` berarti tidak ada data serial (periksa kabel/power/pin/baud), data
masuk dengan `NMEA_OK=0` menunjukkan baud atau sinyal tidak sesuai, sedangkan
NMEA valid tanpa satelit/fix biasanya perlu antena di area terbuka. Mendapatkan
fix pertama dapat memerlukan waktu beberapa menit.

Pembacaan ultrasonik berjalan pada task terpisah dari inferensi kamera dan
koneksi jaringan. Jarak terbaru yang masih valid ikut dikirim bersama frame
deteksi agar server dapat menggabungkan estimasi kamera dan sensor. Peringatan
sensor juga dikirim langsung melalui UART sebagai `ALERT 0`, `ALERT 1`, atau
`ALERT 2`; karena itu pengendali ESP32 penerima dapat membunyikan buzzer tanpa
menunggu jawaban inferensi. Jarak sampai 1 meter menghasilkan `ALERT 2`, jarak
lebih dari 1 meter sampai 2,5 meter menghasilkan `ALERT 1`, dan jarak lebih
jauh menghasilkan `ALERT 0`. Nilai sensor dianggap kedaluwarsa setelah 1,5
detik tanpa pembacaan sah. Peringatan suara lokal tetap memerlukan pengendali
penerima yang menjalankan pemutar suara. Hubungkan TX GPIO14 ke RX2 GPIO16
pada ESP32 penerima dan satukan ground; penerima harus membaca pesan UART
115200 baud berformat `ALERT <0|1|2>`. Sensor yang dipakai untuk peringatan
langsung harus terhubung ke GPIO21 dan GPIO47 pada ESP32-S3.

Endpoint deteksi dilindungi autentikasi API key. Jika key kosong atau tidak
cocok, server akan menolak gambar dan Serial Monitor menampilkan status HTTP.

Saat Wi-Fi belum dikonfigurasi, perangkat membuat access point
`VestCare-ESP32S3` dengan kata sandi `12345678`. Hubungkan ponsel ke access
point itu, lalu masukkan SSID dan kata sandi Wi-Fi melalui portal. URL server
dan API key tidak dimasukkan ke portal. Jika memakai discovery lokal, pastikan
server dan ESP32 tersambung ke LAN yang sama.

Jika URL Quick Tunnel berubah, ESP32 akan mendapatkan URL terbaru lewat
discovery otomatis bila `VEST_USE_LAN_DISCOVERY` aktif dan server serta ESP32
berada di LAN yang sama. Railway memakai domain service yang tetap, jadi tidak
memerlukan discovery lokal. Dengan URL tetap Railway, firmware mencoba ulang
request berikutnya tanpa discovery. Pada mode discovery, kegagalan API memicu
discovery ulang paling cepat setiap 15 detik. Pemeriksaan jalur jaringan tidak menahan task telemetri.
Jika proses `cloudflared` berhenti, `server.py` mencoba menjalankannya kembali;
Quick Tunnel yang baru dapat menghasilkan URL berbeda.
Port UDP `4211` harus diizinkan pada LAN agar discovery berfungsi.
Komputer server mengizinkan koneksi keluar ke internet; `python -m vestcare_web.server`
menjalankan API lokal dan Cloudflare Quick Tunnel.

Jaringan Wi-Fi ESP32 harus memiliki internet dan mengizinkan koneksi keluar TCP
`443`. Port TCP `VEST_PORT` (default `8080`) adalah tujuan tunnel lokal.
Serial Monitor 115200 baud menampilkan status discovery dan request deteksi.
Jika request gagal, firmware memeriksa HTTPS
`/status`; `HTTP=200` berarti TLS perangkat ke server publik berhasil. Untuk
memeriksa server dan tunnel sebelum menguji perangkat, buka URL dari
`data/runtime/public_url.txt` ditambah `/status`; respons HTTP 200 berarti
server publik aktif.
Firmware memakai satu worker deteksi agar heap internal ESP32 tersisa untuk
HTTPS/TLS. Jika log tetap menunjukkan `connection refused` sementara `/status`
server publik HTTP 200, periksa baris `[NETCHECK]` pada Serial Monitor dan
pastikan jaringan ESP32 mengizinkan koneksi keluar TCP 443.

Dashboard memeriksa snapshot terbaru melalui `GET /api/esp32/frame/latest`
setiap 150 ms dan hanya mengunduh ulang frame saat ETag berubah. ESP32 mengirim
frame JPEG melalui `POST /api/esp32/frame` dengan target interval 150 ms tanpa
menunggu inferensi YOLO selesai;
server menyimpan satu frame terbaru agar antrean tidak menumpuk. Hasil dan
bounding box diperbarui dari deteksi terbaru. Status perangkat tetap online
selama telemetri atau frame baru diterima server. Pastikan firmware ESP32 dan
server menggunakan endpoint publik yang sama jika dashboard dibuka dari
jaringan lain; latensi internet tetap memengaruhi kelancaran gambar.

## Suara peringatan Ardi di website

ESP32-S3 mengirim frame ke `POST /deteksi` dengan `sesi=esp32s3-camera`.
Server menyimpan hasil terbaru beserta rencana segmen suara dari pustaka Ardi;
dashboard React mengambilnya melalui `GET /api/deteksi/latest` lalu memutar
setiap segmen dari `GET /suara/{nama_berkas}`. Untuk itu, jalankan
`python -m vestcare_web.server` dan pastikan pustaka tersedia di
`data/runtime/audio/cache_ardi/manifest.json` beserta klip-klipnya. Lokasi
alternatif dapat diatur dengan `VEST_SUARA_FOLDER`.

Suara Ardi diputar oleh browser pada perangkat yang membuka dashboard. Izinkan
audio saat memulai tampilan kamera dan arahkan output browser ke speaker atau
TWS perangkat tersebut. Halaman stream lokal ESP32 (`http://<alamat-esp32>/`)
hanya memiliki suara browser sederhana; ESP32 tidak mengirim audio ke speaker
sendiri dan tidak perlu mengunduh klip suara.
