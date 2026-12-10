# SPDX-License-Identifier: LGPL-2.1-or-later
"""Indépendance des sous-paquets de ``core/`` (audit du 2026-12-06, lot E)."""

from __future__ import annotations

import pytest

from tests.unit.aides import ROOT, imported_modules

CORE = ROOT / "freecad" / "menuiserie" / "core"
PREFIX = "freecad.menuiserie.core."


@pytest.mark.parametrize("paquet", ["align", "distance", "magnet", "shaped", "furniture"])
def test_les_cibles_et_reperes_ne_tirent_pas_le_paquet_snap(paquet: str) -> None:
    """``Frame``, les cibles et ``Turn`` sont dans ``core/targets.py`` : ces paquets ne dépendent
    pas de tout ``core/snap`` pour un simple type (m2)."""
    fichiers = sorted((CORE / paquet).rglob("*.py"))
    assert fichiers
    for fichier in fichiers:
        fautifs = {
            module
            for module in imported_modules(fichier)
            if module == f"{PREFIX}snap" or module.startswith(f"{PREFIX}snap.")
        }
        assert not fautifs, f"{fichier.relative_to(ROOT)} importe {sorted(fautifs)}"


def test_targets_ne_depend_que_de_la_geometrie() -> None:
    internes = {
        module.removeprefix(PREFIX).split(".")[0]
        for module in imported_modules(CORE / "targets.py")
        if module.startswith(PREFIX)
    }
    assert internes <= {"geometry", "vectors"}


def test_table_des_tolerances_garde_les_valeurs_d_origine() -> None:
    """m7 : les seuils nommés centralement gardent leur valeur effective."""
    from freecad.menuiserie.core import geometry, tolerances

    assert tolerances.CONTACT_TOLERANCE_MM == 0.01
    assert tolerances.ANGLE_TOLERANCE == 1e-6
    assert tolerances.PARALLEL_TOLERANCE == 1e-6
    assert tolerances.SINGULAR_TOLERANCE == 1e-9
    assert tolerances.FLOAT_MARGIN == 1e-9
    assert tolerances.TILT_TOLERANCE == 1e-3
    assert tolerances.LENGTH_EPSILON_MM == 1e-6
    assert geometry.CONTACT_TOLERANCE_MM is tolerances.CONTACT_TOLERANCE_MM
    assert geometry.ANGLE_TOLERANCE is tolerances.ANGLE_TOLERANCE


def test_aucun_module_ne_redefinit_un_seuil_nomme() -> None:
    """Un seuil de la table commune n'est pas réécrit en constante locale (m7)."""
    import ast

    nommes = {"FLOAT_MARGIN", "PARALLEL_TOLERANCE", "SINGULAR_TOLERANCE", "TILT_TOLERANCE"}
    fautifs = []
    for fichier in sorted(CORE.rglob("*.py")):
        if fichier.name == "tolerances.py":
            continue
        for node in ast.parse(fichier.read_text(encoding="utf-8")).body:
            targets = node.targets if isinstance(node, ast.Assign) else []
            if isinstance(node, ast.AnnAssign):
                targets = [node.target]
            fautifs += [
                f"{fichier.name}:{t.id}"
                for t in targets
                if isinstance(t, ast.Name) and t.id in nommes
            ]
    assert not fautifs


@pytest.mark.parametrize(
    ("a", "b", "tolerance", "overlap", "touch"),
    [
        ((0.0, 10.0), (5.0, 15.0), 0.01, True, True),
        ((0.0, 10.0), (10.0, 20.0), 0.01, False, True),  # simple contact
        ((0.0, 10.0), (10.005, 20.0), 0.01, False, True),  # écart sous la tolérance
        ((0.0, 10.0), (10.02, 20.0), 0.01, False, False),
        ((0.0, 10.0), (9.995, 20.0), 0.01, False, True),  # recouvrement sous la tolérance
        ((0.0, 10.0), (2.0, 3.0), 0.01, True, True),  # l'un contient l'autre
    ],
)
def test_recouvrement_d_intervalles(
    a: tuple[float, float],
    b: tuple[float, float],
    tolerance: float,
    overlap: bool,
    touch: bool,
) -> None:
    from freecad.menuiserie.core.intervals import intervals_overlap, intervals_touch

    assert intervals_overlap(*a, *b, tolerance) is overlap
    assert intervals_touch(*a, *b, tolerance) is touch
    assert intervals_overlap(*b, *a, tolerance) is overlap  # symétrique
    assert intervals_touch(*b, *a, tolerance) is touch


def test_nombre_de_pieces_rapportees_commun_aux_tourillons_et_aux_mortaises() -> None:
    from freecad.menuiserie.core.joints._spacing import count_for, spaced_count
    from freecad.menuiserie.core.tolerances import CONTACT_TOLERANCE_MM

    assert count_for(300.0, 16.0, 8.0, 0.0, 128.0) == spaced_count(
        268.0, 128.0, 8.0 + CONTACT_TOLERANCE_MM
    )
    assert count_for(300.0, 16.0, 8.0, 50.0, 128.0) == spaced_count(
        268.0, 50.0, 8.0 + CONTACT_TOLERANCE_MM
    )


def test_boite_huit_coins_x_puis_y_puis_z() -> None:
    from freecad.menuiserie.core.geometry import Box, Vec3

    corners = Box(Vec3(0.0, 1.0, 2.0), Vec3(10.0, 20.0, 30.0)).corners()
    assert len(corners) == 8 and len(set(corners)) == 8
    assert corners[0] == Vec3(0.0, 1.0, 2.0) and corners[-1] == Vec3(10.0, 20.0, 30.0)
    assert corners[1] == Vec3(0.0, 1.0, 30.0)  # Z varie le plus vite
    assert corners[4] == Vec3(10.0, 1.0, 2.0)


def test_le_dessin_ne_connait_pas_les_valeurs_concretes_des_assemblages() -> None:
    """m3 : chaque type d'assemblage fournit ses lignes de note ; ``core/drawing`` n'importe plus
    ``dovetail``, ``dowels`` ni ``miter`` (ajouter un assemblage ne le modifie pas)."""
    interdits = {f"{PREFIX}joints.{name}" for name in ("dovetail", "dowels", "miter")}
    for fichier in sorted((CORE / "drawing").rglob("*.py")):
        fautifs = imported_modules(fichier) & interdits
        assert not fautifs, f"{fichier.name} importe {sorted(fautifs)}"


def test_un_nouvel_assemblage_fournit_ses_lignes_sans_toucher_au_dessin() -> None:
    from dataclasses import dataclass

    from freecad.menuiserie.core.drawing import joint_note_lines
    from freecad.menuiserie.core.joints import NoteLine, NoteSource

    @dataclass(frozen=True)
    class _Values:
        def note_lines(self, label: str, is_host: bool) -> list[NoteLine]:
            return [
                ("{label} : {side}", {"label": label, "side": "hôte" if is_host else "invitée"})
            ]

    assert isinstance(_Values(), NoteSource)
    assert joint_note_lines("X", _Values(), True) == [
        ("{label} : {side}", {"label": "X", "side": "hôte"})
    ]
    assert joint_note_lines("X", _Values(), False)[0][1]["side"] == "invitée"
    assert joint_note_lines("X", object(), True) == []
