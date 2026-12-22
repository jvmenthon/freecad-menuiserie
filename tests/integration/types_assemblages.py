# SPDX-License-Identifier: LGPL-2.1-or-later
"""Montages de référence des assemblages : un par type du registre (``MONTAGES``).

Chaque montage pose deux pièces de chêne (hôte, invitée), ou une seule pour les pieds et le
perçage LR32 (l'hôte est alors l'invitée), les assemble par la fabrique de l'API et connaît les
volumes attendus des pièces usinées. ``SCENARIOS`` garde les neuf montages à deux pièces de J3c,
J4 et du lot GL (rainure-languette, feuillure, tourillons, faux tenons, biscuits, mi-bois, queue
d'aronde, onglet, collage) ; ``MONTAGES`` couvre les treize types de ``JointKind`` et un test
échoue si un type manque. Module d'aide des tests d'intégration (importé seulement avec FreeCAD).
"""

from __future__ import annotations

import importlib
import math
from dataclasses import dataclass, replace
from typing import Any

import pytest

from freecad.menuiserie.core.joints import JointKind
from freecad.menuiserie.core.joints.slots import half_stadium, rounded_rectangle
from tests.integration.cadre import placement

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")

Size = tuple[float, float, float]
Where = tuple[float, float, float]  # x, y, rotation autour de Z (degrés)
Pose = Where | Any  # ou un ``App.Placement`` (pièce debout)


def polygon_area(points: tuple[tuple[float, float], ...]) -> float:
    """Aire d'un polygone plan (formule du lacet)."""
    pairs = zip(points, (*points[1:], points[0]), strict=True)
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in pairs)) / 2


# Repère quelconque où sont posés les montages (rotation et translation non triviales) : seule
# la position relative des pièces compte.
FRAME = App.Placement(App.Vector(120, -75, 40), App.Rotation(App.Vector(1, 2, 3), 37))

# Entaille de chaque traverse de la croix à mi-bois (critère B3 de J4) : 60 x 60 x 11.
HALF_LAP_CUT = 60 * 60 * 11

# Deux tourillons Ø 10 x 40, percés de 20 + 1 dans chaque pièce (critère T1, cadre M1 / T1).
DOWEL_VOLUME = math.pi * 5**2 * 40
DOWEL_HOLE_VOLUME = math.pi * 5**2 * 21

# Trois queues d'aronde de 42 mm côté pointe sur 18 x 18, flancs à 10° (angle automatique,
# critère D5 de J4) : 3 x (42 - 18 tan 10°) x 18 x 18.
DOVETAIL_TAN = math.tan(math.radians(10))
DOVETAIL_VOLUME = 3 * (42 - 18 * DOVETAIL_TAN) * 18 * 18


@dataclass(frozen=True)
class Scenario:
    """Deux pièces (hôte, invitée), la fabrique ``api`` et les volumes usinés attendus.

    ``guest`` vaut ``None`` pour un assemblage à une seule pièce (pieds, perçage LR32) : l'invitée
    est alors l'hôte. ``frame`` est le repère où le montage est posé (``FRAME``, tourné, par
    défaut ; les pieds et le perçage LR32 exigent une pièce aux axes du monde). ``params`` sont
    les paramètres passés à la fabrique.
    """

    name: str
    factory: str
    host: tuple[Size, Pose]
    guest: tuple[Size, Pose] | None
    host_volume: float
    guest_volume: float
    kind: JointKind
    frame: Any = None
    params: tuple[tuple[str, object], ...] = ()

    @property
    def single(self) -> bool:
        """Vrai pour un assemblage posé sur une seule pièce."""
        return self.guest is None

    @property
    def objects_created(self) -> int:
        """Objets que l'assemblage ajoute au document : l'assemblage et les pièces usinées."""
        return 2 if self.single else 3


