"""Funciones puras para mostrar tamaños, duraciones e iconos."""
from pathlib import Path

from ..core.proceso import AUDIO_EXTS


def tamano(ruta: Path) -> str:
    try:
        b = ruta.stat().st_size
    except OSError:
        return ""
    if b >= 1 << 30:
        return f"{b / (1 << 30):.1f} GB"
    if b >= 1 << 20:
        return f"{b / (1 << 20):.0f} MB"
    return f"{max(b // 1024, 1)} KB"


def duracion(segundos: float) -> str:
    h, resto = divmod(int(segundos), 3600)
    m, s = divmod(resto, 60)
    if h:
        return f"{h} h {m:02d} min"
    if m:
        return f"{m} min {s:02d} s"
    return f"{s} s"


def abreviar(nombre: str, maximo: int = 56) -> str:
    """Acorta un nombre largo por el medio para que se siga viendo la extensión."""
    if len(nombre) <= maximo:
        return nombre
    final = 14
    return f"{nombre[:maximo - final - 1]}…{nombre[-final:]}"


def icono(ruta: Path) -> str:
    ext = ruta.suffix.lower()
    if ext == ".srt":
        return "📄"
    return "🎵" if ext in AUDIO_EXTS else "🎬"
