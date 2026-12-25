"""Núcleo: transcripción con faster-whisper y escritura de archivos SRT."""
import json
import urllib.request
from pathlib import Path

VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv", ".wmv", ".m4v", ".mp3", ".wav", ".m4a", ".flac", ".ogg"}

MODELOS = ["tiny", "base", "small", "medium", "large-v3"]

# Tamaño aproximado de descarga de cada modelo, en MB.
TAMANOS_MB = {"tiny": 75, "base": 145, "small": 485, "medium": 1530, "large-v3": 3100}

IDIOMAS = {
    "Detectar automáticamente": None,
    "Español": "es",
    "Inglés": "en",
    "Portugués": "pt",
    "Francés": "fr",
    "Italiano": "it",
    "Alemán": "de",
}


def formatear_tiempo(segundos: float) -> str:
    """Convierte segundos a HH:MM:SS,mmm."""
    ms_total = int(round(segundos * 1000))
    h, resto = divmod(ms_total, 3_600_000)
    m, resto = divmod(resto, 60_000)
    s, ms = divmod(resto, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def escribir_srt(segmentos, ruta: Path) -> int:
    """Escribe los segmentos en formato SRT. Devuelve la cantidad de subtítulos."""
    n = 0
    with open(ruta, "w", encoding="utf-8") as f:
        for seg in segmentos:
            texto = seg.text.strip()
            if not texto:
                continue
            n += 1
            f.write(f"{n}\n{formatear_tiempo(seg.start)} --> {formatear_tiempo(seg.end)}\n{texto}\n\n")
    return n


MODELOS_DIR = Path(__file__).with_name("modelos")


class Cancelado(Exception):
    pass


def modelo_descargado(nombre: str) -> bool:
    return (MODELOS_DIR / nombre / ".completo").exists()


def descargar_modelo(nombre: str, progreso=None, cancelado=lambda: False) -> Path:
    """Descarga el modelo a ./modelos/<nombre> con urllib (el descargador de
    huggingface_hub se queda colgado en este equipo).

    progreso(bytes_hechos, bytes_totales) se llama durante la descarga.
    """
    destino = MODELOS_DIR / nombre
    marca = destino / ".completo"
    if marca.exists():
        return destino
    destino.mkdir(parents=True, exist_ok=True)

    repo = f"Systran/faster-whisper-{nombre}"
    cabeceras = {"User-Agent": "transcriptor/1.0"}
    with urllib.request.urlopen(urllib.request.Request(f"https://huggingface.co/api/models/{repo}?blobs=true", headers=cabeceras), timeout=30) as r:
        archivos = [(s["rfilename"], s.get("size") or 0) for s in json.load(r)["siblings"]
                    if "/" not in s["rfilename"] and not s["rfilename"].startswith(".") and s["rfilename"] != "README.md"]
    total = sum(t for _, t in archivos) or 1
    hechos = 0

    for nombre_arch, _ in archivos:
        parcial = destino / (nombre_arch + ".part")
        req = urllib.request.Request(f"https://huggingface.co/{repo}/resolve/main/{nombre_arch}", headers=cabeceras)
        with urllib.request.urlopen(req, timeout=30) as r, open(parcial, "wb") as f:
            while True:
                bloque = r.read(1 << 20)
                if not bloque:
                    break
                if cancelado():
                    raise Cancelado()
                f.write(bloque)
                hechos += len(bloque)
                if progreso:
                    progreso(hechos, total)
        parcial.replace(destino / nombre_arch)

    marca.touch()
    return destino


_modelo_cache = {}


def cargar_modelo(nombre: str, progreso=None, cancelado=lambda: False):
    if nombre not in _modelo_cache:
        from faster_whisper import WhisperModel

        ruta = descargar_modelo(nombre, progreso, cancelado)
        _modelo_cache[nombre] = WhisperModel(str(ruta), device="auto", compute_type="int8")
    return _modelo_cache[nombre]


def generar_srt(video: Path, modelo: str, idioma, salida: Path, progreso=None, cancelado=lambda: False) -> int:
    """Transcribe `video` y guarda el SRT en `salida`.

    progreso(fraccion: float) se llama con valores de 0 a 1.
    Devuelve el número de subtítulos escritos.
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
        return 0
    if progreso:
        progreso(1.0)
    return n
