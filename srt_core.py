"""Núcleo: transcripción con faster-whisper, traducción con NLLB y archivos SRT."""
import json
import os
import re
import urllib.request
from pathlib import Path

VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv", ".wmv", ".m4v", ".mp3", ".wav", ".m4a", ".flac", ".ogg"}
ACEPTADOS = VIDEO_EXTS | {".srt"}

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

IDIOMAS_DESTINO = {"Sin traducir": None, **{k: v for k, v in IDIOMAS.items() if v}}

# Código de Whisper (ISO 639-1) -> código de NLLB. Whisper puede detectar más
# idiomas que los de la lista de la ventana, así que se cubren los más comunes.
NLLB = {
    "es": "spa_Latn", "en": "eng_Latn", "pt": "por_Latn", "fr": "fra_Latn", "it": "ita_Latn", "de": "deu_Latn",
    "ca": "cat_Latn", "nl": "nld_Latn", "pl": "pol_Latn", "ru": "rus_Cyrl", "uk": "ukr_Cyrl", "tr": "tur_Latn",
    "ja": "jpn_Jpan", "ko": "kor_Hang", "zh": "zho_Hans", "ar": "arb_Arab", "he": "heb_Hebr", "hi": "hin_Deva",
    "sv": "swe_Latn", "da": "dan_Latn", "no": "nob_Latn", "fi": "fin_Latn", "cs": "ces_Latn", "ro": "ron_Latn",
    "hu": "hun_Latn", "el": "ell_Grek", "id": "ind_Latn", "vi": "vie_Latn", "th": "tha_Thai",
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


MODELOS_DIR = Path(__file__).with_name("modelos")


class Cancelado(Exception):
    pass


def modelo_descargado(nombre: str) -> bool:
    return (MODELOS_DIR / nombre / ".completo").exists()


def _descargar_repo(repo: str, destino: Path, archivos=None, progreso=None, cancelado=lambda: False) -> Path:
    """Descarga un repo de Hugging Face a `destino` con urllib (el descargador de
    huggingface_hub se queda colgado en este equipo).

    archivos: lista de nombres a bajar; si es None, todos los de la raíz del repo.
    progreso(bytes_hechos, bytes_totales) se llama durante la descarga.
    """
    marca = destino / ".completo"
    if marca.exists():
        return destino
    destino.mkdir(parents=True, exist_ok=True)

    cabeceras = {"User-Agent": "transcriptor/1.0"}
    with urllib.request.urlopen(urllib.request.Request(f"https://huggingface.co/api/models/{repo}?blobs=true", headers=cabeceras), timeout=30) as r:
        lista = [(s["rfilename"], s.get("size") or 0) for s in json.load(r)["siblings"]
                 if "/" not in s["rfilename"] and not s["rfilename"].startswith(".") and s["rfilename"] != "README.md"]
    if archivos is not None:
        lista = [(n, t) for n, t in lista if n in archivos]
    total = sum(t for _, t in lista) or 1
    hechos = 0

    for nombre_arch, _ in lista:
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


def descargar_modelo(nombre: str, progreso=None, cancelado=lambda: False) -> Path:
    return _descargar_repo(f"Systran/faster-whisper-{nombre}", MODELOS_DIR / nombre, None, progreso, cancelado)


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


# --- traducción (NLLB-200 600M, cuantizado a int8, sin internet) ---
TRADUCTOR_REPO = "JustFrederik/nllb-200-distilled-600M-ct2-int8"
TRADUCTOR_ARCHIVOS = ["config.json", "model.bin", "shared_vocabulary.txt", "tokenizer.json"]
TRADUCTOR_MB = 620
TRADUCTOR_DIR = MODELOS_DIR / "traductor"


def traductor_descargado() -> bool:
    return (TRADUCTOR_DIR / ".completo").exists()


_traductor_cache = {}


def cargar_traductor(progreso=None, cancelado=lambda: False):
    if "t" not in _traductor_cache:
        import ctranslate2
        from tokenizers import Tokenizer

        ruta = _descargar_repo(TRADUCTOR_REPO, TRADUCTOR_DIR, TRADUCTOR_ARCHIVOS, progreso, cancelado)
        traductor = ctranslate2.Translator(str(ruta), device="cpu", compute_type="int8",
                                           intra_threads=max(1, (os.cpu_count() or 4) // 2))
        _traductor_cache["t"] = (traductor, Tokenizer.from_file(str(ruta / "tokenizer.json")))
    return _traductor_cache["t"]


def traducir_textos(textos: list[str], origen: str, destino: str, progreso=None, cancelado=lambda: False) -> list[str]:
    """Traduce una lista de textos de `origen` a `destino` (códigos de Whisper: 'en', 'es'...)."""
    for codigo in (origen, destino):
        if codigo not in NLLB:
            raise ValueError(f"Idioma no soportado para traducir: {codigo}")
    traductor, tok = cargar_traductor(cancelado=cancelado)

    resultado = []
    lote = 16
    for i in range(0, len(textos), lote):
        if cancelado():
            raise Cancelado()
        fuente = [[NLLB[origen]] + tok.encode(t, add_special_tokens=False).tokens + ["</s>"] for t in textos[i:i + lote]]
        limite = min(256, 2 * max(len(f) for f in fuente) + 10)
        salidas = traductor.translate_batch(fuente, target_prefix=[[NLLB[destino]]] * len(fuente),
                                            beam_size=4, max_decoding_length=limite)
        for s in salidas:
            ids = [tok.token_to_id(t) for t in s.hypotheses[0][1:]]
            resultado.append(tok.decode(ids, skip_special_tokens=True).strip())
        if progreso:
            progreso(min((i + lote) / len(textos), 1.0))
    return resultado


def traducir_srt(entrada: Path, salida: Path, origen: str, destino: str, progreso=None, cancelado=lambda: False) -> int:
    """Traduce un SRT conservando numeración y tiempos. Devuelve la cantidad de subtítulos."""
    subtitulos = leer_srt(entrada)
    if not subtitulos:
        return 0
    traducidos = traducir_textos([t for _, t in subtitulos], origen, destino, progreso, cancelado)
    escribir_srt_textos([(tiempos, tr or orig) for (tiempos, orig), tr in zip(subtitulos, traducidos)], salida)
    return len(subtitulos)
