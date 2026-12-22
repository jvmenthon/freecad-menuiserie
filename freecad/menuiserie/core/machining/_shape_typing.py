# SPDX-License-Identifier: LGPL-2.1-or-later
"""Saisie au clavier d'une cote de la forme dans la vue 3D : un nombre en mm, un angle, une part
(« 1/3 », « 50 % », lot C-a de l'issue #317). Module privé, pur, séparé de
:class:`~._shape_editor.ShapeEditor` (le contrôleur des gestes) qu'il pilote : il ne touche que
ses valeurs publiques et ses refus. Une cote tapée est fixée (lot C-b) : ``editor.typed`` nomme
la cote le temps de la proposition ; le cadenas fermé d'une étiquette la libère, le cadenas ouvert
la fixe à sa valeur du moment. Jamais surcontraint (:mod:`.axis_rule`) : une cote calculée ne se
fixe ni ne se saisit ; le deuxième côté d'un axe fixe aussi la taille en expression
(:mod:`._shape_sides`)."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from freecad.menuiserie.core.machining._anchor import Anchor
from freecad.menuiserie.core.machining._errors import (
    NOT_FINITE,
    RELATIVE_UNSUPPORTED,
    TYPED_ANGLE,
    TYPED_NEGATIVE,
    MachiningError,
)
from freecad.menuiserie.core.machining._local_pixels import LocalPixels
from freecad.menuiserie.core.machining._shape_anchor import side_anchor, with_anchor
from freecad.menuiserie.core.machining._shape_axes import SLOTS, rule_of
from freecad.menuiserie.core.machining._shape_box import (
    AXIS_PREFIX,
    ShapeBox,
    anchored,
    resized,
    with_centre,
)
from freecad.menuiserie.core.machining._shape_fixed import typed_names
from freecad.menuiserie.core.machining._shape_layout import DimKey, ShapeLayout
from freecad.menuiserie.core.machining._shape_relative import POSITION_PROPS, property_of
from freecad.menuiserie.core.machining._shape_rotation import MAX_ROTATION_DEG, with_rotation
from freecad.menuiserie.core.machining._shape_sides import released_values, sided_plan
from freecad.menuiserie.core.machining.axis_rule import Slot, Status, position_side
from freecad.menuiserie.core.machining.constraint import FIXED_PROPERTY
from freecad.menuiserie.core.machining.relative import Relative, read_relative, relative_plan

if TYPE_CHECKING:
    from freecad.menuiserie.core.machining._shape_editor import ShapeEditor

__all__ = ["ShapeTyping"]


class ShapeTyping:
    """Cotes tapées pour le contrôleur ``editor`` : chaque méthode rend vrai si la forme a changé,
    faux avec le message du refus dans ``editor.message``."""

    def __init__(self, editor: ShapeEditor) -> None:
        self._editor = editor

    def text(self, key: DimKey, text: str) -> bool:
        """``text`` tapé dans la cote ``key``, s'il s'écrit en pourcentage ou en fraction
        (« 50 % », « 1/3 ») : appliqué par :meth:`relative`, ou refusé avec un message
        (« 1/0 », « 150 % »). Rend faux si ``text`` n'est pas relatif (une longueur)."""
        try:
            part = read_relative(text)
        except MachiningError as error:
            self._editor.refuse(error)
            return True
        if part is None:
            return False
        self.relative(key, part)
        return True

    def relative(self, key: DimKey, part: Relative) -> bool:
        """Cote ``key`` tapée en part de la pièce : valeurs proposées, puis expression posée sur
        la propriété par ``editor.relative.write``. Refusée avec un message pour un diamètre, un
        angle, une cote qui suit une autre pièce, une série répartie ou une cote calculée."""
        editor = self._editor
        if self._refused(key):
            return False
        if not self._second_side(key):
            return self._relative(key, part)
        message = editor.relative.refusal(f"{'UV'[key.axis]}Offset")
        return editor.refuse_text(message) if message else self._sided(key, part)

    def _relative(self, key: DimKey, part: Relative) -> bool:
        editor = self._editor
        prop = property_of(key, editor.box())
        if prop is None:
            return editor.refuse(MachiningError(RELATIVE_UNSUPPORTED, {}))
        message = editor.relative.refusal(prop)
        if message:
            return editor.refuse_text(message)
        at_end = key.at_end if key in POSITION_PROPS else None
        try:
            plan = relative_plan(editor.values, editor.size, prop, part, at_end, editor.from_center)
        except MachiningError as error:
            return editor.refuse(error)
        if not self._propose(key, plan.values):
            return False
        editor.relative.write(prop, plan)
        editor.changed()  # étiquettes redessinées avec l'expression posée
        return True

    def value(self, key: DimKey, value: float) -> bool:
        """Cote ``key`` tapée en mm : la taille de la forme (son point de pose reste), ou sa
        position, mesurée désormais depuis le bord de la pièce de cette cote ; l'expression
        relative de la propriété est retirée. Une valeur non finie ou négative est refusée."""
        editor = self._editor
        if self._refused(key):
            return False
        sided = self._second_side(key)
        typed = self._sided_value(key, value) if sided else self._number(key, value)
        prop = property_of(key, editor.box())
        if typed and prop is not None and not sided:
            editor.relative.write(prop, None)
        return typed

    def fix(self, key: DimKey) -> bool:
        """Cadenas ouvert de la cote ``key`` : elle est fixée à sa valeur du moment, sans la
        retaper (comme si elle avait été tapée ; refusée si elle est calculée)."""
        return self.value(key, self._editor.value(key))

    def _refused(self, key: DimKey) -> bool:
        """Vrai, avec le message dans ``editor.message``, si la cote ``key`` est calculée : elle ne
        se fixe ni ne se saisit (règle « jamais surcontraint »)."""
        editor = self._editor
        rule = rule_of(key, editor.values, editor.box(), editor.constraint(), editor.from_center)
        template = None if rule is None else rule.refusal(SLOTS[key])
        if template is None:
            return False
        editor.refuse(MachiningError(template, {}))
        return True

    def _second_side(self, key: DimKey) -> bool:
        """Vrai si ``key`` est le côté d'en face de la position fixée sur son axe, la taille libre :
        la saisir fixe le début et la fin, la taille devient calculée."""
        editor = self._editor
        rule = rule_of(key, editor.values, editor.box(), editor.constraint(), editor.from_center)
        if rule is None or rule.mutual or SLOTS[key] is Slot.SIZE:
            return False
        side = position_side(editor.values, key.axis)
        return side in rule.fixed and SLOTS[key] is not side

    def _sided(self, key: DimKey, term: float | Relative) -> bool:
        """Deuxième côté ``key`` tapé (mm ou part) : valeurs, fin fixée (``UOpposite``) et
        expression de la taille calculée posées (:func:`~._shape_sides.sided_plan`)."""
        editor, box = self._editor, self._editor.box()
        if box is None:
            return False
        offset = f"{'UV'[key.axis]}Offset"
        try:
            plan = sided_plan(
                editor.values, box, SLOTS[key], key.axis, term, editor.relative.read(offset)
            )
        except MachiningError as error:
            return editor.refuse(error)
        if not editor.propose(plan.values):
            return False
        if SLOTS[key] is Slot.START:  # le début tapé remplace la part de la position
            editor.relative.write(offset, plan.start)
        editor.relative.write_size(plan.expression, plan.expression.prop)
        editor.changed()
        return True

    def on_lock(self, layout: ShapeLayout, local: LocalPixels, key: DimKey) -> bool:
        """Vrai si le curseur est sur le cadenas de l'étiquette ``key``."""
        dimension = dict(layout.dims)[key]
        gap = local.offset(dimension.label)  # étiquette moins curseur
        start, end = self._editor.lock_span(key, dimension.text)
        return gap is not None and start <= -gap[0] <= end

    def click_lock(self, key: DimKey, status: Status) -> None:
        """Clic sur le cadenas de la cote ``key`` : fermé, elle est libérée ; ouvert, fixée ; gris
        (calculée), rien ne change."""
        if status is Status.FIXED:
            self.release(key)
        elif status is Status.FREE:
            self.fix(key)

    def release(self, key: DimKey) -> bool:
        """Cadenas de la cote ``key`` ouvert : elle quitte la liste des cotes fixées (le rappel
        ``editor.unlock`` pose la liste et retire l'expression) ; vrai si elle est libérée, faux
        avec le message du refus."""
        editor = self._editor
        box, rule = (
            editor.box(),
            rule_of(key, editor.values, editor.box(), editor.constraint(), editor.from_center),
        )
        if box is not None and rule is not None and {Slot.START, Slot.END} <= rule.fixed:
            return self._release_side(key, box)  # début et fin fixés : la taille est calculée
        message = editor.unlock(typed_names(key, editor.box()))
        if message:
            return editor.refuse_text(message)
        editor.message = ""
        editor.changed()
        return True

    def _release_side(self, key: DimKey, box: ShapeBox) -> bool:
        """Début ou fin libéré alors que les deux étaient fixés : la taille garde sa valeur et perd
        son expression ; libérer le début laisse la fin comme position."""
        editor, slot = self._editor, SLOTS[key]
        if not editor.propose(released_values(editor.values, box, slot, key.axis)):
            return False
        if slot is Slot.START:
            editor.relative.write(f"{'UV'[key.axis]}Offset", None)
        editor.relative.write_size(None, box.sizes[key.axis])
        editor.message = ""
        editor.changed()
        return True

    def unlock(self, names: tuple[str, ...]) -> str:
        """Libération sans document : ``names`` retirées de ``FixedDimensions`` des valeurs ;
        rend le message d'un refus."""
        editor, gone = self._editor, set(names)
        kept = [name for name in editor.values.get(FIXED_PROPERTY, ()) if name not in gone]
        return "" if editor.propose({**editor.values, FIXED_PROPERTY: kept}) else editor.message

    def middle(self, axis: int, value: float) -> bool:
        """Position tapée depuis le milieu de la face (référence « Milieu » du panneau) : le centre
        de la forme est à ``value`` mm du milieu de la face sur ``axis`` (négatif : vers le début),
        son point de pose devient le centre ; la cote est fixée comme toute cote tapée. Refusée
        pour une cote calculée ou une valeur non finie."""
        editor, box = self._editor, self._editor.box()
        key = DimKey.BOTTOM if axis else DimKey.LEFT
        if box is None or self._refused(key):
            return False
        if not math.isfinite(value):
            return editor.refuse(MachiningError(NOT_FINITE, {}))
        anchor = None if box.spread(axis) else side_anchor(editor.values, axis, False, True)
        point = box.extents[axis] / 2 + value - (box.mid(axis) if anchor is None else 0.0)
        values = with_centre(with_anchor(editor.values, anchor), box, axis, point)
        typed = self._propose(key, values)
        if typed:
            editor.relative.write(f"{AXIS_PREFIX[axis]}Offset", None)
        return typed

    def reference(self, axis: int, reference: Anchor) -> bool:
        """Référence « Du début », « Milieu » ou « De la fin » choisie dans le panneau : elle
        désigne l'étiquette de la cote définie sur ``axis``, sans déplacer la forme (le point posé
        passe sur le bord, ou le centre, de ce côté ; le décalage est recalculé, sa part éventuelle
        retirée). Rien n'est fixé par ce choix."""
        editor, box = self._editor, self._editor.box()
        if box is None:
            return False
        centred = reference is Anchor.CENTER or editor.from_center
        at_end = reference is Anchor.END
        anchor = None if box.spread(axis) else side_anchor(editor.values, axis, at_end, centred)
        pose = box.centre[axis]
        if anchor is not None:
            pose = box.middle[axis] if centred else box.edge(axis, at_end)
        extent, prefix = box.extents[axis], AXIS_PREFIX[axis]
        offset = {Anchor.START: pose, Anchor.END: extent - pose, Anchor.CENTER: pose - extent / 2}
        values = {
            **with_anchor(editor.values, anchor),
            f"{prefix}Reference": reference.value,
            f"{prefix}Offset": round(offset[reference], 6),
        }
        changed = editor.propose(values)
        if changed:
            editor.relative.write(f"{prefix}Offset", None)
        return changed

    def _propose(self, key: DimKey, values: dict[str, object]) -> bool:
        """``values`` proposées : la cote ``key`` tapée est fixée."""
        editor = self._editor
        editor.typed = typed_names(key, editor.box())
        try:
            return editor.propose(values)
        finally:
            editor.typed = ()

    def _sided_value(self, key: DimKey, value: float) -> bool:
        """Deuxième côté tapé en mm : refusé s'il n'est pas fini ou s'il est négatif."""
        if not math.isfinite(value):
            return self._editor.refuse(MachiningError(NOT_FINITE, {}))
        if value < 0:
            return self._editor.refuse(MachiningError(TYPED_NEGATIVE, {}))
        return self._sided(key, value)

    def _number(self, key: DimKey, value: float) -> bool:
        editor, box = self._editor, self._editor.box()
        if box is None:
            return False
        if not math.isfinite(value):
            return editor.refuse(MachiningError(NOT_FINITE, {}))
        if key is DimKey.ANGLE:  # bornes du champ Rotation du panneau
            return self._angle(box, value)
        if value < 0:
            return editor.refuse(MachiningError(TYPED_NEGATIVE, {}))
        if key in (DimKey.SIZE_U, DimKey.SIZE_V):
            return bool(box.sizes) and self._propose(
                key, resized(editor.values, box, key.axis, value, "centre")
            )
        return self._position(box, key, value)

    def _angle(self, box: ShapeBox, value: float) -> bool:
        """Angle tapé : refusé avec un message hors des bornes du champ Rotation du panneau."""
        if box.rotation is None:  # forme qui ne tourne pas : pas de cote d'angle
            return False
        if abs(value) > MAX_ROTATION_DEG:
            limit = {"limit": f"{MAX_ROTATION_DEG:g}"}
            return self._editor.refuse(MachiningError(TYPED_ANGLE, limit))
        return self._propose(DimKey.ANGLE, with_rotation(self._editor.values, value))

    def _position(self, box: ShapeBox, key: DimKey, value: float) -> bool:
        """Cote de position ``key`` tapée (``value`` ≥ 0) : depuis le bord, le bord de la forme du
        côté de la cote devient le point posé et ``value`` le décalage stocké, tel quel (la taille
        de la forme peut changer sans le déplacer) ; depuis le centre, c'est le centre."""
        editor, axis = self._editor, key.axis
        point = box.extents[axis] - value if key.at_end else value
        anchor = None
        if not box.spread(axis):  # le bord (ou le centre) tapé devient le point posé
            anchor = side_anchor(editor.values, axis, key.at_end, editor.from_center)
        if anchor is None:  # sinon le décalage de l'ancrage en place suit l'écart au point tapé
            point -= box.reach(axis, key.at_end, editor.from_center)
        if key.at_end:  # série répartie : la cote de fin va au dernier élément
            point -= box.span[axis]
        values = with_anchor(editor.values, anchor)
        return self._propose(key, anchored(values, box, axis, point, key.at_end))
