# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneau de tâche du gabarit « Caisson » (J4d, critère K6 ; ADR 0010).

Le panneau règle les paramètres du caisson (cotes, épaisseurs, étagères, matériaux, assemblage
des côtés) et montre aussitôt le caisson obtenu (aperçu). Chaque saisie abandonne la
transaction « Créer un caisson » (le caisson précédent disparaît), la rouvre et recrée le
caisson par :func:`freecad.menuiserie.api.make_carcass` : il n'y a jamais qu'un caisson et
qu'une transaction. Les flèches, anneaux et poignées de la vue 3D (ADR 0038) suivent le caisson
d'aperçu, dont la position donnée à la souris est gardée d'un aperçu à l'autre. « OK » la valide
(une entrée d'annulation), « Annuler » l'abandonne (aucun objet ne reste). Des paramètres
refusés s'affichent dans le panneau ; « OK » reste alors sans effet.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import partial
from typing import Any, Final

import FreeCAD as App
from PySide import QtCore, QtGui

from freecad.menuiserie import api, icon_path
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.templates.carcass import MAX_SHELVES, CarcassJoinery, CarcassParams
from freecad.menuiserie.features.freecad_types import Document, DocumentObject
from freecad.menuiserie.features.furniture_container import own_std_part
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.template_settings import carcass_proposals, record_carcass_used
from freecad.menuiserie.gui import task_control
from freecad.menuiserie.gui.task_panels import base
from freecad.menuiserie.gui.task_panels.base import (
    TransactionTaskPanel,
    close_transaction,
    connect,
)
from freecad.menuiserie.gui.task_panels.form_fields import (
    build_preview,
    clear_selection_later,
    combo,
    length_field,
    material_box,
)
from freecad.menuiserie.gui.task_panels.wood_part_drag import PanelDrag

FORM_NAME: Final = "CarcassTaskPanel"
ICON: Final = "Menuiserie_Carcass.svg"
CREATE_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Créer un caisson")
_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Nouveau caisson")
_LENGTHS: Final = {  # champ de CarcassParams → libellé
    "width": QT_TRANSLATE_NOOP("Menuiserie", "Largeur"),
    "depth": QT_TRANSLATE_NOOP("Menuiserie", "Profondeur"),
    "height": QT_TRANSLATE_NOOP("Menuiserie", "Hauteur"),
    "thickness": QT_TRANSLATE_NOOP("Menuiserie", "Épaisseur des panneaux"),
    "back_thickness": QT_TRANSLATE_NOOP("Menuiserie", "Épaisseur du fond"),
    "rabbet_depth": QT_TRANSLATE_NOOP("Menuiserie", "Profondeur de la feuillure"),
}
_SHELVES: Final = QT_TRANSLATE_NOOP("Menuiserie", "Étagères")
_MATERIALS: Final = {
    "material_id": QT_TRANSLATE_NOOP("Menuiserie", "Matériau des panneaux"),
    "back_material_id": QT_TRANSLATE_NOOP("Menuiserie", "Matériau du fond"),
}
_JOINERY: Final = QT_TRANSLATE_NOOP("Menuiserie", "Assemblage des côtés")
_JOINERIES: Final = {
    CarcassJoinery.DOWELS: QT_TRANSLATE_NOOP("Menuiserie", "Tourillons"),
    CarcassJoinery.NONE: QT_TRANSLATE_NOOP("Menuiserie", "Aucun (pièces aboutées)"),
}
_UNEXPECTED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Le caisson n'a pas pu être construit avec ces paramètres ({reason}). Modifiez une cote ou "
    "une épaisseur.",
)
_GESTURE_FIELDS: Final = ("width", "depth", "height")  # cotes changées à la souris
_ERROR_STYLE: Final = "color: #c0392b;"


