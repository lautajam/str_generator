"""Transcripción de audio y video con faster-whisper."""
from pathlib import Path

from ..rutas import MODELOS_DIR
from .descargas import descargar_repo, esta_completo
from .srt import escribir_srt

MODELOS = ["tiny", "base", "small", "medium", "large-v3"]

# Tamaño aproximado de descarga de cada modelo, en MB.
TAMANOS_MB = {"tiny": 75, "base": 145, "small": 485, "medium": 1530, "large-v3": 3100}


def modelo_descargado(nombre: str) -> bool:
    return esta_completo(MODELOS_DIR / nombre)


def descargar_modelo(nombre: str, progreso=None, cancelado=lambda: False) -> Path:
    return descargar_repo(f"Systran/faster-whisper-{nombre}", MODELOS_DIR / nombre, None, progreso, cancelado)


_modelo_cache = {}


def cargar_modelo(nombre: str, progreso=None, cancelado=lambda: False):
    if nombre not in _modelo_cache:
        from faster_whisper import WhisperModel

        ruta = descargar_modelo(nombre, progreso, cancelado)
        _modelo_cache[nombre] = WhisperModel(str(ruta), device="auto", compute_type="int8")
    return _modelo_cache[nombre]


def generar_srt(video: Path, modelo: str, idioma, salida: Path, progreso=None, cancelado=lambda: False):
    """Transcribe `video` y guarda el SRT en `salida`.

    progreso(fraccion: float) se llama con valores de 0 a 1.
    Devuelve (subtítulos escritos, idioma del audio según Whisper).
    """
    wm = cargar_modelo(modelo, cancelado=cancelado)
    segmentos, info = wm.transcribe(str(video), language=idioma, vad_filter=True, beam_size=5)
    duracion = info.duration or 1

    def con_progreso():
        for seg in segmentos:
            if cancelado():
                return
            if progreso:
                progreso(min(seg.end / duracion, 1.0))
            yield seg

    n = escribir_srt(con_progreso(), salida)
    if cancelado():
        salida.unlink(missing_ok=True)
        return 0, info.language
    if progreso:
        progreso(1.0)
    return n, info.language
