# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cotes en pourcentage ou en fraction d'un usinage (spécification « Cotes relatives et
contraintes » § 2, lot C-a de l'issue #317).

Module public du paquet (la façade ``__init__`` est pleine), pur. Une cote relative n'est pas un
nombre : c'est une **expression native de FreeCAD** qui suit la pièce brute (ADR 0009) ::

    UOffset = Part003.Length * 1 / 3
    UOffset = Part003.Length * 0.5 + 80 mm      (cote depuis le bord de la forme)

Ce module lit ce que l'utilisateur tape (``50 %``, ``33,3%``, ``1/3``, ``2 / 3``), construit le
texte de l'expression, le relit pour l'afficher (« 1/3 », « 50 % ») et calcule les valeurs que la
saisie change (:func:`relative_plan`) : la fraction vaut pour la cote où on l'a tapée. La cote de
la brute qui répond à l'axe u ou v de la face vient du repère de la face
(:func:`blank_dimension`), jamais d'une table de plus.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining._anchor import Anchor
from freecad.menuiserie.core.machining._errors import (
    RELATIVE_DENOMINATOR,
    RELATIVE_RANGE,
    RELATIVE_REFERENCED,
    RELATIVE_SYNTAX,
    RELATIVE_UNSUPPORTED,
    MachiningError,
    mm_text,
)
from freecad.menuiserie.core.machining._faces import Face, PartSize, face_frame
from freecad.menuiserie.core.machining._shape_anchor import side_anchor, with_anchor
from freecad.menuiserie.core.machining._shape_box import AXIS_PREFIX, ShapeBox, shape_box
from freecad.menuiserie.core.machining.constraint import FIXED_PROPERTY, merged_fixed

__all__ = [
    "BLANK_DIMENSIONS",
    "MAX_DENOMINATOR",
    "POSITION_PROPERTIES",
    "RELATIVE_REFERENCED",
    "RELATIVE_SYNTAX",
    "SIZE_PROPERTIES",
    "Relative",
    "RelativeHooks",
    "RelativePlan",
    "RelativeRead",
    "SizeExpression",
    "blank_dimension",
    "is_relative_syntax",
    "is_size_expression",
    "read_relative",
    "read_relative_expression",
    "relative_caption",
    "relative_expression",
    "relative_label",
    "relative_plan",
    "size_expression_text",
]

Values = dict[str, Any]

MAX_DENOMINATOR: Final = 100  # dénominateur d'une fraction : entier de 1 à 100
BLANK_DIMENSIONS: Final = ("Length", "Width", "Thickness")  # cotes de la brute le long de X, Y, Z
POSITION_PROPERTIES: Final = {"UOffset": 0, "VOffset": 1}  # propriété de position → axe de la face
SIZE_PROPERTIES: Final = {"ShapeLength": 0, "ShapeWidth": 1}  # propriété de taille → axe de la face
_TOLERANCE_MM: Final = 1e-3  # écart de constante en deçà duquel une cote relative reste lisible
_PERCENT: Final = re.compile(r"^(-?\d+(?:[.,]\d+)?)\s*%$")
_FRACTION: Final = re.compile(r"^(-?\d+)\s*/\s*(-?\d+)$")
_EXPRESSION: Final = re.compile(
    r"^(?P<blank>[A-Za-z_]\w*)\.(?P<dimension>Length|Width|Thickness)\s*\*\s*"
    r"(?:(?P<num>\d+)\s*/\s*(?P<den>\d+)|(?P<factor>\d+(?:\.\d+)?))"
    r"(?:\s*(?P<sign>[+-])\s*(?P<offset>\d+(?:\.\d+)?)\s*mm)?$"
)
_OF: Final = {
    "Length": QT_TRANSLATE_NOOP("Menuiserie", "de la longueur"),
    "Width": QT_TRANSLATE_NOOP("Menuiserie", "de la largeur"),
    "Thickness": QT_TRANSLATE_NOOP("Menuiserie", "de l'épaisseur"),
}
CAPTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "= {ratio} {of}{offset}")


def _decimals(value: float) -> str:
    """``value`` en décimales, sans zéros inutiles ni notation scientifique."""
    text = f"{value:.9f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


