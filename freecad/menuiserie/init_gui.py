# SPDX-License-Identifier: LGPL-2.1-or-later
"""Enregistrement du workbench Menuiserie dans l'interface de FreeCAD.

FreeCAD exécute ce fichier au démarrage de l'interface. Les commandes et
objets sont importés dans ``Initialize`` uniquement, pour ne pas ralentir
le lancement de FreeCAD tant que l'atelier n'est pas activé.
"""

import traceback
from collections.abc import Callable
from functools import partial
from typing import TYPE_CHECKING, Any

import FreeCAD as App
import FreeCADGui as Gui

from freecad.menuiserie import ICONS_DIR, TRANSLATIONS_DIR, icon_path
from freecad.menuiserie.core import deferred
from freecad.menuiserie.features.i18n import format_text

if TYPE_CHECKING:
    from freecad.menuiserie.features.joint_repair_check import DrawingKey
    from freecad.menuiserie.gui.joint_repair_watch import RepairWatch

translate = App.Qt.translate
QT_TRANSLATE_NOOP = App.Qt.QT_TRANSLATE_NOOP


def _attempt_all(actions: list[Callable[[], None]]) -> None:
    """Chaque action est tentée, même si une autre échoue ; la première erreur est ensuite
    relancée, les suivantes sont écrites dans la vue rapport."""
    first: Exception | None = None
    for action in actions:
        try:
            action()
        except Exception as error:  # pylint: disable=broad-exception-caught
            if first is None:
                first = error
            else:
                App.Console.PrintError(f"{error}\n")
    if first is not None:
        raise first


