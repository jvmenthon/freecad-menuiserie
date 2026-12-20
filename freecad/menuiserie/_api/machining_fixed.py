# SPDX-License-Identifier: LGPL-2.1-or-later
"""API des cotes fixées d'un usinage (spécification « Cotes relatives et contraintes » § 3, lot C-b
de l'issue #317, ADR 0088) : l'état « entièrement contraint » et la libération d'une cote.

Module privé : importer par :mod:`freecad.menuiserie.api`, la façade publique.
"""

from __future__ import annotations

from collections.abc import Iterable

from freecad.menuiserie._api.repeat import undoable
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining.constraint import Constraint
from freecad.menuiserie.core.machining.relative import SizeExpression
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.part_machining_fixed import (
    clear_size_expression,
    constraint_of_machining,
    release_dimensions,
    set_size_expression,
)

__all__ = [
    "clear_machining_size_expression",
    "machining_constraint",
    "release_machining_dimension",
    "set_machining_size_expression",
]

_RELEASE_TRANSACTION = QT_TRANSLATE_NOOP("Menuiserie", "Libérer une cote de l'usinage")


def machining_constraint(machining: DocumentObject) -> Constraint:
    """État de l'usinage ``machining`` (spécification « Cotes relatives et contraintes » § 3) :
    ``.fully`` (« Entièrement contraint »), ``.count`` et ``.free`` (cotes libres : ``UOffset``,
    ``ShapeLength``, ``ShapePoints[3].u``…, que la souris change encore), ``.fixed`` (cotes
    fixées : tapées, en expression, référencées ou d'un préréglage ; la souris n'y touche pas),
    ``.sketch_loose`` (esquisse du Sketcher sous-contrainte). Un usinage de script est libre sur
    toutes ses cotes ; une empreinte est toujours contrainte. Information seule : le calcul de la
    pièce n'en dépend jamais."""
    return constraint_of_machining(machining)


def release_machining_dimension(
    machining: DocumentObject, names: str | Iterable[str], *, transaction: bool = True
) -> None:
    """Libère la cote ``names`` de ``machining`` (``UOffset``, ``ShapeLength``,
    ``ShapePoints[3].u``… : le cadenas ouvert) : elle quitte ``FixedDimensions`` et la souris la
    change de nouveau. Une expression qui la pilote (dont une part en % ou en fraction) est
    retirée, la valeur du moment reste. ``ValueError`` traduite, avant toute écriture, si la cote
    suit une autre pièce : détacher la référence d'abord. Transaction « Libérer une cote de
    l'usinage » ; avec ``transaction=False``, c'est à l'appelant de l'ouvrir et de la valider."""
    wanted = [names] if isinstance(names, str) else list(names)
    with undoable(machining.Document, _RELEASE_TRANSACTION, own=transaction):
        release_dimensions(machining, wanted)


def set_machining_size_expression(
    machining: DocumentObject, expression: SizeExpression, *, transaction: bool = True
) -> None:
    """Pose l'expression de la taille calculée de ``machining`` (début et fin fixés, règle « jamais
    surcontraint » : ``Part003.Length - UOffset - 50 mm``). ``ValueError`` traduite sans pièce.
    Avec ``transaction=False``, c'est à l'appelant d'ouvrir et de valider la transaction."""
    with undoable(machining.Document, _RELEASE_TRANSACTION, own=transaction):
        set_size_expression(machining, expression)


def clear_machining_size_expression(
    machining: DocumentObject, prop: str, *, transaction: bool = True
) -> None:
    """Retire l'expression de la taille calculée ``prop`` (``ShapeLength``, ``ShapeWidth``) : la
    taille garde sa valeur du moment. Une formule de l'utilisateur n'est jamais touchée."""
    with undoable(machining.Document, _RELEASE_TRANSACTION, own=transaction):
        clear_size_expression(machining, prop)
