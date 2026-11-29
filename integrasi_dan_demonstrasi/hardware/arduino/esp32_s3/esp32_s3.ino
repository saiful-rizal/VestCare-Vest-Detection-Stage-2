#include "esp_camera.h"
#include "esp_http_server.h"
#include <WiFi.h>
#include <WiFiUdp.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <WiFiManager.h>
#include <esp_random.h>
#include <esp_wifi.h>
#include <freertos/FreeRTOS.h>
#include <psa/crypto.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <lwip/sockets.h>
#include <HardwareSerial.h>
#include "secrets.h"

#ifndef VEST_SERVER_URL
#define VEST_SERVER_URL ""
#endif

#ifndef VEST_USE_LAN_DISCOVERY
#define VEST_USE_LAN_DISCOVERY 0
#endif

const char* const DEFAULT_RAILWAY_URL =
    "https://vestcare-detection-object-production.up.railway.app";

#define PWDN_GPIO_NUM     -1
#define RESET_GPIO_NUM    -1

#define XCLK_GPIO_NUM     15
#define SIOD_GPIO_NUM      4
#define SIOC_GPIO_NUM      5

#define Y9_GPIO_NUM       16
#define Y8_GPIO_NUM       17
#define Y7_GPIO_NUM       18
#define Y6_GPIO_NUM       12
#define Y5_GPIO_NUM       10
#define Y4_GPIO_NUM        8
#define Y3_GPIO_NUM        9
#define Y2_GPIO_NUM       11

#define VSYNC_GPIO_NUM     6
#define HREF_GPIO_NUM      7
#define PCLK_GPIO_NUM     13

#define FLASH_LED_PIN      2
#define RESET_PIN          0

const uint16_t PORT_DISCOVERY_UDP = 4211;
const uint16_t PORT_DISCOVERY_CLIENT = 4212;

#define MODE_STREAM_SAJA  0

#define ENABLE_ULTRASONIC 1
#define ENABLE_GPS        1

#define TRIG_PIN    21
#define ECHO_PIN    47
// Hubungkan TX GPS ke GPIO41 (RX ESP32); GPIO42 adalah TX ESP32 ke RX GPS.
#define GPS_RX_PIN  41
#define GPS_TX_PIN  42
#define GPS_BAUD    9600
// Fix tetap dianggap aktif lebih lama saat satu atau dua kalimat NMEA terlewat.
const unsigned long GPS_FIX_MAX_AGE_MS = 15000UL;

const unsigned long JEDA_TELEMETRI = 250;
const unsigned long JEDA_UPLOAD_FRAME_MS = 75;
const float SUHU_UDARA = 28.0f;
const float JARAK_MIN_M = 0.05f;
const float JARAK_MAX_M = 3.00f;
const float JARAK_ALERT_BAHAYA_M = 1.00f;
const float JARAK_ALERT_WASPADA_M = 2.50f;
const unsigned long UMUR_JARAK_MAKS_MS = 1500;
const unsigned long UMUR_ALERT_KAMERA_MAKS_MS = 3000;
const int SAMPEL_TOTAL = 5;
const int SAMPEL_VALID_MIN = 3;
const float TOLERANSI_SEBARAN_M = 0.03f;

#if ENABLE_GPS
#include <TinyGPSPlus.h>
TinyGPSPlus gps;
HardwareSerial GPSSerial(1);
SemaphoreHandle_t gpsMutex = NULL;
bool gpsFixValid();
static char gpsNmeaLine[128];
static size_t gpsNmeaLineLength = 0;
static int gpsGgaFixQuality = 0;
static int gpsGgaSatellites = -1;

void prosesKalimatGGA(const char *line) {
    if (strstr(line, "GGA") == NULL) {
        return;
    }

    char copy[128];
    strncpy(copy, line, sizeof(copy) - 1);
    copy[sizeof(copy) - 1] = '\0';

    char *field[15] = {0};
    int count = 0;
    char *cursor = copy;
    while (cursor != NULL && count < 15) {
        field[count++] = cursor;
        cursor = strchr(cursor, ',');
        if (cursor != NULL) {
            *cursor = '\0';
            cursor++;
        }
    }

    if (count > 7) {
        gpsGgaFixQuality = atoi(field[6]);
        gpsGgaSatellites = atoi(field[7]);
    }
}
#endif

const char* DEVICE_ID = "esp32s3-camera";
const char* PATH_API = "/deteksi";
const char* PATH_FRAME = "/api/esp32/frame";
const char* PATH_TELEMETRI = "/api/telemetri";
const char* PATH_REGISTRASI_STREAM = "/api/esp32/stream";

const char* MODE_REALTIME_DETEKSI = "true";

#define N_WORKER_DETEKSI 1

#define ENABLE_ALERT_UART 1
#define ALERT_TX_PIN 14
#define ALERT_BAUD 115200

#define KUALITAS_JPEG             16
#define WIFI_HT40                  0
const unsigned long JEDA_ULANG_KIRIM = 500;
const unsigned long TLS_HANDSHAKE_TIMEOUT_SECONDS = 15;
const unsigned long HTTP_CONNECT_TIMEOUT_MS = 15000;
const unsigned long JEDA_DISCOVERY_GAGAL_MS = 15000;
const time_t WAKTU_TLS_MINIMUM = 1780000000;

const size_t FRAME_MAKS = 60 * 1024;

#define MAKS_PELANGGAN 8
uint8_t* frameTerbaru = NULL;
size_t ukuranTerbaru = 0;
uint32_t idTerbaru = 0;
SemaphoreHandle_t frameMutex = NULL;
SemaphoreHandle_t pelangganFrame[MAKS_PELANGGAN] = {NULL};
volatile int klienLokal = 0;

String hasilDeteksi = "";
String hasilJson = "";
volatile uint32_t jumlahFrameStream = 0;
volatile uint32_t jumlahFrameKamera = 0;
volatile uint32_t jumlahFrameUpload = 0;
volatile uint32_t jumlahDeteksi = 0;
volatile uint32_t latensiDeteksiMs = 0;
unsigned long waktuHasil = 0;
uint32_t seqHasil = 0;
uint32_t idDeteksiDiambil = 0;
uint32_t idHasilTerapan = 0;
portMUX_TYPE jarakSensorMux = portMUX_INITIALIZER_UNLOCKED;
float jarakSensorM = -1.0f;
uint32_t waktuJarakSensor = 0;
portMUX_TYPE alertStateMux = portMUX_INITIALIZER_UNLOCKED;
uint8_t levelAlertSensor = 0;
uint8_t levelAlertKamera = 0;
uint32_t waktuAlertSensor = 0;
uint32_t waktuAlertKamera = 0;
SemaphoreHandle_t alertSendMutex = NULL;
#if ENABLE_ALERT_UART
HardwareSerial AlertSerial(2);
#endif

String serverUrl = VEST_SERVER_URL[0] != '\0'
    ? VEST_SERVER_URL
    : (VEST_USE_LAN_DISCOVERY ? "" : DEFAULT_RAILWAY_URL);
String apiKey = VEST_API_KEY;
const bool URL_SERVER_TETAP =
    VEST_SERVER_URL[0] != '\0' || !VEST_USE_LAN_DISCOVERY;
volatile bool discoverySegeraDiminta = false;
portMUX_TYPE discoveryRequestMux = portMUX_INITIALIZER_UNLOCKED;

SemaphoreHandle_t dataMutex = NULL;
SemaphoreHandle_t urlMutex = NULL;

httpd_handle_t webServer = NULL;
httpd_handle_t streamServer = NULL;

static const char INDEX_HTML[] PROGMEM = R"rawliteral(
<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ESP32-S3 VestCare Detector</title>
<style>
body {
    font-family: Arial;
    text-align: center;
    margin: 20px;
    background: #f5f5f5;
}
h2 { color: #222; }
.wrap {
    position: relative;
    width: 640px;
    max-width: 100%;
    aspect-ratio: 4 / 3;
    margin: 0 auto;
    outline: 2px solid #333;
    background: #111;
}
#stream, #overlay {
    position: absolute;
    left: 0;
    top: 0;
    width: 100%;
    height: 100%;
    display: block;
}
#overlay { pointer-events: none; }
.control {
    margin: 20px auto;
    width: 320px;
}
.gps-box {
    margin: 16px auto;
    width: 320px;
    max-width: 90%;
    padding: 12px;
    box-sizing: border-box;
    border-radius: 8px;
    background: #fff;
    box-shadow: 0 2px 8px rgba(0,0,0,.08);
    text-align: left;
    font-size: 13px;
}
.gps-box a { color: #8f1006; font-weight: bold; }
.result-box {
    margin: 20px auto;
    width: 80%;
    max-width: 600px;
}
#detectionResult {
    width: 100%;
    padding: 10px;
    box-sizing: border-box;
    resize: vertical;
}
button {
    padding: 8px 15px;
    margin: 5px;
    cursor: pointer;
}
</style>
</head>
<body>
<h2>ESP32-S3 VestCare Detector</h2>
<div class="wrap">
    <img id="stream">
    <canvas id="overlay" width="640" height="480"></canvas>
