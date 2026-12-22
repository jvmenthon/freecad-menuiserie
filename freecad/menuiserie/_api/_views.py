# SPDX-License-Identifier: LGPL-2.1-or-later
"""Pose des ViewProviders par l'api (audit du 2026-12-06, F4).

L'api ne dépend pas de ``gui/`` : le ViewProvider est désigné par son module et son nom, importé
à la demande, et seulement si l'interface est chargée (``App.GuiUp``). Un objet sans
``ViewObject`` (document sans vue) ou qui porte déjà ce ViewProvider est laissé tel quel.
"""

from __future__ import annotations

import importlib
from typing import Final

import FreeCAD as App

from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.machined_lookup import machined_part_of

__all__ = ["attach", "attach_machining"]

_VIEW_PROVIDERS: Final = "freecad.menuiserie.gui.view_providers"
# Modules de ViewProviders que l'api peut poser : liste fermée, aucun nom venu d'un document.
_MODULES: Final = frozenset(
    {
        "cutlist",
        "distance",
        "edge_profile",
        "furniture",
        "joint",
        "machined_part",
        "part_machining",
        "repeat",
        "shaped_part",
        "wood_part",
    }
)


def attach_machining(machining: DocumentObject) -> None:
    """ViewProviders de l'usinage ``machining`` et de sa pièce usinée."""
    attach(machining, "part_machining", "ViewProviderPartMachining")
    machined = machined_part_of(machining.Part)
    if machined is not None:
        attach(machined, "machined_part", "ViewProviderMachinedPart")


def attach(obj: DocumentObject, module: str, provider: str) -> None:
    """Pose ``gui.view_providers.<module>.<provider>`` sur ``obj`` : sans effet sans interface,
    sans ``ViewObject`` ou si ce ViewProvider est déjà posé."""
    if not App.GuiUp:
        return
    view_object = getattr(obj, "ViewObject", None)
    if view_object is None:
        return
    if module not in _MODULES:
        raise ValueError(f"module de ViewProvider inconnu : {module!r}")
    # Nom de module pris dans la liste fermée _MODULES ci-dessus, jamais dans un document.
    # nosemgrep: python.lang.security.audit.non-literal-import
    provider_class = getattr(importlib.import_module(f"{_VIEW_PROVIDERS}.{module}"), provider)
    if not isinstance(getattr(view_object, "Proxy", None), provider_class):
        provider_class(view_object)
