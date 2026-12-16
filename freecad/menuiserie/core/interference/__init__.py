# SPDX-License-Identifier: LGPL-2.1-or-later
"""Vérification des collisions, des contacts sans assemblage et des pièces non tenues (ADR 0085).

Cœur pur Python, sans FreeCAD ni Qt, réutilisable par un autre atelier. L'appelant mesure les
paires (volume commun, distance, surface de contact) ; ce paquet choisit les paires à mesurer
(:func:`candidate_pairs`), les classe (:func:`classify_pair`), regroupe les copies de répétition
(:func:`group_copies`), calcule les pièces non tenues et dans le vide (:func:`analyze_holding`) et
bâtit le rapport (:func:`build_report`, :func:`summary_text`). :class:`InterferenceCheck` enchaîne
le tout par paquets de temps (calcul interruptible) à partir de pièces et d'un
:class:`ShapeOracle` ; ``features/interference.py`` lit le document et fournit les calculs OCC.
"""

from freecad.menuiserie.core.interference.blocks import block_distance, block_measures
from freecad.menuiserie.core.interference.candidates import candidate_pairs
from freecad.menuiserie.core.interference.classify import Relation, classify_pair, relation_of
from freecad.menuiserie.core.interference.copies import group_copies
from freecad.menuiserie.core.interference.depths import part_depths
from freecad.menuiserie.core.interference.engine import (
    DEFAULT_BUDGET_S,
    InterferenceCheck,
    Progress,
)
from freecad.menuiserie.core.interference.holding import HoldingResult, analyze_holding
from freecad.menuiserie.core.interference.inputs import (
    MAX_CHECKED_PARTS,
    CheckedPart,
    CheckInputs,
    CommonVolume,
    DeclaredLink,
    InputReader,
    InterferenceCache,
    ShapeOracle,
)
from freecad.menuiserie.core.interference.model import (
    GroupFinding,
    InterferenceInput,
    Nature,
    NearestPart,
    PairFinding,
    PairKey,
    PairMeasures,
    pair_key,
)
from freecad.menuiserie.core.interference.report import (
    InterferenceReport,
    ReportLine,
    build_report,
)
from freecad.menuiserie.core.interference.results import CheckResult, ResultStore
from freecad.menuiserie.core.interference.rows import (
    ReportRow,
    RowAction,
    actions_for,
    build_rows,
)
from freecad.menuiserie.core.interference.settings import InterferenceSettings
from freecad.menuiserie.core.interference.text import (
    Translate,
    describe_line,
    detail_text,
    nature_text,
    report_text,
    summary_text,
)

__all__ = [
    "DEFAULT_BUDGET_S",
    "MAX_CHECKED_PARTS",
    "CheckInputs",
    "CheckResult",
    "CheckedPart",
    "CommonVolume",
    "DeclaredLink",
    "GroupFinding",
    "HoldingResult",
    "InputReader",
    "InterferenceCache",
    "InterferenceCheck",
    "InterferenceInput",
    "InterferenceReport",
    "InterferenceSettings",
    "Nature",
    "NearestPart",
    "PairFinding",
    "PairKey",
    "PairMeasures",
    "Progress",
    "Relation",
    "ReportLine",
    "ReportRow",
    "ResultStore",
    "RowAction",
    "ShapeOracle",
    "Translate",
    "actions_for",
    "analyze_holding",
    "block_distance",
    "block_measures",
    "build_report",
    "build_rows",
    "candidate_pairs",
    "classify_pair",
    "describe_line",
    "detail_text",
    "group_copies",
    "nature_text",
    "pair_key",
    "part_depths",
    "relation_of",
    "report_text",
    "summary_text",
]
