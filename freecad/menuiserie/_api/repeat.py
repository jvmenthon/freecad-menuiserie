# SPDX-License-Identifier: LGPL-2.1-or-later
"""Répétition de pièces de la façade publique (R-b1, ADR 0043).

Module privé : importer par :mod:`freecad.menuiserie.api`, la façade publique.

Répétition en grille X x Y x Z (ADR 0045) : un seul mode de saisie, une ligne par axe ; le nombre
d'un axe est celui de ses éléments, original compris (1 : axe inactif) ::

    from freecad.menuiserie.api import AxisRepeat, RepeatAxis, RepeatParams, make_repeat

    grille = RepeatParams(
        grid=(AxisRepeat(RepeatAxis.X, 4, 100.0), AxisRepeat(RepeatAxis.Y, 3, 150.0))
    )
    make_repeat([barreau], grille)  # 4 x 3 = 11 copies en plus de l'original

Répétition jusqu'à une butée (ADR 0047) : en « nombre sur une longueur » ou « pas sur une
longueur », la longueur de l'axe est la distance à une face (``Stop(piece, "Face3")``), un sommet
(``"Vertex2"``) ou une pièce entière (``Stop(piece)``) ; elle suit la butée. ``deduct_thickness``
faux : la dernière copie commence à la butée au lieu de s'y arrêter ::

    from freecad.menuiserie.api import SpacingMode, Stop

    params = RepeatParams(
        spacing=SpacingMode.COUNT_ON_SPAN, grid=(AxisRepeat(RepeatAxis.X, 5, span=1.0),)
    )
    make_repeat([barreau], params, stops={RepeatAxis.X: Stop(montant, "Face3")})
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Final

from freecad.menuiserie._api._views import attach
from freecad.menuiserie._api.joints import show_joint
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.repeat import RepeatParams
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features import (
    repeat,
    repeat_copies,
    repeat_joints,
    repeat_stop,
)
from freecad.menuiserie.features.freecad_types import Document, DocumentObject
from freecad.menuiserie.features.furniture import is_furniture
from freecad.menuiserie.features.furniture_bindings import report
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.repeat_dissociate import dissociate_repeat
from freecad.menuiserie.features.repeat_stop_raw import raw_stops
from freecad.menuiserie.features.shaped_part import is_shaped_part
from freecad.menuiserie.features.transactions import in_transaction

__all__ = ["dissociate", "edit_repeat", "make_repeat", "repeat_of"]

_MAKE_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Répéter")
_EDIT_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Modifier la répétition")
_DISSOCIATE_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Dissocier la répétition")
_NOT_A_REPEAT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "« {label} » n'est ni une répétition ni une copie liée à une répétition."
)


@contextmanager
def undoable(doc: Document, title: str, *, own: bool) -> Iterator[None]:
    """Un seul bloc annulable et un seul recalcul. ``own`` : la transaction est ouverte ici,
    validée après le recalcul, ou abandonnée si une erreur survient (rien ne reste à moitié
    écrit) ; sinon elle est celle de l'appelant, qui la valide (FreeCAD ne permet pas de savoir
    si une transaction encore vide est ouverte)."""
    with in_transaction(doc, translated(title), own=own):
        yield
        doc.recompute()


def _show(created: repeat_copies.Created) -> None:
    """ViewProviders des copies et des assemblages créés, quand l'interface est chargée."""
    for copy in created.copies:
        if is_furniture(copy):
            attach(copy, "furniture", "ViewProviderFurniture")
        elif is_shaped_part(copy):
            attach(copy, "shaped_part", "ViewProviderShapedPart")
        else:
            attach(copy, "wood_part", "ViewProviderWoodPart")
    for joint in created.joints:
        show_joint(joint)
    report(created.notices)


