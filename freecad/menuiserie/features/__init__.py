# SPDX-License-Identifier: LGPL-2.1-or-later
"""Objets du document (FeaturePython).

Règle : aucun import de FreeCADGui ni de Qt, pour fonctionner dans freecadcmd.

Les règles d'ensemble et de répétition sont inscrites dans les crochets des proxys de base
(:mod:`.hooks`, ADR 0081) dès l'import de ce paquet, donc avant la restauration de tout document :
c'est la seule racine de composition de ``features/``, aucun autre module n'importe ``*_hooks``.
Sans FreeCAD (outils, tests de logique pure), rien n'est inscrit.
"""

import importlib.util
import sys

if "FreeCAD" in sys.modules or importlib.util.find_spec("FreeCAD") is not None:
    # L'ordre n'a pas d'importance : les priorités des crochets règlent celui des appels.
    from freecad.menuiserie.features import (  # noqa: F401  (inscription par effet de bord)
        furniture_hooks,
        machined_hooks,
        repeat_hooks,
        shaped_hooks,
    )
