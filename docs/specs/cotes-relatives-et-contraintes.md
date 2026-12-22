# Cotes en pourcentage ou en fraction, et usinage entièrement contraint

- Statut : **validée** : maquette A choisie par jv le 2026-12-18 (questions du § 6 acceptées avec elle)
- Date : 2026-12-18
- Issue : #317 (suite de #292, PR #300)
- ADR : un nouvel ADR ([0088](../adr/0088-cotes-fixees-d-un-usinage.md)) si le choix A ou B est retenu (une propriété ajoutée, § 5)
- ADR liés : [0009](../adr/0009-suivi-par-expressions-natives.md),
  [0083](../adr/0083-usinages-d-une-piece.md)

## 1. Demande

jv (2026-12-17) : « je veux pouvoir définir les cotes en % ou fraction. Vérifie aussi si le dessin
est complètement contraint ou pas. »

jv (2026-12-18) : « Si possible reprends les contraintes de FreeCAD, développe le moins possible. »

D'où la règle de cette spec : **ne rien inventer que FreeCAD fait déjà**. Une cote relative est une
**expression FreeCAD** (ADR 0009) ; l'état « contraint » se lit et s'affiche **comme dans le
Sketcher** (message, couleur verte réglée dans les préférences de FreeCAD) ; une découpe par
esquisse reprend l'état du Sketcher lui-même.

## 2. Cotes en pourcentage ou en fraction

### 2.1 Saisie

Dans un champ de cote du panneau Percer / Découper **ou** dans le champ posé sur une étiquette de
la vue 3D, on tape au choix :

| Saisie | Lu comme |
|---|---|
| `120`, `120 mm`, `12 cm` | millimètres (comme aujourd'hui) |
| `50 %`, `33,3%` | pourcentage |
| `1/2`, `2/3`, `1 / 3` | fraction (entiers, dénominateur de 1 à 100) |

Une valeur relative hors de 0 à 100 % (fraction hors de 0 à 1) est refusée avec un message,
comme une cote trop grande.

### 2.2 Ce que l'atelier enregistre : une expression FreeCAD

La saisie relative n'écrit pas un nombre : elle pose sur la propriété une **expression native**
qui suit la pièce. Exemple, « 1/3 » dans la position sur u (longueur) d'une découpe de l'étagère
`Part003` :

```
UOffset = Part003.Length * 1 / 3
```

Conséquences, sans code de plus :

- la cote **reste relative** : si l'étagère passe de 600 à 900 mm, la découpe passe de 200 à 300 ;
- l'expression se voit et se modifie dans l'éditeur de propriétés, l'icône ƒx du champ s'allume ;
- taper ensuite un nombre en mm retire l'expression (règle de l'ADR 0009 déjà en place) ;
- graphe inchangé : l'usinage lit déjà sa brute (`Part`), pas de cycle.

Pourcentage : `Part003.Length * 0.5` ; fraction : `Part003.Length * 1 / 3`. L'atelier relit
l'expression pour l'afficher : la forme `<pièce>.<cote> * a / b` s'affiche « a/b », la forme
`<pièce>.<cote> * x` s'affiche « x × 100 % » ; toute autre expression s'affiche en mm avec ƒx.

### 2.3 Pourcentage de quoi

**De la longueur de la face sur l'axe de la cote**, mesurée depuis la référence choisie (début,
milieu, fin), pour la cote **telle qu'elle est affichée** :

