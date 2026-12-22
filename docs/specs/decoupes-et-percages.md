# Découpes et perçages d'une pièce

- Statut : **proposée** ; réponses de jv du 2026-12-09 intégrées (§ 12), contrôle fonctionnel fait (§ 13), maquette A choisie
- Date : 2026-12-04
- Issue : #292 (sous-issues #293 à #299, #302)
- ADR : [0083 — Usinages d'une pièce : un objet par usinage, soustrait dans la pièce usinée](../adr/0083-usinages-d-une-piece.md)
- ADR liés : [0003](../adr/0003-modele-de-la-piece-de-bois.md),
  [0006](../adr/0006-piece-brute-et-piece-usinee.md),
  [0007](../adr/0007-compatibilite-avec-les-autres-ateliers.md),
  [0020](../adr/0020-piece-en-bois-enveloppe-d-un-corps.md),
  [0029](../adr/0029-profils-d-arete-par-balayage.md),
  [0033](../adr/0033-quincaillerie-catalogue-et-modeles-generiques.md),
  [0040](../adr/0040-modules-de-calcul-en-paquets.md),
  [0043](../adr/0043-repetition-objet-de-cotes-et-copies-liees.md),
  [0053](../adr/0053-plans-cotes-avec-techdraw.md),
  [0056](../adr/0056-nommage-topologique-freecad-1-1.md),
  [0063](../adr/0063-profils-sur-aretes-natives.md),
  [0074](../adr/0074-reparer-les-assemblages.md)

## 1. Demande

jv (2026-12-04) : « J'ai besoin d'une nouvelle feature pour faire des pièces plus complexes que des
planches : des découpes, du perçage. » Puis : « je veux par exemple pouvoir faire une forme de
triangle, rond, arc, etc., comme ce que propose PartDesign mais plus facile à utiliser, notamment
sur les références avec d'autres pièces. »

Puis : « je voudrais aussi pouvoir modifier une pièce directement dans la vue 3D en déplaçant des
points ou des arêtes. »

Ce que « plus facile que PartDesign » veut dire ici : **pas d'esquisse ni de contraintes à poser**
pour les formes courantes ; une forme choisie dans une liste, ses cotes dans un panneau ; un clic
sur une autre pièce suffit pour s'y référer (position, taille ou empreinte), sans liaison
`ShapeBinder` ni expression à écrire ; le résultat suit les deux pièces quand elles changent.

Règles du projet qui s'appliquent : objets paramétriques et non destructifs, modules indépendants
réutilisables dans un autre atelier (jv, 2026-11-25), compatibilité avec les autres addons
(ADR 0007), nommage topologique de FreeCAD 1.1 (ADR 0056), textes d'interface professionnels et
concis, 3 maquettes avant toute nouvelle interface ou icône.

## 2. Ce que l'atelier sait déjà faire

| Usinage | Où | Limite pour la demande |
|---|---|---|
| Feuillure, rainure-languette, tenon-mortaise, mi-bois, queue d'aronde, onglet | assemblages (`core/joints`, ADR 0006) | toujours **entre deux pièces** : aucune découpe sur une pièce seule |
| Tourillons, faux tenons, biscuits, taquets LR32, coulisses, pieds, charnières à cuvette (#250) | assemblages de quincaillerie (ADR 0033, 0055) | perçages **imposés par l'assemblage**, jamais libres |
| Profils d'arête (chanfrein, quart de rond…), bande de chant | `EdgeProfile`, liste `Finishes` (ADR 0029, 0063) | travaillent le long d'une arête, pas dans une face |
| Pièce en bois dessinée (Sketcher, PartDesign) | `ShapedPart` (ADR 0020) | toute forme possible, mais **hors de l'atelier** : il faut savoir dessiner, et le perçage ne suit pas les cotes |
| Plan de pièce : tableau des usinages (boîtes, cylindres, prismes) | `core/drawing/_machining.py` (ADR 0053) | ne lit que les assemblages |

Briques réutilisables : solides du plan d'usinage (`Box`, `Cylinder`, `Prism`, `Extrusion`,
`Polyhedron`), répartition (`core/joints/_spacing.py`), repère local de la pièce (X = longueur,
Y = largeur, Z = épaisseur), pièce usinée qui soustrait des listes d'objets (`Joints`, `Finishes`),
avertissement « usinage hors matière » des pièces en bois.

Ce qui manque : **un usinage qui n'appartient qu'à une pièce**, posé sur une face, coté depuis ses
bords, qui suit les cotes de la pièce, répétable en série, visible sur le plan.

## 2 bis. Une seule règle pour l'utilisateur

jv (2026-12-07) : utiliser PartDesign dans certains cas et pas dans d'autres serait source de
confusion. Règle retenue, visible partout (aide, infobulles, messages) :

- **On usine toujours avec l'atelier** (Percer, Découper, poignées du contour), sur **toute**
  pièce : pièce de bois, pièce en bois, pièce assemblée. L'atelier ne crée jamais d'opération
  PartDesign (Poche, Perçage, Protrusion) et n'en demande jamais.
- **PartDesign n'est qu'une source de forme brute**, comme aujourd'hui (« pièce en bois »,
  ADR 0020) : pour une forme de départ qu'on ne sait pas faire avec un contour (pièce tournée,
  galbée en 3D). Les usinages se posent ensuite par-dessus avec les mêmes commandes.
- La découpe par esquisse (lot U-f, § 4.5) utilise Sketcher comme simple dessin d'un contour, sans
  corps ni opération PartDesign ; elle est rangée avec les autres usinages, sous la commande Découper.
- Un message l'explique si l'utilisateur sélectionne un corps PartDesign et lance Percer :
  « Convertissez d'abord ce corps en pièce en bois, puis percez-la. » (bouton Convertir).

## 3. Cas d'usage

| N° | Cas | Usinage |
|---|---|---|
| U1 | Passe-câble dans un plateau de bureau | lumière ronde Ø 60 traversante |
| U2 | Côté de caisson posé sur plinthe | encoche rectangulaire au coin bas avant |
| U3 | Fond de meuble en rainure arrêtée | rainure arrêtée à 20 mm des bouts |
| U4 | Vis visibles d'un dessus | perçage + fraisure, série de 4 |
| U5 | Boîtier d'excentrique (type Minifix) | perçage Ø 15 borgne + perçage de chant Ø 8 |
| U6 | Trou de poignée, prise de main dans un tiroir | lumière oblongue, angles arrondis |
| U7 | Ligne de trous système 32 (hors taquets) | série linéaire pas 32, premier à 37 mm du chant |
| U8 | Grille d'aération | série en grille de perçages ou de lumières |
| U9 | Coin coupé ou arrondi d'un plateau | pan coupé, arrondi de coin |
| U10 | Forme libre (découpe décorative) | profil fermé dessiné dans une esquisse, poché |
| U11 | Pignon triangulaire, jambe en arc, découpe en demi-lune | formes triangle, arc, segment de disque |
| U12 | Passage d'un montant ou d'un tube à travers un plateau | découpe **à l'empreinte d'une autre pièce**, avec jeu |
| U13 | Trou de poignée centré sur la traverse d'en face, perçage dans l'axe d'une étagère | position **référencée à une autre pièce** |
| U14 | Encoche aussi large que la pièce qui vient s'y loger | taille **référencée à une autre pièce** (+ jeu) |

