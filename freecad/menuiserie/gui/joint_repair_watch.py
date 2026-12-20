# SPDX-License-Identifier: LGPL-2.1-or-later
"""Observateur qui propose de réparer les assemblages (ADR 0074, spécification « Réparer les
assemblages », § 7).

Une instance, posée par ``Activated()`` de l'atelier et retirée par ``Deactivated()`` (ADR 0007 :
aucun observateur laissé en place hors de l'atelier ; aucun état global, l'atelier la porte). Elle
contrôle les pièces en bois du document actif à l'activation (éditer un dessin bascule souvent vers
Sketcher ou PartDesign : c'est le chemin principal), puis, atelier actif, après le recalcul d'une
pièce en bois et à la fin d'une édition. Les pièces encore à recalculer sont ignorées.

La proposition est **reportée** tant qu'un objet est en édition, qu'un panneau de tâche est ouvert,
qu'une transaction ou un recalcul est en cours : elle part d'une minuterie Qt qui revérifie ces
conditions, et se représente tant qu'elles durent (la fermeture du panneau de la pièce, où
``ProfileThickness`` a pu changer, ne notifie rien). Rien n'est proposé après Annuler ou Rétablir :
le dessin alors modifié est mémorisé comme refusé. Un refus (« Annuler » du panneau) est mémorisé
par clé (document, ``Name``, ``DrawnBounds``) : le même dessin n'est pas reproposé, un autre l'est.
L'ensemble des refus est porté par l'atelier et passé à l'observateur : il survit aux activations
de l'atelier (éditer un dessin passe par Sketcher ou PartDesign) et n'est vidé qu'à la fermeture du
document. Une demande pour un document qui n'est pas actif est gardée et reprise quand il le
redevient.

Au contrôle, la référence des pièces dont le dessin n'a jamais été mesuré (fichier ancien) ou dont
le repère a tourné est écrite d'abord, sans panneau (:func:`settle_references`) : sinon un dessin
modifié avant la première référence ne serait jamais vu comme modifié.

Une pièce modifiée sans assemblage n'a rien à demander : sa compensation est appliquée sans
panneau (jv, 2026-11-29) et dite dans la vue rapport.
"""

from __future__ import annotations

import traceback
from collections.abc import Sequence
from functools import partial
from typing import Any, Final

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore

from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.furniture_bindings import report
from freecad.menuiserie.features.joint_repair import (
    apply_without_panel,
    plan_repair,
    settle_references,
    shaped_parts_of,
)
from freecad.menuiserie.features.joint_repair_check import (
    DrawingKey,
    compensation_only,
    drawing_key,
    modified_parts,
)
from freecad.menuiserie.features.shaped_part import is_shaped_part
from freecad.menuiserie.gui import task_control
from freecad.menuiserie.gui.task_panels.joint_repair import RefusedCallback, open_panel

__all__ = ["RepairWatch", "refusal_callback", "remember_refusal"]

RETRY_MS: Final = 500  # nouvel essai tant qu'un panneau, une édition ou une transaction dure
MAX_RETRIES: Final = 120  # 60 s d'attente au plus ; la fin de l'édition ou un recalcul redemande


class _AppObserver:
    """Observateur de documents : recalcul d'une pièce en bois, annuler / rétablir, document fermé.
    Une erreur est écrite dans la vue rapport, jamais relancée dans la notification de FreeCAD."""

    def __init__(self, watch: RepairWatch) -> None:
        self._watch = watch

    def slotRecomputedObject(self, obj: DocumentObject) -> None:
        """Pièce en bois recalculée : son document sera contrôlé."""
        self._guarded(self._request_if_shaped, obj)

    def _request_if_shaped(self, obj: DocumentObject) -> None:
        if is_shaped_part(obj):
            self._watch.request(obj.Document.Name)

    def slotUndoDocument(self, doc: Any) -> None:
        """Rien n'est proposé après Annuler."""
        self._guarded(self._watch.silence, doc)

    def slotRedoDocument(self, doc: Any) -> None:
        """Rien n'est proposé après Rétablir."""
        self._guarded(self._watch.silence, doc)

    def slotActivateDocument(self, doc: Any) -> None:
        """Document devenu actif : sa demande gardée en attente est reprise."""
        self._guarded(self._watch.resume, doc.Name)

    def slotDeletedDocument(self, doc: Any) -> None:
        """Document fermé : ses refus sont oubliés."""
        self._guarded(self._watch.forget, doc.Name)

    @staticmethod
    def _guarded(action: Any, *args: Any) -> Any:
        try:
            return action(*args)
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())
            return None


