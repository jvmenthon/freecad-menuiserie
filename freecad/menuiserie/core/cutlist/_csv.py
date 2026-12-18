# SPDX-License-Identifier: LGPL-2.1-or-later
"""Export CSV de la liste de débit : dialectes, nombres affichés, neutralisation (J2b, C7' et C8).

Module privé : la façade ``core.cutlist`` ré-exporte l'API publique. ``core/`` ne traduit pas :
les libellés sont des gabarits marqués pour ``lupdate`` que ``features/`` traduit en passant sa
fonction ``translate`` ; l'écriture du fichier (``dialect.encoding``) est aussi à ``features/``.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

from freecad.menuiserie.core.cutlist._build import CutList
from freecad.menuiserie.core.cutlist._model import (
    BevelCut,
    CutLine,
    Hardware,
    HardwareKind,
    MaterialTotal,
)
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import ToolingKind
from freecad.menuiserie.core.part_model import Dimensions, GrainDirection

Translate = Callable[[str], str]

DIMENSION_DECIMALS: Final = 1
VOLUME_DECIMALS: Final = 4
AREA_DECIMALS: Final = 3
MASS_DECIMALS: Final = 2
# Un tableur interprète une cellule qui commence par l'un de ces caractères comme une formule.
_FORMULA_STARTS: Final = ("=", "+", "-", "@", "\t", "\r")


@dataclass(frozen=True)
class CsvDialect:
    """Convention d'un fichier CSV : séparateur, séparateur décimal, encodage, fin de ligne."""

    delimiter: str
    decimal_separator: str
    encoding: str
    line_terminator: str


# Défaut (C7', Q4 = b) : « , », point décimal, UTF-8 avec BOM, CRLF.
INTERNATIONAL_CSV: Final = CsvDialect(",", ".", "utf-8-sig", "\r\n")
# Excel et LibreOffice en français : « ; », virgule décimale, UTF-8 avec BOM, CRLF.
FRENCH_CSV: Final = CsvDialect(";", ",", "utf-8-sig", "\r\n")


