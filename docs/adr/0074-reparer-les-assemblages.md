# ADR 0074 — Réparer les assemblages défaits par la modification d'une pièce en bois

- Statut : **proposé** (étude demandée par jv le 2026-11-29 ; questions Q1 à Q8 de la
  spécification en attente)
- Date : 2026-11-29
- Spécification : [docs/specs/reparer-les-assemblages.md](../specs/reparer-les-assemblages.md)
- ADR liés : [0020](0020-piece-en-bois-enveloppe-d-un-corps.md) (complété : `SourceBounds`),
  [0026](0026-assemblage-defait-par-un-deplacement.md),
  [0043](0043-repetition-objet-de-cotes-et-copies-liees.md),
  [0050](0050-repetition-des-pieces-en-bois.md),
  [0054](0054-assemblage-entre-std-parts-imbriques.md),
  [0056](0056-nommage-topologique-freecad-1-1.md),
  [0060](0060-epaisseur-qui-defait-un-assemblage.md),
  [0065](0065-boites-toujours-recalees.md),
  [0069](0069-configuration-de-l-atelier-modules-et-dossier.md)

## Contexte

Une pièce en bois (`ShapedPart`) suit son dessin à chaque recalcul. Quand l'encombrement du dessin
change, ses assemblages passent en erreur ou changent de sens sans le dire, et la pièce grandit
toujours du côté haut de ses axes (coin minimal à l'origine, `local_form`), même si le dessin a
grandi vers le bas. Les copies de répétition, qui lient le même dessin (ADR 0050), changent toutes.
jv veut un résolveur qui déplace les pièces liées à l'assemblage, copies répétées comprises.

L'atelier sait déjà faire suivre **une** face qui bouge sur une pièce dont il écrit lui-même
l'épaisseur (#133, ADR 0060), et tester un assemblage sans recalcul (ADR 0026). Le changement d'un
dessin arrive autrement : hors de l'atelier, pendant un recalcul, sur plusieurs faces et parfois
sur plusieurs pièces à la fois.

## Options

1. **Réparer dans `execute()`** de la pièce en bois : elle écrirait dans d'autres objets pendant un
   recalcul (interdit par CONTRIBUTING, graphe qui change en cours de calcul). Rejetée.
2. **Contraintes natives** (atelier Assembly de FreeCAD 1.x, solveur OndselSolver) : il faudrait
   poser des liaisons natives sur toutes les pièces, en conflit avec les liaisons de `Placement`
   des ensembles et des copies (ADR 0009, 0043) et avec l'ADR 0011 ; le résultat dépend d'un
   solveur général, sans règle de menuisier (épaisseur jamais étirée, cotes extérieures gardées).
   Rejetée.
3. **Généraliser #133** (pièces posées sur la face qui bouge, translation seule) : ne traite ni les
   boucles (une pièce retenue par les deux bouts, U1, U2), ni plusieurs faces, ni les copies.
   Insuffisant seul ; ses briques sont réutilisées.
4. **Résolveur dédié, après le recalcul, sur un état de référence mémorisé** : retenue.

## Décision

1. **État de référence** : la pièce en bois gagne `SourceBounds` (`App::PropertyVectorList`,
   masquée, lecture seule), coins de l'encombrement du dessin dans le repère de `SourceAxes`.
   Écrite à la conversion, par le résolveur et au changement de `SourceAxes`, jamais par
   `execute()`. `Version` 1 → 2, initialisée à la réouverture. L'écart de chaque face vient de la
   différence avec l'encombrement courant.
2. **Compensation** : le résolveur déplace le `Placement` de la pièce modifiée de l'écart de sa
   face basse, pour que les faces inchangées du dessin restent en place (sauf copie, qui suit sa
   source).
3. **Modèle** : graphe des pièces brutes ; égalités de faces par assemblage (contact lu sur la
   boîte de référence) et par Distance gardée ; familles source / copies liées ; rigidités (pièce en
   bois sur ses trois axes, épaisseur d'une pièce de bois, cote par expression ou fixe, pièce en
   biais) ; pièces bloquées (raisons de `thickness_common.blocker`). Faces désignées par leur sens
   (`X+`…), jamais par un nom d'élément (ADR 0056).
4. **Résolution axe par axe** par partition avec valeurs (union-find) : écarts imposés, égalités,
   rigidités, blocages ; une classe à deux valeurs est un conflit, laissé tel quel et expliqué.
   Règle de boucle par défaut « garder les cotes extérieures » (classes sans valeur à zéro, pièces
   retenues des deux côtés allongées) ; « garder l'intérieur » au choix (rigidités facultatives
   ajoutées de proche en proche). Résultat contrôlé par `plan_error` avant écriture ; jamais de
   rotation.
5. **Écriture** dans une seule transaction « Réparer les assemblages », hors recalcul :
   `MemberFreedom` pour les ensembles, compensation, déplacements et allongements ramenés dans le
   repère du conteneur (ADR 0054), recalage des boîtes et liaisons (ADR 0065), `update_joints` des
   répétitions, `SourceBounds` à jour, recalcul.
6. **Déclenchement** : observateur de documents posé tant que l'atelier est actif ; proposition
   après le recalcul, jamais pendant l'édition d'un objet, lancée par minuterie ; même contrôle à
   l'activation de l'atelier et à l'ouverture d'un document ; commande « Réparer les assemblages »
   et `api.repair_joints`. Interface selon la maquette choisie par jv.
7. **Modules** : `kit/resolve/` (Python pur, sans import de l'atelier ni de FreeCAD, réutilisable
   par un autre atelier), `features/joint_repair_graph.py` (lecture du document),
   `features/joint_repair.py` (contrôle et écriture), `gui/joint_repair_watch.py`,
   `gui/task_panels/joint_repair.py`.

## Conséquences

- Aucun objet d'un autre atelier n'est écrit ; le dessin non plus (ADR 0007, ADR 0020).
- Une pièce que l'utilisateur n'a pas touchée peut être déplacée ou allongée : c'est toujours
  montré avant l'écriture (panneau, bandeau ou fenêtre) et dit dans la vue rapport.
- La modification du dessin et la réparation sont deux entrées d'annulation.
- Les pièces de bois pourront utiliser le même résolveur (cote changée hors de nos outils,
  ADR 0026 point 7) : `SourceBounds` y aurait un équivalent ; hors de ce jalon sauf choix de jv.
- Limites : pièces en biais seulement déplacées ; contacts sur la boîte d'encombrement ; pièces
  posées sans assemblage ignorées ; coût à mesurer sur une grande répétition.