</div>
<div id="info" style="font-size:13px;color:#555;margin-top:8px"></div>
<div class="gps-box">
    <strong>Status GPS:</strong> <span id="gpsStatus">Memuat...</span><br>
    <strong>Satelit:</strong> <span id="gpsSat">-</span>
    &nbsp; <strong>HDOP:</strong> <span id="gpsHdop">-</span><br>
    <strong>Koordinat:</strong> <span id="gpsCoord">Belum tersedia</span><br>
    <a id="gpsMap" href="#" target="_blank" rel="noopener" style="display:none">Buka lokasi di Google Maps</a>
</div>
<div class="control">
    <label><input type="checkbox" onchange="toggleSuara(this)"> Suara browser lokal</label>
    <div style="font-size:12px;color:#666;margin-top:6px">
        Klip suara Ardi diputar dari dashboard VestCare, bukan dari halaman lokal ESP32.
    </div>
</div>
<div class="control">
    <label>LED Flash</label>
    <input type="range" min="0" max="255" value="0" oninput="setFlash(this.value)">
</div>
<div class="result-box">
    <p>Hasil Deteksi</p>
    <textarea id="detectionResult" readonly rows="6"></textarea>
    <br>
    <button onclick="copyResult()">Salin Hasil</button>
    <button onclick="clearResult()">Bersihkan</button>
</div>
<script>
document.getElementById("stream").src =
    "http://" + window.location.hostname + ":81/stream";

function setFlash(val) { fetch("/led?val=" + val); }

function copyResult() {
    const box = document.getElementById("detectionResult");
    if (box.value) navigator.clipboard.writeText(box.value);
}

function clearResult() {
    document.getElementById("detectionResult").value = "";
    fetch("/result?clear=1");
}

async function pollResult() {
    try {
        const r = await fetch("/result", { cache: "no-store" });
        const data = await r.text();
        if (data.length > 0) document.getElementById("detectionResult").value = data;
    } catch (e) {}
    setTimeout(pollResult, 500);
}
pollResult();

async function pollGps() {
    try {
        const r = await fetch("/gps", { cache: "no-store" });
        const g = await r.json();
        document.getElementById("gpsStatus").textContent =
            g.fix ? "GPS FIX" : (g.terbaca ? "Mencari satelit/fix" : "Tidak ada data GPS");
        document.getElementById("gpsSat").textContent =
            g.sat == null ? "-" : g.sat;
        document.getElementById("gpsHdop").textContent =
            g.hdop == null ? "-" : Number(g.hdop).toFixed(1);
        if (g.fix && g.lat != null && g.lng != null) {
            document.getElementById("gpsCoord").textContent =
                Number(g.lat).toFixed(6) + ", " + Number(g.lng).toFixed(6);
            const link = document.getElementById("gpsMap");
            link.href = "https://www.google.com/maps?q=" + g.lat + "," + g.lng;
            link.style.display = "inline";
        } else {
            document.getElementById("gpsCoord").textContent = "Belum tersedia";
            document.getElementById("gpsMap").style.display = "none";
        }
    } catch (e) {}
    setTimeout(pollGps, 500);
}
pollGps();

const BOX_FORMAT = "xyxy";
const SRC_W = 320;
const SRC_H = 240;
const UMUR_MAKS_MS = 1500;
const KONSTANTA_WAKTU = 50;
const cv = document.getElementById("overlay");
const ctx = cv.getContext("2d");

function num(v) {
    v = Number(v);
    return isFinite(v) ? v : null;
}

function kotakDari(o) {
    let b = o.bbox ?? o.box ?? o.xyxy ?? o.bounding_box ?? o.boundingBox ?? o.kotak ?? null;
    if (b === null && ("x1" in o)) b = o;
    if (b === null && ("x" in o) && ("w" in o || "width" in o)) b = o;
    if (b === null) return null;
    let k = null;
    if (Array.isArray(b) && b.length >= 4) {
        const v = b.slice(0, 4).map(num);
        k = BOX_FORMAT === "xywh" ? [v[0], v[1], v[0] + v[2], v[1] + v[3]] : v;
    } else if (typeof b === "object") {
        if ("x1" in b) {
            k = [num(b.x1), num(b.y1), num(b.x2), num(b.y2)];
        } else {
            const x = num(b.x ?? b.left), y = num(b.y ?? b.top);
            const w = num(b.w ?? b.width), h = num(b.h ?? b.height);
            if (x !== null && y !== null && w !== null && h !== null) k = [x, y, x + w, y + h];
        }
    }
    return k && k.every(n => n !== null) ? k : null;
}

function kumpulkan(node, hasil) {
    if (Array.isArray(node)) {
        node.forEach(n => kumpulkan(n, hasil));
        return;
    }
    if (!node || typeof node !== "object") return;
    const k = kotakDari(node);
    if (k) {
        hasil.push({
            k: k,
            label: String(node.object ?? node.label ?? node.class ?? node.name ?? node.nama ?? ""),
            conf: node.confidence ?? node.conf ?? node.score ?? null,
            level: String(node.level ?? node.urgency ?? "").toUpperCase()
        });
        return;
    }
    Object.values(node).forEach(v => {
        if (v && typeof v === "object") kumpulkan(v, hasil);
    });
}

function warna(level) {
    if (level === "BAHAYA" || level === "TINGGI") return "#e53935";
    if (level === "WASPADA" || level === "SEDANG") return "#fb8c00";
    return "#43a047";
}

function keCanvas(k, srcW, srcH) {
    let [x1, y1, x2, y2] = k;
    const normal = Math.max(x1, y1, x2, y2) <= 1.5;
    const sx = normal ? cv.width : cv.width / srcW;
    const sy = normal ? cv.height : cv.height / srcH;
    return [x1 * sx, y1 * sy, x2 * sx, y2 * sy];
}

let boxes = [];
let waktuData = 0;
let seqTerakhir = -1;
let suaraAktif = false;
let suaraTerakhir = 0;

function pusat(k) { return [(k[0] + k[2]) / 2, (k[1] + k[3]) / 2]; }

function perbarui(daftar, srcW, srcH) {
    const baru = daftar.map(d => ({
        t: keCanvas(d.k, srcW, srcH), label: d.label, conf: d.conf, level: d.level
    }));
    const dipakai = new Set();
    baru.forEach(n => {
        const [nx, ny] = pusat(n.t);
        let terbaik = -1, jarak = cv.width * 0.4;
        boxes.forEach((o, i) => {
            if (dipakai.has(i) || o.label !== n.label) return;
            const [ox, oy] = pusat(o.t);
            const j = Math.hypot(nx - ox, ny - oy);
            if (j < jarak) { jarak = j; terbaik = i; }
        });
        if (terbaik >= 0) {
            dipakai.add(terbaik);
            n.c = boxes[terbaik].c;
        } else {
            n.c = n.t.slice();
        }
    });
    boxes = baru;
}

function suarakan(daftar) {
    if (!suaraAktif || !("speechSynthesis" in window)) return;
    const bahaya = daftar.find(d => d.level === "BAHAYA" || d.level === "TINGGI");
    if (!bahaya) return;
    const now = performance.now();
    if (now - suaraTerakhir < 4000) return;
    suaraTerakhir = now;
    const u = new SpeechSynthesisUtterance("Awas, " + (bahaya.label || "bahaya"));
    u.lang = "id-ID";
    speechSynthesis.speak(u);
}

let tAnim = performance.now();
function animasi(now) {
    const dt = now - tAnim;
    tAnim = now;
    ctx.clearRect(0, 0, cv.width, cv.height);

    if (now - waktuData > UMUR_MAKS_MS) {
        boxes = [];
    }
    const a = 1 - Math.exp(-dt / KONSTANTA_WAKTU);
    ctx.lineWidth = 3;
    ctx.font = "bold 14px Arial";
    ctx.textBaseline = "top";

    boxes.forEach(d => {
        for (let i = 0; i < 4; i++) d.c[i] += (d.t[i] - d.c[i]) * a;
        const [x1, y1, x2, y2] = d.c;
        const c = warna(d.level);
        ctx.strokeStyle = c;
        ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
        let teks = d.label;
        if (d.conf !== null) {
            const persen = d.conf <= 1 ? d.conf * 100 : d.conf;
            teks += (teks ? " " : "") + Math.round(persen) + "%";
        }
        if (teks) {
            const lebar = ctx.measureText(teks).width + 8;
            const ty = y1 >= 20 ? y1 - 20 : y1;
            ctx.fillStyle = c;
            ctx.fillRect(x1, ty, lebar, 20);
            ctx.fillStyle = "#fff";
            ctx.fillText(teks, x1 + 4, ty + 3);
        }
    });
    requestAnimationFrame(animasi);
}
requestAnimationFrame(animasi);

