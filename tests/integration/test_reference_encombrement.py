# SPDX-License-Identifier: LGPL-2.1-or-later
"""État de référence de l'encombrement du dessin d'une pièce en bois (ADR 0074, spécification
« Réparer les assemblages », § 4.1 et 10, lot RA-b), dans un vrai document.

``DrawnBounds`` écrite par ``execute()``, référence initialisée à la conversion, esquisse allongée,
quart de tour de ``SourceAxes``, copies de répétition et dissociation, réouverture, ancien fichier.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

import pytest

from tests.integration.aides import touched_names
from tests.integration.test_piece_en_bois import box, rectangle

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
Part = pytest.importorskip("Part")
Sketcher = pytest.importorskip("Sketcher")
api = importlib.import_module("freecad.menuiserie.api")
reference = importlib.import_module("freecad.menuiserie.features.drawn_reference")
store = importlib.import_module("freecad.menuiserie.features.drawn_bounds_store")
repeat = importlib.import_module("freecad.menuiserie.features.repeat")
shaped_part: Any = importlib.import_module("freecad.menuiserie.features.shaped_part")

Reopen = Callable[[Any], Any]
TOLERANCE_MM = 0.01
SIZE = (200.0, 100.0, 50.0)
NAMES = ("DrawnBounds", "SourceBounds", "SourceBoundsAxes")


def corners(part: Any, name: str = "DrawnBounds") -> list[tuple[float, float, float]]:
    """Points de la propriété ``name`` de ``part``, en tuples."""
    return [(v.x, v.y, v.z) for v in getattr(part, name)]


def assert_corners(part: Any, low: tuple[float, ...], high: tuple[float, ...], name: str) -> None:
    found = corners(part, name)
    assert len(found) == 2
    assert found[0] == pytest.approx(low, abs=1e-3)
    assert found[1] == pytest.approx(high, abs=1e-3)


def flat(rows: list[Any]) -> list[float]:
    """Valeurs de ``rows`` (liste de tuples) mises à plat, pour ``pytest.approx``."""
    return [value for row in rows for value in row]


def deltas(part: Any) -> list[tuple[float, float]]:
    """Écarts (face basse, face haute) de ``part`` sur chaque axe ; ``[]`` si à initialiser."""
    state = reference.reference_state(part)
    return [] if state is None else [(axis.low, axis.high) for axis in state.axes]


def shaped_box(doc: Any, mark: str = "Pied") -> Any:
    """Pièce en bois d'une boîte de ``SIZE`` (repère identique à celui de la source)."""
    part = api.make_shaped_part(box(doc, SIZE), mark=mark)
    doc.recompute()
    return part


def redraw(sketch: Any, x0: float, y0: float, x1: float, y1: float) -> None:
    """Remplace le dessin de ``sketch`` par le rectangle ``(x0, y0)`` - ``(x1, y1)`` (dans le
    repère de l'esquisse : son ``Placement`` n'entre pas dans la forme de la source)."""
    sketch.deleteAllGeometry()
    points = [App.Vector(x0, y0, 0), App.Vector(x1, y0, 0), App.Vector(x1, y1, 0)]
    points.append(App.Vector(x0, y1, 0))
    for index, start in enumerate(points):
        sketch.addGeometry(Part.LineSegment(start, points[(index + 1) % 4]), False)
    for index in range(4):
        sketch.addConstraint(Sketcher.Constraint("Coincident", index, 2, (index + 1) % 4, 1))
    sketch.Document.recompute()


def sketched(doc: Any, width: float = 300.0, height: float = 120.0) -> tuple[Any, Any]:
    """Esquisse rectangulaire et pièce en bois qui en est tirée."""
    sketch = doc.addObject("Sketcher::SketchObject", "Profil")
    rectangle(sketch, width, height)
    doc.recompute()
    part = api.make_shaped_part(sketch, mark="Planche")
    doc.recompute()
    return sketch, part


def stretch_left(sketch: Any, by: float = 100.0) -> None:
    """Allonge le rectangle de l'esquisse de ``by`` mm vers la gauche (X négatifs)."""
    redraw(sketch, -by, 0.0, 300.0, 120.0)


def turned(part: Any, degrees: float) -> None:
    """Tourne le repère de ``SourceAxes`` de ``degrees`` autour de Z, sans bouger la pièce."""
    spin = App.Placement(App.Vector(), App.Rotation(App.Vector(0, 0, 1), degrees))
    part.SourceAxes = spin.multiply(part.SourceAxes)
    part.Document.recompute()


# --- Propriétés : schéma, version ------------------------------------------------------------


