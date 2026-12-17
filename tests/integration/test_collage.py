# SPDX-License-Identifier: LGPL-2.1-or-later
"""Collage dans le document (lot GL, ADR 0085 décision 7) : objet, nom, forme vide, pièces
usinées et liste de débit inchangées, assemblage défait sans erreur FreeCAD quand on écarte une
pièce puis valide quand on la remet, annuler / rétablir. Réouverture, volumes et annulation de la
création sont aussi couverts avec les autres types (``test_assemblages_types*.py``)."""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from typing import Any

import pytest

from tests.etat_objets import objet_casse, raison_casse
from tests.integration.cadre import stale_or_invalid
from tests.integration.types_assemblages import GLUE, Montage, build, wood

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
feasible = importlib.import_module("freecad.menuiserie.features.joints.feasible")
config = importlib.import_module("freecad.menuiserie.features.settings")
configured_settings = importlib.import_module(
    "freecad.menuiserie.features.interference_settings"
).configured_settings
Nature = importlib.import_module("freecad.menuiserie.core.interference").Nature

BOARD = 600 * 100 * 22


@pytest.fixture
def reglages() -> Iterator[Any]:
    """Réglages de l'atelier : toutes les clés du catalogue rétablies avant et après le test."""
    values = config.settings()
    values.reset_all()
    yield values
    values.reset_all()


def glued(document: Any) -> Montage:
    """Deux planches chant à chant (repère du document), collées."""
    return build(document, GLUE, frame=App.Placement())


def debit_lines(document: Any) -> list[tuple[Any, ...]]:
    """Cotes de chaque ligne de la liste de débit (marques, finies, brutes, ajouts)."""
    lines = api.cut_list_of(document).lines
    return [(line.marks, line.finished, line.rough, line.additions) for line in lines]


def test_objet_du_document(document: Any) -> None:
    montage = glued(document)
    joint = montage.joint
    proxy = type(joint.Proxy)
    assert (proxy.__module__, proxy.__name__) == (
        "freecad.menuiserie.features.joints.glue",
        "GlueJoint",
    )
    assert proxy.TYPE == "Menuiserie::Glue"
    assert proxy.PROPERTIES == ()
    assert (joint.Name, joint.Version) == ("Glue", 1)
    assert joint.Label == f"Collage : {joint.HostPart.Label} {joint.GuestPart.Label}"
    assert joint.isValid()
    assert not objet_casse(joint)
    assert stale_or_invalid(document) == []


def test_forme_vide_et_pieces_inchangees(document: Any) -> None:
    """Plan vide : forme de l'assemblage vide, pièces usinées identiques à leurs brutes."""
    montage = glued(document)
    assert montage.joint.Shape.isNull() or montage.joint.Shape.Volume == pytest.approx(0)
    assert montage.volumes() == pytest.approx((BOARD, BOARD))
    for blank in (montage.host, montage.guest):
        machined = api.machined_part_of(blank)
        assert machined.Shape.BoundBox.XLength == pytest.approx(600)
        assert machined.Shape.BoundBox.YLength == pytest.approx(100)
        assert machined.Shape.BoundBox.ZLength == pytest.approx(22)
    montage.assert_expected()


def test_liste_de_debit_et_cotes_inchangees(document: Any) -> None:
    host = wood(document, "H", *GLUE.host)
    guest = wood(document, "I", *GLUE.guest)
    document.recompute()
    before = debit_lines(document)
    api.make_glue(host, guest)
    assert debit_lines(document) == before
    assert (host.Length.Value, host.Width.Value, host.Thickness.Value) == (600, 100, 22)


def test_defait_quand_on_ecarte_une_piece_puis_valide_quand_on_la_remet(document: Any) -> None:
    montage = glued(document)
    montage.guest.Placement.Base.y = 130  # 30 mm d'écart
    document.recompute()
    assert "Invalid" not in montage.joint.State  # défait, pas en erreur FreeCAD (ADR 0077)
    assert "Les pièces ne se touchent pas" in raison_casse(montage.joint)
    assert montage.volumes() == pytest.approx((BOARD, BOARD))
    montage.guest.Placement.Base.y = 100
    document.recompute()
    assert raison_casse(montage.joint) == ""
    assert not objet_casse(montage.joint)
    montage.assert_expected()
    assert stale_or_invalid(document) == []


