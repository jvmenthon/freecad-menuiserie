# SPDX-License-Identifier: LGPL-2.1-or-later
"""État « entièrement contraint » du panneau « Percer » et « Découper » (lot C-c de l'issue
#317) : la ligne d'état en tête (:mod:`constraint_line`), le clignotement des cotes libres dans la
vue 3D et l'état que les poignées de la forme dessinent (cotes libres en gris, boîte de la couleur
« entièrement contraint » du Sketcher). Les poignées lisent l'état dans le document, expressions et
références comprises (``api.machining_constraint``)."""

from __future__ import annotations

import weakref
from typing import Any, Protocol

from freecad.menuiserie import api
from freecad.menuiserie.core.machining import DimKey
from freecad.menuiserie.core.machining.axis_rule import Status, opposite_name
from freecad.menuiserie.core.machining.constraint import FIXED_PROPERTY, Constraint, merged_fixed
from freecad.menuiserie.core.machining.panel_position import POSITION_OFFSETS, reference_key
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.gui.shape_state import computed_tooltip
from freecad.menuiserie.gui.task_panels.base import Widget
from freecad.menuiserie.gui.task_panels.constraint_line import ConstraintLine, summed
from freecad.menuiserie.gui.task_panels.machining_shape import ShapeTool

__all__ = ["ConstraintHost", "ConstraintSupport"]


class ConstraintHost(Protocol):
    """Ce que :class:`ConstraintSupport` demande au panneau."""

    form: Widget  # le formulaire : son agencement reçoit la ligne en tête
    view: Any  # MachiningForm : show_fixed(), show_message()

    @property
    def closed(self) -> bool:
        """Vrai une fois le panneau fermé : plus rien à remettre."""

    def machinings(self) -> list[DocumentObject]:
        """Usinages du panneau qui existent encore."""

    def apply_values(self, values: dict[str, Any]) -> None:
        """Valeurs écrites comme une saisie (``ValueError`` si refusées, formulaire rétabli)."""

    def reload_values(self) -> None:
        """Valeurs relues du document, formulaire, légendes et vue 3D remis à jour."""


class ConstraintSupport:
    """Ligne d'état du panneau ``host`` et état de sa forme dans la vue 3D."""

    def __init__(self, host: ConstraintHost) -> None:
        self._host: ConstraintHost = weakref.proxy(host)  # le panneau possède ce support
        self._shape: ShapeTool | None = None
        self.line = ConstraintLine(host.form.layout(), self.flash)

    def attach(self, shape: ShapeTool) -> None:
        """Poignées de la forme : elles lisent l'état dans le document."""
        self._shape = shape
        shape.editor.state = self.first

    def first(self) -> Constraint:
        """État de l'usinage de la première pièce (celle dont la vue montre la forme)."""
        found = self._host.machinings()
        return api.machining_constraint(found[0]) if found else Constraint()

    def show(self) -> None:
        """Ligne et cadenas du panneau remis d'après l'état de tous les usinages du panneau ; le
        cadenas d'une position est celui de l'étiquette que sa référence désigne."""
        state = summed(api.machining_constraint(m) for m in self._host.machinings())
        fixed, free, computed = set(state.fixed), set(state.free), set(state.computed)
        self.line.show(state)
        sets = {Status.FIXED: fixed, Status.FREE: free, Status.COMPUTED: computed}
        for axis, prop in enumerate(POSITION_OFFSETS):
            status = self._status(axis)
            if status is not None:  # même état que le cadenas de l'étiquette
                for group in sets.values():
                    group.discard(prop)
                sets[status].add(prop)
        tips = {prop: self._tip(prop) for prop in computed}
        self._host.view.show_fixed(fixed, free, tips)

    def _status(self, axis: int) -> Status | None:
        """État de l'étiquette dont le cadenas est celui de la position de ``axis`` (celle de la
        vue 3D, qui montre la forme de la première pièce) ; ``None`` sans vue ou sans cadenas."""
        if self._shape is None:
            return None
        key = self._shape.position.status_key(axis)
        return self._shape.editor.key_status(key)

    def _tip(self, prop: str) -> str:
        """Infobulle du cadenas de la cote calculée ``prop`` (vide sans la vue 3D)."""
        if self._shape is None:
            return ""
        sizes = {"ShapeLength": DimKey.SIZE_U, "ShapeWidth": DimKey.SIZE_V}
        key = sizes.get(prop)
        if key is None:
            key = self._shape.position.status_key(POSITION_OFFSETS.index(prop))
        return computed_tooltip(self._shape.editor, key)

    def redisplay(self) -> None:
        """Champs de position et cadenas remis d'après les cotes de la vue 3D."""
        if not self._host.closed:
            self._host.view.show_positions()
            self.show()

    def release(self, names: tuple[str, ...] | str) -> str:
        """Cotes ``names`` libérées dans tous les usinages du panneau (cadenas fermé, dans la
        transaction du panneau) : valeurs relues ensuite ; rend le message d'un refus (cote liée à
        une autre pièce), vide si tout est libéré. Début et fin fixés : la vue 3D libère le côté et
        garde l'autre comme position."""
        wanted = (names,) if isinstance(names, str) else names
        if self._shape is not None and len(wanted) == 1 and wanted[0] in POSITION_OFFSETS:
            editor, axis = self._shape.editor, POSITION_OFFSETS.index(wanted[0])
            key = reference_key(editor.values, axis)
            if opposite_name(axis) in editor.constraint().fixed:
                return "" if editor.release_dimension(key) else editor.message
        try:
            for machining in self._host.machinings():
                api.release_machining_dimension(machining, wanted, transaction=False)
        except ValueError as error:
            return str(error)
        self._host.reload_values()
        return ""

    def fix(self, name: str) -> str:
        """Cote ``name`` fixée à sa valeur du moment (cadenas ouvert du panneau) : ajoutée à
        ``FixedDimensions`` de la saisie, dans la transaction du panneau ; rend le message d'un
        refus, vide si elle est fixée."""
        if self._shape is not None and name in POSITION_OFFSETS:  # comme le cadenas de l'étiquette
            done = self._shape.position.fix(POSITION_OFFSETS.index(name))
            if done is not None:
                return "" if done else self._shape.editor.message
        values = self._host.view.values()
        fixed = merged_fixed(values.get(FIXED_PROPERTY, ()), [name])
        try:
            self._host.apply_values({**values, FIXED_PROPERTY: fixed})
        except ValueError as error:
            return str(error)
        return ""

    def flash(self) -> None:
        """Les cotes libres clignotent dans la vue 3D (sans effet sans poignées)."""
        if self._shape is not None:
            self._shape.handles.flash()
