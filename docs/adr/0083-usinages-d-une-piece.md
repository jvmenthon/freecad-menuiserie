# ADR 0083 — Usinages d'une pièce : un objet par usinage, soustrait dans la pièce usinée

- Statut : **proposé**
- Date : 2026-12-04
- Spécification : [docs/specs/decoupes-et-percages.md](../specs/decoupes-et-percages.md), § 5 à 6
- ADR liés : [0003](0003-modele-de-la-piece-de-bois.md),
  [0006 — Pièce brute et pièce usinée](0006-piece-brute-et-piece-usinee.md) (complété),
  [0007 — Compatibilité](0007-compatibilite-avec-les-autres-ateliers.md),
  [0020 — La pièce en bois](0020-piece-en-bois-enveloppe-d-un-corps.md),
  [0029 — Profils d'arête](0029-profils-d-arete-par-balayage.md),
  [0040 — Modules de calcul en paquets](0040-modules-de-calcul-en-paquets.md),
  [0056 — Nommage topologique](0056-nommage-topologique-freecad-1-1.md),
  [0063 — Profils sur arêtes natives](0063-profils-sur-aretes-natives.md)

## Contexte

jv veut percer et découper une pièce seule (trous, lumières, encoches, formes triangle, rond,
arc…), « comme PartDesign mais plus facile », en se référant à d'autres pièces. Aujourd'hui seuls
les assemblages (deux pièces) et les profils d'arête (une arête) enlèvent de la matière.

Contraintes : `WoodPart` est un contrat figé (ADR 0003) ; graphe sans cycle brute → usinages →
pièce usinée (ADR 0006) ; `execute()` ne reconstruit que `obj.Shape` ; logique en Python pur
dans `core/`, réutilisable hors de l'atelier (jv, 2026-11-25) ; formes `Part` ordinaires
(ADR 0007) ; aucun numéro de face ou d'arête instable (ADR 0056).

## Options

1. **Propriétés de `WoodPart`** (liste de perçages dans la brute) : change un contrat figé,
   migration de tous les documents, mélange cotes et usinage. Rejetée (même raison qu'ADR 0029).
2. **Convertir la pièce en corps PartDesign** (`Hole`, `Pocket` sur esquisse) : l'utilisateur
   retombe sur les esquisses et contraintes que jv veut éviter ; une `WoodPart` cesse d'être une
   `WoodPart` ; une référence à une autre pièce passe par `ShapeBinder`, que PartDesign réserve
   aux objets hors du corps et qui suit mal les placements ; ensembles et répétitions cassés.
   Rejetée comme mécanisme ; reste possible pour l'utilisateur avancé via la pièce en bois
   (ADR 0020).
3. **Un `Part::Cut` par usinage** : change l'objet affiché, brise les assemblages qui lisent la
   pièce usinée, multiplie les objets. Rejetée (ADR 0029, option 4).
4. **Assemblage à une seule pièce** (`GuestPart` vide) : réutilise le pipeline des assemblages,
   mais brouille les rôles hôte / invitée, le nommage « {type} : {hôte} {invitée} », le
   résolveur de l'ADR 0074 et le panneau Structure. Rejetée ; les solides du plan d'usinage et
   la répartition sont partagés.
5. **Un objet `PartMachining` par usinage, listé par la pièce usinée.** Retenue.

## Décision

1. **Objet** `PartMachining` (`Part::FeaturePython`, type `Menuiserie::PartMachining`,
   « Usinage ») : un usinage d'une famille (trou, trou lamé, trou fraisé, lumière, encoche,
   découpe de bord, rainure arrêtée, coin, empreinte, découpe libre, **contour**), série comprise, lié à une
   pièce **brute** (`Part`). Forme vide ; `execute()` ne vérifie que ses bornes.
   **Exception à la règle FreeCAD n° 2** (dans l'esprit des ADR 0020, 0074 et 0077) : `execute()`
   écrit `ReferenceCache`, la dernière valeur lue de chaque référence à une autre pièce, **de son
   propre objet** seulement et **seulement si le texte change** (`remember_references`). Cette
   valeur de sortie est ce qui permet de garder la dernière valeur d'une référence perdue
   (décision 4) ; elle ne se déduit d'aucune autre propriété une fois la pièce référencée
   supprimée. Aucun autre objet n'est écrit pendant le recalcul.
2. **Pièce usinée** : nouvelle liste `Machinings` (lecture seule), `MachinedPart` en `Version` 3,
   liste vide à la migration. Ordre : `brute − bande − profils − trims, + ajouts − enlèvements
   des assemblages − usinages`. Les usinages de contour (Contour, Coin, Découpe de bord,
   Encoche) sont bornés à la boîte de la brute : ils ne retirent jamais un ajout d'assemblage.
3. **Désignation sans numéro** : face usinée par code du repère local (`"Z+"`…) ; cotes ancrées
   (début, centre, fin + décalage) ; références à d'autres pièces par `App::PropertyLinkSub`
   vers leur **brute** avec un code de face local, ou une face native avec carte d'éléments
   obligatoire (règle de l'ADR 0063) pour une pièce en bois de forme libre.
4. **Graphe** : brute, brutes et ensembles référencés, esquisse éventuelle → usinage → pièce
   usinée. Un usinage ne lit jamais une pièce usinée ; un ensemble n'est lu que par ses cotes et
   son `Placement`, jamais par la forme de ses membres. Référence perdue : dernière valeur gardée et
   avertissement, recalcul non bloqué.
5. **Calcul** dans un paquet `core/machining/` (ADR 0040) sans FreeCAD : registre de familles et
   registre de formes (contours plans exacts, segments et arcs), ancrage, séries, empreinte
   (section d'un solide de référence projetée sur la face). Sortie : `PlanSolid` dans le repère
   local. Entrée : cotes de la pièce et description de l'usinage, sans dépendance à `WoodPart`,
   pour être réutilisable dans un autre atelier.
6. **Persistance** (règles de l'ADR 0003) : chemin figé
   `freecad.menuiserie.features.part_machining.PartMachining`, proxy sans état, `Version` = 5
   (1 : sans références ; 2 : `PositionLinkU`, `PositionLinkV`, `LengthLink`, `WidthLink`
   en `App::PropertyLinkSubGlobal`, `LengthGap`, `WidthGap`, `ReferenceCache`, lot U-b2 ; 3 :
   `ThroughParts` en `App::PropertyLinkListGlobal`, `FootprintGap`, `ThroughCount` et la famille
   `footprint`, lot U-i ; chaque version ajoute ses propriétés vides à la migration),
   noms de propriétés et valeurs d'énumération jamais renommés. **`Version` 4** (lot U-f) : `Sketch`
   (`App::PropertyLinkGlobal` vers une esquisse) et la famille `sketch`, propriété vide à la migration ; **`Version` 5** (lot U-g) : `ContourAnchors` (`App::PropertyStringList`) et la famille `contour`. Convention figée : « 0 = valeur par
   défaut ou débouchant » pour `depth`, les diamètres de lamage et de fraisure et `step` (contrat
   de persistance, jamais changé).
   **Empreinte** (lot U-i, révisée le 2026-12-09) : la famille `footprint` est un usinage comme un
   autre. Elle retire la **forme réelle** de la brute traversante (jamais de sa pièce usinée :
   aucune boucle), posée dans le repère de la pièce par les `Placement` globaux, agrandie du jeu
   par `makeOffsetShape` (jonction « intersection » à angles vifs, repli jonction « arc »), limitée
   à la couche de profondeur ; une pièce en biais, tournée, ronde ou profilée laisse son empreinte
   exacte, jamais sa boîte englobante (même grief que la feuillure de l'ADR 0077). « Se touchent
   encore » se juge par `common` sur la forme. La chaîne des outils accepte pour cela, en plus
   des `PlanSolid`, un **solide FreeCAD déjà calculé** (`NativeSolid`, `features/solids.py`,
   étiqueté comme les autres, ADR 0056) ; il n'est pas hachable, donc la forme usinée n'est pas
   mise en cache. Repli : sans forme lisible, la boîte grossie (polyèdre pur) ; si l'offset ou une
   booléenne échoue, la boîte et un avertissement. Le même chemin servira la découpe par esquisse
   (lot U-f).

   **Découpe par esquisse** (lot U-f) : la famille `sketch` extrude le contour fermé d'une esquisse
   Sketcher posée par l'utilisateur (fils intérieurs : îlots, `FaceMakerBullseye`) dans le repère
   de la face que son plan désigne (parallèle à 1° près, du côté où elle se trouve), sur la
   profondeur ou de part en part. Même chemin « solide FreeCAD déjà calculé » (`NativeSolid`) que
   l'empreinte. L'esquisse est seulement lue ; elle ne dépend jamais de la pièce usinée (une
   esquisse neuve se rattache à la **brute**, refus si elle dépend de la pièce usinée) ; perdue,
   vide, ouverte ou qui a tourné, elle est avertie et l'usinage est ignoré. Les cotes nommées
   de l'esquisse se règlent par `setDatum`. Faces natives des pièces dessinées : seule l'esquisse
   sur une face plane parallèle à l'enveloppe est prise en charge, le reste est dans la
   spécification § 4.5.

7. **Contour** (jv, « modifier une pièce dans la vue 3D en déplaçant des points ou des arêtes ») :
   la pièce reste une brute en boîte ; son contour plan est un usinage dont les points sont des
   cotes ancrées. Les poignées de la vue 3D n'écrivent que ces propriétés, dans une transaction
   (annulable), jamais la forme. Aucune nouvelle sorte de pièce.

   **Réalisation** (lot U-g) : famille `contour` de l'objet Usinage, `Version` 5 (`ContourAnchors`,
   un `u:v` de références par point ; décalages et rayons dans `ShapePoints`). La matière enlevée est
   la **boîte de la brute moins le prisme du contour** (`NativeSolid`), jamais hors de la boîte : un
   tenon rapporté n'est pas touché. Contrôle (face Z±, 3 à 64 points, points dans la brute, contour
   simple) et gestes (projection sur le plan de la face, aimantation, insertion, suppression) en
   `core/machining` pur ; Coin3D et Qt seulement dans `gui/contour_handles.py`.

8. **Révision du 2026-12-10** (retours de jv) :
   - **Empreinte et tenon** : jv a choisi « le tenon passe avant l'empreinte ». Les empreintes
     sont retirées avec les parties retirées des assemblages (ADR 0016), **avant** les ajouts
     (`ExtraTools.footprints` dans `features/solids.py`) : le tenon qui entre dans l'empreinte
     reste entier.
   - **Forme modifiée dans la vue 3D** (maquette D) : poignée du centre aimantée au millimètre,
     aux bords et au milieu de la pièce (portée bornée au dixième de la face, un chant reste
     libre) ; poignées des côtés ; cotes de position et de taille en étiquettes (ADR 0068), une
     seule cote Ø pour un rond ou un trou ; une cote cliquée se tape dans la vue.
   - **Série répartie** entre deux marges : dans la vue, sa boîte couvre toute la série et se
     place par ses **marges** (la cote ancrée ne sert pas sur cet axe) ; glisser écrit les deux
     marges et garde l'écart entre le premier et le dernier élément.
   - **Rotation à la souris** (maquette E) : poignée ronde au bout d'une tige au-dessus de la
     forme, tirée autour du point de pose, aimantée tous les 15° (Maj : au degré), cote d'angle
     tapée dans les bornes du champ Rotation ; ni perçage ni rond. Contrôleur pur en
     `core/machining` (`_shape_box`, `_shape_editor`, `_shape_rotation`), dessin et évènements
     dans `gui/shape_handles.py`.
   - **Formes proposées** : rectangle, rond, oblong et triangle ; polygone, arc, secteur et
     polygone par points ne sont plus proposés mais restent lus dans les documents existants.

## Conséquences

- Les documents existants s'ouvrent sans changement ; une version plus ancienne de l'atelier
  refuse une pièce usinée enregistrée en version 3.
- Une pièce percée compte un objet de plus par usinage (une série = un objet).
- Le débit ne change pas ; le plan de pièce et, si jv le veut, la liste de débit lisent les
  usinages.
- Les arêtes créées par une découpe ne sont pas profilables dans ce jalon (les profils lisent la
  brute), mais devront l'être plus tard avec les commandes existantes (jv, 2026-12-09) : les
  solides d'usinage reçoivent des étiquettes stables dans la carte d'éléments de la pièce usinée
  (ADR 0056), et un ADR ultérieur dira comment un profil désigne une arête de la pièce usinée.
- Revenir sur cette décision demanderait une migration de tous les documents percés : d'où cet
  ADR.
