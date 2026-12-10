# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réouverture d'une pièce de bois : contrôle des données relues d'un document.

Un document ``.FCStd`` est une donnée externe : sa ``Version`` et le type de chaque propriété sont
contrôlés avant la migration. Une propriété dont le type n'est pas celui du schéma est supprimée,
quelle que soit la ``Version`` (même sur un document plus récent : noms et types sont figés par
l'ADR 0003), puis recréée par la migration avec sa valeur par défaut ; elle est donc perdue à
l'enregistrement. Chaque anomalie est signalée par un avertissement traduit. Les énumérations et
le matériau (communs à la pièce de bois et à la pièce en bois) sont dans
:mod:`.wood_material_restore`.
"""

from __future__ import annotations

from freecad.menuiserie.features import schema
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.wood_part_schema import (
    MODEL_VERSION,
    NOUN,
    PROPERTIES,
)

__all__ = ["remove_mistyped_properties", "restored_version"]


def remove_mistyped_properties(obj: DocumentObject) -> list[str]:
    """Supprime chaque propriété de la pièce dont le type n'est pas celui du schéma (donnée
    externe que ni ``record_of`` ni ``onChanged`` ne sauraient lire), avec un avertissement
    citant son type et sa valeur ; renvoie leurs noms, à recréer par la migration."""
    return schema.remove_mistyped_properties(obj, PROPERTIES, NOUN)


def restored_version(obj: DocumentObject) -> int:
    """Version enregistrée de la pièce, 0 si elle est absente. D'un type inattendu, elle est
    supprimée (la migration la recrée) et vaut 0 ; plus récente que l'atelier, elle est gardée.
    Ces deux cas sont signalés par un avertissement."""
    return schema.restored_version(obj, MODEL_VERSION, NOUN)
