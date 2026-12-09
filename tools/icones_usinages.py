# SPDX-License-Identifier: LGPL-2.1-or-later
"""Dessins des icônes des usinages d'une pièce (ADR 0083) : commandes « Percer », « Découper » et
« Empreinte », aussi icônes de l'objet Usinage dans l'arbre. Reliés à leur fichier par
:data:`ICONES` dans ``tools/generer_icones.py`` (même moteur ``tools/icones_svg.py``). Dessins
choisis par jv le 2026-12-09 (Percer B, Découper H, Empreinte G)."""

from __future__ import annotations

import math

from icones_svg import Icone, Point3, angles

ORANGE = "#f57900"  # contour d'une découpe, comme les autres opérations de l'atelier


def _planche(ic: Icone, longueur: float = 90, largeur: float = 56, epaisseur: float = 12) -> None:
    """Planche de chêne posée à plat, veinée sur le dessus."""
    ic.boite((0, 0, 0), (longueur, largeur, epaisseur), "chene")
    ic.veinage((4, longueur - 4), (8, epaisseur), "chene", amplitude=0.8)
    ic.veinage((4, longueur - 4), (largeur - 8, epaisseur), "chene", amplitude=0.8, phase=0.5)


def _rond(cx: float, cy: float, z: float, rayon: float, n: int = 40) -> list[Point3]:
    return [(cx + rayon * math.cos(t), cy + rayon * math.sin(t), z) for t in angles(n)]


def _contour(
    ic: Icone, points: list[Point3], *, ferme: bool = True, epaisseur: float = 2.2
) -> None:
    ic.trait([*points, points[0]] if ferme else points, ORANGE, epaisseur)


def percer() -> str:
    ic = Icone("Percer : mèche d'acier qui descend dans le trou d'une planche")
    _planche(ic)
    ic.trou(_rond(45, 28, 12, 6.5))
    ic.bande([(45 - 4.2, 28 + 4.2, 30), (45 + 4.2, 28 - 4.2, 30), (45, 28, 19)], "#888a85")
    ic.cylindre(45, 28, 30, 72, 6, "acier")
    for rang in range(4):  # cannelure de la mèche
        z = 36 + rang * 9
        debut = math.pi / 4
        ic.trait(
            [
                (45 + 6 * math.cos(t), 28 + 6 * math.sin(t), z + 4 * (t + math.pi / 4) / math.pi)
                for t in [debut + i * math.pi / 10 for i in range(-10, 1)]
            ],
            "#555753",
            1.3,
        )
    return ic.svg()


def decouper() -> str:
    ic = Icone("Découper : planche avec une encoche au coin et une lumière oblongue")
    profil = [(0, 0), (90, 0), (90, 56), (30, 56), (30, 36), (0, 36)]
    ic.prisme(profil, "z", 0, 12, "chene")
    ic.veinage((4, 86), (8, 12), "chene", amplitude=0.8)
    _contour(ic, [(0, 36, 12), (30, 36, 12), (30, 56, 12)], ferme=False, epaisseur=2.6)
    oblong = [
        (52 + 10 * math.cos(t) + (12 if math.cos(t) > 0 else -12), 26 + 7 * math.sin(t), 12)
        for t in angles(40)
    ]
    ic.trou(oblong)
    _contour(ic, oblong)
    return ic.svg()


def empreinte() -> str:
    """Un montant de hêtre traverse une étagère de chêne ; le passage, à la forme du montant, est
    cerné d'orange."""
    ic = Icone("Empreinte : un montant traverse une étagère, passage à sa forme")
    ic.boite((36, 18, -30), (16, 16, 30), "hetre")
    _planche(ic)
    passage = [(35, 17, 12), (53, 17, 12), (53, 35, 12), (35, 35, 12)]
    ic.trou(passage)
    ic.boite((36, 18, 12), (16, 16, 44), "hetre")
    _contour(ic, passage)
    return ic.svg()
