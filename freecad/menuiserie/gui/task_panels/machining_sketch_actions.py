# SPDX-License-Identifier: LGPL-2.1-or-later
"""Gestes des rubriques de l'esquisse du panneau « Découper » (lot U-f, ADR 0089) : choisir
l'esquisse, en créer une sur la face, l'ouvrir, régler une cote nommée, choisir son placement, la
rendre indépendante, sélectionner une pièce qui la partage. Toute écriture passe par l'API
(``set_sketch_cut``, ``new_sketch_on_face``, ``set_sketch_datum``, ``make_sketch_independent``),
dans la transaction du panneau ; un refus s'affiche dans le panneau et ne change rien."""

from __future__ import annotations

from collections.abc import Callable

import FreeCADGui as Gui

from freecad.menuiserie import api
from freecad.menuiserie.core.machining import Face, SketchDatum
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.furniture_view import shown_object
from freecad.menuiserie.features.machined_lookup import blank_of
from freecad.menuiserie.features.part_machining import read_values
from freecad.menuiserie.features.part_machining_sketch import drawn_fit, is_sketch
from freecad.menuiserie.gui.task_panels.machining_sketch import SketchHooks
from freecad.menuiserie.gui.task_panels.machining_sketch_share import SketchShare, list_label
from freecad.menuiserie.gui.task_panels.weak_method import weak_method

__all__ = ["SketchActions", "document_sketches"]


def document_sketches(doc: DocumentObject) -> list[tuple[str, str]]:
    """(nom d'objet, libellé) des esquisses du document ``doc``, dans l'ordre du document ; le
    libellé donne le nombre d'utilisations quand l'esquisse sert plusieurs découpes."""
    return [
        (str(obj.Name), list_label(str(obj.Label), len(api.sketch_users(obj))))
        for obj in doc.Objects
        if is_sketch(obj)
    ]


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
        return SketchHooks(
            self.pick,
            self.new,
            self.edit,
            self.datum,
            self.placement,
            self.independent,
            self.select,
        )

    def state(self) -> tuple[list[tuple[str, str]], str, list[SketchDatum], SketchShare]:
        """Ce que les rubriques montrent, d'après la première découpe du panneau : esquisses du
        document, esquisse choisie (nom), cotes nommées, pose et partage."""
        sketch = self.current()
        name = "" if sketch is None else str(sketch.Name)
        return document_sketches(self._doc), name, self.datums(), self._share(sketch)

    def _share(self, sketch: DocumentObject | None) -> SketchShare:
        """Pose de la première découpe et autres découpes qui utilisent ``sketch``."""
        found = self._machinings()
        if sketch is None or not found:
            return SketchShare()
        own = {obj.Name for obj in found}
        users = api.sketch_users(sketch)
        others = tuple(
            (str(obj.Name), str(obj.Part.Label))
            for obj in users
            if obj.Name not in own and obj.Part is not None
        )
        placement = str(read_values(found[0])["SketchPlacement"])
        mirrored = placement == "part" and self._mirrored(found[0], sketch)
        return SketchShare(placement, others, len(users) > 1, mirrored)

    def _mirrored(self, machining: DocumentObject, sketch: DocumentObject) -> bool:
        """Vrai si le dessin de ``sketch`` paraît en miroir sur la face choisie de la pièce."""
        try:
            return drawn_fit(blank_of(machining.Part), sketch, self._face()).mirrored
        except (TypeError, ValueError):
            return False  # position hors bornes : pas de miroir à signaler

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

    def _write(self, change: Callable[[DocumentObject], None]) -> None:
        """``change`` appliquée à chaque usinage du panneau, dans sa transaction ; le panneau est
        relu, un refus (``TypeError``, ``ValueError``) s'affiche."""
        refusal = ""
        try:
            for obj in self._machinings():
                change(obj)
        except (TypeError, ValueError) as error:
            refusal = str(error)
        self._refresh()
        if refusal:
            self._fail(refusal)

    def placement(self, value: str) -> None:
        """Placement ``value`` (``drawn`` ou ``part``) pour chaque usinage : le passage à « Sur
        cette pièce » garde la découpe en place (le cœur remplit face, u, v et rotation)."""
        self._write(lambda obj: api.set_sketch_cut(obj, placement=value, transaction=False))

    def independent(self) -> None:
        """Esquisse copiée pour chaque usinage qui la partage (une copie par découpe) ; la liste et
        le bandeau sont relus."""
        self._write(self._make_independent)

    @staticmethod
    def _make_independent(obj: DocumentObject) -> None:
        if len(api.sketch_users(api.machining_sketch(obj))) > 1:
            api.make_sketch_independent(obj, transaction=False)

    def select(self, name: str) -> None:
        """Pièce de la découpe ``name`` sélectionnée (nom cliqué dans le bandeau de partage)."""
        machining = self._doc.getObject(name)
        part = None if machining is None else machining.Part
        if part is not None:
            Gui.Selection.clearSelection(self._doc.Name)
            Gui.Selection.addSelection(shown_object(part))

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