- position « du début » 1/3 : l'endroit coté est au tiers de la longueur depuis le début ;
- position « de la fin » 25 % : au quart de la longueur depuis la fin ;
- coté **depuis le centre** de la forme (réglage par défaut de PR #300) : c'est le centre qui est
  au tiers ; « 50 % » centre donc la forme ;
- coté **depuis le bord** de la forme : c'est le bord qui est au tiers, et **ce bord devient le point
  posé** sur la position (§ 2.5) : le décalage stocké est la part telle quelle, sans constante
  (`Part003.Length * 1 / 3`) ; si la taille de la forme change ensuite, c'est ce bord qui garde sa
  place (première version de cette règle, remplacée le 2026-12-18 : la demi-étendue s'ajoutait en
  mm, `Part003.Length * 1 / 3 + 80 mm`, et le centre gardait sa place).
- référence « milieu » : la fraction se compte depuis le début ; la référence passe à « du début »
  (une fraction depuis le milieu n'a pas de sens pour un menuisier).

Règle simple pour l'utilisateur : **la fraction vaut pour la cote où on l'a tapée**.

Cotes concernées : les positions sur u et v, la longueur et la largeur de la forme (rectangle,
oblong, triangle : pourcentage de la longueur ou de la largeur de la face). Pas les diamètres,
rayons, angles ni profondeurs (une fraction n'y a pas de sens clair) : la saisie y est refusée.

### 2.4 Limites (pour développer le moins possible)

- Cote **référencée à une autre pièce** (§ 5 bis de la spec des découpes) : pas de pourcentage de
  l'intervalle de la référence dans ce lot (il faudrait une expression sur une valeur calculée par
  l'atelier). La saisie relative y est refusée avec un message ; à rouvrir si jv en a besoin.
- Points du **contour** modifiable (famille Contour) : mm seulement dans ce lot.
- Pas d'expression sur un **ensemble** dans ce lot (la pièce usinée seulement).

### 2.5 Une cote tapée sur un bord garde ce bord

Retour de jv (2026-12-18) : « je dessine un rectangle de 100 de large, je définis la cote à droite
à 300, puis je modifie la largeur du dessin à 120 : le côté droit reste à 300 ».

La position (`UOffset`/`VOffset`, référence début/milieu/fin) place le point `ShapeAnchor` de la
forme (par défaut le centre de sa boîte ; valeurs existantes `u-`, `u+`, `v-`, `v+`, coins `u-v-`…,
aucune propriété de plus). Quand une cote de position est **tapée** sur une étiquette de la vue 3D (valeur, % ou
fraction) :

| Mode « Coter depuis le centre » | Point posé sur l'axe de la cote | Décalage stocké |
|---|---|---|
| décoché (depuis le bord) | le bord de la forme du côté de l'étiquette : gauche/début `u-`, droite/fin `u+`, bas `v-`, haut `v+` ; combiné avec l'autre axe en coin (`u+v-`…) | la valeur tapée telle quelle (référence début pour gauche/bas, fin pour droite/haut) |
| coché (depuis le centre) | le centre de la boîte sur cet axe | la valeur tapée |

L'autre axe garde son point et sa place. Conséquences :

- un changement de taille (étiquette de taille, poignée, champ du panneau, propriété) **garde le bord
  défini** ; l'expression relative n'a plus de constante (`Part.Length * 1 / 3`) ;
- les cotes de la vue 3D mesurent le **centre de la boîte** (et non plus le point posé) quand la case
  est cochée, la poignée de déplacement est au centre de la boîte (`ShapeBox.middle`) ;
- poignées de taille : tirer le côté **opposé** au bord fixé ne le déplace pas (la poignée reste
  libre même si la position est fixée) ; tirer le **bord fixé** déplace le point posé : il est
  grisé (règle de § 3.5, « Cote fixée, côté tiré ») ;
- **pas de nouvel ancrage**, l'ancien décalage (avec constante) reste, pour un perçage (pas de
  `ShapeAnchor`), une forme **tournée** (le bord de sa boîte n'est pas un point de la forme) et une
  forme dont l'origine (`origin`) n'est ni au bord ni au milieu de sa boîte (triangle de biais, polygone par points) ;
  une série répartie entre ses marges se place par ses marges ;
- la saisie dans le **champ du panneau** est celle de l'étiquette (§ 3.6) : elle pose le même point
  et garde le même bord (la limite « une position tapée dans le panneau ne garde pas le bord » est
  levée) ;
- une forme ramenée au milieu de sa face (changement de face) repasse au centre.

## 3. Usinage entièrement contraint

### 3.1 Ce que veut dire « libre »

Dans le Sketcher, un élément est libre tant qu'aucune contrainte ne fixe sa position : on peut le
tirer à la souris. Ici, toutes les cotes ont toujours une valeur ; l'équivalent est :

- une cote est **fixée** quand elle vient d'une valeur **tapée** (panneau ou étiquette), d'une
  expression (dont % et fraction), d'une référence à une autre pièce ou d'un préréglage choisi
  dans une liste (diamètre de charnière…) : un **cadenas fermé** la marque ;
- une cote est **libre** sinon : valeur posée par défaut à la création, glissement de la forme ou
  d'une poignée de taille (étiquette d'origine, sans marque).

**Une cote fixée l'est aussi pour la souris** (demande de jv du 2026-12-18, § 6) : elle ne change
jamais au glissement. La forme ne glisse que sur ses axes libres (position u fixée : elle ne glisse
que sur v ; les deux fixées : la poignée de déplacement est grisée et non tirable) ; une poignée de
taille dont la longueur ou la largeur est fixée, la poignée de rotation d'un angle fixé et un point
du contour dont la coordonnée est fixée sont grisés de la même façon (axe libre seul pour un point).
**Poignée de côté** : règle par axe de § 3.5 (retour de jv du 2026-12-20, § 6, point 9) ; elle n'est
grisée que si tirer ce côté changerait forcément une cote fixée (la taille, ou la cote du côté tiré).
Un clic sur le **cadenas** (étiquette 3D ou panneau) libère la cote : elle quitte la liste ; une
expression qui la pilote (dont % et fraction) est retirée, la valeur du moment reste ; une référence
à une autre pièce reste (message « Cote liée à *pièce* : détacher la référence pour la libérer »).
Un clic sur la valeur de l'étiquette ouvre toujours la saisie.

Un usinage neuf n'a rien de fixé. L'angle 0° jamais tapé ne compte pas (ni libre ni fixé : pas de
cadenas, la rotation reste possible) ; tourné à la souris il est libre, tapé il est fixé.

Par famille :

| Famille | Cotes comptées |
|---|---|
| Perçage, série de perçages | position u, v (et pas de la série s'il a été tiré) |
| Formes de la liste | position u, v ; tailles de la forme ; angle |
| Découpe par esquisse | **état du Sketcher lui-même** (propriété `FullyConstrained` de l'esquisse) ; rien à compter |
| Contour (points à la souris) | chaque point : u et v ; libre par défaut et au glissement, fixé si sa cote a été tapée |
| Empreinte | toujours contrainte (la forme vient de l'autre pièce) |

### 3.2 Où l'indicateur s'affiche (maquette A recommandée)

- **Panneau** : une ligne en tête, avec les mots du Sketcher : « Entièrement contraint » (vert) ou
  « Sous-contraint : *n* cotes libres » ; clic sur le lien : les cotes libres clignotent dans la
  vue.
- **Vue 3D** (maquette C de jv, 2026-12-18 21 h 10) : le **cadenas blanc est dans la partie colorée**
  de l'étiquette (rouge u, vert v ; la partie colorée s'élargit juste assez) : **fermé** pour une cote
  fixée, **ouvert et estompé** pour une cote libre qu'on peut fixer ; une cote **calculée** (grise,
  § 3.5) porte un **cadenas fermé sur fond gris**, inactif : un clic ne change rien ; son infobulle
  donne la valeur, l'égalité par les deux cotes fixées (omise pour une forme tournée ou une série
  répartie) et « Libérez une autre cote en <axe> pour la fixer. » ; l'angle porte cadenas et ∠ dans sa partie colorée. Clic sur le
  cadenas fermé : libère ; clic sur le cadenas ouvert : **fixe la cote à sa valeur actuelle** sans la
  retaper (transaction annulable) ; clic sur la valeur : saisie. La forme
  prend la **couleur « entièrement contraint » du Sketcher** (lue dans les préférences de FreeCAD,
  vert par défaut) quand tout est fixé.
- **Panneau** : un bouton cadenas plat à droite du champ de chaque cote, même logique : fermé
  (infobulle « Cote fixée : cliquer pour la libérer »), ouvert (« Cote libre : cliquer pour la fixer
  à sa valeur ») ; pour une cote calculée, fermé, grisé, non cliquable, avec la même infobulle que
  sur l'étiquette.
- Rien dans Structure ni dans la liste de débit (à ajouter plus tard si jv le demande).

### 3.3 Stockage

Une propriété de plus sur l'usinage : `FixedDimensions` (`App::PropertyStringList`, lecture seule,
groupe « Usinage ») : noms des cotes fixées (`UOffset`, `ShapeWidth`, `ShapePoints[3].u`…).
Une saisie, un préréglage, une expression ou une référence l'y ajoute ; le cadenas l'en retire.
`PartMachining.Version` passe à 6 ; à la migration la liste est vide : toutes les cotes des
usinages déjà faits sont libres (ils restent déplaçables à la souris). D'où un
[ADR 0088](../adr/0088-cotes-fixees-d-un-usinage.md) court.

Le calcul de la pièce n'en dépend pas : c'est une information, jamais une erreur ni un blocage.

### 3.4 Forme tournée : ses cotes de taille restent

Retour de jv (2026-12-18) : dès que la forme était tournée, les cotes de longueur et de largeur
disparaissaient de la vue 3D. Elles restent : ce sont celles de la forme **avant** sa rotation (la
valeur de `ShapeLength` et `ShapeWidth`), dessinées **le long de ses côtés tournés** (lignes de cote
parallèles au haut et au côté droit de la forme, écartées d'eux comme pour une forme droite, traits de
rappel jusqu'aux bouts du côté). Leurs étiquettes se cliquent et se tapent (mm, %, fraction ; la cote
tapée est fixée). La boîte orange et les cotes de position restent celles de la boîte de la forme
tournée. **Pas de poignée de côté** tant que la forme est tournée (les faire tourner n'est pas fait :
tirer un côté tourné sans déplacer l'autre demande un geste dans le repère de la forme, à reprendre
si jv le demande) ; la taille se règle par la cote tapée ou dans le panneau.

### 3.5 Jamais surcontraint (règle de jv du 2026-12-18, 21 h 10)

« Une pièce ne peut pas être trop contrainte : au moins une cote doit rester modifiable quand la
pièce change de taille. » Sur chaque axe de la face, la forme a trois cotes : **début**, **fin** et
**taille** de la forme.

- Mode **depuis le bord** : au plus **deux** des trois sont fixées ; la troisième est **calculée**
  (grise, cadenas fermé inactif) et suit la pièce. Début **et** fin fixés : la taille est calculée par une
  expression native sur `ShapeLength` / `ShapeWidth` (`<brute>.<Length|Width…> - <début> - <fin>`,
  adaptée à l'axe et au `ShapeAnchor`), retirée quand l'une des deux est libérée. La fin fixée est
  gardée dans `UOpposite` / `VOpposite` de `FixedDimensions`.
- Mode **depuis le centre** : début + fin = longueur de la face, donc au plus **un** des deux est
  fixé ; la taille est indépendante.
- **Perçage** (pas de taille) : au plus un de début / fin. **Contour** et **angle** : hors règle.
- Toute action qui fixerait une troisième cote (cadenas ouvert, saisie, %, référence) est **refusée**
  avec un message façon contrainte redondante du Sketcher : « Cote calculée : deux cotes sont déjà
  fixées sur cet axe ; libérez-en une pour fixer celle-ci. »
- Logique pure : `core/machining/axis_rule.py` (`axis_rule`, `AxisRule`, `Slot`, `Status`).

**Quelle cote absorbe le changement** (retour de jv du 2026-12-20 à 11 h 36 : « si la cote de
positionnement est fixée mais pas la taille de la forme, je dois pouvoir modifier la taille à la
souris ou la cote opposée ; je dois toujours pouvoir modifier tant qu'au moins deux des dimensions
d'un même axe sont libres »). Tout geste ou toute saisie qui change une cote **libre** est permis
tant qu'une **autre** cote libre du même axe absorbe le changement ; les cotes fixées ne bougent
jamais. Sur un axe, début + taille + fin = longueur de la face (mode bord) :

| Geste (axe de la face)                           | Cotes changées   | Permis si                                     |
| ------------------------------------------------ | ---------------- | --------------------------------------------- |
| Tirer le côté début ou fin (bord, ou centre)     | ce côté, taille  | ce côté et la taille sont libres              |
| Glisser la forme (poignée centrale)              | début et fin     | début et fin libres (centre libre, depuis le centre) |
| Taper la cote du côté d'en face de la position   | taille calculée  | taille libre (règle existante, deux fixées)   |

- **Mode bord** : le côté tiré **et** la taille doivent être libres ; si l'autre côté est fixé, il
  reste en place (le point posé est sur ce bord). Début fixé, taille et fin libres : tirer la fin ou
  taper la cote de fin change la taille, tirer le début est grisé. Taille fixée, début et fin libres :
  la forme glisse, les côtés sont grisés. Rien de fixé : tout est libre. Deux fixées : la troisième est
  calculée (refus de la fixer, règle existante).
- **Mode centre** (centre et taille) : centre fixé, taille libre : tirer un côté change la taille
  **symétriquement** autour du centre (il reste en place) ; centre libre : le bord d'en face reste,
  comme avant. Taille fixée : côtés grisés, la forme glisse si le centre est libre. Une forme posée
  par un bord fixé garde ce bord : le côté du bord est grisé, l'autre se tire.
- Décision dans `AxisRule.pull(côté, côtés_du_point_de_pose)` (rend `Pull(keep, absorbed_by)` : la
  taille absorbe ; `keep` : bord d'en face ou point de pose gardé) et `AxisRule.can_slide()` ; geste
  d'exécution dans `core/machining/_shape_pull.py`. Infobulle de la poignée grisée : « Ce côté ne se
  tire pas : cela changerait une cote fixée (la taille, ou la cote de ce côté) ».

### 3.6 Panneau et étiquettes cohérents (retour de jv du 2026-12-20, 21 h 13)

« Il faut que les étiquettes et panneaux soient cohérents. » Le panneau montre et règle **exactement**
les cotes des étiquettes de la vue 3D ; le décalage enregistré (`UOffset`, `VOffset`) n'est plus ce
que le champ affiche. Une seule source : la boîte de la forme (`dim_value`), lue par la vue et par
le panneau (`core/machining/panel_position.py`, `shown_offsets`), sans second calcul.

| Liste du panneau | Étiquette définie de l'axe | Le champ montre |
|---|---|---|
| Du début | gauche (u), bas (v) | **depuis le bord** : du bord de la pièce au bord de la forme du côté du début ; **depuis le centre** : du début de la face au centre de la forme |
| De la fin | droite (u), haut (v) | de même, du côté de la fin |
| Milieu | aucune (ni colorée ni grise) | distance signée du centre de la forme au milieu de la face, dans les deux modes |

- **Même valeur, même arrondi** : le champ reçoit la valeur arrondie au dixième de l'étiquette
  (`dimension_text`). Le décalage enregistré reste gardé par le formulaire (`PositionBox.read`) : un
  champ qui montre une cote ne renvoie jamais ce qu'il affiche comme décalage.
- **Même saisie** : taper dans le champ appelle les fonctions de l'étiquette définie
  (`ShapeEditor.type_value`, `type_text`) : mêmes valeurs écrites, même `ShapeAnchor`, même
  expression relative, mêmes cotes fixées (`FixedDimensions`), mêmes refus (cote calculée,
  surcontrainte, valeur négative ou non finie, part hors de 0 à 100 %). Un refus rétablit le champ.
  Une part (« 1/3 », « 50 % ») tapée avec « Milieu » se compte depuis le début, la liste passe à
  « Du début » (§ 2.3). Un nombre tapé avec « Milieu » pose le centre de la forme à cette distance
  du milieu de la face (`ShapeTyping.middle`), la liste reste sur « Milieu ».
- **Changer la liste** choisit l'étiquette définie, **sans déplacer la forme** ni fixer quoi que ce
  soit (`ShapeTyping.reference`) : le point posé passe sur le bord (ou le centre) du côté choisi, le
  décalage est recalculé, une expression relative de la position est retirée.
- **La case « Coter depuis le centre »** change en même temps les étiquettes et les champs (et le
  point posé à la prochaine saisie, règle de § 2.5), sans rien écrire : la forme ne bouge pas.
- **Cadenas** : celui du champ est l'état de l'étiquette définie (`ShapeEditor.key_status`) :
  fermé, ouvert ou fermé et inactif (calculée, champ grisé) ; un clic fixe ou libère comme sur l'étiquette.
  La ligne « = 1/3 de la longueur » sous le champ vient de la même lecture que le texte de
  l'étiquette. Les tailles (longueur, largeur, forme tournée comprise) sont déjà celles des étiquettes.
- Un champ garde son rôle d'avant (décalage enregistré) sans forme posée (contour, coin, encoche,
  rainure, esquisse), pour une série répartie entre ses marges et pour une position qui suit une
  autre pièce (⌖).

## 4. Maquettes

Dans le dossier du projet `cotes-relatives/maquettes/` (`maquettes.py`, rendu PNG) :

- **A ★ — Comme FreeCAD** : saisie « 1/3 » → expression native (ƒx bleue, rappel « = 1/3 de la
  longueur » sous le champ) ; message et couleur du Sketcher. Le moins de code, rien de nouveau à
  apprendre.
- **B — Fraction en clair, libres en orange** : le champ montre « 1/3 » et « = 200 » ; cotes libres
  en orange avec le mot « libre », bandeau ⚠, marque dans Structure. Plus lisible, mais un
  affichage propre à l'atelier.
- **C — Unité au choix et cadenas** : liste mm / % / fraction et cadenas par cote ; une cote
  verrouillée ne bouge plus à la souris (comme « bloquer » du Sketcher). Le plus explicite, mais
  deux réglages de plus par cote et une règle nouvelle.

## 5. Lots

1. **C-a** : lecture de `50 %` / `1/3` (core pur, testé), écriture et relecture de l'expression,
   affichage dans le champ et sur l'étiquette 3D.
2. **C-b** : `FixedDimensions` (ADR 0088, migration v6), mise à jour par la saisie, souris bloquée
   sur les cotes fixées, libération par le cadenas.
3. **C-c** : indicateur du panneau et couleurs de la vue ; état du Sketcher pour l'esquisse.

Chaque lot : tests unitaires, intégration FreeCAD 26.3, revue complète (testeur ∥ sécurité →
reviewer), CI verte. PR dédiée sur `main` une fois la PR #300 fusionnée.

## 6. Choix de jv (2026-12-18)

1. Maquette **A** (« comme FreeCAD »).
2. « Libre » = posée à la souris, jamais tapée (§ 3.1), présenté avec la maquette.
3. % d'une cote référencée et des points du contour reportés (§ 2.4), présenté avec la maquette.
4. Demande du 2026-12-18 à 20 h 37 : « ajoute un petit cadenas si la cote est fixée, elle est
   également fixée pour les déplacements à la souris ». D'où l'inversion du stockage (liste des
   cotes **fixées**, § 3.3), le cadenas des étiquettes 3D et du panneau, et la souris bloquée sur
   une cote fixée (§ 3.1).
5. Retour de jv après essai (2026-12-18, 21 h) : « les couleurs d'origine » des étiquettes 3D (PR #300 :
   partie colorée à la couleur de l'axe, grise pour une cote calculée ou figée). Le style des cotes
   libres (gris, bord en pointillé, `BadgeState.FREE`) est retiré : une cote libre garde l'étiquette
   d'origine. Restent l'indicateur du panneau, la couleur « entièrement contraint » du Sketcher sur
   la forme, le clignotement (état `HOVER`) et le cadenas des cotes fixées (dessin à venir : jv
   choisit une maquette). Les poignées grisées sont celles des cotes **fixées** (§ 3.1), pas des libres.
6. Retour de jv après essai (2026-12-18, 21 h) : une cote tapée sur un bord garde ce bord (§ 2.5) : le
   bord de l'étiquette devient le point posé, le décalage est la valeur tapée, sans constante.
7. Retour de jv après essai (2026-12-18, 21 h) : une forme tournée garde ses cotes de longueur et de
   largeur (§ 3.4).
8. Choix de jv (2026-12-18, 21 h 10) : **maquette C** du cadenas (`cotes-relatives/maquettes-cadenas/`)
   et règle « jamais surcontraint » (§ 3.1, § 3.5).
9. Retour de jv après essai (2026-12-20, 11 h 36) : « si la cote de positionnement est fixée mais pas la
   taille de la forme, je dois pouvoir modifier la taille de la forme à la souris ou la cote opposée.
   Je dois toujours pouvoir modifier tant qu'au moins deux des dimensions d'un même axe sont
   libres. » D'où la règle « quelle cote absorbe le changement » (§ 3.5) : une poignée de côté
   n'est plus grisée par la seule position ou la seule taille fixée, mais seulement si le geste
   changerait forcément une cote fixée. Remplace le choix du lot « cadenas C » (poignée grisée dès
   que la taille ou la position est fixée).

10. Retour de jv après essai (2026-12-20, 21 h 13) : « il faut que les étiquettes et panneaux soient
    cohérents. » En mode « depuis le bord », l'étiquette mesurait du bord de la pièce au bord de la
    forme alors que le champ montrait le décalage du point posé, et une position tapée dans le
    panneau ne gardait pas le bord. D'où § 3.6 : le champ montre la cote de l'étiquette définie et
    sa saisie est celle de l'étiquette.

11. Demande de jv (2026-12-22) : « Ajoute le cadenas fermé dans les cases grises mais il n'est pas
    désactivable au clic ; il attend qu'une autre valeur soit libérée. Ajoute un overlay
    explicatif. » Overlay retenu provisoirement : maquette A, infobulle native au survol, comme
    FreeCAD (§ 3.2). Remplace « jamais de cadenas » pour la cote calculée.

## 7. Choix du développeur

Lot « cadenas C et jamais surcontraint » : états `BadgeState.FIXED` (cadenas fermé) et `OPEN`
(ouvert, estompé) dessinés par `_lock` de `gui/drag/badges.py` dans la partie colorée ; règle pure
`core/machining/axis_rule.py` appliquée par `ShapeEditor` (`fix_dimension`, `release_dimension`) ;
refus par `MachiningError` (gabarits `COMPUTED_AXIS`, `COMPUTED_POSITION`, traduisibles) ; cadenas du panneau `lock_<propriété>` ouvert ou fermé.

Choix techniques faits à l'implémentation (lots C-a, C-b et C-c), toujours dans l'esprit « reprendre
FreeCAD, développer le moins possible » :

- **Modules publics** `core/machining/relative.py` (lecture, expression, plan des valeurs) et
  `core/machining/constraint.py` (cotes fixées et libres) : la façade `core/machining/__init__.py` est pleine
  (400 lignes) et les modules `_*` restent privés.
- **Expression** posée par `setExpression` dans la transaction existante, avec le `Name` interne de
  la brute ; un nombre en mm retire l'expression (règle d'écriture de `write_values`, y compris
  pour les gestes).
- **Champ du panneau** : filtre d'évènements sur le `QLineEdit` interne du `QuantitySpinBox` (Entrée
  et perte du focus) ; la saisie en mm et l'aperçu en direct ne changent pas.
- **Liste des cotes fixées** portée par le dictionnaire de valeurs du panneau (clé
  `FixedDimensions`) et écrite par `api.set_machining(..., fixed=…)` / `set_contour(..., fixed=…)`,
  dans la même transaction que la forme ; `api.release_machining_dimension` libère une cote.
- **Création** : rien n'est fixé, les valeurs par défaut sont libres et déplaçables à la souris.
- **Cadenas de l'étiquette** : état `BadgeState.FIXED` (cadenas à gauche de la valeur, dessin
  `_lock` de `gui/drag/badges.py` partagé avec les poignées grisées) ; sa zone de clic se mesure
  comme la largeur de l'étiquette (`badge_place.padlock_span_px`). Les étiquettes de cote du point
  actif du contour deviennent des étiquettes de ce type (les longueurs des côtés restent du texte).
