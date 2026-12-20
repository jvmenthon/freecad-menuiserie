# SPDX-License-Identifier: LGPL-2.1-or-later
"""Usinage entièrement contraint ou sous-contraint (spécification « Cotes relatives et
contraintes » § 3, lot C-b de l'issue #317, ADR 0088).

Module public du paquet (la façade ``__init__`` est pleine), pur. Dans le Sketcher, un élément est
libre tant qu'aucune contrainte ne fixe sa position. Ici toutes les cotes ont une valeur ; une cote
est **fixée** (cadenas fermé) quand elle vient d'une valeur tapée, d'un préréglage, d'une
expression ou d'une référence à une autre pièce, **libre** sinon : une cote posée par défaut ou
tirée à la souris se déplace encore à la souris, une cote fixée jamais. Les noms des cotes fixées
sont gardés dans la propriété ``FixedDimensions`` de l'usinage (:data:`FIXED_PROPERTY`) :
``UOffset``, ``VOffset``, ``ShapeLength``, ``ShapeWidth``, ``ShapeDiameter``, ``ShapeRotation``,
``ShapePoints[3].u``. Une liste vide (usinage neuf ou d'avant la version 6) : tout est libre. Les
expressions et les références ne sont pas dans la liste : le document les ajoute (``pinned``).
L'angle 0° jamais tapé ne compte pas (ni libre ni fixé : pas de cadenas, la rotation reste
possible) ; tourné à la souris, il est libre ; tapé, fixé.

=============================  =====================================================
Famille                        Cotes comptées
=============================  =====================================================
Perçage, série de perçages     position u, v
Formes de la liste             position u, v ; tailles de la forme ; angle
Encoche, rainure               position sur l'axe libre
Découpe par esquisse           comme dessinée : état du Sketcher (``FullyConstrained``) ;
                               sur cette pièce : position u, v ; angle (et état du Sketcher)
Contour                        chaque point : u et v
Empreinte                      aucune : toujours contrainte
=============================  =====================================================

Sur chaque axe au plus deux des trois cotes (début, fin, taille) sont fixées (:mod:`.axis_rule`) :
quand le début et la fin le sont (``UOffset`` et ``UOpposite``), la taille est **calculée** : elle
n'est ni libre ni fixée (:attr:`Constraint.computed`), la fin la remplace parmi les cotes comptées.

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
from freecad.menuiserie.core.machining._sketch_cut import SketchPlacement
from freecad.menuiserie.core.machining.axis_rule import computed_sizes

__all__ = [
    "FIXED_PROPERTY",
    "ROTATION_PROPERTY",
    "Constraint",
    "constraint_of",
    "counted_dimensions",
    "fixed_by_typing",
    "merged_fixed",
    "point_name",
    "points_inserted",
    "points_removed",
]

FIXED_PROPERTY: Final = "FixedDimensions"
ROTATION_PROPERTY: Final = "ShapeRotation"
POINT_PREFIX: Final = "ShapePoints["
Values = dict[str, Any]


def point_name(index: int, axis: int) -> str:
    """Nom de la cote du point ``index`` du contour sur ``axis`` (0 : u, 1 : v) :
    ``ShapePoints[3].u``."""
    return f"{POINT_PREFIX}{index}].{'uv'[axis]}"


def _sketch_on_part(values: Values) -> bool:
    """Vrai si la découpe par esquisse ``values`` est posée « Sur cette pièce »."""
    return values.get("SketchPlacement") == SketchPlacement.PART.value


def counted_dimensions(values: Values, fixed: Iterable[str] = ()) -> tuple[str, ...]:
    """Cotes qui comptent pour l'usinage décrit par ``values``, dans l'ordre d'affichage ; vide
    pour une empreinte (toujours contrainte) et une découpe par esquisse « Comme dessinée » (état du
    Sketcher) ; « Sur cette pièce » compte la position de l'origine de l'esquisse et sa rotation.
    ``fixed`` : cotes fixées ; un angle de 0° ne compte que s'il y figure (0° jamais tapé : ni
    libre ni fixé)."""
    family = str(values["Family"])
    sketch = is_sketch_family(family)
    if is_footprint_family(family) or (sketch and not _sketch_on_part(values)):
        return ()
    if is_contour_family(family):
        count = len(values["ShapePoints"])
        return tuple(point_name(i, axis) for i in range(count) for axis in (0, 1))
    used = uses_position(values)
    names = [f"{AXIS_PREFIX[axis]}Offset" for axis in (0, 1) if used[axis]]
    turned = values.get(ROTATION_PROPERTY, 0.0) != 0.0 or ROTATION_PROPERTY in set(fixed)
    if sketch:
        return (*names, *((ROTATION_PROPERTY,) if turned else ()))
    if is_drilling_family(family) or not shape_family(values):
        return tuple(names)
    kind = ShapeKind(values["ShapeKind"])
    sizes = dict.fromkeys(SIZE_PROPERTIES_BY_KIND.get(kind, ()))
    turns = (ROTATION_PROPERTY,) if kind is not ShapeKind.ROUND and turned else ()
    return (*names, *sizes, *turns)


@dataclass(frozen=True)
class Constraint:
    """État d'un usinage : cotes libres et cotes fixées (parmi celles qui comptent), tailles
    calculées (début et fin fixés) et, pour une découpe par esquisse, si l'esquisse liée est
    elle-même sous-contrainte."""

    free: tuple[str, ...] = ()
    fixed: tuple[str, ...] = ()
    sketch_loose: bool = False
    computed: tuple[str, ...] = ()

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
    """État de l'usinage ``values`` dont ``stored`` (``FixedDimensions``) nomme les cotes fixées.
    Ne comptent que les cotes de la famille ; ``pinned`` : cotes que le document fixe aussi
    (expression, référence à une autre pièce). ``sketch_fully`` : ``FullyConstrained`` de
    l'esquisse liée d'une découpe par esquisse (``None`` : inconnu, pas d'alerte)."""
    kept = list(stored)
    held = {*kept, *pinned}
    swapped = computed_sizes(values, held)  # taille calculée : la fin fixée la remplace
    counted = [swapped.get(name, name) for name in counted_dimensions(values, kept)]
    held |= set(swapped.values())
    free = tuple(name for name in counted if name not in held)
    fixed = tuple(name for name in counted if name in held)
    loose = is_sketch_family(str(values["Family"])) and sketch_fully is False
    return Constraint(free, fixed, loose, tuple(swapped))


def merged_fixed(names: Iterable[str], added: Iterable[str]) -> list[str]:
    """``names`` puis les cotes ``added`` qui n'y sont pas, sans doublon, ordre gardé."""
    return list(dict.fromkeys([*names, *added]))


def fixed_by_typing(values: Values, before: Values) -> Values:
    """``values`` (saisies dans le formulaire) dont ``FixedDimensions`` reçoit les cotes changées
    depuis ``before`` : une valeur tapée ou un préréglage fixe la cote. Les points du contour
    ont leur propre saisie (:class:`ContourEditor`)."""
    candidates = counted_dimensions(values, (ROTATION_PROPERTY,))
    held = computed_sizes(values, values.get(FIXED_PROPERTY, ()))  # calculée : jamais fixée
    changed = [
        name
        for name in candidates
        if not name.startswith(POINT_PREFIX)
        and name not in held
        and values.get(name) != before.get(name)
    ]
    return {**values, FIXED_PROPERTY: merged_fixed(values.get(FIXED_PROPERTY, ()), changed)}


def _shifted(names: Sequence[str], index: int, delta: int) -> list[str]:
    """Noms de points de ``names`` dont le rang est au moins ``index`` décalé de ``delta`` ; les
    autres noms et les points de rang plus petit sont gardés tels quels."""
    moved: list[str] = []
    for name in names:
        head, bracket, rest = name.partition("]")
        if not (head.startswith(POINT_PREFIX) and bracket and head[len(POINT_PREFIX) :].isdigit()):
            moved.append(name)
            continue
        rank = int(head[len(POINT_PREFIX) :])
        moved.append(f"{POINT_PREFIX}{rank + delta}]{rest}" if rank >= index else name)
    return moved


def points_inserted(stored: Sequence[str], index: int) -> list[str]:
    """``stored`` après l'insertion d'un point au rang ``index`` : les points suivants sont
    décalés ; le nouveau point, posé à la souris, est libre sur u et v."""
    return _shifted(stored, index, 1)


def points_removed(stored: Sequence[str], index: int) -> list[str]:
    """``stored`` après la suppression du point de rang ``index`` : ses cotes disparaissent, les
    points suivants sont décalés."""
    dropped = [name for name in stored if not name.startswith(f"{POINT_PREFIX}{index}].")]
    return _shifted(dropped, index + 1, -1)
