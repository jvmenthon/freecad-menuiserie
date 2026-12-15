# SPDX-License-Identifier: LGPL-2.1-or-later
"""Épaisseur d'une pièce d'ensemble assemblée : mêmes choix qu'une pièce seule (ADR 0060, jv
2026-11-17), puis l'ensemble est relié d'après le résultat.

Le temps de l'encadré, les liaisons de l'atelier des membres de l'ensemble sont mises de côté
(:class:`MemberFreedom` ; :class:`FurnitureFreedom` pour plusieurs ensembles) : les choix déplacent
ou prolongent ses membres comme des pièces seules, sans qu'un recalcul ne les ramène. À la fin
(« OK », autre saisie), la boîte de l'ensemble est recalée sur l'enveloppe de ses membres et ses
membres sont reliés d'après la géométrie obtenue, puis de même pour chaque parent (ADR 0065,
:func:`~freecad.menuiserie.features.furniture_reframe.relink_framed`). Tout se passe dans la
transaction du panneau : « Annuler » rend les liaisons. Aucun import de ``FreeCADGui``.
"""

from __future__ import annotations

from collections.abc import Iterable

from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.furniture import ancestors, furniture_of
from freecad.menuiserie.features.furniture_bindings import members_of, notice_messages
from freecad.menuiserie.features.furniture_reframe import KeptBindings, relink_framed

__all__ = ["FurnitureFreedom", "MemberFreedom"]


class FurnitureFreedom:
    """Liaisons des membres de **plusieurs** ensembles mises de côté jusqu'à :meth:`finish`
    (réparation des assemblages, ADR 0074 ; :class:`MemberFreedom` pour un seul). Sans ensemble :
    sans effet. L'enregistrement ``FurnitureBindings`` des membres est laissé tel quel pendant ce
    temps : il sert à rendre les liaisons si un ensemble ne peut pas être relié."""

    def __init__(self, furnitures: Iterable[DocumentObject]) -> None:
        found = {furniture.Name: furniture for furniture in furnitures}
        self.furnitures = tuple(found[name] for name in sorted(found))
        self._aside: list[KeptBindings] = []
        try:
            for furniture in self.furnitures:
                for member in members_of(furniture):
                    aside = KeptBindings(member)
                    self._aside.append(aside)
                    aside.remove()
        except BaseException:  # pylint: disable=broad-exception-caught  # rendu puis relevé
            self._give_back()
            raise

    def cancel(self) -> None:
        """Liaisons mises de côté rendues telles quelles (abandon) ; sans effet ensuite."""
        self._give_back()

    def _give_back(self) -> None:
        for aside in self._aside:
            aside.give_back()
        self._aside = []

    def _lowest(self) -> list[DocumentObject]:
        """Ensembles qui ne sont le parent d'aucun autre de la liste : la remontée de
        :func:`~freecad.menuiserie.features.furniture_reframe.relink_framed` recale les parents."""
        above = {parent.Name for furniture in self.furnitures for parent in ancestors(furniture)}
        return [furniture for furniture in self.furnitures if furniture.Name not in above]

    def finish(self) -> list[str]:
        """Boîte de chaque ensemble recalée sur ses membres, membres reliés d'après la géométrie
        actuelle, puis de même pour chaque parent ; renvoie les avertissements. Si un ensemble ne
        peut pas être relié (cycle avec une formule de l'utilisateur, par exemple), ses boîtes et
        les liaisons mises de côté sont rendues et la ``ValueError`` traduite de
        :func:`~freecad.menuiserie.features.furniture_reframe.relink_framed` est relancée (les
        ensembles déjà reliés le restent : l'appelant abandonne sa transaction). Une seule fois :
        sans effet ensuite."""
        if not self._aside:
            return []
        messages: list[str] = []
        try:
            for furniture in self._lowest():
                messages += notice_messages(relink_framed(furniture))
        except BaseException:  # pylint: disable=broad-exception-caught  # rendu puis relevé
            self._give_back()
            raise  # ValueError traduite par relink_framed
        self._aside = []
        return messages


class MemberFreedom(FurnitureFreedom):
    """Liaisons de l'ensemble de ``part`` mises de côté jusqu'à :meth:`finish` ; sans effet pour
    une pièce hors ensemble (:attr:`furniture` vaut alors ``None``)."""

    def __init__(self, part: DocumentObject) -> None:
        self.furniture = furniture_of(part)
        super().__init__(() if self.furniture is None else (self.furniture,))
