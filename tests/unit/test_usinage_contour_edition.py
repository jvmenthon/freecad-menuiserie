# SPDX-License-Identifier: LGPL-2.1-or-later
"""Édition du contour dans la vue 3D, sans Coin3D ni Qt (lot U-g, spécification § 5 ter, maquette
C) : rayon de la souris coupé par le plan de la face, aimantation, arête la plus proche, insertion
et suppression d'un point, déplacement qui garde les ancrages, cotes affichées, et gestes du
contrôleur (saisir, glisser, Échap, double-clic, Suppr, clic sur une cote, refus d'un contour qui
se recoupe) avec une vue simulée."""

from __future__ import annotations

import pytest

from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.machining import (
    Anchor,
    Anchored,
    ContourCut,
    ContourEditor,
    ContourPoint,
    MachiningError,
    PartSize,
    ray_plane_hit,
    with_offset,
    with_radius,
    with_reference,
)
from freecad.menuiserie.core.machining._contour_edit import (
    dimension_text,
    edge_dimensions,
    inserted_point,
    moved_point,
    nearest_edge,
    nearest_point,
    point_dimensions,
    removed_point,
    snapped,
)

SIZE = PartSize(600.0, 400.0, 18.0)
EXTENTS = (600.0, 400.0)
SCALE = 2.0  # pixels par mm de la vue simulée
ORIGIN = (100.0, 50.0)


def at(u: float, v: float) -> ContourPoint:
    return ContourPoint(Anchored(Anchor.START, u), Anchored(Anchor.START, v))


def pentagon() -> ContourCut:
    return ContourCut((at(0, 0), at(600, 0), at(600, 300), at(500, 400), at(0, 400)))


class TopView:
    """Vue de dessus simulée : ``SCALE`` pixels par mm, origine en ``ORIGIN``."""

    def to_screen(self, at: tuple[float, float]) -> tuple[float, float]:
        return ORIGIN[0] + at[0] * SCALE, ORIGIN[1] + at[1] * SCALE

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return (pixel[0] - ORIGIN[0]) / SCALE, (pixel[1] - ORIGIN[1]) / SCALE

    def mm(self, pixels: float) -> float:
        return pixels / SCALE


class EdgeOnView(TopView):
    """Vue de chant : le plan de la face n'est pas visible."""

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return None


# --- géométrie pure ---------------------------------------------------------------------------


def test_rayon_de_la_souris_coupe_le_plan_de_la_face() -> None:
    hit = ray_plane_hit(Vec3(10.0, 20.0, 118.0), Vec3(0.0, 0.0, -1.0), 18.0)
    assert hit == (10.0, 20.0)
    slanted = ray_plane_hit(Vec3(0.0, 0.0, 118.0), Vec3(1.0, 2.0, -1.0), 18.0)
    assert slanted == (100.0, 200.0)


def test_rayon_parallele_au_plan_sans_point() -> None:
    assert ray_plane_hit(Vec3(0.0, 0.0, 50.0), Vec3(1.0, 0.0, 0.0), 18.0) is None


def test_aimantation_au_millimetre() -> None:
    assert snapped((100.4, 150.6), EXTENTS, 2.0) == (100.0, 151.0)


def test_aimantation_aux_bords_et_au_milieu() -> None:
    assert snapped((1.5, 398.0), EXTENTS, 3.0) == (0.0, 400.0)
    assert snapped((298.0, 202.0), EXTENTS, 3.0) == (300.0, 200.0)


def test_aimantation_sur_les_autres_points() -> None:
    assert snapped((141.0, 77.0), EXTENTS, 3.0, [(143.0, 10.0)]) == (143.0, 77.0)


def test_point_garde_dans_la_face() -> None:
    assert snapped((-40.0, 900.0), EXTENTS, 2.0) == (0.0, 400.0)


