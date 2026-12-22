# SPDX-License-Identifier: LGPL-2.1-or-later
"""Profils d'arête écrits par le panneau « Finition des chants » : un profil par pièce, créé,
modifié ou retiré d'après les réglages du panneau, toujours par l'API (``add_edge_profile``…).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final

from freecad.menuiserie import api
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.edge_profile import designated_edges
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated

__all__ = ["PanelProfiles", "Settings"]

Settings = tuple[str, float, float]  # famille, cote A, cote B (0 si la famille n'en demande pas)
_NO_EDGE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Choisissez au moins une arête de « {piece} » ou supprimez ce profil."
)


class PanelProfiles:
    """Profils du panneau dans ``doc`` : nom de pièce → nom de son profil (les objets sont relus
    dans le document, un objet supprimé pendant la tâche n'y est plus). ``settings`` rend les
    réglages du panneau, ``edited`` le profil modifié (``None`` en création)."""

    def __init__(
        self,
        doc: Any,
        settings: Callable[[], Settings],
        edited: Callable[[], DocumentObject | None],
    ) -> None:
        self._doc = doc
        self._settings = settings
        self._edited = edited
        self.names: dict[str, str] = {}
        self._applied: dict[str, tuple[object, ...]] = {}  # derniers réglages écrits par pièce

    def profile_of(self, part_name: str) -> DocumentObject | None:
        """Profil du panneau de la pièce ``part_name``, ``None`` s'il n'y en a pas (ou plus)."""
        name = self.names.get(part_name)
        return None if name is None else self._doc.getObject(name)

    def remove(self, part_name: str) -> None:
        """Profil du panneau de la pièce retiré (s'il existe encore)."""
        profile = self.profile_of(part_name)
        self.names.pop(part_name, None)
        self._applied.pop(part_name, None)
        if profile is not None:
            api.remove_edge_profile(profile)

    def others(self, part: DocumentObject) -> set[str]:
        """Arêtes de ``part`` profilées par un profil qui n'est pas celui du panneau."""
        mine = self.profile_of(part.Name)
        return {
            code
            for other in api.edge_profiles_of(part)
            if other != mine
            for code in designated_edges(other)
        }

    def preview(self, part: DocumentObject, free: list[str], conflicts: bool) -> tuple[str, ...]:
        """Aperçu de ``part`` avec ses arêtes libres ``free``. Toutes ses arêtes choisies déjà
        profilées ailleurs (``conflicts`` sans ``free``) : le profil du panneau est retiré, sauf
        le profil modifié, gardé tel quel jusqu'à « OK » (note, pas refus)."""
        if free or not conflicts:
            return self.apply(part, free, replace=False)
        profile = self.profile_of(part.Name)
        if profile is not None and profile == self._edited():
            return (translated(_NO_EDGE, {"piece": quoted_value(part.Label)}),)
        self.remove(part.Name)
        return ()

    def apply(self, part: DocumentObject, codes: list[str], *, replace: bool) -> tuple[str, ...]:
        """Profil de ``part`` créé, modifié ou retiré d'après les champs, pour ``codes`` ;
        avertissements."""
        family, size_a, size_b = self._settings()
        profile = self.profile_of(part.Name)
        if not codes:
            if profile is None:
                return ()
            if profile == self._edited():
                raise ValueError(translated(_NO_EDGE, {"piece": quoted_value(part.Label)}))
            self.remove(part.Name)
            return ()
        written = (tuple(codes), family, size_a, size_b, replace)
        if profile is not None and self._applied.get(part.Name) == written:
            return ()  # rien n'a changé pour cette pièce : pas de recalcul du document
        if profile is None:
            profile, notices = api.add_edge_profile(
                part, codes, family, size_a, size_b, replace=replace
            )
            self.names[part.Name] = profile.Name
        else:
            notices = api.set_edge_profile(profile, codes, family, size_a, size_b, replace=replace)
        self._applied[part.Name] = written
        return tuple(notices)
