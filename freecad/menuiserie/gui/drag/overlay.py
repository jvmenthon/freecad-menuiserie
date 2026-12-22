# SPDX-License-Identifier: LGPL-2.1-or-later
"""Incrustation Coin des flèches, poignées (étiquettes de cote, ADR 0068), anneaux de rotation et
guides aimantés (SM-c, ADR 0021, RO-d, ADR 0025).

Un seul nœud (``SoAnnotation`` nommé :data:`NODE_NAME`) est posé sur la racine de la vue puis
retiré ; rien n'est écrit dans le document. Il est invisible pour la sélection de FreeCAD
(``SoPickStyle.UNPICKABLE``). C'est le seul module du glissement qui importe pivy.
"""

from __future__ import annotations

import contextlib
from traceback import format_exc
from typing import Any, Final

import FreeCAD as App
from pivy import coin

from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.render_frame import RenderFrame
from freecad.menuiserie.gui.drag import frames
from freecad.menuiserie.gui.drag.badges import badge_pixels, knob_pixels
from freecad.menuiserie.gui.drag.drawing import Badge, Dots, Drawing, Knob, Label, Solid, Stroke

__all__ = ["NODE_NAME", "Overlay"]

NODE_NAME: Final = "MenuiserieDrag"
LABEL_PX: Final = 18  # taille du texte de l'angle
_FIXED: Final = 3  # enfants posés par Overlay.__init__ (style, éclairage, sonde), gardés
SoNode = Any


def _stroke_node(stroke: Stroke) -> SoNode:
    node = coin.SoSeparator()
    color = coin.SoBaseColor()
    color.rgb.setValue(*stroke.color)
    style = coin.SoDrawStyle()
    style.lineWidth = stroke.width
    points = [p for line in stroke.lines for p in line]
    coordinates = coin.SoCoordinate3()
    coordinates.point.setValues(0, len(points), [(p.x, p.y, p.z) for p in points])
    lines = coin.SoLineSet()
    lines.numVertices.setValues(0, len(stroke.lines), [len(line) for line in stroke.lines])
    for child in (color, style, coordinates, lines):
        node.addChild(child)
    return node


def _dots_node(dots: Dots) -> SoNode:
    node = coin.SoSeparator()
    color = coin.SoBaseColor()
    color.rgb.setValue(*dots.color)
    style = coin.SoDrawStyle()
    style.pointSize = dots.size
    coordinates = coin.SoCoordinate3()
    coordinates.point.setValues(0, len(dots.points), [(p.x, p.y, p.z) for p in dots.points])
    for child in (color, style, coordinates, coin.SoPointSet()):
        node.addChild(child)
    return node


def _solid_node(solid: Solid) -> SoNode:
    node = coin.SoSeparator()
    if solid.transparency > 0:  # secteur d'un anneau : fondu avec la scène
        kind = coin.SoTransparencyType()
        kind.value = coin.SoTransparencyType.BLEND
        color = coin.SoMaterial()
        color.diffuseColor.setValue(*solid.color)
        color.transparency.setValue(solid.transparency)
        node.addChild(kind)
    else:
        color = coin.SoBaseColor()
        color.rgb.setValue(*solid.color)
    points = [p for face in solid.faces for p in face]
    coordinates = coin.SoCoordinate3()
    coordinates.point.setValues(0, len(points), [(p.x, p.y, p.z) for p in points])
    faces = coin.SoFaceSet()
    faces.numVertices.setValues(0, len(solid.faces), [len(face) for face in solid.faces])
    for child in (color, coordinates, faces):
        node.addChild(child)
    return node


def _label_node(label: Label) -> SoNode:
    node = coin.SoSeparator()
    color = coin.SoBaseColor()
    color.rgb.setValue(*label.color)
    font = coin.SoFont()
    font.size = LABEL_PX
    place = coin.SoTranslation()
    place.translation.setValue(label.position.x, label.position.y, label.position.z)
    text = coin.SoText2()
    lines = label.text.split("\n")  # une ligne par chaîne (cote, puis message d'un refus)
    text.string.setValues(0, len(lines), lines)
    for child in (color, font, place, text):
        node.addChild(child)
    return node


def _image_node(position: Vec3, picture: tuple[int, int, bytes]) -> SoNode:
    """Image peinte par Qt (largeur, hauteur, pixels RVBA), centrée sur ``position``, à taille
    fixe à l'écran."""
    width, height, pixels = picture
    node = coin.SoSeparator()
    place = coin.SoTranslation()
    place.translation.setValue(position.x, position.y, position.z)
    image = coin.SoImage()
    image.vertAlignment = coin.SoImage.HALF
    image.horAlignment = coin.SoImage.CENTER
    image.image.setValue(coin.SbVec2s(width, height), 4, pixels)
    for child in (place, image):
        node.addChild(child)
    return node