LINE_HEADERS: Final = (
    QT_TRANSLATE_NOOP("Menuiserie", "Repère"),
    QT_TRANSLATE_NOOP("Menuiserie", "Qté"),
    QT_TRANSLATE_NOOP("Menuiserie", "Longueur finie (mm)"),
    QT_TRANSLATE_NOOP("Menuiserie", "Largeur finie (mm)"),
    QT_TRANSLATE_NOOP("Menuiserie", "Épaisseur finie (mm)"),
    QT_TRANSLATE_NOOP("Menuiserie", "Longueur de débit (mm)"),
    QT_TRANSLATE_NOOP("Menuiserie", "Largeur de débit (mm)"),
    QT_TRANSLATE_NOOP("Menuiserie", "Épaisseur de débit (mm)"),
    QT_TRANSLATE_NOOP("Menuiserie", "Matériau"),
    QT_TRANSLATE_NOOP("Menuiserie", "Fil"),
    QT_TRANSLATE_NOOP("Menuiserie", "Ensemble"),
    QT_TRANSLATE_NOOP("Menuiserie", "Volume de débit (m³)"),
    QT_TRANSLATE_NOOP("Menuiserie", "Masse (kg)"),
    QT_TRANSLATE_NOOP("Menuiserie", "Surface (m²)"),
    QT_TRANSLATE_NOOP("Menuiserie", "Remarque"),
)
TOTALS_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Totaux par matériau et épaisseur")
TOTALS_HEADERS: Final = (
    QT_TRANSLATE_NOOP("Menuiserie", "Matériau"),
    QT_TRANSLATE_NOOP("Menuiserie", "Épaisseur de débit (mm)"),
    QT_TRANSLATE_NOOP("Menuiserie", "Qté"),
    QT_TRANSLATE_NOOP("Menuiserie", "Volume de débit (m³)"),
    QT_TRANSLATE_NOOP("Menuiserie", "Masse (kg)"),
    QT_TRANSLATE_NOOP("Menuiserie", "Surface (m²)"),
)
GRAND_TOTAL: Final = QT_TRANSLATE_NOOP("Menuiserie", "Total général")
HARDWARE_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Fournitures")
HARDWARE_HEADERS: Final = (
    QT_TRANSLATE_NOOP("Menuiserie", "Fourniture"),
    QT_TRANSLATE_NOOP("Menuiserie", "Diamètre ou épaisseur (mm)"),
    QT_TRANSLATE_NOOP("Menuiserie", "Longueur (mm)"),
    QT_TRANSLATE_NOOP("Menuiserie", "Qté"),
)
GRAIN_LABELS: Final[Mapping[GrainDirection, str]] = MappingProxyType(
    {
        GrainDirection.LENGTH: QT_TRANSLATE_NOOP("Menuiserie", "Longueur"),
        GrainDirection.WIDTH: QT_TRANSLATE_NOOP("Menuiserie", "Largeur"),
        GrainDirection.NONE: QT_TRANSLATE_NOOP("Menuiserie", "Sans fil"),
    }
)
HARDWARE_LABELS: Final[Mapping[HardwareKind, str]] = MappingProxyType(
    {
        HardwareKind.DOWEL: QT_TRANSLATE_NOOP("Menuiserie", "Tourillon"),
        HardwareKind.LOOSE_TENON: QT_TRANSLATE_NOOP("Menuiserie", "Faux tenon"),
        HardwareKind.BISCUIT: QT_TRANSLATE_NOOP("Menuiserie", "Biscuit"),
        HardwareKind.FOOT: QT_TRANSLATE_NOOP("Menuiserie", "Pied de caisson"),
        HardwareKind.SHELF_PIN: QT_TRANSLATE_NOOP("Menuiserie", "Taquet de tablette"),
        HardwareKind.DRAWER_SLIDE: QT_TRANSLATE_NOOP("Menuiserie", "Coulisse de tiroir"),
    }
)
HARDWARE_WIDTH: Final = QT_TRANSLATE_NOOP("Menuiserie", "{label} (largeur {width} mm)")
HARDWARE_MATERIAL: Final = QT_TRANSLATE_NOOP("Menuiserie", "{label} ({material})")
HARDWARE_MATERIALS_LABELS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "plastic": QT_TRANSLATE_NOOP("Menuiserie", "plastique"),
        "wood": QT_TRANSLATE_NOOP("Menuiserie", "bois"),
    }
)
ADDITIONS_REMARK: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Ajouts compris (L / l / e) : {length} / {width} / {thickness} mm"
)
SIMPLE_BEVEL_REMARK: Final = QT_TRANSLATE_NOOP("Menuiserie", "bout biais {cut_angle}°")
COMPOUND_BEVEL_REMARK: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "coupe composée {cut_angle}° / lame {blade_tilt}°"
)
SHAPE_REMARK: Final = QT_TRANSLATE_NOOP("Menuiserie", "forme (cotes = encombrement)")
MACHININGS_REMARK: Final = QT_TRANSLATE_NOOP("Menuiserie", "usinages : {summary}")
# Genre d'usinage → mot au singulier et au pluriel (textes à traduire), dans l'ordre du résumé.
MACHINING_WORDS: Final[Mapping[ToolingKind, tuple[str, str]]] = MappingProxyType(
    {
        ToolingKind.HOLE: (
            QT_TRANSLATE_NOOP("Menuiserie", "trou"),
            QT_TRANSLATE_NOOP("Menuiserie", "trous"),
        ),
        ToolingKind.OPENING: (
            QT_TRANSLATE_NOOP("Menuiserie", "lumière"),
            QT_TRANSLATE_NOOP("Menuiserie", "lumières"),
        ),
        ToolingKind.EDGE_CUT: (
            QT_TRANSLATE_NOOP("Menuiserie", "découpe de bord"),
            QT_TRANSLATE_NOOP("Menuiserie", "découpes de bord"),
        ),
        ToolingKind.NOTCH: (
            QT_TRANSLATE_NOOP("Menuiserie", "encoche"),
            QT_TRANSLATE_NOOP("Menuiserie", "encoches"),
        ),
        ToolingKind.GROOVE: (
            QT_TRANSLATE_NOOP("Menuiserie", "rainure"),
            QT_TRANSLATE_NOOP("Menuiserie", "rainures"),
        ),
        ToolingKind.CORNER: (
            QT_TRANSLATE_NOOP("Menuiserie", "coin traité"),
            QT_TRANSLATE_NOOP("Menuiserie", "coins traités"),
        ),
        ToolingKind.FOOTPRINT: (
            QT_TRANSLATE_NOOP("Menuiserie", "empreinte"),
            QT_TRANSLATE_NOOP("Menuiserie", "empreintes"),
        ),
        ToolingKind.SKETCH: (
            QT_TRANSLATE_NOOP("Menuiserie", "découpe par esquisse"),
            QT_TRANSLATE_NOOP("Menuiserie", "découpes par esquisse"),
        ),
        ToolingKind.CONTOUR: (
            QT_TRANSLATE_NOOP("Menuiserie", "contour"),
            QT_TRANSLATE_NOOP("Menuiserie", "contours"),
        ),
    }
)
_REMARK_SEPARATOR: Final = " ; "


