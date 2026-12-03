# SPDX-License-Identifier: LGPL-2.1-or-later
"""Affichage des assemblages : icône de leur type (avec le triangle rouge d'alerte du panneau
Structure quand l'assemblage est défait, ADR 0077), pièces rapportées (tourillons) couleur hêtre,
réglage dans le panneau de tâche au double-clic (J3e).

Contrat de persistance (ADR 0003) : le chemin de ce module et le nom de la classe sont écrits
dans les documents (``GuiDocument.xml``) ; ils ne changent jamais. La couleur est posée à la
création puis enregistrée par FreeCAD avec le ViewObject.
"""

from __future__ import annotations

from typing import Any, Final

from freecad.menuiserie import icon_path
from freecad.menuiserie.core.joints import JointKind
from freecad.menuiserie.features.joints.base import JointFeature
from freecad.menuiserie.features.joints.undone import UNDONE, undone_reason
from freecad.menuiserie.features.library import get_library
from freecad.menuiserie.gui.part_appearance import Rgb, show_diffuse
from freecad.menuiserie.gui.view_providers.wood_part import PanelEditing

ViewObject = Any

BEECH_ID: Final = "hetre"
BEECH_COLOR: Final = (0xD9, 0xB4, 0x8A)  # #D9B48A, si la bibliothèque n'a pas de hêtre
PLASTIC_COLOR: Final = (0x3A, 0x3A, 0x3C)  # #3A3A3C, pieds en plastique
STEEL_COLOR: Final = (0xB4, 0xB8, 0xBC)  # #B4B8BC, taquets de tablette en acier
FALLBACK_ICON: Final = "menuiserie.svg"


class ViewProviderJoint(PanelEditing):
    """ViewProvider commun aux assemblages. Chemin de module figé (ADR 0003), sans état."""

    def __init__(self, vobj: ViewObject) -> None:
        vobj.Proxy = self
        show_diffuse(vobj, part_color(vobj.Object))

    def attach(self, vobj: ViewObject) -> None:
        """Garde le ViewObject (non enregistré) pour l'icône."""
        self.vobj = vobj

    def updateData(self, obj: Any, prop: str) -> None:
        """Couleur du pied selon sa matière (gris foncé : plastique, hêtre : bois) ; icône
        redemandée quand l'assemblage est défait ou tient de nouveau."""
        if not hasattr(self, "vobj"):
            return
        if prop == "FootMaterial":
            show_diffuse(self.vobj, part_color(obj))
        elif prop == UNDONE:
            self.vobj.signalChangeIcon()

    def getIcon(self) -> Any:
        """Icône de la commande du type : ``Menuiserie_<type>.svg``, avec le triangle rouge
        d'alerte si l'assemblage est défait."""
        obj = getattr(getattr(self, "vobj", None), "Object", None)
        proxy = getattr(obj, "Proxy", None)
        if not isinstance(proxy, JointFeature):
            return icon_path(FALLBACK_ICON)
        try:
            undone = bool(undone_reason(obj))
        except (ReferenceError, AttributeError):  # objet en cours de suppression
            undone = False
        if undone:
            from freecad.menuiserie.gui.structure_icons import alert_icon

            return alert_icon(joint_icon(proxy))
        return icon_path(joint_icon(proxy))

    def open_panel(self, vobj: ViewObject) -> bool | None:
        """Mode 0 (double-clic) : réglage de l'assemblage dans son panneau de tâche."""
        from freecad.menuiserie.gui.task_panels.joint import start_editing

        return start_editing(vobj.Object)


def part_color(obj: Any) -> Rgb:
    """Couleur des pièces rapportées : acier pour les taquets, gris foncé pour un pied en
    plastique, hêtre sinon."""
    proxy = getattr(obj, "Proxy", None)
    if isinstance(proxy, JointFeature) and proxy.KIND is JointKind.SHELF_PINS:
        return STEEL_COLOR
    return PLASTIC_COLOR if getattr(obj, "FootMaterial", "") == "plastic" else beech_color()


def joint_icon(proxy: JointFeature) -> str:
    """Nom du fichier d'icône d'un type d'assemblage (le même que celui de sa commande)."""
    return f"Menuiserie_{proxy.KIND.value}.svg"


def beech_color() -> Rgb:
    """Couleur du hêtre de la bibliothèque, à défaut ``#D9B48A``."""
    beech = get_library().find(BEECH_ID)
    return beech.color if beech is not None else BEECH_COLOR
