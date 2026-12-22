# SPDX-License-Identifier: LGPL-2.1-or-later
"""Coulisses, pieds et taquets LR32 dans le document : réglages, volumes exacts, suivi des pièces
(audit des tests, lot 4). Les montages sont dans le repère du document (boîtes alignées) pour lire
les étendues de la forme rapportée ; le repère tourné est traité à part."""

from __future__ import annotations

import importlib
import math
from collections.abc import Callable
from typing import Any, NamedTuple

import pytest

from tests.etat_objets import objet_casse, objet_invalide, raison_casse
from tests.integration.cadre import stale_or_invalid
from tests.integration.types_assemblages import wood

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")

SIDE = 500 * 300 * 19
DRAWER_SIDE = 450 * 150 * 16
HOLE = math.pi * 2.5**2 * 12  # Ø 5 x 12
PILOT = math.pi * 1.5**2 * 8  # Ø 3 x 8
SLIDE_BODY = 450 * 45 * 12.7


def volume(blank: Any) -> float:
    return float(api.machined_part_of(blank).Shape.Volume)


def box_of(joint: Any, axis: str) -> tuple[float, float]:
    """Étendue (min, max) de la forme rapportée de ``joint`` selon ``axis`` (X, Y ou Z)."""
    bound = joint.Shape.BoundBox
    return getattr(bound, f"{axis}Min"), getattr(bound, f"{axis}Max")


# --- Coulisse ------------------------------------------------------------------------------------


def sides(document: Any, guest: Any = None) -> tuple[Any, Any]:
    """Côté de caisson 500 x 300 x 19 et côté de tiroir 450 x 150 x 16 au-dessus, à 12,7 mm."""
    host = wood(document, "C", (500, 300, 19), (0, 0, 0))
    where = guest or App.Placement(App.Vector(0, 50, 19 + 12.7), App.Rotation())
    drawer = wood(document, "T", (450, 150, 16), where)
    document.recompute()
    return host, drawer


def test_coulisse_aux_valeurs_automatiques(document: Any) -> None:
    host, guest = sides(document)
    joint = api.make_drawer_slide(host, guest)
    assert joint.Shape.Volume == pytest.approx(SLIDE_BODY)
    assert box_of(joint, "X") == pytest.approx((0, 450))
    assert box_of(joint, "Y") == pytest.approx((102.5, 147.5))  # 45 mm à mi-hauteur de 50..200
    assert box_of(joint, "Z") == pytest.approx((19, 31.7))  # collée au côté du caisson
    assert volume(host) == pytest.approx(SIDE - 3 * HOLE)
    assert volume(guest) == pytest.approx(DRAWER_SIDE - 3 * PILOT)


class Change(NamedTuple):
    """Réglage de la coulisse et ce qui en résulte : étendues X et Y de la forme rapportée, volume
    du corps, nombre de trous dans le côté du caisson et d'avant-trous dans celui du tiroir."""

    prop: str
    value: float
    x: tuple[float, float]
    y: tuple[float, float]
    body: float
    holes: int


MIDDLE = (102.5, 147.5)
CHANGES = [
    Change("HeightOffset", 10, (0, 450), (112.5, 157.5), SLIDE_BODY, 3),
    Change("FrontSetback", 50, (50, 450), MIDDLE, 400 * 45 * 12.7, 3),
    Change("HoleCount", 2, (0, 450), MIDDLE, SLIDE_BODY, 2),
    Change("HoleCount", 4, (0, 450), MIDDLE, SLIDE_BODY, 4),
]


@pytest.mark.parametrize("change", CHANGES, ids=[f"{c.prop}={c.value}" for c in CHANGES])
def test_coulisse_recalculee_apres_un_reglage(document: Any, change: Change) -> None:
    host, guest = sides(document)
    joint = api.make_drawer_slide(host, guest)
    setattr(joint, change.prop, change.value)
    document.recompute()
    assert joint.isValid() and stale_or_invalid(document) == []
    assert box_of(joint, "X") == pytest.approx(change.x)
    assert box_of(joint, "Y") == pytest.approx(change.y)
    assert joint.Shape.Volume == pytest.approx(change.body)
    assert volume(host) == pytest.approx(SIDE - change.holes * HOLE)
    assert volume(guest) == pytest.approx(DRAWER_SIDE - change.holes * PILOT)


