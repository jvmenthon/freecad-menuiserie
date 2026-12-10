# SPDX-License-Identifier: LGPL-2.1-or-later
"""Affichage d'un usinage de pièce (perçage, découpe, empreinte) : icône dans l'arbre (celle de
« Percer », de « Découper » ou d'« Empreinte » selon sa famille), réglage dans le panneau de tâche
au double-clic (spécification « Découpes et perçages », ADR 0083).

Contrat de persistance (ADR 0003) : le chemin de ce module et le nom de la classe sont écrits
dans les documents (``GuiDocument.xml``) ; ils ne changent jamais. L'usinage n'a pas de forme :
rien à afficher dans la vue 3D, la pièce usinée montre le résultat.
"""

from __future__ import annotations

from typing import Any, Final

from freecad.menuiserie import icon_path
from freecad.menuiserie.core.machining import (
    is_contour_family,
    is_drilling_family,
    is_footprint_family,
)
from freecad.menuiserie.gui.view_providers.no_geometry import NoGeometryView
from freecad.menuiserie.gui.view_providers.wood_part import PanelEditing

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
        « Découper » pour une découpe."""
        family = str(getattr(self.vobj.Object, "Family", ""))
        if is_footprint_family(family):
            return icon_path(FOOTPRINT_ICON)
        if is_contour_family(family):
            return icon_path(CUT_ICON)  # pas d'icône propre : celle de « Découper »
        return icon_path(DRILL_ICON if is_drilling_family(family) else CUT_ICON)

    def open_panel(self, vobj: ViewObject) -> bool | None:
        """Mode 0 (double-clic) : réglage de l'usinage dans son panneau de tâche."""
        from freecad.menuiserie.features.part_machining import is_contour, is_footprint
        from freecad.menuiserie.gui.task_panels.contour import start_editing as edit_contour
        from freecad.menuiserie.gui.task_panels.footprint import start_editing as edit_footprint
        from freecad.menuiserie.gui.task_panels.machining import start_editing

        if is_contour(vobj.Object):
            return edit_contour(vobj.Object)
        if is_footprint(vobj.Object):
            return edit_footprint(vobj.Object)
        return start_editing(vobj.Object)
