# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cadrage de la vue 3D après la création d'une pièce ou d'un ensemble, et caméra tournée face à
la face usinée d'une pièce (:func:`face_camera`, retour de jv du 2026-12-10).

FreeCAD recadre parfois la vue de façon imprévisible quand un objet apparaît (zoom excessif sur
un objet encore vide, déplacement). Une fois la création faite, toute la vue est recadrée sur le
contenu du document pour inclure la nouvelle pièce, sans changer l'orientation de la caméra ;
le recadrage est refait à la fin de la boucle d'événements (celui de FreeCAD peut être différé).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager, suppress
from typing import TYPE_CHECKING, Any

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore

from freecad.menuiserie.core.machining import Face, face_frame

if TYPE_CHECKING:  # annotations seules : le module se charge sans features/ (test_scene_graph)
    from freecad.menuiserie.features.freecad_types import DocumentObject

__all__ = ["document_view", "face_camera", "frame_view", "scene_graph"]

_UNIT: tuple[Any, ...] = (App.Vector(1, 0, 0), App.Vector(0, 1, 0), App.Vector(0, 0, 1))


def _view_3d() -> Any | None:
    """Vue 3D active, ``None`` s'il n'y en a pas (feuille de calcul, page d'accueil…)."""
    view = Gui.activeView()
    return view if view is not None and hasattr(view, "fitAll") else None


def document_view(document_name: str) -> Any | None:
    """Vue active du document ``document_name`` (ADR 0082 : pas forcément le document actif),
    ``None`` sans interface ou si le document est fermé (FreeCAD lève ``NameError`` « Unknown
    document », ``RuntimeError`` ou ``KeyError``)."""
    try:
        gui_document = Gui.getDocument(document_name)
        return None if gui_document is None else gui_document.ActiveView
    except (AttributeError, ReferenceError, RuntimeError, KeyError, NameError):
        return None


def scene_graph(document_name: str) -> Any | None:
    """Racine Coin de la vue 3D active du document, ``None`` sans vue 3D (document fermé, vue
    sans graphe de scène comme une feuille de calcul). Seule lecture de la scène pour les
    surcouches (J10)."""
    view = document_view(document_name)
    if view is None or not hasattr(view, "getSceneGraph"):
        return None
    try:
        return view.getSceneGraph()
    except (AttributeError, RuntimeError):
        return None


def _fit(view: Any) -> None:
    with suppress(AttributeError, RuntimeError, ReferenceError):  # vue fermée entre-temps
        view.fitAll()


@contextmanager
def frame_view() -> Iterator[None]:
    """Recadre la vue active sur tout son contenu à la sortie (orientation conservée)."""
    view = _view_3d()
    try:
        yield
    finally:
        if view is not None:
            _fit(view)
            QtCore.QTimer.singleShot(0, lambda: _fit(view))


def face_rotation(face: Face) -> Any:
    """Orientation de caméra (repère de la pièce) qui regarde ``face`` de l'extérieur : l'axe v
    de la face vers le haut de l'écran, l'axe u vers la droite."""
    frame = face_frame(face)
    look = _UNIT[frame.normal] * frame.outward  # axe Z de la caméra : vers l'observateur
    up = _UNIT[frame.v]
    right = up.cross(look)
    return App.Rotation(right, up, look, "ZYX")


def face_camera(part: DocumentObject, face: Face) -> bool:
    """Vue 3D du document de ``part`` tournée face à ``face`` de la pièce (``Placement`` global
    compris), puis recadrée ; sans effet sans vue 3D. Vrai si la caméra a tourné."""
    try:
        view = document_view(part.Document.Name)
        if view is None or not hasattr(view, "setCameraOrientation"):
            return False
        rotation = part.getGlobalPlacement().Rotation.multiply(face_rotation(face))
        view.setCameraOrientation(rotation)
    except (AttributeError, ReferenceError, RuntimeError):  # vue ou pièce disparue
        return False
    _fit(view)
    return True
