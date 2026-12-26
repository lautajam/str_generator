"""Ventana principal."""
import os
import queue
import threading
import time
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
from tkinterdnd2 import DND_FILES, TkinterDnD

from .. import ajustes
from ..core import idiomas, proceso, transcripcion, traduccion
from ..rutas import RECURSOS
from .formato import abreviar, duracion, icono, tamano
from .tema import AMBAR, AZUL, BORDE, CHIPS, FILA, NOTAS_MODELO, ROJO, SUAVE, TARJETA, TEXTO, VERDE

ICONO = RECURSOS / "icono.ico"


class App(ctk.CTk, TkinterDnD.DnDWrapper):
    def __init__(self):
        super().__init__()
        self.TkdndVersion = TkinterDnD._require(self)
        ctk.set_appearance_mode("system")
        self.title("Transcriptor SRT")
        self.geometry("800x780")
        self.minsize(720, 700)
        if ICONO.exists():
            # customtkinter pone su propio icono unos ms después de abrir la ventana.
            self.after(250, lambda: self.iconbitmap(str(ICONO)))

        self.archivos: list[Path] = []
        self.estados: dict[Path, str] = {}
        self.cola = queue.Queue()
        self.cancelar = threading.Event()
        self.trabajando = False
        self.fase = None  # "descarga" | "proceso" | None
        self.t_proceso = 0.0
        self.ultima_carpeta: Path | None = None

        self._construir()
        self._aplicar_ajustes()
        self._refrescar()
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self.after(100, self._procesar_cola)

    # --- interfaz ---
    def _construir(self):
        f = self.fuentes = {
            "titulo": ctk.CTkFont(family="Segoe UI", size=24, weight="bold"),
            "sub": ctk.CTkFont(family="Segoe UI", size=13),
            "h": ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            "normal": ctk.CTkFont(family="Segoe UI", size=13),
            "chico": ctk.CTkFont(family="Segoe UI", size=11),
        }
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Cabecera
        cab = ctk.CTkFrame(self, fg_color="transparent")
        cab.grid(row=0, column=0, padx=20, pady=(18, 6), sticky="ew")
        ctk.CTkLabel(cab, text="Transcriptor SRT", font=f["titulo"], anchor="w").pack(anchor="w")
        ctk.CTkLabel(cab, text="Genera y traduce subtítulos de tus videos. Todo se procesa en tu PC.",
                     font=f["sub"], text_color=SUAVE, anchor="w").pack(anchor="w")

        # Zona de arrastre
        self.zona = ctk.CTkFrame(self, corner_radius=14, border_width=2, border_color=BORDE, fg_color=TARJETA)
        self.zona.grid(row=1, column=0, padx=20, pady=8, sticky="ew")
        ctk.CTkLabel(self.zona, text="⬆", font=ctk.CTkFont(size=30), text_color=AZUL, width=60).pack(side="left", padx=(14, 0), pady=14)
        textos = ctk.CTkFrame(self.zona, fg_color="transparent")
        textos.pack(side="left", pady=12)
        ctk.CTkLabel(textos, text="Arrastra aquí tus videos, audios o archivos .srt", font=f["h"], anchor="w").pack(anchor="w")
        ctk.CTkLabel(textos, text="Un .srt se traduce conservando los tiempos.", font=f["chico"],
                     text_color=SUAVE, anchor="w").pack(anchor="w")
        ctk.CTkButton(self.zona, text="Agregar archivos", width=150, height=34, command=self._elegir).pack(side="right", padx=16)

        # Lista de archivos
        tarjeta = ctk.CTkFrame(self, corner_radius=14, fg_color=TARJETA)
        tarjeta.grid(row=2, column=0, padx=20, pady=8, sticky="nsew")
        tarjeta.grid_columnconfigure(0, weight=1)
        tarjeta.grid_rowconfigure(1, weight=1)
        encabezado = ctk.CTkFrame(tarjeta, fg_color="transparent")
        encabezado.grid(row=0, column=0, padx=16, pady=(12, 4), sticky="ew")
        self.titulo_lista = ctk.CTkLabel(encabezado, text="Archivos", font=f["h"])
        self.titulo_lista.pack(side="left")
        self.btn_limpiar = ctk.CTkButton(encabezado, text="Limpiar lista", width=100, height=26, font=f["chico"],
                                         fg_color="transparent", border_width=1, text_color=TEXTO,
                                         hover_color=("gray85", "gray25"), command=self._limpiar)
        self.btn_limpiar.pack(side="right")
        self.lista = ctk.CTkScrollableFrame(tarjeta, fg_color="transparent")
        self.lista.grid(row=1, column=0, padx=8, pady=(0, 8), sticky="nsew")

        # Ajustes
        aj = ctk.CTkFrame(self, corner_radius=14, fg_color=TARJETA)
        aj.grid(row=3, column=0, padx=20, pady=8, sticky="ew")
        for c in range(3):
            aj.grid_columnconfigure(c, weight=1, uniform="ajustes")

        def columna(c, titulo, menu, nota):
            ctk.CTkLabel(aj, text=titulo, font=f["chico"], text_color=SUAVE, anchor="w").grid(
                row=0, column=c, padx=16, pady=(12, 2), sticky="w")
            menu.grid(row=1, column=c, padx=16, sticky="ew")
            nota.grid(row=2, column=c, padx=16, pady=(4, 12), sticky="w")

        def nota_ajuste():
            return ctk.CTkLabel(aj, text="", font=f["chico"], anchor="w", justify="left", wraplength=190)

        self.modelo = ctk.CTkOptionMenu(aj, values=transcripcion.MODELOS, command=self._cambio_modelo)
        self.modelo.set("small")
        self.estado_modelo = nota_ajuste()
        columna(0, "Modelo", self.modelo, self.estado_modelo)

        self.idioma = ctk.CTkOptionMenu(aj, values=list(idiomas.IDIOMAS), command=lambda _: self._guardar_ajustes())
        nota_idioma = nota_ajuste()
        nota_idioma.configure(text="En un .srt hay que elegirlo a mano.", text_color=SUAVE)
        columna(1, "Idioma original", self.idioma, nota_idioma)

        self.destino = ctk.CTkOptionMenu(aj, values=list(idiomas.IDIOMAS_DESTINO), command=self._cambio_destino)
        self.estado_traductor = nota_ajuste()
        columna(2, "Traducir a", self.destino, self.estado_traductor)

        # Pie: progreso, estado y botones
        pie = ctk.CTkFrame(self, corner_radius=14, fg_color=TARJETA)
        pie.grid(row=4, column=0, padx=20, pady=(8, 20), sticky="ew")
        pie.grid_columnconfigure(0, weight=1)
        fila = ctk.CTkFrame(pie, fg_color="transparent")
        fila.grid(row=0, column=0, padx=16, pady=(14, 0), sticky="ew")
        fila.grid_columnconfigure(0, weight=1)
        self.barra = ctk.CTkProgressBar(fila, height=10)
        self.barra.set(0)
        self.barra.grid(row=0, column=0, sticky="ew")
        self.pct = ctk.CTkLabel(fila, text="0%", width=48, anchor="e", font=f["h"])
        self.pct.grid(row=0, column=1, padx=(10, 0))
        self.estado = ctk.CTkLabel(pie, text="Listo para empezar.", anchor="w", justify="left",
                                   font=f["normal"], text_color=TEXTO)
        self.estado.grid(row=1, column=0, padx=16, pady=(8, 0), sticky="ew")
        self.eta = ctk.CTkLabel(pie, text="", anchor="w", font=f["chico"], text_color=SUAVE)
        self.eta.grid(row=2, column=0, padx=16, sticky="ew")
        botones = ctk.CTkFrame(pie, fg_color="transparent")
        botones.grid(row=3, column=0, padx=16, pady=(8, 14), sticky="ew")
        self.btn_carpeta = ctk.CTkButton(botones, text="📂 Abrir carpeta", width=130, height=38, fg_color="transparent",
                                         border_width=1, text_color=TEXTO, hover_color=("gray85", "gray25"),
                                         command=self._abrir_carpeta)
        self.btn_generar = ctk.CTkButton(botones, text="Iniciar", width=150, height=38, font=f["h"], command=self._iniciar)
        self.btn_generar.pack(side="right")
        self.btn_cancelar = ctk.CTkButton(botones, text="Cancelar", width=100, height=38, fg_color=ROJO,
                                          hover_color="#b53636", command=self.cancelar.set)
        pie.bind("<Configure>", lambda e: self.estado.configure(wraplength=max(200, e.width - 32)))

        self._registrar_drop(self.zona)
        self._registrar_drop(tarjeta)

    # --- arrastrar y soltar ---
    def _registrar_drop(self, widget):
        try:
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind("<<Drop>>", self._al_soltar)
            widget.dnd_bind("<<DropEnter>>", self._entra_drop)
            widget.dnd_bind("<<DropLeave>>", self._sale_drop)
        except Exception:
            pass
        for hijo in widget.winfo_children():
            self._registrar_drop(hijo)

    def _entra_drop(self, evento):
        self.zona.configure(border_color=AZUL)
        return evento.action

    def _sale_drop(self, evento):
        self.zona.configure(border_color=BORDE)
        return evento.action

    def _al_soltar(self, evento):
        self.zona.configure(border_color=BORDE)
        self._agregar(self.tk.splitlist(evento.data))
        return evento.action

    # --- ajustes ---
    def _aplicar_ajustes(self):
        datos = ajustes.cargar()
        for menu, clave, valores in ((self.modelo, "modelo", transcripcion.MODELOS),
                                     (self.idioma, "idioma", idiomas.IDIOMAS),
                                     (self.destino, "destino", idiomas.IDIOMAS_DESTINO)):
            if datos.get(clave) in valores:
                menu.set(datos[clave])
        self._actualizar_modelo()
        self._actualizar_traductor()

    def _guardar_ajustes(self):
        ajustes.guardar({"modelo": self.modelo.get(), "idioma": self.idioma.get(), "destino": self.destino.get()})

    def _cambio_modelo(self, _):
        self._actualizar_modelo()
        self._guardar_ajustes()

    def _cambio_destino(self, _):
        self._actualizar_traductor()
        self._guardar_ajustes()

    def _actualizar_modelo(self):
        nombre = self.modelo.get()
        nota = NOTAS_MODELO[nombre]
        if transcripcion.modelo_descargado(nombre):
            self.estado_modelo.configure(text=f"✔ Descargado · {nota}", text_color=VERDE)
        else:
            mb = transcripcion.TAMANOS_MB[nombre]
            peso = f"{mb / 1000:.1f} GB" if mb >= 1000 else f"{mb} MB"
            self.estado_modelo.configure(text=f"⬇ Sin descargar (~{peso}) · {nota}", text_color=AMBAR)

    def _actualizar_traductor(self):
        if idiomas.IDIOMAS_DESTINO[self.destino.get()] is None:
            self.estado_traductor.configure(text="No se traducirá.", text_color=SUAVE)
        elif traduccion.traductor_descargado():
            self.estado_traductor.configure(text="✔ Traductor descargado", text_color=VERDE)
        else:
            self.estado_traductor.configure(
                text=f"⬇ Traductor sin descargar (~{traduccion.TRADUCTOR_MB} MB)", text_color=AMBAR)

    # --- gestión de archivos ---
    def _agregar(self, rutas):
        if self.trabajando:
            self._mensaje("Espera a que termine la tarea actual para agregar más archivos.", AMBAR)
            return
        for r in rutas:
            p = Path(r)
            if p.suffix.lower() in proceso.ACEPTADOS and p not in self.archivos:
                self.archivos.append(p)
        self._refrescar()

    def _elegir(self):
        videos = " ".join(f"*{e}" for e in sorted(proceso.VIDEO_EXTS))
        self._agregar(filedialog.askopenfilenames(filetypes=[
            ("Videos, audios y .srt", f"{videos} *.srt"), ("Videos y audios", videos), ("Subtítulos .srt", "*.srt")]))

    def _limpiar(self):
        if not self.trabajando:
            self.archivos.clear()
            self.estados = {}
            self._refrescar()

    def _quitar(self, ruta):
        if not self.trabajando and ruta in self.archivos:
            self.archivos.remove(ruta)
            self.estados.pop(ruta, None)
            self._refrescar()

    def _refrescar(self, estados=None):
        if estados is not None:
            self.estados = estados
        f = self.fuentes
        for w in self.lista.winfo_children():
            w.destroy()
        n = len(self.archivos)
        self.titulo_lista.configure(text=f"Archivos ({n})" if n else "Archivos")
        self.btn_limpiar.configure(state="normal" if n and not self.trabajando else "disabled")
        if not n:
            vacio = ctk.CTkLabel(self.lista, text="Todavía no agregaste archivos.", font=f["normal"], text_color=SUAVE)
            vacio.pack(pady=28)
            self._registrar_drop(vacio)
            return
        for p in self.archivos:
            texto, color = CHIPS[self.estados.get(p)]
            fila = ctk.CTkFrame(self.lista, corner_radius=10, fg_color=FILA)
            fila.pack(fill="x", padx=6, pady=3)
            fila.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(fila, text=icono(p), font=ctk.CTkFont(size=18), width=36).grid(row=0, column=0, padx=(8, 0), pady=8)
            ctk.CTkLabel(fila, text=abreviar(p.name), anchor="w", font=f["normal"], width=10).grid(row=0, column=1, padx=6, sticky="ew")
            ctk.CTkLabel(fila, text=tamano(p), anchor="e", font=f["chico"], text_color=SUAVE, width=64).grid(row=0, column=2)
            ctk.CTkLabel(fila, text=texto, font=f["chico"], fg_color=color, text_color="white", corner_radius=10,
                         width=84, height=22).grid(row=0, column=3, padx=8)
            ctk.CTkButton(fila, text="✕", width=28, height=28, fg_color="transparent", text_color=SUAVE,
                          hover_color=("gray80", "gray30"), command=lambda p=p: self._quitar(p),
                          state="disabled" if self.trabajando else "normal").grid(row=0, column=4, padx=(0, 8))
            self._registrar_drop(fila)

    # --- estado y progreso ---
    def _mensaje(self, texto, color=TEXTO):
        self.estado.configure(text=texto, text_color=color)

    def _progreso(self, f):
        self.barra.set(f)
        self.pct.configure(text=f"{int(f * 100)}%")
        if self.fase == "proceso" and f >= 0.01:
            t = time.time() - self.t_proceso
            self.eta.configure(text=f"Transcurrido {duracion(t)} · quedan ~{duracion(t * (1 - f) / f)} (estimado)")

    def _abrir_carpeta(self):
        if self.ultima_carpeta:
            os.startfile(self.ultima_carpeta)

    def _cerrar(self):
        if self.trabajando and not messagebox.askyesno(
                "Hay una tarea en curso",
                "Si cierras ahora se pierde el avance de lo que se está procesando.\n\n¿Cerrar de todos modos?"):
            return
        self._guardar_ajustes()
        self.destroy()

    # --- procesamiento ---
    def _iniciar(self):
        if self.trabajando:
            return
        if not self.archivos:
            self._mensaje("Agrega al menos un archivo para empezar.", AMBAR)
            return
        self.trabajando = True
        self.cancelar.clear()
        self.fase = None
        self.ultima_carpeta = self.archivos[0].parent
        self.estados = {}
        self.barra.set(0)
        self.pct.configure(text="0%")
        self.eta.configure(text="")
        self._mensaje("Preparando…")
        self.btn_carpeta.pack_forget()
        self.btn_generar.configure(state="disabled", text="Procesando…")
        self.btn_cancelar.pack(side="right", padx=(0, 8))
        self._refrescar()
        args = (list(self.archivos), self.modelo.get(), idiomas.IDIOMAS[self.idioma.get()],
                idiomas.IDIOMAS_DESTINO[self.destino.get()],
                lambda tipo, dato: self.cola.put((tipo, dato)), self.cancelar.is_set)
        threading.Thread(target=proceso.procesar, args=args, daemon=True).start()

    def _procesar_cola(self):
        try:
            while True:
                tipo, dato = self.cola.get_nowait()
                if tipo == "estado":
                    self._mensaje(dato)
                elif tipo == "barra":
                    self._progreso(dato)
                elif tipo == "fase":
                    self.fase = dato
                    self.eta.configure(text="")
                    if dato == "proceso":
                        self.t_proceso = time.time()
                elif tipo == "lista":
                    self._refrescar(dato)
                elif tipo == "modelo":
                    self._actualizar_modelo()
                    self._actualizar_traductor()
                elif tipo == "fin":
                    self._terminar(dato)
        except queue.Empty:
            pass
        self.after(100, self._procesar_cola)

    def _terminar(self, mensaje):
        terminado = mensaje.startswith("Terminado")
        con_errores = "errores" in mensaje or mensaje.startswith("Error")
        self._actualizar_modelo()
        self._actualizar_traductor()
        self._mensaje(mensaje, ROJO if con_errores else VERDE if terminado else AMBAR)
        if terminado:
            self._progreso(1)
            if self.fase == "proceso":
                self.eta.configure(text=f"Tiempo total: {duracion(time.time() - self.t_proceso)}")
            self.btn_carpeta.pack(side="left")
        else:
            self.eta.configure(text="")
        self.trabajando = False
        self.fase = None
        self.btn_generar.configure(state="normal", text="Iniciar")
        self.btn_cancelar.pack_forget()
        self._refrescar()
