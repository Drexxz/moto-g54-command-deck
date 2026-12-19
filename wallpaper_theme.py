"""
wallpaper_theme.py
------------------
Lee la ruta del fondo de escritorio actual desde el Registro de Windows,
extrae sus colores dominantes y de acento con Pillow, y genera una paleta
lista para enviarse como variables CSS al Moto G54.
"""

import colorsys
import os
import winreg
from io import BytesIO
from typing import Optional
from PIL import Image


DEFAULT_THEME = {
    "accent": "#38bdf8",
    "accent_secondary": "#818cf8",
    "bg_tint": "#071324",
    "has_wallpaper": False,
    "version": "default",
}


class WallpaperThemeExtractor:
    def __init__(self):
        self._last_key: Optional[tuple[str, float]] = None
        self._cached_theme: dict = dict(DEFAULT_THEME)
        self._cached_thumb_bytes: Optional[bytes] = None

    def get_windows_wallpaper_path(self) -> Optional[str]:
        """Consulta el registro de Windows para obtener el wallpaper actual."""
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop"
            ) as key:
                path, _ = winreg.QueryValueEx(key, "WallPaper")
                if path and os.path.isfile(path):
                    return path
        except Exception:
            pass
        return None

    def _rgb_to_hex(self, r: int, g: int, b: int) -> str:
        return f"#{r:02x}{g:02x}{b:02x}"

    def _extract_from_image(self, path: str) -> tuple[dict, bytes]:
        """Calcula colores vibrantes para la UI y guarda una miniatura difuminable."""
        with Image.open(path) as img:
            rgb_img = img.convert("RGB")

            # Miniatura ligera para servir de fondo en el teléfono
            bg_img = rgb_img.copy()
            bg_img.thumbnail((720, 405))
            buf = BytesIO()
            bg_img.save(buf, format="JPEG", quality=75)
            thumb_bytes = buf.getvalue()

            # Reducimos a 48x48 y cuantizamos a 6 colores representativos
            small = rgb_img.resize((48, 48))
            palette_img = small.quantize(colors=6, method=Image.Quantize.MEDIANCUT)
            palette = palette_img.getpalette() or []
            color_counts = palette_img.getcolors() or []

        candidates = []
        for count, idx in sorted(color_counts, reverse=True):
            r, g, b = palette[idx * 3 : idx * 3 + 3]
            h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            candidates.append((count, (r, g, b), (h, s, v)))

        # Color de acento principal: priorizamos saturación y brillo agradable sobre fondo oscuro
        best_accent = max(
            candidates,
            key=lambda c: (c[2][1] * 1.6) + (c[2][2] * 0.6) if c[2][2] > 0.25 else 0.0,
        )
        ar, ag, ab = best_accent[1]
        # Aseguramos que el acento sea legible (brillo mínimo 0.72)
        ah, asat, aval = colorsys.rgb_to_hsv(ar / 255.0, ag / 255.0, ab / 255.0)
        ar, ag, ab = [
            int(x * 255)
            for x in colorsys.hsv_to_rgb(ah, max(asat, 0.45), max(aval, 0.82))
        ]

        # Segundo acento complementario desplazando ligeramente el tono
        sec_r, sec_g, sec_b = [
            int(x * 255)
            for x in colorsys.hsv_to_rgb((ah + 0.12) % 1.0, max(asat, 0.4), max(aval, 0.78))
        ]

        # Tinte oscuro de fondo basado en el color dominante
        dom_r, dom_g, dom_b = candidates[0][1]
        dh, dsat, _ = colorsys.rgb_to_hsv(dom_r / 255.0, dom_g / 255.0, dom_b / 255.0)
        bg_r, bg_g, bg_b = [
            int(x * 255) for x in colorsys.hsv_to_rgb(dh, min(dsat, 0.65), 0.12)
        ]

        theme = {
            "accent": self._rgb_to_hex(ar, ag, ab),
            "accent_secondary": self._rgb_to_hex(sec_r, sec_g, sec_b),
            "bg_tint": self._rgb_to_hex(bg_r, bg_g, bg_b),
            "has_wallpaper": True,
            "version": str(int(os.path.getmtime(path))),
        }
        return theme, thumb_bytes

    def get_theme(self) -> dict:
        """Devuelve el tema actual; solo recalcula si cambió el fondo de pantalla."""
        path = self.get_windows_wallpaper_path()
        if not path:
            return dict(DEFAULT_THEME)

        try:
            mtime = os.path.getmtime(path)
            key = (path, mtime)
            if key != self._last_key:
                theme, thumb = self._extract_from_image(path)
                self._cached_theme = theme
                self._cached_thumb_bytes = thumb
                self._last_key = key
            return dict(self._cached_theme)
        except Exception:
            return dict(DEFAULT_THEME)

    def get_wallpaper_bytes(self) -> Optional[bytes]:
        self.get_theme()
        return self._cached_thumb_bytes
