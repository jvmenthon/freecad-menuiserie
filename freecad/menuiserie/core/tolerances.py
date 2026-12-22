# SPDX-License-Identifier: LGPL-2.1-or-later
"""Table commune des tolérances numériques de ``core/`` (audit du 2026-12-06, m7).

Chaque seuil a un nom et une raison : un module qui a besoin d'un seuil ci-dessous l'importe au
lieu de redéfinir une constante locale. Les valeurs sont celles qui étaient dispersées dans les
modules (aucun comportement ne change). Les seuils propres à un seul calcul (pas de grille, notes
de plan, seuils d'angle d'un assemblage) restent dans leur module, avec leur commentaire.

Les longueurs sont en mm, les angles sans dimension (cosinus, déterminants) ou en degrés
(suffixe ``_DEG``).
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "ANGLE_TOLERANCE",
    "CONTACT_TOLERANCE_MM",
    "FLOAT_MARGIN",
    "LENGTH_EPSILON_MM",
    "MIN_CONTACT_AREA_MM2",
    "PARALLEL_TOLERANCE",
    "SINGULAR_TOLERANCE",
    "TILT_TOLERANCE",
]

# Longueurs ---------------------------------------------------------------------------------
CONTACT_TOLERANCE_MM: Final = 0.01  # deux faces à moins de 0,01 mm se touchent
LENGTH_EPSILON_MM: Final = 1e-6  # écart de longueur négligeable (comparaison de positions)

# Surfaces ----------------------------------------------------------------------------------
# Surface de contact minimale (mm²) : en dessous, le contact est une arête ou un point. Défaut du
# réglage de la vérification (ADR 0085, réglable dans la configuration de l'atelier, ADR 0069) et
# de l'assemblage « Collage » : un seul seuil, pour que « Coller » ne crée jamais un Collage défait.
MIN_CONTACT_AREA_MM2: Final = 100.0

# Rapports sans dimension ---------------------------------------------------------------------
ANGLE_TOLERANCE: Final = 1e-6  # écart toléré des coefficients de la matrice à {-1, 0, 1}
PARALLEL_TOLERANCE: Final = 1e-6  # écart d'un cosinus entre axes unitaires à 1 (« parallèle »)
TILT_TOLERANCE: Final = 1e-3  # inclinaison tolérée d'un panneau considéré comme posé à plat

# Garde-fous contre l'arrondi des flottants ------------------------------------------------------
FLOAT_MARGIN: Final = 1e-9  # arrondi d'une division ou d'une comparaison de longueurs
SINGULAR_TOLERANCE: Final = 1e-9  # dénominateur, déterminant ou norme sous lequel il est « nul »
