# ADR 0078 — Une répétition sans copie est supprimée, après la suppression de FreeCAD

- Statut : **proposé** (demande de jv du 2026-12-04 : « lorsqu'une répétition arrive à 0, elle
  doit être supprimée »)
- Date : 2026-12-04
- ADR liés : [0043](0043-repetition-objet-de-cotes-et-copies-liees.md) (répétition, copies
  liées), [0061 — Std Part supprimé](0061-ensemble-supprime-avec-son-std-part.md) (premier
  travail reporté après la suppression de FreeCAD), [0067](0067-dissocier-toute-la-repetition.md)
  (« Dissocier » supprime déjà la répétition)

## Contexte

Une répétition (`Repeat`) dont toutes les copies liées ont disparu (supprimées à la main, ou
dissociées parce que leur source ou le Std Part d'un ensemble source est supprimé) restait dans
l'arbre sans rien répéter. jv veut qu'elle disparaisse.

La suppression d'une copie passe par son `unsetupObject`. Mais FreeCAD supprime une sélection
multiple, ou le contenu d'un groupe (« Supprimer le contenu du groupe ? »), sur une **liste
d'objets lue d'avance** : supprimer la répétition pendant cette boucle laisserait un pointeur mort
si elle est dans la liste (« Access violation », PR #204, `gui/view_providers/deletion.py`).

## Décision

1. **Quand** : la dernière copie liée d'une répétition est supprimée à la main, ou ses dernières
   copies sont dissociées par la suppression de leur source (pièce, ensemble, Std Part d'un
   ensemble source). Les copies que la répétition supprime elle-même (nombre réduit, grille
   changée, répétition supprimée) ne comptent jamais (`repeat_empty.dropping`), même si elle est
   vide un instant. Rien pendant une annulation, un rétablissement ou une restauration.
2. **Dans l'interface : après, jamais pendant.** La répétition à vérifier est notée ; un
   ordonnanceur neutre (`core/deferred.py`, sans FreeCAD ni Qt) posé par `init_gui`
   (`QTimer.singleShot(0, …)`, erreur écrite dans la vue rapport) lance la suppression une fois
   la suppression de FreeCAD finie. Elle a sa propre transaction « Supprimer la répétition vide »
   (deux Ctrl+Z rendent copie et répétition) ; si une transaction est encore ouverte (macro), elle
   s'y ajoute. Une répétition déjà supprimée, ou qui a retrouvé une copie, est laissée.
3. **Sans interface (script, `freecadcmd`)** : aucun ordonnanceur, la répétition est supprimée
   tout de suite, dans la transaction en cours (la boucle est celle du script).
4. **Objets qui la citaient** (formule d'un tableur, lien) : jamais modifiés ; un avertissement
   les nomme, comme « Dissocier ».

## Conséquences

- Plus de répétition orpheline dans l'arbre ou le panneau « Structure ».
- Dans l'interface, une entrée d'annulation de plus (accepté : une seule transaction est
  impossible, celle de FreeCAD est déjà validée quand la boucle se termine).
- L'état du report est global au module (`repeat_empty`, `core/deferred`) : regroupé dans un seul
  objet réinitialisable, FreeCAD exécutant ce code dans un seul fil.
- Limite (script seulement) : `removeObject` direct d'une copie d'ensemble, sans libérer ses
  membres comme le fait l'interface, laisse les membres copiés, qui gardent la répétition.

## Rejeté

- **Supprimer dans `unsetupObject`, toujours** : pointeurs morts dans la boucle de FreeCAD.
- **Supprimer dans le `onDelete` des ViewProviders** : même boucle, et pas appelé par un script.
- **Garder la répétition vide** : contraire à la demande de jv.
