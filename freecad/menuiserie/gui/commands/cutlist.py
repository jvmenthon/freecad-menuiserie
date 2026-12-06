# SPDX-License-Identifier: LGPL-2.1-or-later
"""Commandes de la liste de débit (J2d et J2g, critères G1 à G4, ADR 0013).

« Liste de débit » crée ou met à jour la feuille de calcul du document et l'objet qui la réécrit à
chaque recalcul (une seule transaction, posée par l'api) puis l'ouvre dans un onglet ; « Aperçu de
la liste de débit » ouvre une fenêtre non modale qui montre le document de l'export PDF (avec la
miniature de chaque ligne) et propose de l'exporter ; « Exporter la liste de débit (CSV)… » et
« (PDF)… » demandent un fichier puis y écrivent le CSV ou le PDF ;
« Numéroter les repères » donne un repère aux pièces qui n'en ont pas (une transaction). La
portée est la sélection courante (objets sans doublon) ou, sans sélection, tout le document.
Aucune ne touche à la sélection ; seul le recalcul du document, s'il contient des objets à
recalculer, précède le calcul (sinon les ajouts des pièces usinées seraient ignorés). Un refus de
l'api est affiché comme celui des assemblages.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Final

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtGui

from freecad.menuiserie import api
from freecad.menuiserie.core.cutlist import CsvDialect
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.text import escaped_text
from freecad.menuiserie.features import csv_format
from freecad.menuiserie.features.cutlist_export import (
    CSV_SUFFIX,
    PDF_SUFFIX,
    completed_target,
    proposed_path,
)
from freecad.menuiserie.features.freecad_types import Document, DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.interface_settings import export_folder
from freecad.menuiserie.features.settings import PARAM_PATH
from freecad.menuiserie.gui import cutlist_preview, existing_file
from freecad.menuiserie.gui.commands.base import TransactionCommand, report_refusal
from freecad.menuiserie.kit.config.message_box import plain_box

# Noms des commandes, aussi noms de leurs icônes (``<nom>.svg``) et contextes de traduction.
CUT_LIST: Final = "Menuiserie_CutList"
CUT_LIST_PREVIEW: Final = "Menuiserie_CutListPreview"
CUT_LIST_EXPORT: Final = "Menuiserie_CutListExport"
CUT_LIST_PDF: Final = "Menuiserie_CutListPdf"
NUMBER_MARKS: Final = "Menuiserie_NumberMarks"
COMMANDS: Final = (CUT_LIST, CUT_LIST_PREVIEW, CUT_LIST_EXPORT, CUT_LIST_PDF, NUMBER_MARKS)
CONFIRMATION_DISPLAY_MS: Final = 10_000  # durée d'affichage de la confirmation d'export
TOUCHED: Final = "Touched"
CSV_FORMAT_KEY: Final = "CutListCsvFormat"  # dernier format de CSV choisi (préférences)

_DIALOG_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Exporter la liste de débit")
_DIALOG_FILTER: Final = QT_TRANSLATE_NOOP("Menuiserie", "Fichiers CSV (*.csv)")
_PDF_FILTER: Final = QT_TRANSLATE_NOOP("Menuiserie", "Fichiers PDF (*.pdf)")
_MARKS_NUMBERED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "{count} pièce(s) numérotée(s), {groups} repère(s) créé(s)."
)
_NOTHING_TO_NUMBER: Final = QT_TRANSLATE_NOOP("Menuiserie", "Aucune pièce sans repère à numéroter.")
_PREVIEW_DOCUMENT_CLOSED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Aperçu impossible à actualiser ou exporter : le document est fermé."
)
_PREVIEW_OBJECTS_GONE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Aperçu impossible à actualiser ou exporter : les objets choisis n'existent plus."
)
_EXPORTED: Final = QT_TRANSLATE_NOOP("Menuiserie", "Liste de débit exportée dans « {path} ».")
_MISSING_MARKS_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Repères manquants")
_MISSING_MARKS: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "{count} pièce(s) n'ont pas de repère : la liste de débit les regroupera sans repère.",
)
_NUMBER_BUTTON: Final = QT_TRANSLATE_NOOP("Menuiserie", "Numéroter automatiquement")
_CONTINUE_BUTTON: Final = QT_TRANSLATE_NOOP("Menuiserie", "Continuer")
_CANCEL_BUTTON: Final = QT_TRANSLATE_NOOP("Menuiserie", "Annuler")
# Réponses de la boîte « Repères manquants ».
NUMBER: Final = "number"
CONTINUE: Final = "continue"
CANCEL: Final = "cancel"


def selected_objects() -> list[DocumentObject] | None:
    """Objets sélectionnés du document actif, sans doublon (un objet dont plusieurs éléments
    sont sélectionnés compte une fois), dans l'ordre de sélection ; ``None`` sans sélection :
    la liste couvre alors tout le document. La sélection n'est pas modifiée."""
    found: dict[str, DocumentObject] = {}
    for obj in Gui.Selection.getSelection():
        found.setdefault(obj.Name, obj)
    return list(found.values()) or None


