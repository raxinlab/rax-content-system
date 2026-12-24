"""Formats and series: ideas from videos that work across many channels, not from one channel.

Status: exercise. Raymond writes `esqueleto` (exercise 1 in docs/diseno/0.11.0.md). The rest of
the module (fixed words, grouping, ordering, series) comes in later steps of the same design.

Why a separate tokenizer: signals.tokens() drops stop words ("en", "de", "la"), which is right
for relevance but wrong here, because "100 días EN minecraft" or "la matemática detrás DE x"
are part of the format itself.
"""
from __future__ import annotations

import re
import unicodedata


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
    raise NotImplementedError("Ejercicio 1: escribe esqueleto() (docs/diseno/0.11.0.md)")