async function pollBoxes() {
    const info = document.getElementById("info");
    try {
        const r = await fetch("/boxes", { cache: "no-store" });
        const res = await r.json();
        if (res.data === null || res.umur > UMUR_MAKS_MS) {
            boxes = [];
            info.textContent = "Menunggu hasil deteksi";
        } else {
            if (res.seq !== seqTerakhir) {
                seqTerakhir = res.seq;
                waktuData = performance.now() - res.umur;
                const d = res.data;
                const sw = num(d && (d.image_width ?? d.img_w ?? d.frame_width)) || SRC_W;
                const sh = num(d && (d.image_height ?? d.img_h ?? d.frame_height)) || SRC_H;
                const daftar = [];
                kumpulkan(d, daftar);
                perbarui(daftar, sw, sh);
                suarakan(daftar);
            }
            info.textContent = "Kotak terdeteksi: " + boxes.length +
                " | usia hasil: " + res.umur + " ms";
        }
    } catch (e) {}
    setTimeout(pollBoxes, 60);
}
pollBoxes();

function toggleSuara(el) {
    suaraAktif = el.checked;
    if (suaraAktif && "speechSynthesis" in window) {
        speechSynthesis.speak(new SpeechSynthesisUtterance("Suara peringatan aktif"));
    }
}
</script>
</body>
</html>
)rawliteral";

String urlBersih() {
    String url;
    if (urlMutex) {
        xSemaphoreTake(urlMutex, portMAX_DELAY);
        url = serverUrl;
        xSemaphoreGive(urlMutex);
    } else {
        url = serverUrl;
    }
    url.trim();

    while (url.endsWith("/")) {
        url.remove(url.length() - 1);
    }

    return url;
}

bool urlValid(const String &url) {
    const bool https = url.startsWith("https://");
    const bool http = url.startsWith("http://");

    if ((!https && !http) || url.length() <= (https ? 8 : 7)) {
        return false;
    }

    const size_t hostStart = https ? 8 : 7;

    return url.indexOf('/', hostStart) < 0
        && url.indexOf('?', hostStart) < 0
        && url.indexOf('#', hostStart) < 0
        && url.indexOf(' ', hostStart) < 0;
}

bool urlServerValid() {
    return urlValid(urlBersih());
}

bool ambilPermintaanDiscovery(bool bolehAmbil) {
    bool diminta;
    portENTER_CRITICAL(&discoveryRequestMux);
    diminta = discoverySegeraDiminta;
    if (diminta && bolehAmbil) {
        discoverySegeraDiminta = false;
    }
    portEXIT_CRITICAL(&discoveryRequestMux);
    return diminta && bolehAmbil;
}

bool validasiTandaTanganUrl(const String &nonce, const String &url,
                            const String &signatureHex) {
    if (apiKey.length() < 32 || signatureHex.length() != 64) {
        return false;
    }

    uint8_t signature[32];
    for (size_t i = 0; i < sizeof(signature); i++) {
        const char high = signatureHex[i * 2];
        const char low = signatureHex[i * 2 + 1];
        const int highValue = high >= '0' && high <= '9'
                                  ? high - '0'
                                  : (high >= 'a' && high <= 'f' ? high - 'a' + 10 : -1);
        const int lowValue = low >= '0' && low <= '9'
                                 ? low - '0'
                                 : (low >= 'a' && low <= 'f' ? low - 'a' + 10 : -1);
        if (highValue < 0 || lowValue < 0) {
            return false;
        }
        signature[i] = (uint8_t)((highValue << 4) | lowValue);
    }

    if (psa_crypto_init() != PSA_SUCCESS) {
        Serial.println("[SERVER] Inisialisasi PSA untuk verifikasi URL gagal.");
        return false;
    }

    psa_key_attributes_t attributes = PSA_KEY_ATTRIBUTES_INIT;
    psa_set_key_usage_flags(&attributes, PSA_KEY_USAGE_VERIFY_MESSAGE);
    psa_set_key_algorithm(&attributes, PSA_ALG_HMAC(PSA_ALG_SHA_256));
    psa_set_key_type(&attributes, PSA_KEY_TYPE_HMAC);
    psa_set_key_bits(&attributes, apiKey.length() * 8);

    psa_key_id_t keyId = 0;
    const psa_status_t importStatus = psa_import_key(
        &attributes,
        (const uint8_t *)apiKey.c_str(),
        apiKey.length(),
        &keyId
    );
    psa_reset_key_attributes(&attributes);
    if (importStatus != PSA_SUCCESS) {
        Serial.printf("[SERVER] Impor kunci discovery gagal (PSA=%ld).\n", (long)importStatus);
        return false;
    }

    const String message = nonce + "\n" + url;
    const psa_status_t verifyStatus = psa_mac_verify(
        keyId,
        PSA_ALG_HMAC(PSA_ALG_SHA_256),
        (const uint8_t *)message.c_str(),
        message.length(),
        signature,
        sizeof(signature)
    );
    psa_destroy_key(keyId);
    return verifyStatus == PSA_SUCCESS;
}

bool temukanUrlServer() {
    if (WiFi.status() != WL_CONNECTED) {
        return false;
    }

    WiFiUDP udp;
    if (!udp.begin(PORT_DISCOVERY_CLIENT)) {
        Serial.println("[SERVER] Gagal membuka UDP untuk discovery.");
        return false;
    }

    uint8_t randomBytes[16];
    esp_fill_random(randomBytes, sizeof(randomBytes));
    char nonceBuffer[33];
    for (size_t i = 0; i < sizeof(randomBytes); i++) {
        snprintf(nonceBuffer + i * 2, 3, "%02x", randomBytes[i]);
    }
    nonceBuffer[32] = '\0';
    const String nonce = nonceBuffer;
    const String request = String("VESTCARE_DISCOVER_V1 ") + nonce;

    if (!udp.beginPacket(IPAddress(255, 255, 255, 255), PORT_DISCOVERY_UDP)) {
        udp.stop();
        Serial.println("[SERVER] Gagal menyiapkan broadcast discovery UDP.");
        return false;
    }
    udp.write((const uint8_t *)request.c_str(), request.length());
    if (!udp.endPacket()) {
        udp.stop();
        Serial.println("[SERVER] Gagal mengirim broadcast discovery UDP.");
        return false;
    }

    const unsigned long deadline = millis() + 1800;
    while ((long)(deadline - millis()) > 0) {
        const int packetSize = udp.parsePacket();
        if (packetSize > 0) {
            char packet[384] = {};
            const int readSize = udp.read((uint8_t *)packet, sizeof(packet) - 1);
            if (readSize > 0) {
                packet[readSize] = '\0';
                String response(packet);
                response.trim();

                const int line1 = response.indexOf('\n');
                const int line2 = line1 < 0 ? -1 : response.indexOf('\n', line1 + 1);
                const int line3 = line2 < 0 ? -1 : response.indexOf('\n', line2 + 1);
                if (line1 > 0 && line2 > line1 && line3 > line2) {
                    const String magic = response.substring(0, line1);
                    const String responseNonce = response.substring(line1 + 1, line2);
                    const String url = response.substring(line2 + 1, line3);
                    const String signature = response.substring(line3 + 1);
                    if (magic == "VESTCARE_URL_V1" &&
                        responseNonce == nonce &&
                        urlValid(url) &&
                        url.startsWith("https://") &&
                        validasiTandaTanganUrl(nonce, url, signature)) {
                        String previousUrl = urlBersih();
                        if (previousUrl != url) {
                            xSemaphoreTake(urlMutex, portMAX_DELAY);
                            serverUrl = url;
                            xSemaphoreGive(urlMutex);
                            Serial.println("[SERVER] Endpoint API ditemukan melalui discovery.");
                        }
                        udp.stop();
                        return true;
                    }
                }
            }
        }
        vTaskDelay(pdMS_TO_TICKS(20));
    }

    udp.stop();
    if (!urlServerValid()) {
        Serial.println("[SERVER] Endpoint API belum ditemukan; coba lagi nanti.");
    }
    return false;
}

void siapkanKlienTls(WiFiClientSecure &client) {
    client.useBuiltinCACertBundle();
    client.setHandshakeTimeout(TLS_HANDSHAKE_TIMEOUT_SECONDS);
}

