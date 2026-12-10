# SPDX-License-Identifier: LGPL-2.1-or-later
"""Gestes de la rubrique « Esquisse » du panneau « Découper » (lot U-f) : choisir l'esquisse, en
créer une sur la face, l'ouvrir, régler une cote nommée. Toute écriture passe par l'API
(``set_sketch_cut``, ``new_sketch_on_face``, ``set_sketch_datum``), dans la transaction du panneau ;
un refus s'affiche dans le panneau et ne change rien."""

from __future__ import annotations

from collections.abc import Callable

from freecad.menuiserie import api
from freecad.menuiserie.core.machining import Face, SketchDatum
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.part_machining_sketch import is_sketch
from freecad.menuiserie.gui.task_panels.machining_sketch import SketchHooks
from freecad.menuiserie.gui.task_panels.weak_method import weak_method

__all__ = ["SketchActions", "document_sketches"]


def document_sketches(doc: DocumentObject) -> list[tuple[str, str]]:
    """(nom d'objet, libellé) des esquisses du document ``doc``, dans l'ordre du document."""
    return [(str(obj.Name), str(obj.Label)) for obj in doc.Objects if is_sketch(obj)]


class SketchActions:
    """Gestes d'esquisse d'un panneau. ``machinings`` donne les usinages du panneau ; ``face``,
    la face choisie ; ``refresh`` relit l'usinage et remplit le formulaire ; ``fail`` affiche un
    refus ; ``finish`` ferme le panneau (« OK ») puis ouvre l'esquisse dont le nom est donné."""

    def __init__(
        self,
        doc: DocumentObject,
        machinings: Callable[[], list[DocumentObject]],
        face: Callable[[], Face],
        refresh: Callable[[], None],
        fail: Callable[[str], None],
        finish: Callable[[str], None],
    ) -> None:
        self._doc = doc
        self._machinings = weak_method(machinings)
        self._face = weak_method(face)
        self._refresh = weak_method(refresh)
        self._fail = weak_method(fail)
        self._finish = weak_method(finish)

    def hooks(self) -> SketchHooks:
        """Rappels de la rubrique « Esquisse » du formulaire."""
        return SketchHooks(self.pick, self.new, self.edit, self.datum)

    def current(self) -> DocumentObject | None:
        """Esquisse du premier usinage du panneau (``None`` s'il n'en a pas)."""
        found = self._machinings()
        return api.machining_sketch(found[0]) if found else None

    def datums(self) -> list[SketchDatum]:
        """Cotes nommées de l'esquisse du premier usinage."""
        found = self._machinings()
        return api.sketch_datums(found[0]) if found else []

    def pick(self, name: str) -> None:
        """Esquisse ``name`` (vide : aucune) liée à chaque usinage ; la face en est déduite."""
        sketch = self._doc.getObject(name) if name else None
        refusal = ""
        try:
            for obj in self._machinings():
                if sketch is None:
                    api.clear_machining_sketch(obj, transaction=False)
                else:
                    api.set_sketch_cut(obj, sketch=sketch, transaction=False)
        except (TypeError, ValueError) as error:
            refusal = str(error)
        self._refresh()
        if refusal:
            self._fail(refusal)

    def new(self) -> None:
        """Une esquisse neuve par usinage, rattachée à la face choisie de sa pièce et liée à lui ;
        la première est ouverte pour être dessinée."""
        first = ""
        try:
            for obj in self._machinings():
                sketch = api.new_sketch_on_face(obj.Part, self._face(), transaction=False)
                api.set_sketch_cut(obj, sketch=sketch, transaction=False)
                first = first or str(sketch.Name)
        except (TypeError, ValueError) as error:
            self._refresh()
            self._fail(str(error))
            return
        self._finish(first)

    def edit(self) -> None:
        """Ouvre l'esquisse de l'usinage pour la modifier (le panneau est validé avant)."""
        sketch = self.current()
        if sketch is not None:
            self._finish(str(sketch.Name))

    def datum(self, name: str, value: float) -> None:
        """Cote nommée ``name`` réglée à ``value`` (mm ou degrés) ; l'esquisse suit, la pièce usinée
        aussi."""
        found = self._machinings()
        refusal = ""
        try:
            if found:
                api.set_sketch_datum(found[0], name, value, transaction=False)
        except (TypeError, ValueError) as error:
            refusal = str(error)
        self._refresh()
        if refusal:
            self._fail(refusal)
