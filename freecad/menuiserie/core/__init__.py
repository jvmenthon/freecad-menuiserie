# SPDX-License-Identifier: LGPL-2.1-or-later
"""Logique métier pure de l'atelier : géométrie, assemblages, ensembles, plans, débit, matériaux.

Règle : aucun import de FreeCAD, FreeCADGui ou Qt dans ce paquet, ni de ``features/`` ni de
``gui/`` (un test le vérifie). Les dépendances vont de ``gui`` à ``features`` puis à ``core``.
Chaque sous-paquet est une façade (``__init__``) ; ses modules privés (``_x.py``) ne s'importent
pas de l'extérieur.

Fondations (modules à la racine) : ``geometry`` (vecteurs, boîtes, prismes, transformations),
``vectors``, ``targets`` (repères, faces, arêtes, sommets, quarts de tour partagés), ``intervals``,
``tolerances`` (table commune des seuils numériques), ``part_model`` (cotes, surcotes, fil),
``contact`` (position relative de deux pièces), ``i18n`` et ``notice`` (textes traduisibles).

Sous-paquets, par rôle :

- Assemblages et pièces : ``joints`` (une stratégie par type), ``hardware`` (quincaillerie),
  ``edges`` (profils d'arête), ``shaped`` (pièces dessinées), ``templates`` (gabarits de caissons).
- Ensembles et répétition : ``furniture`` (suivi des membres et liaisons), ``repeat``.
- Gestes et mise en place : ``snap`` (accrochage), ``align``, ``distance``, ``magnet`` (glissement),
  ``rotation``.
- Sorties : ``cutlist`` (liste de débit), ``drawing`` (plans cotés).
- Données : ``materials`` (bibliothèque de matériaux), ``user_dimensions`` (épaisseurs de
  l'utilisateur), ``texture_file``, ``image_checks``, ``appearance``, ``colors``.
- Panneau « Structure » : ``structure`` (arbre, actions permises, menu, synchronisation).
- Aides d'interface sans FreeCAD ni Qt : ``display_layers``, ``task_switch``, ``selection_path``,
  ``document_state``, ``deferred`` (ordonnanceur posé par l'interface, ADR 0078), ``throttle``.
"""