class CarcassTaskPanel(TransactionTaskPanel):
    """Paramètres du caisson et aperçu, dans la transaction ouverte par la commande ;
    transaction, fermeture et surveillance du document : :mod:`base`."""

    def __init__(self, doc: Document) -> None:
        super().__init__(doc, creating=True)
        self.furniture: DocumentObject | None = None
        self._accepted: dict[str, Any] = {}  # saisies validées, lues avant la fermeture du panneau
        self._last_placement: App.Placement | None = None
        self.form = QtGui.QWidget()
        self.form.setObjectName(FORM_NAME)
        self.form.setWindowIcon(QtGui.QIcon(icon_path(ICON)))
        self.form.setWindowTitle(translated(_TITLE))
        layout = QtGui.QFormLayout(self.form)
        defaults = CarcassParams()
        proposed = {**{name: getattr(defaults, name) for name in _LENGTHS}, **carcass_proposals()}
        self._lengths = {
            name: length_field(layout, name, label, proposed[name], self.rebuild)
            for name, label in _LENGTHS.items()
        }
        self._shelves = QtGui.QSpinBox()
        self._shelves.setObjectName("shelf_count")
        self._shelves.setRange(0, MAX_SHELVES)
        self._shelves.setKeyboardTracking(False)  # aperçu à la fin de la saisie
        self._shelves.setValue(defaults.shelf_count)
        connect(self._shelves, "valueChanged(int)", self.rebuild)
        layout.addRow(translated(_SHELVES), self._shelves)
        self._choices = {
            name: material_box(layout, name, label, getattr(defaults, name), self.rebuild)
            for name, label in _MATERIALS.items()
        }
        self._choices["joinery"] = combo(
            layout, "joinery", _JOINERY, {k.value: translated(v) for k, v in _JOINERIES.items()}
        )
        connect(self._choices["joinery"], "currentIndexChanged(int)", self.rebuild)
        self._error = QtGui.QLabel()
        self._error.setObjectName("errorLabel")
        self._error.setWordWrap(True)
        self._error.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self._error.setStyleSheet(_ERROR_STYLE)
        layout.addRow(self._error)
        # Flèches, anneaux et poignées dans la vue 3D (ADR 0038) ; étiquette cliquée : son champ.
        self._drag = PanelDrag(self, follow=True, size_fields=_GESTURE_FIELDS)
        self.rebuild()

    # --- Aperçu ---------------------------------------------------------------------------

    def values(self) -> dict[str, Any]:
        """Paramètres saisis, par champ de :class:`CarcassParams`."""
        values: dict[str, Any] = {
            name: float(field.property("rawValue")) for name, field in self._lengths.items()
        }
        values["shelf_count"] = int(self._shelves.value())
        for name, box in self._choices.items():
            values[name] = str(box.itemData(box.currentIndex()))
        return values

    def rebuild(self, *_changed: object) -> None:
        """Caisson précédent abandonné avec sa transaction, puis recréé dans une transaction
        rouverte ; un refus s'affiche sous les champs. Une erreur inattendue (noyau
        géométrique) ou un objet créé en erreur abandonne aussi l'aperçu : rien ne reste."""
        moved = self._placement() or self._last_placement
        self._last_placement = moved  # gardée même si cet aperçu est refusé
        self._drag.follow(None)  # aucune référence à l'ancien caisson pendant la recréation
        self._restart()
        self.furniture, message = build_preview(
            self.doc, partial(self._build, moved), self._restart, _UNEXPECTED
        )
        self._error.setText(message)
        self._error.setVisible(bool(message))
        self._drag.follow(self.furniture)

    def _build(self, moved: App.Placement | None) -> tuple[Any, Sequence[str]]:
        """Caisson d'aperçu, remis à la position donnée à la souris."""
        params = CarcassParams(**self.values())
        furniture, notices = api.make_carcass(self.doc, params)
        part = own_std_part(furniture)
        if part is not None and moved is not None:
            part.Placement = moved
        return furniture, notices

    def _placement(self) -> App.Placement | None:
        """Placement du Std Part du caisson d'aperçu (déplacé ou tourné à la souris)."""
        try:
            part = own_std_part(self.furniture) if self.furniture is not None else None
            return None if part is None else App.Placement(part.Placement)
        except (ReferenceError, RuntimeError):  # objet déjà détruit
            return None

    def after_drag(self) -> None:
        """Geste dans la vue 3D : cotes relues par les champs (sans refaire l'aperçu)."""
        furniture = self.furniture
        if furniture is None:
            return
        try:
            values = {n: getattr(furniture, n.capitalize()).Value for n in _GESTURE_FIELDS}
        except (AttributeError, ReferenceError, RuntimeError):  # objet détruit pendant le geste
            return
        for name, value in values.items():
            field = self._lengths[name]
            field.blockSignals(True)  # pas de nouvel aperçu : le caisson est déjà à cette cote
            try:
                field.setProperty("rawValue", value)
            finally:
                field.blockSignals(False)
        self._last_placement = self._placement() or self._last_placement

    def _restart(self) -> None:
        """Transaction abandonnée (l'aperçu disparaît) puis rouverte, vide."""
        close_transaction(self._transaction, abort=True, doc=self.doc)
        self.doc.openTransaction(translated(CREATE_TRANSACTION))
        self._transaction = task_control.booked_transaction(
            self.doc, translated(CREATE_TRANSACTION)
        )

    # --- Cycle de vie (FreeCAD) -----------------------------------------------------------

    def _before_commit(self) -> None:
        """Saisies gardées avant que la fermeture ne détruise les champs."""
        self._accepted = self.values()

    def _after_accept(self) -> None:
        """Cotes du caisson validé retenues pour « Dernier utilisé » (réglages de l'atelier)."""
        record_carcass_used(self._accepted)

    def accept(self) -> bool:
        """« OK » : la transaction devient une seule entrée d'annulation ; sans caisson
        (paramètres refusés), le panneau reste ouvert."""
        if self.furniture is None:
            return False
        accepted = super().accept()
        clear_selection_later(self.doc.Name)
        return accepted


def show_panel(doc: Document) -> None:
    """Ouvre le panneau dans la transaction de la commande ; une exception l'abandonne."""
    base.show_panel(partial(CarcassTaskPanel, doc))
