# SPDX-License-Identifier: LGPL-2.1-or-later
"""Assemblage en collage du document : proxy ``GlueJoint``.

Contrat de persistance (ADR 0003) : chemin de ce module et nom de la classe figés. Deux pièces
simplement collées face contre face : le plan d'usinage est vide (:mod:`core.joints.glue`), la
forme de l'assemblage est vide. Comme tout assemblage, il est inscrit dans la pièce usinée de
chacune de ses deux pièces (ADR 0006), qui garde alors la forme de sa brute : liste de débit et
cotes sont inchangées. Aucune propriété propre : la surface de contact minimale est le réglage de
la vérification de l'assemblage (configuration de l'atelier, relue à chaque calcul), pour que
« Coller », proposé pour tout contact signalé, ne crée jamais un collage défait.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, ClassVar

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.joints import JointKind
from freecad.menuiserie.core.joints.glue import GlueParams
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.interference_settings import configured_settings
from freecad.menuiserie.features.joints.base import JointFeature
from freecad.menuiserie.features.schema import PropertySpec

__all__ = ["GlueJoint"]


class GlueJoint(JointFeature):
    """Collage de deux pièces, sans usinage."""

    KIND: ClassVar[JointKind] = JointKind.GLUE
    TYPE: ClassVar[str] = "Menuiserie::Glue"
    OBJECT_NAME: ClassVar[str] = "Glue"
    LABEL: ClassVar[str] = QT_TRANSLATE_NOOP("Menuiserie", "Collage")
    PARAMS: ClassVar[type[GlueParams]] = GlueParams
    INVERTIBLE: ClassVar[bool] = False
    INVERT_DISABLED_TIP: ClassVar[str] = QT_TRANSLATE_NOOP(
        "Menuiserie",
        "Inverser n'a pas d'effet : le collage ne distingue pas les deux pièces.",
    )
    PROPERTIES: ClassVar[tuple[PropertySpec, ...]] = ()
    SUMMARY: ClassVar[str] = QT_TRANSLATE_NOOP("Menuiserie", "Surface de contact : {area} mm².")

    def params(self, obj: DocumentObject) -> Any:
        """Paramètres du collage : la surface minimale est celle de la configuration."""
        return replace(
            super().params(obj), min_contact_area_mm2=configured_settings().min_contact_area_mm2
        )
