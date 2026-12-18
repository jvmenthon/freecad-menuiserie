# Cotes en pourcentage ou en fraction, et usinage entièrement contraint

- Statut : **validée** : maquette A choisie par jv le 2026-12-18 (questions du § 6 acceptées avec elle)
- Date : 2026-12-18
- Issue : #317 (suite de #292, PR #300)
- ADR : un nouvel ADR (0088) si le choix A ou B est retenu (une propriété ajoutée, § 5)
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
- coté **depuis le bord** de la forme : c'est le bord qui est au tiers ; l'expression ajoute la
  demi-étendue actuelle de la forme en mm (`Part003.Length * 1 / 3 + 80 mm`) : la fraction suit
  la pièce ; si la taille de la forme change ensuite, c'est le centre qui garde sa place.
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

## 3. Usinage entièrement contraint

### 3.1 Ce que veut dire « libre »

Dans le Sketcher, un élément est libre tant qu'aucune contrainte ne fixe sa position : on peut le
tirer à la souris. Ici, toutes les cotes ont toujours une valeur ; l'équivalent est :

- une cote est **fixée** quand elle vient d'une valeur **tapée** (panneau ou étiquette), d'une
  expression (dont % et fraction), d'une référence à une autre pièce ou d'un préréglage choisi
  dans une liste (diamètre de charnière…) ;
- une cote est **libre** quand elle ne vient que de la souris : point cliqué à la création,
  glissement de la forme ou d'une poignée de taille.

L'angle à 0° compte comme fixé (comme une contrainte horizontale du Sketcher) ; tourné à la souris,
il devient libre jusqu'à ce qu'on le tape.

Par famille :

| Famille | Cotes comptées |
|---|---|
| Perçage, série de perçages | position u, v (et pas de la série s'il a été tiré) |
| Formes de la liste | position u, v ; tailles de la forme ; angle |
| Découpe par esquisse | **état du Sketcher lui-même** (propriété `FullyConstrained` de l'esquisse) ; rien à compter |
| Contour (points à la souris) | chaque point : u et v ; libre s'il a été tiré, fixé si sa cote a été tapée |
| Empreinte | toujours contrainte (la forme vient de l'autre pièce) |

### 3.2 Où l'indicateur s'affiche (maquette A recommandée)

- **Panneau** : une ligne en tête, avec les mots du Sketcher : « Entièrement contraint » (vert) ou
  « Sous-contraint : *n* cotes libres » ; clic sur le lien : les cotes libres clignotent dans la
  vue.
- **Vue 3D** : cotes libres en gris pointillé ; la forme prend la **couleur « entièrement
  contraint » du Sketcher** (lue dans les préférences de FreeCAD, vert par défaut) quand tout est
  fixé.
- Rien dans Structure ni dans la liste de débit (à ajouter plus tard si jv le demande).

### 3.3 Stockage

Une propriété de plus sur l'usinage : `FreeDimensions` (`App::PropertyStringList`, lecture seule,
groupe « Usinage ») : noms des cotes libres (`UOffset`, `ShapeWidth`, `ShapePoints[3].u`…).
La souris y ajoute la cote qu'elle change ; une saisie, une expression ou une référence l'en
retire. `PartMachining.Version` passe à 6 ; à la migration la liste est vide (les usinages déjà
faits comptent comme contraints : pas de fausse alerte). D'où un ADR 0088 court.

Le calcul de la pièce n'en dépend pas : c'est une information, jamais une erreur ni un blocage.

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
2. **C-b** : `FreeDimensions` (ADR 0088, migration v6), mise à jour par la souris et la saisie.
3. **C-c** : indicateur du panneau et couleurs de la vue ; état du Sketcher pour l'esquisse.

Chaque lot : tests unitaires, intégration FreeCAD 26.3, revue complète (testeur ∥ sécurité →
reviewer), CI verte. PR dédiée sur `main` une fois la PR #300 fusionnée.

## 6. Choix de jv (2026-12-18)

1. Maquette **A** (« comme FreeCAD »).
2. « Libre » = posée à la souris, jamais tapée (§ 3.1), présenté avec la maquette.
3. % d'une cote référencée et des points du contour reportés (§ 2.4), présenté avec la maquette.

## 7. Choix du développeur

Choix techniques faits à l'implémentation (lots C-a, C-b et C-c), toujours dans l'esprit « reprendre
FreeCAD, développer le moins possible » :

- **Modules publics** `core/machining/relative.py` (lecture, expression, plan des valeurs) et
  `core/machining/constraint.py` (cotes libres) : la façade `core/machining/__init__.py` est pleine
  (400 lignes) et les modules `_*` restent privés.
- **Expression** posée par `setExpression` dans la transaction existante, avec le `Name` interne de
  la brute ; un nombre en mm retire l'expression (règle d'écriture de `write_values`, y compris
  pour les gestes).
- **Champ du panneau** : filtre d'évènements sur le `QLineEdit` interne du `QuantitySpinBox` (Entrée
  et perte du focus) ; la saisie en mm et l'aperçu en direct ne changent pas.
- **Liste des cotes libres** portée par le dictionnaire de valeurs du panneau (clé
  `FreeDimensions`) et écrite par `api.set_machining(..., free=…)` / `set_contour(..., free=…)`,
  dans la même transaction que la forme.
- **Pas de création au point cliqué** : la création actuelle est centrée, donc rien à marquer à ce
  moment ; la première cote libre vient du premier glissement.
- **Diamètre** d'un perçage non compté (le tableau § 3.1 ne compte que la position) ; marges d'une
  série non comptées.
- **Esquisse** : `FullyConstrained` existe sur `SketchObject` (`App::PropertyBool`, mise à jour à
  chaque résolution) ; propriété absente ou usinage sans esquisse : aucune alerte.
- **Indicateur (C-c)** : `gui/task_panels/constraint_line.py`, un `QLabel` en tête du formulaire
  (texte riche, lien `free`). Le clic fait **clignoter** les cotes libres (3 allumages de 250 ms,
  `FaceHandles.flash`, minuterie Qt) : étiquette libre grise en pointillé (état `BadgeState.FREE`),
  orange/halo quand elle est allumée (état `HOVER` existant, rien de nouveau à peindre). L'info-bulle
  liste toujours les cotes libres.
- **Couleur du Sketcher** : clé `FullyConstrainedColor` de `User parameter:BaseApp/Preferences/View`
  (`GetUnsigned`, RGBA sur 32 bits, vert 0, 255, 0 par défaut dans `ViewProviderSketch`), lue à
  chaque dessin ; illisible ou hors bornes : vert. Elle colore la boîte de la forme et le tracé du
  contour quand plus rien n'est libre.
- **État lu dans le document** par les poignées (`ShapeEditor.state`, `api.machining_constraint`) :
  une expression ou une référence posée fixe la cote sans attendre un nouveau geste. Plusieurs
  pièces : la ligne additionne leurs cotes libres, la vue montre la forme de la première.
- **Contour** : seuls les points tirés sont libres ; leurs poignées sont grises, et la cote libre du
  point actif est en gris dans la vue (texte seul : les cotes du contour ne sont pas des
  étiquettes).
