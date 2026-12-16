# SPDX-License-Identifier: LGPL-2.1-or-later
"""La vue 3D vue par le glissement : rayon de la souris, projection en pixels, tolérance en mm.

Adaptateur mince sur la vue de FreeCAD (``Gui.activeView()``) ; les pixels sont ceux de FreeCAD
(origine en bas à gauche, voir ``view_pixels.view_point``). Rien n'est gardé au-delà de la vie de
la session.
"""

from __future__ import annotations

import math
from typing import Any

import FreeCAD as App

from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.magnet import Ray, mm_per_pixel, mouse_ray
from freecad.menuiserie.core.render_frame import RenderFrame
from freecad.menuiserie.features.snap_geometry import to_vec3
from freecad.menuiserie.gui.drag import frames
from freecad.menuiserie.gui.view_pixels import render_ratio

__all__ = ["ViewPort"]

Point = tuple[float, float]
MAX_SCALE = 8.0  # rapport de pixels plausible au plus (au-delà : 1)
PROBE_MM = 100.0  # segment de référence de la mesure de l'échelle


class ViewPort:
    """Vue 3D de FreeCAD : ``view`` doit offrir ``getPoint``, ``getPointOnScreen``,
    ``getViewDirection``, ``getCameraType``, ``getCameraNode`` et ``getSceneGraph``.

    Pixels comme ceux de Coin : origine en bas à gauche, comme les fractions de
    :meth:`RenderFrame.to_unit` (aucun retournement vertical)."""

    def __init__(self, view: Any) -> None:
        self.view = view

    def _camera(self) -> Vec3 | None:
        """Position de la caméra en perspective, ``None`` en caméra orthogonale."""
        if "persp" not in str(self.view.getCameraType()).lower():
            return None
        x, y, z = self.view.getCameraNode().position.getValue().getValue()
        return Vec3(float(x), float(y), float(z))

    def direction(self) -> Vec3:
        """Direction de la vue, de la caméra vers la scène."""
        return to_vec3(self.view.getViewDirection())

    def _drawn(self) -> tuple[RenderFrame, float, float] | None:
        """Dernier rendu de la vue (projection relue pendant le dessin, ``overlay.py``) et taille
        de la vue en pixels de FreeCAD ; ``None`` avant tout rendu sondé."""
        try:
            frame = frames.latest(frames.node_key(self.view.getSceneGraph()))
            width, height = (float(size) for size in self.view.getSize())
        except (AttributeError, RuntimeError, TypeError, ValueError):
            return None
        if frame is None or not (width > 0 and height > 0):
            return None
        return frame, width, height

    def ray(self, point: Point) -> Ray:
        """Rayon de la souris au pixel ``point`` : tiré de la projection avec laquelle Coin a
        dessiné la vue (traces de jv du 2026-12-16), sinon de ``getPoint`` de FreeCAD."""
        drawn = self._drawn()
        if drawn is not None:
            frame, width, height = drawn
            ends = frame.from_unit((point[0] / width, point[1] / height))
            if ends is not None and ends[0] != ends[1]:
                return Ray(ends[0], ends[1] - ends[0])
        focal = to_vec3(self.view.getPoint(int(point[0]), int(point[1])))
        return mouse_ray(focal, self.direction(), self._camera())

    def project(self, position: Vec3) -> Point:
        """Pixel où ``position`` (mm, global) est dessiné : d'après la projection relue pendant le
        rendu, qui fait foi (sous Windows, ``getPointOnScreen`` peut s'en écarter), sinon d'après
        ``getPointOnScreen``."""
        drawn = self._drawn()
        if drawn is not None:
            frame, width, height = drawn
            unit = frame.to_unit(position)
            if unit is not None and all(math.isfinite(value) for value in unit):
                return unit[0] * width, unit[1] * height
        x, y = self.view.getPointOnScreen(App.Vector(position.x, position.y, position.z))
        return float(x), float(y)

    def mm(self, at: Vec3, pixels: float) -> float:
        """Longueur en mm de ``pixels`` pixels à la profondeur du point ``at`` (jamais nulle) :
        mesurée sur la projection d'un segment de 100 mm parallèle à l'écran, donc exacte pour
        la caméra orthogonale comme en perspective."""
        view = self.direction()
        side = Vec3(view.y, -view.x, 0.0)  # perpendiculaire à la vue et au haut du document
        if math.hypot(side.x, side.y) < 1e-6:
            side = Vec3(1.0, 0.0, 0.0)
        norm = math.hypot(side.x, side.y)
        end = Vec3(at.x + PROBE_MM * side.x / norm, at.y + PROBE_MM * side.y / norm, at.z)
        (x0, y0), (x1, y1) = self.project(at), self.project(end)
        on_screen = math.hypot(x1 - x0, y1 - y0)
        return mm_per_pixel(at, end, pixels / on_screen) if on_screen > 0 else PROBE_MM

    def scale(self) -> float:
        """Rapport de pixels de l'écran de la vue (1 sur un écran ordinaire) : les étiquettes des
        poignées gardent leur taille sur un écran haute définition. Lu sur la taille du rendu
        (``view_pixels.render_ratio``), qui fait foi même quand le widget annonce 1 ; le rapport
        en hauteur, celle des étiquettes (les deux sont égaux, sauf rendu déformé)."""
        try:
            ratio = float(render_ratio(self.view.graphicsView().viewport(), self.view)[1])
        except (AttributeError, RuntimeError, TypeError):
            return 1.0
        return ratio if math.isfinite(ratio) and 0 < ratio <= MAX_SCALE else 1.0

    def scene_graph(self) -> Any:
        """Racine Coin de la vue."""
        return self.view.getSceneGraph()
