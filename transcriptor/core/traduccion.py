"""Traducción de subtítulos con NLLB-200 (600M, cuantizado a int8, sin internet)."""
import os
from pathlib import Path

from ..rutas import MODELOS_DIR
from .descargas import Cancelado, descargar_repo, esta_completo
from .idiomas import NLLB
from .srt import escribir_srt_textos, leer_srt

TRADUCTOR_REPO = "JustFrederik/nllb-200-distilled-600M-ct2-int8"
TRADUCTOR_ARCHIVOS = ["config.json", "model.bin", "shared_vocabulary.txt", "tokenizer.json"]
TRADUCTOR_MB = 620
TRADUCTOR_DIR = MODELOS_DIR / "traductor"


def traductor_descargado() -> bool:
    return esta_completo(TRADUCTOR_DIR)


_traductor_cache = {}


def cargar_traductor(progreso=None, cancelado=lambda: False):
    if "t" not in _traductor_cache:
        import ctranslate2
        from tokenizers import Tokenizer

        ruta = descargar_repo(TRADUCTOR_REPO, TRADUCTOR_DIR, TRADUCTOR_ARCHIVOS, progreso, cancelado)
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
