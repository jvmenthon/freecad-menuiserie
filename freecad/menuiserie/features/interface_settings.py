# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réglages de l'atelier lus au moment de l'usage (ADR 0069).

Les réglages d'interface (pas de rotation, panneau « Structure », dossier d'export) n'écrivent
rien dans un document : ils sont relus à chaque usage, donc un changement agit aussitôt. Le
préfixe des repères, lui, est copié dans les pièces numérotées (il n'est lu qu'à la numérotation).
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

import FreeCAD as App

from freecad.menuiserie.core.cutlist import DEFAULT_MARK_PREFIX
from freecad.menuiserie.core.repeat import DEFAULT_COPY_DISTANCE_MM
from freecad.menuiserie.features import settings as config
from freecad.menuiserie.kit.config.folder import absolute_path

__all__ = [
    "CSV_FORMAT_KEY",
    "EDGE_VIEW_KEY",
    "STRUCTURE_CLOSED_KEY",
    "copy_distance",
    "export_folder",
    "handle_step",
    "mark_prefix",
    "remember_csv_format",
    "remember_edge_view",
    "remember_structure_closed",
    "rotation_step",
    "stored_csv_format",
    "stored_edge_view",
    "structure_auto_open",
    "structure_closed_by_user",
]

# Choix mémorisés par l'interface (hors du catalogue des réglages : aucun écran de préférences).
STRUCTURE_CLOSED_KEY: Final = "StructureClosedByUser"  # panneau « Structure » fermé (ADR 0046)
EDGE_VIEW_KEY: Final = "EdgeFinishView"  # dessin préféré de la finition des chants
CSV_FORMAT_KEY: Final = "CutListCsvFormat"  # dernier format de CSV choisi


def rotation_step() -> float:
    """Pas de l'aimant d'angle d'une rotation à la souris (degrés)."""
    return float(config.settings().value(config.ROTATION_STEP))


def handle_step() -> float:
    """Pas (mm) d'une cote tirée à la souris, hors aimantation (jv, 2026-11-29)."""
    return float(config.settings().value(config.HANDLE_STEP))


def copy_distance() -> float:
    """Distance (mm) de la copie proposée à l'ouverture de « Répéter » (jv, 2026-12-04) ; celle
    par défaut si les préférences sont illisibles (un confort ne doit pas empêcher d'ouvrir le
    panneau ; une valeur hors bornes est déjà ramenée au défaut par le catalogue)."""
    try:
        return float(config.settings().value(config.COPY_DISTANCE))
    except (TypeError, ValueError, RuntimeError):
        return DEFAULT_COPY_DISTANCE_MM


def structure_auto_open() -> bool:
    """Vrai si le panneau « Structure » s'ouvre seul à l'activation de l'atelier."""
    return bool(config.settings().value(config.STRUCTURE_AUTO_OPEN))


def export_folder() -> Path | None:
    """Dossier proposé pour exporter la liste de débit ; ``None`` (dossier du document) s'il est
    vide ou n'est pas un chemin absolu."""
    return absolute_path(str(config.settings().value(config.CUTLIST_EXPORT_FOLDER)))


def mark_prefix() -> str:
    """Préfixe des repères attribués par la numérotation automatique : « M » si le réglage est
    vide."""
    return str(config.settings().value(config.MARK_PREFIX)).strip() or DEFAULT_MARK_PREFIX


def structure_closed_by_user() -> bool:
    """Vrai si l'utilisateur a fermé le panneau « Structure » (il ne s'ouvre plus seul)."""
    return bool(App.ParamGet(config.PARAM_PATH).GetBool(STRUCTURE_CLOSED_KEY, False))


def remember_structure_closed(closed: bool) -> None:
    """Mémorise que l'utilisateur a fermé le panneau (``True``) ou l'a rouvert (``False``)."""
    App.ParamGet(config.PARAM_PATH).SetBool(STRUCTURE_CLOSED_KEY, closed)


def stored_edge_view(default: str) -> str:
    """Dessin mémorisé de la finition des chants, ``default`` s'il n'y en a pas (la valeur n'est
    pas validée ici : l'interface connaît les dessins possibles)."""
    return str(App.ParamGet(config.PARAM_PATH).GetString(EDGE_VIEW_KEY, default))


def remember_edge_view(view: str) -> None:
    """Mémorise le dessin choisi pour la finition des chants."""
    App.ParamGet(config.PARAM_PATH).SetString(EDGE_VIEW_KEY, view)


def stored_csv_format() -> str:
    """Nom du dernier format de CSV choisi, vide s'il n'y en a pas."""
    return str(App.ParamGet(config.PARAM_PATH).GetString(CSV_FORMAT_KEY, ""))


def remember_csv_format(name: str) -> None:
    """Mémorise le format de CSV choisi."""
    App.ParamGet(config.PARAM_PATH).SetString(CSV_FORMAT_KEY, name)
