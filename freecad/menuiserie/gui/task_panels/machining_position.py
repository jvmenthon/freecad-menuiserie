# SPDX-License-Identifier: LGPL-2.1-or-later
"""Rubriques « Position sur la face » et « Profondeur » du panneau « Percer » et « Découper »
(spécification § 5 et § 7, maquette A) : la face, la cote ancrée sur chaque axe (du début, centre,
de la fin + décalage, expressions permises) et la profondeur ou « Débouchant ».

Noms d'objets Qt pour les vérifications d'interface : ``face``, ``reference_U`` et ``offset_U``
(``V`` de même), ``through``, ``deep``, ``depth``.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import TYPE_CHECKING, Any, Final, Protocol

from PySide import QtGui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import (
    ANCHOR_CHOICES,
    FACE_NAMES,
    FACE_ORDER,
    MAX_OFFSET_MM,
    MAX_SIZE_MM,
    Anchor,
    Slot,
)
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.gui.task_panels.base import Widget, connect, weak_callback
from freecad.menuiserie.gui.task_panels.machining_fields import (
    Binder,
    Callback,
    Hooks,
    axis_words,
    quantity,
    relative_label,
)
from freecad.menuiserie.gui.task_panels.machining_reference import (
    ReferenceControl,
    ReferenceView,
    reference_caption,
)
from freecad.menuiserie.gui.task_panels.machining_widgets import LockButton

if TYPE_CHECKING:
    from freecad.menuiserie.features.part_machining_refs import MachiningReference

__all__ = [
    "PROPOSED_DEPTH_MM",
    "DepthBox",
    "PositionBox",
    "PositionSource",
    "face_text",
    "piece_text",
]

_POSITION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Position sur la face")
_FACE_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Face du repère de la pièce (pas du monde) : l'usinage reste au même endroit de la matière "
    "si la pièce tourne.",
)
_OFFSET_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Cote de l'étiquette de la vue 3D que désigne la référence (du bord de la pièce au bord de "
    "la forme, ou à son centre si « Coter depuis le centre » est cochée) ; depuis le milieu, "
    "positive dans le sens de l'axe. Accepte une expression (=).",
)
_DEPTH: Final = QT_TRANSLATE_NOOP("Menuiserie", "Profondeur")
_THROUGH: Final = QT_TRANSLATE_NOOP("Menuiserie", "Débouchant")
_THROUGH_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Traverse la pièce de part en part, quelle que soit son épaisseur."
)
PROPOSED_DEPTH_MM: Final = 10.0  # profondeur proposée en quittant « Débouchant »
_MINUS: Final = chr(0x2212)  # signe moins typographique des codes de face (Z-, Y-, X-)


def _nothing() -> None:
    """Rappel par défaut : rien à faire."""


def _compact(combo: QtGui.QComboBox) -> None:
    """Liste dont la largeur ne suit pas son plus long libellé (le panneau tient dans la zone
    des tâches)."""
    combo.setSizeAdjustPolicy(
        QtGui.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
    )
    combo.setMinimumContentsLength(8)


def face_text(face: str) -> str:
    """Nom d'une face avec son code du repère de la pièce : « Parement (Z+) »."""
    names = {member.value: translated(name) for member, name in FACE_NAMES.items()}
    return f"{names[face]} ({face.replace('-', _MINUS)})"


def piece_text(reference: MachiningReference | None) -> str:
    """Nom de la pièce ou de l'ensemble référencé, avec sa face : « Étagère, Parement (Z+) » ;
    vide si la pièce n'existe plus."""
    if reference is None:
        return ""
    label = str(reference.target.Label)
    return label if reference.face is None else f"{label}, {face_text(reference.face.value)}"


