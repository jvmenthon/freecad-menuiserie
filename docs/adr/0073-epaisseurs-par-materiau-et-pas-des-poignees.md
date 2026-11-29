# ADR 0073 — Épaisseurs personnelles par matériau ; épaisseur d'un panneau et pas des poignées à la souris

- Statut : **accepté** (demandes de jv du 2026-11-26 et du 2026-11-29 ; maquette B choisie le
  2026-11-29)
- Date : 2026-11-29
- ADR liés : [0021 — Déplacement à la souris](0021-deplacement-a-la-souris-avec-aimantation.md),
  [0028 — Dimensions personnelles](0028-dimensions-personnelles-partagees.md),
  [0068 — Poignées en étiquettes de cote](0068-poignees-en-etiquettes-de-cote-et-poignees-grisees.md),
  [0069 — Configuration de l'atelier](0069-configuration-de-l-atelier-modules-et-dossier.md),
  [0072 — Échange de la configuration](0072-echange-de-la-configuration-et-extension-de-la-page.md)

## Contexte

jv, 2026-11-26 : « l'épaisseur d'un panneau peut être changée, la taille va sauter
automatiquement jusqu'à la prochaine épaisseur standard ; il n'est pas possible de faire plus petit
que la plus petite taille ou plus grand que la plus grande taille ; cela concerne uniquement la vue
3D ». Jusque-là, un panneau n'avait pas de poignée d'épaisseur (note du 2026-10-26 de l'ADR 0021).

jv, 2026-11-29 : « les épaisseurs personnelles doivent être par matériau ; la modification de
taille via les poignées est possible avec ces épaisseurs ; je veux des pas de 1 mm (configurable
dans les réglages) sauf en cas d'aimantation » et « le maintien de Maj permet de ne pas se limiter
aux épaisseurs listées ». L'ADR 0028 ajoutait au contraire les épaisseurs personnelles à **tous**
les matériaux.

## Décision

1. **Épaisseurs personnelles par matériau.** `dimensions.json` passe au format 2 :
   `{"format": 2, "thicknesses": {"<id du matériau>": [mm, …]}, "sheets": [[L, l], …]}` (200
   matériaux au plus, 50 épaisseurs chacun). Un fichier du format 1 est encore lu : ses formats sont
   gardés, ses épaisseurs, qu'on ne peut rattacher à aucun matériau, sont ignorées (à ressaisir).
   L'export de la configuration (ADR 0072) suit le même modèle ; un ancien export est lu comme le
   format 1.
2. **Où elles servent.** Le menu « Épaisseurs standard » du panneau d'une pièce propose les
   épaisseurs du matériau puis ses épaisseurs personnelles, et « Ajouter une épaisseur… » ajoute à
   ce matériau. L'avertissement « hors standard » compte les mêmes valeurs.
3. **Éditeur des Préférences (maquette B).** Les épaisseurs personnelles forment un arbre, un nœud
   par matériau qui en a ; sous l'arbre, un menu du matériau, la saisie, « + » et « - ». Les
   formats restent une liste, ceux de l'atelier en gris.
4. **Épaisseur d'un panneau à la souris.** Un panneau reçoit ses deux poignées d'épaisseur ;
   l'épaisseur tirée va à l'épaisseur **listée** la plus proche (celles du matériau et ses
   épaisseurs personnelles ; à égale distance, celle du dessous), bornée par la plus petite et la
   plus grande. Les crans sont lus une fois au début du geste. **Maj enfoncée** : l'épaisseur n'est
   plus limitée à la liste. Un panneau sans aucune épaisseur listée garde sa poignée grisée (ADR
   0068, raison « Épaisseur non modifiable »). Le panneau de tâche reste libre au clavier.
   « Agrandir jusqu'au contact » (ADR 0039) n'agrandit pas l'épaisseur d'un panneau.
5. **Pas des poignées.** Toute cote tirée à une poignée (pièce ou ensemble) avance d'un pas réglé
   dans les Préférences, groupe « Affichage », « Pas des poignées de taille » (1 mm par défaut,
   0,1 à 100 mm), sauf quand la face est aimantée à une pièce voisine : l'aimant l'emporte. La cote
   est arrondie au multiple du pas le plus proche ; l'autre face ne bouge pas. Le pas est relu au
   début de chaque geste.

## Conséquences

- Code pur et réutilisable : `core/thickness_steps.py` (crans), `core.magnet.stepped` (pas), sans
  dépendance à FreeCAD.
- Les épaisseurs personnelles d'un ancien fichier sont perdues à la première écriture : jv est
  prévenu dans le fil de la PR #264 ; l'atelier ne l'en avertit pas à la lecture.
- Lecture du fichier : un nombre démesuré ou une clé en double rend le fichier invalide.
- Une version plus ancienne de l'atelier refuse un fichier du format 2 (avertissement) et
  fonctionne sans.