- **Poignée de côté** grisée seulement si tirer ce côté changerait forcément une cote fixée
  (§ 3.5, retour du 2026-12-20) ; infobulle au survol (`gui/shape_state.py`).
- **Panneau et étiquettes** (§ 3.6) : `PanelPosition` (`core/machining/panel_position.py`) relie le
  champ de position à `ShapeEditor` ; `PositionBox.source` (le `ShapeTool`) fournit les valeurs
  montrées et reçoit les saisies et les choix de référence ; `ConstraintSupport.show` lit le cadenas
  du champ sur l'étiquette définie.
- **Cadenas du panneau** : `QToolButton` plat nommé `lock_<propriété>` (`lock_UOffset`…),
  à droite du champ, visible seulement pour une cote fixée ; il est réaffiché à chaque recharge du
  formulaire (`show_fixed`).
- **Plusieurs pièces** : le cadenas libère la cote sur chaque usinage du panneau ; une référence
  d'une des pièces refuse l'ensemble du geste pour cette pièce (message de la pièce liée).
- **Diamètre** d'un perçage non compté (le tableau § 3.1 ne compte que la position) ; marges d'une
  série non comptées.
- **Esquisse** : `FullyConstrained` existe sur `SketchObject` (`App::PropertyBool`, mise à jour à
  chaque résolution) ; propriété absente ou usinage sans esquisse : aucune alerte.
