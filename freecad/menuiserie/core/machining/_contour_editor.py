# SPDX-License-Identifier: LGPL-2.1-or-later
"""Contrôleur de l'édition du contour dans la vue 3D (spécification § 5 ter, lot U-g, maquette C).

Module privé, pur : la logique des gestes (saisir un point, le glisser, annuler avec Échap,
double-clic sur un côté, Suppr), sans Coin3D ni Qt, donc testable sans FreeCAD. La vue 3D n'est
connue que par l'interface :class:`Screen` (pixel ↔ plan de la face) ; les poignées de
``gui/contour_handles`` la réalisent et appellent ce contrôleur depuis leurs évènements.

Chaque geste produit un contour **contrôlé** (:func:`check_contour`) puis écrit par le rappel
``apply`` (qui lève ``ValueError`` si le document le refuse) : un geste qui rendrait le contour
impossible (côtés qui se recoupent, point hors de la brute) est refusé, le message est gardé
(:attr:`ContourEditor.message`) et la dernière forme valide reste.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Final, Protocol

from freecad.menuiserie.core._extrusion import Arc, Point2, Segment
from freecad.menuiserie.core.machining._contour_cut import (
    CONTOUR_FAMILY,
    ContourCut,
    check_contour,
    contour_extents,
    contour_points,
)
from freecad.menuiserie.core.machining._contour_edit import (
    SNAP_PX,
    Dimension,
    edge_dimensions,
    inserted_point,
    moved_point,
    nearest_edge,
    point_dimensions,
    removed_point,
    snapped,
)
from freecad.menuiserie.core.machining._errors import MachiningError
from freecad.menuiserie.core.machining._faces import PartSize
from freecad.menuiserie.core.machining._local_pixels import LocalPixels
from freecad.menuiserie.core.machining.constraint import (
    POINT_PREFIX,
    Constraint,
    constraint_of,
    point_name,
    points_inserted,
    points_removed,
)

__all__ = [
    "EDGE_PX",
    "HANDLE_PX",
    "ContourEditor",
    "ContourLayout",
    "Screen",
    "outline_of",
]

HANDLE_PX: Final = 9.0  # côté d'une poignée carrée, en pixels
GRAB_PX: Final = 11.0  # distance (pixels) en deçà de laquelle un clic saisit un point
EDGE_PX: Final = 6.0  # distance (pixels) en deçà de laquelle un double-clic vise un côté
LABEL_HALF_PX: Final = (22.0, 9.0)  # demi-largeur et demi-hauteur d'une étiquette de cote
ARC_STEPS: Final = 16  # segments par arc dans le tracé du contour
Apply = Callable[[ContourCut], None]


class Screen(Protocol):
    """La vue 3D vue par le contrôleur : pixels de la vue, mm dans le plan de la face (u, v)."""

    def to_screen(self, at: Point2) -> Point2:
        """Pixel où s'affiche le point ``at`` de la face."""

    def to_plane(self, pixel: Point2) -> Point2 | None:
        """Point (u, v) de la face sous le pixel ; ``None`` si la vue est de chant."""

    def mm(self, pixels: float) -> float:
        """Longueur en mm, sur la face, de ``pixels`` pixels."""


@dataclass(frozen=True)
class ContourLayout:
    """Ce que les poignées dessinent : tracé du contour (arcs échantillonnés), points, point
    actif, cotes des côtés et cotes du point actif."""

    outline: tuple[Point2, ...]
    points: tuple[Point2, ...]
    active: int
    edges: tuple[Dimension, ...]
    point_dims: tuple[Dimension, ...]


@dataclass(frozen=True)
class _Drag:
    index: int
    origin: ContourCut  # contour au début du geste, rétabli par Échap
    fixed: tuple[str, ...]  # cotes fixées au début du geste, rétablies par Échap
    grab: Point2  # écart entre le point et le curseur à la saisie (mm)


def _no_lock_span(_text: str) -> tuple[float, float]:
    """Cadenas inconnu (contrôleur sans vue) : aucune zone (début après la fin)."""
    return (1.0, -1.0)


def default_size(_text: str, _padlock: bool) -> Point2:
    """Taille d'étiquette par défaut (pixels), sans vue qui la mesure."""
    return 2 * LABEL_HALF_PX[0], 2 * LABEL_HALF_PX[1]


def outline_of(cut: ContourCut, size: PartSize) -> tuple[Point2, ...]:
    """Tracé du contour arrondi (arcs en ``ARC_STEPS`` segments) ; le polygone des points
    s'il est impossible."""
    try:
        elements = check_contour(cut, size)
    except MachiningError:
        return contour_points(cut, size)
    trace: list[Point2] = []
    for element in elements:
        if isinstance(element, Segment):
            trace.append(element.start)
        elif isinstance(element, Arc):
            step = (element.last - element.first) / ARC_STEPS
            trace += [element.point(element.first + step * rank) for rank in range(ARC_STEPS)]
    return tuple(trace)


