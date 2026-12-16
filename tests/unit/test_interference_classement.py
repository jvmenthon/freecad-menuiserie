# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réglages et classement d'une paire (V2, V4) du cœur de la vérification (ADR 0085)."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.core.interference import (
    InterferenceSettings,
    Nature,
    PairMeasures,
    Relation,
    classify_pair,
    relation_of,
)
from freecad.menuiserie.core.tolerances import CONTACT_TOLERANCE_MM
from tests.unit.aides_interference import (
    SETTINGS,
    collision_measures,
    contact_measures,
)


def test_reglages_par_defaut() -> None:
    assert SETTINGS.contact_tolerance_mm == CONTACT_TOLERANCE_MM
    assert SETTINGS.min_collision_volume_mm3 == 1.0
    assert SETTINGS.min_contact_area_mm2 == 100.0
    assert SETTINGS.near_gap_mm == 20.0


@pytest.mark.parametrize(
    "champ",
    ["contact_tolerance_mm", "min_collision_volume_mm3", "min_contact_area_mm2", "near_gap_mm"],
)
@pytest.mark.parametrize("valeur", [-1.0, math.nan, math.inf])
def test_reglages_refusent_les_valeurs_invalides(champ: str, valeur: float) -> None:
    with pytest.raises(ValueError, match="nombre fini"):
        InterferenceSettings(**{champ: valeur})


def test_tolerance_de_contact_nulle_refusee_mais_autres_seuils_nuls_permis() -> None:
    with pytest.raises(ValueError, match="strictement positive"):
        InterferenceSettings(contact_tolerance_mm=0.0)
    permis = InterferenceSettings(min_collision_volume_mm3=0, min_contact_area_mm2=0, near_gap_mm=0)
    assert permis.near_gap_mm == 0


def test_croisement_est_une_collision() -> None:
    """V2 : deux planches qui se croisent sans assemblage."""
    ligne = classify_pair("b", "a", collision_measures(), SETTINGS)
    assert ligne is not None
    assert ligne.nature is Nature.COLLISION
    assert (ligne.part_a, ligne.part_b) == ("a", "b")
    assert ligne.measures.common_volume_mm3 == 1000.0
    assert not ligne.repair


def test_collision_malgre_un_assemblage_et_assemblage_defait() -> None:
    tient = classify_pair("a", "b", collision_measures(joined=True), SETTINGS)
    defait = classify_pair("a", "b", collision_measures(joined=True, undone=True), SETTINGS)
    assert tient is not None
    assert tient.nature is Nature.COLLISION_DESPITE_JOINT
    assert not tient.repair
    assert defait is not None
    assert defait.nature is Nature.COLLISION_DESPITE_JOINT
    assert defait.repair


def test_faces_jointives_a_1e7_est_un_contact_pas_une_collision() -> None:
    """V4 : l'arrondi d'OCC donne un volume commun minuscule et une dimension de 1e-7."""
    mesures = PairMeasures(
        common_volume_mm3=2.0, common_dimensions_mm=(100.0, 100.0, 1e-7), contact_area_mm2=10000.0
    )
    assert relation_of(mesures, SETTINGS) is Relation.CONTACT
    ligne = classify_pair("a", "b", mesures, SETTINGS)
    assert ligne is not None
    assert ligne.nature is Nature.UNJOINED_CONTACT


def test_volume_sous_le_minimum_n_est_pas_une_collision() -> None:
    mesures = PairMeasures(common_volume_mm3=1.0, common_dimensions_mm=(1.0, 1.0, 1.0))
    assert relation_of(mesures, SETTINGS) is Relation.NONE


def test_dimension_sous_la_tolerance_n_est_pas_une_collision() -> None:
    mesures = PairMeasures(common_volume_mm3=500.0, common_dimensions_mm=(500.0, 100.0, 0.01))
    assert relation_of(mesures, SETTINGS) is not Relation.COLLISION


def test_contact_d_arete_ou_de_point_est_ignore() -> None:
    assert classify_pair("a", "b", PairMeasures(contact_area_mm2=0.0), SETTINGS) is None
    assert classify_pair("a", "b", PairMeasures(contact_area_mm2=99.9), SETTINGS) is None


def test_surface_au_seuil_est_un_contact() -> None:
    ligne = classify_pair("a", "b", contact_measures(area=100.0), SETTINGS)
    assert ligne is not None
    assert ligne.nature is Nature.UNJOINED_CONTACT


def test_jeu_n_est_ni_contact_ni_collision() -> None:
    mesures = PairMeasures(distance_mm=0.02, contact_area_mm2=5000.0)
    assert relation_of(mesures, SETTINGS) is Relation.NONE
    assert classify_pair("a", "b", mesures, SETTINGS) is None


def test_distance_a_la_tolerance_est_un_contact() -> None:
    mesures = PairMeasures(distance_mm=0.01, contact_area_mm2=5000.0)
    assert relation_of(mesures, SETTINGS) is Relation.CONTACT


def test_contact_declare_n_est_pas_signale_mais_reste_un_contact() -> None:
    mesures = contact_measures(joined=True)
    assert classify_pair("a", "b", mesures, SETTINGS) is None
    assert relation_of(mesures, SETTINGS) is Relation.CONTACT


def test_seuils_personnalises() -> None:
    large = InterferenceSettings(min_contact_area_mm2=10.0, contact_tolerance_mm=0.5)
    mesures = PairMeasures(distance_mm=0.4, contact_area_mm2=20.0)
    assert relation_of(mesures, large) is Relation.CONTACT
    assert relation_of(mesures, SETTINGS) is Relation.NONE


def test_mesures_invalides_refusees() -> None:
    with pytest.raises(ValueError, match="positif"):
        PairMeasures(common_volume_mm3=-1.0)
    with pytest.raises(ValueError, match="positif"):
        PairMeasures(distance_mm=math.nan)
    with pytest.raises(ValueError, match="défait"):
        PairMeasures(undone=True)
