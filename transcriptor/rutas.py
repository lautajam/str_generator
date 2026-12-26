"""Rutas del proyecto. Los modelos y los datos del usuario viven fuera del paquete."""
import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    # Empaquetado en .exe: __file__ apunta a una carpeta temporal, así que los
    # modelos y los datos van al perfil del usuario.
    RAIZ = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Transcriptor"
    RECURSOS = Path(sys._MEIPASS) / "recursos"
else:
    RAIZ = Path(__file__).resolve().parent.parent
    RECURSOS = RAIZ / "recursos"

MODELOS_DIR = RAIZ / "modelos"
DATOS_DIR = RAIZ / "datos"
AJUSTES = DATOS_DIR / "ajustes.json"
LOG = DATOS_DIR / "transcriptor.log"
