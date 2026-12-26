import tempfile
import unittest
from collections import namedtuple
from pathlib import Path

from transcriptor.core import srt

Seg = namedtuple("Seg", "start end text")


class FormatearTiempo(unittest.TestCase):
    def test_cero(self):
        self.assertEqual(srt.formatear_tiempo(0), "00:00:00,000")

    def test_horas_minutos_y_milisegundos(self):
        self.assertEqual(srt.formatear_tiempo(3661.5), "01:01:01,500")

    def test_redondeo_que_sube_de_minuto(self):
        self.assertEqual(srt.formatear_tiempo(59.9996), "00:01:00,000")


class EscribirYLeer(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_escribe_numerado_y_omite_segmentos_vacios(self):
        ruta = self.dir / "a.srt"
        n = srt.escribir_srt([Seg(0, 1, " Hola "), Seg(1, 2, "   "), Seg(2, 3.5, "Adiós")], ruta)
        self.assertEqual(n, 2)
        self.assertEqual(ruta.read_text(encoding="utf-8"),
                         "1\n00:00:00,000 --> 00:00:01,000\nHola\n\n"
                         "2\n00:00:02,000 --> 00:00:03,500\nAdiós\n\n")

    def test_ida_y_vuelta(self):
        ruta = self.dir / "a.srt"
        srt.escribir_srt([Seg(0, 1, "Uno"), Seg(1, 2, "Dos")], ruta)
        self.assertEqual(srt.leer_srt(ruta), [("00:00:00,000 --> 00:00:01,000", "Uno"),
                                              ("00:00:01,000 --> 00:00:02,000", "Dos")])

    def test_une_las_lineas_de_un_subtitulo(self):
        ruta = self.dir / "a.srt"
        ruta.write_text("1\n00:00:00,000 --> 00:00:02,000\nprimera\nsegunda\n\n", encoding="utf-8")
        self.assertEqual(srt.leer_srt(ruta), [("00:00:00,000 --> 00:00:02,000", "primera segunda")])

    def test_acepta_bom_y_saltos_windows(self):
        ruta = self.dir / "a.srt"
        ruta.write_bytes("\ufeff1\r\n00:00:00,000 --> 00:00:01,000\r\nHola\r\n\r\n".encode("utf-8"))
        self.assertEqual(srt.leer_srt(ruta), [("00:00:00,000 --> 00:00:01,000", "Hola")])

    def test_acepta_codificacion_cp1252(self):
        ruta = self.dir / "a.srt"
        ruta.write_bytes("1\n00:00:00,000 --> 00:00:01,000\ncanción\n\n".encode("cp1252"))
        self.assertEqual(srt.leer_srt(ruta)[0][1], "canción")

    def test_ignora_bloques_sin_tiempos_o_sin_texto(self):
        ruta = self.dir / "a.srt"
        ruta.write_text("basura\n\n2\n00:00:00,000 --> 00:00:01,000\n\n\n"
                        "3\n00:00:01,000 --> 00:00:02,000\nok\n", encoding="utf-8")
        self.assertEqual(srt.leer_srt(ruta), [("00:00:01,000 --> 00:00:02,000", "ok")])

    def test_escribir_srt_textos_renumera(self):
        ruta = self.dir / "a.srt"
        srt.escribir_srt_textos([("00:00:00,000 --> 00:00:01,000", "Hola")], ruta)
        self.assertEqual(ruta.read_text(encoding="utf-8"), "1\n00:00:00,000 --> 00:00:01,000\nHola\n\n")


class RutaTraducida(unittest.TestCase):
    def test_agrega_el_idioma(self):
        self.assertEqual(srt.ruta_traducida(Path("v.srt"), "es"), Path("v.es.srt"))

    def test_reemplaza_un_sufijo_de_idioma_previo(self):
        self.assertEqual(srt.ruta_traducida(Path("v.en.srt"), "es"), Path("v.es.srt"))

    def test_no_confunde_un_punto_del_nombre_con_un_idioma(self):
        self.assertEqual(srt.ruta_traducida(Path("mi.video.srt"), "es"), Path("mi.video.es.srt"))


if __name__ == "__main__":
    unittest.main()
