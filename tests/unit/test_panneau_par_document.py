# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneaux de tâche par document (FreeCAD ≥ 26.3, ADR 0082) : ``gui.task_control`` avec
FreeCAD remplacé par des doublures."""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from tests.unit.aides_freecad import imported_with_stubs


class Control:
    """``Gui.Control`` réduit : un panneau par document de l'interface."""

    def __init__(self, active: str | None) -> None:
        self.active = active  # nom du document actif
        self.dialogs: dict[str | None, Any] = {}
        self.calls: list[tuple[Any, ...]] = []

    def _key(self, gui_doc: Any) -> str | None:
        return gui_doc.name if gui_doc is not None else self.active

    def activeDialog(self, gui_doc: Any = None) -> Any:
        return self.dialogs.get(self._key(gui_doc))

    def activeTaskDialog(self, gui_doc: Any = None) -> Any:
        return ("tâche", self._key(gui_doc))

    def showDialog(self, panel: Any, gui_doc: Any = None) -> None:
        self.dialogs[self._key(gui_doc)] = panel

    def closeDialog(self, gui_doc: Any = None) -> None:
        self.calls.append(("close", self._key(gui_doc)))
        self.dialogs.pop(self._key(gui_doc), None)


@pytest.fixture
def setup() -> Iterator[tuple[Any, Control, dict[str, Any]]]:
    control = Control(active="B")
    docs = {
        name: SimpleNamespace(Name=name, getBookedTransactionID=lambda tid=tid: tid)
        for name, tid in (("A", 7), ("B", 9))
    }
    app = MagicMock()
    app.ActiveDocument = docs["B"]
    app.getActiveTransaction.return_value = ("Modifier B", 9)
    app.listDocuments.return_value = docs
    gui = MagicMock()
    gui.Control = control
    gui.getDocument.side_effect = lambda name: SimpleNamespace(name=name)
    stubs = {"FreeCAD": app, "FreeCADGui": gui}
    with imported_with_stubs("freecad.menuiserie.gui.task_control", stubs) as module:
        yield module, control, docs


def test_un_panneau_par_document(setup: Any) -> None:
    """26.3 : le panneau de A n'occupe pas B, où une autre tâche peut s'ouvrir."""
    module, control, docs = setup
    assert module.dialog_open() is False
    module.show_dialog("panneau A", docs["A"])
    assert control.dialogs == {"A": "panneau A"}
    assert module.dialog_open() is False  # document actif : B
    assert module.dialog_open(docs["A"]) is True
    module.show_dialog("panneau B", docs["B"])
    assert module.dialog_open() is True
    assert control.dialogs == {"A": "panneau A", "B": "panneau B"}
    assert (module.panel_key(), module.panel_key(docs["A"])) == ("B", "A")


def test_transaction_lue_dans_le_document_du_panneau(setup: Any) -> None:
    """26.3 : la transaction de A (identifiant 7) est vue ouverte même quand B est actif."""
    module, _control, docs = setup
    assert module.transaction_open(("Modifier A", 7), docs["A"]) is True
    assert module.transaction_open(("Modifier A", 7), docs["B"]) is False
    assert module.transaction_open(("Modifier B", 9)) is True  # sans document : l'actif
    assert module.transaction_open(None, docs["A"]) is False
    docs["A"].getBookedTransactionID = MagicMock(side_effect=ReferenceError)
    assert module.transaction_open(("Modifier A", 7), docs["A"]) is False


def test_transaction_reservee_lue_dans_son_document(setup: Any) -> None:
    """26.3 : transaction de A lue par son identifiant, nom repris du document actif s'il est
    le même, sinon le nom donné."""
    module, _control, docs = setup
    assert module.booked_transaction(docs["A"], "Créer") == ("Créer", 7)
    assert module.booked_transaction(docs["B"]) == ("Modifier B", 9)
    assert module.booked_transaction() == ("Modifier B", 9)
    docs["A"].getBookedTransactionID = lambda: 0
    assert module.booked_transaction(docs["A"]) is None
    docs["A"].getBookedTransactionID = MagicMock(side_effect=ReferenceError)
    assert module.booked_transaction(docs["A"]) is None


def test_fermeture_dans_le_document_du_panneau(setup: Any) -> None:
    module, control, docs = setup
    module.show_dialog("panneau A", docs["A"])
    module.show_dialog("tâche native B", docs["B"])
    module.close_dialog(docs["A"])
    assert control.dialogs == {"B": "tâche native B"}
    assert module.active_task_dialog(docs["B"]) == ("tâche", "B")
    module.close_dialog()  # sans document : celui du document actif
    assert control.calls[-1] == ("close", "B")


def test_document_ferme_ne_ferme_pas_le_panneau_du_document_actif(setup: Any) -> None:
    module, control, docs = setup
    module.show_dialog("tâche native B", docs["B"])
    module.Gui.getDocument.side_effect = RuntimeError("document fermé")
    module.close_dialog(docs["A"])
    assert control.dialogs == {"B": "tâche native B"}
    assert module.active_task_dialog(docs["A"]) is None
    with pytest.raises(RuntimeError, match="sans interface"):
        module.show_dialog("panneau", docs["A"])


def test_document_sans_interface(setup: Any) -> None:
    module, _control, docs = setup
    module.Gui.getDocument.side_effect = lambda name: (
        None if name == "A" else SimpleNamespace(name=name)
    )
    assert module.dialog_open(docs["A"]) is False
    module.show_dialog("panneau", docs["B"])
    assert module.dialog_open(docs["A"]) is False
    assert module.dialog_open(docs["B"]) is True


def test_fin_d_edition_sans_document() -> None:
    """``unsetEdit`` d'une pièce détruite : le panneau est parti avec son document, celui du
    document actif n'est pas fermé ; avec un document, son panneau est fermé."""
    base = MagicMock()
    stubs = {"FreeCAD": MagicMock(), "FreeCADGui": MagicMock(), "PySide": MagicMock()}
    stubs |= {"Part": MagicMock(), "pivy": MagicMock()}
    stubs["freecad.menuiserie.gui.task_panels.base"] = base
    with (
        imported_with_stubs("freecad.menuiserie.gui.view_providers.wood_part", stubs) as module,
        patch.object(module, "task_control", MagicMock()),
    ):
        assert module.end_panel_edit(0, None) is True
        assert base.finish_editing.called is False
        assert module.end_panel_edit(0, "doc") is True
        base.finish_editing.assert_called_once_with("doc")
        assert module.end_panel_edit(1, None) is None


def test_fin_d_edition_d_un_objet_detruit() -> None:
    """``unsetEdit`` d'une pièce déjà détruite : document inconnu, fermeture sans erreur."""
    stubs = {name: MagicMock() for name in ("FreeCAD", "FreeCADGui", "PySide", "Part", "pivy")}
    with imported_with_stubs("freecad.menuiserie.gui.view_providers.wood_part", stubs) as module:

        class Detruit:
            @property
            def Object(self) -> Any:  # nom imposé par FreeCAD
                raise ReferenceError("objet détruit")

        assert module._document_of(Detruit()) is None
        vivant = SimpleNamespace(Object=SimpleNamespace(Document="doc"))
        assert module._document_of(vivant) == "doc"
