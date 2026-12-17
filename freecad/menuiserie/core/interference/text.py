# SPDX-License-Identifier: LGPL-2.1-or-later
"""Texte français du rapport (résumé et lignes) pour la vue rapport.

Les gabarits sont marqués pour la traduction (``core/i18n``) ; ``features/`` ou ``gui/`` passe une
fonction ``translate`` (``lambda text: translate(CONTEXT, text)``), l'identité par défaut laisse
le français d'origine. ``labels`` donne le nom affiché de chaque pièce (l'identifiant sinon).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.interference.model import GroupFinding, Nature, PairFinding
from freecad.menuiserie.core.interference.report import InterferenceReport, ReportLine

__all__ = [
    "Translate",
    "describe_line",
    "detail_text",
    "nature_text",
    "report_text",
    "summary_text",
]

Translate = Callable[[str], str]
_TIMES: Final = " \u00d7 "

NO_PROBLEM: Final = QT_TRANSLATE_NOOP("Menuiserie", "Aucun problème trouvé")
# (singulier, pluriel) du résumé, par nature ; ``{count}`` est le nombre.
_SUMMARY: Final = {
    Nature.COLLISION: (
        QT_TRANSLATE_NOOP("Menuiserie", "{count} collision"),
        QT_TRANSLATE_NOOP("Menuiserie", "{count} collisions"),
    ),
    Nature.COLLISION_DESPITE_JOINT: (
        QT_TRANSLATE_NOOP("Menuiserie", "{count} collision malgré un assemblage"),
        QT_TRANSLATE_NOOP("Menuiserie", "{count} collisions malgré un assemblage"),
    ),
    Nature.UNJOINED_CONTACT: (
        QT_TRANSLATE_NOOP("Menuiserie", "{count} contact sans assemblage"),
        QT_TRANSLATE_NOOP("Menuiserie", "{count} contacts sans assemblage"),
    ),
    Nature.NOT_HELD: (
        QT_TRANSLATE_NOOP("Menuiserie", "{count} élément non tenu"),
        QT_TRANSLATE_NOOP("Menuiserie", "{count} éléments non tenus"),
    ),
    Nature.FLOATING: (
        QT_TRANSLATE_NOOP("Menuiserie", "{count} pièce dans le vide"),
        QT_TRANSLATE_NOOP("Menuiserie", "{count} pièces dans le vide"),
    ),
}
_COLLISION: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Collision : {a} et {b}, volume commun {volume} mm³ ({size} mm)"
)
_COLLISION_JOINT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Collision malgré un assemblage : {a} et {b}, volume commun {volume} mm³ ({size} mm)",
)
_REPAIR: Final = QT_TRANSLATE_NOOP("Menuiserie", "assemblage défait, à réparer")
_CONTACT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Contact sans assemblage : {a} et {b}, surface {area} mm²"
)
_NOT_HELD: Final = QT_TRANSLATE_NOOP("Menuiserie", "Non tenu : {parts}")
_FLOATING: Final = QT_TRANSLATE_NOOP("Menuiserie", "Pièce dans le vide : {part}")
_NEAREST: Final = QT_TRANSLATE_NOOP("Menuiserie", "à {distance} mm de {other}")
_NEARABLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "rapprochable")
# Libellés de la colonne « Nature » du tableau (maquette B).
_NATURE: Final = {
    Nature.COLLISION: QT_TRANSLATE_NOOP("Menuiserie", "Collision"),
    Nature.COLLISION_DESPITE_JOINT: QT_TRANSLATE_NOOP(
        "Menuiserie", "Collision malgré un assemblage"
    ),
    Nature.UNJOINED_CONTACT: QT_TRANSLATE_NOOP("Menuiserie", "Contact sans assemblage"),
    Nature.NOT_HELD: QT_TRANSLATE_NOOP("Menuiserie", "Non tenue"),
    Nature.FLOATING: QT_TRANSLATE_NOOP("Menuiserie", "Dans le vide"),
}
_VOLUME_DETAIL: Final = QT_TRANSLATE_NOOP("Menuiserie", "volume commun {volume} mm³ ({size} mm)")
_AREA_DETAIL: Final = QT_TRANSLATE_NOOP("Menuiserie", "surface de contact {area} mm²")
_NOT_HELD_DETAIL: Final = (
    QT_TRANSLATE_NOOP("Menuiserie", "aucun assemblage ne la relie au reste de l'ensemble"),
    QT_TRANSLATE_NOOP("Menuiserie", "aucun assemblage ne les relie au reste de l'ensemble"),
)
_ALONE_DETAIL: Final = QT_TRANSLATE_NOOP("Menuiserie", "ne touche aucune autre pièce")
_COPIES: Final = (
    QT_TRANSLATE_NOOP("Menuiserie", "et {count} copie"),
    QT_TRANSLATE_NOOP("Menuiserie", "et {count} copies"),
)


def _number(value: float) -> str:
    """Nombre à 2 décimales au plus, virgule décimale française."""
    return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _plural(templates: tuple[str, str], count: int, translate: Translate) -> str:
    return translate(templates[0 if count == 1 else 1]).format(count=count)


def summary_text(report: InterferenceReport, translate: Translate | None = None) -> str:
    """Résumé d'une ligne : « 2 collisions, 3 contacts sans assemblage » ou « Aucun problème
    trouvé »."""
    tr = translate or (lambda text: text)
    if report.clean:
        return tr(NO_PROBLEM)
    return ", ".join(_plural(_SUMMARY[nature], n, tr) for nature, n in report.summary)


def _pair_text(line: PairFinding, tr: Translate, labels: Mapping[str, str]) -> str:
    a, b = labels.get(line.part_a, line.part_a), labels.get(line.part_b, line.part_b)
    m = line.measures
    if line.nature is Nature.UNJOINED_CONTACT:
        text = tr(_CONTACT).format(a=a, b=b, area=_number(m.contact_area_mm2))
    else:
        template = _COLLISION_JOINT if line.nature is Nature.COLLISION_DESPITE_JOINT else _COLLISION
        size = _TIMES.join(_number(x) for x in sorted(m.common_dimensions_mm, reverse=True))
        text = tr(template).format(a=a, b=b, volume=_number(m.common_volume_mm3), size=size)
    notes = [tr(_REPAIR)] if line.repair else []
    if line.copies:
        notes.append(_plural(_COPIES, line.copies, tr))
    return text + "".join(f" ; {note}" for note in notes)


def _group_text(line: GroupFinding, tr: Translate, labels: Mapping[str, str]) -> str:
    names = [labels.get(part, part) for part in line.parts]
    notes = []
    if line.nature is Nature.NOT_HELD:
        text = tr(_NOT_HELD).format(parts=", ".join(names))
        notes = [tr(_REPAIR)] if line.repair else []
    else:
        text = tr(_FLOATING).format(part=names[0])
        if line.nearest is not None:
            other = labels.get(line.nearest.part, line.nearest.part)
            distance = _number(line.nearest.distance_mm)
            notes.append(tr(_NEAREST).format(distance=distance, other=other))
        if line.nearable:
            notes.append(tr(_NEARABLE))
    if line.copies:
        notes.append(_plural(_COPIES, line.copies, tr))
    return text + "".join(f" ; {note}" for note in notes)


def nature_text(nature: Nature, translate: Translate | None = None) -> str:
    """Libellé de la colonne « Nature » : « Collision », « Collision malgré un assemblage »,
    « Contact sans assemblage », « Non tenue » ou « Dans le vide »."""
    tr = translate or (lambda text: text)
    return tr(_NATURE[nature])


def _pair_detail(line: PairFinding, tr: Translate) -> list[str]:
    m = line.measures
    if line.nature is Nature.UNJOINED_CONTACT:
        return [tr(_AREA_DETAIL).format(area=_number(m.contact_area_mm2))]
    size = _TIMES.join(_number(x) for x in sorted(m.common_dimensions_mm, reverse=True))
    notes = [tr(_VOLUME_DETAIL).format(volume=_number(m.common_volume_mm3), size=size)]
    return notes + ([tr(_REPAIR)] if line.repair else [])


def _group_detail(line: GroupFinding, tr: Translate, labels: Mapping[str, str]) -> list[str]:
    if line.nature is Nature.NOT_HELD:
        notes = [tr(_NOT_HELD_DETAIL[0 if len(line.parts) == 1 else 1])]
        return notes + ([tr(_REPAIR)] if line.repair else [])
    if line.nearest is None:
        return [tr(_ALONE_DETAIL)]
    other = labels.get(line.nearest.part, line.nearest.part)
    return [tr(_NEAREST).format(distance=_number(line.nearest.distance_mm), other=other)]


def detail_text(
    line: ReportLine, translate: Translate | None = None, labels: Mapping[str, str] | None = None
) -> str:
    """Colonne « Détail » du tableau : la mesure seule (volume commun et dimensions, surface de
    contact, écart à la pièce la plus proche), sans la nature ni les pièces des autres colonnes ;
    « et N copies » en fin de ligne d'une paire répétée."""
    tr = translate or (lambda text: text)
    if isinstance(line, PairFinding):
        notes = _pair_detail(line, tr)
    else:
        notes = _group_detail(line, tr, labels if labels is not None else {})
    if line.copies:
        notes.append(_plural(_COPIES, line.copies, tr))
    return " ; ".join(notes)


