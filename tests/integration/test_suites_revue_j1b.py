# SPDX-License-Identifier: LGPL-2.1-or-later
"""Suites de la revue finale de J1b (issue #11) : réouverture de documents altérés ou plus
récents, masse volumique de l'enregistrement de débit, accès à la bibliothèque."""

from __future__ import annotations

import importlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from tests.integration.aides import Board

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
wood_part = importlib.import_module("freecad.menuiserie.features.wood_part")
library = importlib.import_module("freecad.menuiserie.features.library")
restore = importlib.import_module("freecad.menuiserie.features.wood_material_restore")
schema = importlib.import_module("freecad.menuiserie.features.wood_part_schema")
materials = importlib.import_module("freecad.menuiserie.core.materials")

Reopen = Callable[[Any], Any]
HOSTILE = "\n‮" + "x" * 40


def retype(obj: Any, name: str, type_id: str, value: object) -> None:
    """Remplace la propriété ``name`` par une propriété de type ``type_id`` valant ``value``."""
    obj.removeProperty(name)
    obj.addProperty(type_id, name)
    setattr(obj, name, value)


def warnings_with(vue_rapport: Any, text: str) -> list[str]:
    """Avertissements contenant ``text``, chacun sur une seule ligne et sans caractère bidi."""
    warnings = [w for w in vue_rapport.de_niveau("Warning") if text in w]
    for warning in warnings:
        assert warning.count("\n") == 1
        assert "‮" not in warning
    return warnings


# --- Type de chaque propriété contrôlé à la réouverture -----------------------------------

UNITS = {"Length": "mm", "Density": "kg/m^3"}


@pytest.mark.parametrize(
    "version",
    [0, schema.MODEL_VERSION, schema.MODEL_VERSION + 1],
    ids=["ancien", "courant", "plus-recent"],
)
def test_categorie_d_un_type_inattendu_recreee(
    document: Any, rouvrir: Reopen, vue_rapport: Any, version: int, board: Board
) -> None:
    obj = board(document, "mdf")
    obj.Version = version
    retype(obj, "Category", "App::PropertyString", "Bogus" + HOSTILE)
    name = obj.Name
    vue_rapport.messages.clear()
    restored = rouvrir(document).getObject(name)
    assert restored.getTypeIdOfProperty("Category") == "App::PropertyEnumeration"
    assert restored.getEnumerationsOfProperty("Category") == list(wood_part.CATEGORIES)
    assert restored.Category == "MDF"
    assert restored.getEditorMode("Category") == ["ReadOnly"]
    assert restored.Version == max(version, schema.MODEL_VERSION)
    assert wood_part.record_of(restored).kind.value == "mdf"
    [warning] = warnings_with(vue_rapport, "type inattendu")
    assert "propriété Category" in warning
    assert "« App::PropertyString »" in warning
    assert "« Bogus\\n\\u202exxx" in warning


# Propriété, type inattendu, valeur écrite, valeur recréée (pièce en MDF).
RETYPED = [
    ("Length", "App::PropertyFloat", 1234.5, 800.0),
    ("Mark", "App::PropertyInteger", 7, ""),
    ("GrainDirection", "App::PropertyString", "Length", "None"),
    ("Density", "App::PropertyFloat", 1.0, 750.0),
    # Le matériau est retrouvé d'après l'autre propriété (issue #13) : pas le matériau par défaut.
    ("MaterialId", "App::PropertyInteger", 7, "mdf"),
    ("Material", "App::PropertyString", "Bogus", "MDF"),
]


