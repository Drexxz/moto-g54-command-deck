const CIRCUMFERENCE = 2 * Math.PI * 50; // 314.16 para r=50
let currentThemeVersion = null;
let pendingPowerAction = null;
let wakeLock = null;

function showToast(msg) {
  const toast = document.getElementById("toast");
  toast.textContent = msg;
  toast.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => toast.classList.add("hidden"), 2200);
}

// Reloj y fecha locales
function updateClock() {
  const now = new Date();
  const timeStr = now.toLocaleTimeString("es-ES", { hour: "2-digit", minute: "2-digit" });
  const dateStr = now.toLocaleDateString("es-ES", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
  document.getElementById("clock-time").textContent = timeStr;
  document.getElementById("clock-date").textContent = dateStr;
}
setInterval(updateClock, 1000);
updateClock();

// Clima gratuito vía /api/weather
function weatherEmoji(code) {
  if (code === 0) return "☀️";
  if (code <= 3) return "⛅";
  if (code <= 48) return "🌫️";
  if (code <= 67) return "🌧️";
  if (code <= 77) return "❄️";
  return "⛈️";
}

async function loadWeather() {
  try {
    const res = await fetch("/api/weather");
    const data = await res.json();
    if (data.ok) {
      document.getElementById("weather-temp").textContent = `${data.temp}°C`;
      document.getElementById("weather-city").textContent = data.city;
      document.getElementById("weather-icon").textContent = weatherEmoji(data.code);
    }
  } catch {
    document.getElementById("weather-city").textContent = "Sin conexión clima";
  }
}
loadWeather();
setInterval(loadWeather, 15 * 60 * 1000);

// Marco de fotos debajo del clima
let photoList = [];
let photoIndex = 0;
let photoTimer = null;

function showPhoto(index) {
  const img = document.getElementById("photo-img");
  const empty = document.getElementById("photo-empty");
  if (!photoList.length) {
    img.classList.add("hidden");
    empty.classList.remove("hidden");
    return;
  }
  empty.classList.add("hidden");
  img.classList.remove("hidden");
  img.style.opacity = 0;
  setTimeout(() => {
    img.src = photoList[index % photoList.length];
    img.onload = () => {
      img.style.opacity = 1;
    };
  }, 180);
}

function nextPhoto() {
  if (!photoList.length) return;
  photoIndex = (photoIndex + 1) % photoList.length;
  showPhoto(photoIndex);
}

async function loadPhotos() {
  try {
    const res = await fetch("/api/photos");
    const data = await res.json();
    photoList = data.photos || [];
    if (photoIndex >= photoList.length) photoIndex = 0;
    showPhoto(photoIndex);

    clearInterval(photoTimer);
    if (photoList.length > 1) {
      photoTimer = setInterval(nextPhoto, (data.interval || 12) * 1000);
    }
  } catch {
    // Si falla la carga, mantenemos el estado actual
  }
}

document.getElementById("photo-card").addEventListener("click", nextPhoto);
loadPhotos();
setInterval(loadPhotos, 60 * 1000);

// Cargar botones del Stream Deck desde config.json
async function loadApps() {
  const res = await fetch("/api/config");
  const data = await res.json();
  const grid = document.getElementById("apps-grid");
  grid.innerHTML = "";
  for (const app of data.apps) {
    const btn = document.createElement("button");
    btn.className = "app-btn";
    btn.type = "button";
    btn.innerHTML = `<span class="app-icon">${app.icon}</span><span class="app-label">${app.label}</span>`;
    btn.addEventListener("click", () => sendAction("app", app.id, `Abriendo ${app.label}`));
    grid.appendChild(btn);
  }
}
loadApps();

// Enviar acciones al PC
async function sendAction(type, target, feedbackMsg) {
  try {
    const res = await fetch("/api/action", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ type, target }),
    });
    const data = await res.json();
    if (data.ok && feedbackMsg) showToast(feedbackMsg);
    if (!data.ok) showToast(data.error || "Error al ejecutar");
  } catch {
    showToast("No hay conexión con el PC");
  }
}

document.querySelectorAll("[data-media]").forEach((btn) => {
  btn.addEventListener("click", () => sendAction("media", btn.dataset.media));
});

// Acciones de energía con confirmación para las críticas
const modal = document.getElementById("confirm-modal");
const confirmText = document.getElementById("confirm-text");

document.querySelectorAll("[data-power]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const action = btn.dataset.power;
    if (btn.dataset.confirm === "true") {
      pendingPowerAction = action;
      confirmText.textContent = `¿Seguro que quieres ${btn.textContent.trim().toLowerCase()} el PC?`;
      modal.classList.remove("hidden");
    } else {
      sendAction("power", action, "PC bloqueado");
    }
  });
});

document.getElementById("confirm-cancel").addEventListener("click", () => {
  pendingPowerAction = null;
  modal.classList.add("hidden");
});