TONGUE_GROOVE = Scenario(
    "rainure-languette",
    "make_tongue_groove",
    ((1000, 100, 22), (0, 0, 0)),
    ((1000, 100, 22), (0, 100, 0)),
    1000 * 100 * 22 - 1000 * 11 * 7,
    1000 * 100 * 22 + 1000 * 10 * 7,
    kind=JointKind.TONGUE_GROOVE,
)
RABBET = Scenario(
    "feuillure",
    "make_rabbet",
    ((600, 300, 18), (0, 0, 0)),
    ((600, 400, 6), (0, 290, 0)),
    600 * 300 * 18 - 600 * 10 * 6,
    600 * 400 * 6,
    kind=JointKind.RABBET,
)
DOWELS = Scenario(
    "tourillons",
    "make_dowels",
    ((600, 60, 22), (0, 0, 0)),
    ((280, 60, 22), (60, 60, 90)),
    600 * 60 * 22 - 2 * DOWEL_HOLE_VOLUME,
    280 * 60 * 22 - 2 * DOWEL_HOLE_VOLUME,
    kind=JointKind.DOWELS,
)
# Contact de 60 x 22 (cadre M1 / T1) : un seul faux tenon 6 x 20 au milieu (taille automatique, au
# plus le tiers de l'épaisseur ; 50 mm du bord est impossible sur 60 mm), mortaisé de 20 + 1 dans
# chaque pièce ; un seul biscuit n° 20 (56 x 4, 23 de pénétration), fente de 11,5 + 1 dans chaque
# pièce.
# Mortaises à bouts demi-ronds (stade 20 x 6) et fente en demi-lamelle (stade de 56, rayon 12,5).
LOOSE_TENON_HOLE_VOLUME = polygon_area(rounded_rectangle(20, 6, 3)) * 21
BISCUIT_HOLE_VOLUME = polygon_area(half_stadium(56, 12.5)) * 4
LOOSE_TENON = Scenario(
    "faux tenons",
    "make_loose_tenons",
    ((600, 60, 22), (0, 0, 0)),
    ((280, 60, 22), (60, 60, 90)),
    600 * 60 * 22 - LOOSE_TENON_HOLE_VOLUME,
    280 * 60 * 22 - LOOSE_TENON_HOLE_VOLUME,
    kind=JointKind.LOOSE_TENON,
)
BISCUIT = Scenario(
    "biscuits",
    "make_biscuits",
    ((600, 60, 22), (0, 0, 0)),
    ((280, 60, 22), (60, 60, 90)),
    600 * 60 * 22 - BISCUIT_HOLE_VOLUME,
    280 * 60 * 22 - BISCUIT_HOLE_VOLUME,
    kind=JointKind.BISCUIT,
)
HALF_LAP = Scenario(
    "mi-bois",
    "make_half_lap",
    ((600, 60, 22), (0, 0, 0)),
    ((600, 60, 22), (330, -270, 90)),
    600 * 60 * 22 - HALF_LAP_CUT,
    600 * 60 * 22 - HALF_LAP_CUT,
    kind=JointKind.HALF_LAP,
)
# Deux planches 400 x 150 x 18 en angle : l'hôte à plat, l'invitée debout sur son bout
# (épaisseur selon -X), sa face extérieure à fleur du bout de l'hôte.
DOVETAIL = Scenario(
    "queue d'aronde",
    "make_dovetail",
    ((400, 150, 18), (0, 0, 0)),
    (
        (400, 150, 18),
        App.Placement(App.Vector(18, 0, 18), App.Rotation(App.Vector(0, 1, 0), -90)),
    ),
    400 * 150 * 18 - DOVETAIL_VOLUME,
    400 * 150 * 18 + DOVETAIL_VOLUME,
    kind=JointKind.DOVETAIL,
)
# Angle de cadre à onglet (critère A2 de J4) : deux traverses 500 x 60 x 20 dessinées hors
# tout, qui se chevauchent de 60 x 60 au coin ; chacune perd la moitié de la boîte commune.
MITER_CUT = 60 * 60 * 20 / 2
MITER = Scenario(
    "onglet",
    "make_miter",
    ((500, 60, 20), (0, 0, 0)),
    ((500, 60, 20), (60, 0, 90)),
    500 * 60 * 20 - MITER_CUT,
    500 * 60 * 20 - MITER_CUT,
    kind=JointKind.MITER,
)
# Tenon-mortaise du cadre M1 / T1 : mortaise de 42 x 40 x 7 dans l'hôte, tenon de 40 x 40 x 7 sur
# l'invitée (critère T1).
MORTISE_TENON = Scenario(
    "tenon-mortaise",
    "make_mortise_tenon",
    ((600, 60, 22), (0, 0, 0)),
    ((280, 60, 22), (60, 60, 90)),
    600 * 60 * 22 - 42 * 40 * 7,
    280 * 60 * 22 + 40 * 40 * 7,
    kind=JointKind.MORTISE_TENON,
)
# Les pieds et le perçage LR32 exigent des pièces aux axes du monde : repère simplement translaté.
TRANSLATED = App.Placement(App.Vector(120, -75, 40), App.Rotation())
# Panneau 600 x 500 x 19 couché ; quatre pieds en bois (tige Ø 10 x 12 dans le panneau).
FOOT_PANEL = 600 * 500 * 19
FOOT_HOLE = math.pi * 5**2 * 12
FOOT = Scenario(
    "pieds",
    "make_foot",
    ((600, 500, 19), (0, 0, 0)),
    None,
    FOOT_PANEL - 4 * FOOT_HOLE,
    FOOT_PANEL - 4 * FOOT_HOLE,
    kind=JointKind.FOOT,
    frame=TRANSLATED,
    params=(("foot_material", "wood"),),
)
# Côté de caisson debout : 720 de haut, tourné sur sa tranche (voir ``test_pieds_coulisses``) ;
# perçage LR32 de 19 rangs sur 2 colonnes (Ø 5 x 12).
SHELF_PIN_HOLE = math.pi * 2.5**2 * 12
SHELF_PIN_SIDE = 720 * 500 * 19
SHELF_PINS = Scenario(
    "taquets",
    "make_shelf_pins",
    (
        (720, 500, 19),
        App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(0, 1, 0), 90)),
    ),
    None,
    SHELF_PIN_SIDE - 38 * SHELF_PIN_HOLE,
    SHELF_PIN_SIDE - 38 * SHELF_PIN_HOLE,
    kind=JointKind.SHELF_PINS,
    frame=TRANSLATED,
)
# Côté de caisson (hôte) et côté de tiroir (invitée) séparés de 12,7 mm : 3 perçages Ø 5 x 12 dans
# le côté du caisson, 3 avant-trous Ø 3 x 8 dans celui du tiroir.
SLIDE = Scenario(
    "coulisse",
    "make_drawer_slide",
    ((500, 300, 19), (0, 0, 0)),
    ((450, 150, 16), App.Placement(App.Vector(0, 50, 19 + 12.7), App.Rotation())),
    500 * 300 * 19 - 3 * SHELF_PIN_HOLE,
    450 * 150 * 16 - 3 * math.pi * 1.5**2 * 8,
    kind=JointKind.DRAWER_SLIDE,
)
# Collage chant à chant (lot GL, ADR 0085) : aucun usinage, les pièces usinées gardent le volume de
# leur brute.
GLUE = Scenario(
    "collage",
    "make_glue",
    ((600, 100, 22), (0, 0, 0)),
    ((600, 100, 22), (0, 100, 0)),
    600 * 100 * 22,
    600 * 100 * 22,
    kind=JointKind.GLUE,
)
SCENARIOS = (
    TONGUE_GROOVE,
    RABBET,
    DOWELS,
    LOOSE_TENON,
    BISCUIT,
    HALF_LAP,
    DOVETAIL,
    MITER,
    GLUE,
)
# Un montage par type du registre ; ``test_registre_montages`` échoue si un type manque.
MONTAGES: dict[JointKind, Scenario] = {
    scenario.kind: scenario for scenario in (MORTISE_TENON, *SCENARIOS, FOOT, SHELF_PINS, SLIDE)
}
# Contact long (400 x 22 au lieu de 60 x 22) des assemblages dont le nombre d'éléments suit
# l'entraxe maximal : un changement d'``MaxSpacing`` y change le nombre de tourillons, de faux
# tenons ou de biscuits. Volumes inconnus (NaN) : les tests comparent à l'état avant modification.
LONG_CONTACTS: dict[JointKind, Scenario] = {
    scenario.kind: replace(
        scenario,
        name=f"{scenario.name} (contact long)",
        guest=((280, 400, 22), (400, 60, 90)),
        host_volume=math.nan,
        guest_volume=math.nan,
    )
    for scenario in (DOWELS, LOOSE_TENON, BISCUIT)
}
PROXIES = {
    "make_mortise_tenon": ("mortise_tenon", "MortiseTenonJoint"),
    "make_tongue_groove": ("tongue_groove", "TongueGrooveJoint"),
    "make_rabbet": ("rabbet", "RabbetJoint"),
    "make_dowels": ("dowels", "DowelJoint"),
    "make_loose_tenons": ("slots", "LooseTenonJoint"),
    "make_biscuits": ("slots", "BiscuitJoint"),
    "make_half_lap": ("half_lap", "HalfLapJoint"),
    "make_dovetail": ("dovetail", "DovetailJoint"),
    "make_miter": ("miter", "MiterJoint"),
    "make_foot": ("feet", "FootJoint"),
    "make_shelf_pins": ("shelf_pins", "ShelfPinsJoint"),
    "make_drawer_slide": ("slides", "DrawerSlideJoint"),
    "make_glue": ("glue", "GlueJoint"),
}


