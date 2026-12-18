# SPDX-License-Identifier: LGPL-2.1-or-later
"""État « entièrement contraint » du panneau « Percer » et « Découper » (lot C-c de l'issue
#317) : la ligne d'état en tête (:mod:`constraint_line`), le clignotement des cotes libres dans la
vue 3D et l'état que les poignées de la forme dessinent (cotes libres en gris, boîte de la couleur
« entièrement contraint » du Sketcher). Les poignées lisent l'état dans le document, expressions et
références comprises (``api.machining_constraint``)."""

from __future__ import annotations

import weakref
from typing import Protocol

from freecad.menuiserie import api
from freecad.menuiserie.core.machining.constraint import Constraint
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.gui.task_panels.base import Widget
from freecad.menuiserie.gui.task_panels.constraint_line import ConstraintLine, summed
from freecad.menuiserie.gui.task_panels.machining_shape import ShapeTool

__all__ = ["ConstraintHost", "ConstraintSupport"]


class ConstraintHost(Protocol):
    """Ce que :class:`ConstraintSupport` demande au panneau."""

    form: Widget  # le formulaire : son agencement reçoit la ligne en tête

    def machinings(self) -> list[DocumentObject]:
        """Usinages du panneau qui existent encore."""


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
        """Ligne remise d'après l'état de tous les usinages du panneau."""
        self.line.show(summed(api.machining_constraint(m) for m in self._host.machinings()))

    def flash(self) -> None:
        """Les cotes libres clignotent dans la vue 3D (sans effet sans poignées)."""
        if self._shape is not None:
            self._shape.handles.flash()