def ask_missing_marks(count: int, parent: QtGui.QWidget | None = None) -> str:
    """Boîte d'avertissement « Repères manquants » : ``NUMBER`` (numéroter automatiquement),
    ``CONTINUE`` (continuer sans repère) ou ``CANCEL`` (annuler, aussi à la fermeture)."""
    box = plain_box(
        parent or Gui.getMainWindow(),
        translated(_MISSING_MARKS_TITLE),
        translated(_MISSING_MARKS, {"count": str(count)}),
        QtGui.QMessageBox.Warning,
    )
    number = box.addButton(translated(_NUMBER_BUTTON), QtGui.QMessageBox.AcceptRole)
    keep = box.addButton(translated(_CONTINUE_BUTTON), QtGui.QMessageBox.ActionRole)
    cancel = box.addButton(translated(_CANCEL_BUTTON), QtGui.QMessageBox.RejectRole)
    box.setDefaultButton(number)
    box.setEscapeButton(cancel)
    box.exec()
    clicked = box.clickedButton()
    if clicked is number:
        return NUMBER
    return CONTINUE if clicked is keep else CANCEL


def marks_settled(
    doc: Document, objects: Sequence[DocumentObject] | None, parent: QtGui.QWidget | None = None
) -> bool:
    """Vrai si la liste de débit peut être faite. Quand des pièces n'ont pas de repère, avertit et
    propose de les numéroter automatiquement (une transaction, comme « Numéroter les repères »),
    de continuer sans repère ou d'annuler (rien n'est alors fait, faux est renvoyé)."""
    recompute_if_touched(doc)
    count = api.count_unmarked_parts(doc, objects)
    if count == 0:
        return True
    answer = ask_missing_marks(count, parent)
    if answer == NUMBER:
        api.number_marks(doc, objects)
    return answer != CANCEL


def recompute_if_touched(doc: Document) -> None:
    """Recalcule ``doc`` si un de ses objets est à recalculer : la forme d'une pièce usinée
    n'est à jour qu'ensuite, et la collecte lit ses ajouts (tenons, languettes, queues)."""
    if any(TOUCHED in obj.State for obj in doc.Objects):
        doc.recompute()


def open_in_tab(sheet: DocumentObject) -> None:
    """Ouvre ``sheet`` dans l'onglet de la vue Spreadsheet, comme un double-clic dans l'arbre
    (``doubleClicked`` du ViewProvider) ; à défaut, ``setEdit``.
    Sans interface (pas de ViewProvider), ne fait rien."""
    view_object = getattr(sheet, "ViewObject", None)
    if view_object is None:
        return
    try:
        view_object.doubleClicked()
    except (AttributeError, RuntimeError):
        Gui.ActiveDocument.setEdit(sheet.Name)


def show_status(message: str) -> None:
    """Message dans la barre d'état de la fenêtre principale."""
    window = Gui.getMainWindow()
    if window is not None:
        window.statusBar().showMessage(message, CONFIRMATION_DISPLAY_MS)


class CutListCommand(TransactionCommand):
    """Base des commandes de la liste de débit (Command) : active dès qu'un document est
    ouvert et qu'aucun panneau de tâche n'a de transaction en cours (la feuille s'écrit dans la
    sienne, qui validerait celle du panneau)."""

    def IsActive(self) -> bool:
        """Active s'il y a un document et aucun panneau ouvert."""
        return App.ActiveDocument is not None and not Gui.Control.activeDialog()

    def Activated(self) -> None:
        """Portée lue, document recalculé si besoin, puis action de la commande ; un refus de
        l'api est signalé sans rien modifier."""
        doc = App.ActiveDocument
        objects = selected_objects()
        try:
            self.run(doc, objects)
        except (TypeError, ValueError) as error:
            report_refusal(str(error))

    def run(self, doc: Document, objects: Sequence[DocumentObject] | None) -> None:
        """Action propre à la commande, sur ``doc`` limité à ``objects`` (``None`` : tout)."""
        raise NotImplementedError