void cekJalurPublik() {
    static unsigned long pemeriksaanTerakhir = 0;
    static bool pernahMemeriksa = false;
    static volatile bool sedangMemeriksa = false;
    if (sedangMemeriksa) {
        return;
    }
    if (pernahMemeriksa && millis() - pemeriksaanTerakhir < 30000) {
        return;
    }
    sedangMemeriksa = true;
    pernahMemeriksa = true;
    pemeriksaanTerakhir = millis();

    String url = urlBersih();
    const int pemisahSkema = url.indexOf("://");
    if (pemisahSkema < 0) {
        sedangMemeriksa = false;
        return;
    }
    const String host = url.substring(pemisahSkema + 3);

    IPAddress alamat;
    if (WiFi.hostByName(host.c_str(), alamat) != 1) {
        Serial.printf("[NETCHECK] DNS gagal untuk %s\n", host.c_str());
        sedangMemeriksa = false;
        return;
    }

    WiFiClient probe;
    const unsigned long mulai = millis();
    const bool tcpTersambung = probe.connect(alamat, 443, 1200);
    Serial.printf(
        "[NETCHECK] DNS=%s TCP443=%s durasi=%lu ms\n",
        alamat.toString().c_str(),
        tcpTersambung ? "terbuka" : "gagal",
        millis() - mulai
    );
    probe.stop();

    if (!tcpTersambung) {
        sedangMemeriksa = false;
        return;
    }

    WiFiClientSecure tlsClient;
    siapkanKlienTls(tlsClient);

    HTTPClient http;
    http.setConnectTimeout(HTTP_CONNECT_TIMEOUT_MS);
    http.setTimeout(5000);
    if (!http.begin(tlsClient, url + "/status")) {
        Serial.println("[NETCHECK] Gagal memulai pemeriksaan HTTPS.");
        sedangMemeriksa = false;
        return;
    }

    const int status = http.GET();
    if (status > 0) {
        Serial.printf("[NETCHECK] HTTPS /status HTTP=%d\n", status);
    } else {
        Serial.printf(
            "[NETCHECK] HTTPS /status gagal: %s\n",
            http.errorToString(status).c_str()
        );
        char pesan[128] = {};
        const int kode = tlsClient.lastError(pesan, sizeof(pesan));
        Serial.printf("[NETCHECK] TLS error=%d: %s\n", kode, pesan);
    }
    http.end();
    sedangMemeriksa = false;
}

void configModeCallback(WiFiManager *wm) {
    Serial.println("\nMasuk mode konfigurasi!");
    Serial.print("Hubungkan HP ke WiFi: ");
    Serial.println(wm->getConfigPortalSSID());
    Serial.print("Buka alamat: ");
    Serial.println(WiFi.softAPIP());
}

SemaphoreHandle_t daftarFrame() {
    SemaphoreHandle_t s = xSemaphoreCreateBinary();
    if (!s) return NULL;
    bool ok = false;
    xSemaphoreTake(frameMutex, portMAX_DELAY);
    for (int i = 0; i < MAKS_PELANGGAN; i++) {
        if (pelangganFrame[i] == NULL) {
            pelangganFrame[i] = s;
            ok = true;
            break;
        }
    }
    xSemaphoreGive(frameMutex);
    if (!ok) {
        vSemaphoreDelete(s);
        return NULL;
    }
    return s;
}

void batalDaftarFrame(SemaphoreHandle_t s) {
    if (!s) return;
    xSemaphoreTake(frameMutex, portMAX_DELAY);
    for (int i = 0; i < MAKS_PELANGGAN; i++) {
        if (pelangganFrame[i] == s) pelangganFrame[i] = NULL;
    }
    xSemaphoreGive(frameMutex);
    vSemaphoreDelete(s);
}

void captureTask(void *pvParameters) {
    while (true) {
        camera_fb_t *fb = esp_camera_fb_get();
        if (!fb) {
            vTaskDelay(pdMS_TO_TICKS(5));
            continue;
        }

        if (fb->format == PIXFORMAT_JPEG && fb->len > 0 && fb->len <= FRAME_MAKS) {
            xSemaphoreTake(frameMutex, portMAX_DELAY);
            memcpy(frameTerbaru, fb->buf, fb->len);
            ukuranTerbaru = fb->len;
            idTerbaru++;
            for (int i = 0; i < MAKS_PELANGGAN; i++) {
                if (pelangganFrame[i]) xSemaphoreGive(pelangganFrame[i]);
            }
            xSemaphoreGive(frameMutex);
            jumlahFrameKamera++;
        }
        esp_camera_fb_return(fb);
    }
}

bool ambilFrameBaru(uint8_t *tujuan, size_t &panjang, uint32_t &idTerakhir,
                    uint32_t timeoutMs, SemaphoreHandle_t sem,
                    uint32_t *idOut = NULL) {
    const unsigned long mulai = millis();
    while (true) {
        xSemaphoreTake(frameMutex, portMAX_DELAY);
        if (idTerbaru != idTerakhir && ukuranTerbaru > 0) {
            memcpy(tujuan, frameTerbaru, ukuranTerbaru);
            panjang = ukuranTerbaru;
            idTerakhir = idTerbaru;
            if (idOut) *idOut = idTerbaru;
            xSemaphoreGive(frameMutex);
            return true;
        }
        xSemaphoreGive(frameMutex);

        const unsigned long lewat = millis() - mulai;
        if (lewat >= timeoutMs) {
            return false;
        }
        if (sem) {
            xSemaphoreTake(sem, pdMS_TO_TICKS(timeoutMs - lewat));
        } else {
            vTaskDelay(pdMS_TO_TICKS(4));
        }
    }
}

static esp_err_t index_handler(httpd_req_t *req) {
    httpd_resp_set_type(req, "text/html");
    return httpd_resp_send(req, INDEX_HTML, HTTPD_RESP_USE_STRLEN);
}

static esp_err_t led_handler(httpd_req_t *req) {
    char query[32];
    char valStr[8];

    if (httpd_req_get_url_query_str(req, query, sizeof(query)) == ESP_OK) {
        if (httpd_query_key_value(query, "val", valStr, sizeof(valStr)) == ESP_OK) {
            int brightness = constrain(atoi(valStr), 0, 255);
            ledcWrite(FLASH_LED_PIN, brightness);
        }
    }

    return httpd_resp_send(req, "OK", 2);
}

static esp_err_t result_handler(httpd_req_t *req) {
    char query[32];

    if (httpd_req_get_url_query_str(req, query, sizeof(query)) == ESP_OK) {
        if (strstr(query, "clear=1") != NULL) {
            xSemaphoreTake(dataMutex, portMAX_DELAY);
            hasilDeteksi = "";
            hasilJson = "";
            xSemaphoreGive(dataMutex);
            return httpd_resp_send(req, "", 0);
        }
    }

    String currentData;

    xSemaphoreTake(dataMutex, portMAX_DELAY);
    currentData = hasilDeteksi;
    xSemaphoreGive(dataMutex);

    httpd_resp_set_type(req, "text/plain");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    return httpd_resp_send(req, currentData.c_str(), currentData.length());
}

static esp_err_t boxes_handler(httpd_req_t *req) {
    String json;
    unsigned long waktu;
    uint32_t seq;

    xSemaphoreTake(dataMutex, portMAX_DELAY);
    json = hasilJson;
    waktu = waktuHasil;
    seq = seqHasil;
    xSemaphoreGive(dataMutex);

    String out = "{\"seq\":";
    out += seq;
    out += ",\"umur\":";
    out += json.length() ? (unsigned long)(millis() - waktu) : 999999UL;
    out += ",\"data\":";
    out += json.length() ? json : String("null");
    out += "}";

    httpd_resp_set_type(req, "application/json");
    httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    return httpd_resp_send(req, out.c_str(), out.length());
}

#if ENABLE_GPS
static esp_err_t gps_handler(httpd_req_t *req) {
    xSemaphoreTake(gpsMutex, portMAX_DELAY);

    const bool fix = gpsFixValid();
    const bool terbaca = gps.passedChecksum() > 0;
    const int sat = gps.satellites.isValid()
        ? (int)gps.satellites.value()
        : (gpsGgaSatellites >= 0 ? gpsGgaSatellites : 0);
    const float hdop = gps.hdop.isValid() ? gps.hdop.hdop() : 0.0f;
    const float lat = fix ? gps.location.lat() : 0.0f;
    const float lng = fix ? gps.location.lng() : 0.0f;
    const int ggaFix = gpsGgaFixQuality;

    xSemaphoreGive(gpsMutex);

    String out = "{\"terbaca\":";
    out += terbaca ? "true" : "false";
    out += ",\"fix\":";
    out += fix ? "true" : "false";
    out += ",\"sat\":";
    out += sat;
    out += ",\"hdop\":";
    out += String(hdop, 1);
    out += ",\"gga_fix\":";
    out += ggaFix;
    if (fix) {
        out += ",\"lat\":";
        out += String(lat, 6);
        out += ",\"lng\":";
        out += String(lng, 6);
    } else {
        out += ",\"lat\":null,\"lng\":null";
    }
    out += "}";

    httpd_resp_set_type(req, "application/json");
    httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    return httpd_resp_send(req, out.c_str(), out.length());
}
#endif

