# ADR 0090 — Les usinages recopiés par une répétition sont des objets liés à l'original

- Statut : **proposé** (demande de jv du 2026-12-22 : « lors de la création d'un clone ajoute
  l'option "Recopier les usinages" », « elle est coché par défaut »)
- Date : 2026-12-22
- ADR liés : [0043](0043-repetition-objet-de-cotes-et-copies-liees.md) (copies liées),
  [0045](0045-repetition-en-grille.md) (cellules), [0078](0078-repetition-vide-supprimee.md)
  (suppression reportée), [0081](0081-graphe-d-import-de-features-et-crochets.md) (crochets),
  [0083](0083-usinages-d-une-piece.md) (usinages d'une pièce)

## Contexte

Une copie de répétition est une vraie pièce, liée à sa source par expressions, avec ses assemblages
recréés. Ses perçages et découpes (ADR 0083) ne l'étaient pas. jv avait déjà retenu le principe
d'une option (spécification des découpes, Q4).

## Décision

1. **Un objet par copie et par usinage.** Chaque usinage recopié est un `PartMachining` ordinaire
   de la copie, avec `RepeatMachining` (lien vers l'original, lecture seule). Ses paramètres sont
   des expressions natives vers ceux de l'original, en lecture seule. Plans et liste de débit le
   lisent sans rien savoir des répétitions.
2. **Liens traduits, pas copiés.** Référence de cote ou pièce traversante : la copie de la pièce
   visée dans la même cellule, sinon la pièce visée. Esquisse : celle de l'original, lue dans le
   repère de la pièce d'origine.
3. **Structure écrite hors recalcul**, dans la transaction de l'appelant : à l'édition de la
   répétition et à l'ajout, au réglage ou à la suppression d'un usinage de l'original. Une
   suppression faite par FreeCAD supprime les usinages recopiés après elle (`core/deferred`,
   ADR 0078), dans sa
   propre transaction « Supprimer les usinages recopiés » ; dans un script (`removeObject`, sans
   interface), ils restent, libres : `api.remove_machining` les supprime.
4. **L'original est seul réglable.** L'API refuse de régler un usinage recopié, dont toutes les
   propriétés sont en lecture seule ; le double-clic ouvre le panneau de l'original. Un lien de
   l'original changé dans l'éditeur de propriétés est suivi (crochet `MACHININGS.changed`).
5. **Dissocier** garde les valeurs, rend les paramètres modifiables et recopie l'esquisse.
6. **`CopyMachinings` vaut faux quand la propriété manque** : un ancien document ne change pas en
   s'ouvrant. Une répétition neuve l'écrit vraie, sauf case décochée. Version du modèle inchangée.
7. **1000 usinages recopiés au plus** par répétition, contrôlés avant toute création, à l'édition
   de la répétition comme à l'ajout d'un usinage à l'original : chacun est un objet du
   document. Un seul contour par copie : celui posé à la main sur elle l'emporte.

## Conséquences

- Coût mesuré : 6 perçages sur 30 copies, 4 s à la création (une expression par paramètre), 0,3 s
  à chaque réglage de l'original ensuite.
- Un usinage recopié trop loin d'une pièce non répétée est sans effet : signalé dans le panneau.
- Supprimer l'usinage d'origine depuis l'arbre fait deux entrées d'annulation.

## Rejeté

- **Lire les usinages de la source dans la pièce usinée de la copie** : rien dans l'arbre, et
  références, empreintes et dissociation à traiter à part.
- **Copie sans lien** : contraire au principe des copies liées (ADR 0043).