@dataclass
class Montage:
    """Pièces brutes et assemblage d'un montage."""

    scenario: Scenario
    host: Any
    guest: Any
    joint: Any

    def volumes(self) -> tuple[float, float]:
        """Volumes des pièces usinées (hôte, invitée)."""
        return tuple(  # type: ignore[return-value]
            float(api.machined_part_of(blank).Shape.Volume) for blank in (self.host, self.guest)
        )

    def assert_expected(self) -> None:
        """Volumes attendus ; pièces usinées valides, au ``Placement`` de leur brute."""
        expected = (self.scenario.host_volume, self.scenario.guest_volume)
        assert self.volumes() == pytest.approx(expected)
        for blank in (self.host, self.guest):
            machined = api.machined_part_of(blank)
            assert machined.isValid()
            assert len(machined.Shape.Solids) == 1
            assert machined.Placement.isSame(blank.Placement, 1e-9)
            # La forme garde son placement en matrice : égalité à l'arrondi près.
            assert machined.Shape.Placement.isSame(blank.Placement, 1e-9)


def spread_frame(scenario: Scenario, index: int) -> Any:
    """Repère du montage ``scenario`` décalé de ``2000 * index`` selon Y : plusieurs montages
    dans un même document sans qu'ils se touchent."""
    base = FRAME if scenario.frame is None else scenario.frame
    return App.Placement(App.Vector(0, 2000.0 * index, 0), App.Rotation()).multiply(base)