@pytest.mark.parametrize(
    "case",
    RETYPED,
    ids=["cote", "repere", "fil", "masse-volumique", "id-materiau", "materiau"],
)
def test_chaque_propriete_d_un_type_inattendu_recreee(
    document: Any,
    rouvrir: Reopen,
    vue_rapport: Any,
    case: tuple[str, str, object, object],
    board: Board,
) -> None:
    name, type_id, value, expected = case
    obj = board(document, "mdf")
    retype(obj, name, type_id, value)
    part_name = obj.Name
    vue_rapport.messages.clear()
    restored = rouvrir(document).getObject(part_name)
    record = wood_part.record_of(restored)
    restored_value = getattr(restored, name)
    if hasattr(restored_value, "Value"):
        restored_value = round(float(restored_value.getValueAs(UNITS[name])), 6)
    assert restored_value == expected
    assert (record.material_id, record.density) == ("mdf", 750.0)
    assert len(warnings_with(vue_rapport, f"propriété {name} d'un type inattendu")) == 1
    restored.Document.recompute()
    assert restored.isValid()


def test_proprietes_bien_typees_sans_avertissement(
    document: Any, rouvrir: Reopen, vue_rapport: Any, board: Board
) -> None:
    obj = board(document)
    name = obj.Name
    vue_rapport.messages.clear()
    restored = rouvrir(document).getObject(name)
    assert vue_rapport.de_niveau("Warning") == []
    assert restored.Version == schema.MODEL_VERSION


# --- Document d'une version plus récente : valeurs d'énumération inconnues gardées --------


def future_part(board: Board, doc: Any) -> Any:
    """Pièce d'une version plus récente dont les énumérations ont une valeur ajoutée en fin de
    liste."""
    obj = board(doc)
    obj.Version = schema.MODEL_VERSION + 1
    obj.Category = [*wood_part.CATEGORIES, "Future"]
    obj.Category = "Future"
    obj.GrainDirection = [*wood_part.GRAIN_DIRECTIONS, "Diagonal"]
    obj.GrainDirection = "Diagonal"
    return obj


def test_version_plus_recente_garde_les_valeurs_inconnues(
    document: Any, rouvrir: Reopen, vue_rapport: Any, board: Board
) -> None:
    name = future_part(board, document).Name
    vue_rapport.messages.clear()
    restored = rouvrir(rouvrir(document)).getObject(name)
    assert (restored.Version, restored.Category, restored.GrainDirection) == (
        schema.MODEL_VERSION + 1,
        "Future",
        "Diagonal",
    )
    assert restored.getEnumerationsOfProperty("Category") == [*wood_part.CATEGORIES, "Future"]
    assert restored.getEnumerationsOfProperty("GrainDirection")[-1] == "Diagonal"
    kept = warnings_with(vue_rapport, "conservée telle quelle")
    assert len(kept) == 4  # deux par réouverture
    assert "« Future » inconnue pour Category" in kept[0]
    assert "« Diagonal » inconnue pour GrainDirection" in kept[1]
    assert warnings_with(vue_rapport, "remplacée par") == []
    restored.Document.recompute()
    assert restored.isValid()


def test_version_plus_recente_valeur_connue_liste_canonique(
    document: Any, rouvrir: Reopen, vue_rapport: Any, board: Board
) -> None:
    obj = board(document, "mdf")
    obj.Version = schema.MODEL_VERSION + 1
    obj.Category = ["MDF", "Future"]
    obj.Category = "MDF"
    name = obj.Name
    vue_rapport.messages.clear()
    restored = rouvrir(document).getObject(name)
    assert restored.Category == "MDF"
    assert restored.getEnumerationsOfProperty("Category") == list(wood_part.CATEGORIES)
    assert warnings_with(vue_rapport, "inconnue pour") == []


# --- Pièce d'un document plus récent : matériau en lecture seule (issue #13) ---------------


def test_version_courante_materiau_modifiable_plus_recente_en_lecture_seule(
    document: Any, rouvrir: Reopen, board: Board
) -> None:
    obj = board(document, "mdf")
    assert obj.getEditorMode("Material") == []
    obj.Version = schema.MODEL_VERSION + 1
    name = obj.Name
    restored = rouvrir(document).getObject(name)
    assert restored.getEditorMode("Material") == ["ReadOnly"]


