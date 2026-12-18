# ADR 0088 — Cotes libres d'un usinage (`FreeDimensions`, version 6)

- Statut : **proposé**
- Date : 2026-12-18
- Spécification : [Cotes relatives et contraintes](../specs/cotes-relatives-et-contraintes.md) § 3
  (issue #317, maquette A choisie par jv)
- ADR liés : [0083 — Usinages d'une pièce](0083-usinages-d-une-piece.md) (complété)

## Contexte

jv veut voir d'un coup d'œil si un usinage est « entièrement contraint » comme dans le Sketcher.
Un usinage a toujours une valeur pour chaque cote ; ce qui distingue une cote est son origine : la
souris (glissement de la forme, poignée de taille, rotation, point du contour tiré) ou une
décision (valeur tapée, expression, référence à une autre pièce, préréglage).

## Décision

1. Une propriété `FreeDimensions` (`App::PropertyStringList`, lecture seule, groupe « Usinage »)
   garde les noms des cotes posées à la souris : `UOffset`, `VOffset`, `ShapeLength`,
   `ShapeWidth`, `ShapeRotation`, `ShapePoints[i].u`, `ShapePoints[i].v`.
2. La souris ajoute la cote qu'elle change ; une saisie (panneau ou étiquette), un préréglage, une
   expression ou une référence la retire. L'angle 0° par défaut compte comme fixé.
3. L'état est **calculé** (jamais stocké) : cotes de la liste, parmi celles qui comptent pour la
   famille, moins celles que pilote une expression ou une référence. Perçage : position ; forme :
   position, tailles, angle ; encoche et rainure : l'axe libre ; contour : u et v de chaque point ;
   empreinte : toujours contrainte ; découpe par esquisse : propriété `FullyConstrained` du
   Sketcher (absente : aucune alerte).
4. `PartMachining.Version` passe à 6 ; la migration de la version 5 crée la liste vide : les
   usinages existants comptent comme contraints, sans fausse alerte.
5. La logique est pure (`core/machining/constraint.py`) ; le document n'ajoute que les
   expressions, les références et l'esquisse (`features/part_machining_free.py`).
6. Le calcul de la pièce n'en dépend jamais : information seule, jamais une erreur.

## Conséquences

- Une propriété et une version de plus ; aucun changement de calcul ni de forme.
- Un script qui écrit un usinage sans `free` laisse la liste telle quelle (contraint à la
  création).
- Une cote tirée puis tapée à la même valeur reste fixée : la saisie fait foi.
