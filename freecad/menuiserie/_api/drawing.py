# SPDX-License-Identifier: LGPL-2.1-or-later
"""Plans cotés de la façade publique (issue #153, ADR 0053).

Module privé : importer par :mod:`freecad.menuiserie.api`, la façade publique. Exemple ::

    from freecad.menuiserie.api import DrawingOptions, make_overall_drawing

    page = make_overall_drawing(doc, [bureau])  # page TechDraw, quatre vues, cotes hors tout
    make_overall_drawing(doc, [bureau], DrawingOptions(page_format="A4", client="Dupont"))
"""

from __future__ import annotations

from collections.abc import Sequence

from freecad.menuiserie.features import drawing, drawing_exploded, drawing_parts
from freecad.menuiserie.features.drawing import DrawingOptions
from freecad.menuiserie.features.freecad_types import Document, DocumentObject

__all__ = [
    "DrawingOptions",
    "make_exploded_drawing",
    "make_overall_drawing",
    "make_part_drawings",
]


def make_overall_drawing(
    doc: Document,
    objects: Sequence[DocumentObject],
    options: DrawingOptions | None = None,
    *,
    transaction: bool = True,
) -> DocumentObject:
    """Crée ou refait le **plan de l'ensemble** de ``objects`` (ensembles, pièces, Std Part) et
    renvoie sa page, une ``TechDraw::DrawPage`` ordinaire : face, coupe verticale (A-A) et
    coupe horizontale (B-B) au milieu de l'ensemble, perspective, à la même échelle normalisée,
    cotes hors tout (largeur, profondeur, hauteur) qui suivent le modèle, gabarit de l'atelier
    (cartouche en français) et cartouche rempli (ouvrage, matériau,
    échelle, date, auteur ; client et numéro de devis facultatifs).

    ``options`` (:class:`DrawingOptions`) fixe le format (« A4 » à « A0 »), le sens, le titre, le
    client et le numéro de devis ; ce qui n'est pas donné vient de la configuration de l'atelier
    (A3 paysage par défaut) ou de la page déjà faite. Relancer la fonction sur les mêmes objets
    refait l'échelle, la mise en page et le cartouche ; une page modifiée à la main (vue ajoutée
    ou retirée) est laissée telle quelle et une nouvelle page est créée. Une seule transaction
    « Plan de l'ensemble » (``transaction=False`` : celle de l'appelant, qui la valide).
    ``ValueError`` traduite si TechDraw n'est pas disponible, s'il n'y a
    rien à dessiner ou pour un format inconnu."""
    return drawing.make_overall_drawing(doc, objects, options, transaction=transaction)


def make_part_drawings(
    doc: Document,
    objects: Sequence[DocumentObject],
    options: DrawingOptions | None = None,
    *,
    transaction: bool = True,
) -> list[DocumentObject]:
    """Crée ou refait un **plan de pièce** par pièce de bois distincte de ``objects`` (pièces,
    pièces usinées, ensembles ; tout le document si la liste est vide) et renvoie les pages.

    Chaque page dessine la pièce dans son repère (face, chant, bout, perspective), cote sa
    longueur, sa largeur et son épaisseur, et liste ses usinages (perçages, enlèvements, ajouts)
    avec leur position depuis le coin bas gauche de la face. Des pièces de même matériau, mêmes
    cotes et mêmes usinages partagent une page ; leur nombre est au cartouche. ``options`` fixe le
    format, le sens, le client et le numéro de devis (le titre est le nom de la pièce). Une page
    modifiée à la main est laissée telle quelle. Une seule transaction « Plan de pièce »
    (``transaction=False`` : celle de l'appelant, qui la
    valide). ``ValueError`` traduite si TechDraw n'est pas disponible ou s'il n'y a aucune pièce."""
    return drawing_parts.make_part_drawings(doc, objects, options, transaction=transaction)


def make_exploded_drawing(
    doc: Document,
    objects: Sequence[DocumentObject],
    options: DrawingOptions | None = None,
    *,
    transaction: bool = True,
) -> DocumentObject:
    """Crée ou refait la **vue éclatée** de ``objects`` (ensembles, pièces) et renvoie sa page :
    une perspective où chaque pièce s'écarte du centre de l'ensemble, à la plus grande échelle
    normalisée qui tient au-dessus du cartouche. La forme éclatée est un ``Part::Feature``
    masqué, photographie du modèle refaite à chaque relance. Une seule transaction « Vue
    éclatée » (``transaction=False`` : celle de l'appelant, qui la
    valide). ``ValueError`` traduite si TechDraw manque ou s'il n'y a rien à dessiner."""
    return drawing_exploded.make_exploded_drawing(doc, objects, options, transaction=transaction)
