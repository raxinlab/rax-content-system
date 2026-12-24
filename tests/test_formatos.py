"""Tests for exercise 1 (raxcs.formatos.esqueleto). Run: python -m unittest tests.test_formatos -v

They are skipped while esqueleto() still raises NotImplementedError, so the rest of the suite stays
green. Once you write the function, every case below must pass. Titles are invented examples.
"""
import unittest

from raxcs import formatos

CASES = [
    # (title, fixed words, expected skeleton)
    ("Construí una COMPUTADORA en Minecraft", {"construi", "en", "minecraft"}, "construi {x} en minecraft"),
    ("100 Días en Minecraft Hardcore", {"dias", "en", "minecraft"}, "{n} dias en minecraft {x}"),
    ("La matemática detrás de Tetris", {"la", "matematica", "detras", "de"}, "la matematica detras de {x}"),
    ("¿Cómo funciona la RAM? (Explicado)", {"como", "funciona", "la"}, "como funciona la {x}"),
    ("Python 3.14 en 10 minutos", {"en", "minutos"}, "{x} {n} en {n} minutos"),
    ("Todo variable aquí", set(), "{x}"),
    ("", set(), ""),
]


class TestEsqueleto(unittest.TestCase):
    def setUp(self):
        try:
            formatos.esqueleto("a", set())
        except NotImplementedError:
            self.skipTest("Ejercicio 1 sin escribir todavía")

    def test_cases(self):
        for title, fijas, want in CASES:
            with self.subTest(title=title):
                self.assertEqual(formatos.esqueleto(title, fijas), want)

    def test_fixed_words_keep_their_order(self):
        self.assertEqual(formatos.esqueleto("en minecraft en", {"en", "minecraft"}), "en minecraft en")


if __name__ == "__main__":
    unittest.main()