- **Indicateur (C-c)** : `gui/task_panels/constraint_line.py`, un `QLabel` en tête du formulaire
  (texte riche, lien `free`). Le clic fait **clignoter** les cotes libres (3 allumages de 250 ms,
  `FaceHandles.flash`, minuterie Qt) : étiquette libre d'origine, orange/halo quand elle est allumée (état `HOVER` existant, rien de nouveau à peindre ;
  l'état `BadgeState.FREE` et le pointillé ont été retirés, § 6, point 5). L'info-bulle
  liste toujours les cotes libres.
- **Couleur du Sketcher** : clé `FullyConstrainedColor` de `User parameter:BaseApp/Preferences/View`
  (`GetUnsigned`, RGBA sur 32 bits, vert 0, 255, 0 par défaut dans `ViewProviderSketch`), lue à
  chaque dessin ; illisible ou hors bornes : vert. Elle colore la boîte de la forme et le tracé du
  contour quand plus rien n'est libre.
- **État lu dans le document** par les poignées (`ShapeEditor.state`, `api.machining_constraint`) :
  une expression ou une référence posée fixe la cote sans attendre un nouveau geste. Plusieurs
  pièces : la ligne additionne leurs cotes libres, la vue montre la forme de la première.
- **Contour** : une coordonnée tapée dans le panneau est fixée ; le point glisse sur l'axe libre
  seulement (deux coordonnées fixées : poignée grise, non tirable) ; un point ajouté ou glissé est
  libre. Un point dont u et v sont fixés a la poignée grise ; ceux qui ont une cote libre
  clignotent en orange.
