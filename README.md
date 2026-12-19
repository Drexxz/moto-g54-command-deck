# Moto G54 Command Deck

Estación de monitoreo de hardware y *Stream Deck* en tiempo real para tu PC Windows usando un **Moto G54** (o cualquier teléfono Android en horizontal) por Wi-Fi.

Incluye lectura de sensores en vivo, controles multimedia y de energía, lanzador de aplicaciones, clima automático, marco de fotos y un tema visual dinámico que extrae la paleta de colores de tu fondo de pantalla de Windows.

---

## Características principales

- **Monitor de hardware en tiempo real (`/ws`):** CPU, RAM, disco, red (`psutil`) + temperaturas y ventiladores vía **LibreHardwareMonitor**.
- **Tema dinámico del wallpaper:** Lee tu fondo actual desde el registro de Windows (`Control Panel\Desktop\WallPaper`), extrae los colores dominantes con `Pillow` y adapta la interfaz del teléfono.
- **Stream Deck por Wi-Fi (`/api/action`):** Controles multimedia/volumen (`user32.keybd_event`), lanzador rápido de apps y acciones de energía (bloquear, suspender, reiniciar, apagar).
- **Clima sin API key (`/api/weather`):** Usa Open-Meteo (y geolocalización por IP si `"city": "auto"`).
- **Marco de fotos integrado (`/api/photos`):** Muestra en rotación las imágenes que coloques en `photos/` o en cualquier carpeta de tu PC.

---

## Estructura del proyecto

| Archivo / Carpeta | Descripción |
| :--- | :--- |
| `server.py` | Servidor FastAPI, endpoints REST (`/api/*`), WebSocket (`/ws`) y archivos estáticos. |
| `hardware.py` | Métricas con `psutil` + lectura del árbol JSON de LibreHardwareMonitor. |
| `wallpaper_theme.py` | Extrae paleta de colores y miniatura difuminada del wallpaper de Windows. |
| `actions.py` | Teclas multimedia/volumen, lanzamiento de apps y acciones de energía. |
| `config.json` | Configuración principal (puerto, clima, carpeta de fotos y lista de apps). |
| `config.example.json` | Plantilla de respaldo de `config.json`. |
| `static/` | Interfaz web (`index.html`, `styles.css`, `app.js`) pensada para pantallas 20:9. |
| `photos/` | Carpeta para tus imágenes del marco de fotos (`LEEME.txt` incluido). |
| `start.bat` | Lanzador rápido en Windows (usa `.venv` si existe). |

---

## Requisitos e instalación

> **Nota:** Este repositorio no incluye binarios de terceros (`LibreHardwareMonitor/`), entornos virtuales (`.venv/`) ni fotos personales.

1. **Clona o descarga el repositorio** y ábrelo en tu terminal o VS Code.
2. **Crea el entorno virtual e instala dependencias** (Python 3.10+ recomendado):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. **Instala y ejecuta LibreHardwareMonitor** (opcional, necesario para temperaturas y ventiladores):
   - Descárgalo desde [LibreHardwareMonitor Releases](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases).
   - Ábrelo **como Administrador** y activa `Options → Remote Web Server → Run` (puerto `8085` por defecto).
4. **Inicia el servidor:**
   ```powershell
   python server.py
   ```
   También puedes usar `start.bat`. En la consola verás la URL local, por ejemplo: `http://192.168.1.XX:8000`.
5. **Abre esa URL en Chrome de tu Moto G54** (conectado al mismo Wi-Fi), gíralo en horizontal y activa **Pantalla completa** (o usa *Añadir a pantalla de inicio*).

> **Firewall de Windows:** Si el teléfono no carga la página, permite el acceso a Python en redes privadas o abre el puerto `8000` ejecutando PowerShell como Administrador:
> ```powershell
> New-NetFirewallRule -DisplayName "Moto Command Deck" -Direction Inbound -LocalPort 8000 -Protocol TCP -Action Allow
> ```

---

## Cómo personalizarlo (para que no sea igual al mío)

Todo está pensado para que puedas adaptarlo fácilmente a tu PC, tu ciudad, tus aplicaciones y tu teléfono sin tocar la lógica interna:

### 1. Cambiar ciudad y clima (`config.json`)
Por defecto viene en `"city": "auto"` para detectar tu ubicación aproximada por IP:
- **Fijar tu ciudad por nombre:** cambia `"city": "auto"` por `"city": "Madrid"` (o tu ciudad) y deja `"lat": null`, `"lon": null`.
- **Usar coordenadas exactas:** escribe `"lat"` y `"lon"` numéricos (por ejemplo `-12.0464` y `-77.0428`) y pon el nombre que quieras ver en `"city"`.

### 2. Cambiar tus aplicaciones y accesos rápidos (`config.json` → `"apps"`)
Cada objeto dentro de `"apps"` crea un botón en el deck. Puedes agregar, quitar o editar cualquiera:
```json
{
  "id": "vscode",
  "label": "VS Code",
  "icon": "🧩",
  "command": "code"
}
```
- `id`: identificador único sin espacios.
- `label`: texto que aparece debajo del botón.
- `icon`: cualquier emoji.
- `command`: ejecutable en tu `PATH` (ej. `notepad.exe`, `wt.exe`), ruta completa entre comillas escapadas (`"C:\\Ruta\\programa.exe"`) o una URL (`https://...`).

### 3. Poner tus propias fotos (`photos/` o `photos_dir`)
- Copia tus imágenes (`.jpg`, `.jpeg`, `.png`, `.webp`, `.gif`) dentro de `photos/`.
- O apunta `"photos_dir"` en `config.json` a otra carpeta de tu PC (por ejemplo `"C:/Users/TuUsuario/Pictures/Favoritas"`).
- Ajusta `"photo_interval_sec"` (mínimo `3` segundos) para cambiar la velocidad de rotación.

### 4. Adaptar diseño, colores y proporción de pantalla (`static/`)
- **Otro teléfono o tablet:** La interfaz en `static/styles.css` está pensada para pantallas horizontales `20:9` (como el Moto G54). Si usas otro formato, ajusta los tamaños de fuente, `grid-template-columns` y espaciados en `static/styles.css`.
- **Título o textos:** Edita `static/index.html` (por ejemplo `<title>Moto G54 Command Deck</title>`).
- **Tema del wallpaper:** Si prefieres colores fijos en lugar del tema dinámico, modifica las variables CSS en `static/styles.css` o ajusta `static/app.js`.

### 5. Cambiar puerto o URL de sensores (`config.json`)
- `"port"`: cambia `8000` si ya lo usas en otro servicio (recuerda actualizar la regla del firewall si la creaste).
- `"lhm_url"`: cámbialo si configuraste LibreHardwareMonitor en otro puerto distinto a `8085`.
