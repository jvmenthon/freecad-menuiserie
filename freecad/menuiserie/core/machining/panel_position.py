# SPDX-License-Identifier: LGPL-2.1-or-later
"""Position du panneau « Percer » et « Découper » = cotes de la vue 3D (retour de jv du 2026-12-20,
21 h 13 : « il faut que les étiquettes et panneaux soient cohérents », issue #317).

Une seule source : la boîte de la forme (:func:`~._shape_layout.dim_value`). Le champ de position
d'un axe montre **la cote de l'étiquette définie** de cet axe, celle que la liste « Du début /
Milieu / De la fin » désigne :

- « Du début » (« De la fin ») : l'étiquette de gauche ou du bas (de droite ou du haut), mesurée
  depuis le bord de la forme, ou depuis son centre quand la case « Coter depuis le centre » est
  cochée ;
- « Milieu » : pas d'étiquette, la distance signée du centre de la forme au milieu de la face.

Taper dans le champ passe par les fonctions de saisie des étiquettes (:class:`PanelPosition`) : même
point posé, même expression relative, mêmes cotes fixées, mêmes refus. Module pur, sans Qt.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from freecad.menuiserie.core.machining._anchor import Anchor
from freecad.menuiserie.core.machining._contour_edit import dimension_text
from freecad.menuiserie.core.machining._faces import PartSize
from freecad.menuiserie.core.machining._shape_box import AXIS_PREFIX, ShapeBox, shape_box
from freecad.menuiserie.core.machining._shape_layout import DimKey, dim_value

if TYPE_CHECKING:
    from freecad.menuiserie.core.machining._shape_editor import ShapeEditor

__all__ = [
    "POSITION_OFFSETS",
    "PanelPosition",
    "is_middle",
    "middle_offset",
    "reference_key",
    "shown_offsets",
]

Values = dict[str, Any]
POSITION_OFFSETS: Final = ("UOffset", "VOffset")  # propriété de position de chaque axe
_KEYS: Final = {
    (0, False): DimKey.LEFT,
    (0, True): DimKey.RIGHT,
    (1, False): DimKey.BOTTOM,
    (1, True): DimKey.TOP,
}


def is_middle(values: Values, axis: int) -> bool:
    """Vrai si la position de ``axis`` se mesure depuis le milieu de la face."""
    return values.get(f"{AXIS_PREFIX[axis]}Reference") == Anchor.CENTER.value


def reference_key(values: Values, axis: int) -> DimKey:
    """Étiquette que désigne la référence de ``axis`` : fin si « De la fin », début sinon
    (« Du début », et « Milieu » qui se lit depuis le début, comme la règle des cotes fixées)."""
    at_end = values.get(f"{AXIS_PREFIX[axis]}Reference") == Anchor.END.value
    return _KEYS[(axis, at_end)]


def middle_offset(box: ShapeBox, axis: int) -> float:
    """Distance signée du centre de la forme au milieu de la face sur ``axis``."""
    return box.middle[axis] - box.extents[axis] / 2


def shown_offsets(values: Values, size: PartSize, from_center: bool) -> dict[str, float]:
    """Valeur montrée par le champ de position de chaque axe (``UOffset``, ``VOffset``), arrondie
    comme l'étiquette ; vide sans forme, un axe de série répartie n'y est pas."""
    box = shape_box(values, size)
    found: dict[str, float] = {}
    if box is None:
        return found
    for axis in (0, 1):
        if box.spread(axis):
            continue
        value = (
            middle_offset(box, axis)
            if is_middle(values, axis)
            else dim_value(box, reference_key(values, axis), from_center)
        )
        found[POSITION_OFFSETS[axis]] = float(dimension_text(value))
    return found


class PanelPosition:
    """Saisies du champ de position du panneau, faites comme sur les étiquettes du contrôleur
    ``editor``. Chaque méthode rend ``None`` si le champ garde son rôle d'avant (pas de forme, série
    répartie : le panneau écrit la valeur lui-même), sinon vrai si la saisie est appliquée, faux si
    elle est refusée (message dans ``editor.message``)."""

    def __init__(self, editor: ShapeEditor) -> None:
        self._editor = editor

    def shown(self, values: Values) -> dict[str, float]:
        """Valeurs montrées par les champs de position pour ``values`` (:func:`shown_offsets`)."""
        return shown_offsets(values, self._editor.size, self._editor.from_center)

    def _free(self, axis: int) -> bool:
        box = self._editor.box()
        return box is not None and not box.spread(axis)

    def value(self, axis: int, value: float) -> bool | None:
        """``value`` mm tapée dans le champ de ``axis`` : comme sur l'étiquette définie."""
        editor = self._editor
        if not self._free(axis):
            return None
        if is_middle(editor.values, axis):
            return editor.typing.middle(axis, value)
        return editor.type_value(reference_key(editor.values, axis), value)

    def text(self, axis: int, text: str) -> bool | None:
        """``text`` (« 1/3 », « 50 % ») tapé dans le champ de ``axis`` : comme sur l'étiquette
        définie, ou sur celle du début pour « Milieu » (la référence passe à « Du début »)."""
        if not self._free(axis):
            return None
        return self._editor.type_text(reference_key(self._editor.values, axis), text)

    def reference(self, axis: int, reference: Anchor) -> bool | None:
        """Référence choisie dans la liste de ``axis`` : l'étiquette définie change."""
        return self._editor.typing.reference(axis, reference) if self._free(axis) else None

    def fix(self, axis: int) -> bool | None:
        """Cadenas ouvert du champ de ``axis`` : la cote de l'étiquette définie est fixée à sa
        valeur, comme le cadenas de l'étiquette."""
        editor, box = self._editor, self._editor.box()
        if box is None or not self._free(axis):
            return None
        if is_middle(editor.values, axis):
            return editor.typing.middle(axis, middle_offset(box, axis))
        return editor.fix_dimension(reference_key(editor.values, axis))

    def status_key(self, axis: int) -> DimKey:
        """Étiquette dont le cadenas est celui du champ de ``axis``."""
        return reference_key(self._editor.values, axis)
