"""Descarga de modelos desde Hugging Face."""
import json
import urllib.request
from pathlib import Path


class Cancelado(Exception):
    pass


def esta_completo(destino: Path) -> bool:
    return (destino / ".completo").exists()


def descargar_repo(repo: str, destino: Path, archivos=None, progreso=None, cancelado=lambda: False) -> Path:
    """Descarga un repo de Hugging Face a `destino` con urllib (el descargador de
    huggingface_hub se queda colgado en este equipo).

    archivos: lista de nombres a bajar; si es None, todos los de la raíz del repo.
    progreso(bytes_hechos, bytes_totales) se llama durante la descarga.
    """
    if esta_completo(destino):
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

    (destino / ".completo").touch()
    return destino