static esp_err_t stream_handler(httpd_req_t *req) {
    esp_err_t res = ESP_OK;
    const size_t HEADROOM = 100;

    uint8_t *buf = (uint8_t *)heap_caps_malloc(HEADROOM + FRAME_MAKS + 2,
                                               MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!buf) {
        return ESP_FAIL;
    }

    int one = 1;
    setsockopt(httpd_req_to_sockfd(req), IPPROTO_TCP, TCP_NODELAY, &one, sizeof(one));

    httpd_resp_set_type(req, "multipart/x-mixed-replace;boundary=frame");
    httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");

    SemaphoreHandle_t sem = daftarFrame();
    klienLokal++;

    uint32_t idTerakhir = 0;
    while (true) {
        size_t panjang = 0;
        if (!ambilFrameBaru(buf + HEADROOM, panjang, idTerakhir, 1000, sem)) {
            continue;
        }

        char hdr[HEADROOM];
        const size_t hlen = snprintf(
            hdr, sizeof(hdr),
            "--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %u\r\n\r\n",
            (unsigned int)panjang
        );
        uint8_t *awal = buf + HEADROOM - hlen;
        memcpy(awal, hdr, hlen);
        buf[HEADROOM + panjang] = '\r';
        buf[HEADROOM + panjang + 1] = '\n';

        res = httpd_resp_send_chunk(req, (const char *)awal, hlen + panjang + 2);
        if (res != ESP_OK) {
            break;
        }
        jumlahFrameStream++;
    }

    klienLokal--;
    batalDaftarFrame(sem);
    heap_caps_free(buf);
    return res;
}

void startCameraServer() {
    httpd_config_t config = HTTPD_DEFAULT_CONFIG();
    config.server_port = 80;
    config.max_open_sockets = 5;
    config.lru_purge_enable = true;

    httpd_uri_t index_uri = { .uri = "/", .method = HTTP_GET, .handler = index_handler, .user_ctx = NULL };
    httpd_uri_t led_uri = { .uri = "/led", .method = HTTP_GET, .handler = led_handler, .user_ctx = NULL };
    httpd_uri_t result_uri = { .uri = "/result", .method = HTTP_GET, .handler = result_handler, .user_ctx = NULL };
    httpd_uri_t boxes_uri = { .uri = "/boxes", .method = HTTP_GET, .handler = boxes_handler, .user_ctx = NULL };
#if ENABLE_GPS
    httpd_uri_t gps_uri = { .uri = "/gps", .method = HTTP_GET, .handler = gps_handler, .user_ctx = NULL };
#endif

    if (httpd_start(&webServer, &config) == ESP_OK) {
        httpd_register_uri_handler(webServer, &index_uri);
        httpd_register_uri_handler(webServer, &led_uri);
        httpd_register_uri_handler(webServer, &result_uri);
        httpd_register_uri_handler(webServer, &boxes_uri);
#if ENABLE_GPS
        httpd_register_uri_handler(webServer, &gps_uri);
#endif
    }

    httpd_config_t stream_config = HTTPD_DEFAULT_CONFIG();
    stream_config.server_port = 81;
    stream_config.ctrl_port += 1;
    stream_config.core_id = 1;
    stream_config.stack_size = 6144;
    stream_config.lru_purge_enable = true;
    stream_config.send_wait_timeout = 5;

    httpd_uri_t stream_uri = { .uri = "/stream", .method = HTTP_GET, .handler = stream_handler, .user_ctx = NULL };

    if (httpd_start(&streamServer, &stream_config) == ESP_OK) {
        httpd_register_uri_handler(streamServer, &stream_uri);
    }
}

struct Koneksi {
    WiFiClientSecure tls;
    WiFiClient plain;
    HTTPClient http;
    SemaphoreHandle_t mutex = NULL;
    String basis;
    bool tlsSiap = false;
};

Koneksi koneksiApi;
Koneksi koneksiFrame;
SemaphoreHandle_t koneksiApiMutex = NULL;
SemaphoreHandle_t koneksiFrameMutex = NULL;

void cetakErrorTls(WiFiClientSecure *client) {
    if (client == NULL) {
        return;
    }
    char pesan[128] = {};
    const int kode = client->lastError(pesan, sizeof(pesan));
    Serial.printf("[TLS] Detail error=%d: %s\n", kode, pesan);
}

int postReuse(Koneksi &k, const String &basis, const char *path,
              const char *contentType, const uint8_t *body, size_t ukuran,
              String *respons, uint32_t timeoutMs, const char *tag) {
    const bool https = basis.startsWith("https://");

    if (https && time(nullptr) < WAKTU_TLS_MINIMUM) {
        Serial.printf("[%s] Menunggu sinkronisasi waktu NTP.\n", tag);
        return -2;
    }
    xSemaphoreTake(k.mutex, portMAX_DELAY);
    if (basis != k.basis) {
        k.tls.stop();
        k.plain.stop();
        k.basis = basis;
    }
    if (https && !k.tlsSiap) {
        siapkanKlienTls(k.tls);
        k.tlsSiap = true;
    }

    const String endpoint = basis + path;
    k.http.setReuse(true);
    k.http.setConnectTimeout(HTTP_CONNECT_TIMEOUT_MS);
    k.http.setTimeout(timeoutMs);

    const bool mulai = https ? k.http.begin(k.tls, endpoint)
                             : k.http.begin(k.plain, endpoint);
    if (!mulai) {
        Serial.printf("[%s] Gagal memulai koneksi HTTP.\n", tag);
        xSemaphoreGive(k.mutex);
        return -1;
    }

    k.http.addHeader("Content-Type", contentType);
    k.http.addHeader("ngrok-skip-browser-warning", "1");
    if (apiKey.length() > 0) {
        k.http.addHeader("X-API-Key", apiKey);
    }

    const int status = k.http.POST((uint8_t *)body, ukuran);

    if (status > 0) {
        String isi = k.http.getString();
        if (respons) {
            *respons = isi;
        }
        if (status < 200 || status >= 300) {
            Serial.printf("[%s] Ditolak (HTTP %d): %s\n", tag, status, isi.c_str());
        }
    } else {
        Serial.printf(
            "[%s] Koneksi ke endpoint API gagal: %s (WiFi=%d, IP=%s)\n",
            tag,
            k.http.errorToString(status).c_str(),
            WiFi.status(),
            WiFi.localIP().toString().c_str()
        );
        if (https) {
            cetakErrorTls(&k.tls);
        }
        k.tls.stop();
        k.plain.stop();
    }

    k.http.end();
    xSemaphoreGive(k.mutex);
    if (status < 0 && !URL_SERVER_TETAP) {
        portENTER_CRITICAL(&discoveryRequestMux);
        discoverySegeraDiminta = true;
        portEXIT_CRITICAL(&discoveryRequestMux);
    }
    return status;
}

void kirimAlertGabungan() {
#if ENABLE_ALERT_UART
    if (alertSendMutex == NULL) {
        return;
    }
    xSemaphoreTake(alertSendMutex, portMAX_DELAY);
    uint8_t levelSensor = 0;
    uint8_t levelKamera = 0;
    const uint32_t now = millis();
    portENTER_CRITICAL(&alertStateMux);
    if (waktuAlertSensor != 0 &&
        now - waktuAlertSensor <= UMUR_JARAK_MAKS_MS) {
        levelSensor = levelAlertSensor;
    }
    if (waktuAlertKamera != 0 &&
        now - waktuAlertKamera <= UMUR_ALERT_KAMERA_MAKS_MS) {
        levelKamera = levelAlertKamera;
    }
    portEXIT_CRITICAL(&alertStateMux);
    const uint8_t level = levelSensor >= levelKamera
        ? levelSensor
        : levelKamera;
    static uint8_t levelTerakhir = 255;
    static unsigned long waktuTerakhir = 0;
    if (level != levelTerakhir || now - waktuTerakhir >= 1000) {
        levelTerakhir = level;
        waktuTerakhir = now;
        AlertSerial.printf("ALERT %u\n", (unsigned int)level);
    }
    xSemaphoreGive(alertSendMutex);
#endif
}