@dataclass(frozen=True)
class Relative:
    """Part (0 à 1) d'une cote de la pièce, avec la forme sous laquelle elle a été tapée : fraction
    ``a/b`` (``denominator`` non nul) ou pourcentage."""

    ratio: float
    numerator: int = 0
    denominator: int = 0  # 0 : tapé en pourcentage

    @property
    def text(self) -> str:
        """Écriture de l'utilisateur : « 1/3 » ou « 33,3 % »."""
        if self.denominator:
            return f"{self.numerator}/{self.denominator}"
        return _decimals(self.ratio * 100).replace(".", ",") + " %"

    @property
    def factor(self) -> str:
        """Facteur de l'expression : « 1 / 3 » pour une fraction, « 0.5 » pour un pourcentage."""
        if self.denominator:
            return f"{self.numerator} / {self.denominator}"
        return _decimals(self.ratio)


def is_relative_syntax(text: str) -> bool:
    """Vrai si ``text`` s'écrit comme un pourcentage (``50 %``) ou une fraction (``1/3``), même
    refusé ensuite par :func:`read_relative` (``1/0``, ``150 %``)."""
    cleaned = text.strip()
    return bool(_PERCENT.match(cleaned) or _FRACTION.match(cleaned))


def read_relative(text: str) -> Relative | None:
    """Part tapée : ``50 %``, ``33,3%`` (pourcentage) ou ``1/3``, ``2 / 3`` (fraction d'entiers,
    dénominateur de 1 à 100). ``None`` si ``text`` n'est ni l'un ni l'autre (une longueur : ``120``,
    ``12 cm``). ``MachiningError`` si la part est refusée : hors de 0 à 100 %, dénominateur nul ou
    trop grand."""
    cleaned = text.strip()
    percent = _PERCENT.match(cleaned)
    if percent is not None:
        value = round(float(percent.group(1).replace(",", ".")) / 100, 9)
        _check_ratio(value)
        return Relative(value)
    fraction = _FRACTION.match(cleaned)
    if fraction is None:
        return None
    numerator, denominator = int(fraction.group(1)), int(fraction.group(2))
    if not 1 <= denominator <= MAX_DENOMINATOR:
        raise MachiningError(RELATIVE_DENOMINATOR, {"maximum": str(MAX_DENOMINATOR)})
    _check_ratio(numerator / denominator)
    return Relative(numerator / denominator, numerator, denominator)


def _check_ratio(ratio: float) -> None:
    if not 0.0 <= ratio <= 1.0:
        raise MachiningError(RELATIVE_RANGE, {})


def blank_dimension(face: Face | str, axis: int) -> str:
    """Cote de la brute (``Length``, ``Width`` ou ``Thickness``) le long de l'axe ``axis`` (0 : u,
    1 : v) de ``face``, d'après le repère de la face."""
    frame = face_frame(Face(face))
    return BLANK_DIMENSIONS[frame.u if axis == 0 else frame.v]


def relative_expression(
    blank: str, dimension: str, relative: Relative, constant: float = 0.0
) -> str:
    """Texte de l'expression FreeCAD de la cote : ``<brute>.<cote> * 1 / 3``, plus ou moins une
    constante en mm. ``blank`` : ``Name`` interne de la brute (jamais son libellé)."""
    text = f"{blank}.{dimension} * {relative.factor}"
    if abs(constant) > _TOLERANCE_MM / 10:
        text += f" {'+' if constant > 0 else '-'} {mm_text(abs(constant))} mm"
    return text


@dataclass(frozen=True)
class RelativeRead:
    """Expression relue : part, cote de la brute et constante en mm (0 sans suffixe)."""

    relative: Relative
    dimension: str
    constant: float = 0.0