## 4. Familles d'usinage

### 4.1 Perçages

| Famille | Paramètres | Défauts |
|---|---|---|
| **Trou** | diamètre, profondeur ou **débouchant**, fond plat ou pointe (118°) | Ø 8, débouchant |
| **Trou lamé** | trou + diamètre et profondeur du lamage | lamage Ø 2 × trou, 3 mm |
| **Trou fraisé** | trou + diamètre de fraisure, angle (90°) | Ø 2 × trou |

Un perçage se fait sur **n'importe quelle face**, chants compris (U5). Débouchant = suit
l'épaisseur traversée quand elle change.

### 4.2 Découpes

| Famille | Paramètres | Défauts |
|---|---|---|
| **Lumière** (poche ou traversée) | une **forme** du § 4.3 ; profondeur ou débouchant | rectangle 100 × 50 |
| **Encoche** (au bord ou au coin) | longueur, largeur, profondeur ou débouchant, rayon d'angle intérieur ; ouverte sur 1 ou 2 bords | coin, débouchant |
| **Rainure arrêtée** | largeur, profondeur, distance aux deux bouts (0 = filante), bouts droits ou ronds | 8 × 8, filante |
| **Coin** | pan coupé (2 distances) ou arrondi (rayon), sur les coins choisis | arrondi 20 mm |
| **Découpe de bord** | une **forme** du § 4.3 qui mord sur un bord (pignon, demi-lune, arc) | débouchant |
| **Empreinte d'une pièce** | autre pièce, jeu, profondeur ou débouchant (§ 5 bis) ; **commande dédiée** « Empreinte » (jv, 2026-12-09) | jeu 0,5 mm |
| **Découpe libre** | esquisse fermée posée sur la face, profondeur ou débouchant | débouchant |

Rayon d'angle intérieur : il représente la fraise ; il vaut 0 pour une découpe à la scie. Une
rainure entre deux pièces reste un **assemblage** (rainure-languette) : la rainure arrêtée sert aux
cas sans pièce invitée (passage de câble, rainure de fond posé plus tard).

### 4.3 Formes prêtes à l'emploi

Sans esquisse : chaque forme est un contour plan exact (segments et arcs), calculé en `core/`,
avec ses cotes dans le panneau et un point d'ancrage (centre, ou coin, ou milieu d'un côté).

| Forme | Cotes |
|---|---|
| Rectangle | longueur, largeur, rayon d'angle (0 = vif) |
| Rond | diamètre |
| Oblong | longueur, largeur (bouts en demi-cercle) |
| Triangle | base, hauteur, décalage du sommet (0 = isocèle) ; ou rectangle (sommet au bout) |
| Polygone régulier | nombre de côtés (3 à 12), diamètre du cercle circonscrit ou cote sur plats |
| Arc (segment de disque) | corde et flèche, ou rayon et angle |
| Secteur, demi-rond | rayon, angle |
| Polygone par points | liste de points (u, v) cotés, rayon facultatif à chaque sommet |
| Esquisse | contour fermé d'une esquisse Sketcher (lot U-f, § 4.5), pour tout le reste |

Une rotation de la forme dans la face (angle libre) est permise. Le registre de formes est
extensible (une stratégie par forme), comme celui des profils d'arête.

### 4.4 Séries

Chaque usinage peut être répété **dans le même objet** (pas de copie de pièce) :

- **ligne** : nombre et pas, ou nombre réparti entre deux marges (`core/joints/_spacing.py`) ;
- **grille** : ligne × colonnes, mêmes réglages sur les deux sens ;
- **système 32** : préréglage de ligne (pas 32, premier trou à 37 mm du chant choisi, Ø 5).

### 4.5 Découpe libre par esquisse (lot U-f)

**Choix du lot U-f** (développeur, 2026-12-10, à contester) :

- **Famille `sketch`** de l'objet `PartMachining` (valeur de `Family` ajoutée à la fin, après
  `footprint`), pas une forme de plus du § 4.3 : une forme se cote dans le panneau et se place par
  une cote ancrée, une esquisse se dessine et se place elle-même. Vignette « Esquisse » du panneau
  Découper (grisée avant ce lot) : elle choisit cette famille ; la rubrique « Esquisse » remplace
  les cotes de forme, la position et la série.
- **Propriétés** (`PartMachining` `Version` 4, ajoutée à la migration depuis la version 3, vide) :
  `Sketch` (`App::PropertyLinkGlobal` vers une `Sketcher::SketchObject`, globale comme les autres
  liens de l'usinage ; lien sur l'esquisse entière, jamais sur un élément : aucun numéro). `Face`
  et `Depth` (0 : débouchant) sont les propriétés existantes.
- **Contour** : les fils de l'esquisse (géométrie de construction exclue) doivent être **tous
  fermés** ; un fil dans un autre est un trou de la découpe donc un **îlot** de matière, un fil
  dans un îlot est de nouveau découpé (`Part::FaceMakerBullseye`). Les contours qui se croisent
  sont refusés avec la raison. Le contour est posé dans le repère local de la pièce par les
  `Placement` globaux (l'esquisse peut être dans un corps ou un autre Std Part), projeté sur la
  face, puis extrudé vers l'intérieur sur la profondeur ou de part en part (même dépassement de
  0,01 mm que les perçages). C'est un solide FreeCAD déjà calculé (`NativeSolid`, voir § 5 bis
  point 3), étiqueté dans la carte d'éléments (ADR 0056), sans cache de forme.
- **Face déduite** : l'esquisse est **posée par l'utilisateur**. Son plan doit être parallèle à
  une face de la pièce (1° près) ; la face est celle du côté duquel l'esquisse se trouve (`Z+` si
  elle est au milieu de la pièce). La position le long de la normale ne compte pas. Plan en biais :
  « L'esquisse n'est parallèle à aucune face de la pièce » (refus à la pose, avant toute création).
  `Face` est écrite à la pose ; au calcul, une esquisse qui a tourné et n'est plus parallèle à
  `Face` donne un avertissement et l'usinage est ignoré (l'utilisateur la rechoisit).
