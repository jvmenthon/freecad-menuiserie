# SPDX-License-Identifier: LGPL-2.1-or-later
"""Lignes du tableau de la vérification : textes des colonnes, actions par nature, contacts
rangés sous un groupe non tenu, résultats par document (ADR 0085, lot IC-c)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from freecad.menuiserie.core.interference import (
    CheckedPart,
    CheckResult,
    GroupFinding,
    InterferenceReport,
    Nature,
    ResultStore,
    RowAction,
    actions_for,
    build_rows,
    detail_text,
    nature_text,
)
from tests.unit.aides_interference import (
    collision_measures,
    contact_finding,
    cube,
    finding,
    nearest,
)

FOIS = "\N{MULTIPLICATION SIGN}"
LIBELLES = {"e1": "Étagère", "joue": "Joue gauche", "dos": "Dos"}


def _rapport(*lignes: object) -> InterferenceReport:
    return InterferenceReport(tuple(lignes))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("nature", "libelle"),
    [
        (Nature.COLLISION, "Collision"),
        (Nature.COLLISION_DESPITE_JOINT, "Collision malgré un assemblage"),
        (Nature.UNJOINED_CONTACT, "Contact sans assemblage"),
        (Nature.NOT_HELD, "Non tenue"),
        (Nature.FLOATING, "Dans le vide"),
    ],
)
def test_libelles_de_nature(nature: Nature, libelle: str) -> None:
    assert nature_text(nature) == libelle


def test_libelle_traduit() -> None:
    assert nature_text(Nature.COLLISION, lambda texte: f"<{texte}>") == "<Collision>"


def test_detail_d_une_collision_sans_nature_ni_pieces() -> None:
    ligne = finding("a", "b", collision_measures(volume=1000.0))
    assert detail_text(ligne) == f"volume commun 1000 mm³ (10 {FOIS} 10 {FOIS} 10 mm)"


def test_detail_d_une_collision_defaite_et_de_ses_copies() -> None:
    mesures = replace(collision_measures(joined=True, undone=True))
    ligne = replace(finding("a", "b", mesures), copies=3, repair=True)
    assert detail_text(ligne).endswith("assemblage défait, à réparer ; et 3 copies")


def test_detail_d_un_contact() -> None:
    assert detail_text(contact_finding("a", "b")) == "surface de contact 500 mm²"


def test_details_des_groupes() -> None:
    seule = GroupFinding(Nature.NOT_HELD, ("t1",))
    groupe = GroupFinding(Nature.NOT_HELD, ("t1", "t2"))
    vide = GroupFinding(Nature.FLOATING, ("e1",), nearest=nearest("joue", 3.0))
    isolee = GroupFinding(Nature.FLOATING, ("e1",))
    assert detail_text(seule) == "aucun assemblage ne la relie au reste de l'ensemble"
    assert detail_text(groupe) == "aucun assemblage ne les relie au reste de l'ensemble"
    assert detail_text(vide, labels=LIBELLES) == "à 3 mm de Joue gauche"
    assert detail_text(isolee) == "ne touche aucune autre pièce"


def test_ligne_de_paire() -> None:
    (ligne,) = build_rows(_rapport(contact_finding("e1", "joue")), labels=LIBELLES)
    assert ligne.nature_text == "Contact sans assemblage"
    assert ligne.parts_text == f"Étagère {FOIS} Joue gauche"
    assert ligne.parts == ("e1", "joue")
    assert ligne.pair == ("e1", "joue")
    assert ligne.contacts == (("e1", "joue"),)
    assert ligne.description.startswith("Contact sans assemblage : Étagère et Joue gauche")
    assert not ligne.nested


def test_actions_de_chaque_nature() -> None:
    collision = finding("a", "b", collision_measures())
    malgre = finding("a", "b", collision_measures(joined=True))
    contact = contact_finding("a", "b")
    assert actions_for(collision) == (RowAction.ASSEMBLE,)
    assert actions_for(contact) == (RowAction.GLUE, RowAction.ASSEMBLE)
    assert actions_for(malgre) == ()
    assert actions_for(GroupFinding(Nature.NOT_HELD, ("t",))) == (RowAction.ASSEMBLE,)


def test_empreinte_proposee_seulement_si_la_commande_existe() -> None:
    collision = finding("a", "b", collision_measures())
    assert RowAction.IMPRINT not in actions_for(collision)
    assert actions_for(collision, imprint_available=True) == (
        RowAction.ASSEMBLE,
        RowAction.IMPRINT,
    )
    assert RowAction.IMPRINT not in actions_for(contact_finding("a", "b"), imprint_available=True)


def test_rapprocher_seulement_si_la_piece_est_rapprochable() -> None:
    proche = GroupFinding(Nature.FLOATING, ("e1",), nearest=nearest("joue", 3.0), nearable=True)
    loin = GroupFinding(Nature.FLOATING, ("e1",), nearest=nearest("joue", 50.0))
    assert actions_for(proche) == (RowAction.ASSEMBLE, RowAction.MOVE_CLOSER)
    assert actions_for(loin) == (RowAction.ASSEMBLE,)


def test_aucune_action_sans_paire() -> None:
    assert actions_for(contact_finding("a", "b"), has_pair=False) == ()
    (seule,) = build_rows(_rapport(GroupFinding(Nature.FLOATING, ("e1",))))
    assert seule.pair is None
    assert seule.actions == ()


def test_piece_dans_le_vide_vise_sa_voisine() -> None:
    vide = GroupFinding(Nature.FLOATING, ("e1",), nearest=nearest("joue", 3.0), nearable=True)
    (ligne,) = build_rows(_rapport(vide), labels=LIBELLES)
    assert ligne.pair == ("e1", "joue")
    assert ligne.parts_text == "Étagère"
    assert ligne.detail == "à 3 mm de Joue gauche"
    assert ligne.contacts == ()  # rien à dessiner : un jeu n'a ni volume ni face commune
    assert ligne.actions == (RowAction.ASSEMBLE, RowAction.MOVE_CLOSER)


def test_groupe_non_tenu_suivi_de_ses_contacts_en_retrait() -> None:
    gauche, droite = contact_finding("e1", "joue"), contact_finding("dos", "e1")
    groupe = GroupFinding(
        Nature.NOT_HELD,
        ("e1",),
        main_parts=("joue", "dos"),
        contacts=(gauche, droite),
    )
    haut, premier, second = build_rows(_rapport(groupe), labels=LIBELLES)
    assert (haut.nature, haut.nested) == (Nature.NOT_HELD, False)
    assert haut.contacts == (gauche.key, droite.key)
    assert haut.actions == (RowAction.ASSEMBLE,)
    assert haut.pair == gauche.key  # le contact qui relie la pièce au groupe principal
    assert [(r.nature, r.nested) for r in (premier, second)] == [
        (Nature.UNJOINED_CONTACT, True)
    ] * 2
    assert premier.actions == (RowAction.GLUE, RowAction.ASSEMBLE)
    assert second.pair == droite.key


def test_le_groupe_vise_le_contact_vers_le_groupe_principal() -> None:
    entre_eux = contact_finding("t1", "t2")
    vers_le_groupe = contact_finding("t2", "joue")
    groupe = GroupFinding(
        Nature.NOT_HELD,
        ("t1", "t2"),
        main_parts=("joue",),
        contacts=(entre_eux, vers_le_groupe),
    )
    (haut, *_reste) = build_rows(_rapport(groupe))
    assert haut.pair == vers_le_groupe.key


def test_groupe_sans_contact_sans_action() -> None:
    (haut,) = build_rows(_rapport(GroupFinding(Nature.NOT_HELD, ("t",), main_parts=("joue",))))
    assert haut.pair is None
    assert haut.actions == ()


def test_rapport_propre_sans_ligne() -> None:
    assert build_rows(InterferenceReport()) == ()


def test_ordre_du_rapport_conserve() -> None:
    collision = finding("a", "b", collision_measures())
    contact = contact_finding("c", "d")
    rangs = [r.nature for r in build_rows(_rapport(collision, contact))]
    assert rangs == [Nature.COLLISION, Nature.UNJOINED_CONTACT]


def _resultat(portee: tuple[str, ...] | None = None) -> CheckResult:
    piece = CheckedPart("a", "Joue", cube(0), signature=1)
    return CheckResult(InterferenceReport(), {"a": piece}, portee, 0.01)


def test_libelles_du_resultat() -> None:
    assert _resultat().labels == {"a": "Joue"}


def test_un_resultat_par_document() -> None:
    magasin = ResultStore()
    un, deux = _resultat(), _resultat(("a",))
    magasin.put("Doc1", un)
    magasin.put("Doc2", deux)
    assert magasin.get("Doc1") is un
    assert magasin.get("Doc2") is deux
    assert magasin.get("Doc3") is None
    assert sorted(magasin.names()) == ["Doc1", "Doc2"]


def test_fermer_un_document_efface_son_rapport_et_son_cache() -> None:
    magasin = ResultStore()
    magasin.put("Doc1", _resultat())
    magasin.put("Doc2", _resultat())
    cache = magasin.cache("Doc1")
    assert magasin.cache("Doc1") is cache  # réutilisé d'une vérification à l'autre
    magasin.drop("Doc1")
    assert magasin.get("Doc1") is None
    assert magasin.get("Doc2") is not None
    assert magasin.cache("Doc1") is not cache
    magasin.drop("Inconnu")  # sans effet


def test_resultat_perime_apres_un_recalcul() -> None:
    magasin = ResultStore()
    assert not magasin.mark_stale("Doc1")  # jamais vérifié : rien à refaire
    magasin.put("Doc1", _resultat())
    assert not magasin.is_stale("Doc1")
    assert magasin.mark_stale("Doc1")
    assert magasin.is_stale("Doc1")
    magasin.put("Doc1", _resultat())  # nouveau résultat : à jour
    assert not magasin.is_stale("Doc1")
    magasin.mark_stale("Doc1")
    magasin.drop("Doc1")
    assert not magasin.is_stale("Doc1")
