# ADR 0088 — Cotes fixées d'un usinage (`FixedDimensions`, version 6)

- Statut : **proposé**
- Date : 2026-12-18
- Spécification : [Cotes relatives et contraintes](../specs/cotes-relatives-et-contraintes.md) § 3
  (issue #317, maquette A choisie par jv, cadenas demandé par jv le 2026-12-18 à 20 h 37)
- ADR liés : [0083 — Usinages d'une pièce](0083-usinages-d-une-piece.md) (complété),
  [0068 — Poignées en étiquettes de cote et poignées grisées](0068-poignees-en-etiquettes-de-cote-et-poignees-grisees.md) (cadenas réutilisé)

## Contexte

jv veut voir d'un coup d'œil si un usinage est « entièrement contraint » comme dans le Sketcher,
et, avec un petit cadenas, qu'une cote fixée l'est **aussi pour la souris** : elle ne bouge plus au
glissement. Un usinage a toujours une valeur pour chaque cote ; ce qui distingue une cote est son
origine : la souris ou une valeur par défaut (la cote est libre), ou une décision (valeur tapée,
expression, référence à une autre pièce, préréglage : la cote est fixée).

Une première version de cet ADR gardait les cotes **libres** (`FreeDimensions`). Elle bloquait les
anciens usinages à la souris (liste vide = tout fixé) : le stockage est donc inversé, avant fusion.

## Décision

1. Une propriété `FixedDimensions` (`App::PropertyStringList`, lecture seule, groupe « Usinage »)
   garde les noms des cotes fixées : `UOffset`, `VOffset`, `ShapeLength`, `ShapeWidth`,
   `ShapeDiameter`, `ShapeRotation`, `ShapePoints[i].u`, `ShapePoints[i].v`.
2. Une saisie (panneau ou étiquette), un préréglage, une expression ou une référence **fixe** la
   cote : elle entre dans la liste (une expression ou une référence compte aussi sans y figurer).
   Un usinage neuf n'a rien de fixé : ses valeurs par défaut sont libres, déplaçables à la souris.
3. **Une cote fixée ne change jamais à la souris** : la forme ne glisse que sur ses axes libres, une
   poignée de taille, de rotation ou de point dont la cote est fixée est grisée (même cadenas et
   même infobulle que les poignées impossibles de l'ADR 0068) et n'est pas saisie.
4. Un clic sur le **cadenas** (étiquette 3D ou panneau) **libère** la cote : elle quitte la liste ;
   l'expression qui la pilote (dont % et fraction) est retirée, la valeur du moment reste. Une
   référence à une autre pièce n'est pas retirée par ce clic (message : détacher la référence). Un
   clic sur la valeur de l'étiquette ouvre toujours la saisie. Tout se fait dans une transaction
   annulable.
5. L'angle 0° jamais tapé ne compte pas (ni libre ni fixé : pas de cadenas, rotation possible) ;
   tourné à la souris il est libre, tapé il est fixé.
6. L'état est **calculé** (jamais stocké) : cotes comptées de la famille, réparties en fixées
   (liste, expression, référence) et libres. Perçage : position ; forme : position, tailles, angle ;
   encoche et rainure : l'axe libre ; contour : u et v de chaque point ; empreinte : toujours
   contrainte ; découpe par esquisse : propriété `FullyConstrained` du Sketcher (absente : aucune
   alerte). « Entièrement contraint » : toutes les cotes comptées sont fixées.
7. `PartMachining.Version` passe à 6 ; la migration de la version 5 crée la liste **vide** : toutes
   les cotes des usinages existants sont libres, ils restent déplaçables à la souris.
8. La logique est pure (`core/machining/constraint.py`) ; le document n'ajoute que les expressions,
   les références, l'esquisse et la libération (`features/part_machining_fixed.py`).
9. Le calcul de la pièce n'en dépend jamais : information seule, jamais une erreur.

## Complément du 2026-12-18 : une cote tapée sur un bord garde ce bord

Aucun changement de stockage (aucune propriété de plus). Retour de jv après essai : une cote de
position tapée sur une étiquette de la vue 3D, en mode « depuis le bord », pose sur l'axe le **bord
de la forme** du côté de l'étiquette (valeurs existantes de `ShapeAnchor` : `u-`, `u+`, `v-`, `v+` ou
coin) et le décalage stocké est la valeur tapée ; en mode « depuis le centre », l'axe repasse au
centre. Un changement de taille garde ainsi le bord défini et l'expression relative n'a plus de
constante (`Part.Length * 1 / 3`). Conséquence pour la décision 3 : une poignée de côté n'est grisée
que si tirer ce côté change forcément une cote fixée (règle par axe, voir « Mise à jour du
2026-12-20 » ci-dessous). Perçage, forme tournée et origine ni au bord ni au milieu de la boîte : pas de nouvel
ancrage (décalage et constante d'avant). Détails : spécification § 2.5.

## Complément du 2026-12-18 (21 h 10) : maquette C et jamais surcontraint

Choix de jv : maquette C et règle « une pièce ne peut pas être trop contrainte ».

1. **Cadenas dans la partie colorée** de l'étiquette (rouge u, vert v ; gris : cote calculée) :
   fermé = fixée, ouvert estompé = libre qu'on peut fixer, fermé sur fond gris et inactif avec une
   infobulle = calculée (demande de jv du 2026-12-22, au lieu d'aucun cadenas). Un clic sur le cadenas
   ouvert fixe la cote à sa valeur actuelle (transaction annulable) ; le panneau a le même bouton.
2. **Trois cotes par axe** (début, fin, taille de la forme). Depuis le bord : au plus deux fixées,
   la troisième est calculée et suit la pièce ; début et fin fixés : la taille est une expression
   native (`<brute>.<Length|Width> - <début> - <fin>`), retirée à la libération ; la fin fixée est
   gardée dans `UOpposite` / `VOpposite` de `FixedDimensions`. Depuis le centre et pour un perçage :
   au plus un de début / fin. Contour et angle hors règle.
3. Fixer une troisième cote est **refusé** (message traduisible, comme une contrainte redondante du
   Sketcher). Règle pure : `core/machining/axis_rule.py`.

## Conséquences

- Une propriété et une version de plus ; aucun changement de calcul ni de forme.
- Un script qui écrit un usinage sans `fixed` laisse la liste telle quelle (libre à la création).
- Une cote tapée puis tirée n'existe plus : la saisie fait foi tant que le cadenas n'est pas ouvert.
- Une poignée de côté est grisée seulement si tirer ce côté changerait une cote fixée : la taille ou
  la cote du côté tiré (voir ci-dessous) ; la saisie reste possible.

## Mise à jour du 2026-12-20 : quelle cote absorbe le changement

Retour de jv après essai (11 h 36) : « si la cote de positionnement est fixée mais pas la taille de la
forme, je dois pouvoir modifier la taille à la souris ou la cote opposée ; toujours pouvoir modifier
tant qu'au moins deux des dimensions d'un même axe sont libres ». La décision 3 est précisée, la
décision de l'ADR (une cote fixée ne change jamais) est conservée :

- Sur chaque axe (début, fin, taille), un geste qui change une cote **libre** est permis tant qu'une
  autre cote libre l'absorbe ; les cotes fixées ne bougent jamais. Tirer un côté change ce côté et
  la taille (la taille absorbe) : permis si les deux sont libres ; glisser la forme change début et
  fin : permis si les deux (ou le centre) sont libres.
- Depuis le centre, un centre fixé garde la forme centrée : la taille change symétriquement autour du
  point posé ; le côté sur lequel le point est posé ne se tire pas.
- Décision pure et testée dans `core/machining/axis_rule.py` (`AxisRule.pull`, `can_slide`), exécution
  dans `_shape_pull.py` ; aucune propriété ni migration de plus. Spécification § 3.5.
