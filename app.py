"""Transcriptor: app de escritorio para generar subtítulos SRT desde videos."""
import faulthandler
import queue
import sys
import threading
from pathlib import Path
from tkinter import filedialog

# Con pythonw (sin consola) stdout/stderr son None y las librerías que
# escriben ahí (barras de progreso de la descarga) se atascan o fallan.
if sys.stderr is None or sys.stdout is None:
    _log = open(Path(__file__).with_name("transcriptor.log"), "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _log
    sys.stderr = sys.stderr or _log
    faulthandler.enable(_log)

import customtkinter as ctk
from tkinterdnd2 import DND_FILES, TkinterDnD

import srt_core


class App(ctk.CTk, TkinterDnD.DnDWrapper):
    def __init__(self):
        super().__init__()
        self.TkdndVersion = TkinterDnD._require(self)
        self.title("Transcriptor SRT")
        self.geometry("720x560")
        self.minsize(640, 480)

        self.archivos: list[Path] = []
        self.cola = queue.Queue()
        self.cancelar = threading.Event()
        self.trabajando = False

        self._construir()
        self.after(100, self._procesar_cola)

    def _construir(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        zona = ctk.CTkLabel(
            self, text="Arrastra tus videos aquí\no pulsa «Agregar videos»",
            height=90, corner_radius=10, fg_color=("gray85", "gray20"),
        )
        zona.grid(row=0, column=0, padx=16, pady=(16, 8), sticky="ew")
        zona.drop_target_register(DND_FILES)
        zona.dnd_bind("<<Drop>>", self._al_soltar)

        self.lista = ctk.CTkTextbox(self, state="disabled")
        self.lista.grid(row=1, column=0, padx=16, pady=8, sticky="nsew")

        opciones = ctk.CTkFrame(self, fg_color="transparent")
        opciones.grid(row=2, column=0, padx=16, pady=4, sticky="ew")
        ctk.CTkLabel(opciones, text="Modelo:").pack(side="left")
        self.modelo = ctk.CTkOptionMenu(opciones, values=srt_core.MODELOS, width=110,
                                        command=lambda _: self._actualizar_modelo())
        self.modelo.set("small")
        self.modelo.pack(side="left", padx=(6, 6))
        self.estado_modelo = ctk.CTkLabel(opciones, text="", width=150, anchor="w")
        self.estado_modelo.pack(side="left", padx=(0, 10))
        self._actualizar_modelo()
        ctk.CTkLabel(opciones, text="Idioma:").pack(side="left")
        self.idioma = ctk.CTkOptionMenu(opciones, values=list(srt_core.IDIOMAS), width=190)
        self.idioma.pack(side="left", padx=6)

        ctk.CTkLabel(self, text="El .srt se guarda junto a cada video, con el mismo nombre.", anchor="w",
                     text_color="gray").grid(row=3, column=0, padx=16, pady=4, sticky="w")

        botones = ctk.CTkFrame(self, fg_color="transparent")
        botones.grid(row=4, column=0, padx=16, pady=4, sticky="ew")
        ctk.CTkButton(botones, text="Agregar videos", command=self._elegir).pack(side="left")
        ctk.CTkButton(botones, text="Limpiar", fg_color="gray40", command=self._limpiar, width=80).pack(side="left", padx=8)
        self.btn_generar = ctk.CTkButton(botones, text="Generar SRT", command=self._iniciar)
        self.btn_generar.pack(side="right")
        self.btn_cancelar = ctk.CTkButton(botones, text="Cancelar", fg_color="#a33", command=self.cancelar.set, width=80)

        self.barra = ctk.CTkProgressBar(self)
        self.barra.set(0)
        self.barra.grid(row=5, column=0, padx=16, pady=(8, 2), sticky="ew")
        self.estado = ctk.CTkLabel(self, text="Listo.", anchor="w")
        self.estado.grid(row=6, column=0, padx=16, pady=(0, 12), sticky="ew")

    def _actualizar_modelo(self):
        nombre = self.modelo.get()
        if srt_core.modelo_descargado(nombre):
            self.estado_modelo.configure(text="✔ descargado", text_color="#2e9e4f")
        else:
            mb = srt_core.TAMANOS_MB[nombre]
            peso = f"{mb / 1000:.1f} GB" if mb >= 1000 else f"{mb} MB"
            self.estado_modelo.configure(text=f"⬇ sin descargar (~{peso})", text_color="#d08a1e")

    # --- gestión de archivos ---
    def _agregar(self, rutas):
        for r in rutas:
            p = Path(r)
            if p.suffix.lower() in srt_core.VIDEO_EXTS and p not in self.archivos:
                self.archivos.append(p)
        self._refrescar()

    def _al_soltar(self, evento):
        self._agregar(self.tk.splitlist(evento.data))

    def _elegir(self):
        tipos = " ".join(f"*{e}" for e in sorted(srt_core.VIDEO_EXTS))
        self._agregar(filedialog.askopenfilenames(filetypes=[("Video / audio", tipos)]))

    def _limpiar(self):
        if not self.trabajando:
            self.archivos.clear()
            self._refrescar()

    def _refrescar(self, estados=None):
        estados = estados or {}
        self.lista.configure(state="normal")
        self.lista.delete("1.0", "end")
        for p in self.archivos:
            self.lista.insert("end", f"{estados.get(p, '•')}  {p.name}\n")
        self.lista.configure(state="disabled")

    # --- procesamiento ---
    def _iniciar(self):
        if self.trabajando or not self.archivos:
            return
        self.trabajando = True
        self.cancelar.clear()
        self.btn_generar.configure(state="disabled")
        self.btn_cancelar.pack(side="right", padx=8)
        args = (list(self.archivos), self.modelo.get(), srt_core.IDIOMAS[self.idioma.get()])
        threading.Thread(target=self._trabajo, args=args, daemon=True).start()

    def _trabajo(self, archivos, modelo, idioma):
        estados = {}
        total = len(archivos)
        try:
            self.cola.put(("estado", f"Preparando modelo «{modelo}»…"))

            def desc(hechos, tot):
                self.cola.put(("barra", hechos / tot))
                self.cola.put(("estado", f"Descargando modelo «{modelo}»: {hechos / 1e6:.0f} / {tot / 1e6:.0f} MB"))

            try:
                srt_core.cargar_modelo(modelo, desc, self.cancelar.is_set)
            except srt_core.Cancelado:
                self.cola.put(("barra", 0))
                self.cola.put(("fin", "Descarga cancelada."))
                return
            self.cola.put(("barra", 0))
            self.cola.put(("modelo", None))
            for i, video in enumerate(archivos):
                if self.cancelar.is_set():
                    break
                salida = video.with_suffix(".srt")
                self.cola.put(("estado", f"({i + 1}/{total}) Transcribiendo {video.name}…"))
                estados[video] = "⏳"
                self.cola.put(("lista", dict(estados)))
                try:
                    def prog(f, i=i):
                        self.cola.put(("barra", (i + f) / total))
                    n = srt_core.generar_srt(video, modelo, idioma, salida, prog, self.cancelar.is_set)
                    estados[video] = "✔" if n else "✖"
                except Exception as e:  # un archivo con error no detiene la cola
                    estados[video] = "✖"
                    self.cola.put(("estado", f"Error en {video.name}: {e}"))
                self.cola.put(("lista", dict(estados)))
            msg = "Cancelado." if self.cancelar.is_set() else "Terminado. Los .srt están junto a cada video."
            self.cola.put(("fin", msg))
        except Exception as e:
            self.cola.put(("fin", f"Error: {e}"))

    def _procesar_cola(self):
        try:
            while True:
                tipo, dato = self.cola.get_nowait()
                if tipo == "estado":
                    self.estado.configure(text=dato)
                elif tipo == "barra":
                    self.barra.set(dato)
                elif tipo == "lista":
                    self._refrescar(dato)
                elif tipo == "modelo":
                    self._actualizar_modelo()
                elif tipo == "fin":
                    self._actualizar_modelo()
                    self.estado.configure(text=dato)
                    self.trabajando = False
                    self.btn_generar.configure(state="normal")
                    self.btn_cancelar.pack_forget()
                    if "Terminado" in dato:
                        self.barra.set(1)
        except queue.Empty:
            pass
        self.after(100, self._procesar_cola)


if __name__ == "__main__":
    App().mainloop()
