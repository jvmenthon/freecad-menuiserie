# SPDX-License-Identifier: LGPL-2.1-or-later
"""Désigner la pièce ou l'ensemble d'une référence dans la vue 3D (spécification § 5 bis, § 7, lot
U-b2) : le bouton ⌖ d'une cote pose un observateur de sélection **seulement pendant la saisie**
(ADR 0007, § 3 : rien de permanent) ; le clic suivant désigne la cible.

- clic sur une face d'une pièce : la pièce (sa brute) et la face de sa boîte, par la normale lue
  dans le repère local de la pièce (jamais un numéro de face, ADR 0056) ;
- clic sur une autre partie d'une pièce : la pièce entière ;
- Alt + clic sur une pièce rangée dans un ensemble : l'ensemble ;
- sélection d'un ensemble (ou de son Std Part) dans l'arbre ou le panneau Structure : l'ensemble.

Le clic est lu ici ; les refus (ni pièce ni ensemble, boucle) sont ceux de l'API.
"""

from __future__ import annotations

from typing import Any

import FreeCAD as App
from PySide import QtCore, QtGui

from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.machining import Face, face_of_normal
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.furniture import furniture_of, is_furniture
from freecad.menuiserie.features.furniture_container import carried_furniture
from freecad.menuiserie.features.furniture_drag_state import furniture_placement
from freecad.menuiserie.features.machined_lookup import is_machined_part
from freecad.menuiserie.features.shaped_part import is_timber
from freecad.menuiserie.gui.pick_edge import resolve_element
from freecad.menuiserie.gui.selection_picker import SelectionPicker

__all__ = ["Picked", "ReferencePicker", "picked_reference"]

Picked = tuple[DocumentObject, Face | None]  # pièce brute ou ensemble, face locale (ou aucune)


def _alt_pressed() -> bool:
    return bool(QtGui.QApplication.keyboardModifiers() & QtCore.Qt.KeyboardModifier.AltModifier)


def _target_of(leaf: DocumentObject, *, whole_set: bool) -> DocumentObject | None:
    """Pièce brute ou ensemble que ``leaf`` désigne : un ensemble ou son Std Part, une pièce (brute
    ou usinée) ou, avec ``whole_set``, l'ensemble qui la contient ; ``None`` pour tout autre
    objet."""
    held = carried_furniture(leaf)
    if is_furniture(leaf) or held is not None:
        return leaf if held is None else held
    blank = leaf.Base if is_machined_part(leaf) else leaf
    if not is_timber(blank):
        return None
    return (furniture_of(blank) or blank) if whole_set else blank


def _rotation_of(target: DocumentObject) -> Any:
    """Rotation globale du repère local de ``target`` (pièce : son ``Placement`` global ;
    ensemble : celui de son Std Part)."""
    if is_furniture(target):
        return furniture_placement(target).Rotation
    return target.getGlobalPlacement().Rotation


def _face_of(leaf: DocumentObject, element: str, target: DocumentObject) -> Face | None:
    """Face de la boîte de ``target`` que la face ``element`` de ``leaf`` regarde (normale lue
    dans le repère local de ``target``, à 8° près) ; ``None`` si ``element`` n'est pas une face ou
    si elle est oblique."""
    if not element.startswith("Face"):
        return None
    shape = leaf.Shape.getElement(element)
    low_u, high_u, low_v, high_v = shape.ParameterRange
    normal = shape.normalAt((low_u + high_u) / 2, (low_v + high_v) / 2)
    # La forme est dans le repère du conteneur de ``leaf`` : ``Placement`` défait, puis global.
    container = leaf.getGlobalPlacement().Rotation * leaf.Placement.Rotation.inverted()
    local = _rotation_of(target).inverted().multVec(container.multVec(normal))
    return face_of_normal(Vec3(local.x, local.y, local.z))


def picked_reference(
    document: App.Document, top_name: str, sub: str, *, whole_set: bool = False
) -> Picked | None:
    """Cible désignée par l'objet ``top_name`` et l'élément ``sub`` du document (chemin de noms
    d'objets compris) : ``None`` si l'objet n'est ni une pièce ni un ensemble. ``whole_set`` :
    l'ensemble qui contient la pièce cliquée."""
    top = document.getObject(top_name)
    resolved = None if top is None else resolve_element(top, sub)
    if resolved is None:
        return None
    leaf, element = resolved
    target = _target_of(leaf, whole_set=whole_set)
    if target is None:
        return None
    on_piece = not is_furniture(target) and not is_furniture(leaf)
    return target, (_face_of(leaf, element, target) if on_piece else None)


class ReferencePicker(SelectionPicker[Picked]):
    """Observateur de sélection posé pendant qu'une cote attend sa référence : ``on_pick`` reçoit
    la cible (:data:`Picked`), ``on_ignored`` est appelé pour un clic qui n'en désigne pas.
    Alt + clic : l'ensemble de la pièce."""

    def read(self, document: App.Document, top_name: str, sub: str, clicked: Any) -> Picked | None:
        """Cible de l'élément cliqué (:func:`picked_reference`)."""
        return picked_reference(document, top_name, sub, whole_set=_alt_pressed())
