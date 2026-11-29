# Recette manuelle : épaisseurs et formats personnels (issue #71, ADR 0028 et 0073)

1. Créer une pièce en contreplaqué, ouvrir « Épaisseurs standard » : les épaisseurs du matériau,
   et « Ajouter une épaisseur… » sont proposés, sans aucun format de panneau (jv, 2026-11-26).
2. « Ajouter une épaisseur… » : saisir 20 mm. Le menu la liste ; choisie, elle n'affiche plus
   « hors standard ». Passer la pièce en MDF : 20 mm du contreplaqué n'est plus proposé (épaisseurs
   rangées par matériau, ADR 0073).
3. Fermer FreeCAD, ouvrir un autre projet : l'épaisseur est encore proposée. Le fichier
   `dimensions.json` est à côté de `materiaux.json` (dossier utilisateur `Menuiserie`).
4. Édition > Préférences > Menuiserie, « Épaisseurs et formats personnels » > « Modifier… » :
   l'arbre montre « Contreplaqué bouleau » et 20 dessous. Choisir « MDF » sous l'arbre, saisir
   28, « + » : un nœud « MDF » apparaît. Sélectionner 20, « - » : il disparaît, avec son nœud.
5. Panneau d'une pièce ouvert, tirer la poignée d'épaisseur : l'épaisseur saute d'une épaisseur
   listée à l'autre, jamais au-delà de la plus petite et de la plus grande ; Maj enfoncée, elle
   suit la souris au pas réglé. Tirer une longueur : la cote avance de 1 mm (« Pas des poignées
   de taille » des Préférences), sauf quand la face s'aimante à une pièce voisine.
6. Saisir 0 mm ou une valeur hors bornes : message de refus, rien n'est écrit.