- **Esquisse perdue, vide, ouverte, qui a tourné, contours qui se croisent** : avertissement
  « L'usinage « … » est ignoré : … » dans la vue rapport, pièce usinée calculée sans la découpe,
  jamais d'erreur de recalcul (comme l'arête perdue, ADR 0063). Sans esquisse choisie : même chose.
- **Graphe** : brute, esquisse → usinage → pièce usinée. Une esquisse qui dépend de la pièce usinée
  ou de l'usinage (rattachée à sa face) est refusée (boucle) ; une esquisse d'un autre document
  aussi.
- **Cotes nommées** : les contraintes **pilotantes qui portent un nom** (`largeur`, `rayon`…, de
  type distance, distance X ou Y, rayon, diamètre, angle) sont montrées dans le panneau, en mm ou
  en degrés, et réglées par `setDatum` (API `sketch_datums`, `set_sketch_datum`). Un conflit refusé
  par le solveur s'affiche dans le panneau sans rien changer. Sans cote nommée, le panneau dit
  de nommer une cote de l'esquisse.
- **Bouton « Nouvelle esquisse sur cette face »** : crée une esquisse vide rattachée (`Support`,
  ou `AttachmentSupport` depuis FreeCAD 1.0, et `MapMode` `FlatFace`) à la face choisie de la
  **brute** (jamais la pièce usinée), la lie à l'usinage, valide le panneau (une seule entrée
  d'annulation) puis ouvre l'esquisse en édition ; à la fermeture de l'esquisse, la pièce est
  découpée. Les numéros de face (`Face1`…`Face6`) sont ceux de la boîte `Part::makeBox` de la brute ;
  une pièce en bois de forme libre n'en a pas : refus clair (voir « Faces natives »).
- **Plan et débit** : « découpe d'après esquisse Rosace, prof. 10 (Parement) » ; le débit compte
  « 1 découpe par esquisse ». Version 4 : une pièce enregistrée par cette version est refusée par
  les versions plus anciennes (ADR 0003).
- **Faces natives des pièces en bois** (ce que le lot fait, et ce qui reste). Fait : une esquisse
  rattachée par l'utilisateur à une face **native plane** d'une pièce dessinée ou convertie
  découpe cette pièce dès que son plan est parallèle à une face de l'enveloppe (le cas des poches,
  rainures, évidements d'une pièce dessinée), sans numéro dans les propriétés de l'usinage : seul
  le lien sur l'esquisse est persisté. **Reste** (hors de ce lot, à ouvrir en issues) : (1) choisir
  comme face usinée une face native **oblique ou courbe** (le repère de l'usinage est celui de
  l'enveloppe, § 7) ; (2) références de position et de taille vers une face native d'une pièce
  dessinée (`PropertyLinkSub` avec carte d'éléments obligatoire, ADR 0063) ; (3) « Nouvelle
  esquisse sur cette face » sur une pièce dessinée (il faut désigner la face native dans la vue 3D) ;
  (4) une esquisse dont la face est oblique à l'enveloppe.

## 5. Placement (positionnement)

1. **Face** : une des 6 faces du repère local de la pièce, désignée par un code (`"Z+"`, `"Y-"`…),
   comme les arêtes des profils (ADR 0029). Jamais de numéro de face : le choix survit aux
   changements de cotes, aux rotations, aux assemblages et aux copies.
   Les codes sont ceux **de la pièce**, pas du monde : une rotation de la pièce (même 180°)
   change son `Placement`, pas son repère local ; l'usinage tourne avec elle et reste au même
   endroit de la matière, comme sur une vraie planche retournée. Les noms affichés le disent :
   « Parement (Z+) », « Contre-parement (Z−) », « Chant 1 / 2 (Y±) », « Bout 1 / 2 (X±) »,
   jamais « dessus » ou « avant » au sens du monde. Seul cas où le repère local change : les
   quarts de tour du repère d'une pièce en bois (`SourceAxes`, ADR 0020) ; la commande qui les
   fait convertit alors les codes de face et les cotes de ses usinages dans la même transaction,
   pour qu'ils restent sur la même matière.
2. **Axes de la face** : `u` et `v` dans le plan de la face, fixés par une table (ex. face `Z+` :
   u = longueur, v = largeur), dessinés dans l'aperçu.
3. **Cote ancrée** sur chaque axe : une **référence** (début, centre, fin) et un **décalage**.
   « 50 mm de la fin » reste à 50 mm du bout quand la pièce s'allonge ; « centré » reste centré.
   Les décalages acceptent les expressions natives de FreeCAD (ADR 0009).
4. **Orientation** dans la face (lumières, encoches, rainures) : le long de u ou de v ; angle
   libre reporté.
5. **Découpe libre** : l'esquisse est dans le repère de la face (u, v) ; elle est liée, pas copiée.
   Ses cotes se saisissent dans Sketcher (contraintes de distance, rayon, angle, expressions) ;
   les contraintes **nommées** de l'esquisse apparaissent aussi en champs dans le panneau de
   l'usinage et se modifient sans rouvrir Sketcher (jv, 2026-12-07). L'atelier ne change que la
   valeur de ces contraintes, jamais le dessin.
6. **Pièces en bois de forme libre** (`ShapedPart`) : les 6 faces de la boîte d'encombrement
   d'abord (comme ADR 0020 § 7, avertissement si l'usinage tombe hors matière) ; faces
   **natives** désignées par `PropertyLinkSub` avec carte d'éléments obligatoire, comme les arêtes
   de l'ADR 0063, dans un lot à part (§ 11, U-f : ce qui est fait et ce qui reste, § 4.5).

## 5 bis. Références à d'autres pièces

Une référence se pose **en cliquant une face ou une arête d'une autre pièce, ou un ensemble**
(dans la vue 3D ou le panneau Structure). Pour un ensemble, la référence lit ses cotes globales
et les faces de son enveloppe (ADR 0008, 0049). Trois usages, tous dans ce jalon
(jv, 2026-12-09) :

1. **Position** : la cote ancrée (§ 5) se mesure depuis une face, une arête ou l'axe d'une autre
   pièce, projetée dans la face usinée (« centré sur la traverse », « à 20 mm sous l'étagère »).
2. **Taille** : une cote de la forme vaut une cote de l'autre pièce, plus un jeu (encoche aussi
   large que le montant + 1 mm).
3. **Empreinte** : la découpe prend la forme de l'autre pièce là où elle traverse (ou entre
   dans) la pièce usinée, agrandie du jeu : passage d'un montant, d'un tube, d'une traverse en
   biais. **Commande dédiée** « Empreinte » (jv, 2026-12-09) : sélectionner la pièce à découper
   puis la pièce traversante, lancer la commande ; petit panneau (jeu, débouchant ou profondeur),
   3 maquettes et 3 icônes avant le code. En interne, même objet `PartMachining` (famille
   `footprint`) et même liste de la pièce usinée. Exemple : montant 45 × 45 traversant une étagère de 18 → trou 46 × 46 (jeu 0,5 par
   côté) qui suit le montant s'il bouge, grossit ou penche ; le montant n'est pas touché.
   Calcul : intersection de la **forme réelle** de la brute référencée (en biais, tournée, ronde ou
   profilée : jamais sa boîte), grossie du jeu par offset à angles vifs, avec la pièce usinée, dans
   le repère local (choix du lot U-i, voir plus bas). Pièces qui ne se touchent plus : avertissement, découpe vide. Cible : une pièce seulement, pas un ensemble.