void perbaruiAlertKamera(uint8_t level) {
    portENTER_CRITICAL(&alertStateMux);
    levelAlertKamera = level;
    waktuAlertKamera = millis();
    portEXIT_CRITICAL(&alertStateMux);
    kirimAlertGabungan();
}

uint8_t levelAlertDariJarak(float jarak) {
    if (jarak <= JARAK_ALERT_BAHAYA_M) {
        return 2;
    }
    if (jarak <= JARAK_ALERT_WASPADA_M) {
        return 1;
    }
    return 0;
}

bool ambilJarakSensorTerbaru(float &jarak) {
    bool valid = false;
    const uint32_t now = millis();
    portENTER_CRITICAL(&jarakSensorMux);
    if (waktuJarakSensor != 0 &&
        now - waktuJarakSensor <= UMUR_JARAK_MAKS_MS) {
        jarak = jarakSensorM;
        valid = jarak > 0;
    }
    portEXIT_CRITICAL(&jarakSensorMux);
    return valid;
}

void perbaruiJarakSensor(float jarak) {
    if (jarak > 0) {
        portENTER_CRITICAL(&jarakSensorMux);
        jarakSensorM = jarak;
        waktuJarakSensor = millis();
        portEXIT_CRITICAL(&jarakSensorMux);

        portENTER_CRITICAL(&alertStateMux);
        levelAlertSensor = levelAlertDariJarak(jarak);
        waktuAlertSensor = millis();
        portEXIT_CRITICAL(&alertStateMux);
    }
    kirimAlertGabungan();
}

void deteksiTask(void *pvParameters) {
    const int nomor = (int)(intptr_t)pvParameters;

    const String head = F("--VestCareESP32S3Boundary\r\n"
                          "Content-Disposition: form-data; name=\"gambar\"; filename=\"frame.jpg\"\r\n"
                          "Content-Type: image/jpeg\r\n\r\n");
    String tail = F("\r\n--VestCareESP32S3Boundary\r\n"
                    "Content-Disposition: form-data; name=\"mode_realtime\"\r\n\r\n");
    tail += MODE_REALTIME_DETEKSI;
    tail += F("\r\n--VestCareESP32S3Boundary\r\n"
              "Content-Disposition: form-data; name=\"sesi\"\r\n\r\n");
    tail += DEVICE_ID;
    tail += "\r\n";
    const String jarakHead = F("--VestCareESP32S3Boundary\r\n"
                               "Content-Disposition: form-data; name=\"jarak_m\"\r\n\r\n");
    const String batasAkhir = F("--VestCareESP32S3Boundary--\r\n");

    const size_t kapasitas = head.length() + FRAME_MAKS + tail.length() +
        jarakHead.length() + batasAkhir.length() + 16;
    uint8_t *body = (uint8_t *)heap_caps_malloc(kapasitas, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!body) {
        Serial.printf("[DETEKSI%d] Gagal mengalokasikan buffer.\n", nomor);
        vTaskDelete(NULL);
        return;
    }
    memcpy(body, head.c_str(), head.length());

    SemaphoreHandle_t sem = daftarFrame();

    vTaskDelay(pdMS_TO_TICKS(nomor * 120));

    while (true) {
        if (WiFi.status() != WL_CONNECTED || !urlServerValid()) {
            vTaskDelay(pdMS_TO_TICKS(100));
            continue;
        }

        size_t panjang = 0;
        uint32_t idKirim = 0;
        if (!ambilFrameBaru(body + head.length(), panjang, idDeteksiDiambil, 1000, sem, &idKirim)) {
            continue;
        }
        String formFields = tail;
        float jarak;
        if (ambilJarakSensorTerbaru(jarak)) {
            formFields += jarakHead;
            formFields += String(jarak, 3);
            formFields += "\r\n";
        }
        formFields += batasAkhir;
        if (head.length() + panjang + formFields.length() > kapasitas) {
            Serial.printf("[DETEKSI%d] Ukuran formulir melebihi buffer.\n", nomor);
            vTaskDelay(pdMS_TO_TICKS(100));
            continue;
        }
        memcpy(
            body + head.length() + panjang,
            formFields.c_str(),
            formFields.length()
        );
        const size_t total = head.length() + panjang + formFields.length();

        const unsigned long mulai = millis();
        String respons;
        const int status = postReuse(
            koneksiApi, urlBersih(), PATH_API,
            "multipart/form-data; boundary=VestCareESP32S3Boundary",
            body, total, &respons, 15000, "DETEKSI"
        );

        if (status >= 200 && status < 300) {
            latensiDeteksiMs = millis() - mulai;
            jumlahDeteksi++;
            respons.trim();

            xSemaphoreTake(dataMutex, portMAX_DELAY);
            const bool terbaru = idKirim > idHasilTerapan;
            if (terbaru) {
                idHasilTerapan = idKirim;

                String ringkas = "[SERVER] Deteksi diterima (HTTP ";
                ringkas += status;
                ringkas += ", ";
                ringkas += (unsigned long)latensiDeteksiMs;
                ringkas += " ms)";
                if (respons.length() > 0) {
                    ringkas += ": ";
                    ringkas += respons;
                }
                hasilDeteksi = ringkas;

                if (respons.length() > 0 && respons.length() <= 8192 &&
                    (respons[0] == '{' || respons[0] == '[')) {
                    hasilJson = respons;
                    waktuHasil = millis();
                    seqHasil++;
                } else {
                    hasilJson = "";
                }
            }
            xSemaphoreGive(dataMutex);

            if (terbaru) {
                uint8_t level = 0;
                const int posAlert = respons.indexOf("\"alert\":");
                if (posAlert >= 0 && posAlert + 8 < (int)respons.length()) {
                    const char c = respons[posAlert + 8];
                    level = (c >= '0' && c <= '2') ? (uint8_t)(c - '0') : 0;
                }
                perbaruiAlertKamera(level);
            }
        } else {
            const uint32_t jedaGagal = (status == 401 || status == 503)
                ? 5000
                : JEDA_ULANG_KIRIM;
            vTaskDelay(pdMS_TO_TICKS(jedaGagal));
        }
    }
}

void frameUploadTask(void *pvParameters) {
    uint8_t *frame = (uint8_t *)heap_caps_malloc(
        FRAME_MAKS,
        MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT
    );
    if (!frame) {
        Serial.println("[FRAME] Gagal mengalokasikan buffer upload.");
        vTaskDelete(NULL);
        return;
    }

    SemaphoreHandle_t sem = daftarFrame();
    uint32_t idTerakhir = 0;
    unsigned long terakhirKirim = 0;

    while (true) {
        if (WiFi.status() != WL_CONNECTED || !urlServerValid()) {
            vTaskDelay(pdMS_TO_TICKS(250));
            continue;
        }

        size_t panjang = 0;
        if (!ambilFrameBaru(frame, panjang, idTerakhir, 1000, sem)) {
            continue;
        }
        if (terakhirKirim &&
            millis() - terakhirKirim < JEDA_UPLOAD_FRAME_MS) {
            continue;
        }
        terakhirKirim = millis();

        const int status = postReuse(
            koneksiFrame,
            urlBersih(),
            PATH_FRAME,
            "image/jpeg",
            frame,
            panjang,
            NULL,
            5000,
            "FRAME"
        );
        if (status >= 200 && status < 300) {
            jumlahFrameUpload++;
        } else if (status == 401 || status == 503) {
            vTaskDelay(pdMS_TO_TICKS(5000));
        } else if (status < 0) {
            vTaskDelay(pdMS_TO_TICKS(JEDA_ULANG_KIRIM));
        }
    }
}

#if ENABLE_ULTRASONIC
float bacaJarakMeter() {
    const float kecepatan = 331.3f + 0.606f * SUHU_UDARA;
    float s[SAMPEL_TOTAL];
    int n = 0;

    for (int i = 0; i < SAMPEL_TOTAL; i++) {
        digitalWrite(TRIG_PIN, LOW);
        delayMicroseconds(4);
        digitalWrite(TRIG_PIN, HIGH);
        delayMicroseconds(10);
        digitalWrite(TRIG_PIN, LOW);

        const unsigned long durasi = pulseIn(ECHO_PIN, HIGH, 24000UL);
        if (durasi > 0) {
            const float jarak = (durasi * 0.000001f * kecepatan) / 2.0f;
            if (jarak >= JARAK_MIN_M && jarak <= JARAK_MAX_M) {
                s[n++] = jarak;
            }
        }
        vTaskDelay(pdMS_TO_TICKS(30));
    }

    if (n < SAMPEL_VALID_MIN) {
        return -1.0f;
    }

    for (int i = 1; i < n; i++) {
        float x = s[i];
        int j = i - 1;
        while (j >= 0 && s[j] > x) {
            s[j + 1] = s[j];
            j--;
        }
        s[j + 1] = x;
    }

    const float median = s[n / 2];
    float total = 0;
    int cocok = 0;
    for (int i = 0; i < n; i++) {
        if (fabsf(s[i] - median) <= TOLERANSI_SEBARAN_M) {
            total += s[i];
            cocok++;
        }
    }

    if (cocok < SAMPEL_VALID_MIN) {
        return -1.0f;
    }

    return total / cocok;
}

