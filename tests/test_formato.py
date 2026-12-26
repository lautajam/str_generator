import tempfile
import unittest
from pathlib import Path

from transcriptor.ui.formato import abreviar, duracion, icono, tamano


class Duracion(unittest.TestCase):
    def test_segundos(self):
        self.assertEqual(duracion(5), "5 s")

    def test_minutos(self):
        self.assertEqual(duracion(65), "1 min 05 s")

    def test_horas(self):
        self.assertEqual(duracion(3725), "1 h 02 min")


class Tamano(unittest.TestCase):
    def test_unidades(self):
        with tempfile.TemporaryDirectory() as d:
            chico = Path(d, "a.bin")
            chico.write_bytes(b"x" * 100)
            medio = Path(d, "b.bin")
            medio.write_bytes(b"x" * (3 << 20))
            self.assertEqual(tamano(chico), "1 KB")
            self.assertEqual(tamano(medio), "3 MB")

    def test_archivo_inexistente(self):
        self.assertEqual(tamano(Path("no_existe.mp4")), "")


class Abreviar(unittest.TestCase):
    def test_no_toca_nombres_cortos(self):
        self.assertEqual(abreviar("video.mp4"), "video.mp4")

    def test_acorta_por_el_medio_y_conserva_la_extension(self):
        largo = "entrevista_" + "x" * 80 + "_final.mp4"
        corto = abreviar(largo)
        self.assertEqual(len(corto), 56)
        self.assertTrue(corto.endswith("_final.mp4"))
        self.assertIn("…", corto)


class Icono(unittest.TestCase):
    def test_por_tipo(self):
        self.assertEqual(icono(Path("a.srt")), "📄")
        self.assertEqual(icono(Path("a.MP3")), "🎵")
        self.assertEqual(icono(Path("a.mp4")), "🎬")


if __name__ == "__main__":
    unittest.main()
