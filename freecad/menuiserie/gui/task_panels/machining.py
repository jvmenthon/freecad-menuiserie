# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneau « Percer » et « Découper » (spécification « Découpes et perçages » § 7, ADR 0083,
maquette A de jv) : un seul panneau, réglé par le mode, qui crée ou modifie des « Usinage ».

Un usinage par pièce sélectionnée est créé à l'ouverture (trou Ø 8 débouchant ou lumière de
100 x 50 au centre du parement), puis modifié à chaque saisie finie ou geste dans la vue 3D
(:mod:`machining_shape`) : l'aperçu est l'objet réel, dans la transaction de la commande ou de
:func:`start_editing`. « OK » la valide en une entrée d'annulation, « Annuler » ne laisse rien ;
un refus s'affiche et grise « OK ». Toute écriture passe par l'API ; les expressions des champs
de cote sont liées à l'usinage de la première pièce. Une forme qui change de face y est ramenée.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import partial
from typing import Any, Final

import FreeCADGui as Gui
from PySide import QtCore

from freecad.menuiserie import api
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import (
    Face,
    Mode,
    Slot,
    default_values,
)
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.furniture_view import shown_object
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.machining_titles import CUT_TITLE, DRILL_TITLE, MODIFY_TITLE
from freecad.menuiserie.features.part_machining import is_drilling, read_values
from freecad.menuiserie.features.part_machining_refs import (
    active_slots,
    check_reference_target,
    resolve_references,
)
from freecad.menuiserie.gui import task_control
from freecad.menuiserie.gui.camera import face_camera
from freecad.menuiserie.gui.task_panels import base
from freecad.menuiserie.gui.task_panels.base import (
    EDIT_TITLE,
    DeletionWatcher,
    TransactionTaskPanel,
    Widget,
    set_ok_enabled,
)
from freecad.menuiserie.gui.task_panels.machining_constraint import ConstraintSupport
from freecad.menuiserie.gui.task_panels.machining_form import MachiningForm
from freecad.menuiserie.gui.task_panels.machining_pick import Picked, ReferencePicker
from freecad.menuiserie.gui.task_panels.machining_position import piece_text
from freecad.menuiserie.gui.task_panels.machining_reference import ReferenceView
from freecad.menuiserie.gui.task_panels.machining_relative import RelativeSupport, relative_input
from freecad.menuiserie.gui.task_panels.machining_shape import make_shape_tool
from freecad.menuiserie.gui.task_panels.machining_sketch_actions import (
    SketchActions,
    document_sketches,
)
from freecad.menuiserie.gui.task_panels.machining_write import create_machinings, write_machinings
from freecad.menuiserie.gui.task_panels.weak_method import weak_method

__all__ = ["CREATE_TRANSACTIONS", "MachiningTaskPanel", "show_panel", "start_editing"]

CREATE_TRANSACTIONS: Final = {Mode.DRILL: DRILL_TITLE, Mode.CUT: CUT_TITLE}
_PICK_HINT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Cliquez une face, une pièce ou un ensemble dans la vue 3D "
    "(Alt + clic : l'ensemble de la pièce).",
)
_NOT_PICKED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Ce n'est ni une pièce de bois ni un ensemble : cliquez-en un autre."
)