def test_trois_proprietes_masquees_en_lecture_seule_au_statut_output(document: Any) -> None:
    part = shaped_box(document)
    for name in NAMES:
        assert name in part.PropertiesList
        assert part.getEditorMode(name) == ["ReadOnly", "Hidden"]
        assert "Output" in part.getPropertyStatus(name)
        assert part.getGroupOfProperty(name) == "Forme"
        assert part.getDocumentationOfProperty(name)
    assert part.getTypeIdOfProperty("DrawnBounds") == "App::PropertyVectorList"
    assert part.getTypeIdOfProperty("SourceBounds") == "App::PropertyVectorList"
    assert part.getTypeIdOfProperty("SourceBoundsAxes") == "App::PropertyPlacement"
    assert part.Version == 1 == shaped_part.MODEL_VERSION


# --- DrawnBounds écrite par execute() --------------------------------------------------------


def test_drawn_bounds_ecrite_a_l_execution(document: Any) -> None:
    part = shaped_box(document)
    assert_corners(part, (0, 0, 0), SIZE, "DrawnBounds")


def test_drawn_bounds_suit_le_dessin_dans_le_repere_de_source_axes(document: Any) -> None:
    sketch, part = sketched(document)
    assert part.SourceAxes.Rotation.multVec(App.Vector(1, 0, 0)).x == pytest.approx(1.0)
    assert_corners(part, (0, 0, 0), (300, 120, 22), "DrawnBounds")
    stretch_left(sketch)
    assert_corners(part, (-100, 0, 0), (300, 120, 22), "DrawnBounds")
    # Avant la translation de la forme locale : la pièce, elle, reste ramenée à l'origine.
    assert part.Shape.BoundBox.XMin == pytest.approx(0.0, abs=1e-6)
    assert part.Length.Value == pytest.approx(400.0, abs=1e-3)


def test_drawn_bounds_ne_remet_pas_la_piece_a_recalculer(document: Any) -> None:
    sketch, _part = sketched(document)
    stretch_left(sketch)
    assert touched_names(document) == []
    assert document.recompute() == 0  # rien à refaire : l'écriture de sortie ne touche pas l'objet
    assert touched_names(document) == []


def test_drawn_bounds_n_est_ecrite_que_si_elle_change(document: Any) -> None:
    sketch, part = sketched(document)
    before = corners(part)
    part.touch()
    document.recompute()
    assert corners(part) == before
    stretch_left(sketch)
    assert corners(part) != before


# --- Référence initialisée à la conversion --------------------------------------------------


def test_reference_initialisee_a_la_conversion(document: Any) -> None:
    part = shaped_box(document)
    assert_corners(part, (0, 0, 0), SIZE, "SourceBounds")
    assert part.SourceBoundsAxes.isSame(part.SourceAxes, 1e-9)
    assert deltas(part) == [(0.0, 0.0)] * 3
    assert not reference.is_modified(part)


def test_conversion_d_une_esquisse_hors_de_l_origine(document: Any) -> None:
    sketch = document.addObject("Sketcher::SketchObject", "Profil")
    rectangle(sketch, 300.0, 120.0)
    redraw(sketch, 500.0, 70.0, 800.0, 190.0)
    part = api.make_shaped_part(sketch)
    document.recompute()
    assert_corners(part, (500, 70, 0), (800, 190, 22), "DrawnBounds")
    assert flat(corners(part, "SourceBounds")) == pytest.approx(flat(corners(part)))
    assert not reference.is_modified(part)


def test_la_reference_ne_bouge_pas_quand_le_dessin_change(document: Any) -> None:
    sketch, part = sketched(document)
    stretch_left(sketch)
    assert_corners(part, (0, 0, 0), (300, 120, 22), "SourceBounds")


def test_esquisse_allongee_vers_la_gauche(document: Any) -> None:
    sketch, part = sketched(document)
    stretch_left(sketch, 100.0)
    x, y, z = deltas(part)
    assert x == pytest.approx((-100.0, 0.0), abs=1e-3)  # Δ⁻ négatif, Δ⁺ nul
    assert y == pytest.approx((0.0, 0.0), abs=1e-3)
    assert z == pytest.approx((0.0, 0.0), abs=1e-3)
    assert reference.is_modified(part)


def test_accepter_la_reference_efface_les_ecarts(document: Any) -> None:
    sketch, part = sketched(document)
    stretch_left(sketch)
    assert reference.accept_reference(part) is True
    assert touched_names(document) == []
    assert not reference.is_modified(part)
    assert_corners(part, (-100, 0, 0), (300, 120, 22), "SourceBounds")
    assert reference.accept_reference(part) is False  # rien à réécrire