def nature_text(nature: Nature, translate: Translate | None = None) -> str:
    """Libellé de la colonne « Nature » : « Collision », « Collision malgré un assemblage »,
    « Contact sans assemblage », « Non tenue » ou « Dans le vide »."""
    tr = translate or (lambda text: text)
    return tr(_NATURE[nature])


def _pair_detail(line: PairFinding, tr: Translate) -> list[str]:
    m = line.measures
    if line.nature is Nature.UNJOINED_CONTACT:
        return [tr(_AREA_DETAIL).format(area=_number(m.contact_area_mm2))]
    size = _TIMES.join(_number(x) for x in sorted(m.common_dimensions_mm, reverse=True))
    notes = [tr(_VOLUME_DETAIL).format(volume=_number(m.common_volume_mm3), size=size)]
    return notes + ([tr(_REPAIR)] if line.repair else [])


def _group_detail(line: GroupFinding, tr: Translate, labels: Mapping[str, str]) -> list[str]:
    if line.nature is Nature.NOT_HELD:
        return [tr(_NOT_HELD_DETAIL[0 if len(line.parts) == 1 else 1])]
    if line.nearest is None:
        return [tr(_ALONE_DETAIL)]
    other = labels.get(line.nearest.part, line.nearest.part)
    return [tr(_NEAREST).format(distance=_number(line.nearest.distance_mm), other=other)]


