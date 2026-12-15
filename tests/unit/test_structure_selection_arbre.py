# SPDX-License-Identifier: LGPL-2.1-or-later
"""Sélection depuis le panneau « Structure » montrée dans l'arbre natif : chemin de sélection
depuis le conteneur extérieur (Std Part), et lecture inverse pour un observateur."""

from __future__ import annotations

from typing import Any

import pytest

from freecad.menuiserie.core.selection_path import (
    MAX_DEPTH,
    container_chain,
    selected_name,
    selection_target,
)


class Objet:
    """Objet de document réduit : nom, conteneur géométrique, sous-objets."""

    def __init__(self, name: str, parent: Objet | None = None) -> None:
        self.Name = name
        self.parent = parent
        self.children: dict[str, Objet] = {}

    def getParentGeoFeatureGroup(self) -> Objet | None:
        return self.parent

    def getSubObject(self, sub: str, retType: int = 0) -> Objet | None:  # noqa: N803
        """Objet au bout du chemin ``sub`` (le dernier segment, sans point final, est un nom
        d'élément comme ``Face3``)."""
        assert retType == 1
        current: Objet | None = self
        for name in sub.split(".")[:-1]:
            current = current.children.get(name) if current is not None else None
        return current


class Document:
    def __init__(self, *objets: Objet) -> None:
        self.objets = {o.Name: o for o in objets}

    def getObject(self, name: str) -> Objet | None:
        return self.objets.get(name)


def test_cible_d_un_objet_a_la_racine() -> None:
    assert selection_target(["Piece"]) == ("Piece", "")


def test_cible_par_le_chemin_des_conteneurs() -> None:
    assert selection_target(["Part", "Part001", "Piece"]) == ("Part", "Part001.Piece.")


def test_cible_d_une_chaine_vide_refusee() -> None:
    with pytest.raises(ValueError):
        selection_target([])


def test_chaine_de_conteneurs_du_plus_exterieur_a_l_objet() -> None:
    exterieur = Objet("Part")
    interieur = Objet("Part001", exterieur)
    assert container_chain(Objet("Piece", interieur)) == ["Part", "Part001", "Piece"]
    assert container_chain(Objet("Seule")) == ["Seule"]


def test_chaine_bornee_sur_un_cycle() -> None:
    a = Objet("A")
    b = Objet("B", a)
    a.parent = b
    assert container_chain(Objet("Piece", a)) == ["B", "A", "Piece"]


def test_chaine_bornee_en_profondeur() -> None:
    parent: Objet | None = None
    for i in range(MAX_DEPTH * 2):
        parent = Objet(f"P{i}", parent)
    assert parent is not None
    assert len(container_chain(parent)) == MAX_DEPTH


def test_chaine_sans_conteneur_lisible() -> None:
    class Detruit:
        Name = "X"

        def getParentGeoFeatureGroup(self) -> Any:
            raise RuntimeError("objet supprimé")

    assert container_chain(Detruit()) == ["X"]


def test_nom_selectionne_au_bout_du_chemin() -> None:
    part = Objet("Part")
    piece = Objet("Piece", part)
    part.children["Piece"] = piece
    doc = Document(part, piece)
    assert selected_name(doc, "Part", "Piece.") == "Piece"
    assert selected_name(doc, "Part", "Piece.Face3") == "Piece"
    assert selected_name(doc, "Piece", "") == "Piece"


def test_nom_selectionne_sinon_l_objet_notifie() -> None:
    doc = Document(Objet("Part"))
    assert selected_name(doc, "Part", "Inconnu.") == "Part"
    assert selected_name(doc, "Absent", "Piece.") == "Absent"