def make_repeat(
    objects: Sequence[DocumentObject],
    params: RepeatParams,
    *,
    transaction: bool = True,
    stops: repeat_stop.Stops | None = None,
) -> DocumentObject:
    """Répète les pièces de bois, les pièces en bois et les ensembles ``objects`` selon ``params``
    (:class:`RepeatParams`, mm) et renvoie la répétition (objet de cotes sans forme, nom interne
    ``Repeat``).

    Chaque source reçoit ``Count`` copies, au même pas, qui sont de vraies pièces de bois
    liées à la source par expressions natives : cotes, matériau, sens du fil et surcotes sont
    ceux de la source, le placement suit la source plus ``k`` pas sur l'axe. Modifier la source
    ou ``Step`` déplace ou redimensionne donc les copies au recalcul. Libellé d'une copie :
    « {libellé de la source} {k+1} ».

    Source membre d'un ensemble : ses copies le sont aussi, avec les mêmes options (mode,
    « fixe », verrou) ; une copie liée suit sa source et ne reçoit pas les liaisons de
    l'ensemble, mais compte comme membre pour ses voisines. ``params.follow_resize`` : le pas
    suit la cote de l'ensemble (``ValueError`` traduite si une source n'est dans aucun ensemble).

    Source = ensemble (ou sous-ensemble) : chaque copie est un nouvel ensemble, sous-ensemble du
    même parent s'il y en a un, dont ``Width``, ``Depth``, ``Height`` et ``Origin`` suivent la
    source, avec une copie de chaque membre (récursivement) rangée dedans avec ses options. Les
    cotes d'un membre que l'ensemble de la source pilote viennent des liaisons de l'ensemble
    copie, les autres suivent le membre source. Assemblages internes (cas A) et vers une pièce
    extérieure (cas B) recopiés selon ``copy_joints``. Une sélection peut mêler pièces et
    ensembles ; une pièce n'est pas répétée en même temps que son ensemble.

    Source = pièce en bois à forme libre (ADR 0050) : la copie est une pièce en bois qui lie le même
    corps ; repère, épaisseur de profil, matériau, fil et surcotes suivent la source par expression,
    les cotes d'encombrement sont recalculées depuis le corps (jamais liées).

    ``stops`` (ADR 0047) : butée (:class:`Stop`) de chaque axe ; dans les modes « sur une
    longueur », la longueur de l'axe est alors la distance à la butée (``AxisRepeat.span`` ou
    ``RepeatParams.span`` : une valeur positive de départ, remplacée), et elle **suit** la butée.

    Un seul bloc annulable, un seul recalcul. Refus traduits avant toute création : ``TypeError``
    (autre chose qu'une pièce de bois, une pièce en bois ou un ensemble de telles pièces),
    ``ValueError`` (aucune pièce, copie déjà liée, pièce répétée avec son ensemble, longueur trop
    courte, trop de copies…), ``KeyError`` (matériau inconnu). ``transaction=False`` : l'appelant
    a ouvert la sienne (commande de l'interface) et la valide ; sinon elle est ouverte et validée
    ici."""
    sources = repeat_copies.checked_sources(objects, one_container=False)
    stops = raw_stops(stops) or {}  # jamais une pièce usinée : cycle avec les assemblages
    params = repeat_stop.bounded_params(sources, params, stops)
    repeat_copies.resolve_for(sources, params)
    container = repeat_copies.common_container(sources)
    doc = sources[0].Document
    with undoable(doc, _MAKE_TRANSACTION, own=transaction):
        obj = repeat.create_repeat(doc, sources, container)
        _show_repeat(obj)
        _show(repeat_copies.apply_repeat(obj, params, stops))
    return obj


def _show_repeat(obj: DocumentObject) -> None:
    """ViewProvider de la répétition (icône, double-clic), quand l'interface est chargée."""
    attach(obj, "repeat", "ViewProviderRepeat")


def _checked_repeat(obj: DocumentObject) -> DocumentObject:
    found = repeat.repeat_of(obj)
    if found is None:
        raise TypeError(translated(_NOT_A_REPEAT, {"label": quoted_value(obj.Label)}))
    return found


def edit_repeat(
    obj: DocumentObject,
    params: RepeatParams,
    *,
    transaction: bool = True,
    stops: repeat_stop.Stops | None = None,
) -> None:
    """Change le réglage de la répétition ``obj`` (ou d'une de ses copies) : ajoute les copies qui
    manquent (rangs à la suite de l'ancien nombre), supprime les dernières si le nombre baisse
    (avec leur pièce usinée et leurs assemblages), réécrit le pas et les expressions, bascule
    ``FollowResize`` (le pas devient, ou cesse d'être, une expression sur la cote de l'ensemble).
    Même transaction (``transaction``), même recalcul et mêmes refus que :func:`make_repeat` ;
    rien n'est modifié si le réglage est refusé. ``stops`` : butées de chaque axe (voir
    :func:`make_repeat`) ; ``None`` garde celles de la répétition (retirées si le mode n'a plus de
    longueur), un dictionnaire vide les retire. ``transaction`` vrai : après le recalcul, les
    assemblages posés à la main sur une copie devenus impossibles sont signalés dans la vue rapport
    (le panneau, lui, les affiche sous le réglage)."""
    found = _checked_repeat(obj)
    sources = repeat.sources_of(found)
    kept = repeat_stop.kept_stops(found, params, raw_stops(stops))
    params = repeat_stop.bounded_params(sources, params, kept, found)
    repeat_copies.resolve_for(sources, params)
    with undoable(found.Document, _EDIT_TRANSACTION, own=transaction):
        _show(repeat_copies.apply_repeat(found, params, kept))
    if transaction:  # le panneau, lui, l'affiche sous le réglage
        report(filter(None, [repeat_joints.hand_joints_warning(found)]))  # après le recalcul


def dissociate(obj: DocumentObject, *, transaction: bool = True) -> None:
    """Dissocie la répétition de ``obj`` (la répétition elle-même ou l'une de ses copies liées,
    demande de jv du 2026-11-23) : toutes ses copies perdent leurs expressions et leurs
    propriétés ``Repeat``, ``RepeatSource`` et ``RepeatIndex``, gardent leurs valeurs actuelles
    et deviennent des pièces (ou des ensembles) libres, reliées à leur ensemble par les liaisons
    normales, avec leurs assemblages ; puis la répétition est supprimée. Les pièces d'origine ne
    changent pas. ``TypeError`` traduite si ``obj`` n'est ni une répétition ni une copie liée.
    Un bloc annulable, un recalcul (``transaction`` : voir :func:`make_repeat`)."""
    found = repeat.repeat_of(obj)
    if found is None:
        raise TypeError(translated(_NOT_A_REPEAT, {"label": quoted_value(obj.Label)}))
    with undoable(found.Document, _DISSOCIATE_TRANSACTION, own=transaction):
        dissociate_repeat(found)


def repeat_of(obj: DocumentObject) -> DocumentObject | None:
    """Répétition de ``obj`` : lui-même si c'est une répétition, celle dont c'est une copie liée,
    sinon ``None``."""
    return repeat.repeat_of(obj)
