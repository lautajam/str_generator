"""Idiomas disponibles en la interfaz y su correspondencia con NLLB."""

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
