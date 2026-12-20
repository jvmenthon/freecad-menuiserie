# ADR 0089 — Esquisse d'une découpe posée sur la pièce

- Statut : **proposé**
- Date : 2026-12-20
- Spécification : [docs/specs/esquisse-sur-chaque-piece.md](../specs/esquisse-sur-chaque-piece.md)
- Issue : #320
- ADR liés : [0003](0003-modele-de-la-piece-de-bois.md),
  [0083 — Usinages d'une pièce](0083-usinages-d-une-piece.md) (complété),
  [0088 — Cotes fixées d'un usinage](0088-cotes-fixees-d-un-usinage.md) (version 6, PR #318)

## Contexte

Une découpe par esquisse (lot U-f, ADR 0083) pose le contour dans la pièce par les `Placement`
globaux : l'esquisse est fixe dans l'espace. Partagée entre plusieurs pièces, elle ne découpe que
celle qu'elle recouvre. jv veut s'en servir comme gabarit posé sur chaque pièce, et que le
partage soit expliqué. Règle de jv (2026-12-18) : reprendre ce que FreeCAD et l'atelier ont déjà,
développer le moins possible. Périmètre : esquisses Sketcher seules (jv, 2026-12-20).

## Options

1. **Statu quo mieux expliqué** : ne répond pas à la demande ; bloque « Reprendre les usinages »
   de la répétition. Rejetée.
2. **Choix par découpe** (`drawn` / `part`), le mode `part` posant l'origine de l'esquisse avec
   la rubrique Position des autres formes (maquette A). Retenue.
3. **Mode déduit du rangement** (groupe « Gabarits ») : implicite, déplacer une esquisse dans
   l'arbre change toutes ses découpes ; un groupe de plus. Rejetée (maquette B).
4. **Un `App::Link` de l'esquisse par pièce** : un objet de plus par pièce, pas de cote ancrée,
   rattachement d'un lien non vérifié sous 26.3, hors du périmètre « Sketcher seul ». Rejetée
   (maquette C).

## Décision

- Propriété `SketchPlacement` (`drawn`, `part`) sur `PartMachining`, version 7 ; migration :
  `drawn`.
- Mode `part` : géométrie lue dans le repère propre de l'esquisse, origine posée au point (u, v)
  de la face choisie par les cotes ancrées existantes, rotation `Rotation`. Le plan de l'esquisse
  ne compte plus.
- Le partage est montré dans le panneau (bandeau nommant les autres pièces, nombre
  d'utilisations) ; aucune icône nouvelle.

## Conséquences

- Aucun document existant ne change ; un document en version 7 est refusé par les versions
  antérieures (ADR 0003).
- Le code de position, de rotation, de références, de % et de cotes fixées sert aussi aux
  esquisses : moins de code propre à la famille.
- Dans Sketcher, l'esquisse se dessine sur la pièce où elle est rattachée ; ailleurs, seul son
  dessin compte.
- Prérequis de « Reprendre les usinages » pour les découpes par esquisse.
