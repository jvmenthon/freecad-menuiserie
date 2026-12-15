# SPDX-License-Identifier: LGPL-2.1-or-later
"""Logique pure du panneau « Structure » (ADR 0046) : arbre, actions, menu, synchronisation.

Sous-paquet de ``core/`` sans FreeCAD ni Qt : le panneau (``gui/``) présente ces décisions, le
lecteur de document (``features/structure_source.py``) les alimente. Chaque module s'importe par
son nom (``core.structure.tree``, ``core.structure.actions``…) ; ce paquet n'a pas de façade.
"""
