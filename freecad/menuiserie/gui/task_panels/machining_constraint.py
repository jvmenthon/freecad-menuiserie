# SPDX-License-Identifier: LGPL-2.1-or-later
"""État « entièrement contraint » du panneau « Percer » et « Découper » (lot C-c de l'issue
#317) : la ligne d'état en tête (:mod:`constraint_line`), le clignotement des cotes libres dans la
vue 3D et l'état que les poignées de la forme dessinent (cotes libres en gris, boîte de la couleur
« entièrement contraint » du Sketcher). Les poignées lisent l'état dans le document, expressions et
références comprises (``api.machining_constraint``)."""

from __future__ import annotations

import weakref
from typing import Any, Final, Protocol

from freecad.menuiserie import api
from freecad.menuiserie.core.machining import DimKey
from freecad.menuiserie.core.machining.axis_rule import opposite_name
from freecad.menuiserie.core.machining.constraint import FIXED_PROPERTY, Constraint, merged_fixed
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.gui.task_panels.base import Widget
from freecad.menuiserie.gui.task_panels.constraint_line import ConstraintLine, summed
from freecad.menuiserie.gui.task_panels.machining_shape import ShapeTool

__all__ = ["ConstraintHost", "ConstraintSupport"]

_SIDE_KEYS: Final = {"UOffset": DimKey.LEFT, "VOffset": DimKey.BOTTOM}  # position → côté du début


class ConstraintHost(Protocol):
    """Ce que :class:`ConstraintSupport` demande au panneau."""

    form: Widget  # le formulaire : son agencement reçoit la ligne en tête
    view: Any  # MachiningForm : show_fixed(), show_message()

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
        """Ligne et cadenas du panneau remis d'après l'état de tous les usinages du panneau."""
        state = summed(api.machining_constraint(m) for m in self._host.machinings())
        self.line.show(state)
        self._host.view.show_fixed(state.fixed, state.free, state.computed)

    def release(self, names: tuple[str, ...] | str) -> str:
        """Cotes ``names`` libérées dans tous les usinages du panneau (cadenas fermé, dans la
        transaction du panneau) : valeurs relues ensuite ; rend le message d'un refus (cote liée à
        une autre pièce), vide si tout est libéré. Début et fin fixés : la vue 3D libère le côté et
        garde l'autre comme position."""
        wanted = (names,) if isinstance(names, str) else names
        if self._shape is not None and len(wanted) == 1 and wanted[0] in _SIDE_KEYS:
            editor, name = self._shape.editor, wanted[0]
            if opposite_name(_SIDE_KEYS[name].axis) in editor.constraint().fixed:
                return "" if editor.release_dimension(_SIDE_KEYS[name]) else editor.message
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
