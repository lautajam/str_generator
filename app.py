"""Transcriptor: app de escritorio para generar y traducir subtítulos SRT."""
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
        self.geometry("720x620")
        self.minsize(640, 520)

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
            self, text="Arrastra videos o archivos .srt aquí\no pulsa «Agregar archivos»",
            height=90, corner_radius=10, fg_color=("gray85", "gray20"),
        )
        zona.grid(row=0, column=0, padx=16, pady=(16, 8), sticky="ew")
        zona.drop_target_register(DND_FILES)
        zona.dnd_bind("<<Drop>>", self._al_soltar)

        self.lista = ctk.CTkTextbox(self, state="disabled")
        self.lista.grid(row=1, column=0, padx=16, pady=8, sticky="nsew")

        opciones = ctk.CTkFrame(self, fg_color="transparent")
        opciones.grid(row=2, column=0, padx=16, pady=4, sticky="ew")
        ctk.CTkLabel(opciones, text="Modelo:", width=95, anchor="w").pack(side="left")
        self.modelo = ctk.CTkOptionMenu(opciones, values=srt_core.MODELOS, width=110,
                                        command=lambda _: self._actualizar_modelo())
        self.modelo.set("small")
        self.modelo.pack(side="left", padx=(0, 6))
        self.estado_modelo = ctk.CTkLabel(opciones, text="", width=150, anchor="w")
        self.estado_modelo.pack(side="left", padx=(0, 10))
        self._actualizar_modelo()
        ctk.CTkLabel(opciones, text="Idioma original:").pack(side="left")
        self.idioma = ctk.CTkOptionMenu(opciones, values=list(srt_core.IDIOMAS), width=170)
        self.idioma.pack(side="left", padx=6)

        traduccion = ctk.CTkFrame(self, fg_color="transparent")
        traduccion.grid(row=3, column=0, padx=16, pady=4, sticky="ew")
        ctk.CTkLabel(traduccion, text="Traducir a:", width=95, anchor="w").pack(side="left")
        self.destino = ctk.CTkOptionMenu(traduccion, values=list(srt_core.IDIOMAS_DESTINO), width=110,
                                         command=lambda _: self._actualizar_traductor())
        self.destino.pack(side="left", padx=(0, 6))
        self.estado_traductor = ctk.CTkLabel(traduccion, text="", anchor="w")
        self.estado_traductor.pack(side="left")
        self._actualizar_traductor()

        ctk.CTkLabel(
            self, anchor="w", text_color="gray", justify="left",
            text="Se guardan junto a cada archivo: video.srt y, si traduces, video.es.srt.\n"
                 "En un .srt que agregues se traduce el texto y se conservan los tiempos.",
        ).grid(row=4, column=0, padx=16, pady=4, sticky="w")

        botones = ctk.CTkFrame(self, fg_color="transparent")
        botones.grid(row=5, column=0, padx=16, pady=4, sticky="ew")
        ctk.CTkButton(botones, text="Agregar archivos", command=self._elegir).pack(side="left")
        ctk.CTkButton(botones, text="Limpiar", fg_color="gray40", command=self._limpiar, width=80).pack(side="left", padx=8)
        self.btn_generar = ctk.CTkButton(botones, text="Iniciar", command=self._iniciar)
        self.btn_generar.pack(side="right")
        self.btn_cancelar = ctk.CTkButton(botones, text="Cancelar", fg_color="#a33", command=self.cancelar.set, width=80)

        self.barra = ctk.CTkProgressBar(self)
        self.barra.set(0)
        self.barra.grid(row=6, column=0, padx=16, pady=(8, 2), sticky="ew")
        self.estado = ctk.CTkLabel(self, text="Listo.", anchor="w", justify="left", wraplength=680)
        self.estado.grid(row=7, column=0, padx=16, pady=(0, 12), sticky="ew")

    def _actualizar_modelo(self):
        nombre = self.modelo.get()
        if srt_core.modelo_descargado(nombre):
            self.estado_modelo.configure(text="✔ descargado", text_color="#2e9e4f")
        else:
            mb = srt_core.TAMANOS_MB[nombre]
            peso = f"{mb / 1000:.1f} GB" if mb >= 1000 else f"{mb} MB"
            self.estado_modelo.configure(text=f"⬇ sin descargar (~{peso})", text_color="#d08a1e")

    def _actualizar_traductor(self):
        if srt_core.IDIOMAS_DESTINO[self.destino.get()] is None:
            self.estado_traductor.configure(text="")
        elif srt_core.traductor_descargado():
            self.estado_traductor.configure(text="✔ traductor descargado", text_color="#2e9e4f")
        else:
            self.estado_traductor.configure(
                text=f"⬇ traductor sin descargar (~{srt_core.TRADUCTOR_MB} MB)", text_color="#d08a1e")

    # --- gestión de archivos ---
    def _agregar(self, rutas):
        for r in rutas:
            p = Path(r)
            if p.suffix.lower() in srt_core.ACEPTADOS and p not in self.archivos:
                self.archivos.append(p)
        self._refrescar()

    def _al_soltar(self, evento):
        self._agregar(self.tk.splitlist(evento.data))

    def _elegir(self):
        videos = " ".join(f"*{e}" for e in sorted(srt_core.VIDEO_EXTS))
        self._agregar(filedialog.askopenfilenames(filetypes=[
            ("Videos, audios y .srt", f"{videos} *.srt"), ("Videos y audios", videos), ("Subtítulos .srt", "*.srt")]))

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
        args = (list(self.archivos), self.modelo.get(), srt_core.IDIOMAS[self.idioma.get()],
                srt_core.IDIOMAS_DESTINO[self.destino.get()])
        threading.Thread(target=self._trabajo, args=args, daemon=True).start()

    def _preparar(self, etiqueta, cargar):
        """Descarga/carga un modelo mostrando el progreso. Devuelve False si se canceló."""
        self.cola.put(("estado", f"Preparando {etiqueta}…"))

        def desc(hechos, tot):
            self.cola.put(("barra", hechos / tot))
            self.cola.put(("estado", f"Descargando {etiqueta}: {hechos / 1e6:.0f} / {tot / 1e6:.0f} MB"))

        try:
            cargar(desc, self.cancelar.is_set)
        except srt_core.Cancelado:
            self.cola.put(("barra", 0))
            return False
        self.cola.put(("barra", 0))
        self.cola.put(("modelo", None))
        return True

    def _procesar_archivo(self, i, total, archivo, modelo, idioma, destino):
        """Procesa un archivo. Devuelve True si quedó todo generado."""
        es_srt = archivo.suffix.lower() == ".srt"
        peso = 0.85 if (destino and not es_srt) else 1.0  # parte de la barra que ocupa la transcripción

        def barra(f):
            self.cola.put(("barra", (i + f) / total))

        if es_srt:
            if not destino:
                raise ValueError("elige a qué idioma traducir el .srt")
            if not idioma:
                raise ValueError("elige el idioma original del .srt (no se puede detectar)")
            if idioma == destino:
                raise ValueError("el .srt ya está en ese idioma")
            srt_origen, origen = archivo, idioma
        else:
            self.cola.put(("estado", f"({i + 1}/{total}) Transcribiendo {archivo.name}…"))
            srt_origen = archivo.with_suffix(".srt")
            n, origen = srt_core.generar_srt(archivo, modelo, idioma, srt_origen,
                                             lambda f: barra(f * peso), self.cancelar.is_set)
            if self.cancelar.is_set() or not n:
                return False

        if destino and destino != origen:
            self.cola.put(("estado", f"({i + 1}/{total}) Traduciendo {archivo.name} ({origen} → {destino})…"))
            n = srt_core.traducir_srt(srt_origen, srt_core.ruta_traducida(srt_origen, destino), origen, destino,
                                      lambda f: barra(peso + f * (1 - peso)), self.cancelar.is_set)
            return n > 0
        return True

    def _trabajo(self, archivos, modelo, idioma, destino):
        estados, errores = {}, []
        total = len(archivos)
        try:
            if any(a.suffix.lower() != ".srt" for a in archivos):
                if not self._preparar(f"modelo «{modelo}»", lambda p, c: srt_core.cargar_modelo(modelo, p, c)):
                    self.cola.put(("fin", "Descarga cancelada."))
                    return
            if destino:
                if not self._preparar("traductor", srt_core.cargar_traductor):
                    self.cola.put(("fin", "Descarga cancelada."))
                    return

            for i, archivo in enumerate(archivos):
                if self.cancelar.is_set():
                    break
                estados[archivo] = "⏳"
                self.cola.put(("lista", dict(estados)))
                try:
                    estados[archivo] = "✔" if self._procesar_archivo(i, total, archivo, modelo, idioma, destino) else "✖"
                except srt_core.Cancelado:
                    estados[archivo] = "✖"
                except Exception as e:  # un archivo con error no detiene la cola
                    estados[archivo] = "✖"
                    errores.append(f"{archivo.name}: {e}")
                self.cola.put(("lista", dict(estados)))

            if self.cancelar.is_set():
                msg = "Cancelado."
            elif errores:
                msg = "Terminado con errores:\n" + "\n".join(errores)
            else:
                msg = "Terminado. Los .srt están junto a cada archivo."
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
                    self._actualizar_traductor()
                elif tipo == "fin":
                    self._actualizar_modelo()
                    self._actualizar_traductor()
                    self.estado.configure(text=dato)
                    self.trabajando = False
                    self.btn_generar.configure(state="normal")
                    self.btn_cancelar.pack_forget()
                    if dato.startswith("Terminado"):
                        self.barra.set(1)
        except queue.Empty:
            pass
        self.after(100, self._procesar_cola)


if __name__ == "__main__":
    App().mainloop()