class MenuiserieWorkbench(Gui.Workbench):  # type: ignore[misc]
    """Atelier de menuiserie paramétrique."""

    MenuText = QT_TRANSLATE_NOOP("Workbench", "Menuiserie")
    ToolTip = QT_TRANSLATE_NOOP("Workbench", "Pièces de bois, assemblages et liste de débit")
    Icon = icon_path("menuiserie.svg")
    repair_watch: "RepairWatch | None" = None  # observateur des réparations, posé tant qu'actif
    # Dessins refusés (ADR 0074), gardés jusqu'à la fermeture de leur document, à travers les
    # activations : passés à l'observateur et à la commande.
    repair_refused: "set[DrawingKey]"

    # Commandes enregistrées par l'atelier, regroupées par thème : une barre d'outils par
    # thème, séparés par un trait dans le menu. Le titre est la chaîne source (contexte
    # « Workbench »), passée telle quelle à FreeCAD : il la traduit lui-même. Hypothèse non
    # vérifiée (aucun fichier de traduction à ce jour) : FreeCAD garde l'état enregistré de la
    # barre sous la chaîne source ; à essayer dans FreeCAD 1.1 dès la première traduction
    # (recette ``docs/recette/barres-d-outils-scenarios-manuels.md``).
    themes: tuple[tuple[str, tuple[str, ...]], ...] = (
        (
            QT_TRANSLATE_NOOP("Workbench", "Menuiserie : Pièces"),
            (
                "Menuiserie_WoodPart",  # pièce de bois
                "Menuiserie_ShapedPart",  # pièce à forme libre (PD-d)
                "Menuiserie_SetDistance",  # distance entre deux pièces (DI-b)
                "Menuiserie_EdgeFinish",  # finition des chants (#5)
                "Menuiserie_AlignFaces",  # alignement de deux faces (AL-c)
            ),
        ),
        (
            QT_TRANSLATE_NOOP("Workbench", "Menuiserie : Assemblages"),
            (
                "Menuiserie_MortiseTenon",
                "Menuiserie_TongueGroove",
                "Menuiserie_Rabbet",
                "Menuiserie_Dowels",
                "Menuiserie_LooseTenon",
                "Menuiserie_Biscuit",
                "Menuiserie_HalfLap",
                "Menuiserie_Dovetail",
                "Menuiserie_Miter",
                "Menuiserie_Glue",
                "Menuiserie_RepairJoints",  # réparer les assemblages (ADR 0074)
                "Menuiserie_CheckInterferences",  # vérifier l'assemblage (ADR 0085)
            ),
        ),
        (
            QT_TRANSLATE_NOOP("Workbench", "Menuiserie : Usinages"),
            (
                "Menuiserie_Drill",  # percer (ADR 0083, U-d)
                "Menuiserie_Cutout",  # découper
                "Menuiserie_Footprint",  # empreinte d'une pièce traversante (U-i)
                "Menuiserie_Contour",  # contour modifiable de la pièce (U-g)
            ),
        ),
        (
            QT_TRANSLATE_NOOP("Workbench", "Menuiserie : Quincaillerie"),
            (
                "Menuiserie_Foot",
                "Menuiserie_ShelfPins",
                "Menuiserie_DrawerSlide",
            ),
        ),
        (
            QT_TRANSLATE_NOOP("Workbench", "Menuiserie : Ensembles"),
            (
                "Menuiserie_Furniture",  # (J4c)
                "Menuiserie_FurnitureAdd",
                "Menuiserie_FurnitureRemove",
                "Menuiserie_FurnitureRebind",
                "Menuiserie_Carcass",  # gabarits (J4d)
                "Menuiserie_CloseCarcass",  # fermer le caisson (ADR 0064)
            ),
        ),
        (
            QT_TRANSLATE_NOOP("Workbench", "Menuiserie : Vue"),
            ("Menuiserie_Structure",),  # panneau « Structure » (ADR 0046)
        ),
        (
            QT_TRANSLATE_NOOP("Workbench", "Menuiserie : Répétition"),
            (
                "Menuiserie_Repeat",  # (R-c)
                "Menuiserie_RepeatEdit",
                "Menuiserie_RepeatDissociate",
            ),
        ),
        (
            QT_TRANSLATE_NOOP("Workbench", "Menuiserie : Liste de débit"),
            (
                "Menuiserie_CutList",  # (J2d, J2g)
                "Menuiserie_CutListPreview",
                "Menuiserie_CutListExport",
                "Menuiserie_CutListPdf",
                "Menuiserie_NumberMarks",
            ),
        ),
        (
            QT_TRANSLATE_NOOP("Workbench", "Menuiserie : Plans"),
            (
                "Menuiserie_Drawing",  # plans cotés (issue #153, ADR 0053)
                "Menuiserie_PartDrawings",
                "Menuiserie_ExplodedDrawing",
                "Menuiserie_DrawingPdf",
            ),
        ),
    )

    def Initialize(self) -> None:
        """Appelé une seule fois, à la première activation de l'atelier."""
        from freecad.menuiserie.gui.commands import joints, wood_part

        wood_part.register()
        joints.register()
        from freecad.menuiserie.gui.commands import furniture

        furniture.register()
        from freecad.menuiserie.gui.commands import carcass  # gabarits (J4d)

        carcass.register()
        from freecad.menuiserie.gui.commands import closing  # fermer le caisson (ADR 0064)

        closing.register()
        from freecad.menuiserie.gui.commands import cutlist  # liste de débit (J2d)

        cutlist.register()
        from freecad.menuiserie.gui.commands import drawing  # plans cotés (issue #153)

        drawing.register()
        from freecad.menuiserie.gui.commands import distance  # distance entre deux pièces (DI-b)

        distance.register()
        from freecad.menuiserie.gui.commands import align  # alignement de deux faces (AL-c)

        align.register()
        from freecad.menuiserie.gui.commands import shaped_part  # pièce en bois (PD-d)

        shaped_part.register()
        from freecad.menuiserie.gui.commands import structure  # panneau « Structure » (ADR 0046)

        structure.register()
        from freecad.menuiserie.gui.commands import edge_finish  # finition des chants (#5)

        edge_finish.register()
        from freecad.menuiserie.gui.commands import machining  # percer et découper (U-d)

        machining.register()
        from freecad.menuiserie.gui.commands import footprint  # empreinte (U-i)

        footprint.register()
        from freecad.menuiserie.gui.commands import contour  # contour de la pièce (U-g)

        contour.register()
        from freecad.menuiserie.gui.commands import repeat  # répétition de pièces (R-c)

        repeat.register()
        from freecad.menuiserie.gui.commands import joint_repair  # réparer les assemblages (RA-e)

        self.repair_refused = set()
        joint_repair.register(self.repair_refused)
        from freecad.menuiserie.gui.commands import interference  # vérifier l'assemblage (ADR 0085)

        interference.register()
        # Un menu, thèmes séparés : FreeCAD déforme les accents du titre d'un sous-menu.
        menu: list[str] = []
        for theme, names in self.themes:
            self.appendToolbar(theme, list(names))
            menu += [*names, "Separator"]
        self.appendMenu(QT_TRANSLATE_NOOP("Workbench", "&Menuiserie"), menu[:-1])

    def Activated(self) -> None:
        """Atelier actif : double-clic dans la vue 3D sur ses objets (ADR 0018), flèches de
        déplacement de la pièce sélectionnée (ADR 0021) et contrôle des assemblages à réparer
        (ADR 0074) ; le panneau « Structure » masqué en quittant l'atelier se rouvre (ADR 0046).
        Chaque pose est tentée même si une autre échoue."""
        _attempt_all([install for install, _ in self._hooks()])
        from freecad.menuiserie.gui.structure_panel import open_by_default_later

        open_by_default_later()  # panneau « Structure » ouvert par défaut (ADR 0046)

    def Deactivated(self) -> None:
        """Atelier quitté : filtre du double-clic, flèches et observateur des assemblages à
        réparer sont retirés, le panneau « Structure » est masqué et détaché (sans compter pour
        une fermeture de l'utilisateur), chacun tenté même si un autre échoue."""
        _attempt_all([remove for _, remove in self._hooks()])

    def _hooks(self) -> list[tuple[Callable[[], None], Callable[[], None]]]:
        """Paires (pose, retrait) de ce que l'atelier pose à son activation."""
        from freecad.menuiserie.gui import (
            cache_release,
            double_click,
            interference_dock,
            selection_veil,
            structure_panel,
        )
        from freecad.menuiserie.gui.drag import events

        return [
            (double_click.install, double_click.uninstall),
            (events.install, events.uninstall),
            (cache_release.install, cache_release.uninstall),  # caches libérés à la fermeture (F7)
            (selection_veil.install, selection_veil.uninstall),  # voile des pièces (ADR 0086)
            (self._install_watch, self._remove_watch),
            (structure_panel.resume, structure_panel.suspend),  # dock lié à l'atelier (ADR 0046)
            (interference_dock.resume, interference_dock.suspend),  # tableau lié à l'atelier
        ]

    def _install_watch(self) -> None:
        """Observateur des assemblages à réparer posé (un précédent est d'abord retiré)."""
        from freecad.menuiserie.gui.joint_repair_watch import RepairWatch

        self._remove_watch()
        self.repair_watch = RepairWatch(self.repair_refused)
        self.repair_watch.install()

    def _remove_watch(self) -> None:
        """Observateur des assemblages à réparer retiré, s'il est posé ; ses refus sont gardés."""
        watch, self.repair_watch = self.repair_watch, None
        if watch is not None:
            watch.uninstall()

    def ContextMenu(self, recipient: str) -> None:
        """Menu contextuel de la vue 3D (« View ») et de l'arborescence (« Tree ») : « Définir une
        distance » (au premier niveau, pas dans un sous-menu) quand la sélection compte deux
        éléments de deux objets, et « Aligner deux faces » si ce sont deux faces ; « Fermer le
        caisson » quand elle est une seule pièce de bois rectangulaire. Ce menu
        n'existe que pendant que l'atelier est actif (ADR 0007)."""
        from freecad.menuiserie.gui.commands import align, closing, distance

        if closing.selected_anchor() is not None:
            self.appendContextMenu("", [closing.COMMAND_NAME])  # « Fermer le caisson »
        if distance.selected_pair() is not None:
            self.appendContextMenu("", [distance.COMMAND_NAME])  # au premier niveau du menu
            if align.selected_faces():
                self.appendContextMenu("", [align.COMMAND_NAME])

    def GetClassName(self) -> str:
        """Type C++ de l'atelier attendu par FreeCAD pour un atelier écrit en Python."""
        return "Gui::PythonWorkbench"