void ultrasonikTask(void *pvParameters) {
    while (true) {
        perbaruiJarakSensor(bacaJarakMeter());
        vTaskDelay(pdMS_TO_TICKS(100));
    }
}
#endif

#if ENABLE_GPS
void printGPS();

void gpsTask(void *pvParameters) {
    unsigned long laporanTerakhir = 0;
    while (true) {
        while (GPSSerial.available() > 0) {
            char c = GPSSerial.read();
            xSemaphoreTake(gpsMutex, portMAX_DELAY);
            gps.encode(c);

            if (c == '\n') {
                if (gpsNmeaLineLength > 0) {
                    gpsNmeaLine[gpsNmeaLineLength] = '\0';
                    prosesKalimatGGA(gpsNmeaLine);
                }
                gpsNmeaLineLength = 0;
            } else if (c != '\r' && gpsNmeaLineLength < sizeof(gpsNmeaLine) - 1) {
                gpsNmeaLine[gpsNmeaLineLength++] = c;
            }

            xSemaphoreGive(gpsMutex);
        }

        if (millis() - laporanTerakhir >= 1000) {
            laporanTerakhir = millis();
            xSemaphoreTake(gpsMutex, portMAX_DELAY);
            printGPS();
            xSemaphoreGive(gpsMutex);
        }

        vTaskDelay(pdMS_TO_TICKS(2));
    }
}

bool gpsFixValid() {
    return gps.location.isValid() &&
        gps.location.age() <= GPS_FIX_MAX_AGE_MS;
}

void printGPS() {
    const unsigned long chars = gps.charsProcessed();
    const unsigned long validNmea = gps.passedChecksum();
    const int sat = gps.satellites.isValid()
        ? (int)gps.satellites.value()
        : gpsGgaSatellites;
    Serial.printf(
        "[GPS] RX=%lu NMEA_OK=%lu checksum_error=%lu GGA_fix=%d sat=",
        chars, validNmea, gps.failedChecksum()
        , gpsGgaFixQuality
    );
    if (sat >= 0) Serial.print(sat);
    else Serial.print("-");

    if (gpsFixValid()) {
        Serial.print(" FIX lat=");
        Serial.print(gps.location.lat(), 6);
        Serial.print(" lng=");
        Serial.print(gps.location.lng(), 6);
        Serial.print(" hdop=");
        Serial.println(gps.hdop.isValid() ? gps.hdop.hdop() : 0.0, 1);
        Serial.print("[GPS] Maps: https://www.google.com/maps?q=");
        Serial.print(gps.location.lat(), 6);
        Serial.print(",");
        Serial.println(gps.location.lng(), 6);
    } else if (chars == 0) {
        Serial.println(" | tidak ada data UART. Cek TX GPS -> GPIO41, GND, power, dan baud 9600.");
    } else if (validNmea == 0) {
        Serial.println(" | data masuk tetapi NMEA tidak valid. Cek baud, sambungan, dan level tegangan.");
    } else if (!gps.satellites.isValid() && gpsGgaSatellites < 0) {
        Serial.println(" | NMEA valid tetapi kalimat GGA satelit belum diterima. Cek output NMEA modul.");
    } else if (sat == 0) {
        Serial.println(" | GGA diterima, sat=0. Pindahkan antena ke area terbuka.");
    } else {
        Serial.println(" | satelit terdeteksi, menunggu posisi fix. Letakkan antena di area terbuka.");
    }
}
#endif

void telemetriTask(void *pvParameters) {
    unsigned long terakhir = 0;
    unsigned long registrasiTerakhir = 0;

    while (true) {
        vTaskDelay(pdMS_TO_TICKS(20));

        if (millis() - terakhir < JEDA_TELEMETRI) {
            continue;
        }
        if (WiFi.status() != WL_CONNECTED || !urlServerValid()) {
            continue;
        }
        terakhir = millis();

        float jarak = -1.0f;
#if ENABLE_ULTRASONIC
        ambilJarakSensorTerbaru(jarak);
#endif
        const bool jarakValid = jarak > 0;
#if ENABLE_ULTRASONIC
        if (jarakValid) {
            Serial.printf("[JARAK] %.2f m\n", jarak);
        } else {
            Serial.println("[JARAK] -");
        }
#endif

        String p = "{\"jarak\":";
        p += jarakValid ? String(jarak, 3) : String("null");
        p += ",\"valid_jarak\":";
        p += jarakValid ? "true" : "false";

#if ENABLE_GPS
        xSemaphoreTake(gpsMutex, portMAX_DELAY);

        const bool fix = gpsFixValid();
        const bool terbaca = gps.passedChecksum() > 0;

        p += ",\"terbaca\":";
        p += terbaca ? "true" : "false";
        p += ",\"fix\":";
        p += fix ? "true" : "false";
        p += ",\"sat\":";
        p += String(
            gps.satellites.isValid()
                ? (int)gps.satellites.value()
                : (gpsGgaSatellites >= 0 ? gpsGgaSatellites : 0)
        );
        if (fix) {
            p += ",\"lat\":" + String(gps.location.lat(), 6);
            p += ",\"lng\":" + String(gps.location.lng(), 6);
            p += ",\"alt\":" + String(gps.altitude.isValid() ? gps.altitude.meters() : 0.0, 1);
            p += ",\"spd\":" + String(gps.speed.isValid() ? gps.speed.kmph() : 0.0, 1);
            p += ",\"hdop\":" + String(gps.hdop.isValid() ? gps.hdop.hdop() : 0.0, 1);
        }

        xSemaphoreGive(gpsMutex);
#else
        p += ",\"terbaca\":false,\"fix\":false,\"sat\":0";
#endif
        p += "}";

        postReuse(
            koneksiApi, urlBersih(), PATH_TELEMETRI, "application/json",
            (const uint8_t *)p.c_str(), p.length(), NULL, 8000, "TELEMETRI"
        );

        if (!registrasiTerakhir || millis() - registrasiTerakhir >= 60000) {
            registrasiTerakhir = millis();
            const String payload = String("{\"ip\":\"") + WiFi.localIP().toString() + "\"}";
            postReuse(
                koneksiApi, urlBersih(), PATH_REGISTRASI_STREAM, "application/json",
                (const uint8_t *)payload.c_str(), payload.length(), NULL, 5000,
                "STREAM-REG"
            );
        }
    }
}

