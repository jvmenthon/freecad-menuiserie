# SPDX-License-Identifier: LGPL-2.1-or-later
"""Affichage de la pièce de bois : icône, couleur et texture du matériau (ADR 0004), édition au
double-clic. :class:`MaterialViewProvider` porte ce qui est commun avec la pièce en bois
(ADR 0020) : texture et couleur du matériau, propriété de vue ``MaterialColor``.

Contrat de persistance (ADR 0003) : le chemin de ce module, le nom de la classe et la propriété
de vue ``MaterialColor`` sont écrits dans les documents (``GuiDocument.xml``) ; ils ne changent
jamais. Le ViewProvider écrit la couleur diffuse de ``ShapeAppearance`` : le blanc de base quand
la texture est affichée, sinon ``MaterialColor`` ; seule exception, l'affichage temporaire du
panneau « Structure » (``gui/display_layers``, teinte de sélection rendue avant tout
enregistrement). La texture n'est jamais
enregistrée : elle est recalculée depuis la bibliothèque locale. Le panneau de tâche est importé
à l'édition seulement (il importe ce module).
"""

from __future__ import annotations

from typing import Any, ClassVar, Final

from freecad.menuiserie import icon_path
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.freecad_types import (
    HIDDEN,
    Document,
    DocumentObject,
    StatelessProxy,
)
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.library import get_library
from freecad.menuiserie.features.machined_part import is_machined_part
from freecad.menuiserie.features.repeat import is_copy
from freecad.menuiserie.gui import task_control
from freecad.menuiserie.gui.part_appearance import (
    FALLBACK_DIFFUSE,
    MATERIAL_COLOR,
    PartAppearance,
    from_bytes,
    to_bytes,
)

ViewObject = Any
Color = tuple[float, ...]

ICON: Final = "Menuiserie_WoodPart.svg"
# Propriétés de la pièce dont dépend l'apparence (la projection ne dépend pas des cotes).
_APPEARANCE_PROPERTIES: Final = frozenset({"MaterialId", "GrainDirection"})
_EDIT_REPEAT: Final = QT_TRANSLATE_NOOP("Menuiserie", "Modifier la répétition")
_MATERIAL_COLOR_TOOLTIP: Final = QT_TRANSLATE_NOOP(
    "App::Property",
    "Couleur du matériau, enregistrée au choix du matériau ; affichée quand aucune texture ne "
    "peut l'être.",
)


class PanelEditing(StatelessProxy):
    """Base des ViewProviders édités dans un panneau de tâche (mode 0) : début et fin
    d'édition, double-clic et sérialisation communs. Chaque ViewProvider fournit l'étape
    :meth:`open_panel`. FreeCAD n'enregistre que le chemin de la classe concrète."""

    def setEdit(self, vobj: ViewObject, mode: int) -> bool | None:
        """Mode 0 : panneau de tâche (:meth:`open_panel`), ou, pour une copie liée à une
        répétition, panneau « Modifier la répétition » (spécification § 2) ; les autres modes
        restent à FreeCAD."""
        if mode != 0:
            return None
        repeat = _repeat_of_copy(vobj.Object)
        if repeat is None:
            return self.open_panel(vobj)
        from freecad.menuiserie.gui.task_panels.repeat import start_editing

        return start_editing(repeat, vobj.Object)

    def setupContextMenu(self, vobj: ViewObject, menu: Any) -> None:
        """Menu contextuel d'une copie liée : « Modifier la répétition » en plus. Il ouvre le
        panneau directement, comme :meth:`setEdit` : la commande de l'atelier n'est enregistrée
        qu'à l'activation de l'atelier, or ce menu existe dès l'ouverture du document (J7)."""
        copy = vobj.Object
        repeat = _repeat_of_copy(copy)
        if repeat is not None:
            action = menu.addAction(translated(_EDIT_REPEAT))
            action.triggered.connect(lambda *_: self._edit_repeat(repeat, copy))

    @staticmethod
    def _edit_repeat(repeat: DocumentObject, copy: DocumentObject) -> None:
        """Panneau « Modifier la répétition » de ``copy``, sans passer par une commande."""
        from freecad.menuiserie.gui.task_panels.repeat import start_editing

        start_editing(repeat, copy)

    def unsetEdit(self, vobj: ViewObject, mode: int) -> bool | None:
        """Fin du mode 0 : le panneau est fermé."""
        return end_panel_edit(mode, _document_of(vobj))

    def doubleClicked(self, vobj: ViewObject) -> bool:
        """Double-clic : mode d'édition 0 ; refusé si un panneau de tâche est déjà ouvert."""
        return edit_by_double_click(vobj)

    def open_panel(self, vobj: ViewObject) -> bool | None:
        """Ouvre le panneau de l'objet de ``vobj`` : étape fournie par chaque ViewProvider."""
        raise NotImplementedError


