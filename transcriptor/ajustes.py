"""Ajustes del usuario (modelo, idiomas) que se recuerdan entre sesiones."""
import json

from .rutas import AJUSTES, DATOS_DIR


def cargar() -> dict:
    try:
        datos = json.loads(AJUSTES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def guardar(datos: dict) -> None:
    try:
        DATOS_DIR.mkdir(parents=True, exist_ok=True)
        AJUSTES.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass
