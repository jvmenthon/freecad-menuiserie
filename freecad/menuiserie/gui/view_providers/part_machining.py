# SPDX-License-Identifier: LGPL-2.1-or-later
"""Affichage d'un usinage de pièce (perçage, découpe, empreinte) : icône dans l'arbre (celle de
« Percer », de « Découper » ou d'« Empreinte » selon sa famille), réglage dans le panneau de tâche
au double-clic (spécification « Découpes et perçages », ADR 0083).

Contrat de persistance (ADR 0003) : le chemin de ce module et le nom de la classe sont écrits
dans les documents (``GuiDocument.xml``) ; ils ne changent jamais. L'usinage n'a pas de forme :
rien à afficher dans la vue 3D, la pièce usinée montre le résultat.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from freecad.menuiserie import icon_path
from freecad.menuiserie.core.machining import (
    is_drilling_family,
    is_footprint_family,
)
from freecad.menuiserie.gui.view_providers.no_geometry import NoGeometryView
from freecad.menuiserie.gui.view_providers.wood_part import PanelEditing

if TYPE_CHECKING:  # pas d'import de ``features`` au chargement
    from freecad.menuiserie.features.freecad_types import DocumentObject

ViewObject = Any

DRILL_ICON: Final = "Menuiserie_Drill.svg"
CUT_ICON: Final = "Menuiserie_Cutout.svg"
FOOTPRINT_ICON: Final = "Menuiserie_Footprint.svg"
ICON: Final = DRILL_ICON  # repli de ``NoGeometryView`` ; ``getIcon`` choisit selon la famille


class ViewProviderPartMachining(NoGeometryView, PanelEditing):
    """ViewProvider de l'usinage d'une pièce. Chemin de module figé (ADR 0003), sans état."""

    ICON = ICON

    def getIcon(self) -> str:
        """Icône de l'arbre : « Percer » pour un perçage, « Empreinte » pour une empreinte,
        « Découper » pour toute autre découpe (esquisse, contour : pas d'icône propre)."""
        family = str(getattr(self.vobj.Object, "Family", ""))
        if is_footprint_family(family):
            return icon_path(FOOTPRINT_ICON)
        return icon_path(DRILL_ICON if is_drilling_family(family) else CUT_ICON)

    def canDelete(self, obj: DocumentObject) -> bool:
        """Vrai pour l'usinage d'origine de celui-ci : « Supprimer » ne montre pas l'avertissement
        « objets référencés » de FreeCAD, les usinages recopiés partent avec leur original
        (ADR 0090). Autre objet : avertissement habituel."""
        from freecad.menuiserie.features.repeat_machining_link import origin_of

        machining = getattr(getattr(self, "vobj", None), "Object", None)
        return machining is not None and obj is not None and obj == origin_of(machining)

    def open_panel(self, vobj: ViewObject) -> bool | None:
        """Mode 0 (double-clic) : réglage de l'usinage dans son panneau de tâche ; pour un usinage
        recopié par une répétition, celui de l'usinage d'origine, que toutes les copies suivent."""
        from freecad.menuiserie.features.part_machining import is_contour, is_footprint
        from freecad.menuiserie.features.repeat_machining_link import first_origin_of
        from freecad.menuiserie.gui.task_panels.contour import start_editing as edit_contour
        from freecad.menuiserie.gui.task_panels.footprint import start_editing as edit_footprint
        from freecad.menuiserie.gui.task_panels.machining import start_editing

        machining = first_origin_of(vobj.Object)
        if is_contour(machining):
            return edit_contour(machining, vobj.Object)
        if is_footprint(machining):
            return edit_footprint(machining, vobj.Object)
        return start_editing(machining, vobj.Object)
