# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cas limites de la vérification (ADR 0085, V1 à V12) par le moteur complet et un faux oracle.

Complète les tests du cœur : les scénarios de la spécification sont rejoués de bout en bout
(boîtes, mesures, liaisons déclarées, rapport) sans FreeCAD, avec les seuils aux limites.
Les tests marqués ``xfail(strict=True)`` documentent un défaut renvoyé au développeur : ils
passent au vert (et font échouer la suite, ``strict``) dès que le défaut est corrigé.
"""

from __future__ import annotations

import itertools
import math

import pytest

from freecad.menuiserie.core.interference import (
    GroupFinding,
    InterferenceReport,
    InterferenceSettings,
    Nature,
    PairFinding,
    analyze_holding,
)
from freecad.menuiserie.core.interference.blocks import block_measures
from freecad.menuiserie.core.interference.candidates import candidate_pairs
from freecad.menuiserie.core.interference.engine import (
    CheckedPart,
    DeclaredLink,
    InterferenceCache,
)
from freecad.menuiserie.core.joints import JointKind, strategy_for
from freecad.menuiserie.core.joints.glue import GlueParams
from freecad.menuiserie.core.tolerances import MIN_CONTACT_AREA_MM2
from tests.unit.aides_assemblages import block
from tests.unit.aides_interference import SETTINGS, cube, data
from tests.unit.aides_verification import FakeOracle, check_of, plank, report_of

JOUE = (20.0, 300.0, 400.0)  # joue debout : 20 d'épaisseur sur X
PLATEAU = (300.0, 300.0, 18.0)


def lignes(rapport: InterferenceReport, nature: Nature) -> list[PairFinding | GroupFinding]:
    return list(rapport.lines_of(nature))


def caisson(*, raw: bool = True, jeu: float = 0.0) -> list[CheckedPart]:
    """Deux joues à 300 mm l'une de l'autre et une étagère entre elles (à ``jeu`` de la gauche)."""
    return [
        plank("joue_g", 0, size=JOUE, raw=raw),
        plank("joue_d", 320, size=JOUE, raw=raw),
        plank("etagere", 20 + jeu, 0, 100, size=PLATEAU, raw=raw),
    ]


# --- V3 : étagère entre deux joues, de bout en bout ------------------------------------------


@pytest.mark.parametrize("raw", [True, False])
def test_v3_etagere_entre_deux_joues_reliees_est_non_tenue_avec_ses_deux_contacts(
    raw: bool,
) -> None:
    parts = [*caisson(raw=raw), plank("fond", 0, 0, -10, size=(340.0, 300.0, 10.0), raw=raw)]
    liens = (DeclaredLink("joue_g", "fond"), DeclaredLink("joue_d", "fond"))
    rapport = report_of(parts, links=liens)
    (ligne,) = rapport.lines
    assert isinstance(ligne, GroupFinding)
    assert ligne.nature is Nature.NOT_HELD
    assert ligne.parts == ("etagere",)
    assert [c.key for c in ligne.contacts] == [("etagere", "joue_d"), ("etagere", "joue_g")]
    assert rapport.count(Nature.NOT_HELD) == 1
    assert rapport.lines_of(Nature.UNJOINED_CONTACT) == ()  # pas comptés deux fois


def test_v3_sans_aucun_assemblage_chaque_piece_hors_du_groupe_principal_est_non_tenue() -> None:
    rapport = report_of(caisson())
    assert rapport.count(Nature.NOT_HELD) == 2  # trois pièces, un seul groupe principal
    assert rapport.lines_of(Nature.FLOATING) == ()
    contacts = {c.key for ligne in rapport.lines for c in ligne.contacts}  # type: ignore[union-attr]
    assert contacts == {("etagere", "joue_d"), ("etagere", "joue_g")}


def test_v3_collage_de_l_etagere_aux_deux_joues_rien_a_signaler() -> None:
    liens = (DeclaredLink("etagere", "joue_g"), DeclaredLink("etagere", "joue_d"))
    assert report_of(caisson(), links=liens).clean


# --- V4 : limites des seuils de contact -------------------------------------------------------


@pytest.mark.parametrize("raw", [True, False])
@pytest.mark.parametrize("ecart", [1e-7, -1e-7, 0.0, 1e-12])
def test_v4_faces_jointives_sous_la_tolerance_sont_un_contact_pas_une_collision(
    raw: bool, ecart: float
) -> None:
    rapport = report_of([plank("a", 0, raw=raw), plank("b", 0, 0, 20 + ecart, raw=raw)])
    assert rapport.lines_of(Nature.COLLISION) == ()
    (ligne,) = rapport.lines
    assert ligne.nature is Nature.NOT_HELD
    assert ligne.contacts[0].measures.contact_area_mm2 == pytest.approx(100 * 50, rel=1e-6)  # type: ignore[union-attr]


@pytest.mark.parametrize("raw", [True, False])
def test_v4_contact_d_arete_et_de_point_ne_signale_que_des_pieces_dans_le_vide(raw: bool) -> None:
    arete = report_of([plank("a", 0, raw=raw), plank("b", 100, 50, 0, raw=raw)])
    point = report_of([plank("a", 0, raw=raw), plank("b", 100, 50, 20, raw=raw)])
    for rapport in (arete, point):
        assert {ligne.nature for ligne in rapport.lines} == {Nature.FLOATING}
        assert rapport.count(Nature.UNJOINED_CONTACT) == 0


def test_v4_ecart_exactement_a_la_tolerance_est_un_contact_et_au_dela_un_jeu() -> None:
    reglages = InterferenceSettings(contact_tolerance_mm=0.5)  # valeurs exactes en binaire
    au_seuil = report_of([plank("a", 0), plank("b", 0, 0, 20.5)], settings=reglages)
    assert [ligne.nature for ligne in au_seuil.lines] == [Nature.NOT_HELD]
    au_dela = report_of([plank("a", 0), plank("b", 0, 0, 20.75)], settings=reglages)
    assert {ligne.nature for ligne in au_dela.lines} == {Nature.FLOATING}


def test_v4_recouvrement_juste_au_dessus_de_la_tolerance_est_une_collision() -> None:
    for raw in (True, False):
        rapport = report_of([plank("a", 0, raw=raw), plank("b", 0, 0, 19.5, raw=raw)])
        (ligne,) = lignes(rapport, Nature.COLLISION)
        assert isinstance(ligne, PairFinding)
        assert ligne.measures.common_volume_mm3 == pytest.approx(100 * 50 * 0.5)


def test_surface_de_contact_au_seuil_exact_et_juste_dessous() -> None:
    petit = plank("b", 0, 0, 20, size=(10.0, 10.0, 5.0))  # 10 x 10 = 100 mm² : au seuil
    assert report_of([plank("a", 0), petit]).lines_of(Nature.NOT_HELD)
    juste_dessous = plank("b", 0, 0, 20, size=(9.9, 10.0, 5.0))  # 99 mm²
    assert {ligne.nature for ligne in report_of([plank("a", 0), juste_dessous]).lines} == {
        Nature.FLOATING
    }


def test_changer_le_seuil_de_surface_avec_le_meme_cache_change_le_rapport() -> None:
    """Le cache garde la surface mesurée, pas le verdict : un autre seuil est pris en compte."""
    cache = InterferenceCache()
    pieces = [plank("a", 0), plank("b", 0, 0, 20, size=(5.0, 5.0, 20.0))]  # 25 mm²
    assert {ligne.nature for ligne in report_of(pieces, cache=cache).lines} == {Nature.FLOATING}
    souple = InterferenceSettings(min_contact_area_mm2=10.0)
    assert [ligne.nature for ligne in report_of(pieces, cache=cache, settings=souple).lines] == [
        Nature.NOT_HELD
    ]
    assert {ligne.nature for ligne in report_of(pieces, cache=cache).lines} == {Nature.FLOATING}


def test_changer_la_tolerance_ou_le_volume_minimal_invalide_le_cache() -> None:
    cache = InterferenceCache()
    pieces = [plank("a", 0), plank("b", 0, 0, 19.995)]  # recouvrement de 0,005 mm
    assert report_of(pieces, cache=cache).lines_of(Nature.NOT_HELD)  # sous la tolérance : contact
    strict = InterferenceSettings(contact_tolerance_mm=0.001)
    assert report_of(pieces, cache=cache, settings=strict).lines_of(Nature.COLLISION)
    petit = [plank("a", 0), plank("b", 0, 0, 19.0, size=(1.0, 1.0, 20.0))]  # 1 mm³ de volume commun
    assert report_of(petit, cache=cache).lines_of(Nature.COLLISION) == ()  # 1 n'est pas > 1
    volume = InterferenceSettings(min_collision_volume_mm3=0.5)
    assert report_of(petit, cache=cache, settings=volume).lines_of(Nature.COLLISION)


# --- V10 à V12 de bout en bout ----------------------------------------------------------------


@pytest.mark.parametrize("raw", [True, False])
def test_v10_etagere_a_3_mm_de_la_joue_est_dans_le_vide_et_rapprochable(raw: bool) -> None:
    rapport = report_of(
        [plank("joue_g", 0, size=JOUE, raw=raw), plank("etagere", 23, size=PLATEAU, raw=raw)]
    )
    ligne = next(x for x in lignes(rapport, Nature.FLOATING) if x.parts == ("etagere",))  # type: ignore[union-attr]
    assert isinstance(ligne, GroupFinding)
    assert ligne.nearest is not None
    assert ligne.nearest.part == "joue_g"
    assert ligne.nearest.distance_mm == pytest.approx(3.0)
    assert ligne.nearable


def test_v10_au_dela_de_20_mm_pas_rapprochable_et_au_seuil_si() -> None:
    for jeu, rapprochable in ((20.0, True), (20.5, False)):
        rapport = report_of([plank("a", 0, size=JOUE), plank("b", 20 + jeu, size=PLATEAU)])
        assert {ligne.nearable for ligne in lignes(rapport, Nature.FLOATING)} == {rapprochable}  # type: ignore[union-attr]


def test_v11_tiroir_de_quatre_pieces_sans_coulisse_une_ligne_et_avec_coulisse_rien() -> None:
    caisse = [
        plank("c0", 0, 0, 0, size=(500.0, 400.0, 20.0)),
        plank("c1", 0, 0, 20, size=(20.0, 400.0, 200.0)),
    ]
    tiroir = [plank(f"t{i}", 50 + 100 * i, 50, 20, size=(100.0, 100.0, 15.0)) for i in range(4)]
    liens = [DeclaredLink("c0", "c1")]
    liens += [DeclaredLink(f"t{i}", f"t{i + 1}") for i in range(3)]
    sans = report_of(caisse + tiroir, links=tuple(liens))
    (ligne,) = sans.lines
    assert ligne.nature is Nature.NOT_HELD
    assert ligne.parts == ("t0", "t1", "t2", "t3")  # type: ignore[union-attr]
    avec = report_of(
        caisse + tiroir, links=(*liens, *(DeclaredLink("c0", f"t{i}") for i in range(4)))
    )
    assert avec.clean


def test_v12_deux_meubles_separes_chacun_son_groupe_principal() -> None:
    def meuble(prefixe: str, x: float) -> list[CheckedPart]:
        return [
            plank(f"{prefixe}1", x, size=(100.0, 100.0, 20.0)),
            plank(f"{prefixe}2", x, 0, 20, size=(100.0, 100.0, 20.0)),
        ]

    pieces = meuble("a", 0) + meuble("b", 5000)
    liens = (DeclaredLink("a1", "a2"), DeclaredLink("b1", "b2"))
    assert report_of(pieces, links=liens).clean
    sans = report_of(pieces)  # un seul groupe principal par meuble : une non tenue chacun
    assert sorted(ligne.parts for ligne in lignes(sans, Nature.NOT_HELD)) == [("a2",), ("b2",)]  # type: ignore[union-attr]
    assert sans.lines_of(Nature.FLOATING) == ()


# --- Assemblages défaits, doublons et liaisons invalides --------------------------------------


def test_collision_malgre_un_assemblage_defait_propose_la_reparation() -> None:
    rapport = report_of(
        [plank("a", 0), plank("b", 50, 10, 5)], links=(DeclaredLink("a", "b", holds=False),)
    )
    (ligne,) = lignes(rapport, Nature.COLLISION_DESPITE_JOINT)
    assert isinstance(ligne, PairFinding)
    assert ligne.repair
    tenu = report_of([plank("a", 0), plank("b", 50, 10, 5)], links=(DeclaredLink("a", "b"),))
    (autre,) = lignes(tenu, Nature.COLLISION_DESPITE_JOINT)
    assert isinstance(autre, PairFinding)
    assert not autre.repair  # l'assemblage tient : « Modifier l'assemblage », pas « Réparer »


@pytest.mark.parametrize("ordre", [(False, True), (True, False)])
def test_deux_assemblages_sur_la_meme_paire_un_qui_tient_suffit_dans_les_deux_ordres(
    ordre: tuple[bool, bool],
) -> None:
    liens = tuple(DeclaredLink("a", "b", holds=h) for h in ordre)
    assert report_of([plank("a", 0), plank("b", 0, 0, 20)], links=liens).clean


def test_assemblage_defait_sur_un_contact_ne_tient_pas_la_piece() -> None:
    rapport = report_of(
        [plank("a", 0), plank("b", 0, 0, 20)], links=(DeclaredLink("a", "b", holds=False),)
    )
    assert rapport.lines_of(Nature.UNJOINED_CONTACT) == ()  # le contact est déclaré
    assert [ligne.nature for ligne in rapport.lines] == [Nature.NOT_HELD]  # mais rien ne tient


def test_liaisons_vers_soi_ou_vers_une_piece_inconnue_sont_ignorees() -> None:
    liens = (DeclaredLink("a", "a"), DeclaredLink("a", "fantome"), DeclaredLink("fantome", "b"))
    rapport = report_of([plank("a", 0), plank("b", 5000)], links=liens)
    assert {ligne.nature for ligne in rapport.lines} == {Nature.FLOATING}


# --- Portée ----------------------------------------------------------------------------------


def test_portee_vide_ou_inconnue_ne_signale_rien() -> None:
    pieces = [*caisson(), plank("loin", 9000)]
    assert report_of(pieces, scope=frozenset()).clean
    assert report_of(pieces, scope=frozenset({"inexistante"})).clean


def test_portee_la_piece_non_tenue_garde_ses_contacts_et_n_ajoute_rien_d_autre() -> None:
    rapport = report_of([*caisson(), plank("loin", 9000)], scope=frozenset({"etagere"}))
    (ligne,) = rapport.lines
    assert ligne.nature is Nature.NOT_HELD
    assert len(ligne.contacts) == 2  # type: ignore[union-attr]


def test_portee_une_piece_dans_le_vide_choisie_est_signalee_seule() -> None:
    rapport = report_of([*caisson(), plank("loin", 9000)], scope=frozenset({"loin"}))
    (ligne,) = rapport.lines
    assert (ligne.nature, ligne.parts) == (Nature.FLOATING, ("loin",))  # type: ignore[union-attr]


# --- Défauts renvoyés au développeur ---------------------------------------------------------


@pytest.mark.xfail(
    strict=True,
    reason=(
        "V6 : quatre étagères copies posées sur une joue sans assemblage donnent quatre lignes "
        "« Non tenue » ; seules les paires restantes passent par group_copies (holding.py, "
        "report.py:58), jamais les groupes."
    ),
)
def test_v6_quatre_etageres_copies_sans_assemblage_une_ligne_et_trois_copies() -> None:
    pieces = [plank("joue", 0, size=(1000.0, 20.0, 400.0))]
    pieces += [
        plank(f"e{k}", 0, 20, 100 * k, size=(100.0, 20.0, 10.0), origin="e") for k in range(4)
    ]
    rapport = report_of(pieces)
    assert len(rapport.lines) == 1
    assert getattr(rapport.lines[0], "copies", 0) == 3


@pytest.mark.xfail(
    strict=True,
    reason="Progress.fraction vaut 1,0 avant le premier paquet (total inconnu = 0) : la barre "
    "de progression s'affiche pleine au départ (engine.py:123).",
)
def test_la_progression_n_est_pas_pleine_avant_le_premier_paquet() -> None:
    check = check_of([plank("a", 0), plank("b", 50, 10, 5)])
    assert not check.finished
    assert check.progress.fraction < 1.0


# --- Cœur : candidats, graphe, étapes ---------------------------------------------------------


def test_candidats_selection_vide_ou_inconnue_et_tolerance_nulle() -> None:
    boites = {"a": cube(0), "b": cube(5), "c": cube(100)}
    assert candidate_pairs(boites, 0.0, selection=[]) == []
    assert candidate_pairs(boites, 0.0, selection=["inconnue"]) == []
    assert candidate_pairs({"a": cube(0), "b": cube(10)}, 0.0) == [("a", "b")]  # face à face
    assert candidate_pairs({"a": cube(0), "b": cube(0)}, 0.0) == [("a", "b")]  # identiques
    assert candidate_pairs({"a": cube(0), "b": cube(10.001)}, 0.0) == []


@pytest.mark.parametrize("tolerance", [math.nan, math.inf, -0.001])
def test_candidats_tolerance_invalide(tolerance: float) -> None:
    with pytest.raises(ValueError, match="tolérance"):
        candidate_pairs({"a": cube(0), "b": cube(5)}, tolerance)


def test_graphe_refuse_une_liaison_vers_une_piece_inconnue() -> None:
    with pytest.raises(ValueError, match="inconnue"):
        analyze_holding(data({"a": cube(0)}, links=[("a", "z")]), SETTINGS)
    with pytest.raises(ValueError, match="inconnue"):
        analyze_holding(data({"a": cube(0)}, touching=[("z", "a")]), SETTINGS)


def test_graphe_une_liaison_d_une_piece_a_elle_meme_ne_tient_rien() -> None:
    resultat = analyze_holding(data({"a": cube(0), "b": cube(500)}, links=[("a", "a")]), SETTINGS)
    assert {g.nature for g in resultat.groups} == {Nature.FLOATING}


def test_le_calcul_par_paquets_de_budget_nul_avance_d_une_mesure_et_se_termine() -> None:
    check = check_of([plank("a", 0), plank("b", 50, 10, 5), plank("c", 70, 20, 8)])
    with pytest.raises(RuntimeError, match="pas terminée"):
        check.report()
    etapes = 0
    while not check.step(0.0):
        etapes += 1
        assert etapes < 100
        assert check.progress.done <= check.progress.total
    assert check.report() == report_of(
        [plank("a", 0), plank("b", 50, 10, 5), plank("c", 70, 20, 8)]
    )
    assert check.step(0.0)  # idempotent une fois terminé


def test_le_chemin_rapide_n_appelle_pas_l_oracle_meme_pour_les_distances() -> None:
    oracle = FakeOracle()
    report_of([plank("a", 0), plank("b", 5000)], oracle=oracle)
    assert oracle.calls == {"distance": 0, "common": 0, "area": 0}


# --- Collage et vérification : cohérence -----------------------------------------------------


_DECALAGES = [-60.0, -10.0, 0.0, 95.0, 100.0, 150.0]


@pytest.mark.parametrize(("dx", "dy"), list(itertools.product(_DECALAGES, _DECALAGES)))
def test_tout_contact_signale_peut_etre_colle(dx: float, dy: float) -> None:
    """« Coller » est proposé pour chaque contact sans assemblage : l'assemblage doit être
    faisable (surface identique des deux côtés, seuil par défaut)."""
    host = block((100.0, 100.0, 20.0))
    guest = block((100.0, 100.0, 20.0), (dx, dy, 20.0))
    mesures = block_measures(host, guest)
    assert mesures is not None
    colle = strategy_for(JointKind.GLUE)
    if mesures.contact_area_mm2 >= SETTINGS.min_contact_area_mm2:
        assert colle.resolve(
            host, guest, GlueParams(min_contact_area_mm2=SETTINGS.min_contact_area_mm2)
        ).area == pytest.approx(mesures.contact_area_mm2)
    else:
        assert mesures.contact_area_mm2 < MIN_CONTACT_AREA_MM2
