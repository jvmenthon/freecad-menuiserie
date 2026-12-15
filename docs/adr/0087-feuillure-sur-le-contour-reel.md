# ADR 0087 — Feuillure d'une pièce logée non rectangulaire : contour réel, pas l'encombrement

- Statut : **proposé** (bug signalé par jv le 2026-12-02 : « la feuillure est calculée sur une
  boîte englobante, pas sur l'arête »)
- Date : 2026-12-02
- Modifie : le point 7 de l'[ADR 0020](0020-piece-en-bois-enveloppe-d-un-corps.md) (assemblages
  calculés sur la boîte d'encombrement) pour la feuillure
- ADR liés : [0014 — pièces au contact](0014-assemblages-par-superposition-au-contact.md),
  [0027 — feuillure filante](0027-sens-de-la-feuillure-filante.md),
  [0034 — assemblages en biais](0034-assemblages-en-biais-suite.md)

## Contexte

Une pièce en bois (pièce convertie depuis un corps) est vue par les assemblages comme sa boîte
d'encombrement (ADR 0020 § 7). Pour une écharpe en diagonale dans une joue, la feuillure
enlevait la boîte englobante de l'écharpe au lieu de sa seule trace : repère calé sur la
diagonale, la boîte est plus large que l'écharpe (bouts coupés d'équerre aux traverses) et une
bande de joue de trop part le long de l'écharpe ; repère d'équerre, c'est tout le rectangle.

## Décision

1. **Contour réel** : quand la pièce logée d'une feuillure a un contour non rectangulaire (même
   contour que les pieds, `footprint_of` : coupe à mi-épaisseur dans son plan XY), l'enlèvement
   dans l'hôte et le prolongement de la pièce logée au contact sont la boîte habituelle limitée
   à ce contour, épaisseur comprise.
2. **Cas couverts** : pièces d'équerre qui se chevauchent, pièce logée posée **à plat** contre
   l'hôte (prolongée selon son épaisseur), et pièces en biais qui se chevauchent (ADR 0034 : les
   sommets du contour posés sur les bouts de la boîte sont repoussés de `CUT_OVERRUN_MM`, comme
   la boîte prolongée). Posée par un chant, la pièce reste vue comme son encombrement.
3. **Jamais filante** : sur une pièce non rectangulaire, l'option « Feuillure filante » est sans
   effet (comme en biais) : filer la trace d'une diagonale enlèverait à nouveau toute la bande.
4. **Calcul** (`core/joints/_outline.py`, Python pur) : boucle extérieure triangulée par oreilles,
   triangles voisins réunis en morceaux convexes d'au plus 6 côtés ; chaque morceau coupe la
   boîte par les plans de ses côtés (`Polyhedron`). Les trous du contour ne sont pas suivis ;
   contour dégénéré, croisé, à coordonnées non finies, de plus de 100 points
   (`MAX_OUTLINE_POINTS`) ou donnant plus de 32 morceaux (`MAX_OUTLINE_PIECES`) :
   encombrement, comme avant.
5. **Cache** : la clé du cache des plans comprend le contour de la pièce logée ; le découpage
   d'un contour est mémorisé dans un `lru_cache` borné à 64 contours, vidé par
   `reset_plan_cache` (via `reset_outline_cache`). C'est une exception, bornée et vidée
   explicitement, à la règle « pas d'état global » de `CONTRIBUTING.md`.
6. **Valeurs affichées** : `resolve` dérive du même calcul que `plan` ; le panneau montre
   l'encombrement de la feuillure réellement taillée, et refuse les mêmes cas.

## Conséquences

- Les pièces rectangulaires et les documents existants sans pièce convertie ne changent pas.
- Un document existant avec une feuillure sur une pièce convertie non rectangulaire est
  recalculé avec la trace réelle (correction voulue).
- D'équerre, la boîte de la pièce logée peut toucher l'hôte sans que sa trace le touche : refus
  « Les pièces ne se touchent pas. ». En biais, ce cas n'est pas détecté (rien n'est enlevé).
- En biais, les refus « couperait en deux » portent sur la boîte de la pièce logée (refus
  prudent, inchangé) : une boîte qui couvre tout l'hôte est refusée même si sa trace laisserait
  de la matière. À l'inverse, une trace en biais qui traverse un coin de l'hôte sur toute son
  épaisseur le sépare en deux : la pièce usinée est alors refusée (« forme invalide »).
- Un morceau de contour plus mince que `CONTACT_TOLERANCE_MM` (pointe très effilée) n'est pas
  enlevé.
- Les autres assemblages gardent l'encombrement (ADR 0020 § 7) ; les étendre se fera au cas
  par cas.
