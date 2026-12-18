# SPDX-License-Identifier: LGPL-2.1-or-later
"""Suppression d'un ensemble avec tout son contenu (« Supprimer » du panneau « Structure »,
ADR 0075).

L'ensemble disparaît avec ses pièces, ses sous-ensembles (et leurs pièces), leurs pièces usinées,
profils d'arête, assemblages, Distances et Std Parts, sans fenêtre de confirmation. Cas limites :

- assemblage avec une pièce **hors** de l'ensemble : l'assemblage est supprimé, la pièce du
  dehors reste ; sa pièce usinée disparaît si elle n'a plus ni assemblage ni profil (sa brute
  est réaffichée) ;
- sous-ensemble supprimé seul : son ensemble parent est relié sans lui ;
- répétition : les copies d'un ensemble (ou d'une pièce) supprimé **hors** de la suppression
  sont dissociées et restent (ADR 0043) ; une répétition qui n'a plus de source est supprimée ;
  une copie d'ensemble supprimée emporte ses copies de membres ;
- pièce en bois : sa source (esquisse, corps) est gardée et réaffichée ;
- objet de l'utilisateur rangé dans un Std Part supprimé : il en sort, à la même position.

Rien n'est demandé ni affiché ici : pas de transaction ni de recalcul (c'est à l'appelant, une
seule transaction pour tout, donc un seul Ctrl+Z). Ni ``onDelete`` ni la boucle de suppression
de FreeCAD ne sont utilisés : chaque objet est supprimé par ``removeObject``, ceux qui dépendent
des autres d'abord, pour ne laisser aucun pointeur mort (PR #204).
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.distance import remove_touching
from freecad.menuiserie.features.drag_joints import remove_joints
from freecad.menuiserie.features.edge_profile import is_edge_profile
from freecad.menuiserie.features.freecad_types import Document, DocumentObject
from freecad.menuiserie.features.furniture import furniture_of, is_furniture
from freecad.menuiserie.features.furniture_container import std_part_of
from freecad.menuiserie.features.furniture_detach import detach_members, release_repeat_links
from freecad.menuiserie.features.furniture_entry import relocate
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.joints.base import is_joint
from freecad.menuiserie.features.machined_part import machined_part_of
from freecad.menuiserie.features.part_machining import is_part_machining
from freecad.menuiserie.features.repeat import copies_of, is_copy, is_repeat, sources_of
from freecad.menuiserie.features.repeat_members import descendants_of
from freecad.menuiserie.features.shaped_part import is_timber

__all__ = ["delete_with_contents", "top_furnitures"]

_MOVED_OUT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "« {label} » ne fait pas partie de l'ensemble supprimé : sorti du Std Part « {part} », à la "
    "même place.",
)

_COPIES_KEPT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "{count} copie(s) de « {label} » conservée(s), dissociée(s) de la répétition.",
)


def top_furnitures(furnitures: Sequence[DocumentObject]) -> list[DocumentObject]:
    """Ensembles de ``furnitures`` qui ne sont dans aucun autre ensemble de la liste (un
    sous-ensemble choisi avec son parent part avec lui), sans doublon, dans l'ordre."""
    chosen = {obj.Name: obj for obj in furnitures if is_furniture(obj)}
    inner = {item.Name for obj in chosen.values() for item in descendants_of(obj)}
    tops = [obj for name, obj in chosen.items() if name not in inner]
    # document forgé où des ensembles se contiennent l'un l'autre : le premier les emporte tous
    return tops or list(chosen.values())[:1]


def _names(objects: Sequence[DocumentObject]) -> list[str]:
    """Noms de ``objects``, sans doublon, lus **avant** toute suppression (un objet supprimé ne
    se lit plus)."""
    return list(dict.fromkeys(obj.Name for obj in objects))


def _remove(doc: Document, names: Sequence[str]) -> None:
    """Supprime les objets ``names`` encore présents (une suppression peut en emporter d'autres)."""
    for name in names:
        if doc.getObject(name) is not None:
            doc.removeObject(name)


def _around(pieces: Sequence[DocumentObject]) -> tuple[list[DocumentObject], ...]:
    """Pièces usinées, profils d'arête (et usinages de la pièce seule) et assemblages qui citent
    les ``pieces`` (brutes)."""
    machined = [found for obj in pieces if (found := machined_part_of(obj)) is not None]
    users = [parent for obj in (*pieces, *machined) for parent in obj.InList]
    profiles = [obj for obj in users if is_edge_profile(obj) or is_part_machining(obj)]
    profiles += [item for obj in machined for item in (*obj.Finishes, *obj.Machinings)]
    joints = [obj for obj in users if is_joint(obj)]
    joints += [item for obj in machined for item in obj.Joints]
    return machined, profiles, joints


