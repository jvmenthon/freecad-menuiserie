# SPDX-License-Identifier: LGPL-2.1-or-later
"""Schéma de la pièce usinée (ADR 0006) : propriétés, groupes, infobulles et version du modèle.

Contrat de persistance (ADR 0003) : les noms des propriétés sont écrits dans les documents ; ils
ne changent jamais. ``Version`` : 2 ajoute ``Finishes`` (profils d'arête, ADR 0029), 3 ajoute
``Machinings`` (usinages de la pièce seule, ADR 0083).
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.freecad_types import READ_ONLY
from freecad.menuiserie.features.schema import PropertySpec, version_spec

__all__ = ["MODEL_VERSION", "PROPERTIES"]

MODEL_VERSION: Final = 3

PROPERTIES: Final = (
    PropertySpec(
        "Base",
        "App::PropertyLink",
        "Pièce",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Pièce de bois brute (cotes, matériau, fil) dont cette pièce est usinée.",
        ),
        mode=READ_ONLY,
    ),
    PropertySpec(
        "Joints",
        "App::PropertyLinkListGlobal",
        "Pièce",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Assemblages qui usinent cette pièce (tenons, mortaises, rainures, perçages).",
        ),
        mode=READ_ONLY,
    ),
    PropertySpec(
        "Finishes",
        "App::PropertyLinkList",
        "Pièce",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Finitions qui usinent cette pièce (profils d'arête).",
        ),
        mode=READ_ONLY,
    ),
    PropertySpec(
        "Machinings",
        "App::PropertyLinkList",
        "Pièce",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Usinages de la pièce seule qui l'usinent (perçages, découpes), retirés après les "
            "assemblages.",
        ),
        mode=READ_ONLY,
    ),
    version_spec(
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Version du modèle de données de la pièce usinée, utilisée pour migrer les anciens "
            "fichiers.",
        ),
        MODEL_VERSION,
    ),
)
