# SPDX-License-Identifier: LGPL-2.1-or-later
"""Usinage entièrement contraint ou sous-contraint (spécification « Cotes relatives et
contraintes » § 3, lot C-b de l'issue #317).

Module public du paquet (la façade ``__init__`` est pleine), pur. Dans le Sketcher, un élément est
libre tant qu'aucune contrainte ne fixe sa position. Ici toutes les cotes ont une valeur ; une cote
est **libre** quand elle ne vient que de la souris (glissement de la forme, poignée de taille,
rotation, point du contour tiré), **fixée** quand elle vient d'une valeur tapée, d'une expression,
d'une référence à une autre pièce ou d'un préréglage. Les noms des cotes libres sont gardés dans la
propriété ``FreeDimensions`` de l'usinage (:data:`FREE_PROPERTY`) : ``UOffset``, ``VOffset``,
``ShapeLength``, ``ShapeWidth``, ``ShapeDiameter``, ``ShapeRotation``, ``ShapePoints[3].u``. L'angle
0° par défaut compte comme fixé (comme une contrainte horizontale).

=============================  =====================================================
Famille                        Cotes comptées
=============================  =====================================================
Perçage, série de perçages     position u, v
Formes de la liste             position u, v ; tailles de la forme ; angle
Encoche, rainure               position sur l'axe libre
Découpe par esquisse           état du Sketcher lui-même (``FullyConstrained``)
Contour                        chaque point : u et v
Empreinte                      aucune : toujours contrainte
=============================  =====================================================

Le calcul de la pièce n'en dépend jamais : c'est une information, jamais une erreur.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Final

from freecad.menuiserie.core.machining._form import shape_family
from freecad.menuiserie.core.machining._form_layout import uses_position
from freecad.menuiserie.core.machining._properties import (
    is_contour_family,
    is_drilling_family,
    is_footprint_family,
    is_sketch_family,
)
from freecad.menuiserie.core.machining._shape_box import AXIS_PREFIX, SIZE_PROPERTIES_BY_KIND
from freecad.menuiserie.core.machining._shapes import ShapeKind

__all__ = [
    "FREE_PROPERTY",
    "ROTATION_PROPERTY",
    "Constraint",
    "constraint_of",
    "counted_dimensions",
    "fixed_by_typing",
    "merged_free",
    "point_name",
    "points_inserted",
    "points_removed",
    "without_changed",
]

FREE_PROPERTY: Final = "FreeDimensions"
ROTATION_PROPERTY: Final = "ShapeRotation"
Values = dict[str, Any]


def point_name(index: int, axis: int) -> str:
    """Nom de la cote du point ``index`` du contour sur ``axis`` (0 : u, 1 : v) :
    ``ShapePoints[3].u``."""
    return f"ShapePoints[{index}].{'uv'[axis]}"


def counted_dimensions(values: Values) -> tuple[str, ...]:
    """Cotes qui comptent pour l'usinage décrit par ``values``, dans l'ordre d'affichage ; vide
    pour une empreinte (toujours contrainte) et une découpe par esquisse (état du Sketcher)."""
    family = str(values["Family"])
    if is_footprint_family(family) or is_sketch_family(family):
        return ()
    if is_contour_family(family):
        count = len(values["ShapePoints"])
        return tuple(point_name(i, axis) for i in range(count) for axis in (0, 1))
    used = uses_position(values)
    names = [f"{AXIS_PREFIX[axis]}Offset" for axis in (0, 1) if used[axis]]
    if is_drilling_family(family) or not shape_family(values):
        return tuple(names)
    kind = ShapeKind(values["ShapeKind"])
    sizes = dict.fromkeys(SIZE_PROPERTIES_BY_KIND.get(kind, ()))
    turns = () if kind is ShapeKind.ROUND else (ROTATION_PROPERTY,)
    return (*names, *sizes, *turns)


@dataclass(frozen=True)
class Constraint:
    """État d'un usinage : cotes libres (parmi celles qui comptent) et, pour une découpe par
    esquisse, si l'esquisse liée est elle-même sous-contrainte."""

    free: tuple[str, ...] = ()
    sketch_loose: bool = False

    @property
    def fully(self) -> bool:
        """Vrai si rien n'est libre : « Entièrement contraint »."""
        return not self.free and not self.sketch_loose

    @property
    def count(self) -> int:
        """Nombre de cotes libres (0 pour une esquisse : son état est celui du Sketcher)."""
        return len(self.free)


def constraint_of(
    values: Values,
    stored: Iterable[str],
    pinned: Iterable[str] = (),
    sketch_fully: bool | None = None,
) -> Constraint:
    """État de l'usinage ``values`` dont ``stored`` (``FreeDimensions``) nomme les cotes tirées à
    la souris. Ne comptent que les cotes de la famille ; ``pinned`` : cotes que rien ne laisse
    libres (expression, référence à une autre pièce). ``sketch_fully`` : ``FullyConstrained`` de
    l'esquisse liée d'une découpe par esquisse (``None`` : inconnu, pas d'alerte)."""
    counted, fixed = counted_dimensions(values), set(pinned)
    free = tuple(name for name in dict.fromkeys(stored) if name in counted and name not in fixed)
    loose = is_sketch_family(str(values["Family"])) and sketch_fully is False
    return Constraint(free, loose)


def merged_free(names: Iterable[str], added: Iterable[str]) -> list[str]:
    """``names`` puis les cotes ``added`` qui n'y sont pas, sans doublon, ordre gardé."""
    return list(dict.fromkeys([*names, *added]))


def without_changed(stored: Iterable[str], before: Values, after: Values) -> list[str]:
    """``stored`` sans les cotes dont la valeur diffère entre ``before`` et ``after`` : une valeur
    tapée (panneau) ou un préréglage fixe la cote qu'il change."""
    return [name for name in dict.fromkeys(stored) if after.get(name) == before.get(name)]


def fixed_by_typing(values: Values, before: Values) -> Values:
    """``values`` (saisies dans le formulaire) dont les cotes changées depuis ``before`` ne sont
    plus libres : une valeur tapée ou un préréglage fixe la cote, seule la souris la libère."""
    return {**values, FREE_PROPERTY: without_changed(values.get(FREE_PROPERTY, ()), before, values)}


def _shifted(names: Sequence[str], index: int, delta: int) -> list[str]:
    """Noms de points de ``names`` dont le rang est au moins ``index`` décalé de ``delta`` ; les
    autres noms et les points de rang plus petit sont gardés tels quels."""
    prefix = "ShapePoints["
    moved: list[str] = []
    for name in names:
        head, bracket, rest = name.partition("]")
        if not (head.startswith(prefix) and bracket and head[len(prefix) :].isdigit()):
            moved.append(name)
            continue
        rank = int(head[len(prefix) :])
        moved.append(f"{prefix}{rank + delta}]{rest}" if rank >= index else name)
    return moved


def points_inserted(stored: Sequence[str], index: int) -> list[str]:
    """``stored`` après l'insertion d'un point au rang ``index`` : les points suivants sont
    décalés ; le nouveau point, posé à la souris, est libre sur u et v."""
    shifted = _shifted(stored, index, 1)
    return merged_free(shifted, (point_name(index, 0), point_name(index, 1)))


def points_removed(stored: Sequence[str], index: int) -> list[str]:
    """``stored`` après la suppression du point de rang ``index`` : ses cotes disparaissent, les
    points suivants sont décalés."""
    dropped = [name for name in stored if not name.startswith(f"ShapePoints[{index}].")]
    return _shifted(dropped, index + 1, -1)