def test_coulisse_inversee_avec_retrait(document: Any) -> None:
    host, guest = sides(document)
    joint = api.make_drawer_slide(host, guest, front_setback=50)
    joint.Reversed = True
    document.recompute()
    assert box_of(joint, "X") == pytest.approx((0, 400))  # l'avant est au bout opposé
    assert joint.Shape.Volume == pytest.approx(400 * 45 * 12.7)
    assert volume(host) == pytest.approx(SIDE - 3 * HOLE)


def test_diametre_et_profondeur_des_trous_modifies(document: Any) -> None:
    host, guest = sides(document)
    joint = api.make_drawer_slide(host, guest)
    joint.HoleDiameter = 6
    joint.HoleDepth = 10
    document.recompute()
    assert volume(host) == pytest.approx(SIDE - 3 * math.pi * 3**2 * 10)
    assert volume(guest) == pytest.approx(DRAWER_SIDE - 3 * PILOT)  # l'avant-trou ne change pas


def test_coulisse_avec_le_cote_du_tiroir_en_dessous(document: Any) -> None:
    where = App.Placement(App.Vector(0, 50, -12.7 - 16), App.Rotation())
    host, guest = sides(document, where)
    joint = api.make_drawer_slide(host, guest)
    assert joint.Shape.Volume == pytest.approx(SLIDE_BODY)
    assert box_of(joint, "Z") == pytest.approx((-12.7, 0))
    assert volume(host) == pytest.approx(SIDE - 3 * HOLE)
    assert volume(guest) == pytest.approx(DRAWER_SIDE - 3 * PILOT)
    assert stale_or_invalid(document) == []


def test_coulisse_entre_deux_cotes_face_a_face_selon_y(document: Any) -> None:
    """Côté du tiroir contre le chant (y = 300) du côté du caisson, la normale est Y ; la coulisse
    n'a que 15 mm de haut (recouvrement de 17 mm en z)."""
    where = App.Placement(App.Vector(0, 300 + 12.7 + 16, 2), App.Rotation(App.Vector(1, 0, 0), 90))
    host, guest = sides(document, where)
    joint = api.make_drawer_slide(host, guest, slide_height=15)
    assert joint.isValid()
    assert box_of(joint, "Y") == pytest.approx((300, 312.7))
    assert box_of(joint, "Z") == pytest.approx((3, 18))
    assert joint.Shape.Volume == pytest.approx(450 * 15 * 12.7)
    assert volume(host) == pytest.approx(SIDE - 3 * HOLE)
    assert volume(guest) == pytest.approx(DRAWER_SIDE - 3 * PILOT)


def test_coulisse_refusee_quand_le_recouvrement_est_trop_court(document: Any) -> None:
    host, guest = sides(document)
    joint = api.make_drawer_slide(host, guest)
    guest.Length = 240
    document.recompute()
    assert objet_invalide(joint) or objet_casse(joint)
    assert "se recouvrent sur 240 mm" in raison_casse(joint)
    guest.Length = 450
    document.recompute()
    assert not objet_casse(joint) and joint.Shape.Volume == pytest.approx(SLIDE_BODY)


def test_coulisse_refusee_quand_l_avant_trou_est_trop_profond(document: Any) -> None:
    host, guest = sides(document)
    joint = api.make_drawer_slide(host, guest)
    joint.HoleDepth = 17
    document.recompute()
    assert objet_invalide(joint) or objet_casse(joint)
    assert "trop profond pour un côté de 19" in raison_casse(joint)
    joint.HoleDepth = 16  # il reste 3 mm de matière
    document.recompute()
    assert not objet_casse(joint)
    assert volume(host) == pytest.approx(SIDE - 3 * math.pi * 2.5**2 * 16)


# --- Pieds ---------------------------------------------------------------------------------------

PANEL = 600 * 500 * 19
BASE = math.pi * 25**2 * 15  # embase Ø 50 x 15
STEM = math.pi * 5**2 * 12  # tige Ø 10 x 12


def panel_of(document: Any, where: Any = None) -> Any:
    part = wood(document, "F", (600, 500, 19), where or (0, 0, 0))
    document.recompute()
    return part


