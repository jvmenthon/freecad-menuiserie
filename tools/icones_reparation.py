# SPDX-License-Identifier: LGPL-2.1-or-later
"""Dessin de l'icône « Réparer les assemblages » (ADR 0074, lot RA-e) : variante C choisie par jv
le 2026-11-29 (assemblage d'angle remis au contact, pastille coche). Reliée à son fichier par
:data:`ICONES` dans ``tools/generer_icones.py``.

Le dessin garde la mise en page de la maquette choisie (projection isométrique fixe, sans mise à
l'échelle automatique) : seuls la géométrie et les couleurs comptent, ce module les reproduit.
"""

from __future__ import annotations

import math

from icones_ensembles import pastille
from icones_svg import MATIERES, Point2, document

_C30 = math.cos(math.radians(30))
_ORIGINE = (20.6, 40.7)
_ECHELLE = 1.45
_CONTOUR = MATIERES["chene"][3]
_GRAIN = "#b8823f"
_ORANGE = "#f57900"
_COCHE = "M42.5,49.5 L47.5,54.5 L56,44"
# Dessins de la maquette : flanc debout, tablette posée contre lui (axes x, y, z en mm de dessin).
_FLANC = (0.0, 4.0, 0.0, 14.0, 0.0, 26.0)
_TABLETTE = (4.0, 24.0, 0.0, 14.0, 12.0, 16.0)


def _p(x: float, y: float, z: float) -> Point2:
    """Point du dessin projeté en isométrie dans le cadre 64 x 64."""
    ox, oy = _ORIGINE
    return (ox + (x - y) * _C30 * _ECHELLE, oy + ((x + y) * 0.5 - z) * _ECHELLE)


def _points(points: list[Point2]) -> str:
    return " ".join(f"{x:.2f},{y:.2f}" for x, y in points)


def _face(points: list[Point2], axe: str) -> str:
    return (
        f'<polygon points="{_points(points)}" fill="url(#chene-{axe})" stroke="{_CONTOUR}" '
        'stroke-width="2" stroke-linejoin="round"/>'
    )


def _boite(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> list[str]:
    """Les trois faces visibles d'un volume, de la plus éloignée à la plus proche."""
    dessus = [_p(x0, y0, z1), _p(x1, y0, z1), _p(x1, y1, z1), _p(x0, y1, z1)]
    face_x = [_p(x1, y0, z0), _p(x1, y1, z0), _p(x1, y1, z1), _p(x1, y0, z1)]
    face_y = [_p(x0, y1, z0), _p(x1, y1, z0), _p(x1, y1, z1), _p(x0, y1, z1)]
    return [_face(face_y, "y"), _face(face_x, "x"), _face(dessus, "z")]


def _veine(x0: float, x1: float, z: float) -> str:
    (ax, ay), (bx, by) = _p(x0 + 2, 3, z), _p(x1 - 2, 7, z)
    return (
        f'<path d="M{ax:.2f},{ay:.2f} Q{(ax + bx) / 2:.2f},{(ay + by) / 2 + 2:.2f} '
        f'{bx:.2f},{by:.2f}" fill="none" stroke="{_GRAIN}" stroke-width="1.2" '
        'stroke-linecap="round"/>'
    )


def _degrade(axe: str, debut: str, fin: str) -> str:
    return (
        f'<linearGradient id="chene-{axe}" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{debut}"/><stop offset="1" stop-color="{fin}"/>'
        "</linearGradient>"
    )


def reparer_les_assemblages() -> str:
    """Flanc et tablette au contact : l'écart (ecart_ferme orange) est refermé, pastille coche."""
    ecart = [_p(4, 0, 16), _p(4, 14, 16), _p(4, 14, 12)]
    ecart_ferme = (
        f'<polyline points="{_points(ecart)}" fill="none" stroke="{_ORANGE}" '
        'stroke-width="2.5" stroke-linejoin="round"/>'
    )
    couleurs = zip("zyx", MATIERES["chene"][:3], strict=True)
    degrades = [_degrade(axe, *paire) for axe, paire in couleurs]
    corps = [
        *_boite(*_FLANC),
        _veine(_FLANC[0], _FLANC[1], _FLANC[5]),
        *_boite(*_TABLETTE),
        _veine(_TABLETTE[0], _TABLETTE[1], _TABLETTE[5]),
        ecart_ferme,
    ]
    lignes = [
        "  <!-- Réparer les assemblages : assemblage d'angle remis au contact -->",
        "  <defs>",
        *(f"    {ligne}" for ligne in degrades),
        "  </defs>",
        *(f"  {ligne}" for ligne in corps),
        pastille("#3465a4", "#204a87", _COCHE),
    ]
    return document(lignes)
