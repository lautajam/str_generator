"""Trabajo completo sobre una lista de archivos: preparar modelos, transcribir y traducir.

No conoce la interfaz. Informa de su avance llamando a `emitir(tipo, dato)`:
  "estado"  texto para mostrar al usuario
  "barra"   progreso de 0 a 1
  "fase"    "descarga" o "proceso"
  "lista"   {archivo: "⏳" | "✔" | "✖"} con el estado de cada archivo
  "modelo"  (sin dato) se descargó algo y hay que refrescar los indicadores
  "fin"     mensaje final; siempre es el último evento
"""
from pathlib import Path

from . import transcripcion, traduccion
from .descargas import Cancelado
from .srt import ruta_traducida

VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv", ".wmv", ".m4v", ".mp3", ".wav", ".m4a", ".flac", ".ogg"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".ogg"}
ACEPTADOS = VIDEO_EXTS | {".srt"}


def _preparar(etiqueta, cargar, emitir, cancelado) -> bool:
    """Descarga/carga un modelo mostrando el progreso. Devuelve False si se canceló."""
    emitir("fase", "descarga")
    emitir("estado", f"Preparando {etiqueta}…")

    def desc(hechos, tot):
        emitir("barra", hechos / tot)
        emitir("estado", f"Descargando {etiqueta}: {hechos / 1e6:.0f} / {tot / 1e6:.0f} MB")

    try:
        cargar(desc, cancelado)
    except Cancelado:
        emitir("barra", 0)
        return False
    emitir("barra", 0)
    emitir("modelo", None)
    return True


def procesar_archivo(i, total, archivo: Path, modelo, idioma, destino, emitir, cancelado) -> bool:
    """Procesa un archivo. Devuelve True si quedó todo generado."""
    es_srt = archivo.suffix.lower() == ".srt"
    peso = 0.85 if (destino and not es_srt) else 1.0  # parte de la barra que ocupa la transcripción

    def barra(f):
        emitir("barra", (i + f) / total)

    if es_srt:
        if not destino:
            raise ValueError("elige a qué idioma traducir el .srt")
        if not idioma:
            raise ValueError("elige el idioma original del .srt (no se puede detectar)")
        if idioma == destino:
            raise ValueError("el .srt ya está en ese idioma")
        srt_origen, origen = archivo, idioma
    else:
        emitir("estado", f"({i + 1}/{total}) Transcribiendo {archivo.name}…")
        srt_origen = archivo.with_suffix(".srt")
        n, origen = transcripcion.generar_srt(archivo, modelo, idioma, srt_origen,
                                              lambda f: barra(f * peso), cancelado)
        if cancelado() or not n:
            return False

    if destino and destino != origen:
        emitir("estado", f"({i + 1}/{total}) Traduciendo {archivo.name} ({origen} → {destino})…")
        n = traduccion.traducir_srt(srt_origen, ruta_traducida(srt_origen, destino), origen, destino,
                                    lambda f: barra(peso + f * (1 - peso)), cancelado)
        return n > 0
    return True


def procesar(archivos: list[Path], modelo, idioma, destino, emitir, cancelado) -> None:
    """Procesa todos los archivos. Pensada para correr en un hilo aparte."""
    estados, errores = {}, []
    total = len(archivos)
    try:
        if any(a.suffix.lower() != ".srt" for a in archivos):
            if not _preparar(f"modelo «{modelo}»", lambda p, c: transcripcion.cargar_modelo(modelo, p, c),
                             emitir, cancelado):
                emitir("fin", "Descarga cancelada.")
                return
        if destino:
            if not _preparar("traductor", traduccion.cargar_traductor, emitir, cancelado):
                emitir("fin", "Descarga cancelada.")
                return

        emitir("fase", "proceso")
        for i, archivo in enumerate(archivos):
            if cancelado():
                break
            estados[archivo] = "⏳"
            emitir("lista", dict(estados))
            try:
                estados[archivo] = "✔" if procesar_archivo(i, total, archivo, modelo, idioma, destino,
                                                           emitir, cancelado) else "✖"
            except Cancelado:
                estados[archivo] = "✖"
            except Exception as e:  # un archivo con error no detiene la cola
                estados[archivo] = "✖"
                errores.append(f"{archivo.name}: {e}")
            emitir("lista", dict(estados))

        if cancelado():
            msg = "Cancelado."
        elif errores:
            msg = "Terminado con errores:\n" + "\n".join(errores)
        else:
            msg = "Terminado. Los .srt están junto a cada archivo."
        emitir("fin", msg)
    except Exception as e:
        emitir("fin", f"Error: {e}")
