# SPDX-License-Identifier: LGPL-2.1-or-later
"""Texte français du rapport et indépendance du paquet ``core/interference`` (ADR 0085)."""

from __future__ import annotations

import pytest

from freecad.menuiserie.core.interference import (
    GroupFinding,
    InterferenceReport,
    Nature,
    PairMeasures,
    build_report,
    describe_line,
    report_text,
    summary_text,
)
from tests.unit.aides import ROOT, imported_modules
from tests.unit.aides_interference import (
    SETTINGS,
    collision_measures,
    contact_finding,
    cube,
    data,
    finding,
    nearest,
)

PAQUET = ROOT / "freecad" / "menuiserie" / "core" / "interference"


def test_aucun_probleme() -> None:
    assert summary_text(InterferenceReport()) == "Aucun problème trouvé"


def test_resume_pluriels_et_singuliers() -> None:
    boites = {n: cube(i * 100) for i, n in enumerate("abcdef")}
    liens = [("a", "b"), ("c", "d"), ("e", "f")]
    rapport = build_report(
        data(
            boites,
            links=liens,
            touching=liens,
            findings=[
                finding("a", "b", collision_measures()),
                finding("c", "d", collision_measures(volume=3000.0)),
                contact_finding("e", "f"),
            ],
        ),
        SETTINGS,
    )
    assert summary_text(rapport) == "2 collisions, 1 contact sans assemblage"


def test_traduction_injectee() -> None:
    texte = summary_text(InterferenceReport(), lambda t: f"<{t}>")
    assert texte == "<Aucun problème trouvé>"


def test_ligne_de_collision_avec_assemblage_defait_et_copies() -> None:
    mesures = PairMeasures(
        common_volume_mm3=12.5,
        common_dimensions_mm=(5.0, 2.5, 1.0),
        joined=True,
        undone=True,
    )
    ligne = finding("a", "b", mesures)
    assert describe_line(ligne) == (
        "Collision malgré un assemblage : a et b, volume commun 12,5 mm³ (5 \u00d7 2,5 \u00d7 1 mm)"
        " ; assemblage défait, à réparer"
    )


def test_ligne_de_contact_avec_libelles_et_copies() -> None:
    from dataclasses import replace

    ligne = replace(contact_finding("e1", "joue"), copies=3)
    texte = describe_line(ligne, labels={"e1": "Étagère", "joue": "Joue gauche"})
    assert (
        texte == "Contact sans assemblage : Étagère et Joue gauche, surface 500 mm² ; et 3 copies"
    )
    assert describe_line(replace(ligne, copies=1)).endswith("et 1 copie")


def test_lignes_de_groupes() -> None:
    non_tenu = GroupFinding(Nature.NOT_HELD, ("t1", "t2"))
    vide = GroupFinding(Nature.FLOATING, ("etagere",), nearest=nearest("joue", 3.0), nearable=True)
    loin = GroupFinding(Nature.FLOATING, ("x",), nearest=nearest("y", 50.0))
    seul = GroupFinding(Nature.FLOATING, ("z",))
    assert describe_line(non_tenu) == "Non tenu : t1, t2"
    assert describe_line(vide) == "Pièce dans le vide : etagere ; à 3 mm de joue ; rapprochable"
    assert describe_line(loin) == "Pièce dans le vide : x ; à 50 mm de y"
    assert describe_line(seul) == "Pièce dans le vide : z"


def test_texte_du_rapport() -> None:
    rapport = InterferenceReport((contact_finding("a", "b"),))
    assert report_text(rapport).splitlines() == [
        "1 contact sans assemblage",
        "- Contact sans assemblage : a et b, surface 500 mm²",
    ]


@pytest.mark.parametrize("fichier", sorted(PAQUET.glob("*.py")), ids=lambda p: p.name)
def test_paquet_sans_dependance_vers_features_ni_gui(fichier: object) -> None:
    modules = imported_modules(fichier)  # type: ignore[arg-type]
    fautifs = {
        m
        for m in modules
        if m.startswith(("freecad.menuiserie.features", "freecad.menuiserie.gui"))
    }
    assert not fautifs
