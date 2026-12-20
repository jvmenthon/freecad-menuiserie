# SPDX-License-Identifier: LGPL-2.1-or-later
"""Forme d'un perçage ou d'une découpe modifiée dans la vue 3D, pour le panneau « Percer » /
« Découper » (retour de jv du 2026-12-10, maquette D).

:class:`ShapeTool` réunit le contrôleur pur
(:class:`~freecad.menuiserie.core.machining.ShapeEditor`), ses poignées dans la vue
(:class:`~freecad.menuiserie.gui.shape_handles.ShapeHandles`) et la case « Coter depuis le
centre » (cochée par défaut ; décochée, les cotes de position partent des bords de la pièce
jusqu'au bord de la forme). Le panneau lui donne les valeurs saisies (:meth:`ShapeTool.reset`)
et reçoit celles d'un geste par le rappel ``apply`` (qui lève ``ValueError`` si elles sont
refusées).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final

from PySide import QtGui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import PartSize, ShapeEditor, Values, fitted_on_face
from freecad.menuiserie.core.machining.panel_position import PanelPosition
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import explain, translated
from freecad.menuiserie.features.part_machining_frames import part_size
from freecad.menuiserie.gui.shape_handles import ShapeHandles
from freecad.menuiserie.gui.task_panels.base import Widget, connect, weak_callback

__all__ = ["ShapeTool", "make_shape_tool"]

_FROM_CENTER: Final = QT_TRANSLATE_NOOP("Menuiserie", "Coter depuis le centre")
_FROM_CENTER_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Cotes de position de la vue 3D mesurées jusqu'au centre de la forme ; décochée, du bord "
    "de la pièce au bord de la forme.",
)
_HELP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Vue 3D : poignée du centre, déplacer ; poignées des côtés, changer la taille ; poignée "
    "ronde au bout de la tige, tourner (tous les 15°, Maj : au degré) ; clic sur une cote, "
    "la taper.",
)


def _nothing() -> None:
    """Rappel par défaut : rien à remettre."""


class ShapeTool:
    """Poignées et cotes de la forme de la pièce ``host`` (cotes ``size``) ; ``apply`` écrit les
    valeurs d'un geste dans le panneau ; ``show_message`` affiche un refus (vide : effacé) ;
    ``redisplay`` remet les champs et cadenas du panneau d'après les cotes de la vue 3D (case
    « Coter depuis le centre » changée). ``position`` : saisies des champs de position, faites
    comme sur les étiquettes."""

    def __init__(
        self,
        host: DocumentObject,
        size: PartSize,
        values: Values,
        apply: Callable[[Values], None],
        show_message: Callable[[str], None],
    ) -> None:
        self.editor = ShapeEditor(values, size, apply, explain)
        self.position = PanelPosition(self.editor)
        self.redisplay: Callable[[], None] = _nothing  # posé par le panneau
        self.handles = ShapeHandles(self.editor, host, size)
        self._show_message = show_message
        self.editor.changed = weak_callback(self._changed)
        self.check: Widget = QtGui.QCheckBox(translated(_FROM_CENTER))
        self.check.setObjectName("fromCenter")
        self.check.setToolTip(translated(_FROM_CENTER_TIP))
        self.check.setChecked(True)
        self.help: Widget = QtGui.QLabel(translated(_HELP))
        self.help.setWordWrap(True)
        self.help.setEnabled(False)  # même style que la légende du formulaire
        connect(self.check, "toggled(bool)", weak_callback(self._toggled))

    def _changed(self) -> None:
        self.handles.refresh()
        if self.editor.message:
            self._show_message(self.editor.message)

    def _toggled(self) -> None:
        self.editor.set_from_center(bool(self.check.isChecked()))
        self.redisplay()  # étiquettes et champs changent ensemble, la forme reste

    def on_new_face(
        self, values: Values, before: Values | None, load: Callable[[Values], None]
    ) -> Values:
        """``values`` dont la forme, si elle vient de changer de face (``before`` : valeurs
        d'avant), est ramenée sur cette face ; ``load`` remplit alors le formulaire."""
        if before is None or values.get("Face") == before.get("Face"):
            return values
        fitted = fitted_on_face(values, self.editor.size)
        if fitted != values:
            load(fitted)
        return fitted

    def reset(self, values: Values) -> None:
        """Valeurs saisies dans le panneau : poignées et cotes redessinées."""
        self.editor.reset(values)

    def start(self) -> None:
        """Poignées posées dans la vue 3D de la pièce."""
        self.handles.start()

    def stop(self) -> None:
        """Poignées retirées (fermeture du panneau)."""
        self.handles.stop()


def make_shape_tool(
    machinings: list[DocumentObject],
    values: Values,
    *,
    apply: Callable[[Values], None],
    show_message: Callable[[str], None],
    layout: Any,
    after: Widget,
) -> ShapeTool | None:
    """Outil de la forme sur la pièce du premier usinage (``apply`` : écriture des valeurs,
    ``show_message`` : message de refus), sa case et son aide posées dans ``layout`` juste
    après le widget ``after`` ; ``None`` sans pièce lisible."""
    host = machinings[0].Part if machinings else None
    if host is None:
        return None
    try:
        size = part_size(host)
    except ValueError:
        return None
    tool = ShapeTool(host, size, values, apply, show_message)
    index = layout.indexOf(after) + 1
    layout.insertWidget(index, tool.check)
    layout.insertWidget(index + 1, tool.help)
    return tool
