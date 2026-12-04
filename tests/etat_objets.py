# SPDX-License-Identifier: LGPL-2.1-or-later
"""État « cassé » d'un objet pour les tests (ADR 0077) : un assemblage défait n'est plus une
erreur FreeCAD (``State`` sans « Invalid »), sa raison est dans ``Undone``. Ces aides lisent les
deux, comme l'atelier (:func:`freecad.menuiserie.features.joints.feasible.object_problem`).

Module d'aide des tests lancés sous FreeCAD (intégration, vérifications d'interface).
"""

from __future__ import annotations

from typing import Any


def objet_casse(obj: Any) -> bool:
    """Vrai si ``obj`` est en erreur FreeCAD ou est un assemblage défait."""
    return "Invalid" in obj.State or bool(raison_casse(obj))


def raison_casse(obj: Any) -> str:
    """Raison traduite pour laquelle ``obj`` est cassé, vide sinon."""
    from freecad.menuiserie.features.joints.feasible import object_problem

    return object_problem(obj)


def objet_invalide(obj: Any) -> bool:
    """Vrai si ``obj`` n'est pas valide pour FreeCAD ou est un assemblage défait."""
    return not obj.isValid() or objet_casse(obj)