def test_volume_exact_des_embases_et_des_tiges(document: Any) -> None:
    panel = panel_of(document)
    joint = api.make_foot(panel, foot_material="wood")
    assert joint.Shape.Volume == pytest.approx(4 * (BASE + STEM), rel=1e-6)
    assert box_of(joint, "Z") == pytest.approx((-15, 12))  # embase sous le panneau, tige dedans
    assert box_of(joint, "X") == pytest.approx((25, 575))  # pieds à 50 mm du bord, embase Ø 50
    assert box_of(joint, "Y") == pytest.approx((25, 475))
    plastic = api.make_foot(panel_of(document, (0, 900, 0)))
    assert plastic.Shape.Volume == pytest.approx(4 * BASE, rel=1e-6)  # embases seules


def test_reglages_des_pieds_recalcules(document: Any) -> None:
    panel = panel_of(document)
    joint = api.make_foot(panel, foot_material="wood")
    joint.BaseDiameter = 40
    joint.Height = 12
    joint.EdgeDistance = 100
    document.recompute()
    assert joint.Shape.Volume == pytest.approx(4 * (math.pi * 20**2 * 12 + STEM), rel=1e-6)
    assert box_of(joint, "X") == pytest.approx((80, 520))
    assert box_of(joint, "Y") == pytest.approx((80, 420))
    joint.Columns = 1
    joint.Rows = 1
    document.recompute()
    assert joint.Shape.Volume == pytest.approx(math.pi * 20**2 * 12 + STEM, rel=1e-6)
    assert box_of(joint, "X") == pytest.approx((280, 320))  # un pied au milieu
    assert volume(panel) == pytest.approx(PANEL - STEM)


def test_les_pieds_suivent_le_panneau_deplace_et_redimensionne(document: Any) -> None:
    panel = panel_of(document)
    joint = api.make_foot(panel, foot_material="wood")
    panel.Placement = App.Placement(App.Vector(1000, 200, 0), App.Rotation())
    document.recompute()
    assert box_of(joint, "X") == pytest.approx((1025, 1575))
    assert box_of(joint, "Y") == pytest.approx((225, 675))
    assert joint.isValid() and volume(panel) == pytest.approx(PANEL - 4 * STEM)
    panel.Length = 1000  # trois pieds en longueur au-delà de 800 mm entre les extrêmes
    document.recompute()
    assert joint.Shape.Volume == pytest.approx(6 * (BASE + STEM), rel=1e-6)
    assert volume(panel) == pytest.approx(1000 * 500 * 19 - 6 * STEM)
    assert stale_or_invalid(document) == []


def test_panneau_retourne_pieds_sous_la_face_du_dessous(document: Any) -> None:
    """Panneau tourné de 180° autour de X : sa face locale +Z est en bas, les pieds y sont."""
    where = App.Placement(App.Vector(0, 500, 19), App.Rotation(App.Vector(1, 0, 0), 180))
    panel = panel_of(document, where)
    joint = api.make_foot(panel, foot_material="wood")
    assert joint.isValid()
    assert joint.Shape.Volume == pytest.approx(4 * (BASE + STEM), rel=1e-6)
    assert box_of(joint, "Z") == pytest.approx((-15, 12))
    assert volume(panel) == pytest.approx(PANEL - 4 * STEM)


def test_panneau_tourne_de_90_degres_autour_de_z(document: Any) -> None:
    where = App.Placement(App.Vector(500, 0, 0), App.Rotation(App.Vector(0, 0, 1), 90))
    panel = panel_of(document, where)
    joint = api.make_foot(panel, foot_material="wood")
    assert joint.isValid()
    assert box_of(joint, "X") == pytest.approx((25, 475))  # 600 x 500 tourné : 500 en x
    assert box_of(joint, "Y") == pytest.approx((25, 575))
    assert joint.Shape.Volume == pytest.approx(4 * (BASE + STEM), rel=1e-6)


@pytest.mark.parametrize(("degrees", "refused"), [(2.0, False), (3.0, True)])
def test_inclinaison_tolerée_ou_refusee_dans_le_document(
    document: Any, degrees: float, refused: bool
) -> None:
    where = App.Placement(App.Vector(), App.Rotation(App.Vector(1, 0, 0), degrees))
    joint = api.make_foot(panel_of(document, where))
    assert (objet_invalide(joint) or objet_casse(joint)) is refused
    if refused:
        assert "couché" in raison_casse(joint)