def format_number(value: float, decimals: int, dialect: CsvDialect = INTERNATIONAL_CSV) -> str:
    """Cote arrondie à ``decimals`` décimales, sans zéros inutiles (« 800 », « 22,5 »)."""
    text = f"{round(value, decimals):.{decimals}f}".rstrip("0").rstrip(".")
    return (text or "0").replace(".", dialect.decimal_separator)


def _fixed(value: float, decimals: int, dialect: CsvDialect) -> str:
    return f"{value:.{decimals}f}".replace(".", dialect.decimal_separator)


def neutralize_formula(text: str) -> str:
    """Texte préfixé d'une apostrophe s'il commencerait une formule de tableur (C7)."""
    return f"'{text}" if text.startswith(_FORMULA_STARTS) else text


def additions_remark(
    line: CutLine, translate: Translate, dialect: CsvDialect = INTERNATIONAL_CSV
) -> str:
    """Remarque d'une ligne dont le débit compte des ajouts d'assemblage, sinon texte vide."""
    additions = line.additions
    if not (additions.length or additions.width or additions.thickness):
        return ""
    params = {
        name: "+" + format_number(value, DIMENSION_DECIMALS, dialect)
        for name, value in (
            ("length", additions.length),
            ("width", additions.width),
            ("thickness", additions.thickness),
        )
    }
    return translate(ADDITIONS_REMARK).format_map(params)


def bevel_remark(bevel: BevelCut, translate: Translate, dialect: CsvDialect) -> str:
    """Mention de la coupe d'un bout biais : angle de coupe seul, ou coupe composée avec
    l'inclinaison de lame (réglages de la scie, au dixième de degré)."""
    template = COMPOUND_BEVEL_REMARK if bevel.blade_tilt > 0 else SIMPLE_BEVEL_REMARK
    params = {
        "cut_angle": format_number(bevel.cut_angle, 1, dialect),
        "blade_tilt": format_number(bevel.blade_tilt, 1, dialect),
    }
    return translate(template).format_map(params)


def machinings_remark(line: CutLine, translate: Translate) -> str:
    """Résumé des usinages de la pièce (« usinages : 8 trous, 1 lumière »), texte vide sans
    usinage. Les genres sont dans l'ordre de ``ToolingKind``, un genre une seule fois."""
    totals: dict[ToolingKind, int] = {}
    for item in line.machinings:
        totals[item.kind] = totals.get(item.kind, 0) + item.count
    words = [
        f"{totals[kind]} {translate(MACHINING_WORDS[kind][0 if totals[kind] == 1 else 1])}"
        for kind in ToolingKind
        if kind in totals
    ]
    if not words:
        return ""
    return translate(MACHININGS_REMARK).format_map({"summary": ", ".join(words)})


def line_remark(
    line: CutLine, translate: Translate, dialect: CsvDialect = INTERNATIONAL_CSV
) -> str:
    """Colonne « Remarque » d'une ligne : « forme » pour une pièce en bois (cotes = encombrement),
    les coupes en biais, le résumé des usinages, puis les ajouts d'assemblage s'il y en a ;
    texte vide sinon."""
    parts = [translate(SHAPE_REMARK)] if line.shape is not None else []
    parts.extend(bevel_remark(bevel, translate, dialect) for bevel in line.bevels)
    parts.append(machinings_remark(line, translate))
    parts.append(additions_remark(line, translate, dialect))
    return _REMARK_SEPARATOR.join(part for part in parts if part)


def _line_row(line: CutLine, translate: Translate, dialect: CsvDialect) -> list[str]:
    sizes = (*_sizes(line.finished), *_sizes(line.rough))
    return [
        line.display_mark,
        str(line.quantity),
        *(format_number(size, DIMENSION_DECIMALS, dialect) for size in sizes),
        line.material_name,
        translate(GRAIN_LABELS[line.grain]),
        ", ".join(line.furniture),
        _fixed(line.volume_m3(rough=True), VOLUME_DECIMALS, dialect),
        _fixed(line.mass_kg(rough=True), MASS_DECIMALS, dialect),
        _fixed(line.area_m2(), AREA_DECIMALS, dialect),
        line_remark(line, translate, dialect),
    ]


def _sizes(dimensions: Dimensions) -> tuple[float, float, float]:
    return dimensions.length, dimensions.width, dimensions.thickness


