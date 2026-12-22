# SPDX-License-Identifier: LGPL-2.1-or-later
"""Pièces placées partagées par les tests de géométrie et d'assemblage (cadre de référence J3)."""

from __future__ import annotations

import math

from freecad.menuiserie.core.geometry import Box, Cylinder, PlacedBlock, RigidTransform, Vec3
from freecad.menuiserie.core.part_model import Dimensions

Point = tuple[float, float, float]


def rotation_z(degrees: float) -> list[list[float]]:
    """Rotation autour de Z, par lignes."""
    angle = math.radians(degrees)
    cos, sin = math.cos(angle), math.sin(angle)
    return [[cos, -sin, 0.0], [sin, cos, 0.0], [0.0, 0.0, 1.0]]


def matrix(rotation: list[list[float]], base: Point) -> list[list[float]]:
    """Matrice 4 x 4 (lignes) d'un placement, comme ``Placement.toMatrix()``."""
    return [[*rotation[i], base[i]] for i in range(3)] + [[0.0, 0.0, 0.0, 1.0]]


def block(size: Point, base: Point = (0.0, 0.0, 0.0), degrees_z: float = 0.0) -> PlacedBlock:
    """Pièce de cotes L x l x e placée en ``base``, tournée de ``degrees_z`` autour de Z."""
    placement = RigidTransform.from_matrix(matrix(rotation_z(degrees_z), base))
    return PlacedBlock(Dimensions(*size), placement)


def stile(width: float = 60.0) -> PlacedBlock:
    """Montant M1 du cadre de référence."""
    return block((600.0, width, 22.0))


def rail(width: float = 60.0, thickness: float = 22.0, y: float = 60.0) -> PlacedBlock:
    """Traverse T1 : bout contre le chant intérieur de M1 (y = ``y``)."""
    return block((280.0, width, thickness), (width, y, 0.0), 90.0)


def rotation_y(degrees: float) -> list[list[float]]:
    """Rotation autour de Y, par lignes."""
    angle = math.radians(degrees)
    cos, sin = math.cos(angle), math.sin(angle)
    return [[cos, 0.0, sin], [0.0, 1.0, 0.0], [-sin, 0.0, cos]]


def placed(size: Point, rotation: list[list[float]], base: Point) -> PlacedBlock:
    """Pièce de cotes L x l x e de rotation et de base quelconques."""
    return PlacedBlock(Dimensions(*size), RigidTransform.from_matrix(matrix(rotation, base)))


def dovetail_corner(size: Point = (400.0, 150.0, 18.0)) -> tuple[PlacedBlock, PlacedBlock]:
    """Deux planches en angle (critère D3 de J4) : l'hôte à plat, l'invitée debout sur sa face
    (bout contre la face de l'hôte, épaisseur selon -X), sa face extérieure à fleur du bout de
    l'hôte (x = 0)."""
    length, width, thickness = size
    guest = placed(size, rotation_y(-90.0), (thickness, 0.0, thickness))
    return block((length, width, thickness)), guest


def miter_corner(
    host_width: float = 60.0, guest_width: float = 60.0
) -> tuple[PlacedBlock, PlacedBlock]:
    """Angle de cadre à onglet (critère A2 de J4) : deux traverses 500 x l x 20 dessinées hors
    tout, qui se chevauchent au coin (origine) ; l'hôte selon X, l'invitée selon Y."""
    host = block((500.0, host_width, 20.0))
    return host, block((500.0, guest_width, 20.0), (guest_width, 0.0, 0.0), 90.0)


def box(low: Point, high: Point) -> Box:
    """Boîte de ``low`` à ``high``."""
    return Box(Vec3(*low), Vec3(*high))


def only_box(solids: tuple[object, ...]) -> Box:
    """L'unique solide de ``solids``, une boîte."""
    assert len(solids) == 1
    solid = solids[0]
    assert isinstance(solid, Box)
    return solid


def board(y: float = 0.0, length: float = 1000.0, thickness: float = 22.0) -> PlacedBlock:
    """Lame 1000 x 100 x 22 (chant contre chant quand ``y`` = 100)."""
    return block((length, 100.0, thickness), (0.0, y, 0.0))


def only_cylinders(solids: tuple[object, ...]) -> list[Cylinder]:
    """Les solides de ``solids``, tous des cylindres (perçages)."""
    assert all(isinstance(solid, Cylinder) for solid in solids)
    return [solid for solid in solids if isinstance(solid, Cylinder)]