class PositionSource(Protocol):
    """Ce que la vue 3D sait de la position (``PanelPosition``) : les valeurs que les champs
    montrent et les saisies qu'ils lui confient. Une saisie rend ``None`` si le champ garde son
    rôle d'avant (le panneau écrit la valeur lui-même), sinon vrai si elle est appliquée."""

    def shown(self, values: dict[str, Any]) -> dict[str, float]:
        """Valeur montrée par le champ de chaque axe pour ``values``."""

    def value(self, axis: int, value: float) -> bool | None:
        """``value`` mm tapée dans le champ de l'axe ``axis`` (0 : u, 1 : v)."""

    def reference(self, axis: int, reference: Anchor) -> bool | None:
        """Référence choisie dans la liste de l'axe ``axis``."""


class PositionBox:
    """Face et cotes ancrées sur u et v. ``on_change`` est rappelé à chaque saisie finie ;
    ``bind`` lie les décalages aux propriétés de l'usinage (expressions)."""

    def __init__(
        self, on_change: Callback, bind: Binder | None = None, hooks: Hooks | None = None
    ) -> None:
        changed = weak_callback(on_change)
        self._init_state(changed)
        self.box = QtGui.QGroupBox(translated(_POSITION))
        self.box.setObjectName("positionBox")
        grid = QtGui.QGridLayout(self.box)
        grid.setColumnStretch(1, 1)
        self.face = QtGui.QComboBox()
        self.face.setObjectName("face")
        self.face.setToolTip(translated(_FACE_TIP))
        _compact(self.face)
        for member in FACE_ORDER:
            self.face.addItem(face_text(member.value), member.value)
        connect(self.face, "currentIndexChanged(int)", changed)
        grid.addWidget(self.face, 0, 0, 1, 3)
        chosen = (weak_callback(self._u_chosen), weak_callback(self._v_chosen))
        typed = (weak_callback(self._u_typed), weak_callback(self._v_typed))
        self.rows: dict[str, tuple[Widget, Widget, Widget]] = {}
        self.controls: dict[str, ReferenceControl] = {}
        self.relatives: dict[str, QtGui.QLabel] = {}  # « = 1/3 de la longueur » sous chaque cote
        self.bindings: list[Any] = []
        self.locks: dict[str, LockButton] = {}  # cadenas des cotes fixées, par axe (U, V)
        self.fixed: set[str] = set()
        self.free: set[str] = set()
        self.computed: dict[str, str] = {}  # cote calculée : infobulle de son cadenas
        for index, axis in enumerate(("U", "V")):
            line = (
                1 + 4 * index
            )  # libellé (avec ⌖ ou ✕), légende de la référence, cote, légende relative
            caption = QtGui.QLabel(axis_words("Z+")[axis])
            reference = QtGui.QComboBox()
            reference.setObjectName(f"reference_{axis}")
            _compact(reference)
            for value, text in ANCHOR_CHOICES:
                reference.addItem(translated(text), value)
            offset = quantity(f"offset_{axis}", "mm", -MAX_OFFSET_MM, MAX_OFFSET_MM)
            offset.setToolTip(translated(_OFFSET_TIP))
            connect(reference, "currentIndexChanged(int)", chosen[index])
            connect(offset, "valueChanged(double)", typed[index])
            if bind is not None:
                self.bindings.append(bind(offset, f"{axis}Offset"))
            grid.addWidget(caption, line, 0, 1, 2)
            if hooks is not None:
                control = ReferenceControl(Slot(axis), axis, *hooks[:2])
                grid.addWidget(control.pick, line, 2)
                grid.addWidget(control.detach, line, 2)
                grid.addWidget(control.caption, line + 1, 0, 1, 3)
                self.controls[axis] = control
            grid.addWidget(reference, line + 2, 0)
            grid.addWidget(offset, line + 2, 1, 1, 2)
            self.locks[axis] = LockButton(f"{axis}Offset", *(() if hooks is None else hooks[2:4]))
            grid.addWidget(self.locks[axis].widget, line + 2, 3)
            self.relatives[axis] = relative_label()
            grid.addWidget(self.relatives[axis], line + 3, 1, 1, 2)
            self.rows[axis] = (caption, reference, offset)

    def _init_state(self, changed: Callback) -> None:
        self._changed = changed
        self.source: PositionSource | None = None  # cotes de la vue 3D, une fois la forme connue
        self.refresh: Callback = _nothing  # remet les champs aux valeurs du formulaire (refus)
        self._writing = False
        self._stored: dict[
            str, float
        ] = {}  # décalages enregistrés des champs qui montrent une cote

    def read(self) -> dict[str, Any]:
        """Face et cotes ancrées saisies, sous les noms des propriétés de l'usinage ; un champ qui
        montre la cote d'une étiquette rend le décalage enregistré, pas ce qu'il montre."""
        values: dict[str, Any] = {"Face": str(self.face.currentData())}
        for axis, (_caption, reference, offset) in self.rows.items():
            values[f"{axis}Reference"] = str(reference.currentData())
            prop = f"{axis}Offset"
            values[prop] = self._stored.get(prop, float(offset.property("rawValue")))
        return values

    def write(self, values: dict[str, Any], referenced: Collection[Slot] = ()) -> None:
        """Champs remplis d'après ``values`` : chaque champ montre la cote de l'étiquette que sa
        référence désigne (``source``), sauf pour une position qui suit une autre pièce
        (``referenced``) ; signaux du formulaire à bloquer par l'appelant (garde)."""
        shown = {} if self.source is None else self.source.shown(values)
        self.face.setCurrentIndex(max(self.face.findData(values["Face"]), 0))
        words = axis_words(str(values["Face"]))
        self._writing = True
        try:
            for axis, (caption, reference, offset) in self.rows.items():
                prop = f"{axis}Offset"
                stored = float(values[prop])
                caption.setText(words[axis])
                reference.setCurrentIndex(max(reference.findData(values[f"{axis}Reference"]), 0))
                if prop in shown and Slot(axis) not in referenced:
                    self._stored[prop] = stored
                else:
                    self._stored.pop(prop, None)
                offset.setProperty("rawValue", shown[prop] if prop in self._stored else stored)
        finally:
            self._writing = False

    # --- Saisies ----------------------------------------------------------------------------

    def _u_typed(self) -> None:
        self._typed("U")

    def _v_typed(self) -> None:
        self._typed("V")

    def _u_chosen(self) -> None:
        self._chosen("U")

    def _v_chosen(self) -> None:
        self._chosen("V")

    def _typed(self, axis: str) -> None:
        """Cote tapée dans le champ de ``axis`` : confiée à la vue 3D (comme sur l'étiquette) si le
        champ montre une cote, sinon lue telle quelle par le formulaire."""
        if self._writing:
            return
        if f"{axis}Offset" not in self._stored or self.source is None:
            self._changed()
            return
        value = float(self.rows[axis][2].property("rawValue"))
        self.source.value("UV".index(axis), value)
        self.refresh()

    def _chosen(self, axis: str) -> None:
        """Référence choisie dans la liste de ``axis`` : l'étiquette définie change sans déplacer
        la forme (vue 3D), sinon le formulaire lit le choix."""
        if self._writing:
            return
        source, reference = self.source, self.rows[axis][1]
        if source is None or f"{axis}Offset" not in self._stored:
            self._changed()
            return
        source.reference("UV".index(axis), Anchor(str(reference.currentData())))
        self.refresh()

    def show_axes(self, used_u: bool, used_v: bool) -> None:
        """Seuls les axes dont la cote sert sont montrés ; aucun : la rubrique est masquée (le
        coin et l'encoche de coin n'ont pas de position)."""
        for axis, used in (("U", used_u), ("V", used_v)):
            for widget in self.rows[axis]:
                widget.setVisible(used)
            if axis in self.controls:
                self.controls[axis].set_available(used)
            self.relatives[axis].setVisible(used and bool(self.relatives[axis].text()))
            lock = self.locks[axis]
            tip = self.computed.get(lock.prop)
            lock.show(lock.prop in self.fixed, lock.prop in self.free, used, tip)
        self.box.setVisible(used_u or used_v)
        self.face.setVisible(True)

    def show_fixed(
        self,
        names: Collection[str],
        free: Collection[str] = (),
        computed: Mapping[str, str] | None = None,
    ) -> None:
        """Cadenas des positions fixées (``names``, fermé) et libres (``free``, ouvert) montrés à
        droite de leur cote ; une position calculée (``computed``, avec son infobulle) n'est pas
        modifiable."""
        self.fixed, self.free, self.computed = set(names), set(free), dict(computed or {})
        for axis, lock in self.locks.items():
            shown = not self.rows[axis][2].isHidden()
            tip = self.computed.get(lock.prop)
            lock.show(lock.prop in self.fixed, lock.prop in self.free, shown, tip)
            self.rows[axis][2].setEnabled(tip is None)

    def show_relative(self, captions: dict[str, str]) -> None:
        """Légende « = 1/3 de la longueur » sous chaque cote relative (``captions`` : propriété →
        texte, vide : effacée)."""
        for axis, label in self.relatives.items():
            text = captions.get(f"{axis}Offset", "")
            label.setText(text)
            label.setVisible(bool(text) and not self.rows[axis][2].isHidden())

    def show_references(self, views: dict[Slot, ReferenceView], values: dict[str, Any]) -> None:
        """Légende « = <pièce> : début / milieu / fin (+ décalage) » des positions référencées
        (``views``) ; les axes libres reprennent leur cote."""
        for axis, control in self.controls.items():
            view = views.get(Slot(axis))
            text = ""
            if view is not None:
                anchor, offset = values[f"{axis}Reference"], float(values[f"{axis}Offset"])
                text = reference_caption(Slot(axis), view, anchor, offset)
            control.show_reference(text, lost=view is not None and view.lost)