class _GuiObserver:
    """Observateur de l'interface : fin d'une édition."""

    def __init__(self, watch: RepairWatch) -> None:
        self._watch = watch

    def slotResetEdit(self, view_object: Any) -> None:
        """Édition terminée (esquisse, corps, panneau de la pièce) : le document est contrôlé."""
        try:
            self._watch.request(view_object.Object.Document.Name)
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())


class RepairWatch:
    """Contrôle les pièces en bois et propose la réparation (voir le module). Les dépendances de
    l'interface sont celles de FreeCAD ; ``install`` et ``uninstall`` sont idempotents. ``refused``
    est l'ensemble des dessins refusés, porté par l'atelier (il survit à l'observateur)."""

    def __init__(self, refused: set[DrawingKey]) -> None:
        self._refused = refused
        self._pending: set[str] = set()  # documents à contrôler
        self._parked: set[str] = set()  # demandes de documents non actifs, reprises à l'activation
        self._armed = False  # une minuterie est en attente
        self._retries = 0  # essais reportés depuis la dernière demande
        self._generation = 0  # change au retrait : les minuteries en attente ne font plus rien
        self._app = _AppObserver(self)
        self._gui = _GuiObserver(self)
        self.installed = False

    # --- Pose et retrait ------------------------------------------------------------------

    def install(self) -> None:
        """Observateurs posés, puis document actif contrôlé (activation de l'atelier). Les refus de
        documents qui ne sont plus ouverts sont oubliés."""
        if self.installed:
            return
        self.installed = True
        for name in {key[0] for key in self._refused} - set(App.listDocuments()):
            self.forget(name)
        App.addDocumentObserver(self._app)
        if hasattr(Gui, "addDocumentObserver"):
            Gui.addDocumentObserver(self._gui)
        if App.ActiveDocument is not None:
            self.request(App.ActiveDocument.Name)

    def uninstall(self) -> None:
        """Observateurs retirés (chacun tenté même si un autre échoue) ; les refus sont gardés."""
        if not self.installed:
            return
        self.installed = False
        self._generation += 1
        self._pending.clear()
        self._parked.clear()
        try:
            App.removeDocumentObserver(self._app)
        finally:
            if hasattr(Gui, "removeDocumentObserver"):
                Gui.removeDocumentObserver(self._gui)

    # --- Demandes -------------------------------------------------------------------------

    def request(self, document: str) -> None:
        """``document`` à contrôler : proposition lancée par minuterie, hors de la notification."""
        if not self.installed:
            return
        self._pending.add(document)
        self._retries = 0
        self._arm(0)

    def _arm(self, delay_ms: int) -> None:
        if self._armed:
            return
        self._armed = True
        QtCore.QTimer.singleShot(delay_ms, partial(self._run, self._generation))

    def _run(self, generation: int) -> None:
        """Rappel de la minuterie : les documents à contrôler sont revérifiés (conditions de
        report) ; ceux qui ne peuvent pas l'être encore restent en attente."""
        self._armed = False
        if generation != self._generation or not self.installed:
            return
        for name in sorted(self._pending):
            doc = App.listDocuments().get(name)
            if doc is None:
                self._pending.discard(name)
            elif App.ActiveDocument is None or App.ActiveDocument.Name != name:
                self._pending.discard(name)
                self._parked.add(name)  # reprise quand le document redevient actif
            elif not self._still_busy(doc):
                self._pending.discard(name)
                self._propose(doc)
        if not self._pending:
            return
        self._retries += 1
        if self._retries > MAX_RETRIES:
            self._pending.clear()  # abandon : la prochaine fin d'édition ou recalcul redemande
            return
        self._arm(RETRY_MS)

    def resume(self, document: str) -> None:
        """``document`` est redevenu actif : sa demande gardée en attente est reprise."""
        if document in self._parked:
            self._parked.discard(document)
            self.request(document)

    @staticmethod
    def _still_busy(doc: Any) -> bool:
        """``_busy`` protégé : une erreur est écrite dans la vue rapport et le contrôle attend."""
        try:
            return _busy(doc)
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())
            return True

    def _propose(self, doc: Any) -> None:
        """Références initialisées ou recalées sans panneau, puis panneau de réparation ouvert sur
        les pièces modifiées, ou compensation seule appliquée sans panneau ; une erreur est écrite
        dans la vue rapport."""
        try:
            settle_references(doc)
            parts = self._to_propose(modified_parts(shaped_parts_of(doc)))
            plan = plan_repair(parts) if parts else None
            if plan is None or not plan.groups:
                return
            if compensation_only(plan):
                outcome = apply_without_panel(plan)
                if outcome is not None:
                    report(outcome.notes)
                    return
                # La compensation défaisait un assemblage : rien n'est écrit, le panneau montre
                # le conflit et sa solution.
            open_panel(parts, self.refuse)
        except ValueError as error:  # refus traduit (ensemble non relié, règle à choisir)
            report([str(error)])
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())

    # --- Mémoire des refus ----------------------------------------------------------------

    def _is_new(self, part: DocumentObject) -> bool:
        return drawing_key(part) not in self._refused

    def _to_propose(self, modified: Sequence[DocumentObject]) -> list[DocumentObject]:
        """Pièces modifiées des groupes qui ont au moins un dessin nouveau : un dessin déjà vu
        (refusé, ou laissé pour « Modifier son dessin ») ne déclenche rien seul, mais il est
        réparé avec le groupe quand une pièce liée change à son tour (spécification § 4.7)."""
        if not any(self._is_new(part) for part in modified):
            return []
        groups = plan_repair(modified).groups
        wanted = [g for g in groups if any(self._is_new(item.part) for item in g.modified)]
        return list({i.part.Name: i.part for g in wanted for i in g.modified}.values())

    def refuse(self, parts: Sequence[DocumentObject]) -> None:
        """Dessin de ``parts`` refusé (« Annuler » du panneau) : il n'est pas reproposé."""
        remember_refusal(self._refused, parts)

    def silence(self, doc: Any) -> None:
        """Après Annuler ou Rétablir : rien à contrôler dans ``doc``, et le dessin modifié qui
        s'y trouve (pièces encore à recalculer comprises) est mémorisé comme refusé."""
        self._pending.discard(doc.Name)
        self.refuse(modified_parts(shaped_parts_of(doc), settled_only=False))

    def forget(self, document: str) -> None:
        """Document fermé : refus et demande oubliés."""
        self._pending.discard(document)
        self._parked.discard(document)
        self._refused.difference_update({key for key in self._refused if key[0] == document})

    @property
    def refused_count(self) -> int:
        """Nombre de dessins refusés mémorisés (vérifications d'interface)."""
        return len(self._refused)


def _busy(doc: Any) -> bool:
    """Vrai si la proposition doit attendre : objet en édition, panneau de tâche ouvert,
    transaction ou recalcul en cours."""
    if task_control.dialog_open(doc) or task_control.booked_transaction(doc) is not None:
        return True
    if doc.Recomputing or doc.Transacting:
        return True
    try:
        return Gui.getDocument(doc.Name).getInEdit() is not None
    except Exception:  # pylint: disable=broad-exception-caught
        return False  # document sans vue : aucune édition possible


def remember_refusal(refused: set[DrawingKey], parts: Sequence[DocumentObject]) -> None:
    """Dessin de ``parts`` ajouté à ``refused`` : il n'est pas reproposé."""
    refused.update(key for part in parts if (key := drawing_key(part)) is not None)


def refusal_callback(refused: set[DrawingKey]) -> RefusedCallback:
    """Rappel du panneau ouvert par la commande : « Annuler » mémorise le dessin dans ``refused``
    (l'ensemble de l'atelier), pour que ce même dessin ne soit pas reproposé."""
    return partial(remember_refusal, refused)