class CutListSheetCommand(CutListCommand):
    """Crée ou met à jour la feuille « Liste de débit » et l'ouvre dans un onglet."""

    NAME = CUT_LIST
    MENU_TEXT = QT_TRANSLATE_NOOP("Menuiserie_CutList", "Liste de débit")
    TOOL_TIP = QT_TRANSLATE_NOOP(
        "Menuiserie_CutList",
        "Écrit la liste de débit dans une feuille de calcul « Liste de débit » : une ligne par "
        "groupe de pièces identiques (cotes finies et de débit, matériau, volume, masse), les "
        "totaux par matériau et les tourillons. Limitée aux objets sélectionnés, sinon à tout le "
        "document. La liste se met ensuite à jour toute seule à chaque recalcul du document "
        "(cote modifiée, pièce ajoutée ou supprimée) ; relancer la commande en change la portée "
        "(les colonnes ajoutées à droite sont gardées).",
    )

    def run(self, doc: Document, objects: Sequence[DocumentObject] | None) -> None:
        """Feuille écrite par l'api (transaction « Liste de débit », avertissements dans la vue
        rapport), puis ouverte ; repères manquants signalés avant."""
        if not marks_settled(doc, objects):
            return
        open_in_tab(api.make_cut_list(doc, objects))


class CutListPreviewCommand(CutListCommand):
    """Aperçu de la liste de débit avant l'export : le document du PDF, miniatures comprises."""

    NAME = CUT_LIST_PREVIEW
    MENU_TEXT = QT_TRANSLATE_NOOP("Menuiserie_CutListPreview", "Aperçu de la liste de débit")
    TOOL_TIP = QT_TRANSLATE_NOOP(
        "Menuiserie_CutListPreview",
        "Affiche la liste de débit telle qu'elle sera exportée (tableau, totaux, fournitures, "
        "avertissements) avec, à chaque ligne, la miniature de la pièce usinée, avant d'écrire un "
        "PDF ou un CSV depuis la fenêtre. Limitée aux objets sélectionnés, sinon à tout le "
        "document ; le document n'est pas modifié.",
    )

    def run(self, doc: Document, objects: Sequence[DocumentObject] | None) -> None:
        """Fenêtre d'aperçu non modale de ``doc`` limité à ``objects`` ; repères manquants
        signalés avant."""
        if not marks_settled(doc, objects):
            return
        show_cut_list_preview(doc, objects)


class CutListExportCommand(CutListCommand):
    """Exporte la liste de débit en CSV (format français ou international, au choix dans la boîte
    d'enregistrement ; UTF-8 avec BOM)."""

    NAME = CUT_LIST_EXPORT
    MENU_TEXT = QT_TRANSLATE_NOOP("Menuiserie_CutListExport", "Exporter la liste de débit (CSV)…")
    TOOL_TIP = QT_TRANSLATE_NOOP(
        "Menuiserie_CutListExport",
        "Enregistre la liste de débit dans un fichier CSV. Le format se choisit dans la boîte "
        "d'enregistrement : français (point-virgule, virgule décimale, ouvert directement par "
        "Excel en français) ou international (virgule, point décimal) ; le dernier choix est "
        "retenu. Limitée aux objets sélectionnés, sinon à tout le document ; le document "
        "n'est pas modifié.",
    )

    def run(self, doc: Document, objects: Sequence[DocumentObject] | None) -> None:
        """Fichier demandé (rien ne se passe si l'on annule), document recalculé si besoin,
        puis CSV écrit par l'api ; confirmation dans la barre d'état. Repères manquants signalés
        avant la boîte d'enregistrement."""
        if marks_settled(doc, objects):
            export_csv(doc, objects)


class CutListPdfCommand(CutListCommand):
    """Exporte la liste de débit en PDF (A4 paysage, marges 10 mm)."""

    NAME = CUT_LIST_PDF
    MENU_TEXT = QT_TRANSLATE_NOOP("Menuiserie_CutListPdf", "Exporter la liste de débit (PDF)…")
    TOOL_TIP = QT_TRANSLATE_NOOP(
        "Menuiserie_CutListPdf",
        "Enregistre la liste de débit dans un fichier PDF prêt à imprimer (A4 paysage) : "
        "tableau des pièces, totaux, fournitures et avertissements. Limitée aux objets "
        "sélectionnés, sinon à tout le document ; le document n'est pas modifié.",
    )

    def run(self, doc: Document, objects: Sequence[DocumentObject] | None) -> None:
        """Fichier demandé (rien ne se passe si l'on annule), document recalculé si besoin,
        puis PDF écrit par l'api ; confirmation dans la barre d'état. Repères manquants signalés
        avant la boîte d'enregistrement."""
        if marks_settled(doc, objects):
            export_pdf(doc, objects)


