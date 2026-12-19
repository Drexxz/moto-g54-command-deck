"""
server.py
---------
Servidor principal en FastAPI:
- Sirve la interfaz web para el Moto G54 desde la carpeta `static/`
- Envía datos de hardware + tema del fondo de pantalla por WebSocket cada 1.5s
- Expone endpoints REST para acciones del Stream Deck y clima gratuito (Open-Meteo)
"""

import asyncio
import json
import socket
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from actions import launch_app, run_media_action, run_power_action
from hardware import HardwareMonitor
from wallpaper_theme import WallpaperThemeExtractor

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"


def load_config() -> dict[str, Any]:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def get_local_ip() -> str:
    """Obtiene la IP local de tu PC en la red Wi-Fi/LAN."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


config = load_config()
monitor = HardwareMonitor(lhm_url=config.get("lhm_url", "http://localhost:8085/data.json"))
theme_extractor = WallpaperThemeExtractor()

app = FastAPI(title="Moto G54 Command Deck")


class ActionPayload(BaseModel):
    type: str  # "media" | "app" | "power"
    target: str


@app.get("/api/config")
async def api_config():
    cfg = load_config()
    return {
        "apps": cfg.get("apps", []),
        "city": cfg.get("city", "auto"),
    }


@app.post("/api/action")
async def api_action(payload: ActionPayload):
    cfg = load_config()
    if payload.type == "media":
        return run_media_action(payload.target)
    if payload.type == "app":
        return launch_app(payload.target, cfg.get("apps", []))
    if payload.type == "power":
        return run_power_action(payload.target)
    return {"ok": False, "error": "Tipo de acción inválido"}


@app.get("/api/wallpaper")
async def api_wallpaper():
    img_bytes = theme_extractor.get_wallpaper_bytes()
    if not img_bytes:
        return Response(status_code=204)
    return Response(content=img_bytes, media_type="image/jpeg")


@app.get("/api/weather")
async def api_weather():
    """Obtiene el clima actual sin necesidad de API key usando Open-Meteo."""
    cfg = load_config()
    city = cfg.get("city", "auto")
    lat = cfg.get("lat")
    lon = cfg.get("lon")
    label = city

    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            if lat is not None and lon is not None:
                pass
            elif not city or city == "auto":
                geo = await client.get("http://ip-api.com/json/?fields=city,lat,lon")
                if geo.status_code == 200:
                    gdata = geo.json()
                    lat, lon = gdata.get("lat"), gdata.get("lon")
                    label = gdata.get("city", "Tu ciudad")
            else:
                geo = await client.get(
                    "https://geocoding-api.open-meteo.com/v1/search",
                    params={"name": city, "count": 1, "language": "es"},
                )
                if geo.status_code == 200:
                    results = geo.json().get("results") or []
                    if results:
                        lat = results[0]["latitude"]
                        lon = results[0]["longitude"]
                        label = results[0]["name"]

            if lat is None or lon is None:
                return {"ok": False}

            wresp = await client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current": "temperature_2m,weather_code",
                    "timezone": "auto",
                },
            )
            if wresp.status_code == 200:
                current = wresp.json().get("current", {})
                return {
                    "ok": True,
                    "city": label,
                    "temp": round(current.get("temperature_2m", 0)),
                    "code": current.get("weather_code", 0),
                }
    except Exception:
        pass
    return {"ok": False}


PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


def _get_photos_dir(cfg: dict[str, Any]) -> Path:
    raw = cfg.get("photos_dir", "photos")
    p = Path(raw)
    if not p.is_absolute():
        p = BASE_DIR / p
    return p.resolve()


@app.get("/api/photos")
async def api_photos():
    cfg = load_config()
    photos_dir = _get_photos_dir(cfg)
    interval = max(3, int(cfg.get("photo_interval_sec", 12)))
    if not photos_dir.is_dir():
        return {"interval": interval, "photos": []}

    files = sorted(
        f.name
        for f in photos_dir.iterdir()
        if f.is_file() and f.suffix.lower() in PHOTO_EXTENSIONS
    )
    return {
        "interval": interval,
        "photos": [f"/api/photo/{name}" for name in files],
    }


@app.get("/api/photo/{filename}")
async def api_photo(filename: str):
    cfg = load_config()
    photos_dir = _get_photos_dir(cfg)
    target = (photos_dir / filename).resolve()
    if target.parent != photos_dir or not target.is_file():
        return Response(status_code=404)
    return FileResponse(target)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            hw = await monitor.get_snapshot()
            theme = theme_extractor.get_theme()
            await websocket.send_json({"hardware": hw, "theme": theme})
            await asyncio.sleep(1.5)
    except WebSocketDisconnect:
        pass


# Montamos los archivos estáticos al final para no tapar las rutas /api y /ws
app.mount("/", StaticFiles(directory=str(BASE_DIR / "static"), html=True), name="static")


if __name__ == "__main__":
    import uvicorn

    port = int(config.get("port", 8000))
    local_ip = get_local_ip()
    print("=" * 55)
    print("  MOTO G54 COMMAND DECK INICIADO")
    print(f"  Abre en Chrome de tu Moto G54: http://{local_ip}:{port}")
    print("=" * 55)
    uvicorn.run("server:app", host="0.0.0.0", port=port, reload=False)