def test_arete_la_plus_proche_et_son_pied() -> None:
    points = [(0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0)]
    edge, distance, foot = nearest_edge(points, (60.0, 8.0))
    assert (edge, distance, foot) == (0, 8.0, (60.0, 0.0))
    assert nearest_edge(points, (4.0, 50.0))[0] == 3  # le dernier côté rejoint le premier


def test_point_le_plus_proche() -> None:
    index, distance = nearest_point([(0.0, 0.0), (10.0, 10.0)], (9.0, 8.0))
    assert index == 1 and distance == pytest.approx(2.236, abs=1e-3)


def test_insertion_d_un_point_sur_un_cote() -> None:
    cut = inserted_point(pentagon(), SIZE, 1, (600.0, 150.0))
    assert len(cut.points) == 6
    assert cut.points[2].u == Anchored(Anchor.START, 600.0)
    assert cut.points[2].v == Anchored(Anchor.START, 150.0)
    assert cut.points[3] == pentagon().points[2]


def test_le_point_insere_reprend_les_references_du_precedent() -> None:
    cut = ContourCut(
        (
            ContourPoint(Anchored(Anchor.END, 0.0), Anchored(Anchor.CENTER, -100.0)),
            at(0, 0),
            at(0, 400),
        )
    )
    inserted = inserted_point(cut, SIZE, 0, (590.0, 100.0))
    assert inserted.points[1].u == Anchored(Anchor.END, 10.0)
    assert inserted.points[1].v == Anchored(Anchor.CENTER, -100.0)


def test_pas_plus_de_soixante_quatre_points() -> None:
    cut = ContourCut(tuple(at(i * 5.0, (i % 2) * 10.0) for i in range(64)))
    with pytest.raises(MachiningError, match="3 à 64"):
        inserted_point(cut, SIZE, 0, (1.0, 1.0))


def test_suppression_d_un_point_jamais_sous_trois() -> None:
    assert len(removed_point(pentagon(), 3).points) == 4
    triangle = ContourCut((at(0, 0), at(600, 0), at(0, 400)))
    with pytest.raises(MachiningError, match="3 à 64"):
        removed_point(triangle, 0)


def test_deplacement_garde_les_ancrages_et_le_rayon() -> None:
    point = ContourPoint(Anchored(Anchor.END, 0.0), Anchored(Anchor.CENTER, 0.0), 20.0)
    cut = ContourCut((at(0, 0), point, at(0, 400)))
    moved = moved_point(cut, SIZE, 1, (570.0, 250.0))
    assert moved.points[1] == ContourPoint(
        Anchored(Anchor.END, 30.0), Anchored(Anchor.CENTER, 50.0), 20.0
    )


def test_changer_de_reference_garde_la_position() -> None:
    cut = with_reference(pentagon(), SIZE, 3, 0, Anchor.END)
    assert cut.points[3].u == Anchored(Anchor.END, 100.0)  # 500 depuis le début = 100 de la fin
    assert cut.points[3].resolve(EXTENTS) == (500.0, 400.0)
    centred = with_reference(pentagon(), SIZE, 3, 1, Anchor.CENTER)
    assert centred.points[3].v == Anchored(Anchor.CENTER, 200.0)


def test_decalage_et_rayon_d_un_point() -> None:
    assert with_offset(pentagon(), 3, 0, 450.0).points[3].u.offset == 450.0
    assert with_offset(pentagon(), 3, 1, 380.0).points[3].v.offset == 380.0
    assert with_radius(pentagon(), 2, 12.0).points[2].radius == 12.0


def test_cotes_de_chaque_cote() -> None:
    texts = [dimension.text for dimension in edge_dimensions([(0, 0), (600, 0), (600, 300)])]
    assert texts == ["600", "300", "670.8"]


def test_cotes_du_point_actif_depuis_leur_reference() -> None:
    point = ContourPoint(Anchored(Anchor.END, 400.0), Anchored(Anchor.START, 120.0))
    cut = ContourCut((at(0, 0), at(600, 0), point))
    along, across = point_dimensions(cut, SIZE, 2)
    assert (along.text, along.start, along.end) == ("400", (600.0, 120.0), (200.0, 120.0))
    assert (across.text, across.start, across.end) == ("120", (200.0, 0.0), (200.0, 120.0))
    assert along.middle == (400.0, 120.0)


