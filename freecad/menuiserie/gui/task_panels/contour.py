# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneau de tâche « Contour » (spécification § 5 ter, lot U-g, maquette C de jv, ADR 0083
décision 7) : modifier le contour d'une pièce en glissant ses points dans la vue 3D ou en
saisissant la position ancrée du point actif.

L'aperçu est l'objet réel (usinage de famille ``contour``), dans la transaction ouverte par la
commande (création) ou par :func:`start_editing` (double-clic) : « OK » la valide en une seule
entrée d'annulation, « Annuler » l'abandonne. Les poignées (``gui/contour_handles``) et
les champs n'écrivent que les propriétés de l'usinage, par l'API (``make_contour``,
``set_contour``), jamais la forme. Un geste qui rendrait le contour impossible
est refusé : message sous les champs, dernière forme valide gardée.
"""

from __future__ import annotations

from functools import partial
from typing import Final

from freecad.menuiserie import api
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import (
    ContourCut,
    ContourEditor,
    with_offset,
    with_radius,
    with_reference,
)
from freecad.menuiserie.core.machining.constraint import merged_fixed, point_name
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import explain
from freecad.menuiserie.features.machining_titles import MODIFY_TITLE
from freecad.menuiserie.features.part_machining import is_contour
from freecad.menuiserie.features.part_machining_fixed import stored_fixed
from freecad.menuiserie.features.part_machining_frames import part_size
from freecad.menuiserie.gui import task_control
from freecad.menuiserie.gui.camera import face_camera
from freecad.menuiserie.gui.contour_handles import ContourHandles
from freecad.menuiserie.gui.task_panels import base
from freecad.menuiserie.gui.task_panels.base import DeletionWatcher, TransactionTaskPanel
from freecad.menuiserie.gui.task_panels.constraint_line import ConstraintLine
from freecad.menuiserie.gui.task_panels.contour_form import ContourForm

__all__ = ["CREATE_TRANSACTION", "ContourTaskPanel", "show_panel", "start_editing"]

CREATE_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Contour")
_EPSILON: Final = 1e-9


class ContourTaskPanel(TransactionTaskPanel):
    """Contour d'une pièce : créé à l'ouverture (ou rouvert), modifié à chaque geste ou saisie ;
    transaction, fermeture et surveillance du document : :mod:`base`."""

    def __init__(self, host: DocumentObject, machining: DocumentObject | None = None) -> None:
        watcher = (
            None
            if machining is None
            else DeletionWatcher(machining, partial(task_control.close_dialog, machining.Document))
        )
        super().__init__(host.Document, creating=machining is None, watcher=watcher)
        if machining is None:
            machining = api.make_contour(host, transaction=False)
        self._name = machining.Name
        cut = api.machining_contour(machining) or ContourCut()
        self.editor = ContourEditor(cut, part_size(host), self._write, explain)
        self.editor.fixed = tuple(stored_fixed(machining))
        self._host = host
        self.handles = ContourHandles(self.editor, host)
        self.view = ContourForm(str(host.Label), self.on_values, self.release_axis)
        self.form = self.view.widget
        self._line = ConstraintLine(self.form.layout(), self.handles.flash)
        self.editor.changed = self._changed
        self.editor.focus = self.view.focus_offset
        self._changed()
        self.watch_widgets(self.form)

    # --- Objet ----------------------------------------------------------------------------

    def machining(self) -> DocumentObject | None:
        """Usinage du panneau s'il existe encore dans le document."""
        return self.doc.getObject(self._name)

    def _write(self, cut: ContourCut) -> None:
        """Contour écrit dans l'usinage (aperçu) ; ``ValueError`` (document) si refusé."""
        obj = self.machining()
        if obj is not None and not self.closed:
            api.set_contour(obj, cut, fixed=self.editor.fixed, transaction=False)
            self.sync_styles()  # une pièce usinée a pu apparaître au recalcul

    # --- Champs et poignées -----------------------------------------------------------------

    def _changed(self) -> None:
        """Champs, message et poignées remis d'après le contrôleur."""
        if self.closed:
            return
        editor = self.editor
        self.view.show_point(editor.active + 1, editor.cut.points[editor.active])
        self.view.show_message(editor.message)
        self._line.show(editor.constraint())
        self.view.show_locks({axis for rank, axis in editor.fixed_axes() if rank == editor.active})
        self.handles.refresh()

    def release_axis(self, name: str) -> None:
        """Cadenas d'un champ du point actif cliqué (``U`` ou ``V``) : la cote est libérée."""
        if not self.closed:
            self.editor.release_axis("UV".index(name))

    def on_values(self) -> None:
        """Champ saisi : écrit dans le point actif (aperçu) ; un refus s'affiche et les champs
        reprennent la dernière valeur valide."""
        if self.closed:
            return
        editor, size = self.editor, self.editor.size
        index, point = editor.active, editor.cut.points[editor.active]
        u_ref, u_offset, v_ref, v_offset, radius = self.view.read()
        cut, typed = editor.cut, []
        for axis, (reference, offset, current) in enumerate(
            ((u_ref, u_offset, point.u), (v_ref, v_offset, point.v))
        ):
            if reference is not current.reference:
                cut = with_reference(cut, size, index, axis, reference)
                typed.append(point_name(index, axis))
            elif abs(offset - current.offset) > _EPSILON:
                cut = with_offset(cut, index, axis, offset)
                typed.append(point_name(index, axis))
        if abs(radius - point.radius) > _EPSILON:
            cut = with_radius(cut, index, radius)
        if cut != editor.cut:
            editor.propose(cut, merged_fixed(editor.fixed, typed))
        else:  # retour à la forme valide affichée : le refus précédent n'a plus lieu d'être
            editor.dismiss_message()

    # --- Affichage et fermeture ---------------------------------------------------------------

    def watch_document(self, edited: DocumentObject | None = None) -> None:
        """Panneau affiché : poignées posées dans la vue 3D."""
        super().watch_document(edited)
        face_camera(self._host, self.editor.cut.face)
        self.handles.start()

    def _release_display(self) -> None:
        """Fermeture : plus de poignées ni de filtre d'évènements."""
        self.handles.stop()


def show_panel(host: DocumentObject) -> None:
    """Ouvre le panneau dans la transaction déjà ouverte par la commande : le contour existant de
    ``host`` s'il en a un, sinon un contour neuf (les quatre coins). Une exception (refus de l'API)
    abandonne la transaction avant d'être propagée."""
    base.show_panel(partial(ContourTaskPanel, host, api.contour_machining(host)))


def start_editing(machining: DocumentObject) -> bool:
    """Double-clic sur un contour : son panneau, dans la transaction « Modifier l'usinage » ;
    faux si un autre panneau est ouvert, si l'usinage n'est pas un contour ou n'a plus de pièce."""
    if machining.Part is None or not is_contour(machining):
        return False
    return base.start_editing(
        machining.Document,
        MODIFY_TITLE,
        partial(ContourTaskPanel, machining.Part, machining),
        machining,
    )