class NumberMarksCommand(CutListCommand):
    """Numérote les repères des pièces qui n'en ont pas (``M1``, ``M2``…)."""

    NAME = NUMBER_MARKS
    MENU_TEXT = QT_TRANSLATE_NOOP("Menuiserie_NumberMarks", "Numéroter les repères")
    TOOL_TIP = QT_TRANSLATE_NOOP(
        "Menuiserie_NumberMarks",
        "Donne un repère (M1, M2…) à chaque groupe de pièces identiques qui n'en a pas : les "
        "pièces de mêmes cotes, matériau, fil et surcotes partagent le leur, au premier numéro "
        "libre. Les repères existants ne changent pas. Limité aux objets sélectionnés, sinon à "
        "tout le document ; une seule transaction (Annuler les retire).",
    )

    def run(self, doc: Document, objects: Sequence[DocumentObject] | None) -> None:
        """Repères écrits par l'api (une transaction) ; bilan dans la barre d'état."""
        recompute_if_touched(doc)
        written = api.number_marks(doc, objects)
        if written:
            params = {"count": str(len(written)), "groups": str(len(set(written.values())))}
            show_status(translated(_MARKS_NUMBERED, params))
        else:
            show_status(translated(_NOTHING_TO_NUMBER))


def show_cut_list_preview(doc: Document, objects: Sequence[DocumentObject] | None) -> None:
    """Document recalculé si besoin, puis fenêtre d'aperçu non modale (la portée et le document
    sont retenus par leurs noms : ils peuvent disparaître pendant l'aperçu). Commande « Aperçu
    de la liste de débit » et double-clic sur la liste vivante."""
    recompute_if_touched(doc)
    document_name = str(doc.Name)
    names = [str(obj.Name) for obj in objects] if objects else None
    html = api.cut_list_html(doc, objects)
    subtitle = str(doc.Label)
    cutlist_preview.show_preview(
        Gui.getMainWindow(), subtitle, html, _actions(document_name, names)
    )


def export_csv(
    doc: Document, objects: Sequence[DocumentObject] | None, parent: QtGui.QWidget | None = None
) -> None:
    """Fichier CSV demandé (rien si l'on annule), document recalculé si besoin, CSV écrit par
    l'api ; confirmation dans la barre d'état."""
    asked = ask_csv_path(doc, parent)
    if asked is None:
        return
    path, dialect = asked
    recompute_if_touched(doc)
    written = api.export_cut_list_csv(doc, path, objects, dialect)
    show_status(translated(_EXPORTED, {"path": escaped_text(str(written))}))


def export_pdf(
    doc: Document, objects: Sequence[DocumentObject] | None, parent: QtGui.QWidget | None = None
) -> None:
    """Fichier PDF demandé (rien si l'on annule), document recalculé si besoin, PDF écrit par
    l'api ; confirmation dans la barre d'état."""
    path = ask_path(doc, PDF_SUFFIX, parent)
    if path is None:
        return
    recompute_if_touched(doc)
    written = api.export_cut_list_pdf(doc, path, objects)
    show_status(translated(_EXPORTED, {"path": escaped_text(str(written))}))


def _scope(
    document_name: str, names: list[str] | None
) -> tuple[Document, list[DocumentObject] | None] | None:
    """Document et objets de la portée retrouvés par leurs noms ; ``None`` (et un message dans la
    barre d'état) si le document est fermé. Un objet supprimé est ignoré ; sans aucun objet
    restant, la portée serait tout le document : on refuse plutôt que d'élargir la liste."""
    doc = App.listDocuments().get(document_name)
    if doc is None:
        show_status(translated(_PREVIEW_DOCUMENT_CLOSED))
        return None
    if names is None:
        return doc, None
    objects = [obj for obj in (doc.getObject(name) for name in names) if obj is not None]
    if not objects:
        show_status(translated(_PREVIEW_OBJECTS_GONE))
        return None
    return doc, objects