class DepthBox:
    """Profondeur : « Débouchant » ou une profondeur en mm (0 = débouchant dans l'objet)."""

    def __init__(self, on_change: Callback, bind: Binder | None = None) -> None:
        changed = weak_callback(on_change)
        self.box = QtGui.QGroupBox(translated(_DEPTH))
        self.box.setObjectName("depthBox")
        grid = QtGui.QGridLayout(self.box)
        self.through = QtGui.QRadioButton(translated(_THROUGH))
        self.through.setObjectName("through")
        self.through.setToolTip(translated(_THROUGH_TIP))
        self.deep = QtGui.QRadioButton(translated(_DEPTH))
        self.deep.setObjectName("deep")
        self.depth = quantity("depth", "mm", 0.0, MAX_SIZE_MM)
        self.binding = bind(self.depth, "Depth") if bind is not None else None
        grid.addWidget(self.through, 0, 0)
        grid.addWidget(self.deep, 0, 1)
        grid.addWidget(self.depth, 1, 0, 1, 2)
        self._changed = changed
        connect(self.through, "clicked()", self._through_chosen)
        connect(self.deep, "clicked()", self._depth_chosen)
        connect(self.depth, "valueChanged(double)", changed)

    def _through_chosen(self) -> None:
        self.depth.setEnabled(False)
        self._changed()

    def _depth_chosen(self) -> None:
        """« Profondeur » choisie : le champ s'active, avec une profondeur proposée s'il est à 0
        (0 voudrait dire « débouchant »)."""
        self.depth.setEnabled(True)
        if float(self.depth.property("rawValue")) <= 0.0:
            self.depth.setProperty("rawValue", PROPOSED_DEPTH_MM)
        self._changed()

    def read(self) -> float:
        """Profondeur saisie en mm ; 0 si « Débouchant » est choisi."""
        return 0.0 if self.through.isChecked() else float(self.depth.property("rawValue"))

    def write(self, depth: float) -> None:
        """Choix rempli d'après ``depth`` (0 : « Débouchant »), signaux bloqués par l'appelant."""
        is_through = depth <= 0.0
        self.through.setChecked(is_through)
        self.deep.setChecked(not is_through)
        self.depth.setProperty("rawValue", PROPOSED_DEPTH_MM if is_through else depth)
        self.depth.setEnabled(not is_through)
