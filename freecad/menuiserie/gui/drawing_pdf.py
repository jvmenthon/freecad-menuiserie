# SPDX-License-Identifier: LGPL-2.1-or-later
"""Export d'une page TechDraw en PDF (issue #153, ADR 0053).

Le PDF est produit par TechDraw lui-même (``TechDrawGui.exportPageAsPdf``) dans un fichier
temporaire, puis mis en place d'un coup (même écriture atomique que la liste de débit) ; le chemin
est validé avant (extension, dossier existant et accessible).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Final

import FreeCADGui as Gui
from PySide import QtGui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.text import escaped_text
from freecad.menuiserie.features.cutlist_export import (
    PDF_SUFFIX,
    completed_target,
    replace_atomically,
    validated_path,
)
from freecad.menuiserie.features.drawing import is_page
from freecad.menuiserie.features.freecad_types import Document, DocumentObject
from freecad.menuiserie.features.i18n import report_warning, translated
from freecad.menuiserie.gui import existing_file
from freecad.menuiserie.gui.commands.base import report_refusal
from freecad.menuiserie.gui.commands.cutlist import show_status

__all__ = [
    "NOT_A_PAGE",
    "ask_pdf_path",
    "ask_save_path",
    "export_page_pdf",
    "proposed_path",
    "proposed_pdf_path",
    "show_page",
]

_FORBIDDEN_IN_NAME: Final = re.compile(r'[\\/:*?"<>|\x00-\x1f\x7f]')
_FILE_NAME: Final = QT_TRANSLATE_NOOP("Menuiserie", "{document} - plan")
_EXPORTED: Final = QT_TRANSLATE_NOOP("Menuiserie", "Plan exporté dans « {path} ».")
_DIALOG_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Exporter le plan")
_PDF_FILTER: Final = QT_TRANSLATE_NOOP("Menuiserie", "Fichiers PDF (*.pdf)")
_NOT_SHOWN: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Plan « {label} » fait mais pas ouvert ({error}) : double-cliquez sur la page."
)
NOT_A_PAGE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Export impossible : « {label} » n'est pas une page TechDraw."
)
_NOT_WRITTEN: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Export impossible : TechDraw n'a pas écrit le fichier « {path} »."
)


def proposed_path(doc: Document, template: str = _FILE_NAME, home: Path | None = None) -> Path:
    """Fichier PDF proposé pour ``doc`` : nom ``template`` (« {document} » : libellé du
    document) à côté du fichier du document, sinon dans le dossier personnel. Les caractères
    interdits dans un nom de fichier sont remplacés par « _ »."""
    folder = Path(doc.FileName).parent if doc.FileName else (home or Path.home())
    cleaned = _FORBIDDEN_IN_NAME.sub("_", str(doc.Label)).strip().rstrip(".").strip()
    return folder / (translated(template, {"document": cleaned or "Document"}) + PDF_SUFFIX)


def proposed_pdf_path(page: DocumentObject, home: Path | None = None) -> Path:
    """« <document> - plan.pdf » pour une page (voir :func:`proposed_path`)."""
    return proposed_path(page.Document, _FILE_NAME, home)


def ask_save_path(start: Path | str, parent: Any = None, title: str = _DIALOG_TITLE) -> Path | None:
    """Boîte d'enregistrement d'un PDF (filtre ``*.pdf``) ouverte sur ``start`` ; ``None`` si
    l'utilisateur annule."""
    answer: Any = QtGui.QFileDialog.getSaveFileName(
        parent or Gui.getMainWindow(), translated(title), str(start), translated(_PDF_FILTER)
    )
    chosen = answer[0] if isinstance(answer, tuple) else answer
    return completed_target(chosen, PDF_SUFFIX, existing_file.ask) if chosen else None


def ask_pdf_path(page: DocumentObject, parent: Any = None) -> Path | None:
    """Boîte d'enregistrement du PDF d'une page ; ``None`` si l'utilisateur annule."""
    return ask_save_path(proposed_pdf_path(page), parent)


def show_page(page: DocumentObject) -> None:
    """Ouvre ``page`` dans son onglet sans changer d'atelier : le double-clic de TechDraw
    bascule dans l'atelier TechDraw (préférence « SwitchToWB »), l'affichage de la page non."""
    view_object = getattr(page, "ViewObject", None)
    if view_object is None:
        return
    try:
        view_object.show()
    except (AttributeError, RuntimeError) as error:
        report_warning(translated(_NOT_SHOWN, {"label": str(page.Label), "error": str(error)}))


def export_page_pdf(page: DocumentObject, path: str | Path) -> Path:
    """Écrit ``page`` (une ``TechDraw::DrawPage``) en PDF dans ``path`` et renvoie le chemin.
    ``ValueError`` traduite pour un chemin refusé, un objet qui n'est pas une page ou un fichier
    que TechDraw n'a pas écrit ; un fichier déjà là n'est remplacé qu'en cas de succès."""
    if not is_page(page):
        raise ValueError(translated(NOT_A_PAGE, {"label": str(getattr(page, "Label", page))}))
    target = validated_path(path, PDF_SUFFIX)
    import TechDrawGui

    show_page(page)  # TechDraw exporte la page depuis sa vue
    Gui.updateGui()

    def produce(temporary: Path) -> None:
        TechDrawGui.exportPageAsPdf(page, str(temporary))
        if not temporary.is_file() or temporary.stat().st_size == 0:
            raise ValueError(translated(_NOT_WRITTEN, {"path": str(target)}))

    replace_atomically(target, produce)
    return target


def export_with_dialog(page: DocumentObject) -> None:
    """Fichier demandé (rien si l'on annule), PDF écrit ; confirmation ou refus affichés."""
    path = ask_pdf_path(page)
    if path is None:
        return
    try:
        written = export_page_pdf(page, path)
    except (OSError, ValueError) as error:
        report_refusal(str(error))
        return
    show_status(translated(_EXPORTED, {"path": escaped_text(str(written))}))
