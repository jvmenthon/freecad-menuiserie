# SPDX-License-Identifier: LGPL-2.1-or-later
"""Point de la forme posé sur la position d'un usinage (retour de jv du 2026-12-18, issue #317) :
une cote de position tapée sur un bord de la forme **pose ce bord** sur la position (``u-``,
``u+``, ``v-``, ``v+`` ou un coin), la valeur tapée est alors le décalage stocké, tel quel ; une
cote tapée depuis le centre la pose par son centre. Un changement de taille garde ainsi le bord
défini. Module privé, pur, utilisé par :mod:`._shape_typing` et :mod:`.relative`.

Le point posé se choisit parmi les valeurs existantes de :class:`ShapeAnchor` (aucune propriété de
plus). Pas de nouvel ancrage (``None``) pour un perçage, une forme tournée (le bord de sa boîte
n'est plus un point de la forme) ou un point d'origine qui n'est ni au bord ni au milieu de la
boîte : la cote garde alors le décalage de l'ancrage en place.
"""

from __future__ import annotations

from typing import Any, Final

from freecad.menuiserie.core.machining._contour import section_of
from freecad.menuiserie.core.machining._cutout_params import Cutout, CutoutFamily
from freecad.menuiserie.core.machining._form_values import description_of
from freecad.menuiserie.core.machining._shapes import BOX_POSITION, SHAPES, ShapeAnchor

__all__ = ["ANCHOR_PROPERTY", "centred", "side_anchor", "with_anchor"]

Values = dict[str, Any]
ANCHOR_PROPERTY: Final = "ShapeAnchor"
_BY_FRACTION: Final = {fraction: anchor for anchor, fraction in BOX_POSITION.items()}
_TURNED_DEG: Final = 1e-9
_SAME: Final = 1e-6  # écart de fraction en deçà duquel l'origine est au bord ou au milieu
_FRACTIONS: Final = (0.0, 0.5, 1.0)


def with_anchor(values: Values, anchor: ShapeAnchor | None) -> Values:
    """``values`` dont le point posé est ``anchor`` (inchangées si ``None``)."""
    return values if anchor is None else {**values, ANCHOR_PROPERTY: anchor.value}


def _origin_fractions(cutout: Cutout) -> tuple[float, float] | None:
    """Place de l'origine du repère de la forme dans sa boîte (0, ½ ou 1 sur chaque axe) ;
    ``None`` si elle est ailleurs (sommet d'un secteur, points saisis)."""
    low, high = section_of(SHAPES[cutout.shape].elements(cutout.params)).bounds()
    found = []
    for axis in (0, 1):
        size = high[axis] - low[axis]
        fraction = -low[axis] / size if size > 0 else 0.5
        near = [f for f in _FRACTIONS if abs(f - fraction) < _SAME]
        if not near:
            return None
        found.append(near[0])
    return found[0], found[1]


def _fractions(cutout: Cutout) -> tuple[float, float] | None:
    anchor = cutout.params.anchor
    return _origin_fractions(cutout) if anchor is ShapeAnchor.ORIGIN else BOX_POSITION[anchor]


def side_anchor(values: Values, axis: int, at_end: bool, from_center: bool) -> ShapeAnchor | None:
    """Point à poser pour qu'une cote de position tapée sur ``axis`` (0 : u, 1 : v), du côté de la
    fin si ``at_end``, soit le décalage stocké : le bord de ce côté (``from_center`` faux) ou le
    centre. L'autre axe garde son point. ``None`` : pas de nouvel ancrage (voir le module)."""
    try:
        description = description_of(values)
    except ValueError:  # MachiningError : l'usinage est refusé par ailleurs
        return None
    if not isinstance(description, Cutout) or description.family not in (
        CutoutFamily.OPENING,
        CutoutFamily.EDGE_CUT,
    ):
        return None
    if abs(description.params.rotation) > _TURNED_DEG:
        return None
    fractions = _fractions(description)
    if fractions is None:
        return None
    target = 0.5 if from_center else (1.0 if at_end else 0.0)
    wanted = (target, fractions[1]) if axis == 0 else (fractions[0], target)
    return _BY_FRACTION[wanted]


def centred(values: Values, axis: int) -> Values:
    """``values`` dont la forme est posée par son centre sur ``axis`` (inchangées si l'usinage
    n'a pas de forme que cela concerne)."""
    return with_anchor(values, side_anchor(values, axis, False, True))
