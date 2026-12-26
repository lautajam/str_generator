"""Punto de entrada: python -m transcriptor"""
import faulthandler
import sys
from pathlib import Path

from .rutas import DATOS_DIR, LOG


def _redirigir_salida():
    # Con pythonw o en el .exe (sin consola) stdout/stderr son None y las librerías que
    # escriben ahí (barras de progreso de la descarga) se atascan o fallan.
    if sys.stderr is None or sys.stdout is None:
        DATOS_DIR.mkdir(parents=True, exist_ok=True)
        log = open(LOG, "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log
        faulthandler.enable(log)


def _probar(audio: Path):
    """Autocomprobación sin ventana: transcribe con «base» y traduce al español un audio.

    Sirve para comprobar que el .exe trae todo lo necesario. El resultado queda en el log.
    """
    from .core import proceso

    eventos = []
    proceso.procesar([audio], "base", None, "es", lambda t, d: eventos.append((t, d)), lambda: False)
    fin = eventos[-1][1]
    print("PRUEBA", "OK" if fin.startswith("Terminado.") else "FALLO", "-", fin)


def main():
    _redirigir_salida()
    if sys.argv[1:2] == ["--probar"] and len(sys.argv) > 2:
        _probar(Path(sys.argv[2]))
        return
    from .ui.ventana import App  # después de redirigir la salida

    App().mainloop()


if __name__ == "__main__":
    main()