class MaterialViewProvider(PanelEditing):
    """Base des ViewProviders d'une pièce qui porte un matériau (pièce de bois, pièce en bois) :
    couleur du matériau enregistrée dans ``MaterialColor``, texture de la bibliothèque locale
    (jamais enregistrée, recalculée par ``attach`` et ``finishRestoring``). Chaque sous-classe
    fixe son icône (:attr:`ICON_NAME`) et son panneau (:meth:`open_panel`) ; FreeCAD n'enregistre
    que le chemin de la classe concrète (ADR 0003).
    """

    ICON_NAME: ClassVar[str] = ICON

    def __init__(self, vobj: ViewObject) -> None:
        vobj.Proxy = self
        _ensure_material_color(vobj)
        _update_material_color(vobj.Object, vobj)
        self._refresh(vobj)

    def attach(self, vobj: ViewObject) -> None:
        """Garde le ViewObject (non enregistré) pour ``finishRestoring`` et insère les nœuds
        de texture, inactifs, avant le sélecteur de modes d'affichage."""
        self.vobj = vobj
        self._appearance = PartAppearance(vobj)

    @property
    def appearance(self) -> PartAppearance | None:
        """Nœuds de texture de la pièce (``None`` avant ``attach``)."""
        return getattr(self, "_appearance", None)

    def getIcon(self) -> str:
        """Icône de l'arbre de la sous-classe."""
        return icon_path(self.ICON_NAME)

    def updateData(self, obj: DocumentObject, prop: str) -> None:
        """Nouveau matériau ou sens du fil (hors restauration) : la couleur du matériau est
        enregistrée, puis la texture ou la couleur affichée."""
        if prop not in _APPEARANCE_PROPERTIES or "Restore" in obj.State:
            return
        if prop == "MaterialId":
            _update_material_color(obj, obj.ViewObject)
        self._refresh(obj.ViewObject)

    def onChanged(self, vobj: ViewObject, prop: str) -> None:
        """La couleur enregistrée est reportée sur la couleur diffuse, sauf sous une texture."""
        appearance: PartAppearance | None = getattr(self, "_appearance", None)
        if prop == MATERIAL_COLOR and appearance is not None:
            appearance.show_color(vobj, to_bytes(vobj.MaterialColor))

    def finishRestoring(self) -> None:
        """Recrée ``MaterialColor`` si le document est antérieur, puis réaffiche la texture
        de la bibliothèque locale ou, à défaut, la couleur enregistrée."""
        vobj = getattr(self, "vobj", None)
        if vobj is None:
            return
        _ensure_material_color(vobj)
        self._refresh(vobj)

    def _refresh(self, vobj: ViewObject) -> None:
        """Affiche la texture du matériau si elle est utilisable, sinon ``MaterialColor``.

        Sans effet tant que ``MaterialColor`` ou les nœuds de texture n'existent pas
        (attachement en cours) : ``__init__`` et ``finishRestoring`` rappellent cette méthode."""
        appearance: PartAppearance | None = getattr(self, "_appearance", None)
        if MATERIAL_COLOR in vobj.PropertiesList and appearance is not None:
            appearance.show(vobj, vobj.Object, to_bytes(vobj.MaterialColor))


