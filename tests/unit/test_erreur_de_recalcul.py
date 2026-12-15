# SPDX-License-Identifier: LGPL-2.1-or-later
"""Erreur d'un recalcul (recette de jv, assemblage défait par un glissement) : FreeCAD imprime la
trace de toute exception levée par ``execute()`` avec ses causes ; le message d'un assemblage
impossible ne doit donc y figurer qu'une fois (pas de chaînage gabarit puis texte traduit)."""

from __future__ import annotations

import traceback
from collections.abc import Iterator
from types import ModuleType

import pytest

from freecad.menuiserie.core.i18n import TemplatedError
from tests.unit.aides_freecad import simulated_freecad

TEMPLATE = "Queue d'aronde : la pièce à griffes doit arriver à fleur de la face extérieure."


@pytest.fixture
def i18n(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    with simulated_freecad(monkeypatch):
        from freecad.menuiserie.features import i18n as module

        yield module


def printed(error: BaseException) -> str:
    """Texte de la trace comme FreeCAD l'imprime (causes et contextes compris)."""
    return "".join(traceback.format_exception(error))


def test_le_message_d_un_assemblage_impossible_n_est_imprime_qu_une_fois(i18n: ModuleType) -> None:
    with pytest.raises(ValueError, match="fleur") as raised, i18n.translated_errors():
        raise TemplatedError(TEMPLATE, {})
    assert raised.value.__cause__ is None and raised.value.__suppress_context__
    assert printed(raised.value).count(TEMPLATE) == 1


def test_les_autres_erreurs_passent_sans_changement(i18n: ModuleType) -> None:
    with pytest.raises(KeyError), i18n.translated_errors():
        raise KeyError("x")


ENGLISH = {
    "Fichier des dimensions personnelles invalide : {reason}.": (
        "Invalid dimensions file: {reason}."
    ),
    "trop de valeurs": "too many values",
    "épaisseur hors de {min} à {max} mm": "thickness outside {min} to {max} mm",
    "JSON illisible ({kind})": "unreadable JSON ({kind})",
}


def _in_english(module: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        module.App.Qt, "translate", lambda _context, text: ENGLISH.get(text, text), raising=False
    )


def test_le_motif_de_refus_du_fichier_des_dimensions_est_traduit(
    i18n: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M2 : le motif (``{reason}``) est un gabarit traduit à part, rempli par ses paramètres."""
    from freecad.menuiserie.core.user_dimensions import dimensions_from_text

    _in_english(i18n, monkeypatch)
    with pytest.raises(ValueError) as too_many, i18n.translated_errors():
        dimensions_from_text('{"format": 1, "sheets": ' + str([[1000, 500]] * 51) + "}")
    assert str(too_many.value) == "Invalid dimensions file: too many values."
    with pytest.raises(ValueError) as out_of_range, i18n.translated_errors():
        dimensions_from_text('{"format": 2, "thicknesses": {"chene": [0.001]}}')
    assert str(out_of_range.value).startswith("Invalid dimensions file: thickness outside ")
    assert str(out_of_range.value).endswith(" mm.")
    with pytest.raises(ValueError) as unreadable, i18n.translated_errors():
        dimensions_from_text("{")
    assert str(unreadable.value) == "Invalid dimensions file: unreadable JSON (JSONDecodeError)."


def test_les_motifs_sans_traduction_restent_en_francais(i18n: ModuleType) -> None:
    from freecad.menuiserie.core.user_dimensions import dimensions_from_text

    with (
        pytest.raises(ValueError, match=r"invalide : JSON illisible \(JSONDecodeError\)\."),
        i18n.translated_errors(),
    ):
        dimensions_from_text("{")


def test_noms_d_arete_et_de_faces_traduits_dans_les_messages(
    i18n: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """c5 : « dessus-avant » et les faces citées sont des gabarits marqués, traduits à
    l'affichage ; un rang d'arête native (« n° 7 », déjà traduit) reste tel quel."""
    from freecad.menuiserie.core.edges._cut import BAD_SIZE, TOO_BIG

    english = {"dessus": "top", "avant": "front", "gauche": "left"}
    monkeypatch.setattr(
        i18n.App.Qt, "translate", lambda _c, text: english.get(text, text), raising=False
    )
    assert i18n.edge_text("dessus-avant") == "top-front"
    assert i18n.edge_text("n° 7") == "n° 7"
    assert i18n.edge_text("dessus-inconnu") == "dessus-inconnu"
    too_big = TemplatedError(
        TOO_BIG,
        {"edge": "dessus-avant", "first": "5", "first_face": "dessus", "second": "4",
         "second_face": "gauche"},
    )  # fmt: skip
    message = i18n.templated_message(too_big)
    assert "top-front" in message and "top" in message and "left" in message
    assert "dessus" not in message and "gauche" not in message
    bad = i18n.templated_message(TemplatedError(BAD_SIZE, {"edge": "avant-gauche", "minimum": "1"}))
    assert "front-left" in bad