def test_version_plus_recente_le_choix_du_materiau_n_est_pas_suivi(
    document: Any, rouvrir: Reopen, board: Board
) -> None:
    obj = board(document, "mdf")
    obj.Version = schema.MODEL_VERSION + 1
    name = obj.Name
    restored = rouvrir(document).getObject(name)
    before = (restored.MaterialId, restored.Category, restored.Density.Value)
    restored.Material = "Chêne"
    assert (restored.MaterialId, restored.Category, restored.Density.Value) == before
    with pytest.raises(wood_part.UnsupportedPartError, match="plus récente"):
        wood_part.set_material(restored, "chene")
    assert restored.MaterialId == "mdf"


def test_version_plus_recente_connue_entre_dans_record_of(
    document: Any, rouvrir: Reopen, board: Board
) -> None:
    obj = board(document, "mdf")
    obj.Version = schema.MODEL_VERSION + 1
    name = obj.Name
    assert wood_part.record_of(rouvrir(document).getObject(name)).material_id == "mdf"


def test_categorie_inconnue_record_of_leve_une_erreur_traduite(
    document: Any, rouvrir: Reopen, board: Board
) -> None:
    name = future_part(board, document).Name
    restored = rouvrir(document).getObject(name)
    with pytest.raises(wood_part.UnsupportedPartError, match="« Future » inconnue pour Category"):
        wood_part.record_of(restored)


# --- Masse volumique de l'enregistrement de débit -----------------------------------------


@pytest.mark.parametrize("material_id", ["chene", "hetre", "cp-bouleau", "mdf"])
def test_masse_volumique_exacte_apres_reouverture(
    document: Any, rouvrir: Reopen, material_id: str, board: Board
) -> None:
    obj = board(document, material_id)
    expected = library.get_library().get(material_id).density
    name = obj.Name
    assert wood_part.record_of(obj).density == expected
    restored = rouvrir(document).getObject(name)
    assert wood_part.record_of(restored).density == expected


# --- Matériau de la pièce d'après MaterialId : une seule aide -----------------------------


def test_materiau_enregistre_d_apres_son_identifiant(document: Any, board: Board) -> None:
    obj = board(document, "mdf")
    current = library.get_library()
    assert restore.stored_material(obj, current) is current.get("mdf")
    obj.MaterialId = "disparu"
    assert restore.stored_material(obj, current) is None
    assert restore.migration_material(obj, current) is current.default_material()
    obj.removeProperty("MaterialId")
    assert restore.stored_material(obj, current) is None
    assert restore.stored_material(obj, materials.MaterialLibrary(())) is None


def test_famille_par_defaut_partagee(document: Any, board: Board) -> None:
    current = library.get_library()
    assert schema.material_kind(current.get("mdf")) is materials.MaterialKind.MDF
    assert schema.material_kind(None) is materials.MaterialKind.SOLID
    obj = board(document, "mdf")
    obj.removeProperty("Category")
    assert schema.part_kind(obj, None) is materials.MaterialKind.SOLID
    assert schema.part_kind(obj, current.get("cp-bouleau")) is materials.MaterialKind.PLYWOOD


# --- Bibliothèque lue une fois par réouverture ; construction directe sans bibliothèque ---


def test_bibliotheque_lue_une_fois_par_piece_rouverte(
    document: Any, rouvrir: Reopen, monkeypatch: pytest.MonkeyPatch, board: Board
) -> None:
    obj = board(document)
    obj.removeProperty("Version")
    name = obj.Name
    calls: list[None] = []
    get_library = wood_part.get_library

    def counted() -> Any:
        calls.append(None)
        return get_library()

    monkeypatch.setattr(wood_part, "get_library", counted)
    restored = rouvrir(document).getObject(name)
    assert restored.Version == schema.MODEL_VERSION
    assert len(calls) == 1


def test_construction_directe_avec_bibliotheque_vide(
    document: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(library, "builtin_library_path", lambda: tmp_path / "absente.json")
    assert len(library.reload_library()) == 0
    obj = document.addObject("Part::FeaturePython", "Piece")
    with pytest.raises(materials.UnknownMaterialError):
        wood_part.WoodPart(obj)
    assert isinstance(obj.Proxy, wood_part.WoodPart)
    assert "Length" not in obj.PropertiesList
