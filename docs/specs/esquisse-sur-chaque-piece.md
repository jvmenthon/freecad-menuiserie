# Découpe par esquisse posée sur chaque pièce

- Issue : #320 (demande de jv, 2026-12-18)
- Statut : **validée par jv** le 2026-12-20 (maquette A, trois points du § 6 acceptés)
- ADR : [0089 — Esquisse d'une découpe posée sur la pièce](../adr/0089-esquisse-posee-sur-la-piece.md)
- Complète : [Découpes et perçages](decoupes-et-percages.md) § 4.5 (lot U-f) et § 5
- Dépend de : #318 (cotes en % et cotes fixées, version d'usinage 6)

## 1. Besoin

Une même esquisse Sketcher peut servir à plusieurs découpes (une par pièce). Aujourd'hui elle
reste **fixe dans l'espace** : le contour est posé dans chaque pièce par les `Placement` globaux,
si bien que seule la pièce qui se trouve sous l'esquisse est découpée. jv veut pouvoir s'en
servir comme d'un **gabarit** : le même dessin, posé sur chaque pièce à une position propre à
cette pièce, et que le partage soit clairement expliqué.

Deux usages doivent rester possibles :

| Usage | Exemple | Mode |
| --- | --- | --- |
| Même endroit de l'espace | passe-câble qui traverse un dos et une tablette, poignée à cheval sur deux portes | **Comme dessinée** (actuel) |
| Même dessin sur chaque pièce | poignée oblongue centrée sur toutes les façades, rosace sur chaque montant | **Sur cette pièce** (nouveau) |

**Périmètre** (jv, 2026-12-20) : esquisses Sketcher (`Sketcher::SketchObject`) seules. Liens,
clones et autres formes : hors périmètre. Perçages et empreintes n'utilisent pas d'esquisse.

## 2. Interface (maquette A)

Maquette : `/mnt/project-files/esquisse-partagee/maquettes/maquette-A.png` (dossier du projet).

Panneau **Découper**, famille Esquisse :

1. Rubrique **Esquisse** inchangée (liste, Nouvelle esquisse, Modifier, cotes nommées). La liste
   affiche le nombre d'utilisations : « Poignée oblongue (3 pièces) ».
2. Nouvelle rubrique **Placement de l'esquisse**, deux boutons radio :
   - « Comme dessinée » — infobulle : « L'esquisse découpe toutes les pièces qu'elle recouvre, à sa
     place dans l'espace. »
   - « Sur cette pièce » — infobulle : « L'esquisse est posée sur la face choisie, à la position
     indiquée. »
3. En mode « Sur cette pièce », la rubrique **Position** des autres formes s'affiche : face,
   ancrage début/centre/fin et décalage sur chaque axe (expressions, % et fractions de #318),
   rotation. Note sous la rubrique : « Le point posé est l'origine de l'esquisse. »
4. **Bandeau de partage**, dès que l'esquisse sert à une autre découpe : « Esquisse partagée : la
   modifier change aussi Étagère 1 et Étagère 3. » Les noms sont des liens qui sélectionnent la
   pièce. Au-delà de trois pièces : « … et 4 autres pièces ».
5. Dans la vue 3D, en mode « Sur cette pièce » : mêmes poignées de position et rotation bleue que
   les autres formes (PR #300, maquettes D et E).

Aucune icône nouvelle.

## 3. Comportement

- **Comme dessinée** : inchangé (§ 4.5 de la spécification des découpes) : face déduite du plan,
  refus si l'esquisse n'est parallèle à aucune face, contour posé par les placements globaux.
- **Sur cette pièce** :
  - la géométrie est lue dans le repère propre de l'esquisse (`Placement` remis à zéro) ;
  - son origine est posée au point (u, v) des cotes ancrées de la face choisie, ses axes X et Y
    sur les axes u et v de la face, tournés de `Rotation` ;
  - le plan et la place de l'esquisse dans l'espace ne comptent plus : pas de refus « non
    parallèle », la même esquisse peut découper le parement d'une pièce et le chant d'une autre ;
  - la face se choisit dans la liste, comme pour les autres formes ;
  - profondeur, débouchant, îlots, contrôles (esquisse vide, ouverte, perdue, contours croisés,
    500 géométries) : inchangés ;
  - sur une face vue depuis l'extérieur (contre-parement, chants, bouts), le dessin suit le repère
    (u, v) de la face comme les autres formes : un dessin non symétrique peut paraître en miroir
    par rapport à l'esquisse ouverte dans Sketcher.
- **Passage sans saut** : passer de « Comme dessinée » à « Sur cette pièce » remplit face, u, v et
  rotation avec la position actuelle de l'esquisse sur cette pièce : la découpe ne bouge pas.
  L'inverse rend la face déduite du plan (refus clair si l'esquisse n'est parallèle à aucune face).
- **Défaut d'une nouvelle découpe** (jv, 2026-12-20) : « Sur cette pièce », sauf si l'esquisse est
  rattachée à cette pièce (les deux modes coïncident alors : « Comme dessinée »).
- **Point d'ancrage** (jv, 2026-12-20) : l'origine de l'esquisse, que l'utilisateur maîtrise dans
  Sketcher (le centre du contour bougerait à chaque modification du dessin).
- **Graphe** : en mode « Sur cette pièce », seule la géométrie de l'esquisse est lue ; une
  esquisse rattachée à une autre pièce reste permise. La boucle esquisse → pièce usinée reste
  refusée dans les deux modes.
- **Plan de pièce et débit** : inchangés (« découpe d'après esquisse Poignée, prof. 10 »).
- **Répétition** : l'option « Reprendre les usinages » (§ 9 des découpes, pas encore codée)
  donnera à chaque copie une découpe « Sur cette pièce » qui suit la copie.

## 4. Modèle

- `PartMachining` **version 7** (après la version 6 de #318) : propriété `SketchPlacement`
  (`App::PropertyEnumeration`, groupe « Esquisse »), valeurs persistées `drawn` et `part`
  (jamais renommées), libellés traduits à l'affichage. Migration depuis la version 6 : `drawn`
  (aucun document existant ne change). Un document enregistré en version 7 est refusé par les
  versions plus anciennes (ADR 0003).
- Réutilisées en mode `part` : `Face`, ancrages et décalages u/v, `Rotation`, références de
  position vers d'autres pièces, cotes fixées (#318).
- `core/machining` : `SketchCut` gagne `placement` (`drawn` | `part`) et la position ; calcul de
  la transformation esquisse → face en Python pur, testé sans FreeCAD.
- `features/part_machining_sketch.py` : pose du contour selon le mode.
- API publique : `make_sketch_cut(..., placement="part")`, `set_sketch_cut(..., placement=...)`,
  `sketch_users(sketch)` (découpes qui utilisent une esquisse, pour le bandeau).

## 5. Critères d'acceptation

1. Une esquisse « Sur cette pièce » centrée découpe trois étagères de 600, 800 et 1000 mm, chacune
   en son centre ; allonger une étagère garde la découpe centrée.
2. Changer une cote nommée de l'esquisse change les trois découpes ; le bandeau nomme les deux
   autres pièces.
3. Un document de la version 6 s'ouvre sans changement (mode « Comme dessinée »).
4. Passer d'un mode à l'autre sur la pièce où l'esquisse est rattachée ne déplace pas la découpe.
5. Les 6 faces donnent la découpe attendue (tests d'intégration).
6. Une pièce tournée ou déplacée garde sa découpe au même endroit de la matière.

## 6. Décisions de jv (2026-12-20)

- Défaut d'une nouvelle découpe : « Sur cette pièce » (sauf esquisse rattachée à cette pièce).
- Point d'ancrage : origine de l'esquisse.
- Bouton **« Rendre indépendante »** dans la rubrique Esquisse : copie l'esquisse (même
  rattachement, libellé « … (copie) ») et la lie à cette seule découpe, en une transaction ;
  visible seulement si l'esquisse est partagée. Infobulle : « Copier l'esquisse pour cette
  découpe seule : la modifier ne changera plus les autres pièces. »