document.getElementById("confirm-ok").addEventListener("click", () => {
  if (pendingPowerAction) {
    sendAction("power", pendingPowerAction, "Ejecutando acción...");
  }
  pendingPowerAction = null;
  modal.classList.add("hidden");
});

// Pantalla completa + WakeLock para mantener encendida la pantalla del Moto G54
document.getElementById("btn-fullscreen").addEventListener("click", async () => {
  try {
    if (!document.fullscreenElement) {
      await document.documentElement.requestFullscreen();
      if ("wakeLock" in navigator) {
        wakeLock = await navigator.wakeLock.request("screen");
      }
      showToast("Modo pantalla completa activo");
    } else {
      await document.exitFullscreen();
    }
  } catch {
    showToast("Toca 'Añadir a pantalla de inicio' en Chrome");
  }
});

// Actualizar tema dinámico cuando cambia el fondo de escritorio en Windows
function applyTheme(theme) {
  if (!theme || theme.version === currentThemeVersion) return;
  currentThemeVersion = theme.version;

  const root = document.documentElement;
  root.style.setProperty("--accent", theme.accent);
  root.style.setProperty("--accent-2", theme.accent_secondary);
  root.style.setProperty("--bg-tint", theme.bg_tint);

  const metaTheme = document.querySelector('meta[name="theme-color"]');
  if (metaTheme) metaTheme.setAttribute("content", theme.bg_tint);

  const bg = document.getElementById("wallpaper-bg");
  if (theme.has_wallpaper) {
    bg.style.backgroundImage = `url("/api/wallpaper?v=${theme.version}")`;
  } else {
    bg.style.backgroundImage = "none";
  }
}

function setGauge(ringId, percent) {
  const ring = document.getElementById(ringId);
  const clamped = Math.max(0, Math.min(100, percent || 0));
  ring.style.strokeDashoffset = CIRCUMFERENCE * (1 - clamped / 100);
}

function formatNet(kbps) {
  if (kbps >= 1024) return `${(kbps / 1024).toFixed(1)} MB/s`;
  return `${kbps.toFixed(0)} KB/s`;
}

// Conexión WebSocket en tiempo real con reconexión automática
function connectWS() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/ws`);
  const wsDot = document.getElementById("ws-dot");
  const wsLabel = document.getElementById("ws-label");

  ws.onopen = () => {
    wsDot.className = "dot ok";
    wsLabel.textContent = "Conectado al PC";
  };

  ws.onmessage = (event) => {
    const { hardware: hw, theme } = JSON.parse(event.data);
    applyTheme(theme);

    // CPU
    setGauge("cpu-ring", hw.cpu_percent);
    document.getElementById("cpu-val").textContent = `${hw.cpu_percent}%`;
    document.getElementById("cpu-temp").textContent =
      hw.cpu_temp !== null ? `${hw.cpu_temp.toFixed(0)} °C` : "-- °C";

    // GPU
    setGauge("gpu-ring", hw.gpu_percent ?? 0);
    document.getElementById("gpu-val").textContent =
      hw.gpu_percent !== null ? `${hw.gpu_percent.toFixed(0)}%` : "--%";
    document.getElementById("gpu-temp").textContent =
      hw.gpu_temp !== null ? `${hw.gpu_temp.toFixed(0)} °C` : "-- °C";

    // RAM & Disco
    document.getElementById("ram-bar").style.width = `${hw.ram_percent}%`;
    document.getElementById("ram-text").textContent = `${hw.ram_used_gb} / ${hw.ram_total_gb} GB`;
    document.getElementById("disk-bar").style.width = `${hw.disk_percent}%`;
    document.getElementById("disk-text").textContent = `${hw.disk_percent}%`;

    // Red
    document.getElementById("net-down").textContent = `↓ ${formatNet(hw.net_down_kbps)}`;
    document.getElementById("net-up").textContent = `↑ ${formatNet(hw.net_up_kbps)}`;

    // Ventiladores y estado LHM
    const lhmDot = document.getElementById("lhm-dot");
    const lhmLabel = document.getElementById("lhm-label");
    if (hw.lhm_connected) {
      lhmDot.className = "dot ok";
      lhmLabel.textContent = "Sensores LHM activos";
    } else {
      lhmDot.className = "dot";
      lhmLabel.textContent = "Abre LHM (Web Server 8085)";
    }

    if (hw.fans && hw.fans.length > 0) {
      document.getElementById("fan-rpm").textContent = `${hw.fans[0].rpm} RPM`;
      document.getElementById("fan-name").textContent = hw.fans[0].name;
    } else {
      document.getElementById("fan-rpm").textContent = "-- RPM";
      document.getElementById("fan-name").textContent = hw.lhm_connected ? "Sin sensores RPM" : "Esperando LHM";
    }
  };

  ws.onclose = () => {
    wsDot.className = "dot err";
    wsLabel.textContent = "Desconectado. Reintentando...";
    setTimeout(connectWS, 2000);
  };
}
connectWS();