def wood(doc: Any, mark: str, size: Size, where: Pose, frame: Any = None) -> Any:
    """Pièce de chêne de cotes ``size`` posée en ``where`` (``Where`` ou ``Placement``) dans le
    repère ``frame`` (celui du document par défaut)."""
    part = api.make_wood_part(*size, "chene", mark=mark, doc=doc)
    part.Label = mark
    local = where if isinstance(where, App.Placement) else placement(*where)
    part.Placement = local if frame is None else frame.multiply(local)
    return part


def blanks(doc: Any, scenario: Scenario, frame: Any = None) -> tuple[Any, Any]:
    """Pose les deux pièces brutes du montage dans ``frame`` (celui du montage par défaut),
    libellées H (hôte) et I (invitée) ; une seule pièce, H, pour un montage à une pièce (elle est
    alors rendue deux fois)."""
    frame = frame if frame is not None else scenario.frame
    frame = FRAME if frame is None else frame
    host = wood(doc, "H", *scenario.host, frame)
    guest = host if scenario.guest is None else wood(doc, "I", *scenario.guest, frame)
    doc.recompute()
    return host, guest


def assemble(scenario: Scenario, host: Any, guest: Any, **params: object) -> Montage:
    """Assemble les deux pièces par la fabrique ``api`` du montage (document recalculé) ; la
    pièce seule d'un montage à une pièce n'est passée qu'une fois."""
    arguments = {**dict(scenario.params), **params}
    pieces = (host,) if scenario.single else (host, guest)
    joint = getattr(api, scenario.factory)(*pieces, **arguments)
    return Montage(scenario, host, guest, joint)


def build(doc: Any, scenario: Scenario, frame: Any = None, **params: object) -> Montage:
    """Pose les deux pièces du montage dans ``frame`` et les assemble (document recalculé)."""
    return assemble(scenario, *blanks(doc, scenario, frame), **params)