Règles :

- La référence désigne la **pièce brute** de l'autre pièce et une face par code local (`"X+"`…),
  jamais par numéro : elle survit aux cotes, rotations et assemblages de l'autre pièce
  (ADR 0029, 0056). Faces natives d'une pièce en bois de forme libre : lot U-f, partiel (§ 4.5, ce qui
  reste).
- Un **ensemble** est lu par ses seules propriétés de cotes (longueur, largeur, hauteur) et son
  `Placement` ; ses faces d'enveloppe en sont déduites. L'usinage ne lit jamais la forme de ses
  membres : sinon pièce usinée → enveloppe → usinage → pièce usinée ferait un cycle.
- Une référence remplace la valeur saisie ; poser une référence retire l'expression éventuelle
  de la cote, et inversement.
- **Copies** (option « Recopier les usinages », ADR 0090) : une référence vise la copie de la pièce
  cible dans la même cellule si cette pièce est répétée avec la source, sinon la même pièce cible.
  Un usinage recopié trop loin d'une cible non répétée est sans effet ; le panneau Répéter le dit.
- Graphe sans cycle : brutes (la sienne et les pièces référencées) → usinage → pièce usinée ;
  un usinage ne lit jamais une pièce usinée, comme un assemblage (ADR 0006).
- Pièce référencée supprimée ou qui ne touche plus : l'usinage garde sa dernière valeur et
  l'avertit (vue rapport, panneau, Structure), sans bloquer le recalcul (comme l'arête perdue,
  ADR 0063).
- Différence avec un assemblage : l'usinage ne coupe que **sa** pièce ; l'autre pièce est
  seulement lue. Si les deux pièces doivent être usinées (mi-bois, rainure-languette), c'est un
  assemblage.
- Les références restent des propriétés lisibles (`App::PropertyLinkSub`) : un utilisateur
  avancé peut aussi les remplacer par ses propres expressions.

**Choix du lot U-b2** (développeur, 2026-12-09, à contester) :

- **Propriétés** (`PartMachining` `Version` 2, ajoutées à la migration depuis la version 1, vides) :
  `PositionLinkU`, `PositionLinkV`, `LengthLink`, `WidthLink` (`App::PropertyLinkSubGlobal` :
  la portée globale évite « Links go out of the allowed scope » quand l'ensemble est dans un autre
  Std Part ; sous-élément = code de face local `"X+"`…, ou aucun pour la pièce entière),
  `LengthGap`, `WidthGap` (`App::PropertyDistance`, jeu signé) et `ReferenceCache` (texte JSON
  caché : dernier intervalle lu de chaque référence).
- **Position** : la cote ancrée (§ 5) se mesure sur l'**intervalle** que la référence occupe sur u
  (ou v) de la face usinée, au lieu de la face entière : « du début » = début de l'intervalle +
  décalage, « centre » = milieu + décalage, « de la fin » = fin de l'intervalle - décalage (vers
  l'intérieur de la référence). L'intervalle est celui de la face désignée de l'autre pièce
  (une face perpendiculaire à l'axe n'a aucune étendue : début = milieu = fin), ou de sa boîte
  entière ; il est exprimé dans le repère de la pièce usinée (placements globaux des deux pièces),
  donc il suit les rotations.
- **Taille** : seules la **longueur et la largeur de la forme** (`ShapeLength`, `ShapeWidth` :
  rectangle, oblong, triangle) peuvent se référer à une pièce ; valeur = étendue de la référence
  sur u (longueur) ou v (largeur) de la face usinée + jeu, avant rotation de la forme. Une face
  vue de chant (étendue nulle sur un axe) donne l'étendue de la boîte entière sur cet axe. Dans le
  panneau, le champ d'une taille référencée règle le **jeu** (négatif permis) ; une expression se
  pose sur `LengthGap` / `WidthGap` (propriétés), pas depuis le panneau. Poser une référence de
  taille retire l'expression de `ShapeLength` / `ShapeWidth` ; détacher rend la valeur saisie.
- **Désignation** : ⌖ à côté de la cote, puis un clic dans la vue 3D : face d'une pièce (la face
  de sa boîte dont la normale, lue dans le repère local, est à 8° près), autre partie d'une
  pièce (la pièce entière), **Alt + clic** (l'ensemble qui contient la pièce), ou sélection d'un
  ensemble / de son Std Part dans l'arbre ou le panneau Structure. Une pièce usinée désigne sa
  brute. Légende « = <pièce> : début / milieu / fin (+ décalage) » ou « = <pièce> : taille
  (+ jeu) » ; ✕ détache.
- **Refus** : la pièce usinée elle-même ; ce qui n'est ni pièce ni ensemble ; une pièce d'un autre
  document ; une pièce qui dépend de l'usinage ou de la pièce usinée (`OutListRecursive`). Une boucle
  apparue plus tard (expression ajoutée après coup) est lue comme une référence perdue.
- **Référence perdue** : lien vidé par FreeCAD à la suppression de l'autre pièce, face inconnue,
  cotes invalides, boucle. Un emplacement est « actif » s'il a un lien ou une valeur gardée ;
  l'usinage garde le dernier intervalle lu (`ReferenceCache`, mis à jour à chaque recalcul), avertit
  dans la vue rapport et la légende du panneau (en rouge), et la pièce usinée se calcule.
- **Limite connue** : un ensemble n'est lié qu'à lui-même, jamais à son Std Part (la pièce usinée
  est rangée dans ce Std Part : le lien ferait une boucle). Déplacer le Std Part d'un ensemble
  référencé depuis une pièce **extérieure** ne relance donc pas le calcul tout seul (une pièce du
  même Std Part suit : les deux se déplacent ensemble) ; un recalcul forcé (Ctrl + Maj + R) le
  rattrape.

## 5 ter. Modifier la pièce dans la vue 3D (points et arêtes)

Une planche reste une boîte tant qu'on ne touche pas son **contour** ; le contour est un usinage
de plus, de famille **Contour**, posé sur une grande face (`Z+` par défaut) :

1. **Contour** : polygone fermé de points (u, v), créé égal au rectangle de la face. Ce qui sort
   du contour est enlevé sur toute l'épaisseur (pièce chantournée, pied fuselé, pignon, plateau
   à pans coupés). Chaque côté peut être droit ou en **arc** (flèche). Les points restent dans
   le rectangle de la brute : on ne peut qu'enlever de la matière ; pour agrandir la pièce, on
   change ses cotes (poignées existantes), et le contour suit par ses ancrages.