def detail_text(
    line: ReportLine, translate: Translate | None = None, labels: Mapping[str, str] | None = None
) -> str:
    """Colonne « Détail » du tableau : la mesure seule (volume commun et dimensions, surface de
    contact, écart à la pièce la plus proche), sans la nature ni les pièces des autres colonnes ;
    « et N copies » en fin de ligne d'une paire répétée."""
    tr = translate or (lambda text: text)
    if isinstance(line, PairFinding):
        notes = _pair_detail(line, tr)
        if line.copies:
            notes.append(_plural(_COPIES, line.copies, tr))
    else:
        notes = _group_detail(line, tr, labels if labels is not None else {})
    return " ; ".join(notes)


def describe_line(
    line: ReportLine, translate: Translate | None = None, labels: Mapping[str, str] | None = None
) -> str:
    """Phrase concise décrivant une ligne du rapport."""
    tr = translate or (lambda text: text)
    names = labels if labels is not None else {}
    if isinstance(line, PairFinding):
        return _pair_text(line, tr, names)
    return _group_text(line, tr, names)


def report_text(
    report: InterferenceReport,
    translate: Translate | None = None,
    labels: Mapping[str, str] | None = None,
) -> str:
    """Texte de la vue rapport : le résumé, puis une ligne par problème."""
    lines = [summary_text(report, translate)]
    lines.extend(f"- {describe_line(line, translate, labels)}" for line in report.lines)
    return "\n".join(lines)