class MachiningTaskPanel(TransactionTaskPanel):
    """Usinages d'une ou plusieurs pièces, créés ou modifiés à chaque saisie ; transaction,
    fermeture et surveillance du document : :mod:`base`."""

    def __init__(
        self,
        mode: Mode,
        parts: Sequence[DocumentObject] = (),
        machining: DocumentObject | None = None,
    ) -> None:
        document = machining.Document if machining is not None else parts[0].Document
        # Usinage modifié supprimé pendant la tâche (console, Édition > Supprimer) : fermeture.
        watcher: DeletionWatcher | None = None
        if machining is not None:
            watcher = DeletionWatcher(machining, partial(task_control.close_dialog, document))
        super().__init__(document, creating=machining is None, watcher=watcher)
        self.mode = mode
        self._names: list[str] = []  # usinages du panneau, relus dans le document à chaque usage
        self._applied: dict[str, Any] | None = None  # dernières valeurs écrites
        self._failed = False
        self._camera_face: Face | None = None  # face vers laquelle la caméra a été tournée
        self._picker: ReferencePicker | None = None
        self._picking: Slot | None = None  # emplacement qui attend un clic dans la vue 3D
        self._relative = RelativeSupport(self)  # cotes en pourcentage ou en fraction
        if machining is None:
            initial = default_values(mode)
            self._names = create_machinings(parts, initial)
        else:
            initial = read_values(machining)
            self._names = [machining.Name]
        self._applied = initial
        hooks = (
            self.pick_reference,
            self.detach_reference,
            self.release_dimension,
            self.fix_dimension,
        )
        self._sketching = self._sketch_actions() if mode is Mode.CUT else None
        sketch_hooks = None if self._sketching is None else self._sketching.hooks()
        self.view = MachiningForm(mode, initial, self.on_values, self._bind, hooks, sketch_hooks)
        self.form: Widget = self.view.widget
        self._constraint = ConstraintSupport(self)  # ligne « Entièrement contraint »
        self._show_references()
        self._show_sketch()
        self._show_relative()
        self._shape = make_shape_tool(
            self.machinings(),
            initial,
            apply=self._from_view,
            show_message=self.view.show_message,
            layout=self.form.layout(),
            after=self.view.position.box,
        )
        if self._shape is not None:
            self._shape.editor.relative = self._relative.hooks
            self._shape.editor.unlock = self._constraint.release
            self._constraint.attach(self._shape)
            self._shape.redisplay = self._constraint.redisplay
            self._relative.position = self._shape.position
            self.view.position.source = self._shape.position
            self.view.show_positions()  # les champs montrent les cotes des étiquettes
        self.watch_widgets(self.form)  # formulaire détruit : plus aucune saisie n'est appliquée
        if machining is not None:
            label = quoted_value(machining.Label)
            self.form.setWindowTitle(translated(EDIT_TITLE, {"label": label}))
        self._face_camera()

    # --- Objets ---------------------------------------------------------------------------

    def machinings(self) -> list[DocumentObject]:
        """Usinages du panneau qui existent encore dans le document."""
        found = (self.doc.getObject(name) for name in self._names)
        return [obj for obj in found if obj is not None]

    def _bind(self, widget: Widget, prop: str) -> Any:
        """Liaison d'expression du champ ``widget`` à la propriété ``prop`` de l'usinage de la
        première pièce (rien si elle n'existe pas) ; la liaison est gardée en vie par la ligne."""
        found = self.machinings()
        if not found or prop not in found[0].PropertiesList:
            return None
        binding = Gui.ExpressionBinding(widget)
        binding.bind(found[0], prop)
        binding.setAutoApply(True)
        # le champ lit aussi « 1/3 » et « 50 % » (un seul filtre par champ)
        relative_input(widget, prop, self._relative.typed)
        return binding

    def transparent_objects(self) -> list[DocumentObject]:
        """Pièces affichées en transparence (usinées si elles le sont) : on voit l'usinage."""
        return [shown_object(obj.Part) for obj in self.machinings() if obj.Part is not None]

    # --- Saisies --------------------------------------------------------------------------

    def on_values(self, values: dict[str, Any]) -> None:
        """Valeurs saisies : écrites dans les usinages (aperçu) ; un refus s'affiche et grise
        « OK »."""
        if self.closed or values == self._applied:
            return
        if self._shape is not None:
            values = self._shape.on_new_face(values, self._applied, self.view.load)
        try:
            write_machinings(self.machinings(), values, self._applied)
        except (TypeError, ValueError) as error:
            self._failed = True
            self.view.show_message(str(error))
            set_ok_enabled(self.form, False)
            return
        self._failed = False
        if self._shape is not None:
            self._shape.reset(values)
        self._applied = values
        if self._chosen_face() != self._camera_face:  # tournée une fois par face, jamais deux
            self._face_camera()
        self.view.show_message("")
        set_ok_enabled(self.form, True)
        self._show_sketch()
        self._show_relative()
        self.sync_styles()  # une pièce usinée a pu apparaître au recalcul

    # --- Références -----------------------------------------------------------------------

    def pick_reference(self, slot: Slot) -> None:
        """⌖ d'une cote : la vue 3D attend le clic qui désigne la pièce ou l'ensemble ; un
        second clic sur ⌖ annule la désignation."""
        if self.closed:
            return
        again = self._picking is slot
        self._stop_picking()
        if again:
            return
        self._picking = slot
        self._picker = ReferencePicker(self.doc, self._picked, self._not_picked)
        self._picker.start()
        self.view.show_picking(slot)
        self.view.show_message("")
        Gui.getMainWindow().statusBar().showMessage(translated(_PICK_HINT), 15000)

    def detach_reference(self, slot: Slot) -> None:
        """✕ d'une cote : elle reprend la valeur saisie."""
        if self.closed:
            return
        for obj in self.machinings():
            api.clear_machining_reference(obj, slot, transaction=False)
        self._after_reference()

    def _stop_picking(self) -> None:
        if self._picker is not None:
            self._picker.stop()
        self._picker, self._picking = None, None
        if not self.closed:
            self.view.show_picking(None)

    def _picked(self, picked: Picked) -> None:
        """Clic sur une cible : chaque usinage du panneau s'y réfère (aperçu en direct) ; un
        refus (boucle, pièce usinée elle-même) s'affiche et ne change rien."""
        slot = self._picking
        self._stop_picking()
        if self.closed or slot is None:
            return
        target, face = picked
        gap = float(self._applied[slot.gap_property]) if self._applied and slot.for_size else 0.0
        try:
            for obj in self.machinings():
                check_reference_target(obj, target)
            for obj in self.machinings():
                api.set_machining_reference(obj, slot, target, face, gap, transaction=False)
        except (TypeError, ValueError) as error:
            self.view.show_message(str(error))
            return
        self._after_reference()

    def _not_picked(self) -> None:
        """Clic sur autre chose qu'une pièce ou un ensemble : la désignation continue."""
        self._refuse(translated(_NOT_PICKED))

    def _after_reference(self) -> None:
        """Références changées : valeurs relues de l'usinage de la première pièce, formulaire et
        légendes remis à jour, « OK » rétabli."""
        found = self.machinings()
        if not found:
            return
        self._applied = read_values(found[0])
        self._failed = False
        self.view.show_message("")
        set_ok_enabled(self.form, True)
        self._show_references(self._applied)
        self._show_sketch()
        self._show_relative()
        self.sync_styles()

    # --- Esquisse (découpe libre, lot U-f) -------------------------------------------------

    def _sketch_actions(self) -> SketchActions:
        return SketchActions(
            self.doc,
            self.machinings,
            self._chosen_face,
            self._after_reference,
            self._refuse,
            self._finish_with_sketch,
        )

    def _face_camera(self) -> None:
        """Caméra tournée face à la face choisie de la première pièce usinée ; la face n'est
        retenue que si la caméra a tourné (sinon, nouvel essai au prochain rafraîchissement)."""
        found = self.machinings()
        face = self._chosen_face()
        if found and found[0].Part is not None and face_camera(found[0].Part, face):
            self._camera_face = face

    def _chosen_face(self) -> Face:
        """Face choisie dans le panneau (celle d'une esquisse neuve)."""
        return Face(str((self._applied or {}).get("Face", Face.Z_POS.value)))

    def _refuse(self, text: str) -> None:
        """Refus affiché sous le formulaire ; « OK » reste possible (rien n'a changé)."""
        if not self.closed:
            self.view.show_message(text)

    def _show_sketch(self) -> None:
        """Rubrique « Esquisse » remplie d'après l'usinage de la première pièce."""
        if self._sketching is None or self.closed:
            return
        sketch = self._sketching.current()
        name = "" if sketch is None else str(sketch.Name)
        self.view.show_sketch(document_sketches(self.doc), name, self._sketching.datums())

    def _finish_with_sketch(self, name: str) -> None:
        """« OK » du panneau, puis édition de l'esquisse ``name`` : différé, hors du clic qui
        détruit le formulaire."""
        QtCore.QTimer.singleShot(0, partial(weak_method(self._accept_then_edit), name))

    def _accept_then_edit(self, name: str) -> None:
        if not self.closed and name and self.accept():
            Gui.getDocument(self.doc.Name).setEdit(name)

    def _show_references(self, values: dict[str, Any] | None = None) -> None:
        """Légendes des cotes référencées de la première pièce (« = Étagère : milieu »)."""
        found = self.machinings()
        views: dict[Slot, ReferenceView] = {}
        if found:
            lost = resolve_references(found[0]).lost
            for slot in active_slots(found[0]):
                reference = api.machining_reference(found[0], slot)
                views[slot] = ReferenceView(piece_text(reference), slot in lost)
        self.view.set_references(views, values)

    def _show_relative(self) -> None:
        """Légendes « = 1/3 de la longueur » des cotes relatives."""
        self.view.show_relative(self._relative.captions())
        self._constraint.show()

    def release_dimension(self, name: str) -> None:
        """Cadenas cliqué : la cote est libérée, un refus s'affiche."""
        if not self.closed:
            self.view.show_message(self._constraint.release(name))

    def fix_dimension(self, name: str) -> None:
        """Cadenas ouvert cliqué : la cote est fixée à sa valeur du moment, un refus s'affiche."""
        if not self.closed:
            self.view.show_message(self._constraint.fix(name))

    def apply_values(self, values: dict[str, Any]) -> None:
        """Valeurs écrites comme une saisie (``RelativeHost``)."""
        self._from_view(values)

    def reload_values(self) -> None:
        """Valeurs relues du document après une expression (``RelativeHost``)."""
        self._after_reference()
        if self._shape is not None and self._applied is not None:
            self._shape.reset(self._applied)
            self._constraint.show()  # cadenas lus avec les valeurs que la vue vient de recevoir

    def _from_view(self, values: dict[str, Any]) -> None:
        """Geste dans la vue 3D écrit comme une saisie ; ``ValueError`` s'il est refusé."""
        self.view.load(values)
        self.on_values(values)
        if self._failed:
            message = self.view.message.text()
            self.view.load(self._applied or values)
            self.on_values(self._applied or values)
            raise ValueError(message)

    def watch_document(self, edited: DocumentObject | None = None) -> None:
        """Panneau affiché : poignées de la forme posées dans la vue 3D."""
        super().watch_document(edited)
        if self._shape is not None:
            self._shape.start()

    def _release_display(self) -> None:
        """Fermeture : plus d'observateur de sélection ni de poignées."""
        self._stop_picking()
        if self._shape is not None:
            self._shape.stop()

    def accept(self) -> bool:
        """« OK » : refusé tant qu'une saisie est refusée (le bouton est grisé)."""
        if self._failed:
            return False
        return super().accept()


def show_panel(mode: Mode, parts: Sequence[DocumentObject]) -> None:
    """Ouvre le panneau dans la transaction déjà ouverte, sur les pièces ``parts`` ; une
    exception (refus de l'API) abandonne la transaction avant d'être propagée."""
    base.show_panel(partial(MachiningTaskPanel, mode, tuple(parts)))


def start_editing(machining: DocumentObject) -> bool:
    """Double-clic sur un usinage : son panneau, dans la transaction « Modifier l'usinage » ;
    faux si un autre panneau est ouvert ou si l'usinage n'a plus de pièce."""
    if machining.Part is None:
        return False
    mode = Mode.DRILL if is_drilling(machining) else Mode.CUT
    return base.start_editing(
        machining.Document,
        MODIFY_TITLE,
        partial(MachiningTaskPanel, mode, (), machining),
        machining,
    )