class ViewProviderWoodPart(MaterialViewProvider):
    """ViewProvider de la pièce de bois. Chemin de module figé (ADR 0003).

    Sans état enregistré (``dumps`` renvoie ``None``) : la couleur est dans ``MaterialColor``,
    les nœuds de texture sont recréés par ``attach``.
    """

    def open_panel(self, vobj: ViewObject) -> bool | None:
        """Mode 0 (double-clic dans l'arbre ou la vue 3D) : panneau de tâche de la pièce."""
        from freecad.menuiserie.gui.task_panels.wood_part import start_editing

        return start_editing(vobj.Object)


def _repeat_of_copy(obj: DocumentObject) -> DocumentObject | None:
    """Répétition dont ``obj`` est une copie liée (ou dont la brute de la pièce usinée ``obj``
    est une copie), ``None`` sinon."""
    blank = obj.Base if is_machined_part(obj) else obj
    return blank.Repeat if is_copy(blank) else None


def _document_of(vobj: ViewObject) -> Document | None:
    """Document de l'objet de ``vobj`` (``None`` s'il est déjà détruit)."""
    try:
        return vobj.Object.Document
    except (AttributeError, ReferenceError, RuntimeError):
        return None


def end_panel_edit(mode: int, doc: Document | None) -> bool | None:
    """Fin du mode d'édition 0 (``unsetEdit``) : le panneau de la pièce est fermé ; les autres
    modes restent à FreeCAD (``None``)."""
    if mode != 0:
        return None
    if doc is None:
        return True  # objet détruit : le panneau est parti avec son document (ADR 0082)
    from freecad.menuiserie.gui.task_panels.base import finish_editing

    finish_editing(doc)
    return True


def edit_by_double_click(vobj: ViewObject) -> bool:
    """Double-clic : mode d'édition 0 de ``vobj``. Refusé si un panneau de tâche est ouvert :
    ``setEdit`` quitterait d'abord l'édition en cours, fermant son panneau sans « OK » ni
    « Annuler »."""
    if task_control.dialog_open(_document_of(vobj)):
        return False
    return bool(vobj.Document.setEdit(vobj.Object, 0))


def _ensure_material_color(vobj: ViewObject) -> None:
    """Ajoute ``MaterialColor`` (masquée) si elle manque, initialisée à la couleur diffuse."""
    if MATERIAL_COLOR in vobj.PropertiesList:
        return
    diffuse = _diffuse_color(vobj)
    vobj.addProperty("App::PropertyColor", MATERIAL_COLOR, "Matériau", _MATERIAL_COLOR_TOOLTIP)
    vobj.setEditorMode(MATERIAL_COLOR, HIDDEN)
    vobj.MaterialColor = from_bytes(to_bytes(diffuse))


def _update_material_color(obj: DocumentObject, vobj: ViewObject) -> None:
    """Couleur du matériau de la bibliothèque ; inconnu localement : valeur enregistrée gardée."""
    if MATERIAL_COLOR not in vobj.PropertiesList:
        return
    material = get_library().find(obj.MaterialId)
    if material is not None and to_bytes(vobj.MaterialColor) != material.color:
        vobj.MaterialColor = from_bytes(material.color)


def _diffuse_color(vobj: ViewObject) -> Color:
    """Couleur diffuse du premier matériau d'affichage ; gris clair si ``ShapeAppearance`` est
    vide (document altéré)."""
    appearance = vobj.ShapeAppearance
    if not appearance:
        return FALLBACK_DIFFUSE
    color: Color = tuple(appearance[0].DiffuseColor)
    return color
