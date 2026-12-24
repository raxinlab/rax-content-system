"""Formats and series: ideas from videos that work across many channels, not from one channel.

Status: `esqueleto` was exercise 1 (docs/diseno/0.11.0.md); Claude wrote it at Raymond's request,
with the why in comments. The rest of the module (fixed words, grouping, ordering, series) comes in
later steps of the same design.

Why a separate tokenizer: signals.tokens() drops stop words ("en", "de", "la"), which is right
for relevance but wrong here, because "100 días EN minecraft" or "la matemática detrás DE x"
are part of the format itself.
"""
from __future__ import annotations

import re
import unicodedata

NUMERO = r"[0-9]+(?:[.,][0-9]+)*"          # 100, 3.14, 1,000
PALABRA = re.compile(rf"[a-z0-9]+(?:[.,][0-9]+)*")


def esqueleto(titulo: str, fijas: set[str]) -> str:
    """Turn a title into its skeleton: fixed words stay, the rest becomes a placeholder.

    Rules (see docs/diseno/0.11.0.md, exercise 1):
      1. Lowercase the title and remove accents ("Construí" -> "construi").
      2. Split it into words with a regular expression; punctuation is dropped.
         A number, also "3.14" or "1,000", is one word.
      3. A number becomes "{n}".
      4. A word in `fijas` stays as it is.
      5. Any other word becomes "{x}".
      6. Two or more "{x}" in a row become a single "{x}" ("{n}" never merges).
      7. Join with single spaces. An empty title gives "".

    `fijas` comes already lowercase and without accents.

    Hints: signals.tokens() shows how to remove accents with unicodedata.
    A pattern such as r"[a-z0-9]+(?:[.,][0-9]+)*" finds words and numbers.
    """
    # 1. lowercase and drop accents: "Construí" -> "construi", the same way signals.tokens() does
    texto = unicodedata.normalize("NFKD", titulo.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    salida: list[str] = []
    # 2. words and numbers; "¿", "?", "(" and the rest of the punctuation simply don't match
    for palabra in PALABRA.findall(texto):
        if re.fullmatch(NUMERO, palabra):
            pieza = "{n}"                      # 3. numbers: "100 días" and "30 días" are the same format
        elif palabra in fijas:
            pieza = palabra                    # 4. a fixed word is the format itself
        else:
            pieza = "{x}"                      # 5. anything else is the variable part
        # 6. "una computadora" and "un procesador" both become one {x}, or the format would
        #    split by how many words the subject has. {n} never merges: "{n} en {n}" is information.
        if pieza == "{x}" and salida and salida[-1] == "{x}":
            continue
        salida.append(pieza)
    return " ".join(salida)                    # 7. "" when the title had no words