class MenuiseriePreferences:
    """Page « Menuiserie » d'Édition > Préférences (ADR 0069). FreeCAD en crée une instance à
    l'ouverture de la boîte de dialogue : la vraie page (Qt, catalogue, bibliothèque) n'est
    importée qu'à ce moment, pour ne pas ralentir le lancement de FreeCAD. Si elle ne peut pas
    être construite, une page de repli sans effet la remplace : la boîte de dialogue s'ouvre."""

    def __init__(self) -> None:
        self._page: Any
        try:
            from freecad.menuiserie.gui.preferences_page import MenuiseriePreferencePage

            self._page = MenuiseriePreferencePage()
        except Exception as error:  # une page en panne ne doit pas bloquer FreeCAD
            App.Console.PrintError(
                format_text(
                    translate("Menuiserie", "Page de préférences indisponible : {error}\n"),
                    error=error,
                )
            )
            from freecad.menuiserie.gui.preferences_fallback import FallbackPage

            self._page = FallbackPage(
                translate("Menuiserie", "Réglages indisponibles (voir la vue Rapport).")
            )
        self.form = self._page.form

    def loadSettings(self) -> None:
        """Valeurs enregistrées affichées (appelé par FreeCAD)."""
        self._page.loadSettings()

    def saveSettings(self) -> None:
        """Valeurs affichées enregistrées, à « OK » et « Appliquer » (appelé par FreeCAD)."""
        self._page.saveSettings()


def register_preferences() -> None:
    """Traductions et page « Menuiserie » des préférences, dès le chargement (avant l'activation
    de l'atelier). Un échec est signalé sans empêcher l'enregistrement de l'atelier."""
    try:
        Gui.addLanguagePath(str(TRANSLATIONS_DIR))
        Gui.updateLocale()
        Gui.addIconPath(str(ICONS_DIR))  # icône de la page : preferences-menuiserie.svg
        Gui.addPreferencePage(MenuiseriePreferences, "Menuiserie")
    except Exception as error:  # l'atelier reste utilisable sans sa page
        App.Console.PrintWarning(
            format_text(
                translate("Menuiserie", "Page de préférences non enregistrée : {error}\n"),
                error=error,
            )
        )


def _run_guarded(run: Callable[[], None]) -> None:
    """Travail reporté : une erreur va dans la vue rapport, jamais dans la boucle de Qt."""
    try:
        run()
    except Exception:  # pylint: disable=broad-exception-caught
        App.Console.PrintError(traceback.format_exc())


def install_deferral() -> None:
    """Travaux reportés après l'opération en cours de FreeCAD (:mod:`.core.deferred`), par
    exemple une répétition vidée supprimée après la suppression de FreeCAD, jamais pendant (sa
    liste d'objets est lue d'avance)."""
    from PySide import QtCore

    deferred.defer_with(lambda run: QtCore.QTimer.singleShot(0, partial(_run_guarded, run)))


Gui.addWorkbench(MenuiserieWorkbench())
register_preferences()
install_deferral()
