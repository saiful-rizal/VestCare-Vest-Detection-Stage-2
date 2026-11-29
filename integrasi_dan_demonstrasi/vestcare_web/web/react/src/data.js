// Warna & helper yang dipakai banyak komponen
export const COLOR = { Tinggi: "#c8281c", Sedang: "#d98a0b", Rendah: "#1f8a5b" };
export const ICON = {
  Lubang: "ni-support-16",
  Mobil: "ni-delivery-fast",
  Motor: "ni-bus-front-12",
  Orang: "ni-satisfied",
  Pohon: "ni-world-2",
};
export const fmt = (n) => Number(n).toFixed(1).replace(".", ",");

export const profile = {
  nama: "Nama Siswa",
  sekolah: "SLBN Branjangan, Jember",
  perangkat: "Vest-Care (ESP32-S3)",
};

/* DATA CONTOH. Ganti dengan data dari Supabase di hook useVestData (src/useVestData.js). */
export const DEFAULT_MAP_CONFIG = {
  apiKey: "",
  center: { lat: -8.1689, lng: 113.702 },
  zoom: 17,
};

export const initialState = {
  device: { online: false, battery: null, name: null, studentName: null, school: null },
  position: null,
  phonePosition: null,
  phonePositionError: null,
  detections: [],
  detectionsUpdatedAt: 0,
  history: [],
  telemetry: null,
  telemetryOnline: false,
  trail: [],
  mapConfig: DEFAULT_MAP_CONFIG,
  detectionHistoryLoading: true,
  detectionHistoryError: null,
};

export function normalizeDetections(payload, { includeUncertain = false } = {}) {
  const items = Array.isArray(payload)
    ? payload
    : payload?.deteksi || payload?.detections || payload?.predictions || payload?.data;

  if (!Array.isArray(items)) {
    throw new Error("Respons server tidak berisi daftar deteksi yang valid.");
  }

  const time = payload?.waktu || new Date().toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" });

  return items.filter((item) => includeUncertain || !item.ragu).map((item) => {
    const confidence = Number(item.confidence ?? item.score ?? item.conf ?? 0);
    const className = item.object || item.class || item.label || item.kelas;
    const rawLevel = String(item.level ?? item.urgency ?? "").toUpperCase();
    const level = ({
      TINGGI: "BAHAYA",
      SEDANG: "WASPADA",
      RENDAH: "INFO",
    })[rawLevel] || rawLevel;
    const rawUrgency = item.urgency;
    const urgencyLabels = { BAHAYA: "Tinggi", WASPADA: "Sedang", INFO: "Rendah", AMAN: "Rendah" };
    const createdAt = item.created_at ? new Date(item.created_at) : null;
    const detectionTime = createdAt && !Number.isNaN(createdAt.getTime())
      ? createdAt.toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" })
      : time;

    return {
      ...item,
      object: className ? className[0].toUpperCase() + className.slice(1) : "Tidak dikenal",
      confidence: Number.isFinite(confidence) && confidence <= 1 ? confidence * 100 : confidence,
      distance: Number(item.distance ?? item.distance_m ?? item.jarak_m ?? 0) || 0,
      level,
      urgency: urgencyLabels[level] || (["Tinggi", "Sedang", "Rendah"].includes(rawUrgency) ? rawUrgency : "Sedang"),
      time: item.time || detectionTime,
    };
  });
}

// Nada visual per tingkat urgensi / level (dipakai kelas .vc-tone-* di index.css)
export const URGENCY_TONE = { Tinggi: "danger", Sedang: "warn", Rendah: "safe" };
export const LEVEL_TONE = { BAHAYA: "danger", WASPADA: "warn", INFO: "safe", AMAN: "safe" };
export const toneOf = (item) => LEVEL_TONE[item?.level] || URGENCY_TONE[item?.urgency] || "warn";

// Label tingkat risiko yang seragam di seluruh dashboard: Bahaya, Waspada, Info
export const levelLabel = (item) => {
  const text = String(item?.level || item?.urgency || "");
  const map = { TINGGI: "Bahaya", SEDANG: "Waspada", RENDAH: "Info", AMAN: "Info" };
  return map[text.toUpperCase()] || (text ? text[0].toUpperCase() + text.slice(1).toLowerCase() : "-");
};