class ContourEditor:
    """Contour en cours d'édition et gestes sur ses points.

    ``apply`` écrit un contour dans le document (``ValueError`` : refusé) ; ``explain`` rend le
    texte (traduit) d'une erreur de calcul ; ``changed`` est rappelé après chaque changement du
    contour ou du point actif ; ``focus`` après un clic sur une cote (axe 0 : u, 1 : v)."""

    def __init__(
        self,
        cut: ContourCut,
        size: PartSize,
        apply: Apply,
        explain: Callable[[Exception], str] = str,
    ) -> None:
        self.cut, self.size, self.active = cut, size, 0
        self.fixed: tuple[str, ...] = ()  # cotes fixées (tapées dans le panneau)
        self.message = ""  # dernier refus, vide si le dernier geste a réussi
        self.changed: Callable[[], None] = lambda: None
        self.focus: Callable[[int], None] = lambda _axis: None
        # taille à l'écran (pixels) de l'étiquette d'un texte (avec cadenas ou non), puis début et
        # fin du cadenas depuis son centre
        self.label_size: Callable[[str, bool], Point2] = default_size
        self.lock_span: Callable[[str], tuple[float, float]] = _no_lock_span
        self._apply, self._explain = apply, explain
        self._drag: _Drag | None = None

    # --- État -------------------------------------------------------------------------------

    @property
    def dragging(self) -> bool:
        """Vrai pendant le glissement d'un point."""
        return self._drag is not None

    @property
    def extents(self) -> tuple[float, float]:
        """Étendues (u, v) de la face du contour."""
        return contour_extents(self.size, self.cut.face)

    def constraint(self) -> Constraint:
        """État du contour : ses points posés ou tirés à la souris sont libres, ceux dont une
        coordonnée a été tapée sont fixés sur cette coordonnée."""
        values = {"Family": CONTOUR_FAMILY, "ShapePoints": self.cut.points}
        return constraint_of(values, self.fixed)

    def free_axes(self) -> frozenset[tuple[int, int]]:
        """Cotes libres, en (rang du point, axe) : 0 pour u, 1 pour v."""
        return self._axes(self.constraint().free)

    def fixed_axes(self) -> frozenset[tuple[int, int]]:
        """Cotes fixées, en (rang du point, axe) : 0 pour u, 1 pour v."""
        return self._axes(self.constraint().fixed)

    @staticmethod
    def _axes(names: tuple[str, ...]) -> frozenset[tuple[int, int]]:
        found = (name[len(POINT_PREFIX) :].split("].") for name in names)
        return frozenset((int(rank), "uv".index(axis)) for rank, axis in found)

    def points(self) -> tuple[Point2, ...]:
        """Positions (u, v) des points, en mm."""
        return contour_points(self.cut, self.size)

    def layout(self) -> ContourLayout:
        """Dessin du contour, de ses points et de ses cotes."""
        points = self.points()
        return ContourLayout(
            outline_of(self.cut, self.size),
            points,
            self.active,
            edge_dimensions(points),
            point_dimensions(self.cut, self.size, self.active),
        )

    def select(self, index: int) -> None:
        """Point ``index`` actif (sans effet s'il n'existe pas)."""
        if 0 <= index < len(self.cut.points) and index != self.active:
            self.active = index
            self.changed()

    # --- Écriture ---------------------------------------------------------------------------

    def propose(self, cut: ContourCut, fixed: Iterable[str] | None = None) -> bool:
        """``cut`` remplace le contour s'il est possible et accepté par le document ; sinon le
        message dit pourquoi et le contour reste. ``fixed`` : nouvelles cotes fixées (inchangées
        si absent). Vrai si le contour a changé."""
        before = self.fixed
        if fixed is not None:
            self.fixed = tuple(dict.fromkeys(fixed))
        try:
            check_contour(cut, self.size)
            self._apply(cut)
        except ValueError as error:  # MachiningError en est une : refus du calcul ou du document
            self.fixed = before
            self.message = self._explain(error)
            self.changed()
            return False
        self.cut, self.message = cut, ""
        self.active = min(self.active, len(cut.points) - 1)
        self.changed()
        return True

    def dismiss_message(self) -> None:
        """Le dernier refus est oublié : la saisie qui suit redonne le contour valide affiché."""
        if self.message:
            self.message = ""
            self.changed()

    # --- Gestes -----------------------------------------------------------------------------

    def press(self, screen: Screen, pixel: Point2) -> bool:
        """Bouton enfoncé : saisit le point sous le curseur, ou donne le focus à la cote sous le
        curseur. Vrai si le clic est consommé (sinon il revient à la vue)."""
        local = LocalPixels(screen, pixel)  # écarts lus comme le glissement, sans to_screen
        distances = [local.distance(point) for point in self.points()]
        index = min(range(len(distances)), key=distances.__getitem__, default=None)
        if index is not None and distances[index] <= GRAB_PX:
            at = local.at
            point = self.points()[index]
            grab = (0.0, 0.0) if at is None else (point[0] - at[0], point[1] - at[1])
            self.active = index
            held = {axis for axis in (0, 1) if point_name(index, axis) in self.fixed}
            if len(held) < 2:  # deux coordonnées fixées : la poignée est grisée, pas tirée
                self._drag = _Drag(index, self.cut, self.fixed, grab)
            self.changed()
            return True
        return self._press_label(local)

    def _press_label(self, local: LocalPixels) -> bool:
        """Clic sur une cote : celle du point actif donne le focus à son champ ; celle d'un côté
        active le point où il aboutit (son champ « le long » reçoit le focus)."""
        layout, fixed = self.layout(), self.fixed_axes()
        for axis, dimension in enumerate(layout.point_dims):
            held = (self.active, axis) in fixed
            if self._on_label(local, dimension, self.label_size(dimension.text, True)):
                if self._on_lock(local, dimension):  # cadenas fermé : libère ; ouvert : fixe
                    (self.release_axis if held else self.fix_axis)(axis)
                else:
                    self.focus(axis)
                return True
        for index, dimension in enumerate(layout.edges):
            if self._on_label(local, dimension, default_size(dimension.text, False)):
                self.select((index + 1) % len(layout.points))
                self.focus(0)
                return True
        return False

    @staticmethod
    def _on_label(local: LocalPixels, dimension: Dimension, size: Point2) -> bool:
        return local.within(dimension.middle, size[0] / 2, size[1] / 2)

    def _on_lock(self, local: LocalPixels, dimension: Dimension) -> bool:
        """Vrai si le curseur est sur le cadenas de l'étiquette de ``dimension``."""
        gap = local.offset(dimension.middle)  # étiquette moins curseur
        start, end = self.lock_span(dimension.text)
        return gap is not None and start <= -gap[0] <= end

    def release_axis(self, axis: int) -> bool:
        """Cadenas ouvert : la coordonnée ``axis`` (0 : u, 1 : v) du point actif n'est plus fixée.
        Vrai si le contour a été réécrit."""
        name = point_name(self.active, axis)
        return self.propose(self.cut, [other for other in self.fixed if other != name])

    def fix_axis(self, axis: int) -> bool:
        """Cadenas ouvert cliqué : la coordonnée ``axis`` du point actif est fixée à sa valeur du
        moment (sans la retaper). Vrai si le contour a été réécrit."""
        name = point_name(self.active, axis)
        return self.propose(self.cut, [*self.fixed, name])

    def move(self, screen: Screen, pixel: Point2) -> bool:
        """Curseur déplacé : le point saisi suit, aimanté au millimètre, aux bords, au milieu et
        aux autres points. Vrai si un glissement est en cours (évènement consommé)."""
        drag = self._drag
        if drag is None:
            return False
        at = screen.to_plane(pixel)
        if at is not None:
            target = (at[0] + drag.grab[0], at[1] + drag.grab[1])
            others = [p for rank, p in enumerate(self.points()) if rank != drag.index]
            where = snapped(target, self.extents, screen.mm(SNAP_PX), others)
            kept = self.points()[drag.index]
            held = [point_name(drag.index, axis) in self.fixed for axis in (0, 1)]
            where = (kept[0] if held[0] else where[0], kept[1] if held[1] else where[1])
            self.propose(moved_point(self.cut, self.size, drag.index, where))
        return True

    def release(self) -> bool:
        """Bouton relâché : fin du glissement. Vrai s'il y en avait un."""
        was, self._drag = self._drag is not None, None
        return was

    def escape(self) -> bool:
        """Échap : le glissement en cours est annulé (le point revient). Vrai s'il y en avait un."""
        drag, self._drag = self._drag, None
        if drag is None:
            return False
        self.propose(drag.origin, drag.fixed)
        return True

    def double_click(self, screen: Screen, pixel: Point2) -> bool:
        """Double-clic sur un côté : un point y est ajouté (et devient actif). Vrai si un côté est
        visé (sinon le double-clic revient à la vue)."""
        local = LocalPixels(screen, pixel)  # écarts en pixels, lus comme le glissement
        at = local.at
        if at is None:
            return False
        edge, _distance, foot = nearest_edge(self.points(), at)
        to_foot = local.offset(foot)
        if to_foot is None or math.hypot(*to_foot) > EDGE_PX:
            return False
        for point in self.points():  # trop près d'un point : c'est lui qu'on vise
            gap = local.offset(point)
            if gap is None or math.dist(gap, to_foot) <= GRAB_PX:
                return False
        where = (round(foot[0], 2), round(foot[1], 2))
        inserted = inserted_point(self.cut, self.size, edge, where)
        if self.propose(inserted, points_inserted(self.fixed, edge + 1)):
            self.active = edge + 1
            self.changed()
        return True

    def delete_active(self) -> bool:
        """Suppr : le point actif est retiré (refusé s'il n'en resterait que deux). Vrai si le
        contour a changé."""
        try:
            removed = removed_point(self.cut, self.active)
            return self.propose(removed, points_removed(self.fixed, self.active))
        except MachiningError as error:
            self.message = self._explain(error)
            self.changed()
            return False