2. **Poignées dans la vue 3D** (même rendu que les poignées en étiquettes, ADR 0068) :
   - **point** : glisser un sommet le déplace dans la face ; aimantation sur les bords, les
     milieux et les autres pièces (ADR 0021, 0058) ; Échap annule ;
   - **arête** : glisser un côté le décale parallèlement (ses deux points suivent) ; Ctrl + glisser
     le **cintre** (côté en arc, flèche affichée) ;
   - double-clic sur une arête : ajoute un point au milieu ; Suppr sur un point : le retire.
   Les cotes du point déplacé s'affichent en direct, saisissables au clavier.
3. **Cotes ancrées** : chaque point garde une référence début / centre / fin sur u et v (§ 5) ;
   « à 30 mm de la fin » reste vrai quand la pièce s'allonge. Un point peut se référer à une
   autre pièce (§ 5 bis).
4. **Débit** : inchangé, la pièce reste débitée dans sa brute (rectangle englobant) ; le plan de
   pièce cote le contour.
5. **Mêmes poignées pour les découpes** : les points d'une forme « Points », d'un triangle, le
   rayon d'un rond se tirent aussi dans la vue.
6. **Limites** : contour plan sur une grande face (pas de déformation hors du plan, pas de pièce
   vrillée) ; contour qui se recoupe refusé (message, dernière forme valide gardée) ; pièce
   en bois de forme libre : on modifie son esquisse dans Sketcher, pas de poignées (lot U-f).

**Choix du lot U-g** (développeur, 2026-12-10, à contester ; maquette C de jv) :

- **Modèle** : famille `contour` de `PartMachining` (`Version` 5). Points = `ShapePoints` (décalage
  sur u, sur v, rayon) + `ContourAnchors` (`App::PropertyStringList`, un `u:v` par point :
  `start`, `center` ou `end`) ; `Face` = `Z+` ou `Z-` seulement. Neuf : les quatre coins (début et
  fin ancrés : la pièce entière, rien n'est enlevé). Un point sans référence (document d'avant)
  est ancré sur le début.
- **Matière enlevée** = boîte de la brute (au plus 0,01 mm hors des deux grandes faces) moins le
  prisme du contour (`NativeSolid`, `features/part_machining_contour.py`) : bornée à la brute, un
  tenon rapporté n'est jamais touché. Contour égal à la face : aucun solide.
- **Validation** (`core/machining/_contour_cut.py`, pur) : face, 3 à 64 points, points dans le
  rectangle de la face (à 1 µm), contour simple (`_contour.py`), rayon (0 ou au moins 0,1 mm,
  assez petit pour les côtés voisins). Un contour impossible déjà enregistré : avertissement,
  pièce calculée sans lui.
