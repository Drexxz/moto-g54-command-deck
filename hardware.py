"""
hardware.py
-----------
Lee métricas rápidas del PC con `psutil` (CPU, RAM, disco, red)
y sensores avanzados (temperaturas, GPU, ventiladores) desde el servidor web
integrado de LibreHardwareMonitor (puerto 8085 por defecto).
"""

import time
from typing import Any, Optional
import httpx
import psutil


class HardwareMonitor:
    def __init__(self, lhm_url: str = "http://localhost:8085/data.json"):
        self.lhm_url = lhm_url
        self._last_net = psutil.net_io_counters()
        self._last_net_time = time.monotonic()
        # Primera lectura de cpu_percent para inicializar el intervalo
        psutil.cpu_percent(interval=None)

    def _parse_number(self, value_str: str) -> Optional[float]:
        """Convierte cadenas como '54,2 °C' o '54.2 %' en un float."""
        if not value_str:
            return None
        cleaned = value_str.replace(",", ".").split()[0]
        try:
            return float(cleaned)
        except ValueError:
            return None

    def _walk_lhm(self, node: dict[str, Any], path: list[str], results: dict[str, Any]) -> None:
        """Recorre recursivamente el árbol JSON de LibreHardwareMonitor."""
        text = node.get("Text", "")
        current_path = path + [text]
        path_str = " / ".join(current_path).lower()

        value = str(node.get("Value", ""))
        value_lower = value.lower()
        sensor_type = node.get("Type", "")
        sensor_id = str(node.get("SensorId", "")).lower()

        is_temp = (
            sensor_type == "Temperature"
            or "/temperature/" in sensor_id
            or "°c" in value_lower
            or "°f" in value_lower
        )
        is_load = (
            sensor_type == "Load"
            or "/load/" in sensor_id
            or value_lower.endswith("%")
        )
        is_fan = (
            sensor_type == "Fan"
            or "/fan/" in sensor_id
            or "rpm" in value_lower
        )

        # Temperatura de CPU (priorizamos Package / Tctl / Tdie, y guardamos fallback)
        if is_temp and ("cpu" in path_str or "ryzen" in path_str or "intel" in path_str):
            if "gpu" not in path_str:
                val = self._parse_number(value)
                if val is not None:
                    if any(k in path_str for k in ("package", "tctl", "tdie", "cpu core")):
                        if results["cpu_temp"] is None:
                            results["cpu_temp"] = val
                    elif results["cpu_temp_fallback"] is None:
                        results["cpu_temp_fallback"] = val

        # GPU Core temperatura y carga
        if "gpu" in path_str:
            if is_temp:
                val = self._parse_number(value)
                if val is not None:
                    if "core" in text.lower() and results["gpu_temp"] is None:
                        results["gpu_temp"] = val
                    elif results["gpu_temp_fallback"] is None:
                        results["gpu_temp_fallback"] = val
            elif is_load and ("core" in text.lower() or "d3d 3d" in text.lower()):
                if results["gpu_percent"] is None:
                    results["gpu_percent"] = self._parse_number(value)

        # Ventiladores (RPM)
        if is_fan:
            rpm = self._parse_number(value)
            if rpm is not None and rpm > 0:
                results["fans"].append({"name": text, "rpm": int(rpm)})

        for child in node.get("Children", []):
            self._walk_lhm(child, current_path, results)

    async def _read_lhm(self) -> dict[str, Any]:
        """Consulta LibreHardwareMonitor si está activo con Remote Web Server."""
        results: dict[str, Any] = {
            "lhm_connected": False,
            "cpu_temp": None,
            "cpu_temp_fallback": None,
            "gpu_temp": None,
            "gpu_temp_fallback": None,
            "gpu_percent": None,
            "fans": [],
        }
        try:
            async with httpx.AsyncClient(timeout=0.7) as client:
                resp = await client.get(self.lhm_url)
                if resp.status_code == 200:
                    data = resp.json()
                    results["lhm_connected"] = True
                    self._walk_lhm(data, [], results)
                    if results["cpu_temp"] is None:
                        results["cpu_temp"] = results["cpu_temp_fallback"]
                    if results["gpu_temp"] is None:
                        results["gpu_temp"] = results["gpu_temp_fallback"]
        except Exception:
            # Si LibreHardwareMonitor no está abierto, devolvemos None sin romper la app
            pass
        return results

    async def get_snapshot(self) -> dict[str, Any]:
        """Devuelve un diccionario con el estado actual del hardware."""
        cpu_percent = round(psutil.cpu_percent(interval=None), 1)
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("C:\\")

        # Velocidad de red en KB/s desde la última lectura
        now = time.monotonic()
        net_now = psutil.net_io_counters()
        dt = max(now - self._last_net_time, 0.1)
        down_kbps = round(((net_now.bytes_recv - self._last_net.bytes_recv) / 1024.0) / dt, 1)
        up_kbps = round(((net_now.bytes_sent - self._last_net.bytes_sent) / 1024.0) / dt, 1)
        self._last_net = net_now
        self._last_net_time = now

        lhm = await self._read_lhm()

        return {
            "cpu_percent": cpu_percent,
            "cpu_temp": lhm["cpu_temp"],
            "gpu_percent": lhm["gpu_percent"],
            "gpu_temp": lhm["gpu_temp"],
            "ram_percent": round(mem.percent, 1),
            "ram_used_gb": round(mem.used / (1024**3), 1),
            "ram_total_gb": round(mem.total / (1024**3), 1),
            "disk_percent": round(disk.percent, 1),
            "net_down_kbps": max(down_kbps, 0.0),
            "net_up_kbps": max(up_kbps, 0.0),
            "fans": lhm["fans"][:3],
            "lhm_connected": lhm["lhm_connected"],
        }
