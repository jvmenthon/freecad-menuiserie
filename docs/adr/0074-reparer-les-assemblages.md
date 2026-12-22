# ADR 0074 — Réparer les assemblages défaits par la modification d'une pièce en bois

- Statut : **accepté** (jv, 2026-11-29 : toutes les questions de la spécification tranchées,
  maquette A, icône C)
- Date : 2026-11-29
- Issue : #283
- Spécification : [docs/specs/reparer-les-assemblages.md](../specs/reparer-les-assemblages.md)
- ADR liés : [0020](0020-piece-en-bois-enveloppe-d-un-corps.md) (complété : `DrawnBounds`,
  `SourceBounds`), [0026](0026-assemblage-defait-par-un-deplacement.md),
  [0043](0043-repetition-objet-de-cotes-et-copies-liees.md),
  [0044](0044-repetition-d-ensembles-et-liaisons-des-copies.md),
  [0050](0050-repetition-des-pieces-en-bois.md),
  [0054 (Std Parts imbriqués)](0054-assemblage-entre-std-parts-imbriques.md),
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
dessin arrive autrement : souvent dans un autre atelier, pendant un recalcul, sur plusieurs faces
et parfois sur plusieurs pièces à la fois.

## Options

1. **Réparer dans `execute()`** de la pièce en bois : elle écrirait dans d'autres objets pendant un
   recalcul (interdit par CONTRIBUTING). Rejetée.
2. **Contraintes natives** (atelier Assembly de FreeCAD 1.x) : liaisons natives sur toutes les
   pièces, en conflit avec les liaisons de `Placement` des ensembles et des copies (ADR 0009,
   0043) et avec l'ADR 0011 ; solveur général sans règle de menuisier (épaisseur jamais étirée,
   cotes extérieures gardées). Rejetée.
3. **Généraliser #133** seul (translation des pièces posées sur la face) : ne traite ni les
   boucles, ni plusieurs faces, ni les copies. Insuffisant ; ses briques sont réutilisées.
4. **Résolveur dédié, hors recalcul, sur un état de référence mémorisé** : retenue.

## Décision

1. **Références** : la pièce en bois gagne `DrawnBounds` (encombrement courant, écrit par
   `execute()` sur son propre objet, statut `Output`, extension de l'exception de l'ADR 0020
   point 5), `SourceBounds` (référence) et `SourceBoundsAxes` (axes de la mesure), masquées. La
   référence n'est écrite qu'à la conversion, par une réparation ou par « Laisser en l'état » ;
   elle est tournée avec `SourceAxes` (quart de tour exact), sinon réinitialisée ; absente ou
   invalide, elle est initialisée à l'ouverture du document au dessin enregistré, lu dans la
   source (jv, 2026-12-01 : sinon une esquisse modifiée avant le premier contrôle devenait la
   référence et rien n'était proposé), sinon au premier contrôle sans proposition si la source est
   illisible. `Version` inchangée. Une
   copie liée n'a pas de référence propre.
2. **Compensation** : le résolveur déplace le `Placement` de la pièce modifiée de l'écart de sa
   face basse (faces inchangées du dessin en place) ; un dessin seulement déplacé (`Δ⁻ = Δ⁺`) est
   suivi par la pièce et ses partenaires ; une pièce qui ne peut pas bouger garde le coin bas fixe.
3. **Liens de faces déclarés par chaque stratégie d'assemblage** (`face_links`, registre de
   `core/joints`) : contact, face d'entrée (superposition), à fleur (onglet), jeu (coulisse), aucun
   (taquets, pieds) ; Distances gardées ; familles de copies à pas fixe ; soudure des pièces en
   biais ; liens facultatifs à fleur (ADR 0058). Faces désignées par leur sens (`X+`…), jamais par
   un nom d'élément (ADR 0056).