def _actions(document_name: str, names: list[str] | None) -> cutlist_preview.PreviewActions:
    """Actions des boutons de l'aperçu pour ce document et cette portée ; un refus de l'api est
    signalé comme celui des commandes, sans fermer la fenêtre."""

    def refresh() -> str | None:
        found = _scope(document_name, names)
        if found is None:
            return None
        doc, objects = found
        try:
            recompute_if_touched(doc)
            return str(api.cut_list_html(doc, objects))
        except (TypeError, ValueError) as error:
            report_refusal(str(error))
            return None

    def exporter(
        function: Callable[[Document, list[DocumentObject] | None, QtGui.QWidget], None],
    ) -> Callable[[QtGui.QWidget], None]:
        def export(parent: QtGui.QWidget) -> None:
            found = _scope(document_name, names)
            if found is None:
                return
            try:
                function(*found, parent)
            except (TypeError, ValueError) as error:
                report_refusal(str(error))

        return export

    return cutlist_preview.PreviewActions(refresh, exporter(export_pdf), exporter(export_csv))


def _language() -> str:
    """Langue de l'interface de FreeCAD (vide si elle est inconnue)."""
    try:
        return str(Gui.getLocale())
    except (AttributeError, RuntimeError):
        return ""


def ask_csv_path(
    doc: Document, parent: QtGui.QWidget | None = None
) -> tuple[Path, CsvDialect] | None:
    """Boîte d'enregistrement du CSV (ouverte dans le dossier d'export de l'atelier s'il est réglé),
    avec un filtre par format (français, international) : l'utilisateur choisit le format en même
    temps que le fichier. Le format présélectionné est le dernier choisi, sinon le français quand
    FreeCAD est en français. Le choix est retenu dans les préférences de l'atelier. ``None`` si
    l'utilisateur annule."""
    params = App.ParamGet(PARAM_PATH)
    first = csv_format.initial_format(str(params.GetString(CSV_FORMAT_KEY, "")), _language())
    order = [first, *(name for name in csv_format.FILTERS if name != first)]
    texts = {name: translated(csv_format.FILTERS[name]) for name in order}
    proposed = proposed_path(doc.Label, doc.FileName, suffix=CSV_SUFFIX, folder=export_folder())
    answer: Any = QtGui.QFileDialog.getSaveFileName(
        parent or Gui.getMainWindow(),
        translated(_DIALOG_TITLE),
        str(proposed),
        ";;".join(texts.values()),
        texts[first],
    )
    chosen = answer[0] if isinstance(answer, tuple) else answer
    if not chosen:
        return None
    selected = answer[1] if isinstance(answer, tuple) else texts[first]
    name = next((key for key, text in texts.items() if text == selected), first)
    params.SetString(CSV_FORMAT_KEY, name)
    target = completed_target(chosen, CSV_SUFFIX, existing_file.ask)
    return (target, csv_format.dialect_of(name)) if target is not None else None


def ask_path(
    doc: Document, suffix: str = CSV_SUFFIX, parent: QtGui.QWidget | None = None
) -> Path | None:
    """Boîte d'enregistrement (filtre ``*.csv`` ou ``*.pdf``), au nom proposé « <document> -
    liste de débit.csv » dans le dossier d'export de l'atelier, sinon à côté du fichier du
    document, ou dans le dossier personnel s'il n'est pas enregistré. ``None`` si l'utilisateur
    annule ; l'extension est ajoutée s'il n'a rien saisi comme extension."""
    proposed = proposed_path(doc.Label, doc.FileName, suffix=suffix, folder=export_folder())
    name_filter = translated(_PDF_FILTER if suffix == PDF_SUFFIX else _DIALOG_FILTER)
    answer: Any = QtGui.QFileDialog.getSaveFileName(
        parent or Gui.getMainWindow(), translated(_DIALOG_TITLE), str(proposed), name_filter
    )
    chosen = answer[0] if isinstance(answer, tuple) else answer
    return completed_target(chosen, suffix, existing_file.ask) if chosen else None


def register() -> None:
    """Enregistre les commandes de la liste de débit auprès de FreeCAD."""
    Gui.addCommand(CUT_LIST, CutListSheetCommand())
    Gui.addCommand(CUT_LIST_PREVIEW, CutListPreviewCommand())
    Gui.addCommand(CUT_LIST_EXPORT, CutListExportCommand())
    Gui.addCommand(CUT_LIST_PDF, CutListPdfCommand())
    Gui.addCommand(NUMBER_MARKS, NumberMarksCommand())
