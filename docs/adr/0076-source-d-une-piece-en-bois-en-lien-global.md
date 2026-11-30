# ADR 0076 — Source d'une pièce en bois en lien global

- Statut : **accepté** (jv, 2026-11-30 : « Corrige maintenant », bug signalé dans le fil de
  l'ADR 0074)
- Date : 2026-11-30
- Complète : [ADR 0020](0020-piece-en-bois-enveloppe-d-un-corps.md) (propriété `Source`)
- ADR liés : [0044](0044-repetition-d-ensembles-et-liaisons-des-copies.md),
  [0050](0050-repetition-des-pieces-en-bois.md),
  [0054](0054-assemblage-entre-std-parts-imbriques.md) (même migration pour `HostPart` et
  `GuestPart`)

## Contexte

Répéter un ensemble qui contient une pièce en bois déplaçait l'original et son corps dans le
Std Part de la dernière copie (pièce décalée d'un pas, arbre faux). Une copie de répétition lie la
même `Source` que l'original (ADR 0050). Ce lien était un `App::PropertyLink`, de portée locale :
en rangeant la copie dans le Std Part de son ensemble copie, FreeCAD y range aussi tout ce qu'elle
lie localement, donc la source, puis l'original qui la lie.

## Décision

1. `Source` devient un `App::PropertyLinkGlobal` : une pièce et sa source peuvent être dans deux
   Std Parts différents, FreeCAD ne déplace plus rien en rangeant la pièce.
2. **Migration** : à la réouverture d'un document plus ancien, le lien local est recréé en lien
   global avec la même source (et son expression s'il y en a une), avant le contrôle des types
   (`schema.globalize_links`, partagé avec la migration de l'ADR 0054). `Version` inchangée.
3. **La source suit encore l'original** : ranger une pièce en bois dans un ensemble ou l'en sortir
   (`furniture_entry.relocate`) range aussi sa source (le corps PartDesign si c'est une esquisse
   ou une fonction d'un corps : `shaped_sources.source_holder`), comme FreeCAD le faisait, si elle
   est au même endroit que la pièce et que toutes les pièces en bois rangées là qui en dépendent
   (même corps compris) sont déplacées avec elle : une copie restée là, ou une autre pièce tirée
   du même corps, garde la source où elle est. `own_std_part` reconnaît ce corps comme rangé par
   l'atelier.

## Conséquences

- L'original et sa source restent dans le Std Part de leur ensemble ; chaque copie est dans celui
  de son ensemble copie.
- Un document enregistré avec cette version et rouvert avec une version plus ancienne de l'atelier
  perd le lien `Source` (type inattendu supprimé avec un avertissement), comme pour l'ADR 0054.
- Un document déjà abîmé par le bug (original et source rangés dans le Std Part d'une copie)
  n'est pas réparé à la réouverture : il faut ressortir la pièce de cet ensemble et la ranger dans
  le sien.
