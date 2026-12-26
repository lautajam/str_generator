"""Colores y textos fijos de la interfaz. Los pares de color son (claro, oscuro)."""

VERDE, AMBAR, ROJO, AZUL, GRIS = "#2e9e4f", "#d08a1e", "#d64545", "#3b82f6", "#8a8f98"
TARJETA = ("gray93", "gray17")
FILA = ("gray88", "gray21")
TEXTO = ("gray10", "gray92")
SUAVE = ("gray40", "gray62")
BORDE = ("gray70", "gray35")

# Estado de cada archivo (el que emite core.proceso) -> (texto, color).
CHIPS = {None: ("Pendiente", GRIS), "⏳": ("Procesando", AZUL), "✔": ("Listo", VERDE), "✖": ("Error", ROJO)}

NOTAS_MODELO = {
    "tiny": "muy rápido, precisión básica",
    "base": "rápido, precisión justa",
    "small": "equilibrado",
    "medium": "preciso, lento",
    "large-v3": "máxima precisión, muy lento",
}