def test_texte_d_une_cote() -> None:
    assert [dimension_text(v) for v in (50.0, 12.54, 0.04, -0.01)] == ["50", "12.5", "0", "0"]


# --- contrôleur -------------------------------------------------------------------------------


class Document:
    """Ce que le contrôleur écrit : la liste des contours acceptés, ou un refus."""

    def __init__(self) -> None:
        self.written: list[ContourCut] = []
        self.refuse: Exception | None = None

    def apply(self, cut: ContourCut) -> None:
        if self.refuse is not None:
            raise self.refuse
        self.written.append(cut)


def editor(cut: ContourCut | None = None) -> tuple[ContourEditor, Document, list[str]]:
    document, events = Document(), []
    result = ContourEditor(cut or pentagon(), SIZE, document.apply)
    result.changed = lambda: events.append("changed")
    return result, document, events


def pixel(u: float, v: float) -> tuple[float, float]:
    return TopView().to_screen((u, v))


def test_presse_sur_un_point_le_saisit_et_l_active() -> None:
    edit, _document, events = editor()
    assert edit.press(TopView(), pixel(500, 400))
    assert (edit.active, edit.dragging) == (3, True)
    assert events == ["changed"]


def test_presse_ailleurs_est_rendue_a_la_vue() -> None:
    edit, _document, _events = editor()
    assert not edit.press(TopView(), pixel(300, 200))
    assert not edit.dragging


def test_glisser_un_point_le_deplace_dans_la_face() -> None:
    edit, document, _events = editor()
    edit.press(TopView(), pixel(500, 400))
    assert edit.move(TopView(), pixel(450.4, 380.6))
    assert edit.points()[3] == (450.0, 381.0)  # aimanté au millimètre
    assert document.written[-1].points[3].u == Anchored(Anchor.START, 450.0)
    assert edit.release()
    assert not edit.dragging


def test_le_point_garde_son_ecart_avec_le_curseur() -> None:
    edit, _document, _events = editor()
    edit.press(TopView(), pixel(502, 398))  # 2 mm à côté du point
    edit.move(TopView(), pixel(402, 298))
    assert edit.points()[3] == (400.0, 300.0)


def test_glisser_sur_un_bord_s_aimante() -> None:
    edit, _document, _events = editor()
    edit.press(TopView(), pixel(600, 300))
    edit.move(TopView(), pixel(598.8, 200.8))  # près du bord de fin de u et du milieu de v
    assert edit.points()[2] == (600.0, 200.0)


def test_le_point_ne_sort_jamais_de_la_brute() -> None:
    edit, _document, _events = editor()
    edit.press(TopView(), pixel(500, 400))
    edit.move(TopView(), pixel(900, 700))
    assert edit.points()[3] == (600.0, 400.0)


def test_echap_annule_le_geste() -> None:
    edit, document, _events = editor()
    edit.press(TopView(), pixel(500, 400))
    edit.move(TopView(), pixel(300, 300))
    assert edit.escape()
    assert edit.points()[3] == (500.0, 400.0)
    assert document.written[-1] == pentagon()
    assert not edit.dragging and not edit.escape()


def test_un_geste_qui_recoupe_le_contour_est_refuse_et_la_derniere_forme_gardee() -> None:
    edit, document, _events = editor(ContourCut((at(0, 0), at(600, 0), at(600, 400), at(0, 400))))
    edit.press(TopView(), pixel(0, 400))
    edit.move(TopView(), pixel(300, 200))  # au milieu : encore valide (triangle)
    valid = edit.cut
    edit.move(TopView(), pixel(600, 0))  # sur le point 2 : confondu, refusé
    assert edit.cut == valid and document.written[-1] == valid
    assert "contour est impossible" in edit.message
    edit.move(TopView(), pixel(200, 300))
    assert edit.message == ""


