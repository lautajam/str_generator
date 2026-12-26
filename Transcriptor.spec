# -*- mode: python ; coding: utf-8 -*-
# Receta de PyInstaller. Se usa con construir.bat.
from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = [("recursos/icono.ico", "recursos")], [], []
# Paquetes con DLLs, modelos (el VAD de faster-whisper) o temas que PyInstaller no detecta solo.
for paquete in ("customtkinter", "tkinterdnd2", "faster_whisper", "ctranslate2", "onnxruntime", "av", "tokenizers"):
    d, b, h = collect_all(paquete)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    ["iniciar.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["matplotlib", "IPython", "pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Transcriptor", console=False,
          icon="recursos/icono.ico")
coll = COLLECT(exe, a.binaries, a.datas, name="Transcriptor")