# --- Taquets LR32 --------------------------------------------------------------------------------

PIN_HOLE = math.pi * 2.5**2 * 12
PIN = math.pi * 2.5**2 * (12 + 7)  # taquet rond : tige dans le trou et saillie
UPRIGHT = App.Rotation(App.Vector(0, 1, 0), 90)


def upright_side(document: Any, frame: Any) -> Any:
    """Côté debout de 720 x 500 x 19 dans ``frame`` (comme ``test_pieds_coulisses``)."""
    side = wood(document, "S", (720, 500, 19), App.Placement(App.Vector(), UPRIGHT), frame)
    document.recompute()
    return side


def shelf_at(document: Any, height: float, frame: Any) -> Any:
    where = App.Placement(App.Vector(19, 0, -720 + height), App.Rotation())
    board = wood(document, "T", (600, 500, 19), where, frame)
    document.recompute()
    return board


TURNED = App.Placement(App.Vector(120, -75, 40), App.Rotation(App.Vector(0, 0, 1), 37))


@pytest.mark.parametrize("frame", [None, TURNED], ids=["repere-du-document", "repere-tourne"])
def test_taquets_dans_un_repere_quelconque(document: Any, frame: Any) -> None:
    """Un côté debout et sa tablette, posés dans un repère tourné de 37° autour de la verticale :
    mêmes trous et mêmes taquets que dans le repère du document."""
    side = upright_side(document, frame)
    board = shelf_at(document, 360, frame)
    joint = api.make_shelf_pins(side)
    assert board in joint.Neighbors and joint.isValid()
    assert joint.Shape.Volume == pytest.approx(2 * PIN, rel=1e-6)  # deux taquets sous la tablette
    assert volume(side) == pytest.approx(720 * 500 * 19 - 38 * PIN_HOLE, rel=1e-6)
    assert stale_or_invalid(document) == []


def test_voisine_supprimee_retire_ses_taquets_et_agrandit_la_zone(document: Any) -> None:
    side = upright_side(document, None)
    board = shelf_at(document, 360, None)
    bottom = shelf_at(document, 0, None)
    joint = api.make_shelf_pins(side)
    assert {neighbor.Name for neighbor in joint.Neighbors} == {bottom.Name, board.Name}
    removed = board.Name
    document.removeObject(removed)
    document.recompute()
    assert document.getObject(removed) is None
    assert [neighbor.Name for neighbor in joint.Neighbors] == [bottom.Name]
    assert joint.isValid() and stale_or_invalid(document) == []
    assert not joint.Shape.Solids  # plus de tablette : plus de taquet
    assert volume(side) == pytest.approx(720 * 500 * 19 - 38 * PIN_HOLE, rel=1e-6)


def test_voisine_deplacee_loin_ne_porte_plus_de_taquet(document: Any) -> None:
    side = upright_side(document, None)
    board = shelf_at(document, 360, None)
    joint = api.make_shelf_pins(side)
    assert joint.Shape.Volume == pytest.approx(2 * PIN, rel=1e-6)
    board.Placement = App.Placement(App.Vector(2000, 0, -360), App.Rotation())
    document.recompute()
    assert joint.isValid() and not joint.Shape.Solids  # hors du côté : aucun taquet
    board.Placement = App.Placement(App.Vector(19, 0, -360), App.Rotation())  # remise en place
    document.recompute()
    assert joint.Shape.Volume == pytest.approx(2 * PIN, rel=1e-6)


def test_voisines_gardees_apres_la_reouverture(
    document: Any, rouvrir: Callable[[Any], Any]
) -> None:
    side = upright_side(document, TURNED)
    shelf = shelf_at(document, 360, TURNED)
    joint = api.make_shelf_pins(side)
    name = joint.Name
    names = sorted(neighbor.Name for neighbor in joint.Neighbors)
    assert names == [shelf.Name]
    assert joint.Shape.Volume == pytest.approx(2 * PIN, rel=1e-6)
    reopened = rouvrir(document)
    reopened.recompute()
    restored = reopened.getObject(name)
    assert sorted(neighbor.Name for neighbor in restored.Neighbors) == names
    assert restored.Shape.Volume == pytest.approx(2 * PIN, rel=1e-6)
    assert stale_or_invalid(reopened) == []
    App.closeDocument(reopened.Name)
