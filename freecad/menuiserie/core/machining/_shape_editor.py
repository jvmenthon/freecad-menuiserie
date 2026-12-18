# SPDX-License-Identifier: LGPL-2.1-or-later
"""Contrôleur de la forme d'un perçage ou d'une découpe dans la vue 3D (retour de jv du
2026-12-10, maquette D).

Module privé, pur : sans Coin3D ni Qt, testable sans FreeCAD. La vue 3D n'est connue que par
l'interface :class:`~freecad.menuiserie.core.machining.Screen` (pixel ↔ plan de la face), comme
pour le contour. Il travaille sur le **dictionnaire des valeurs du panneau** (celui de
``_form_values``) et rend des valeurs modifiées au rappel ``apply`` :

- une cote **fixée** (cadenas, ADR 0088) ne change jamais à la souris : le centre ne glisse que
  sur ses axes libres, une poignée de taille ou de rotation dont la cote est fixée n'est pas
  saisie (la vue la grise) ;
- une poignée au centre (le point de pose de la forme) la **déplace**, aimantée au millimètre,
  aux bords et au milieu de la pièce ;
- une poignée au milieu de chaque côté de sa boîte **change sa taille**, le côté opposé restant
  en place (formes à cotes proportionnelles seulement, sans rotation) ;
- une poignée ronde au bout d'une tige, au-dessus de la forme, la **fait tourner** autour de son
  point de pose, aimantée tous les 15° (au degré avec Maj), avec une cote d'angle (maquette E) ;
- quatre **cotes de position** (gauche, droite, bas, haut) mesurées depuis le centre de la forme
  (:attr:`ShapeEditor.from_center`, par défaut) ou depuis son bord extérieur, et deux cotes de
  taille. Une cote cliquée se tape (:meth:`ShapeEditor.type_value`) ; une cote de position fixe
  alors le bord de la pièce depuis lequel la position se mesure (« Du début » ou « De la fin »).

Un geste refusé par le calcul ou par le document garde la dernière forme valide et son message.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final

from freecad.menuiserie.core._extrusion import Point2
from freecad.menuiserie.core.machining._contour_edit import SNAP_PX
from freecad.menuiserie.core.machining._contour_editor import GRAB_PX, Screen
from freecad.menuiserie.core.machining._cutout_params import Cutout
from freecad.menuiserie.core.machining._drilling import Drilling
from freecad.menuiserie.core.machining._faces import PartSize
from freecad.menuiserie.core.machining._form_values import description_of
from freecad.menuiserie.core.machining._label_spread import Rect, default_label_size
from freecad.menuiserie.core.machining._local_pixels import LocalPixels
from freecad.menuiserie.core.machining._shape_box import (
    MIN_SIZE_MM,
    ShapeBox,
    centre_targets,
    resized,
    shape_bounds,
    shape_box,
    snap,
    with_centre,
)
from freecad.menuiserie.core.machining._shape_fixed import (
    LockedHandle,
    drag_names,
    handle_kind,
    is_locked,
    typed_names,
)
from freecad.menuiserie.core.machining._shape_layout import (
    DimKey,
    ShapeLayout,
    dim_value,
    shape_layout,
)
from freecad.menuiserie.core.machining._shape_relative import relative_text, with_relative_texts
from freecad.menuiserie.core.machining._shape_rotation import (
    dragged_angle,
    grab_offset,
    with_rotation,
)
from freecad.menuiserie.core.machining._shape_typing import ShapeTyping
from freecad.menuiserie.core.machining.constraint import (
    FIXED_PROPERTY,
    Constraint,
    constraint_of,
    merged_fixed,
)
from freecad.menuiserie.core.machining.relative import Relative, RelativeHooks

__all__ = ["DimKey", "ShapeEditor", "ShapeLayout"]  # DimKey, ShapeLayout : _shape_layout

Values = dict[str, Any]
Apply = Callable[[Values], None]
LABEL_MARGIN_PX: Final = 3.0  # marge autour d'une étiquette pour la cliquer


@dataclass(frozen=True)
class _Drag:
    key: DimKey | None  # None : déplacement par le centre ; ANGLE : rotation ; sinon le côté
    origin: Values  # valeurs au début du geste, rétablies par Échap
    grab: Point2  # écart entre le centre et le curseur à la saisie (mm)
    turn: float = 0.0  # écart entre la tige et le curseur à la saisie (degrés)
    fixed: frozenset[str] = frozenset()  # cotes fixées au début du geste : la souris n'y touche pas


class ShapeEditor:
    """Forme en cours d'édition et gestes dans la vue 3D.

    ``apply`` écrit des valeurs (``ValueError`` : refusées) ; ``explain`` rend le texte (traduit)
    d'une erreur ; ``changed`` est rappelé après chaque changement ; ``edit`` après un clic sur
    une cote (la clé de la cote et sa valeur, pour un champ de saisie dans la vue)."""

    def __init__(
        self,
        values: Values,
        size: PartSize,
        apply: Apply,
        explain: Callable[[Exception], str] = str,
    ) -> None:
        self.values, self.size = dict(values), size
        self._from_center = True  # cotes de position depuis le centre (sinon depuis le bord)
        self.message = ""
        self.changed: Callable[[], None] = lambda: None
        self.edit: Callable[[DimKey, float], None] = lambda _key, _value: None
        # taille à l'écran (pixels) de l'étiquette d'une cote, d'après sa clé et son texte
        self.label_size: Callable[[DimKey, str], Point2] = default_label_size
        # vue en pixels (gauche, bas, droite, haut) où les étiquettes restent ; None : inconnue
        self.view_bounds: Callable[[], Rect | None] = lambda: None
        self._apply, self._explain = apply, explain
        self._drag: _Drag | None = None
        self.relative = RelativeHooks()  # cotes relatives du document
        self.state: Callable[[], Constraint] | None = None  # état lu dans le document (lot C-c)
        self.typed: tuple[str, ...] = ()  # cotes saisies pendant la proposition en cours
        # début et fin (pixels, depuis le centre de l'étiquette) du cadenas d'une cote fixée
        self.lock_span: Callable[[DimKey, str], tuple[float, float]] = lambda _key, _text: (0, 0)
        # cotes libérées par le cadenas : rend le message d'un refus (vide : libérées)
        self.unlock: Callable[[tuple[str, ...]], str] = lambda names: self._typing.unlock(names)
        self._typing = ShapeTyping(self)
        self._applying = False  # vrai pendant l'écriture des valeurs proposées
        # dernière disposition calculée pour l'écran, avec les valeurs et la case d'alors
        self._shown: tuple[Values, bool, ShapeLayout] | None = None

    # --- État -------------------------------------------------------------------------------

    @property
    def from_center(self) -> bool:
        """Vrai si les cotes de position se mesurent depuis le centre (sinon depuis le bord) ;
        se change par :meth:`set_from_center`."""
        return self._from_center

    @property
    def dragging(self) -> bool:
        """Vrai pendant un glissement."""
        return self._drag is not None

    def constraint(self) -> Constraint:
        """État de la forme : celui du document si le panneau le fournit (expressions et
        références comprises), sinon calculé d'après les valeurs."""
        if self.state is not None:
            return self.state()
        return constraint_of(self.values, self.values.get(FIXED_PROPERTY, ()))

    def free_keys(self) -> frozenset[DimKey]:
        """Étiquettes de cote dont la cote est libre (la souris la change)."""
        return self._keys_of(self.constraint().free)

    def fixed_keys(self) -> frozenset[DimKey]:
        """Étiquettes de cote dont la cote est fixée (cadenas fermé)."""
        return self._keys_of(self.constraint().fixed)

    def _keys_of(self, names: tuple[str, ...]) -> frozenset[DimKey]:
        box, wanted = self.box(), set(names)
        return frozenset(
            key for key in DimKey if (own := typed_names(key, box)) and wanted.issuperset(own)
        )

    def locked_handles(self) -> frozenset[DimKey | None]:
        """Poignées qui ne se tirent pas (grisées dans la vue) : ``None`` le centre, la clé d'un
        côté, ``ANGLE`` la rotation."""
        box, fixed = self.box(), set(self.constraint().fixed)
        layout = self.layout()
        if box is None or layout is None:
            return frozenset()
        keys = [None, *(key for key, _point in layout.sides)]
        keys += [] if layout.stem is None else [DimKey.ANGLE]
        return frozenset(key for key in keys if is_locked(key, box, fixed))

    def box(self) -> ShapeBox | None:
        """Boîte de la forme, ``None`` si l'usinage n'en a pas."""
        return shape_box(self.values, self.size)

    def reset(self, values: Values) -> None:
        """Valeurs saisies ailleurs (le panneau) : elles remplacent celles du contrôleur. Pendant
        :meth:`propose` (le panneau les relit en écrivant), le changement n'est annoncé qu'une
        fois, à la fin de la proposition."""
        self.values = dict(values)
        if not self._applying:
            self.changed()

    def set_from_center(self, from_center: bool) -> None:
        """Cotes de position depuis le centre (vrai) ou depuis le bord extérieur de la forme."""
        if from_center != self._from_center:
            self._from_center = from_center
            self.changed()

    def value(self, key: DimKey) -> float:
        """Valeur affichée de la cote ``key`` (0 sans forme)."""
        box = self.box()
        return 0.0 if box is None else dim_value(box, key, self._from_center)

    def layout(self, screen: Screen | None = None) -> ShapeLayout | None:
        """Dessin de la forme et de ses cotes, les cotes de taille écartées de la forme à
        l'écran ``screen`` (collées sans écran) ; ``None`` sans forme."""
        box = self.box()
        if box is None:
            return None
        bounds = None if screen is None else self.view_bounds()
        layout = shape_layout(box, self.values, self._from_center, screen, self.label_size, bounds)
        layout = with_relative_texts(
            layout, box, self.values, self._from_center, self.relative.read
        )
        if screen is not None:
            self._shown = (dict(self.values), self._from_center, layout)
        return layout

    def relative_text(self, key: DimKey) -> str:
        """« 1/3 » ou « 50 % » pour l'étiquette de la cote ``key`` ; vide : des mm."""
        return relative_text(key, self.box(), self.values, self._from_center, self.relative.read)

    def _last_shown(self) -> ShapeLayout | None:
        """Disposition calculée pour l'écran si la forme n'a pas changé depuis."""
        if self._shown is None:
            return None
        values, from_center, layout = self._shown
        return layout if values == self.values and from_center == self._from_center else None

    def shown_layout(self, screen: Screen) -> ShapeLayout | None:
        """Disposition telle qu'elle est dessinée : la dernière calculée pour l'écran si la forme
        n'a pas changé depuis (la vue a pu zoomer sans que le dessin soit refait), sinon celle de
        ``screen``. Ne remplace jamais la disposition dessinée par une autre."""
        return self._last_shown() or self.layout(screen)

    # --- Écriture ---------------------------------------------------------------------------

    def propose(self, values: Values) -> bool:
        """``values`` remplacent celles de la forme si le calcul et le document les acceptent ;
        sinon le message dit pourquoi. Vrai si elles ont changé."""
        fixed = merged_fixed(values.get(FIXED_PROPERTY, ()), self.typed)
        values = {**values, FIXED_PROPERTY: fixed}  # cotes saisies : fixées (lot C-b)
        try:
            description = description_of(values)
            if isinstance(description, Drilling | Cutout):
                shape_bounds(description)  # section de la forme : cotes hors bornes refusées ici
            self._applying = True
            self._apply(values)
        except (ValueError, ArithmeticError) as error:  # MachiningError est une ValueError
            return self.refuse(error)
        finally:
            self._applying = False
        self.values, self.message = dict(values), ""
        self.changed()
        return True

    def refuse(self, error: Exception) -> bool:
        """Refus ``error`` : son message est gardé et annoncé ; rend toujours faux."""
        return self.refuse_text(self._explain(error))

    def refuse_text(self, text: str) -> bool:
        """Refus dont le message ``text`` est déjà traduit ; rend toujours faux."""
        self.message = text
        self.changed()
        return False

    def type_text(self, key: DimKey, text: str) -> bool:
        """``text`` tapé dans la cote ``key`` : vrai s'il s'écrit en part (« 1/3 »), appliqué ou
        refusé (:meth:`ShapeTyping.text`) ; faux : c'est une longueur à lire."""
        return self._typing.text(key, text)

    def type_relative(self, key: DimKey, relative: Relative) -> bool:
        """Cote ``key`` tapée en part de la pièce (:meth:`ShapeTyping.relative`)."""
        return self._typing.relative(key, relative)

    def type_value(self, key: DimKey, value: float) -> bool:
        """Cote ``key`` tapée en mm (:meth:`ShapeTyping.value`) : elle est fixée."""
        return self._typing.value(key, value)

    # --- Gestes -----------------------------------------------------------------------------

    def press(self, screen: Screen, pixel: Point2) -> bool:
        """Bouton enfoncé : saisit une poignée sous le curseur (centre, côté, tige), ou ouvre la
        saisie de la cote dont l'étiquette est sous lui, hors des cercles des poignées. Vrai si
        le clic est consommé (sinon il revient à la vue)."""
        # les étiquettes se cliquent là où elles ont été dessinées, même si la vue a bougé depuis
        layout = self.shown_layout(screen)
        if layout is None:
            return False
        local = LocalPixels(screen, pixel)  # écarts lus comme le glissement, une fois par clic
        grabbed = self._grabbed(layout, local)
        if grabbed is not None:  # les cercles des poignées l'emportent sur les étiquettes
            return True
        key = self._label_at(layout, local)
        if key is None:
            return False
        if key in self.fixed_keys() and self._typing.on_lock(layout, local, key):
            self.release_dimension(key)  # le cadenas libère la cote ; ailleurs, la saisie
        else:
            self.edit(key, self.value(key))
        return True

    def release_dimension(self, key: DimKey) -> bool:
        """Cadenas de la cote ``key`` ouvert (:meth:`ShapeTyping.release`)."""
        return self._typing.release(key)

    def _label_at(self, layout: ShapeLayout, local: LocalPixels) -> DimKey | None:
        """Cote dont l'étiquette est sous le curseur (la plus proche de lui), s'il y en a une."""
        hits = []
        for key, dimension in layout.dims:
            width, height = self.label_size(key, dimension.text)
            half_w, half_h = width / 2 + LABEL_MARGIN_PX, height / 2 + LABEL_MARGIN_PX
            if local.within(dimension.label, half_w, half_h):
                hits.append((local.distance(dimension.label), key))
        return min(hits, key=lambda hit: hit[0])[1] if hits else None

    @staticmethod
    def _handles(layout: ShapeLayout) -> list[tuple[DimKey | None, Point2]]:
        """Poignées de la forme : le centre, les côtés, le bout de la tige de rotation."""
        targets: list[tuple[DimKey | None, Point2]] = [(None, layout.centre), *layout.sides]
        if layout.stem is not None:
            targets.append((DimKey.ANGLE, layout.stem[1]))
        return targets

    def locked_at(self, screen: Screen, pixel: Point2) -> LockedHandle | None:
        """Famille de la poignée grisée sous le curseur, ``None`` s'il n'y en a pas (pour
        l'infobulle qui dit pourquoi elle ne se tire pas)."""
        layout = self.shown_layout(screen)
        if layout is None:
            return None
        locked, local = self.locked_handles(), LocalPixels(screen, pixel)
        for target, point in self._handles(layout):
            if target in locked and local.distance(point) <= GRAB_PX:
                return handle_kind(target)
        return None

    def _grabbed(self, layout: ShapeLayout, local: LocalPixels) -> _Drag | None:
        """Glissement commencé si le curseur est dans le cercle d'une poignée libre (``GRAB_PX``) ;
        une poignée dont la cote est fixée n'est pas saisie."""
        box, fixed = self.box(), frozenset(self.constraint().fixed)
        for target, point in self._handles(layout):
            if local.distance(point) <= GRAB_PX and not is_locked(target, box, fixed):
                at = local.at
                centre = layout.centre
                grab = (0.0, 0.0) if at is None else (centre[0] - at[0], centre[1] - at[1])
                turn = 0.0
                if target is DimKey.ANGLE and at is not None:
                    turn = grab_offset(centre, at, self.value(DimKey.ANGLE))
                self._drag = _Drag(target, dict(self.values), grab, turn, fixed)
                return self._drag
        return None

    def move(self, screen: Screen, pixel: Point2, fine: bool = False) -> bool:
        """Curseur déplacé : la forme suit (centre), change de taille (côté), au millimètre, ou
        tourne (poignée de la tige), tous les 15° ou au degré si ``fine`` (Maj). Vrai si un
        glissement est en cours (évènement consommé)."""
        drag, box = self._drag, self.box()
        if drag is None:
            return False
        at = screen.to_plane(pixel)
        if at is None or box is None:
            return True
        if drag.key is DimKey.ANGLE:
            angle = dragged_angle(box.centre, at, drag.turn, fine)
            if angle is not None and angle != box.rotation:
                self.propose(with_rotation(self.values, angle))
            return True
        tolerance = screen.mm(SNAP_PX)
        if drag.key is None:  # centre aimanté au milieu, bords de la forme aux bords de la pièce
            target = [
                snap(at[axis] + drag.grab[axis], centre_targets(box, axis), box, axis, tolerance)
                for axis in (0, 1)
            ]
            moved = self.values
            for axis in (0, 1):  # un axe dont la position est fixée ne bouge pas
                if drag_names(None, box)[axis] not in drag.fixed:
                    moved = with_centre(moved, box, axis, target[axis])
            self.propose(moved)
            return True
        axis, at_end = drag.key.axis, drag.key.at_end
        extent = box.extents[axis]
        edge = snap(at[axis], (0.0, extent / 2, extent), box, axis, tolerance)
        fixed = box.edge(axis, not at_end)
        new_size = (edge - fixed if at_end else fixed - edge) - box.span[axis]
        if new_size >= MIN_SIZE_MM:
            self.propose(resized(self.values, box, axis, new_size, "low" if at_end else "high"))
        return True

    def release(self) -> bool:
        """Fin du geste au relâchement du bouton ; vrai si une forme était tirée."""
        if self._drag is None:
            return False
        self._drag = None
        return True

    def escape(self) -> bool:
        """Échap : la forme revient à son état d'avant le geste ; vrai si une forme était tirée."""
        if self._drag is None:
            return False
        origin, self._drag = self._drag.origin, None
        self.propose(origin)
        return True