def _total_row(total: MaterialTotal, dialect: CsvDialect) -> list[str]:
    return [
        total.material_name,
        format_number(total.thickness, DIMENSION_DECIMALS, dialect),
        str(total.quantity),
        _fixed(total.volume_m3, VOLUME_DECIMALS, dialect),
        _fixed(total.mass_kg, MASS_DECIMALS, dialect),
        _fixed(total.area_m2, AREA_DECIMALS, dialect),
    ]


def _hardware_row(item: Hardware, translate: Translate, dialect: CsvDialect) -> list[str]:
    label = translate(HARDWARE_LABELS[item.kind])
    if item.width:
        width = format_number(item.width, DIMENSION_DECIMALS, dialect)
        label = translate(HARDWARE_WIDTH).format(label=label, width=width)
    if item.material:
        material = translate(HARDWARE_MATERIALS_LABELS[item.material])
        label = translate(HARDWARE_MATERIAL).format(label=label, material=material)
    return [
        label,
        format_number(item.diameter, DIMENSION_DECIMALS, dialect),
        format_number(item.length, DIMENSION_DECIMALS, dialect),
        str(item.quantity),
    ]


@dataclass(frozen=True)
class TableSection:
    """Bloc du tableau (lignes, totaux, fournitures) : titre (vide pour le premier bloc),
    en-tête, lignes de cellules déjà formatées et colonnes de texte (les autres sont des
    nombres, formatés selon le dialecte)."""

    title: str
    header: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    text_columns: frozenset[int]


# Repère, matériau, fil, ensemble et remarque ; les autres colonnes sont des nombres.
_LINE_TEXT_COLUMNS: Final = frozenset({0, 8, 9, 10, 14})


def table_sections(
    cut_list: CutList, translate: Translate, dialect: CsvDialect = INTERNATIONAL_CSV
) -> tuple[TableSection, ...]:
    """Blocs du tableau : lignes, puis (s'il y a des lignes) totaux avec le total général, puis
    fournitures. Commun au CSV et à la feuille de calcul (J2c)."""
    lines = tuple(tuple(_line_row(line, translate, dialect)) for line in cut_list.lines)
    sections = [TableSection("", _translated(LINE_HEADERS, translate), lines, _LINE_TEXT_COLUMNS)]
    if cut_list.lines:
        mass = _fixed(cut_list.total_mass_kg, MASS_DECIMALS, dialect)
        rows = tuple(tuple(_total_row(total, dialect)) for total in cut_list.totals)
        rows += ((translate(GRAND_TOTAL), "", "", "", mass, ""),)
        header = _translated(TOTALS_HEADERS, translate)
        sections.append(TableSection(translate(TOTALS_TITLE), header, rows, frozenset({0})))
    if cut_list.hardware:
        rows = tuple(tuple(_hardware_row(item, translate, dialect)) for item in cut_list.hardware)
        header = _translated(HARDWARE_HEADERS, translate)
        sections.append(TableSection(translate(HARDWARE_TITLE), header, rows, frozenset({0})))
    return tuple(sections)


def _translated(headers: Sequence[str], translate: Translate) -> tuple[str, ...]:
    return tuple(translate(header) for header in headers)


def _rows(cut_list: CutList, translate: Translate, dialect: CsvDialect) -> list[Sequence[str]]:
    rows: list[Sequence[str]] = []
    for section in table_sections(cut_list, translate, dialect):
        if rows:
            rows.append([])
        if section.title:
            rows.append([section.title])
        rows.append(section.header)
        rows.extend(section.rows)
    return rows


def to_csv(
    cut_list: CutList, dialect: CsvDialect = INTERNATIONAL_CSV, translate: Translate = str
) -> str:
    """Texte CSV : en-tête, une ligne par groupe, puis totaux et fournitures séparés par une
    ligne vide. Les textes qui commenceraient une formule sont neutralisés (C7). Le fichier est
    écrit par l'appelant avec ``dialect.encoding`` et sans conversion de fin de ligne."""
    buffer = io.StringIO(newline="")
    # Chaque cellule passe par neutralize_formula (C7, testé) ; defusedcsv serait une dépendance
    # de plus (ADR 0007) pour la même protection.
    # nosemgrep: python.lang.security.use-defusedcsv
    writer = csv.writer(buffer, delimiter=dialect.delimiter, lineterminator=dialect.line_terminator)
    for row in _rows(cut_list, translate, dialect):
        writer.writerow(neutralize_formula(cell) for cell in row)
    return buffer.getvalue()
