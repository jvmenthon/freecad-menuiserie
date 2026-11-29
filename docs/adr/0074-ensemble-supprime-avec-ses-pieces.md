# ADR 0074 — « Supprimer » un ensemble dans le panneau « Structure » : ses pièces partent avec lui

- Statut : **proposé** (demande de jv du 2026-11-29 : « si je sélectionne un ensemble dans le
  panneau Structure, la suppression supprime aussi toutes les pièces qui le composent »)
- Date : 2026-11-29
- Modifie : le point 4 de l'[ADR 0046](0046-arbre-simplifie-mode-simple.md) (« Supprimer » =
  commande `Std_Delete` de FreeCAD) pour les lignes d'ensemble
- ADR liés : [0038 — Ensemble à la souris](0038-ensemble-a-la-souris.md) (Std Part par ensemble),
  [0043](0043-repetition-objet-de-cotes-et-copies-liees.md) et
  [0044](0044-repetition-d-ensembles-et-liaisons-des-copies.md) (répétitions),
  [0061 — Std Part supprimé](0061-ensemble-supprime-avec-son-std-part.md),
  [0065 — Boîtes toujours recalées](0065-boites-toujours-recalees.md)

## Contexte

Jusqu'ici, « Supprimer » (menu ou touche Suppr) sur la ligne d'un ensemble lançait `Std_Delete`
sur l'objet ensemble : l'ensemble disparaissait, ses pièces restaient, déliées. jv veut que
l'ensemble parte avec toutes ses pièces. Passer par le Std Part et la question de FreeCAD
« supprimer aussi le contenu ? » ajouterait une fenêtre (la PR #204 a réduit les fenêtres de
cette suppression) et la boucle de FreeCAD laisse des pointeurs morts si un `onDelete` supprime
d'autres objets (PR #204).

## Décision

1. **Ligne d'ensemble** (menu « Supprimer » ou touche Suppr dans le panneau) : l'ensemble est
   supprimé avec tout son contenu, **sans fenêtre**, dans **une seule transaction** « Supprimer
   l'ensemble » (un seul Ctrl+Z rend tout). La barre d'état le rappelle (« « Bureau » supprimé
   avec ses pièces (Ctrl+Z pour annuler). »). API : `api.delete_furniture(furnitures)`, code dans
   `features/furniture_delete.py`.
2. **Contenu** : pièces et sous-ensembles à tous les niveaux, leurs pièces usinées, profils
   d'arête, assemblages, Distances et Std Parts. L'atelier supprime lui-même chaque objet par
   `removeObject`, ceux qui dépendent des autres d'abord (profils, assemblages, pièces usinées,
   ensembles du plus haut au plus bas, pièces, Std Parts du plus profond au plus haut) ; ni la
   question de FreeCAD ni sa boucle de suppression ne sont utilisées.
3. **Cas limites** :
   - assemblage avec une pièce **hors** de l'ensemble : l'assemblage part, la pièce reste à sa
     place ; sa pièce usinée disparaît si elle n'a plus ni assemblage ni profil ;
   - sous-ensemble supprimé seul : son parent est relié sans lui et sa boîte se recale sur les
     membres restants (ADR 0065) ; un sous-ensemble choisi avec son parent part avec lui ;
   - répétition : une répétition interne à l'ensemble part avec lui ; les copies d'un ensemble
     source supprimé restent, dissociées (ADR 0043), et la répétition sans source est supprimée ;
     une copie d'ensemble supprimée emporte ses copies de membres (la répétition garde son nombre
     de copies : la modifier les recrée, comme après la suppression d'une copie à la main) ; une
     répétition dont une copie n'a pas pu être dissociée (cycle avec une formule) est gardée ;
   - pièce en bois : sa source (esquisse, corps) est gardée et réaffichée ;
   - objet de l'utilisateur rangé dans un Std Part supprimé : il en sort, à la même position
     globale, avec un message dans la vue rapport.
4. **Autres lignes** (pièce, répétition, liste de débit…) : inchangé, `Std_Delete` de FreeCAD
   avec ses fenêtres habituelles (« assemblage lié »). Sélection mêlée : les ensembles d'abord
   (leur transaction), puis les autres lignes hors de ces ensembles (transaction de FreeCAD).
5. **Hors du panneau** (arbre natif, script) : inchangé. Supprimer l'objet ensemble dans l'arbre
   natif garde les pièces ; supprimer son Std Part pose la question de FreeCAD (ADR 0061).

## Conséquences

- Pas de confirmation, choix assumé (réduction des fenêtres, PR #204) : le Ctrl+Z est la
  sécurité, tant que l'historique n'est pas vidé ni le document fermé. Une fenêtre de
  confirmation serait une nouvelle interface (trois maquettes à présenter à jv d'abord).
- La vue rapport cite les copies de répétition conservées (dissociées) et les objets sortis d'un
  Std Part. Un objet d'un autre atelier qui porterait le lien `Furniture` d'un membre n'est
  jamais supprimé : seules les pièces de l'atelier le sont.
- Un objet d'un autre atelier qui citait une pièce supprimée (lien, expression) perd ce lien sans
  avertissement de FreeCAD (sa fenêtre « dépendances » n'est pas ouverte) ; Ctrl+Z le rend.
- Sélection mêlée : deux entrées d'annulation (ensembles, puis autres lignes).
- Touche Suppr refusée (panneau de tâche ouvert, objet d'un autre atelier) : la raison est
  écrite dans la barre d'état et la vue rapport, sans fenêtre.
- Rétablir (Ctrl+Y) une suppression rejoue la transaction : l'observateur des Std Parts
  (ADR 0038, 0061) ne compense plus rien pendant une annulation ou un rétablissement.
- Le comportement diffère entre le panneau et l'arbre natif (point 5), comme voulu : l'arbre
  natif reste celui de FreeCAD (ADR 0007).