def _badge_node(badge: Badge) -> SoNode:
    """Étiquette d'une poignée (ADR 0068)."""
    picture = badge_pixels(badge.name, badge.text, badge.state, badge.axis, badge.scale)
    return _image_node(badge.position, picture)


def _knob_node(knob: Knob) -> SoNode:
    """Rond d'une face de poignée, à la couleur de son étiquette (ADR 0068)."""
    picture = knob_pixels(knob.axis, knob.locked, knob.hot, knob.scale, knob.angle)
    return _image_node(knob.position, picture)


def _pair(vector: Any) -> tuple[float, float]:
    """Les deux composantes d'un ``SbVec2s`` ou ``SbVec2f`` de Coin."""
    first, second = vector.getValue()
    return float(first), float(second)


def _frame(action: Any) -> RenderFrame:
    """Matrice et zone d'affichage avec lesquelles Coin dessine, lues dans l'état du rendu."""
    state = action.getState()
    volume = coin.SoViewVolumeElement.get(state)
    region = coin.SoViewportRegionElement.get(state)
    matrix = volume.getMatrix()  # scène entière : le placement d'un nœud local n'y entre pas
    return RenderFrame(
        tuple(float(value) for row in matrix.getValue() for value in row),
        _pair(region.getViewportOriginPixels()),
        _pair(region.getViewportSizePixels()),
        _pair(region.getWindowSize()),
    )


class _Probe:
    """Sonde de rendu (``SoCallback``) : à chaque dessin de la vue, retient sa projection sous la
    clé ``key`` (:mod:`~freecad.menuiserie.gui.drag.frames`). Ne lève jamais : elle est appelée
    au milieu du rendu de FreeCAD."""

    warned = False

    def __init__(self, key: int | None) -> None:
        self.key = key
        frames.hold(key)
        self.node = coin.SoCallback()
        self.node.setCallback(self._seen)

    def _seen(self, _data: Any, action: Any) -> None:
        try:
            if action.isOfType(coin.SoGLRenderAction.getClassTypeId()):
                frames.record(self.key, _frame(action))
        except Exception:  # pylint: disable=broad-exception-caught  # rendu : rien ne remonte
            if not _Probe.warned:  # une seule fois par session : la projection de FreeCAD sert
                _Probe.warned = True
                App.Console.PrintLog(format_exc())


class Overlay:
    """Incrustation posée sur la racine ``root`` d'une vue 3D (ou sur un nœud qui la place, comme
    le repère de la pièce en bois) ; son nœud porte le nom ``name`` ; :meth:`remove` la retire."""

    def __init__(self, root: SoNode, name: str = NODE_NAME) -> None:
        self._root: SoNode | None = root
        self._node = coin.SoAnnotation()
        self._node.setName(name)
        pick = coin.SoPickStyle()
        pick.style = coin.SoPickStyle.UNPICKABLE
        light = coin.SoLightModel()
        light.model = coin.SoLightModel.BASE_COLOR
        self._probe = _Probe(frames.node_key(root))
        self._node.addChild(pick)
        self._node.addChild(light)
        self._node.addChild(self._probe.node)
        root.addChild(self._node)

    def draw(self, drawing: Drawing) -> None:
        """Remplace le dessin par ``drawing``."""
        while self._node.getNumChildren() > _FIXED:
            self._node.removeChild(_FIXED)
        for stroke in drawing.strokes:
            self._node.addChild(_stroke_node(stroke))
        for dots in drawing.dots:
            self._node.addChild(_dots_node(dots))
        for solid in drawing.solids:
            self._node.addChild(_solid_node(solid))
        for label in drawing.labels:
            self._node.addChild(_label_node(label))
        for knob in drawing.knobs:  # après les faces : la face allumée ne les teinte pas
            self._node.addChild(_knob_node(knob))
        for badge in drawing.badges:  # en dernier : par-dessus les traits
            self._node.addChild(_badge_node(badge))

    def remove(self) -> None:
        """Retire l'incrustation de la vue (sans effet si elle n'y est plus)."""
        root, self._root = self._root, None
        frames.release(self._probe.key)
        with contextlib.suppress(RuntimeError):  # vue déjà détruite (document fermé)
            if root is not None and root.findChild(self._node) >= 0:
                root.removeChild(self._node)

    def shows(self) -> bool:
        """Vrai si l'incrustation est posée et porte un dessin."""
        return self._root is not None and self._node.getNumChildren() > _FIXED
