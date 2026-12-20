# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cas limites du contrôleur de forme dans la vue 3D (revue testeur, 2026-12-10) : valeurs
illisibles ou invalides, refus du panneau, Échap, case « Coter depuis le centre » décochée,
forme tournée, trou et découpe."""

from __future__ import annotations

import math
from typing import Any

import pytest

from freecad.menuiserie.core.machining import (
    DimKey,
    Mode,
    PartSize,
    ShapeEditor,
    check_values,
    default_values,
)
from freecad.menuiserie.core.machining._shape_box import shape_box

SIZE = PartSize(600.0, 400.0, 18.0)


class Dessus:
    """Vue de dessus simulée : 1 pixel par mm."""

    def to_screen(self, at: tuple[float, float]) -> tuple[float, float]:
        return at

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return pixel

    def mm(self, pixels: float) -> float:
        return pixels


class VueAveugle(Dessus):
    """Le curseur ne touche pas la face."""

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return None


def lumiere(**values: Any) -> dict[str, Any]:
    base = default_values(Mode.CUT)
    base.update(UReference="start", UOffset=220.0, VReference="start", VOffset=250.0)
    base.update(values)
    return base


def editeur(values: dict[str, Any] | None = None) -> tuple[ShapeEditor, list[dict[str, Any]]]:
    written: list[dict[str, Any]] = []
    return ShapeEditor(values or lumiere(), SIZE, written.append), written


def test_valeurs_illisibles_sans_boite() -> None:
    edit, written = editeur(lumiere(Family="notch"))
    assert edit.box() is None and edit.layout() is None
    assert edit.value(DimKey.LEFT) == 0.0
    assert not edit.type_value(DimKey.LEFT, 10.0) and not edit.press(Dessus(), (220.0, 250.0))
    assert not edit.move(Dessus(), (0.0, 0.0)) and written == []


@pytest.mark.parametrize("family", ["groove", "corner", "sketch"])
def test_familles_sans_forme_posee(family: str) -> None:
    assert shape_box(lumiere(Family=family), SIZE) is None


@pytest.mark.parametrize(
    "bad",
    [{"ShapeKind": "inconnue"}, {"Family": "inconnue"}, {"ShapeLength": 0.0}, {"ShapeLength": 1e9}],
)
def test_shape_box_refuse_sans_lever(bad: dict[str, Any]) -> None:
    """Docstring de shape_box : ``None`` si l'usinage est refusé (essence, famille ou cote
    hors bornes) ; aujourd'hui ValueError / MachiningError remonte jusqu'au dessin."""
    assert shape_box(lumiere(**bad), SIZE) is None


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf, -1.0, -1e-9])
def test_cote_tapee_invalide_ignoree(value: float) -> None:
    edit, written = editeur()
    for key in DimKey:
        if key is DimKey.ANGLE and math.isfinite(value):
            continue  # un angle négatif tourne dans l'autre sens
        assert not edit.type_value(key, value)
    assert written == [] and edit.values == lumiere()


@pytest.mark.parametrize("value", [math.nan, math.inf, -1.0])
def test_cote_tapee_invalide_est_refusee_avec_un_message(value: float) -> None:
    edit, _written = editeur()
    annonces: list[str] = []
    edit.changed = lambda: annonces.append(edit.message)
    assert not edit.type_value(DimKey.LEFT, value)
    assert edit.message and annonces == [edit.message]  # un message, annoncé une fois
    assert edit.type_value(DimKey.LEFT, 10.0) and edit.message == ""  # effacé à la saisie suivante


def test_from_center_en_lecture_seule() -> None:
    edit, _written = editeur()
    with pytest.raises(AttributeError):
        edit.from_center = False  # type: ignore[misc]
    edit.set_from_center(False)
    assert not edit.from_center


def test_proposition_annoncee_une_seule_fois_meme_si_le_panneau_relit() -> None:
    """Le panneau relit les valeurs écrites (``reset``) pendant ``propose`` : un seul rappel."""
    appels: list[int] = []
    edit: ShapeEditor

    def apply(values: dict[str, Any]) -> None:
        edit.reset(values)

    edit = ShapeEditor(lumiere(), SIZE, apply)
    edit.changed = lambda: appels.append(1)
    assert edit.type_value(DimKey.SIZE_U, 60.0)
    assert appels == [1]
    edit.reset(lumiere())  # hors proposition : annoncé
    assert appels == [1, 1]


def test_taille_tapee_nulle_est_bornee_a_1_mm() -> None:
    edit, written = editeur()
    assert edit.type_value(DimKey.SIZE_U, 0.0)
    assert written[-1]["ShapeLength"] == pytest.approx(1.0)


def test_cote_tapee_tres_grande_refusee_par_le_document() -> None:
    def apply(values: dict[str, Any]) -> None:
        check_values(values, SIZE)

    edit = ShapeEditor(lumiere(), SIZE, apply)
    assert not edit.type_value(DimKey.ANGLE, 1e300)  # hors des bornes du champ Rotation
    for key in DimKey:
        if key is DimKey.ANGLE:
            continue
        assert not edit.type_value(key, 1e300)
        assert edit.values == lumiere() and edit.message


def test_cote_tapee_hors_de_la_piece_refusee_par_le_panneau() -> None:
    def refuse(_values: dict[str, Any]) -> None:
        raise ValueError("hors de la pièce")

    edit = ShapeEditor(lumiere(), SIZE, refuse)
    assert not edit.type_value(DimKey.LEFT, 5000.0)
    assert edit.message == "hors de la pièce" and edit.values == lumiere()
    assert not edit.type_value(DimKey.SIZE_U, 1e9) and edit.values == lumiere()


def test_refus_notifie_le_changement_et_un_succes_efface_le_message() -> None:
    calls: list[int] = []
    state = {"refuse": True}

    def apply(_values: dict[str, Any]) -> None:
        if state["refuse"]:
            raise ValueError("non")

    edit = ShapeEditor(lumiere(), SIZE, apply, explain=lambda error: f"! {error}")
    edit.changed = lambda: calls.append(1)
    assert not edit.type_value(DimKey.LEFT, 10.0) and edit.message == "! non" and calls == [1]
    state["refuse"] = False
    assert edit.type_value(DimKey.LEFT, 10.0) and edit.message == "" and len(calls) == 2


def test_glissement_refuse_garde_la_derniere_forme_valide() -> None:
    accepted: list[dict[str, Any]] = []

    def apply(values: dict[str, Any]) -> None:
        if values["UOffset"] > 300.0:
            raise ValueError("hors de la pièce")
        accepted.append(values)

    edit = ShapeEditor(lumiere(), SIZE, apply)
    vue = Dessus()
    edit.press(vue, (220.0, 250.0))
    edit.move(vue, (290.0, 250.0))
    edit.move(vue, (350.0, 250.0))  # refusé
    assert edit.dragging and edit.message == "hors de la pièce"
    assert edit.values["UOffset"] == 290.0
    edit.move(vue, (280.0, 250.0))  # de nouveau valide : le message disparaît
    assert edit.message == "" and edit.values["UOffset"] == 280.0


def test_gestes_sans_glissement() -> None:
    edit, written = editeur()
    assert not edit.move(Dessus(), (10.0, 10.0))
    assert not edit.release() and not edit.escape() and written == []


def test_clic_dans_le_vide_revient_a_la_vue() -> None:
    edit, _written = editeur()
    assert not edit.press(Dessus(), (500.0, 380.0)) and not edit.dragging


def test_echap_apres_un_glissement_de_taille() -> None:
    edit, written = editeur()
    vue = Dessus()
    edit.press(vue, (270.0, 250.0))
    edit.move(vue, (400.0, 250.0))
    assert written[-1]["ShapeLength"] > 100.0
    assert edit.escape()
    assert written[-1]["ShapeLength"] == 100.0 and written[-1]["UOffset"] == 220.0
    assert not edit.move(vue, (420.0, 250.0))  # le geste est fini


def test_curseur_hors_de_la_face_consomme_sans_ecrire() -> None:
    edit, written = editeur()
    edit.press(Dessus(), (220.0, 250.0))
    assert edit.move(VueAveugle(), (0.0, 0.0)) and written == []


def test_saisie_a_l_aveugle_du_centre() -> None:
    """Sans point sous le curseur à la saisie, l'écart est nul (pas d'exception)."""
    edit, _written = editeur()
    assert edit.press(Dessus(), (220.0, 250.0)) and edit.dragging


def test_glisser_un_cote_sous_1_mm_est_ignore() -> None:
    edit, written = editeur()
    vue = Dessus()
    edit.press(vue, (270.0, 250.0))
    edit.move(vue, (170.5, 250.0))  # taille 0,5 mm
    edit.move(vue, (100.0, 250.0))  # côté droit passé de l'autre côté du gauche
    assert written == []


def test_glisser_le_cote_gauche_garde_le_bord_droit() -> None:
    edit, written = editeur()
    vue = Dessus()
    edit.press(vue, (170.0, 250.0))
    edit.move(vue, (120.0, 250.0))
    box = shape_box(written[-1], SIZE)
    assert box is not None and box.edge(0, True) == pytest.approx(270.0)
    assert box.size(0) == pytest.approx(150.0)


@pytest.mark.parametrize("reference", ["start", "end", "center"])
def test_redimensionner_garde_le_bord_fixe_pour_chaque_reference(reference: str) -> None:
    edit, written = editeur(lumiere(UReference=reference, UOffset=0.0))
    box = shape_box(edit.values, SIZE)
    assert box is not None
    edit.values["UOffset"] = {"start": 220.0, "end": 380.0, "center": -80.0}[reference]
    vue = Dessus()
    edit.press(vue, (270.0, 250.0))
    edit.move(vue, (320.0, 250.0))
    after = shape_box(written[-1], SIZE)
    assert after is not None and after.edge(0, False) == pytest.approx(170.0)
    assert written[-1]["UReference"] == reference


def test_case_decochee_cotes_de_droite_et_du_bas() -> None:
    edit, written = editeur()
    edit.set_from_center(False)
    assert edit.type_value(DimKey.RIGHT, 30.0)  # bord droit à 570, c'est le point posé
    assert written[-1]["UReference"] == "end" and written[-1]["UOffset"] == 30.0
    assert edit.value(DimKey.RIGHT) == 30.0
    assert edit.type_value(DimKey.BOTTOM, 40.0)  # bord bas à 40
    assert written[-1]["VReference"] == "start" and written[-1]["VOffset"] == 40.0
    assert written[-1]["ShapeAnchor"] == "u+v-"
    assert edit.value(DimKey.BOTTOM) == 40.0


@pytest.mark.parametrize("from_center", [True, False])
@pytest.mark.parametrize("key", list(DimKey))
def test_cote_tapee_puis_relue_donne_la_meme_valeur(key: DimKey, from_center: bool) -> None:
    edit, _written = editeur()
    edit.set_from_center(from_center)
    assert edit.type_value(key, 77.0)
    assert edit.value(key) == pytest.approx(77.0)


def test_case_basculee_notifie_une_seule_fois() -> None:
    edit, _written = editeur()
    calls: list[int] = []
    edit.changed = lambda: calls.append(1)
    edit.set_from_center(True)
    assert calls == []
    edit.set_from_center(False)
    edit.set_from_center(False)
    assert calls == [1]
    layout = edit.layout()
    assert layout is not None and dict(layout.dims)[DimKey.LEFT].text


def test_reset_remplace_les_valeurs() -> None:
    edit, _written = editeur()
    calls: list[int] = []
    edit.changed = lambda: calls.append(1)
    edit.reset(lumiere(UOffset=300.0))
    assert edit.value(DimKey.LEFT) == 300.0 and calls == [1]


def test_forme_tournee_garde_ses_cotes_de_taille_dans_la_vue() -> None:
    """Retour de jv du 2026-12-18 : une forme tournée garde ses cotes de longueur et de largeur
    (la valeur de ShapeLength et ShapeWidth), qui se tapent ; pas de poignée de côté."""
    edit, written = editeur(lumiere(ShapeRotation=30.0, VOffset=100.0))
    layout = edit.layout(Dessus())
    assert layout is not None and layout.sides == ()
    dims = dict(layout.dims)
    assert (dims[DimKey.SIZE_U].text, dims[DimKey.SIZE_V].text) == ("100", "50")
    assert edit.type_value(DimKey.SIZE_V, 30.0) and written[-1]["ShapeWidth"] == 30.0
    assert written[-1]["ShapeLength"] == 100.0 and written[-1]["ShapeRotation"] == 30.0
    assert edit.type_value(DimKey.LEFT, 100.0) and written  # la position reste réglable


def test_forme_tournee_centre_toujours_deplacable() -> None:
    edit, written = editeur(lumiere(ShapeRotation=45.0))
    vue = Dessus()
    assert edit.press(vue, (220.0, 250.0))
    edit.move(vue, (240.0, 250.0))
    assert written[-1]["UOffset"] == 240.0


@pytest.mark.parametrize("shape", ["polygon", "arc"])
def test_formes_sans_taille_proportionnelle(shape: str) -> None:
    edit, _written = editeur(lumiere(ShapeKind=shape))
    layout = edit.layout()
    assert layout is not None and layout.sides == ()
    assert not edit.type_value(DimKey.SIZE_U, 50.0)


def test_trou_taille_et_position() -> None:
    written: list[dict[str, Any]] = []
    values = {**default_values(Mode.DRILL), "UReference": "start", "UOffset": 100.0}
    edit = ShapeEditor(values, SIZE, written.append)
    box = edit.box()
    assert box is not None and box.size(0) == pytest.approx(box.size(1))
    assert edit.type_value(DimKey.SIZE_U, 20.0)
    assert written[-1]["Diameter"] == pytest.approx(20.0)
    assert written[-1]["UOffset"] == 100.0
    assert edit.type_value(DimKey.TOP, 50.0)
    assert written[-1]["VReference"] == "end" and written[-1]["VOffset"] == 50.0


@pytest.mark.parametrize("family", ["counterbore", "countersink"])
def test_trou_lame_ou_fraise_sans_poignees_de_cote(family: str) -> None:
    values = {**default_values(Mode.DRILL), "Family": family}
    edit = ShapeEditor(values, SIZE, lambda _v: None)
    layout = edit.layout()
    assert layout is not None and layout.sides == ()
    assert not edit.type_value(DimKey.SIZE_U, 20.0)


def test_face_differente_les_etendues_suivent_la_face() -> None:
    """Sur un chant, l'étendue de la face n'est pas celle du parement."""
    values = lumiere(Face="X+")
    box_top = shape_box(values, SIZE)
    box_face = shape_box(lumiere(), SIZE)
    assert box_top is not None and box_face is not None
    assert sorted(box_top.extents) != [] and box_top.extents != (0.0, 0.0)