def test_defait_si_les_pieces_se_chevauchent(document: Any) -> None:
    montage = glued(document)
    montage.guest.Placement.Base.y = 90
    document.recompute()
    assert "se chevauchent" in raison_casse(montage.joint)
    assert "Invalid" not in montage.joint.State


def test_defait_si_la_surface_de_contact_est_trop_petite(document: Any) -> None:
    montage = glued(document)
    montage.guest.Placement.Base.x = 599.9  # 0,1 mm x 22 mm de contact : 2,2 mm²
    document.recompute()
    assert "surface de contact" in raison_casse(montage.joint)


def test_suit_le_glissement_d_une_piece(document: Any) -> None:
    """Glisser l'invitée le long du contact garde le collage tant que la surface suffit."""
    montage = glued(document)
    montage.guest.Placement.Base.x = 200
    document.recompute()
    assert raison_casse(montage.joint) == ""
    assert montage.joint.Placement == montage.host.Placement


def test_creation_refusee_entre_pieces_ecartees_avec_la_verification(document: Any) -> None:
    host = wood(document, "H", *GLUE.host)
    guest = wood(document, "I", (600, 100, 22), (0, 200, 0))
    document.recompute()
    with pytest.raises(ValueError, match="ne se touchent pas"):
        api.make_glue(host, guest, check=feasible.feasible_joint)


def test_parametre_inconnu_refuse(document: Any) -> None:
    host = wood(document, "H", *GLUE.host)
    guest = wood(document, "I", *GLUE.guest)
    document.recompute()
    count = len(document.Objects)
    with pytest.raises(TypeError):
        api.make_glue(host, guest, depth=1)
    assert len(document.Objects) == count


def test_annuler_et_retablir_la_creation(document: Any) -> None:
    document.UndoMode = 1
    host = wood(document, "H", *GLUE.host)
    guest = wood(document, "I", *GLUE.guest)
    document.recompute()
    count = len(document.Objects)
    document.openTransaction("Créer un collage")
    joint = api.make_glue(host, guest)
    document.commitTransaction()
    name = joint.Name
    document.undo()
    assert len(document.Objects) == count
    assert document.getObject(name) is None
    document.redo()
    document.recompute()
    restored = document.getObject(name)
    assert restored is not None and raison_casse(restored) == ""
    Montage(GLUE, host, guest, restored).assert_expected()


def test_annuler_le_deplacement_qui_defait_le_collage(document: Any) -> None:
    document.UndoMode = 1
    montage = glued(document)
    document.openTransaction("Écarter la pièce")
    montage.guest.Placement.Base.y = 130
    document.commitTransaction()
    document.recompute()
    assert raison_casse(montage.joint)
    document.undo()
    document.recompute()
    assert raison_casse(montage.joint) == ""
    montage.assert_expected()


def test_la_surface_minimale_est_le_reglage_de_la_verification(
    document: Any, reglages: Any
) -> None:
    """Contact de 1 mm x 22 mm = 22 mm² : refusé au seuil par défaut (100 mm²), faisable si
    l'utilisateur règle la surface minimale de contact de la vérification à 10 mm²."""
    host = wood(document, "H", *GLUE.host)
    guest = wood(document, "I", (600, 100, 22), (599, 100, 0))
    document.recompute()
    with pytest.raises(ValueError, match="surface de contact"):
        api.make_glue(host, guest, check=feasible.feasible_joint)
    reglages.set(config.CHECK_MIN_CONTACT_AREA, 10.0)
    joint = api.make_glue(host, guest, check=feasible.feasible_joint)
    document.recompute()
    assert raison_casse(joint) == ""


def test_coller_un_contact_signale_ne_cree_jamais_un_collage_defait(
    document: Any, reglages: Any
) -> None:
    """Le contact que la vérification signale (seuil réglé) est collable avec le même seuil."""
    reglages.set(config.CHECK_MIN_CONTACT_AREA, 10.0)
    host = wood(document, "H", *GLUE.host)
    guest = wood(document, "I", (600, 100, 22), (599, 100, 0))
    document.recompute()
    rapport = api.check_interferences(document, settings=configured_settings())
    # Deux pièces seules : l'une ne tient pas, la ligne « Non tenue » porte le contact (V3).
    (non_tenue,) = rapport.lines_of(Nature.NOT_HELD)
    assert [contact.key for contact in non_tenue.contacts] == [
        tuple(sorted((host.Name, guest.Name)))
    ]
    joint = api.make_glue(host, guest, check=feasible.feasible_joint)
    document.recompute()
    assert raison_casse(joint) == ""