void setup() {
    Serial.begin(115200);
    delay(1000);

    Serial.println();
    Serial.println("ESP32-S3 VestCare OBJECT DETECTOR (kamera + telemetri)");

#if ENABLE_GPS
    gpsMutex = xSemaphoreCreateMutex();
    if (gpsMutex == NULL) {
        Serial.println("[GPS] Gagal membuat mutex GPS.");
        return;
    }
    GPSSerial.setRxBufferSize(4096);
    GPSSerial.begin(GPS_BAUD, SERIAL_8N1, GPS_RX_PIN, GPS_TX_PIN);
    const BaseType_t tugasGps =
        xTaskCreatePinnedToCore(gpsTask, "GPS", 4096, NULL, 2, NULL, 0);
    if (tugasGps != pdPASS) {
        Serial.println("[GPS] Gagal membuat task pembaca GPS.");
    } else {
        Serial.printf(
            "[GPS] UART%d aktif %lu baud (RX GPIO%d, TX GPIO%d).\n",
            1, (unsigned long)GPS_BAUD, GPS_RX_PIN, GPS_TX_PIN
        );
    }
#endif

    alertSendMutex = xSemaphoreCreateMutex();
    if (alertSendMutex == NULL) {
        Serial.println("Gagal membuat mutex peringatan");
    }
#if ENABLE_ULTRASONIC
    pinMode(TRIG_PIN, OUTPUT);
    pinMode(ECHO_PIN, INPUT);
    digitalWrite(TRIG_PIN, LOW);
#endif
#if ENABLE_ALERT_UART
    AlertSerial.begin(ALERT_BAUD, SERIAL_8N1, -1, ALERT_TX_PIN);
#endif
#if ENABLE_ULTRASONIC
    const BaseType_t tugasUltrasonik =
        xTaskCreatePinnedToCore(ultrasonikTask, "Ultrasonik", 4096, NULL, 1, NULL, 0);
    if (tugasUltrasonik != pdPASS) {
        Serial.println("Gagal membuat task sensor ultrasonik");
    }
#endif

    dataMutex = xSemaphoreCreateMutex();
    urlMutex = xSemaphoreCreateMutex();
    frameMutex = xSemaphoreCreateMutex();
    koneksiApiMutex = xSemaphoreCreateMutex();
    koneksiFrameMutex = xSemaphoreCreateMutex();
    koneksiApi.mutex = koneksiApiMutex;
    koneksiFrame.mutex = koneksiFrameMutex;

    if (dataMutex == NULL || urlMutex == NULL || frameMutex == NULL ||
        koneksiApiMutex == NULL || koneksiFrameMutex == NULL) {
        Serial.println("Gagal membuat mutex firmware");
        return;
    }

    Serial.printf("PSRAM: %s\n", psramFound() ? "Detected" : "Not detected");

    if (!psramFound()) {
        Serial.println("PSRAM is required for this configuration");
        return;
    }

    frameTerbaru = (uint8_t *)heap_caps_malloc(FRAME_MAKS, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!frameTerbaru) {
        Serial.println("Gagal mengalokasikan buffer frame bersama");
        return;
    }

    pinMode(RESET_PIN, INPUT_PULLUP);

    ledcAttach(FLASH_LED_PIN, 5000, 8);
    ledcWrite(FLASH_LED_PIN, 0);

    WiFi.mode(WIFI_STA);

    WiFiManager wm;

    if (digitalRead(RESET_PIN) == LOW) {
        Serial.println("Menghapus pengaturan WiFi...");
        wm.resetSettings();
        delay(1000);
    }

    wm.setAPCallback(configModeCallback);
    wm.setConfigPortalTimeout(180);
    wm.setConnectTimeout(8);
    wm.setConnectRetries(1);

    const bool connected = wm.autoConnect("VestCare-ESP32S3", "12345678");

    if (!connected) {
        Serial.println("Gagal terhubung, restart...");
        delay(3000);
        ESP.restart();
    }

    WiFi.setSleep(false);
    WiFi.setAutoReconnect(true);
    WiFi.setTxPower(WIFI_POWER_19_5dBm);
#if WIFI_HT40
    esp_wifi_set_bandwidth(WIFI_IF_STA, WIFI_BW_HT40);
#endif

    Serial.println("\nWiFi terhubung!");
    Serial.print("SSID : ");
    Serial.println(WiFi.SSID());
    Serial.print("IP   : ");
    Serial.println(WiFi.localIP());

    configTime(7 * 60 * 60, 0, "pool.ntp.org", "time.nist.gov");
    if (!urlServerValid()) {
        temukanUrlServer();
    }
    Serial.printf(
        "[TLS] CA bundle bawaan ESP32, batas handshake=%lu detik\n",
        TLS_HANDSHAKE_TIMEOUT_SECONDS
    );
    if (urlServerValid()) {
        Serial.printf(
            "[SERVER] API VestCare aktif (%s).\n",
            URL_SERVER_TETAP ? "endpoint tetap" : "discovery LAN"
        );
    } else {
        Serial.println(
            "[SERVER] Endpoint API belum ditemukan; discovery otomatis akan mencoba lagi."
        );
    }

    camera_config_t config = {};

    config.ledc_channel = LEDC_CHANNEL_0;
    config.ledc_timer = LEDC_TIMER_0;

    config.pin_d0 = Y2_GPIO_NUM;
    config.pin_d1 = Y3_GPIO_NUM;
    config.pin_d2 = Y4_GPIO_NUM;
    config.pin_d3 = Y5_GPIO_NUM;
    config.pin_d4 = Y6_GPIO_NUM;
    config.pin_d5 = Y7_GPIO_NUM;
    config.pin_d6 = Y8_GPIO_NUM;
    config.pin_d7 = Y9_GPIO_NUM;

    config.pin_xclk = XCLK_GPIO_NUM;
    config.pin_pclk = PCLK_GPIO_NUM;
    config.pin_vsync = VSYNC_GPIO_NUM;
    config.pin_href = HREF_GPIO_NUM;

    config.pin_sccb_sda = SIOD_GPIO_NUM;
    config.pin_sccb_scl = SIOC_GPIO_NUM;

    config.pin_pwdn = PWDN_GPIO_NUM;
    config.pin_reset = RESET_GPIO_NUM;

    config.xclk_freq_hz = 20000000;
    config.pixel_format = PIXFORMAT_JPEG;
    config.frame_size = FRAMESIZE_QVGA;
    config.jpeg_quality = KUALITAS_JPEG;
    config.fb_count = 3;
    config.fb_location = CAMERA_FB_IN_PSRAM;
    config.grab_mode = CAMERA_GRAB_LATEST;

    Serial.println("Initializing camera...");

    esp_err_t err = esp_camera_init(&config);

    if (err != ESP_OK) {
        Serial.printf("Camera initialization failed: 0x%x\n", err);
        return;
    }

    Serial.println("Camera initialized successfully");

    sensor_t *s = esp_camera_sensor_get();

    if (s != NULL) {
        if (s->id.PID == OV3660_PID) {
            s->set_vflip(s, 1);
        }

        s->set_contrast(s, 1);
        s->set_ae_level(s, -1);
    }

    xTaskCreatePinnedToCore(captureTask, "Capture", 4096, NULL, 3, NULL, 1);

    startCameraServer();

    Serial.println("Camera server started");
    Serial.print("Open browser: http://");
    Serial.println(WiFi.localIP());

#if !MODE_STREAM_SAJA
    for (int i = 0; i < N_WORKER_DETEKSI; i++) {
        xTaskCreatePinnedToCore(deteksiTask, "Deteksi", 20480, (void *)(intptr_t)i, 2, NULL, 0);
    }
    xTaskCreatePinnedToCore(telemetriTask, "Telemetri", 20480, NULL, 1, NULL, 1);
    xTaskCreatePinnedToCore(frameUploadTask, "FrameUpload", 8192, NULL, 1, NULL, 0);
#endif
}

void loop() {
    static uint32_t streamLalu = 0;
    static uint32_t kameraLalu = 0;
    static unsigned long waktuLalu = millis();
    static unsigned long upayaReconnectTerakhir = 0;
    static unsigned long discoveryTerakhir = 0;

    delay(3000);

    const wl_status_t statusWiFi = WiFi.status();
    if (statusWiFi != WL_CONNECTED &&
        millis() - upayaReconnectTerakhir >= 10000) {
        upayaReconnectTerakhir = millis();
        Serial.printf(
            "[WIFI] Terputus (status=%d); mencoba sambung ulang.\n",
            statusWiFi
        );
        WiFi.reconnect();
    }

    const unsigned long sekarang = millis();
    const bool intervalDiscoverySiap =
        !discoveryTerakhir ||
        sekarang - discoveryTerakhir >= JEDA_DISCOVERY_GAGAL_MS;
    const bool discoveryDariGagal =
        !URL_SERVER_TETAP &&
        ambilPermintaanDiscovery(
            statusWiFi == WL_CONNECTED && intervalDiscoverySiap
        );
    const bool discoveryTerjadwal =
        !discoveryTerakhir || sekarang - discoveryTerakhir >= 60000;

    if (!URL_SERVER_TETAP &&
        statusWiFi == WL_CONNECTED &&
        (discoveryDariGagal || discoveryTerjadwal)) {
        discoveryTerakhir = millis();
        temukanUrlServer();
        if (discoveryDariGagal) {
            cekJalurPublik();
        }
    }

    const uint32_t stream = jumlahFrameStream;
    const uint32_t kamera = jumlahFrameKamera;
    const unsigned long waktu = millis();
    const float dt = (float)(waktu - waktuLalu);
    const float fpsStream = (stream - streamLalu) * 1000.0f / dt;
    const float fpsKamera = (kamera - kameraLalu) * 1000.0f / dt;
    streamLalu = stream;
    kameraLalu = kamera;
    waktuLalu = waktu;

    Serial.printf(
        "[STAT] kamera=%.1f fps | stream=%.1f fps | upload=%u | deteksi=%u (%u ms) | klien=%d | RSSI=%d dBm | heap=%u | psram=%u\n",
        fpsKamera,
        fpsStream,
        (unsigned int)jumlahFrameUpload,
        (unsigned int)jumlahDeteksi,
        (unsigned int)latensiDeteksiMs,
        (int)klienLokal,
        WiFi.RSSI(),
        (unsigned int)ESP.getFreeHeap(),
        (unsigned int)ESP.getFreePsram()
    );

    if (ESP.getFreeHeap() < 40000) {
        Serial.println("[WARN] Heap internal rendah; koneksi HTTPS/TLS dapat gagal.");
    }
}