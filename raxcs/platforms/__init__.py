"""Platforms as plug-ins. Each one says what it can import (real metrics) and how to prepare a publish.

To add a platform: write a module with a `Platform(...)` and add it to REGISTRY. A platform stays
"pendiente" until its importer has been checked against a real export: no column names are guessed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable


@dataclass
class Platform:
    name: str
    status: str                      # "lista" | "pendiente"
    notes: str
    importer: Callable | None = None  # path -> list[dict] rows with None for missing values
    limits: dict = field(default_factory=dict)


def _youtube_limits():
    from ..publish import LIMITS
    return dict(LIMITS)


def _youtube_importer(path):
    from ..analytics import load_studio_csv
    return load_studio_csv(path)


def _pending(name):
    def f(path):
        raise NotImplementedError(
            f"{name}: falta una exportación real para mapear sus columnas. Envíala y se agrega; no se adivinan.")
    return f


REGISTRY = {
    "youtube": Platform(
        "youtube", "lista",
        "Métricas desde la exportación CSV de YouTube Studio; paquete de subida para videos largos y Shorts, "
        "y render vertical de los Shorts. La API de YouTube Analytics está en la hoja de ruta.",
        _youtube_importer, _youtube_limits()),
    "tiktok": Platform(
        "tiktok", "pendiente",
        "Mismos cortes verticales que los Shorts. Falta un archivo real de métricas para mapear sus columnas.",
        _pending("TikTok")),
    "instagram": Platform(
        "instagram", "pendiente",
        "Reels desde los mismos cortes verticales. Métricas desde una exportación real cuando la haya.",
        _pending("Instagram")),
    "twitch": Platform(
        "twitch", "pendiente",
        "Directos, más adelante. Falta un archivo real de métricas.",
        _pending("Twitch")),
    "kick": Platform(
        "kick", "pendiente", "Directos, más adelante. Falta un archivo real de métricas.", _pending("Kick")),
}