def test_translation_pure_du_dessin_est_un_ecart_egal_des_deux_faces(document: Any) -> None:
    sketch, part = sketched(document)
    redraw(sketch, 40.0, 0.0, 340.0, 120.0)
    x, _y, _z = deltas(part)
    assert x == pytest.approx((40.0, 40.0), abs=1e-3)
    assert reference.is_modified(part)


def test_ecart_sous_la_tolerance_n_est_pas_une_modification(document: Any) -> None:
    sketch, part = sketched(document)
    redraw(sketch, 0.0, 0.0, 300.0 + TOLERANCE_MM * 0.5, 120.0)
    assert not reference.is_modified(part)
    redraw(sketch, 0.0, 0.0, 300.0 + TOLERANCE_MM * 3, 120.0)
    assert reference.is_modified(part)


# --- Quart de tour de SourceAxes -------------------------------------------------------------


def test_quart_de_tour_de_source_axes_tourne_la_reference_sans_ecart(document: Any) -> None:
    part = shaped_box(document)
    turned(part, 90.0)
    assert_corners(part, (0, -200, 0), (100, 0, 50), "DrawnBounds")
    assert flat(deltas(part)) == pytest.approx([0.0] * 6)  # lue tournée, sans rien écrire
    assert not reference.is_modified(part)
    assert_corners(part, (0, 0, 0), SIZE, "SourceBounds")  # pas encore recalée


def test_recalage_ecrit_la_reference_tournee(document: Any) -> None:
    part = shaped_box(document)
    turned(part, 90.0)
    assert reference.realign_reference(part) is True
    assert_corners(part, (0, -200, 0), (100, 0, 50), "SourceBounds")
    assert part.SourceBoundsAxes.isSame(part.SourceAxes, 1e-9)
    assert touched_names(document) == []
    assert reference.realign_reference(part) is False
    assert not reference.is_modified(part)


def test_quatre_quarts_de_tour_ramenent_la_reference(document: Any) -> None:
    part = shaped_box(document)
    for _ in range(4):
        turned(part, 90.0)
        reference.realign_reference(part)
    assert_corners(part, (0, 0, 0), SIZE, "SourceBounds")
    assert not reference.is_modified(part)


def test_quart_de_tour_garde_les_ecarts_du_dessin(document: Any) -> None:
    sketch, part = sketched(document)
    stretch_left(sketch)
    turned(part, 90.0)
    x, y, z = deltas(part)  # l'écart de 100 mm en -X est maintenant sur l'axe Y, face haute
    assert x == pytest.approx((0.0, 0.0), abs=1e-3)
    assert y == pytest.approx((0.0, 100.0), abs=1e-3)
    assert z == pytest.approx((0.0, 0.0), abs=1e-3)


def test_rotation_qui_n_est_pas_un_quart_de_tour_reinitialise(document: Any) -> None:
    part = shaped_box(document)
    turned(part, 30.0)
    assert reference.reference_state(part) is None  # à initialiser
    assert reference.realign_reference(part) is True
    assert flat(corners(part, "SourceBounds")) == pytest.approx(flat(corners(part)))
    assert not reference.is_modified(part)


# --- Copies de répétition -------------------------------------------------------------------


def repeated(doc: Any) -> tuple[Any, Any, Any]:
    """Pièce en bois d'une esquisse, sa répétition (trois copies) et la première copie."""
    sketch, source = sketched(doc)
    rep = api.make_repeat([source], api.RepeatParams(count=3, step=200.0, axis="Y"))
    doc.recompute()
    return sketch, source, repeat.copies_of(rep)[0]


def test_la_copie_a_la_reference_de_la_source(document: Any) -> None:
    _sketch, source, copy = repeated(document)
    assert repeat.is_copy(copy)
    assert reference.reference_owner(copy) is source
    assert flat(corners(copy, "SourceBounds")) == pytest.approx(
        flat(corners(source, "SourceBounds"))
    )
    assert flat(corners(copy)) == pytest.approx(
        flat(corners(source))
    )  # son propre DrawnBounds, mêmes coins


def test_la_copie_est_modifiee_quand_sa_source_l_est(document: Any) -> None:
    sketch, source, copy = repeated(document)
    stretch_left(sketch)
    assert reference.is_modified(source) and reference.is_modified(copy)
    assert flat(deltas(copy)) == pytest.approx(flat(deltas(source)))


def test_la_copie_n_a_pas_de_recalage_propre(document: Any) -> None:
    _sketch, _source, copy = repeated(document)
    before = corners(copy, "SourceBounds")
    assert reference.realign_reference(copy) is False
    assert corners(copy, "SourceBounds") == before


