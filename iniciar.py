"""Punto de entrada para PyInstaller (el script principal no admite imports relativos)."""
import multiprocessing

from transcriptor.__main__ import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