def read_relative_expression(text: str, blank: str) -> RelativeRead | None:
    """Relit l'expression ``text`` de la cote sur la brute ``blank`` (son ``Name``) ; ``None`` si
    elle n'a pas la forme ``<brute>.<cote> * a / b`` ou ``* x`` (+ ou - ``n mm``) ou si sa part
    sort de 0 à 1 : elle s'affiche alors en mm avec l'icône ƒx."""
    found = _EXPRESSION.match(text.strip())
    if found is None or found.group("blank") != blank:
        return None
    if found.group("den") is not None:
        numerator, denominator = int(found.group("num")), int(found.group("den"))
        if not 1 <= denominator <= MAX_DENOMINATOR or numerator > denominator:
            return None
        relative = Relative(numerator / denominator, numerator, denominator)
    else:
        ratio = float(found.group("factor"))
        if ratio > 1.0:
            return None
        relative = Relative(ratio)
    constant = float(found.group("offset") or 0.0) * (-1 if found.group("sign") == "-" else 1)
    return RelativeRead(relative, found.group("dimension"), constant)


def relative_caption(read: RelativeRead) -> tuple[str, dict[str, str]]:
    """Gabarit (à traduire) et paramètres de la légende « = 1/3 de la longueur + 80 mm » ; le
    paramètre ``of`` est lui-même un gabarit à traduire."""
    constant = ""
    if abs(read.constant) > _TOLERANCE_MM:
        constant = f" {'+' if read.constant > 0 else '-'} {mm_text(abs(read.constant))} mm"
    return CAPTION, {"ratio": read.relative.text, "of": _OF[read.dimension], "offset": constant}


def relative_label(read: RelativeRead | None, expected: float) -> str:
    """Texte à écrire sur l'étiquette 3D d'une cote relative (« 1/3 »), vide s'il faut afficher
    des mm : pas d'expression relative, ou constante ≠ ``expected`` (la forme a changé de taille
    depuis la saisie : le centre garde sa place, la fraction ne dit plus ce que l'étiquette
    mesure)."""
    if read is None or abs(read.constant - expected) > _TOLERANCE_MM:
        return ""
    return read.relative.text


def _fixed(values: Values, prop: str) -> Values:
    """``FixedDimensions`` avec ``prop`` : une part tapée fixe la cote (lot C-b)."""
    return {FIXED_PROPERTY: merged_fixed(values.get(FIXED_PROPERTY, ()), [prop])}


@dataclass(frozen=True)
class RelativePlan:
    """Ce que change une saisie relative : ``values`` (valeurs numériques du moment) et
    l'expression à poser sur ``prop`` (cote de la brute, part et constante)."""

    values: Values
    prop: str
    dimension: str
    relative: Relative
    constant: float = 0.0


def relative_plan(
    values: Values,
    size: PartSize,
    prop: str,
    relative: Relative,
    at_end: bool | None = None,
    from_center: bool = True,
) -> RelativePlan:
    """Plan de la cote ``prop`` (``UOffset``, ``VOffset``, ``ShapeLength``, ``ShapeWidth``) tapée
    en ``relative`` sur la pièce de cotes ``size``. ``MachiningError`` pour toute autre cote
    (diamètre, rayon, angle, profondeur…), une taille de forme qui ne se règle pas par longueur et
    largeur, ou une série répartie entre ses marges.

    Position : ``at_end`` ``None`` (champ du panneau) garde la référence (« du milieu » passe à
    « du début »), sinon la cote est mesurée depuis la fin (``True``) ou le début ; la part vaut
    pour la cote telle qu'elle est affichée. Étiquette de la vue 3D depuis le bord
    (``from_center`` faux) : le bord de la forme du côté de la cote devient le point posé
    (``ShapeAnchor``) et le décalage est la part telle quelle, sans constante (retour de jv du
    2026-12-18) ; depuis le centre, le centre redevient le point posé."""
    axis = POSITION_PROPERTIES.get(prop, SIZE_PROPERTIES.get(prop))
    if axis is None:
        raise MachiningError(RELATIVE_UNSUPPORTED, {})
    face = str(values["Face"])
    extent = face_frame(Face(face)).extent(size)[axis]
    box = shape_box(values, size)
    dimension = blank_dimension(face, axis)
    if prop in SIZE_PROPERTIES:
        if box is None or not box.sizes or box.sizes[axis] != prop:
            raise MachiningError(RELATIVE_UNSUPPORTED, {})
        new = {**values, prop: round(extent * relative.ratio, 6), **_fixed(values, prop)}
        return RelativePlan(new, prop, dimension, relative)
    if box is not None and box.spread(axis):
        raise MachiningError(RELATIVE_UNSUPPORTED, {})
    constant = 0.0
    if box is not None and at_end is not None:
        values, constant = _edge(values, box, axis, at_end, from_center)
    reference = Anchor(values[f"{AXIS_PREFIX[axis]}Reference"])
    if at_end is not None:
        reference = Anchor.END if at_end else Anchor.START
    elif reference is Anchor.CENTER:
        reference = Anchor.START  # une fraction depuis le milieu n'a pas de sens pour un menuisier
    new = {
        **values,
        f"{AXIS_PREFIX[axis]}Reference": reference.value,
        prop: round(extent * relative.ratio + constant, 6),
        **_fixed(values, prop),
    }
    return RelativePlan(new, prop, dimension, relative, round(constant, 6))