- **Gestes** (`core/machining/_contour_edit.py`, `_contour_editor.py`, purs) : saisie à 11 px,
  aimantation au millimètre, aux bords, au milieu et aux autres points (8 px), garde l'écart entre
  le point et le curseur, Échap rétablit le contour du début du geste, double-clic à 6 px d'un
  côté (hors d'une poignée) y ajoute un point arrondi au centième, Suppr refuse sous 3 points,
  un geste qui donnerait un contour impossible est refusé (dernière forme valide gardée).
- **Cotes** : longueur de chaque côté en permanence ; pour le point actif, sa distance à la
  référence sur u et sur v, avec ses lignes de cote. Un clic sur une cote donne le focus au champ
  du panneau (le côté active son point d'arrivée) : la saisie reste dans le panneau, l'édition
  directe sur un texte Coin3D étant trop fragile.
- **Commande** : « Contour » (`Menuiserie_Contour`), rubrique Usinages, une seule pièce ; elle
  rouvre le contour existant. **Icône de « Découper » partagée** : une icône neuve demanderait trois
  propositions et le choix de jv.
- **Pas dans ce lot** : poignées d'arête (décaler un côté, Ctrl + glisser pour cintrer) ; les
  arcs viennent du rayon des sommets. Poignées des formes « Points », triangle et rond d'une
  découpe (§ 5 ter point 5) : le module `gui/contour_handles.py` est fait pour les accueillir.
- **Un seul panneau à la fois** : pendant l'édition, les flèches de la pièce ne sont pas
  affichées (`DragSession` ne cible rien tant qu'un panneau d'une autre commande est ouvert), donc
  jamais deux jeux de poignées (§ 9).

**Choix du lot U-i** (développeur, 2026-12-09, à contester) :

- **Propriétés** (`PartMachining` `Version` 3, ajoutées à la migration depuis la version 2, vides ;
  famille `footprint` ajoutée à la fin de `Family`) : `ThroughParts`, `FootprintGap`, `ThroughCount`
  et, déjà là, `Face` et `Depth` (0 : débouchant).
- **`ThroughParts` = `App::PropertyLinkListGlobal`** (liste, pas `LinkSubGlobal`) : une empreinte a
  plusieurs pièces traversantes (jv) et la désignation se fait toujours par la pièce entière, jamais
  par une face (aucun code de face à porter, donc pas de sous-élément). Globale, comme les
  références du lot U-b2 : une pièce rangée dans un autre Std Part reste liable. Les liens vont à
  la **brute** ; jamais à la pièce usinée de la traversante (sinon boucle quand deux pièces
  s'empreintent : A découpée pour B et B pour A ne forme aucun cycle, vérifié en intégration).
- **`FootprintGap`** (`App::PropertyDistance`, 0,5 mm, de 0 à 20 mm) : jeu tout autour de la forme. **`ThroughCount`** (masquée, lecture seule) : nombre de pièces posées par
  l'API ; FreeCAD retire de la liste une pièce supprimée, ce nombre seul dit qu'elle manquait.
- **Calcul : la forme réelle de la brute traversante** (jv, 2026-12-09 : une feuillure avait déjà
  enlevé la boîte englobante d'une écharpe en diagonale, ADR 0077). Pour chaque pièce traversante :
  sa `Shape` brute (une pièce en biais, tournée, ronde — cylindre dessiné —, profilée ou
  dessinée) est posée dans le repère de la pièce à découper par les `Placement` globaux des deux
  pièces, agrandie du jeu par `makeOffsetShape(jeu, tol, join=2)` (jonction « intersection » :
  angles vifs ; repli `join=0` si cela échoue), puis limitée à la couche de profondeur si
  l'empreinte est borgne (intersection avec la boîte de la couche, qui dépasse de 0,01 mm hors des
  faces comme les perçages). Ce solide FreeCAD déjà calculé (`NativeSolid`, `features/solids.py`)
  est retiré comme les autres usinages, avec son étiquette de la carte d'éléments (ADR 0056) ;
  comme il n'est pas hachable, la forme usinée d'une pièce portant une empreinte n'entre pas dans
  le cache des formes. Repli sur la **boîte** (polyèdre convexe de `core/machining/_footprint.py`,
  la boîte de la traversante grossie du jeu) : sans avertissement si la pièce traversante n'a pas
  (encore) de forme ; **avec** avertissement (« n'a pas pu être agrandie ») si l'offset échoue avec
  les deux jonctions ou si une booléenne échoue.
- **Pièces qui se touchent** : jugé sur la **forme réelle**, jamais sur la boîte : l'intersection
  (`common`) de la forme de la traversante, sans jeu, avec la matière de la pièce à découper
  (limitée à la couche si l'empreinte est borgne) doit avoir un volume d'au moins 0,1 mm³ ; un simple
  contact, ou une pièce rendue voisine par le jeu seul, ne découpe rien. Sinon : avertissement
  « ne se touchent plus », pas d'erreur. Une pièce dont seule la boîte recouvre la pièce
  (cornière, pièce en L) ne la découpe donc pas.
- **Profondeur** : 0 débouchant ; sinon mesurée depuis `Face`, que l'API choisit à la création du
  côté de la première pièce traversante (la face dont l'axe est celui où son centre dépasse le plus
  de la boîte de la pièce, `Z+` si le centre est dedans) ; plus profonde que l'épaisseur traversée :
  débouchant. Le panneau ne montre pas la face.
- **Refus** : la pièce découpée elle-même (brute ou usinée), un ensemble ou tout ce qui n'est pas une
  pièce de bois, une pièce d'un autre document, une pièce qui dépend de la pièce usinée ou de
  l'usinage (`OutListRecursive`), zéro ou plus de vingt pièces traversantes, jeu hors de 0 à 20 mm,
  profondeur négative. Une boucle apparue plus tard (expression ajoutée après coup) : la pièce est
  ignorée et avertie.
- **Avertissements** (vue rapport, jamais une erreur) : pièce qui ne touche plus, pièce perdue
  (supprimée : `ThroughCount` > liste ; cotes illisibles), pièce en boucle.
- **Plan de pièce et débit** : « empreinte de Montant gauche, jeu 0,5 » (« A, B et C » pour
  plusieurs ; « prof. 10 (Parement) » si elle est borgne) ; le résumé du débit compte une
  empreinte par pièce traversante (« 2 empreintes »).
- **Panneau** (maquette F) : trois étapes numérotées dans un seul panneau ; « Pièces traversantes »
  (le terme retenu par jv, la maquette disait « Pièce qui passe »). Une pastille ✕ par pièce
  traversante la retire (la maquette montrait ✓). Avec une seule pièce sélectionnée, l'usinage est
  créé au premier clic sur une pièce dans la vue 3D, « OK » grisé avant. Le choix de la face de la
  profondeur n'est pas dans le panneau.
- **Commande** : `Menuiserie_Footprint`, rubrique Usinages, active avec au moins une pièce de bois
  sélectionnée ; double-clic sur une empreinte : ce panneau. La vignette grisée « Empreinte » du
  panneau « Découper » est retirée (elle faisait doublon).
- **Limite connue** : comme pour les références (§ 5 bis), déplacer le Std Part d'une pièce
  traversante rangée ailleurs que la pièce découpée ne relance pas le calcul tout seul ; un recalcul
  forcé (Ctrl + Maj + R) le rattrape.

## 6. Modèle (ADR 0083)

- **Objet `PartMachining`** (`Part::FeaturePython`, type `Menuiserie::PartMachining`, nom affiché
  « Usinage »), un par usinage (série comprise), lié à une pièce **brute** (`Part`). Forme vide ;
  `execute()` ne vérifie que ses bornes ; il écrit seulement, si leur texte change, les dernières
  valeurs lues de ses références (`ReferenceCache`, exception documentée dans l'ADR 0083).
  `Version` = 5 (v2 références, v3 empreinte, v4 esquisse, v5 contour).
- **`MachinedPart.Machinings`** : nouvelle liste en lecture seule ; `MachinedPart` passe en
  `Version` 3 (liste vide à la migration).
- **Graphe** sans cycle : brute, pièces référencées et esquisse éventuelle → usinage → pièce
  usinée.
- **Ordre** : `brute − bande − profils − trims, + ajouts − enlèvements des assemblages − usinages`.
  Les usinages passent en dernier : un perçage traverse aussi un tenon rapporté. Un usinage qui
  touche la zone d'un assemblage donne un avertissement, pas une erreur.
- **Usinages de contour** (Contour, Coin, Découpe de bord, Encoche) : leurs solides sont bornés à
  la boîte de la brute ; ils ne retirent jamais un ajout d'assemblage qui dépasse (tenon,
  languette). Les autres usinages (trous, lumières, empreintes) ne sont pas bornés.
- **Usinage hors matière** : entièrement hors de la pièce → erreur de l'usinage (il le signale,
  la pièce reste calculée sans lui) ; en partie hors → permis (c'est une encoche).
- **Calcul en `core/machining/`**, Python pur sans FreeCAD : registre de familles (une stratégie
  par famille), ancrage des positions, séries ; il rend des `PlanSolid` dans le repère local de
  la pièce. `features/solids.py` les convertit en solides `Part`.
- **Réutilisation dans un autre atelier** : `core/machining` ne dépend que de `core/geometry` et
  `core/_extrusion` ; il prend en entrée les cotes de la pièce et une description d'usinage, sans
  rien connaître de `WoodPart`. Le côté FreeCAD lit la pièce par une petite interface (cotes,
  repère local) qu'un autre atelier peut fournir.

## 7. Interface

Trois commandes dans une rubrique « Usinages » de la barre et du menu : **Percer**, **Découper** et
**Empreinte** (lot U-i : l'empreinte d'une autre pièce a sa propre commande, § 5 bis ; icônes choisies
par jv). Parcours :

1. sélectionner une face de la pièce dans la vue 3D (ou la pièce : face `Z+` par défaut) ; la
   face cliquée est traduite en code local par sa normale dans le repère de la pièce (face non
   plane ou en biais d'une pièce en bois : face `Z+`, ou face native : reste du lot U-f, § 4.5) ; plusieurs
   pièces sélectionnées : un usinage par pièce, mêmes réglages, une seule transaction (comme les
   profils d'arête) ;
2. le panneau s'ouvre avec la famille, la forme (vignettes), la face, les cotes ancrées et la
   série ; l'endroit cliqué sert de position de départ ;
3. à côté de chaque cote, un bouton « référence » : clic sur une face ou une arête d'une autre
   pièce, la cote devient « depuis cette pièce » (ou « = sa largeur + jeu ») ; la pièce
   référencée est surlignée ;
4. aperçu en direct dans la vue 3D à chaque changement (règle jv 2026-10-22), axes u/v dessinés ;
5. double-clic sur l'usinage (arbre, panneau Structure) : retour au panneau.

Panneau Structure : les usinages sous leur pièce, comme les profils. Trois maquettes du panneau
sont proposées à jv avant tout code d'interface.

## 8. Liste de débit, plans, quincaillerie

- **Débit** : cotes inchangées (le débit est celui de la brute). Résumé des usinages (« usinages :
  4 trous, 1 encoche ») dans la colonne « Remarque », comme les coupes en biais, pour ne pas
  décaler les colonnes de la feuille (jv, Q6 ; lot U-e).
- **Plan de pièce** (ADR 0053) : chaque usinage ajouté au tableau des usinages (famille, face,
  cotes depuis le coin bas gauche, diamètre, profondeur, nombre), et dessiné sur les vues.
- **Quincaillerie** (ADR 0033) : un usinage peut, plus tard, être prérempli par une référence du
  catalogue (boîtier d'excentrique, passe-câble) : hors jalon (jv, Q5). Les perçages imposés par une
  quincaillerie à deux pièces restent des assemblages.
- **Export CNC** : hors périmètre (jv, Q7).

## 9. Interactions avec l'existant

- **Répétition** (ADR 0043, 0050) : option « Recopier les usinages » (cochée par défaut ;
  réalisée, ADR 0090, `repetition.md` § 3 bis) ; la copie reçoit alors ses propres objets
  `PartMachining`, paramètres liés par expressions à ceux de la source (jv, Q4).
- **Réparer les assemblages** (ADR 0074) : rien à réparer, les usinages ancrés suivent les cotes.
- **Profils d'arête** : une arête créée par une découpe n'est pas profilable dans ce jalon, mais
  devra l'être plus tard avec les commandes de profil existantes (jv, Q8) : les solides
  d'usinage sont étiquetés dans la carte d'éléments de la pièce usinée (ADR 0056) pour que
  leurs arêtes gardent un nom stable.
- **Ensembles** : aucun changement, l'usinage suit la pièce ; un ensemble qui étire la pièce
  déplace ses usinages selon leurs ancrages.
- **Assemblages, aimantation, distances** : ils travaillent toujours sur la brute (sa boîte),
  pas sur le contour usiné, comme pour une pièce en bois avant l'ADR 0077. Un assemblage posé
  sur une zone enlevée par un contour est averti. Limite connue de ce jalon.
- **Suppression** : supprimer la pièce supprime ses usinages (comme ses profils) ; supprimer un
  usinage rend la matière ; une pièce sans assemblage, profil ni usinage redevient une simple
  brute (pièce usinée retirée, règle existante de `removal_refusal`).
- **Poignées** : les poignées du contour ne s'affichent que pendant l'édition d'un usinage
  Contour ; hors édition, les poignées de cotes de la pièce (ADR 0068) restent seules.
- **Autres addons** (ADR 0007) : la forme de la pièce usinée reste un `Part::Feature` ordinaire ;
  l'objet `PartMachining` a une forme vide ; aucun objet d'un autre atelier n'est modifié
  (l'esquisse d'une découpe libre est seulement lue).

## 10. Contraintes et persistance

- Chemins figés : `freecad.menuiserie.features.part_machining.PartMachining` et le view provider
  correspondant ; proxy sans état ; `Version` = 5 (références v2, § 5 bis ; empreinte v3 ; esquisse v4, § 4.5 ;
  contour v5, § 5 ter) ; noms des propriétés jamais renommés.
- Bornes : 500 usinages par pièce, 1 000 éléments par série (temps de calcul des booléennes),
  diamètre ≥ 1 mm et ≤ 200 mm (trou, lamage, fraisure, y compris la valeur par défaut
  résolue), décalages, marges et pas ≤ 10 000 mm, écart minimal de 0,1 mm entre fraisure et
  trou, profondeur > 0 et ≤ épaisseur traversée.
- Messages traduisibles (`QT_TRANSLATE_NOOP`), textes courts.
- Tests : unitaires (`core/machining`), intégration FreeCAD 1.1 (forme, réouverture, migration
  `MachinedPart` v2 → v3), QTest du panneau (ADR 0059), captures en CI.

## 11. Lots (sous-issues)

| Lot | Contenu | Dépend de |
|---|---|---|
| **U-a** | `core/machining` : perçages (trou, lamé, fraisé), cotes ancrées, séries ligne / grille / système 32 | — |
| **U-b** | `core/machining` : formes du § 4.3 (rectangle, rond, oblong, triangle, polygone, arc, secteur, points), lumière, encoche, découpe de bord, rainure arrêtée, coin | U-a |
| **U-b2** (fait) | références à une pièce ou un ensemble : position et taille (§ 5 bis) | U-b, U-c |
| **U-i** (fait) | commande dédiée « Empreinte » : calcul, panneau, icône (maquettes d'abord) ; empreinte sur la **forme réelle** de la pièce traversante (jv, 2026-12-09) | U-c |
| **U-c** | objet `PartMachining`, `MachinedPart` v3, API `make_drilling` / `make_cutout`, persistance | U-a |
| **U-d** | commandes Percer / Découper, panneau, icônes (après choix des maquettes), Structure | U-c, choix de jv |
| **U-e** | plan de pièce et liste de débit | U-c |
| **U-f** (fait, #299) | découpe libre par esquisse (§ 4.5) ; faces natives : esquisse sur une face plane parallèle à l'enveloppe, le reste est listé au § 4.5 | U-c |
| **U-g** (fait) | contour modifiable : famille Contour, poignées de points et d'arêtes dans la vue 3D, arcs (§ 5 ter) ; maquettes à part | U-b, U-c, U-d |
| **U-h** (après le jalon, #305) | assemblages, aimantation, distances sur le contour réel : aimantation d'abord, puis feuillure / rainure (ADR 0077), puis les autres | jalon terminé |
| plus tard | préréglages du catalogue de quincaillerie, export CNC | Q5, Q7 |

Branche de jalon et sous-branches squash-fusionnées, PR finale vers `main` ; revue par les agents
Claude et CI verte avant d'annoncer une PR prête.

## 12. Réponses de jv (2026-12-09)

| Q | Réponse | Effet sur la spec |
|---|---|---|
| Q1 formes | d'accord | § 4.3 inchangé |
| Q1 bis références | **position et taille**, d'une **pièce ou d'un ensemble** ; puis (même jour) « ajoute l'empreinte » | § 5 bis : un ensemble (ADR 0008) est aussi une cible de référence ; empreinte d'une pièce dans le jalon |
| Q2 commandes | deux (Percer, Découper) | § 7 inchangé |
| Q3 placement | début, centre (milieu), côté (fin) | § 5 : trois références par axe |
| Q4 copies | **une option** | case « Recopier les usinages » (libellé de jv, 2026-12-22) dans le panneau Répéter, cochée par défaut |
| Q5 quincaillerie | après | hors jalon |
| Q6 débit | oui, résumé | lot U-e |
| Q7 CNC | pas traité ici | hors jalon |
| Q8 profils sur une découpe | pas maintenant, **mais possible plus tard avec les commandes de profil existantes** | contrainte d'architecture : les arêtes créées par un usinage doivent pouvoir être désignées de façon stable par un `EdgeProfile` (carte d'éléments de la pièce usinée, ADR 0056) ; aucun choix de ce jalon ne doit l'empêcher |
| Q9 contour en 3D | pas sur les chants pour le moment | § 5 ter : grandes faces seulement |

**Empreinte** : commande dédiée (jv, 2026-12-09), lot U-i. **Forme réelle** (jv, 2026-12-09) : l'empreinte
suit la forme exacte de la pièce traversante (biais, rotation, rond, profil), jamais sa boîte
englobante ; « se touchent encore » se juge aussi sur la forme (§ 5 bis point 3).

**Précisions du lot U-a** (retenues par l'architecte, à contester si besoin) : la profondeur d'un
trou est celle du fût, la pointe 118° s'ajoute dessous et est ignorée si le trou débouche ; entraxe
d'une série ≥ plus grand diamètre + 2 mm ; système 32 borgne de 12 mm de profondeur, ligne à
37 mm du début sur l'autre axe ; lamage et fraisure moins profonds que le trou, angle de fraisure
entre 10° et 170° ; axes u et v toujours dans le sens positif des axes locaux (X± : u = Y, v = Z ;
Y± : u = X, v = Z ; Z± : u = X, v = Y), « début » désigne donc le même bout sur une face et sa
contre-face.

**Choix de jv (2026-12-09)** : icône Percer **B** (mèche réaliste) ; poignées du contour
**C** (poignées aux points, toutes les cotes du contour affichées et saisissables) ; panneau
Empreinte et icônes Découper / Empreinte : nouvelles propositions demandées ; terme retenu :
« Pièce à découper » / « **Pièce traversante** » ; panneau Empreinte **F** (étapes numérotées ① pièce à
découper, ② pièce traversante, ③ réglages ; Ctrl + clic ajoute une autre pièce traversante : un
usinage Empreinte peut donc avoir **plusieurs** pièces traversantes, propriété
`App::PropertyLinkList` vers leurs brutes)
(`/mnt/project-files/decoupes-percages/maquettes-3/`).

**Icônes (jv, 2026-12-09)** : dessinées avec le moteur `tools/icones_svg.py` (style de l'atelier) :
Percer B (mèche d'acier au-dessus du trou), Découper H (encoche au coin et lumière oblongue),
Empreinte G (montant qui traverse l'étagère, passage orange). Sources :
`/mnt/project-files/decoupes-percages/icones-v2/icones.py`.

**Maquette du panneau : A** (jv, 2026-12-09) : panneau unique à vignettes de formes, bouton de référence à côté de chaque cote. Contour réel pour les assemblages : lot U-h après le jalon (jv, 2026-12-09).

## 13. Contrôle fonctionnel (2026-12-09)

Relecture complète de la spec à la demande de jv, chaque point classé par sévérité et corrigé
dans le texte ci-dessus.

| Sév. | Point trouvé | Correction |
|---|---|---|
| Bloquant | Le Contour enlevait tout ce qui sort du polygone, après les ajouts : il aurait coupé les tenons et languettes qui dépassent de la brute | § 6 : usinages de contour bornés à la boîte de la brute |
| Majeur | Référence à un ensemble : lire son enveloppe calculée depuis les pièces usinées créait un cycle | § 5 bis : un ensemble est lu par ses cotes et son `Placement` seulement |
| Majeur | Contour : rien ne disait ce qui se passe si on tire un point hors de la pièce | § 5 ter : points bornés à la brute ; agrandir = changer les cotes |
| Majeur | Assemblages, aimantation et distances ignorent le contour usiné, sans que la spec le dise | § 9 : limite écrite, assemblage sur zone enlevée averti |
| Majeur | Empreinte demandée dans le jalon par jv | § 5 bis, § 11, § 12 mis à jour ; calcul et cas « ne se touchent plus » précisés |
| Mineur | Copie avec référence : la cible de la copie n'était pas définie | § 5 bis : même cible, note dans le panneau Répéter |
| Mineur | Usinage hors de la pièce : comportement non défini | § 6 : entièrement hors = erreur de l'usinage, en partie = permis |
| Mineur | Face cliquée dans la vue 3D → code local : non décrit ; plusieurs pièces sélectionnées non traitées | § 7 : normale dans le repère local ; un usinage par pièce, une transaction |
| Mineur | Référence et expression sur la même cote : conflit non réglé | § 5 bis : l'une remplace l'autre |
| Mineur | Suppression de la pièce ou de l'usinage, retour à une simple brute : non décrit | § 9 |
| Mineur | Poignées du contour et poignées de cotes de la pièce en même temps | § 9 : poignées du contour seulement en édition |
| Mineur | « Chant avant » du système 32 : notion du monde, contraire au § 5 | § 4.4 : « chant choisi » |
| Mineur | § 8 renvoyait encore aux questions Q5 à Q7 tranchées ; issue « à créer » ; ordre des lots U-f / U-g | corrigés |

Points vérifiés sans problème : graphe sans cycle pour les pièces (brutes seules lues),
persistance et migration, nommage topologique (codes locaux, carte d'éléments), compatibilité
avec les autres ateliers, règle « une seule façon d'usiner », rotation de la pièce, liste de
débit inchangée, réutilisation de `core/machining`.
