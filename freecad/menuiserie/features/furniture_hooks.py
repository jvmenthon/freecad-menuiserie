# SPDX-License-Identifier: LGPL-2.1-or-later
"""Règles d'ensemble inscrites dans les crochets des proxys de base (ADR 0081).

Les proxys des pièces, de l'ensemble et de la Distance ne connaissent pas les liaisons d'un
ensemble : ce module, importé par ``features/__init__.py``, y inscrit les règles de
``furniture_restore``, ``furniture_edits``, ``furniture_relink``, ``furniture_container`` et
``furniture_bindings``. Un document se restaure ainsi dans ``freecadcmd`` sans interface.
"""

from __future__ import annotations

from freecad.menuiserie.features.freecad_types import DocumentObject, has_expression
from freecad.menuiserie.features.furniture import (
    DIMENSIONS,
    MEMBER_OPTIONS,
    box_of,
)
from freecad.menuiserie.features.furniture_bindings import release_members
from freecad.menuiserie.features.furniture_container import follow_label
from freecad.menuiserie.features.furniture_edits import (
    member_changed,
    member_option_changed,
    report_resize,
)
from freecad.menuiserie.features.furniture_relink import distance_removed, member_removed
from freecad.menuiserie.features.furniture_restore import restore_member
from freecad.menuiserie.features.hooks import DISTANCES, FURNITURE, PARTS

__all__ = ["furniture_changed"]


def furniture_changed(obj: DocumentObject, prop: str) -> None:
    """Saisie de l'utilisateur sur un ensemble : le Std Part suit son libellé, une cote
    modifiée est contrôlée contre la boîte d'avant (avertissements, épaisseurs à plat), une
    option de sous-ensemble relie ses liaisons."""
    if prop == "Label":
        follow_label(obj)
    elif prop in DIMENSIONS and not has_expression(obj, prop):
        previous = obj.Proxy.take_previous_box()
        current = box_of(obj)
        if previous is not None and previous != current:
            report_resize(obj, previous, current, prop)
    elif prop in MEMBER_OPTIONS:
        member_option_changed(obj, prop)


PARTS.restored.register(restore_member)  # membre d'un ensemble (J4) ; sans effet sinon
PARTS.changed.register(member_changed)  # réglage ou épaisseur d'un membre : l'ensemble est relié
PARTS.removed.register(member_removed)  # ses voisines d'ensemble sont reliées sans elle
FURNITURE.restored.register(restore_member)
FURNITURE.changed.register(furniture_changed)
FURNITURE.removed.register(release_members)
DISTANCES.removed.register(distance_removed)
