"""
actions.py
----------
Ejecuta acciones del Stream Deck en Windows:
- Teclas multimedia y volumen mediante `user32.keybd_event` (sin dependencias extra)
- Lanzamiento seguro de aplicaciones configuradas en `config.json`
- Acciones de energía (bloquear, suspender, reiniciar, apagar)
"""

import ctypes
import os
import subprocess
from typing import Any


# Códigos de teclas virtuales de Windows (Virtual-Key Codes)
VK_CODES = {
    "mute": 0xAD,
    "vol_down": 0xAE,
    "vol_up": 0xAF,
    "next": 0xB0,
    "prev": 0xB1,
    "play_pause": 0xB3,
}


def _press_vk(vk_code: int) -> None:
    """Simula presionar y soltar una tecla virtual en Windows."""
    user32 = ctypes.windll.user32
    user32.keybd_event(vk_code, 0, 0, 0)
    user32.keybd_event(vk_code, 0, 2, 0)  # KEYEVENTF_KEYUP = 2


def run_media_action(action: str) -> dict[str, Any]:
    vk = VK_CODES.get(action)
    if not vk:
        return {"ok": False, "error": f"Acción multimedia desconocida: {action}"}
    _press_vk(vk)
    return {"ok": True, "action": action}


def launch_app(app_id: str, configured_apps: list[dict[str, str]]) -> dict[str, Any]:
    """Lanza únicamente apps previamente listadas en config.json."""
    target = next((a for a in configured_apps if a.get("id") == app_id), None)
    if not target:
        return {"ok": False, "error": f"App no encontrada: {app_id}"}

    cmd = target["command"]
    try:
        if cmd.startswith(("http://", "https://")):
            os.startfile(cmd)
        else:
            subprocess.Popen(cmd, shell=False)
        return {"ok": True, "launched": target["label"]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def run_power_action(action: str) -> dict[str, Any]:
    """Ejecuta acciones de energía de Windows."""
    if action == "lock":
        ctypes.windll.user32.LockWorkStation()
        return {"ok": True, "action": "lock"}
    if action == "sleep":
        subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
        return {"ok": True, "action": "sleep"}
    if action == "restart":
        subprocess.Popen(["shutdown", "/r", "/t", "3"])
        return {"ok": True, "action": "restart"}
    if action == "shutdown":
        subprocess.Popen(["shutdown", "/s", "/t", "3"])
        return {"ok": True, "action": "shutdown"}
    return {"ok": False, "error": f"Acción de energía desconocida: {action}"}