def _edge(
    values: Values, box: ShapeBox, axis: int, at_end: bool, from_center: bool
) -> tuple[Values, float]:
    """``values`` dont le point posé est le bord (ou le centre) de la forme mesuré par la cote, et
    la constante de l'expression : 0, la cote vaut alors le décalage stocké. Sans nouvel ancrage
    (perçage, forme tournée), l'écart du point posé à ce point reste en constante."""
    anchor = side_anchor(values, axis, at_end, from_center)
    if anchor is not None:
        return with_anchor(values, anchor), 0.0
    reach = box.reach(axis, at_end, from_center)
    return values, reach if at_end else -reach


@dataclass(frozen=True)
class SizeExpression:
    """Taille calculée d'une forme dont le début et la fin sont fixés (règle « jamais
    surcontraint », :mod:`.axis_rule`) : ``prop`` (``ShapeLength``) vaut la cote ``dimension`` de la
    brute moins le début (``start`` : la propriété de position, ``UOffset``) moins la fin ``end``
    (des mm, ou une part de la brute avec sa constante ``end_constant``)."""

    prop: str
    dimension: str
    start: str
    end: float | Relative
    end_constant: float = 0.0


def size_expression_text(blank: str, expression: SizeExpression) -> str:
    """Texte de l'expression FreeCAD de ``expression`` sur la brute ``blank`` (son ``Name``) :
    ``Part003.Length - UOffset - 50 mm``, ou ``… - (Part003.Length * 1 / 3)`` pour une part."""
    text = f"{blank}.{expression.dimension} - {expression.start}"
    end = expression.end
    if isinstance(end, Relative):
        part = relative_expression(blank, expression.dimension, end, expression.end_constant)
        return f"{text} - ({part})"
    return f"{text} - {mm_text(end)} mm"


_SIZE_EXPRESSION: Final = re.compile(
    r"^[A-Za-z_]\w*\.(?:Length|Width|Thickness) - [UV]Offset - .+$"
)


def is_size_expression(text: str) -> bool:
    """Vrai si ``text`` est l'expression d'une taille calculée (:func:`size_expression_text`) : une
    formule de l'utilisateur d'une autre forme n'est jamais retirée par la libération d'une cote."""
    return _SIZE_EXPRESSION.match(text.strip()) is not None


def _no_relative(_prop: str) -> RelativeRead | None:
    return None


def _allowed(_prop: str) -> str:
    return ""


def _no_write(_prop: str, _plan: RelativePlan | None) -> None:
    return None


def _no_write_size(_expression: SizeExpression | None, _prop: str) -> None:
    return None


@dataclass
class RelativeHooks:
    """Liens du contrôleur de la forme avec les cotes relatives du document (le contrôleur est
    pur, le document ne l'est pas) : ``read`` rend l'expression relative d'une propriété (``None``
    s'il n'y en a pas), ``refusal`` le message qui refuse une saisie relative (vide : permise ;
    cote qui suit une autre pièce), ``write`` pose l'expression d'un plan (ou retire celle de la
    propriété si le plan est ``None``), ``write_size`` pose l'expression de la taille calculée
    (``None`` : la retire de la propriété donnée en second). Rien par défaut."""

    read: Callable[[str], RelativeRead | None] = _no_relative
    refusal: Callable[[str], str] = _allowed
    write: Callable[[str, RelativePlan | None], None] = _no_write
    write_size: Callable[[SizeExpression | None, str], None] = _no_write_size
