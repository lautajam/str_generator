"""Pruebas del orquestador que no necesitan modelos ni internet (solo archivos .srt con errores de uso)."""
import unittest
from pathlib import Path

from transcriptor.core import proceso


def nunca():
    return False


class ProcesarArchivoSrt(unittest.TestCase):
    def llamar(self, idioma, destino):
        return proceso.procesar_archivo(0, 1, Path("x.srt"), "small", idioma, destino, lambda *a: None, nunca)

    def test_exige_idioma_de_destino(self):
        with self.assertRaisesRegex(ValueError, "traducir"):
            self.llamar("en", None)

    def test_exige_idioma_original(self):
        with self.assertRaisesRegex(ValueError, "idioma original"):
            self.llamar(None, "es")

    def test_rechaza_mismo_idioma(self):
        with self.assertRaisesRegex(ValueError, "ya está"):
            self.llamar("es", "es")


class Procesar(unittest.TestCase):
    def correr(self, archivos, idioma, destino):
        eventos = []
        proceso.procesar(archivos, "small", idioma, destino, lambda t, d: eventos.append((t, d)), nunca)
        return eventos

    def test_un_error_se_informa_y_termina_con_fin(self):
        eventos = self.correr([Path("x.srt")], None, None)
        self.assertEqual(eventos[-1][0], "fin")
        self.assertIn("Terminado con errores", eventos[-1][1])
        self.assertIn("x.srt", eventos[-1][1])
        self.assertIn(("lista", {Path("x.srt"): "✖"}), eventos)

    def test_con_solo_srt_no_se_descarga_ningun_modelo(self):
        eventos = self.correr([Path("x.srt")], None, None)
        self.assertNotIn("descarga", [d for t, d in eventos if t == "fase"])

    def test_cancelado_desde_el_inicio(self):
        eventos = []
        proceso.procesar([Path("x.srt")], "small", None, None, lambda t, d: eventos.append((t, d)), lambda: True)
        self.assertEqual(eventos[-1], ("fin", "Cancelado."))


if __name__ == "__main__":
    unittest.main()