def test_oublier_le_refus_vide_le_message_et_previent_une_seule_fois() -> None:
    edit, document, events = editor()
    document.refuse = ValueError("document refusé")
    edit.press(TopView(), pixel(500, 400))
    edit.move(TopView(), pixel(450, 380))
    assert edit.message == "document refusé"
    events.clear()
    edit.dismiss_message()
    assert edit.message == "" and edit.cut == pentagon() and events == ["changed"]
    edit.dismiss_message()  # rien à oublier : pas de nouvel évènement
    assert events == ["changed"]


def test_refus_du_document_garde_le_contour_et_le_dit() -> None:
    edit, document, _events = editor()
    document.refuse = ValueError("document refusé")
    edit.press(TopView(), pixel(500, 400))
    edit.move(TopView(), pixel(450, 380))
    assert edit.cut == pentagon() and edit.message == "document refusé"


def test_double_clic_sur_un_cote_ajoute_un_point() -> None:
    edit, document, _events = editor()
    assert edit.double_click(TopView(), pixel(600, 150))
    assert len(edit.cut.points) == 6 and edit.active == 2
    assert edit.points()[2] == (600.0, 150.0)
    assert len(document.written[-1].points) == 6


def test_double_clic_loin_d_un_cote_ou_sur_un_point_ne_fait_rien() -> None:
    edit, document, _events = editor()
    assert not edit.double_click(TopView(), pixel(300, 200))
    assert not edit.double_click(TopView(), pixel(600, 301))  # sur le point 3
    assert not edit.double_click(EdgeOnView(), pixel(600, 150))
    assert document.written == []


def test_suppr_retire_le_point_actif() -> None:
    edit, _document, _events = editor()
    edit.press(TopView(), pixel(500, 400))
    edit.release()
    assert edit.delete_active()
    assert len(edit.cut.points) == 4 and edit.active == 3


def test_suppr_refuse_sous_trois_points() -> None:
    edit, document, _events = editor(ContourCut((at(0, 0), at(600, 0), at(0, 400))))
    assert not edit.delete_active()
    assert "3 à 64" in edit.message and document.written == []


def test_clic_sur_la_cote_du_point_actif_donne_le_focus_au_champ() -> None:
    edit, _document, _events = editor()
    edit.select(3)
    focused: list[int] = []
    edit.focus = focused.append
    along, across = edit.layout().point_dims
    assert edit.press(TopView(), TopView().to_screen(along.middle))
    assert edit.press(TopView(), TopView().to_screen(across.middle))
    assert focused == [0, 1]


def test_clic_sur_la_cote_d_un_cote_active_son_point_d_arrivee() -> None:
    edit, _document, _events = editor()
    focused: list[int] = []
    edit.focus = focused.append
    side = edit.layout().edges[0]  # du point 0 au point 1 : 600
    assert side.text == "600"
    assert edit.press(TopView(), TopView().to_screen(side.middle))
    assert edit.active == 1 and focused == [0]
    assert not edit.dragging


def test_proposer_un_contour_ecrit_et_previent() -> None:
    edit, document, events = editor()
    assert edit.propose(with_offset(pentagon(), 3, 0, 450.0))
    assert document.written and events == ["changed"]
    assert not edit.propose(ContourCut((at(0, 0), at(700, 0), at(600, 400))))
    assert "hors de la pièce" in edit.message


def test_dessin_du_contour_arrondi() -> None:
    from freecad.menuiserie.core.machining._contour_editor import ARC_STEPS

    rounded = ContourCut(
        (
            ContourPoint(Anchored(Anchor.START, 0), Anchored(Anchor.START, 0), 40.0),
            at(600, 0),
            at(600, 400),
            at(0, 400),
        )
    )
    edit, _document, _events = editor(rounded)
    layout = edit.layout()
    assert len(layout.outline) == 4 + ARC_STEPS
    assert len(layout.points) == 4 and len(layout.edges) == 4 and len(layout.point_dims) == 2
