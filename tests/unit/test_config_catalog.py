# SPDX-License-Identifier: LGPL-2.1-or-later
"""Catalogue de réglages ``kit/config.catalog`` (ADR 0069) : validation bornée."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.kit.config.catalog import (
    MAX_TEXT_LENGTH,
    REMEMBER_SUFFIX,
    Catalog,
    Kind,
    Reason,
    Setting,
    SettingError,
    coerce,
)
from tests.unit.aides_config import length_setting, sample_catalog

# --- catalogue --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "reason"),
    [
        ("2", Reason.WRONG_TYPE),
        (True, Reason.WRONG_TYPE),
        (math.nan, Reason.NOT_FINITE),
        (math.inf, Reason.NOT_FINITE),
        (-0.001, Reason.BELOW_MINIMUM),
        (20.001, Reason.ABOVE_MAXIMUM),
    ],
)
def test_nombre_refuse(value: object, reason: Reason) -> None:
    with pytest.raises(SettingError) as refus:
        length_setting().check(value)
    assert refus.value.reason is reason
    assert refus.value.key == "Jeu"


@pytest.mark.parametrize("value", [0, 0.0, 20, 2.5])
def test_nombre_accepte_aux_bornes_et_entier_devenu_reel(value: float) -> None:
    checked = length_setting().check(value)
    assert checked == value
    assert isinstance(checked, float)


def test_entier_refuse_un_reel_et_un_booleen() -> None:
    setting = sample_catalog().get("Nombre")
    assert setting.check(1) == 1
    for value in (2.0, True, 0, 10):
        with pytest.raises(SettingError):
            setting.check(value)


def test_case_a_cocher_n_accepte_qu_un_booleen() -> None:
    setting = sample_catalog().get("Debouchant")
    assert setting.check(True) is True
    with pytest.raises(SettingError, match="wrong_type"):
        setting.check(1)


def test_choix_et_textes() -> None:
    catalog = sample_catalog()
    assert catalog.get("Profil").check("Chamfer") == "Chamfer"
    with pytest.raises(SettingError) as refus:
        catalog.get("Profil").check("Ogee")
    assert refus.value.reason is Reason.NOT_A_CHOICE
    path = catalog.get("Dossier")
    assert path.check("/donnees/atelier") == "/donnees/atelier"
    for value, reason in (
        ("/" + "a" * MAX_TEXT_LENGTH, Reason.TEXT_TOO_LONG),
        ("ligne\nsuivante", Reason.FORBIDDEN_CHARACTER),
        ("\u202edossier", Reason.FORBIDDEN_CHARACTER),
    ):
        with pytest.raises(SettingError) as refus:
            path.check(value)
        assert refus.value.reason is reason
    assert path.check("/" + "a" * (MAX_TEXT_LENGTH - 1))


def test_chemin_relatif_refuse_et_dossier_personnel_accepte() -> None:
    path = sample_catalog().get("Dossier")
    assert path.check("") == ""  # vide : valeur par défaut
    for value in ("atelier/pieces", "./pieces", "~utilisateur/pieces"):
        with pytest.raises(SettingError) as refus:
            path.check(value)
        assert refus.value.reason is Reason.NOT_ABSOLUTE
    assert path.check("~") == "~"
    assert path.check("~/atelier") == "~/atelier"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"key": "1clé"},
        {"key": "a" * 65},
        {"key": "avec.point"},
        {"default": 25.0},
        {"minimum": 5.0, "maximum": 1.0, "default": 3.0},
    ],
)
def test_catalogue_mal_ecrit_refuse_a_la_construction(kwargs: dict[str, object]) -> None:
    fields: dict[str, object] = {
        "key": "Jeu",
        "kind": Kind.FLOAT,
        "default": 2.0,
        "label": "Jeu",
        "tooltip": "Jeu.",
        "group": "G",
        "minimum": 0.0,
        "maximum": 20.0,
    }
    fields.update(kwargs)
    with pytest.raises(ValueError):
        Setting(**fields)  # type: ignore[arg-type]


def test_choix_sans_valeurs_refuse() -> None:
    with pytest.raises(ValueError, match="sans valeurs"):
        Setting("Profil", Kind.CHOICE, "Round", "Profil", "Profil.", "Chants")


def test_coerce_rend_la_valeur_par_defaut_si_absente_ou_abimee() -> None:
    setting = length_setting()
    assert coerce(setting, None) == 2.0
    assert coerce(setting, "abîmé") == 2.0
    assert coerce(setting, 50.0) == 2.0
    assert coerce(setting, 3.0) == 3.0


def test_catalogue_cles_uniques_inconnue_et_groupes() -> None:
    with pytest.raises(ValueError, match="double"):
        Catalog([length_setting(), length_setting()])
    catalog = sample_catalog()
    assert len(catalog) == 5
    assert "Jeu" in catalog
    assert "Inconnu" not in catalog
    with pytest.raises(SettingError) as refus:
        catalog.get("Inconnu")
    assert refus.value.reason is Reason.UNKNOWN_KEY
    assert catalog.groups() == ("Assemblages", "Chants", "Stockage")


def test_entier_trop_grand_pour_un_reel_est_refuse_proprement() -> None:
    """Un entier hors de portée d'un ``float`` doit être un refus codé, pas ``OverflowError``
    (sinon ``coerce`` et ``record_used`` laissent passer l'exception)."""
    setting = length_setting()
    with pytest.raises(SettingError) as refus:
        setting.check(10**400)
    assert refus.value.reason is Reason.ABOVE_MAXIMUM
    with pytest.raises(SettingError):
        setting.check(-(10**400))
    assert coerce(setting, 10**400) == setting.default


def test_cle_reservee_au_dernier_utilise_refusee() -> None:
    """Une clé ``…RememberLast`` entrerait en collision avec la case « Dernier utilisé »."""
    with pytest.raises(ValueError, match="réservée"):
        Catalog([length_setting(key=f"Cote{REMEMBER_SUFFIX}")])


def test_choix_lu_dans_une_autre_casse() -> None:
    setting = Setting(
        "Format", Kind.CHOICE, "A3", "Format", "Format.", "Plans", choices=("A3", "A4")
    )
    assert coerce(setting, " a4 ") == "A4"
    assert coerce(setting, "Z9") == "A3"
    with pytest.raises(SettingError):
        setting.check("a4")  # la lecture stricte (import) ne tolère pas la casse


# --- bornes d'entrée d'une brique réutilisable (audit du 2026-12-06, m9) ---------------------


def _text_setting(max_length: int | None) -> Setting:
    return Setting("Texte", Kind.TEXT, "", "Texte", "Un texte.", "Groupe", max_length=max_length)


def test_longueur_maximale_d_un_texte_bornee_par_le_catalogue() -> None:
    assert _text_setting(MAX_TEXT_LENGTH).max_length == MAX_TEXT_LENGTH
    with pytest.raises(ValueError, match="longueur maximale"):
        _text_setting(MAX_TEXT_LENGTH + 1)
    with pytest.raises(ValueError, match="longueur maximale"):
        _text_setting(-1)


def test_entier_sans_bornes_prend_celles_de_freecad() -> None:
    from freecad.menuiserie.kit.config.catalog import INT_MAXIMUM, INT_MINIMUM

    setting = Setting("Nombre", Kind.INT, 0, "Nombre", "Un entier.", "Groupe")
    assert (setting.minimum, setting.maximum) == (INT_MINIMUM, INT_MAXIMUM)
    # valeurs littérales d'un entier 32 bits signé de FreeCAD (pas de test circulaire)
    assert (INT_MINIMUM, INT_MAXIMUM) == (-2147483648, 2147483647)
    assert setting.check(2147483647) == 2147483647
    with pytest.raises(SettingError):
        setting.check(2147483648)
    with pytest.raises(SettingError):
        setting.check(-2147483649)
    assert setting.check(INT_MAXIMUM) == INT_MAXIMUM
    assert setting.check(INT_MINIMUM) == INT_MINIMUM
    with pytest.raises(SettingError) as refus:
        setting.check(INT_MAXIMUM + 1)
    assert refus.value.reason is Reason.ABOVE_MAXIMUM
    with pytest.raises(SettingError) as refus:
        setting.check(INT_MINIMUM - 1)
    assert refus.value.reason is Reason.BELOW_MINIMUM


def test_entier_aux_bornes_au_dela_de_32_bits_refuse_au_catalogue() -> None:
    with pytest.raises(ValueError, match="32 bits"):
        Setting("Nombre", Kind.INT, 0, "N", "Un entier.", "G", maximum=2.0**40)


def test_reel_sans_bornes_reste_sans_bornes() -> None:
    setting = Setting("Reel", Kind.FLOAT, 0.0, "R", "Un réel.", "G")
    assert (setting.minimum, setting.maximum) == (None, None)