def _empty_std_parts(doc: Document, parts: Sequence[str], quiet: Collection[str]) -> list[str]:
    """Std Parts ``parts`` (les plus profonds d'abord) supprimés ; ce qui y reste (objet de
    l'utilisateur, source d'une pièce en bois) sort d'abord dans le conteneur du Std Part, à la
    même position. Renvoie les messages traduits (aucun pour les objets ``quiet`` : sources des
    pièces en bois supprimées)."""
    messages: list[str] = []
    for name in parts:
        part = doc.getObject(name)
        if part is None:
            continue
        rest = [obj for obj in part.Group if obj.TypeId != "App::Origin"]
        if rest:
            relocate(rest, part.getParentGeoFeatureGroup())
            params = {"part": str(part.Label)}
            told = [obj for obj in rest if obj.Name not in quiet]
            messages += [translated(_MOVED_OUT, {**params, "label": str(o.Label)}) for o in told]
        doc.removeObject(part.Name)
    return messages


def _without_source(doc: Document, name: str) -> bool:
    """Vrai si la répétition ``name`` est encore là, sans source ni copie liée (une copie restée
    liée, faute d'avoir pu être dissociée, disparaîtrait avec elle : la répétition reste)."""
    repeat = doc.getObject(name)
    return repeat is not None and not sources_of(repeat) and not copies_of(repeat)


@dataclass(frozen=True)
class _Contents:
    """Ce que supprime :func:`delete_with_contents`, par nom, lu avant toute suppression, dans
    l'ordre de suppression (ceux qui dépendent des autres d'abord)."""

    names: frozenset[str]  # ensembles et pièces (brutes)
    profiles: list[str]  # profils d'arête et usinages de la pièce seule
    joints: list[str]
    machined: list[str]
    furnitures: list[str]  # les plus hauts d'abord : leurs pièces sont ensuite sans liaison
    pieces: list[str]
    repeats: list[str]  # répétitions d'une source supprimée (supprimées si sans source)
    sources: list[str]  # sources des pièces en bois, réaffichées
    parts: list[str]  # Std Parts, les plus profonds d'abord


def _contents(tops: Sequence[DocumentObject]) -> _Contents:
    trees = [item for top in tops for item in (top, *descendants_of(top))]
    furnitures = [obj for obj in trees if is_furniture(obj)]
    pieces = [obj for obj in trees if is_timber(obj)]  # jamais un objet d'un autre atelier
    names = frozenset(obj.Name for obj in trees)
    machined, profiles, joints = _around(pieces)
    doc = tops[0].Document
    return _Contents(
        names=names,
        profiles=_names(profiles),
        joints=_names(joints),
        machined=_names(machined),
        furnitures=_names(furnitures),
        pieces=_names(sorted(pieces, key=lambda obj: not is_copy(obj))),  # copies d'abord
        repeats=[
            obj.Name
            for obj in doc.Objects
            if is_repeat(obj) and {src.Name for src in sources_of(obj)} & names
        ],
        sources=_names([s for o in pieces if (s := getattr(o, "Source", None)) is not None]),
        parts=_names([f for obj in reversed(furnitures) if (f := std_part_of(obj)) is not None]),
    )


def _kept_copies(doc: Document, names: frozenset[str]) -> list[str]:
    """Messages traduits : copies de répétition **hors** de la suppression dont la source est
    supprimée ; elles restent, dissociées (lu avant toute modification)."""
    counts: dict[str, int] = {}
    for obj in doc.Objects:
        source = getattr(obj, "RepeatSource", None) if is_copy(obj) else None
        if source is not None and source.Name in names and obj.Name not in names:
            counts[str(source.Label)] = counts.get(str(source.Label), 0) + 1
    return [translated(_COPIES_KEPT, {"label": k, "count": str(n)}) for k, n in counts.items()]


def _prepare(tops: Sequence[DocumentObject], contents: _Contents) -> None:
    """Avant toute suppression : copies de répétition dissociées (une copie libère ses membres
    copiés), et ensemble parent d'un sous-ensemble supprimé seul relié sans lui."""
    doc = tops[0].Document
    for name in contents.furnitures:
        release_repeat_links(doc.getObject(name))
    for top in tops:
        parent = furniture_of(top)
        if parent is not None and parent.Name not in contents.names:
            detach_members([top], keep_properties=True)


def delete_with_contents(furnitures: Sequence[DocumentObject]) -> list[str]:
    """Supprime les ensembles ``furnitures`` avec tout leur contenu (voir le module). Renvoie
    les messages traduits (copies de répétition conservées, objets de l'utilisateur sortis d'un
    Std Part)."""
    tops = top_furnitures(furnitures)
    if not tops:
        return []
    doc: Document = tops[0].Document
    contents = _contents(tops)
    messages = _kept_copies(doc, contents.names)
    _prepare(tops, contents)
    remove_touching(doc, contents.names)
    _remove(doc, contents.profiles)
    joints = [found for name in contents.joints if (found := doc.getObject(name)) is not None]
    remove_joints(joints)  # pièces usinées du dehors sans assemblage comprises
    for names in (contents.machined, contents.furnitures, contents.pieces):
        _remove(doc, names)
    _remove(doc, [name for name in contents.repeats if _without_source(doc, name)])
    for name in contents.sources:
        source = doc.getObject(name)
        if source is not None and name not in contents.names:
            source.Visibility = True
    return [*messages, *_empty_std_parts(doc, contents.parts, contents.sources)]
