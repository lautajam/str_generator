# Transcriptor SRT

App de escritorio para Windows que genera subtítulos `.srt` a partir de videos o audios y, si quieres,
los traduce. Todo se procesa en tu PC: solo necesita internet la primera vez que usas cada modelo.

## Uso

1. Haz doble clic en `Transcriptor.bat` (la primera vez crea el entorno e instala las dependencias).
2. Arrastra videos, audios o archivos `.srt` a la ventana, o usa «Agregar archivos».
3. Elige el modelo, el idioma original y, si quieres, el idioma al que traducir.
4. Pulsa «Iniciar». Los `.srt` se guardan junto a cada archivo: `video.srt` y, si traduces, `video.es.srt`.

Un `.srt` que agregues se traduce conservando los tiempos. En ese caso hay que elegir el idioma original a mano.

Desde la consola: `.venv\Scripts\python -m transcriptor`.

## Generar el .exe

Ejecuta `construir.bat`. Crea `dist\Transcriptor\Transcriptor.exe` (con sus librerías al lado: hay que mover o copiar
la carpeta `Transcriptor` entera, no solo el `.exe`). La receta está en `Transcriptor.spec`.

Instalación en este equipo: la carpeta `Transcriptor` se copió a `%LOCALAPPDATA%\Programs\Transcriptor` (la ruta estándar
para programas de un solo usuario, sin administrador) y el acceso directo del Escritorio apunta a ese `.exe`. Para
actualizar, vuelve a generar el `.exe` y copia encima el contenido de `dist\Transcriptor`. Para desinstalar, borra esa
carpeta, `%LOCALAPPDATA%\Transcriptor` y el acceso directo. El icono se regenera con `recursos\generar_icono.ps1`.

El `.exe` guarda los modelos y los ajustes en `%LOCALAPPDATA%\Transcriptor\` (`modelos\` y `datos\`), no junto al programa.
Para comprobar un `.exe` nuevo sin abrir la ventana: `Transcriptor.exe --probar audio.wav` transcribe y traduce el audio
y deja `PRUEBA OK` o `PRUEBA FALLO` en `%LOCALAPPDATA%\Transcriptor\datos\transcriptor.log`.

## Estructura

```
transcriptor/
├── Transcriptor.bat        lanzador desde el código (doble clic)
├── construir.bat           genera el .exe (receta en Transcriptor.spec, entrada en iniciar.py)
├── requirements.txt        dependencias, con versiones fijadas donde hace falta
├── requirements-dev.txt    lo anterior + PyInstaller
├── transcriptor/           el paquete
│   ├── __main__.py         punto de entrada
│   ├── rutas.py            carpetas del proyecto (modelos, datos)
│   ├── ajustes.py          ajustes recordados entre sesiones
│   ├── core/               lógica, sin dependencias de la interfaz
│   │   ├── idiomas.py      idiomas disponibles y códigos de NLLB
│   │   ├── srt.py          leer y escribir SRT
│   │   ├── descargas.py    descarga de modelos desde Hugging Face
│   │   ├── transcripcion.py  faster-whisper
│   │   ├── traduccion.py   NLLB-200
│   │   └── proceso.py      orquesta todo y avisa del avance con eventos
│   └── ui/                 interfaz (customtkinter)
│       ├── ventana.py      ventana principal
│       ├── tema.py         colores y textos fijos
│       └── formato.py      tamaños, duraciones e iconos
├── tests/                  pruebas con unittest
├── modelos/                modelos descargados (no se versiona)
└── datos/                  ajustes y log (no se versiona)
```

`core/` no importa nada de `ui/`: `proceso.procesar` avisa de su avance llamando a una función `emitir(tipo, dato)`,
y la ventana la conecta a una cola. Así la lógica se puede probar y reutilizar sin abrir ninguna ventana.

## Pruebas

```
.venv\Scripts\python -m unittest discover tests
```

## Notas

- `av` está fijado en 16.1.0 porque la 19.x es incompatible con `faster-whisper` 1.2.1 y falla al decodificar.
- Sin GPU, el modelo `medium` transcribe a una velocidad parecida a la duración del video; `small` es bastante más rápido.
- Los modelos se descargan con `urllib` (`core/descargas.py`) porque el descargador de `huggingface_hub` se quedaba colgado en este equipo.
