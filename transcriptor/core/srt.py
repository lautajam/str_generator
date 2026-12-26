"""Lectura y escritura de archivos SRT."""
import re
from pathlib import Path

from .idiomas import NLLB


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


def leer_srt(ruta: Path) -> list[tuple[str, str]]:
    """Devuelve [(línea de tiempos, texto)] de un SRT. Las líneas de un mismo
    subtítulo se unen con un espacio."""
    datos = Path(ruta).read_bytes()
    try:
        texto = datos.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = datos.decode("cp1252", errors="replace")
    texto = texto.replace("\r\n", "\n").replace("\r", "\n")

    subtitulos = []
    for bloque in re.split(r"\n\s*\n", texto.strip()):
        lineas = bloque.split("\n")
        k = next((j for j, linea in enumerate(lineas) if "-->" in linea), None)
        if k is None:
            continue
        contenido = " ".join(linea.strip() for linea in lineas[k + 1:] if linea.strip())
        if contenido:
            subtitulos.append((lineas[k].strip(), contenido))
    return subtitulos


def escribir_srt_textos(subtitulos: list[tuple[str, str]], ruta: Path) -> None:
    with open(ruta, "w", encoding="utf-8") as f:
        for n, (tiempos, texto) in enumerate(subtitulos, 1):
            f.write(f"{n}\n{tiempos}\n{texto}\n\n")


def ruta_traducida(srt: Path, destino: str) -> Path:
    """video.srt + 'es' -> video.es.srt (quita un sufijo de idioma previo: video.en.srt -> video.es.srt)."""
    base = srt.stem
    sufijo = Path(base).suffix[1:]
    if sufijo in NLLB:
        base = Path(base).stem
    return srt.with_name(f"{base}.{destino}.srt")
