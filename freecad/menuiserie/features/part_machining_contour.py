# SPDX-License-Identifier: LGPL-2.1-or-later
"""Contour modifiable de la pièce : matière enlevée, calculée par FreeCAD (spécification § 5 ter et
§ 13, ADR 0083 décision 7, lot U-g).

``core/machining`` donne le prisme de la matière **gardée** (le contour extrudé sur l'épaisseur) ;
la matière enlevée est la boîte de la brute moins ce prisme. Elle reste dans la boîte de la brute
(au plus ``OVERRUN_MM`` hors des deux grandes faces, pour une booléenne propre) : un tenon
rapporté qui dépasse des bouts ou des chants n'est jamais touché. Un contour égal à la face entière
n'enlève rien : aucun solide. Le résultat est un
:class:`~freecad.menuiserie.features.solids.NativeSolid`, étiqueté comme les autres usinages
(ADR 0056).
"""

from __future__ import annotations

from typing import Final

import FreeCAD as App
import Part

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import (
    OVERRUN_MM,
    ContourCut,
    PartSize,
    contour_prism,
    removes_nothing,
)
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.solids import NativeSolid, solid_shape

__all__ = ["contour_solid"]

_MIN_VOLUME_MM3: Final = 1e-3  # en deçà, rien n'est enlevé (résidu de la booléenne)
_FAILED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Le contour de la pièce est impossible à calculer ({reason})."
)


def contour_solid(size: PartSize, cut: ContourCut) -> NativeSolid | None:
    """Matière que ``cut`` enlève d'une pièce de cotes ``size``, dans son repère local ; ``None``
    si le contour est la face entière. ``ValueError`` traduite si le contour est impossible
    (``MachiningError`` de ``core``) ou si la booléenne échoue."""
    if removes_nothing(size, cut):
        return None
    kept = solid_shape(contour_prism(size, cut))
    box = Part.makeBox(
        size.length,
        size.width,
        size.thickness + 2 * OVERRUN_MM,
        App.Vector(0.0, 0.0, -OVERRUN_MM),
    )
    try:
        removed = box.cut(kept)
    except Part.OCCError as error:
        raise ValueError(translated(_FAILED, {"reason": str(error)})) from error
    if removed.isNull() or not removed.Solids or removed.Volume < _MIN_VOLUME_MM3:
        return None
    return NativeSolid(removed)