4. **Résolution axe par axe** dans le repère de la première pièce modifiée (permutation signée des
   axes des autres pièces), par union-find à écarts : écarts imposés, liens, rigidités, blocages ;
   conflit attribué au premier lien qui réunit deux valeurs ; **bouts libres** qui suivent ; règle
   de boucle `LoopPolicy` (`KEEP_OUTSIDE` ou `KEEP_INSIDE`, sans valeur par défaut : la règle est
   demandée à l'utilisateur, spécification § 4.7) ; bornes des cotes.
   Ordre déterministe (`Name`). Jamais de rotation. Familles sous « Suivre le redimensionnement » :
   conflit expliqué.
5. **Écriture** dans une transaction « Réparer les assemblages », hors recalcul : ensembles
   concernés libérés (plusieurs, parents compris), compensation, déplacements et allongements dans
   le repère du conteneur (ADR 0054), recalage des boîtes et liaisons (ADR 0065),
   `touch_framed_joints` des Std Parts recalés, `update_joints` des répétitions, recalcul dans la
   transaction, contrôle `plan_error` sur le document recalculé, références mises à jour.
6. **Déclenchement** : contrôle à l'activation de l'atelier (chemin principal, l'édition d'un
   dessin passe souvent par un autre atelier) et, atelier actif, après le recalcul d'une pièce en
   bois et à la fin d'une édition ; reporté pendant une édition, un panneau ouvert, une transaction
   ou un recalcul ; jamais après annuler / rétablir ; refus mémorisés jusqu'à la fermeture du document, à travers
   les activations de l'atelier (ensemble porté par l'atelier, passé à l'observateur et à la
   commande). La référence absente ou recalée est écrite au contrôle, sans panneau. Commande « Réparer les assemblages » et `api.repair_joints`. Rien n'est écrit sans
   que les actions aient été montrées. Interface : panneau de tâche (maquette A, choisie par jv),
   une case par action pour choisir les corrections écrites (maquette B, jv 2026-12-02).
7. **Modules** : `kit/resolve/` (Python pur, sans FreeCAD, Qt ni `freecad.menuiserie`, testé),
   `face_links` dans `core/joints`, `features/joint_repair_graph.py`, `features/joint_repair.py`,
   `gui/joint_repair_watch.py`, `gui/commands/joint_repair.py`, `gui/task_panels/joint_repair.py`.

## Conséquences

- Aucun objet d'un autre atelier n'est écrit ; le dessin non plus (ADR 0007, ADR 0020).
- CONTRIBUTING (« Règles FreeCAD », point 2) est étendu à `DrawnBounds`.
- `thickness_common.blocker` et `MemberFreedom` acceptent plusieurs ensembles libres ; leurs
  appelants (#133, ADR 0060) sont adaptés sans changer leur comportement.
- Une pièce que l'utilisateur n'a pas touchée peut être déplacée ou allongée : c'est montré avant
  l'écriture et dit dans la vue rapport.
- La modification du dessin et la réparation sont deux entrées d'annulation.
- Une pièce sans assemblage dont le dessin a changé est compensée sans panneau (choix de jv), y
  compris au contrôle de l'activation de l'atelier : le document est alors marqué modifié, la vue
  rapport le dit et « Annuler » rend l'état d'avant. Aucun autre objet n'est écrit sans panneau.
- Amendement (2026-12-20, PR #322) : une pièce **assemblée** dont seul un bout libre a bougé
  (aucune voisine à déplacer ou allonger, ni conflit, ni règle à choisir, ni répétition ou ensemble
  à remettre à jour) est traitée comme une pièce sans assemblage : compensée et sa référence
  recalée sans panneau, en une entrée d'annulation. Avant, un panneau vide s'ouvrait (sans rien à
  cocher), par minuterie, parfois pendant une autre commande. Le contrôle des assemblages ne se
  fait qu'après l'écriture : s'il trouve un assemblage devenu impossible (tourillons qui ne tiennent
  plus sur un bout raccourci), la transaction est abandonnée, rien n'est écrit et le panneau
  s'ouvre avec le conflit et sa solution (`apply_without_panel`, spécification U16). La règle
  « aucun autre objet n'est écrit sans panneau » est inchangée.
- Les pièces de bois pourront utiliser le même résolveur (cote changée hors de nos outils,
  ADR 0026 point 7) ; hors de ce jalon sauf choix de jv.
- Limites : pièces en biais soudées ; contacts sur la boîte d'encombrement ; familles sous « Suivre
  le redimensionnement » en conflit ; coût à mesurer sur une grande répétition.