def test_dissocier_prend_l_etat_courant_pour_reference(document: Any) -> None:
    sketch, source, copy = repeated(document)
    stretch_left(sketch)
    assert reference.is_modified(copy)
    api.dissociate(copy)
    assert not repeat.is_copy(copy)
    assert_corners(copy, (-100, 0, 0), (300, 120, 22), "SourceBounds")
    assert copy.SourceBoundsAxes.isSame(copy.SourceAxes, 1e-9)
    assert not reference.is_modified(copy)
    assert reference.is_modified(source)  # la source garde sa référence d'origine


# --- Réouverture et anciens fichiers --------------------------------------------------------


def test_la_reference_survit_a_la_reouverture(document: Any, rouvrir: Reopen) -> None:
    sketch, part = sketched(document)
    stretch_left(sketch)
    name = part.Name
    reopened = rouvrir(document)
    again = reopened.getObject(name)
    assert_corners(again, (0, 0, 0), (300, 120, 22), "SourceBounds")
    assert_corners(again, (-100, 0, 0), (300, 120, 22), "DrawnBounds")
    assert deltas(again)[0] == pytest.approx((-100.0, 0.0), abs=1e-3)
    assert again.Version == 1


def test_ancien_fichier_sans_les_proprietes(document: Any, rouvrir: Reopen) -> None:
    part = shaped_box(document)
    name = part.Name
    for prop in NAMES:
        part.removeProperty(prop)
    reopened = rouvrir(document)
    old = reopened.getObject(name)
    for prop in NAMES:
        assert prop in old.PropertiesList
        assert old.getEditorMode(prop) == ["ReadOnly", "Hidden"]
        assert "Output" in old.getPropertyStatus(prop)
    assert old.Version == 1  # jamais portée à 2
    assert_corners(old, (0, 0, 0), SIZE, "DrawnBounds")  # dessin enregistré, lu à l'ouverture
    assert_corners(old, (0, 0, 0), SIZE, "SourceBounds")  # pris pour référence
    assert deltas(old) == [(0.0, 0.0)] * 3
    reopened.recompute()
    assert touched_names(reopened) == []
    assert reference.accept_reference(old) is False  # rien à réécrire


def test_ancien_fichier_esquisse_modifiee_apres_l_ouverture(document: Any, rouvrir: Reopen) -> None:
    """Fichier d'avant l'ADR 0074 : l'esquisse allongée après l'ouverture est vue comme modifiée
    (la référence est le dessin enregistré, pas celui du premier contrôle de l'atelier)."""
    sketch, part = sketched(document)
    names = part.Name, sketch.Name
    for prop in NAMES:
        part.removeProperty(prop)
    reopened = rouvrir(document)
    old, again = (reopened.getObject(name) for name in names)
    stretch_left(again)
    reopened.recompute()
    assert reference.is_modified(old) is True
    assert deltas(old)[0] == pytest.approx((-100.0, 0.0), abs=1e-3)


def test_ancien_fichier_source_illisible_sans_reference(document: Any, rouvrir: Reopen) -> None:
    sketch, part = sketched(document)
    name = part.Name
    for prop in NAMES:
        part.removeProperty(prop)
    sketch.addGeometry(Part.Circle(App.Vector(800, 60, 0), App.Vector(0, 0, 1), 20), False)
    document.recompute()  # deux profils : la pièce est en erreur
    reopened = rouvrir(document)
    assert corners(reopened.getObject(name), "SourceBounds") == []  # le contrôle l'initialisera


def test_valeurs_invalides_vues_comme_absentes(document: Any) -> None:
    part = shaped_box(document)
    part.SourceBounds = [App.Vector(5, 0, 0), App.Vector(1, 1, 1)]  # min > max
    assert deltas(part) == []
    part.SourceBounds = [App.Vector(0, 0, 0)]  # un seul point
    assert deltas(part) == []
    part.SourceBounds = [App.Vector(0, 0, 0), App.Vector(float("nan"), 1, 1)]
    assert deltas(part) == []
    assert store.read_bounds(part, "SourceBounds") is None


def test_aucune_ecriture_pendant_un_recalcul(document: Any) -> None:
    """``accept_reference`` refuse d'écrire tant que la pièce est en cours de recalcul."""
    part = shaped_box(document)
    part.SourceBounds = []  # à initialiser : accept_reference écrirait si on le laissait faire
    seen: list[bool] = []
    original = shaped_part.shaped_form

    def spying(obj: Any) -> Any:  # appelée par execute(), donc pendant le recalcul
        seen.append(reference.accept_reference(obj))
        return original(obj)

    shaped_part.shaped_form = spying
    try:
        part.touch()
        document.recompute()
    finally:
        shaped_part.shaped_form = original
    assert seen == [False]
    assert corners(part, "SourceBounds") == []
    assert reference.accept_reference(part) is True  # hors recalcul, elle écrit
