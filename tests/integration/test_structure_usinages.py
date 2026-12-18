# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneau « Structure » : perçage et découpe sous leur pièce (demande de jv du 2026-12-18).

Revue du 2026-12-18 : copie de répétition, copie d'ensemble, empreinte, annuler / rétablir,
suppression, réouverture, brute supprimée, objet étranger rangé dans ``Machinings``."""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

import pytest

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
structure_source = importlib.import_module("freecad.menuiserie.features.structure_source")
tree_module = importlib.import_module("freecad.menuiserie.core.structure.tree")
icons = importlib.import_module("freecad.menuiserie.core.structure.icons")

NodeKind = tree_module.NodeKind


def test_percage_et_decoupe_sous_la_piece_usinee(document: Any, board: Callable[..., Any]) -> None:
    blank = board(document)
    drilling = api.make_drilling(blank)
    cutout = api.make_cutout(blank)
    document.recompute()
    roots = structure_source.structure_of(document)
    nodes = [node for root in roots for node in root.walk()]
    piece = next(node for node in nodes if node.kind is NodeKind.PIECE)
    assert [child.key for child in piece.children] == [drilling.Name, cutout.Name]
    assert [child.kind for child in piece.children] == [NodeKind.MACHINING] * 2
    assert piece.children[0].subtype == icons.DRILL_SUBTYPE
    assert piece.children[1].subtype == icons.CUTOUT_SUBTYPE
    assert not any(node.kind is NodeKind.LEFTOVERS for node in roots)
    assert [node.key for node in nodes].count(drilling.Name) == 1


def _nodes(document: Any) -> list[Any]:
    return [n for root in structure_source.structure_of(document) for n in root.walk()]


def _under(document: Any, piece_key: str) -> list[str]:
    piece = next(n for n in _nodes(document) if n.key == piece_key)
    return [c.key for c in piece.children if c.kind is NodeKind.MACHINING]


def test_percage_d_une_copie_de_repetition_sous_sa_copie(
    document: Any, board: Callable[..., Any]
) -> None:
    blank = board(document)
    api.make_repeat([blank], api.RepeatParams(count=2, step=300.0, axis="Y"))
    document.recompute()
    drilling = api.make_drilling(document.getObject("WoodPart001"))
    document.recompute()
    nodes = _nodes(document)
    copy = next(n for n in nodes if n.kind is NodeKind.COPY and n.children)
    assert [c.key for c in copy.children] == [drilling.Name]
    assert not any(n.kind is NodeKind.LEFTOVERS for n in nodes)


def test_percage_d_une_copie_d_ensemble_sous_sa_piece(
    document: Any, board: Callable[..., Any]
) -> None:
    blank = board(document)
    furniture, _ = api.make_furniture([blank], label="E")
    api.make_repeat([furniture], api.RepeatParams(count=1, step=1000.0, axis="Y"))
    document.recompute()
    drilling = api.make_drilling(document.getObject("WoodPart001"))
    document.recompute()
    machined = api.machined_part_of(document.getObject("WoodPart001"))
    assert _under(document, machined.Name) == [drilling.Name]
    assert [n.key for n in _nodes(document)].count(drilling.Name) == 1


def test_empreinte_a_l_icone_de_sa_commande(document: Any, board: Callable[..., Any]) -> None:
    host, guest = board(document), board(document)
    footprint = api.make_footprint(host, [guest])
    document.recompute()
    node = next(n for n in _nodes(document) if n.key == footprint.Name)
    assert node.kind is NodeKind.MACHINING and node.subtype == icons.FOOTPRINT_SUBTYPE


def test_annuler_retablir_le_percage_suit_dans_le_panneau(
    document: Any, board: Callable[..., Any]
) -> None:
    blank = board(document)
    drilling = api.make_drilling(blank)
    machined = api.machined_part_of(blank).Name
    assert _under(document, machined) == [drilling.Name]
    document.undo()
    assert all(n.kind is not NodeKind.MACHINING for n in _nodes(document))
    document.redo()
    assert _under(document, machined) == [drilling.Name]


def test_usinage_supprime_la_ligne_disparait(document: Any, board: Callable[..., Any]) -> None:
    blank = board(document)
    first, second = api.make_drilling(blank), api.make_cutout(blank)
    machined = api.machined_part_of(blank).Name
    api.remove_machining(first)
    assert _under(document, machined) == [second.Name]
    document.undo()
    assert _under(document, machined) == [first.Name, second.Name]


def test_reouverture_garde_les_usinages_sous_la_piece(
    document: Any, board: Callable[..., Any], rouvrir: Callable[[Any], Any]
) -> None:
    blank = board(document)
    keys = [api.make_drilling(blank).Name, api.make_cutout(blank).Name]
    machined = api.machined_part_of(blank).Name
    reopened = rouvrir(document)
    assert _under(reopened, machined) == keys


def test_brute_supprimee_l_usinage_n_est_pas_perdu(
    document: Any, board: Callable[..., Any]
) -> None:
    blank = board(document)
    drilling = api.make_drilling(blank)
    document.removeObject(blank.Name)
    document.recompute()
    assert [n.key for n in _nodes(document)].count(drilling.Name) == 1


def test_objet_etranger_dans_machinings_pas_montre_comme_usinage(
    document: Any, board: Callable[..., Any]
) -> None:
    """Fichier abîmé : un ``Part::Box`` et un doublon rangés dans ``Machinings``."""
    blank = board(document)
    drilling = api.make_drilling(blank)
    machined = api.machined_part_of(blank)
    box = document.addObject("Part::Box", "Boite")
    machined.Machinings = [box, drilling, drilling]
    assert _under(document, machined.Name) == [drilling.Name]
    machining_rows = [n.key for n in _nodes(document) if n.kind is NodeKind.MACHINING]
    assert machining_rows == [drilling.Name]  # la boîte n'est ni ouvrable ni supprimable ici
