# SPDX-License-Identifier: LGPL-2.1-or-later
"""Affichage d'un usinage de pièce (perçage, découpe) : icône dans l'arbre, sous sa pièce usinée
(spécification « Découpes et perçages », ADR 0083).

Contrat de persistance (ADR 0003) : le chemin de ce module et le nom de la classe sont écrits
dans les documents (``GuiDocument.xml``) ; ils ne changent jamais. L'usinage n'a pas de forme :
rien à afficher dans la vue 3D, la pièce usinée montre le résultat. Le panneau de réglage au
double-clic vient avec les commandes Percer et Découper (lot U-d) ; en attendant, l'éditeur de
propriétés de FreeCAD sert.
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.features.freecad_types import StatelessProxy
from freecad.menuiserie.gui.view_providers.no_geometry import NoGeometryView

ICON: Final = "Menuiserie_Other.svg"  # provisoire : icônes Percer et Découper au lot U-d


class ViewProviderPartMachining(NoGeometryView, StatelessProxy):
    """ViewProvider de l'usinage d'une pièce. Chemin de module figé (ADR 0003), sans état."""

    ICON = ICON
