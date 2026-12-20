# Réparer les assemblages après la modification d'une pièce en bois

- Statut : **validée** par jv le 2026-11-29 (toutes les questions tranchées, § 12) ; révision 2
  après revue (4 bloquants, 8 majeurs corrigés)
- Date : 2026-11-29
- Issue : #283
- ADR : [0074 — Réparer les assemblages défaits par la modification d'une pièce en bois](../adr/0074-reparer-les-assemblages.md)
- ADR liés : [0006](../adr/0006-piece-brute-et-piece-usinee.md),
  [0007](../adr/0007-compatibilite-avec-les-autres-ateliers.md),
  [0009](../adr/0009-suivi-par-expressions-natives.md),
  [0014](../adr/0014-assemblages-par-superposition-au-contact.md),
  [0016](../adr/0016-assemblages-au-contact-entre-pieces-qui-se-chevauchent.md),
  [0019](../adr/0019-rangees-epaisseurs-fixes-et-partage-au-prorata.md),
  [0020](../adr/0020-piece-en-bois-enveloppe-d-un-corps.md),
  [0022](../adr/0022-distance-entre-deux-pieces.md),
  [0024](../adr/0024-assemblages-entre-pieces-en-biais.md),
  [0026](../adr/0026-assemblage-defait-par-un-deplacement.md),
  [0029](../adr/0029-profils-d-arete-par-balayage.md),
  [0043](../adr/0043-repetition-objet-de-cotes-et-copies-liees.md),
  [0044](../adr/0044-repetition-d-ensembles-et-liaisons-des-copies.md),
  [0045](../adr/0045-repetition-en-grille.md),
  [0047](../adr/0047-repetition-jusqu-a-une-butee.md),
  [0050](../adr/0050-repetition-des-pieces-en-bois.md),
  [0052](../adr/0052-prerequis-dans-l-infobulle.md),
  [0054 (Std Parts imbriqués)](../adr/0054-assemblage-entre-std-parts-imbriques.md),
  [0056](../adr/0056-nommage-topologique-freecad-1-1.md),
  [0058](../adr/0058-coplanarite-pendant-les-deplacements.md),
  [0059](../adr/0059-scenarios-qtest-dans-freecad.md),
  [0060](../adr/0060-epaisseur-qui-defait-un-assemblage.md),
  [0065](../adr/0065-boites-toujours-recalees.md),
  [0067](../adr/0067-dissocier-toute-la-repetition.md),
  [0069](../adr/0069-configuration-de-l-atelier-modules-et-dossier.md)

## 1. Demande

jv, 2026-11-29 : « En cas de modification d'une pièce convertie, il est possible que certains
assemblages soient cassés. Je veux un résolveur qui va permettre de déplacer les autres pièces liées
à l'assemblage. Les pièces répétées doivent aussi se mettre à jour. Cette fonctionnalité est
complexe : fais une étude approfondie avant de te lancer. »

Une **pièce convertie** est une pièce en bois (`ShapedPart`, ADR 0020) : l'enveloppe d'un corps
PartDesign, d'une esquisse ou d'une forme importée. On la modifie en éditant son dessin (Sketcher,
PartDesign, tableur qui le pilote) ; l'atelier ne voit le changement qu'au recalcul.

## 2. Ce qui se passe aujourd'hui

Vérifié dans le code de `main` (4af5f60).

1. **La pièce grandit toujours du côté haut de ses axes.** `ShapedPart.execute` relit la source et
   `shaped_frame.local_form` place le **coin minimal** de l'encombrement à l'origine du repère de
   la pièce. Si le dessin grandit vers le bas d'un axe (esquisse allongée vers la gauche), la pièce
   grandit à l'écran vers le **haut** de l'axe : des faces que l'utilisateur n'a pas touchées dans
   son dessin bougent dans le meuble. Seule la position du coin minimal n'est mémorisée nulle
   part ; les cotes d'avant (`Length`, `Width`, `Thickness`) sont écrasées par `execute()`.
2. **Les assemblages ne sont pas réparés.** Ils se calculent sur la boîte d'encombrement (ADR 0020,
   point 7). Selon l'écart :
   - le contact est perdu ou la superposition devient impossible : `plan_for` lève `ValueError`,
     l'assemblage passe en erreur, la pièce usinée garde sa forme d'avant (ADR 0026, point 7) ;
   - l'assemblage reste faisable mais change de sens sans le dire : tenon plus long ou plus court,
     superposition plus profonde (ADR 0016), onglet qui n'est plus à fleur.
3. **Les copies changent toutes.** Une copie de répétition d'une pièce en bois lie le même `Source`
   et ses `SourceAxes` par expression (ADR 0050, point 3) : elles changent avec l'original.
4. **Membre d'un ensemble** : `execute` avertit seulement (`_DRAWN_SIZE_CHANGED`) ; les voisines
   gardent leurs constantes figées (ADR 0019).
5. **Mécanismes existants à réutiliser** :

   | Besoin | Existant |
   | --- | --- |
   | Pièces qui suivent une face, de proche en proche, avec les raisons de blocage | #133 : `features/thickness_follow.py` (`follow_plan`, `FollowPlan`), `thickness_common.blocker`, `attached`, `core/thickness_follow.touches_raised_face` |
   | Allonger une voisine, bout de début compris | ADR 0060 : `thickness_common.extend_part`, `core/thickness_side.flush_extension`, `Extension.origin_shift` |
   | Contact et face d'entrée d'un assemblage | ADR 0014, 0016 : `core/joints/_bridge` (`contact_frame`, `trimmed`, `_entry_faces`) |
   | Faisabilité d'un assemblage sans trace | ADR 0026 : `drag_joints.broken_joints`, `joints/feasible.plan_error` |
   | Membres d'un ensemble libérés puis reliés, boîtes recalées | ADR 0060 pt 5, ADR 0065 : `thickness_member.MemberFreedom`, `furniture_reframe.reframe_all` |
   | Pièces de Std Part différents | ADR 0054 : `joints/frames.direction_in_frame_of`, `touch_framed_joints` |
   | Assemblages des copies remis à jour | ADR 0043 : `repeat_joints.update_joints` |
   | Distances gardées | ADR 0022 : module `features/distance_keep.py` |

   Ces mécanismes traitent **une** face qui bouge, sur une pièce de bois dont l'atelier écrit
   lui-même l'épaisseur. Le résolveur les généralise : plusieurs faces, plusieurs pièces modifiées
   à la fois (l'original et ses copies), changement venu du dessin.

## 3. Cas d'usage

Notation : pièce **modifiée** = pièce en bois dont le dessin a changé ; **partenaire** = pièce
assemblée à elle ; Δ = déplacement d'une face le long de sa normale.

| # | Situation | Résultat attendu |
| --- | --- | --- |
| U1 | Tablette convertie, dans les rainures de deux joues, allongée de 10 mm à droite dans son esquisse | La joue droite s'écarte de 10 mm ; le dessus et le fond, assemblés aux deux joues, s'allongent de 10 mm ; la joue gauche ne bouge pas |
| U2 | Joue convertie épaissie de 8 mm vers l'intérieur | Règle « garder les cotes extérieures » : tablettes, dessus et fond raccourcis de 8 mm. Règle « garder l'intérieur » : le reste du caisson poussé de 8 mm |
| U3 | Pied tourné (forme libre) raccourci de 20 mm par le haut | Le plateau posé dessus descend de 20 mm, et les traverses qui lui sont assemblées **descendent** aussi (elles ne se raccourcissent pas) ; leurs tenons glissent dans les mortaises des pieds, contrôlées ensuite |
| U4 | Le dessin grandit vers le bas d'un axe (vers la gauche) | La face droite de la pièce reste où elle était ; la pièce grandit vers la gauche, comme dans son dessin ; les partenaires de la face gauche suivent |
| U5 | Barreau converti répété 6 fois (pas fixe), son corps est raccourci | Les 6 barreaux changent (même corps) ; la traverse commune suit une fois ; les assemblages recopiés sont remis à jour |
| U6 | Tablette ordinaire répétée, assemblée à une joue convertie qui s'épaissit | La tablette source est raccourcie ; ses copies suivent par leurs expressions (jamais écrites) |
| U7 | Membre converti d'un ensemble (caisson du bureau) ; le plateau, membre du parent, est posé dessus | Liaisons des ensembles concernés mises de côté (caisson et bureau), pièces déplacées ou allongées, boîtes recalées (ADR 0065), membres reliés |
| U8 | Tiroir (Std Part) dont la façade convertie change, assemblée à un côté du caisson (autre Std Part) | Mêmes écarts, exprimés dans le repère du conteneur de chaque pièce (ADR 0054) |
| U9 | Une pièce devrait bouger mais ne le peut pas (position par expression, copie sous « Suivre le redimensionnement », autre pièce en bois à allonger, cote hors bornes) | Le conflit est listé avec sa raison et une solution proposée ; le reste est appliqué ; « Laisser en l'état » accepte le dessin |
| U10 | Le dessin change sans changer l'encombrement (perçage, chanfrein, congé) | Rien à réparer, aucune proposition |
| U11 | Le dessin est modifié dans un autre atelier (Sketcher, PartDesign), ou le document est rouvert plus tard | La proposition vient au retour dans l'atelier Menuiserie |
| U12 | Le repère de la pièce est tourné d'un quart de tour (`SourceAxes`), copies comprises | La référence est tournée avec lui ; aucune proposition |
| U13 | Le dessin est seulement **déplacé** dans son corps (esquisse déplacée, protrusion inversée) : mêmes cotes | La pièce **suit** son dessin (même écart sur ses deux faces) et ses partenaires la suivent (jv, Q3 bis) |
| U14 | Le dessin suit une expression de l'utilisateur (tableur, cote d'un ensemble) ; un seul tableur change plusieurs corps | Une seule proposition pour toutes les pièces modifiées ; le résolveur ne se déclenche pas pendant un redimensionnement d'ensemble fait par l'atelier (ADR 0019) |
| U15 | `ProfileThickness` d'une pièce en bois tirée d'une esquisse, changée dans le panneau de l'atelier | Le panneau garde la main (transaction ouverte) : la proposition vient à sa fermeture, seulement s'il y a quelque chose à corriger (jv, Q9) |
| U16 | Pièce assemblée dont seul un bout libre change (aucun partenaire sur la face qui bouge) | Rien à demander : compensation et référence recalée sans panneau, une entrée d'annulation. Si le contrôle trouve alors un assemblage impossible (bout raccourci sous les tourillons), rien n'est écrit et le panneau s'ouvre sur le conflit (ADR 0074, amendement du 2026-12-20) |

## 4. Principe

Le résolveur ne cherche pas à « rendre faisable » un assemblage : il **rend la relation qu'avaient
les pièces** avant la modification. Pour chaque lien de la pièce modifiée, il sait quelle face de
son ancienne boîte le partenaire touchait ou prolongeait ; si cette face a bougé de Δ, le
partenaire suit de Δ, ou s'allonge de Δ s'il est retenu ailleurs. Les écarts d'origine (contact,
superposition, profondeur du tenon, jeu d'une coulisse) sont gardés.

### 4.1 État de référence et détection

- **`DrawnBounds`** (`App::PropertyVectorList`, masquée, statut `Output`, lecture seule) : coins
  minimal et maximal de l'encombrement du dessin dans le repère de `SourceAxes`, **écrite par
  `execute()`** sur son propre objet, seulement si elle change (même exception que les cotes de
  sortie, ADR 0020 point 5, à étendre dans CONTRIBUTING). La détection compare deux propriétés,
  sans relire la source ; elle marche aussi dans `freecadcmd` et pour l'API.
- **`SourceBounds`** (même type, masquée, statut `Output`) : la **référence**, écrite seulement à
  la conversion, par une réparation et par « Laisser en l'état ». Elle survit à plusieurs
  recalculs, à l'enregistrement et à la réouverture.
- **`SourceBoundsAxes`** (`App::PropertyPlacement`, masquée, `Output`) : les axes avec lesquels la
  référence a été mesurée. Si `SourceAxes` diffère (quart de tour, U12, y compris par l'éditeur de
  propriétés ou par l'expression d'une copie), la référence est tournée de la rotation exacte entre
  les deux ; si la rotation n'est pas un quart de tour exact, la référence est réinitialisée, sans
  proposition. Aucune écriture pendant le recalcul : ce recalage est fait au contrôle.
- **Validation à la lecture** : exactement deux points finis, minimal ≤ maximal ; sinon la
  référence est vue comme absente.
- **Absente** (document ancien, référence invalide) : initialisée à l'ouverture du document au
  dessin enregistré, lu dans la source (`shaped_hooks.initialize_reference`, crochet `SHAPED_PARTS.restored` appelé par `onDocumentRestored`, ADR 0081) ; si
  la source est illisible, à l'état courant au premier contrôle, sans proposition. `Version` n'est pas augmentée : une propriété absente suffit, et un
  passage à 2 mettrait le matériau en lecture seule dans les versions antérieures de l'atelier
  (`is_from_newer_version`). Rien n'est lu dans `onDocumentRestored` (la source n'y est pas
  forcément restaurée).
- **Copies** : une copie liée n'a pas de référence propre ; elle est modifiée quand sa source
  l'est. `new_shaped_copy` et la dissociation (ADR 0067) initialisent sa référence à l'état
  courant.
- **Écarts** : face basse `Δ⁻ = min(DrawnBounds) − min(SourceBounds)`, face haute
  `Δ⁺ = max(DrawnBounds) − max(SourceBounds)`, sur chaque axe de la pièce ; pièce modifiée si un
  écart dépasse `CONTACT_TOLERANCE_MM`.
- **Translation pure du dessin** (U13) : aucun cas particulier (jv, Q3 bis : « il faut suivre ») ;
  `Δ⁻ = Δ⁺` déplace la pièce comme son dessin, et ses partenaires la suivent.

### 4.2 Compensation du côté du dessin (U4)

La première action sur une pièce modifiée est de **déplacer son `Placement` de `Δ⁻`** (dans son
repère) : les faces inchangées du dessin restent en place. C'est le résolveur qui l'écrit, pas
`execute()` (une transaction, annulable). Une copie liée n'est pas écrite : elle suit le
`Placement` de sa source.

Si la pièce modifiée ne peut pas bouger (`Placement` par expression, membre d'un ensemble non
libéré), repli : écarts imposés `0` en bas et `Δ⁺ − Δ⁻` en haut (comportement actuel du coin bas
fixe), et la proposition le dit.

### 4.3 Repère de résolution

Le repère de résolution est celui de la première pièce modifiée, dans l'ordre des `Name`. Chaque
pièce d'équerre avec lui y est rapportée par une **permutation signée** de ses axes : ses faces
locales (`X+`, `X-`…, codes de sens comme l'ADR 0029, jamais un nom d'élément) deviennent face
basse ou haute sur un axe global du repère ; un `Resize` se traduit sur la cote locale
correspondante, et `Extension.origin_shift` gère le bout de début. Les vecteurs écrits sont
ramenés dans le repère du conteneur de chaque pièce (`direction_in_frame_of`, ADR 0054). Une
autre pièce modifiée qui n'est pas d'équerre avec ce repère, dans le même groupe, est un conflit.

### 4.4 Liens de faces, déclarés par chaque assemblage

La relation d'un assemblage n'est pas toujours un contact entre `HostPart` et `GuestPart`. Chaque
stratégie de `core/joints` déclare ses **liens de faces** (patron Stratégie + registre de
CONTRIBUTING ; objet valeur immuable `FaceLink`) :

`face_links(host, guest, params) -> tuple[FaceLink, ...]`, où un lien relie une face de chaque pièce
avec un **écart gardé** (0 au contact) :

| Assemblage | Liens |
| --- | --- |
| Tenon-mortaise, languette, tourillons, lamellos, queue d'aronde, feuillure, mi-bois au contact | face de l'invitée ~ face de contact de l'hôte (`contact_frame`) |
| Mêmes assemblages par superposition (ADR 0014, 0016) | face de l'invitée ~ **face d'entrée** de l'hôte (`_bridge._entry_faces`, `trimmed`) |
| Onglet | faces extérieures **à fleur** (coin extérieur gardé) |
| Coulisse | face du côté de caisson ~ face du côté de tiroir, **jeu gardé** |
| Taquets (hôte et invitée en vis-à-vis, ou même pièce), pieds (même pièce) | **aucun lien** |

Les fonctions existantes de `_bridge` sont réutilisées, pas réécrites. Les liens sont lus sur l'**état d'avant** :
la pièce modifiée à ses anciennes cotes, au même `Placement` (son coin bas n'a pas bougé tant que
la compensation n'est pas écrite), ses partenaires à leur place actuelle. Une **Distance gardée**
(ADR 0022) donne un lien de même nature (écart mesuré). Un lien dont la normale n'est pas un axe
du repère de résolution (pièce en biais, ADR 0024) **soude** les deux pièces : mêmes écarts sur les
trois axes pour leurs six faces, aucune déformation.

**Liens facultatifs « à fleur »** : deux pièces assemblées dont des faces tangentes au contact
étaient coplanaires dans l'état de référence (détection de l'ADR 0058 : dessus en applique sur les
joues, rive d'une feuillure filante) reçoivent un lien facultatif, appliqué seulement s'il ne crée
pas de conflit (jv, Q7 : oui).

### 4.5 Familles de répétition

- **Pas fixe** : une copie liée est attachée à sa source sur tous les axes (mêmes écarts) ; seule
  la source est écrite.
- **« Suivre le redimensionnement »** sur l'axe résolu (ADR 0044 pt 5, axe par axe en grille,
  ADR 0045) : le pas est une expression, la copie k se décale de `−k·Δcote/Count` ; ce n'est pas
  une égalité. Hors de ce jalon : **conflit expliqué** (Q10).

### 4.6 Rigidités et blocages

| Pièce | Comportement |
| --- | --- |
| Pièce en bois (cotes du dessin) | rigide sur les trois axes (hors écarts imposés par son propre dessin) |
| Pièce de bois | rigide en épaisseur (le brut ne s'étire pas en épaisseur) ; longueur et largeur libres, sauf cote par expression ou cote fixe d'un membre (`Locked`) |
| Pièce soudée (lien en biais) | rigide sur les trois axes |
| `Placement` par expression | **face basse** locale fixée (écart nul) sur chaque axe ; la face haute peut encore s'allonger si la cote est libre |
| Membre d'un ensemble non libéré | toutes ses faces fixées |

Ensembles libérés : **tous** ceux qui ont un membre dans le groupe atteint, et leurs parents
(U7). `blocker` reçoit un ensemble d'ensembles libres au lieu d'un seul (signature changée,
appelants existants adaptés). Exceptions de l'ADR 0065 (pt 3, pt 6) : un ensemble sous « Suivre le
redimensionnement » ou un ensemble copie n'est pas recalé ; ses membres restent bloqués.

### 4.7 Résolution, axe par axe

Le problème se découpe en trois problèmes à une dimension sur les axes du repère de résolution.
Ordre fixé partout : pièces modifiées, pièces, assemblages et liens triés par `Name`. Sur chaque
axe :

1. Chaque face (pièce, bas ou haut) est un élément d'une **partition avec valeurs** (union-find,
   écart relatif par élément pour garder les écarts des liens).
2. Faces des pièces modifiées : écarts imposés (§ 4.1, § 4.2).
3. Liens de l'axe (assemblages, Distances, familles, soudures) : faces réunies.
4. Rigidités obligatoires : faces basse et haute réunies. Blocages : écart nul imposé.
5. Deux valeurs différentes dans une même classe = **conflit**, attribué au premier lien (dans
   l'ordre fixé) qui réunit deux valeurs différentes.
6. **Bout libre** : une classe sans valeur qui ne contient qu'une face (rien ne la retient sur cet
   axe) prend la valeur de l'autre face de sa pièce, si celle-ci en a une : la pièce **suit**, elle
   ne s'étire pas (U3, tablette tenue d'un seul côté). Répété jusqu'à stabilité. Les liens d'une
   copie liée à sa source (`family_links`, liens homologues) ne sont pas des appuis : une classe
   qui ne réunit que la même face de la source et de ses copies est un bout libre (revue
   Copilot, 2026-12-01).
7. **Règle de boucle** (patron Stratégie, `LoopPolicy`) pour les classes encore sans valeur.
   **Aucune règle par défaut** (jv, 2026-11-29 : « demander à l'utilisateur ») : s'il reste une
   boucle, le panneau demande la règle et « OK » reste inactif tant qu'elle n'est pas choisie ;
   sans boucle, rien n'est demandé. Pour l'API, `policy=None` donne un conflit « choix requis ».
   - `KEEP_OUTSIDE` : elles prennent un écart nul ; les pièces retenues des deux côtés
     s'allongent ou se raccourcissent ;
   - `KEEP_INSIDE` : rigidités facultatives des pièces de bois libres ajoutées de la plus proche
     de la pièce modifiée à la plus éloignée (parcours en largeur), tant qu'elles ne créent pas de
     conflit ; puis écart nul pour le reste.
   Les liens facultatifs « à fleur » sont ajoutés à cette étape, s'ils ne créent pas de conflit.
8. Une pièce ne s'allonge ou ne se raccourcit que si ses deux faces ont reçu des valeurs
   différentes. Résultat : déplacement = écart de la face basse ; allongement = haute − basse.
9. **Bornes** : un `Resize` qui donne une cote hors de [`MIN_DIMENSION_MM`, `MAX_DIMENSION_MM`]
   (`core/part_model.Dimensions`) ou négative est un conflit (tests : 0, juste sous le minimum, au
   minimum).

Le résultat est une liste d'**actions** (objets valeur immuables) : `Move(pièce, vecteur)`,
`Resize(pièce, cote, écart, côté)`, `Conflict(lien ou pièce, raison)`. Aucune rotation n'est
jamais écrite.

**Conflits** (jv, 2026-11-29 : « lister et proposer une solution ») : un conflit n'empêche pas
d'écrire le reste. Chaque conflit est listé avec sa raison et **une solution proposée**, que
l'utilisateur choisit dans une liste (défaut : « Laisser défait ») :

| Raison | Solutions proposées |
| --- | --- |
| Position ou cote pilotée par une expression | Retirer l'expression ; laisser défait |
| Copie de répétition qui devrait bouger seule | Dissocier la répétition (ADR 0067) ; laisser défait |
| Membre d'un ensemble non concerné | Libérer aussi cet ensemble (il est recalé) ; laisser défait |
| Autre pièce en bois qu'il faudrait allonger | Modifier son dessin (le panneau se ferme, la proposition revient après) ; laisser défait |
| Cote hors bornes, assemblage encore impossible après réparation | Supprimer l'assemblage (comme ADR 0026) ; laisser défait |
| Répétition sous « Suivre le redimensionnement » | Décocher « Suivre le redimensionnement » ; laisser défait |

Une solution choisie relance la résolution (aperçu). Un **groupe** est une composante connexe des
pièces (liens de tous les axes confondus) ; une solution ne touche que son groupe.

Exemples (pièces d'équerre) :

- U1 sur X : tablette T, T⁻ = 0, T⁺ = +10 ; liens T⁺ ~ D⁻ (face d'entrée de la rainure),
  T⁻ ~ G⁺, S⁺ ~ D⁻, S⁻ ~ G⁺ ; D rigide en X (épaisseur) → D⁺ = +10 ; G rigide, G⁺ = 0 → G⁻ = 0 ;
  S⁻ = 0, S⁺ = +10 → le dessus S s'allonge de 10. Joue D déplacée de +10.
- U3 sur Z : pied P⁺ = −20 ; plateau Q⁻ ~ P⁺ → −20 ; Q rigide (épaisseur) → Q⁺ = −20 ;
  traverse R⁺ ~ Q⁻ → −20 ; R⁻ ne touche rien sur Z (son tenon est sur X) : bout libre → −20, la
  traverse descend. Puis contrôle des tenons (§ 4.8).

### 4.8 Contrôle et écriture

Une seule transaction « Réparer les assemblages » :

1. Ensembles concernés : liaisons mises de côté (`MemberFreedom`, généralisé à plusieurs
   ensembles).
2. Compensation des pièces modifiées (§ 4.2), puis `Move` et `Resize` (`shift_part`,
   `extend_part`), sans réaction de `onChanged`.
3. Ensembles : boîtes recalées et membres reliés (`MemberFreedom.finish`, ADR 0065). Si un
   ensemble ne peut pas être relié, la transaction est abandonnée et la raison donnée.
4. Pour chaque Std Part dont le `Placement` a changé au recalage (ADR 0065 pt 2) :
   `touch_framed_joints(std_part)`. Le résolveur ne déplace jamais un Std Part directement.
5. Répétitions concernées : `update_joints` (assemblages recopiés impossibles supprimés, possibles
   créés, comme « Modifier la répétition »).
6. `doc.recompute()` **dans la transaction ouverte** : les copies prennent leur place (expressions).
7. **Contrôle** : chaque assemblage du groupe essayé par `plan_error` sur le document recalculé ;
   un assemblage impossible (tenon sorti de sa mortaise, U3) devient un conflit, listé avec ses
   solutions (§ 4.7) ; le reste est gardé.
8. `SourceBounds` et `SourceBoundsAxes` des pièces modifiées mises à l'état courant ; fermeture de
   la transaction.

L'aperçu du panneau (maquette A) passe par les mêmes étapes dans la transaction du panneau, comme
l'ADR 0060 point 2.

## 5. Répétitions

- **Pièce modifiée répétée (U5)** : l'original et ses copies sont modifiés (même corps). La
  famille les réunit : une résolution, on écrit l'original ; les copies suivent par leur
  `Placement` en expression. Un partenaire propre à une copie (assemblage fait à la main) est un
  partenaire comme les autres.
- **Partenaire répété (U6)** : la source porte l'écart, ses copies suivent. Une copie assemblée à
  la pièce modifiée impose l'écart à sa source, même si la source ne l'est pas ; les assemblages de
  la source entrent alors dans la résolution.
- **Pas de la répétition** : quand la cote de la source change sur l'axe de répétition, le pas
  fixe est gardé (jv, 2026-11-29 : entraxe inchangé, ADR 0043) ; un chevauchement des copies, ou une grille
  (ADR 0045) dont des copies jointives sont assemblées entre elles, devient un conflit.
- **« Suivre le redimensionnement »** : conflit expliqué dans ce jalon (§ 4.5, Q10).
- **Assemblages recopiés** : remis à jour après la réparation (§ 4.8, étape 5).
- **Butée** (ADR 0047) : lien vers une face suivi par la carte des éléments (ADR 0056) ; le nombre
  de copies ne change qu'à « Modifier la répétition », comme aujourd'hui.

## 6. Ensembles et Std Parts

- Un membre est piloté par les expressions de son ensemble (ADR 0009) : il n'est écrit qu'après
  `MemberFreedom` (§ 4.6, § 4.8). Un membre `Locked` est rigide sur ses cotes fixes.
- Les boîtes des ensembles et de leurs parents suivent leurs membres (ADR 0065) ; le recalage peut
  déplacer le Std Part d'un sous-ensemble (étape 4 du § 4.8).
- Assemblages entre Std Parts : vecteurs ramenés dans le repère du conteneur de chaque pièce
  (ADR 0054).
- Un redimensionnement d'ensemble fait par l'atelier, qui change un dessin piloté par une
  expression de l'utilisateur (U14), ne déclenche pas de proposition pendant son geste : elle vient
  après, une fois pour toutes les pièces modifiées.

## 7. Quand le résolveur se déclenche

- **Chemin principal : à l'activation de l'atelier** (`Activated()`). Éditer une esquisse bascule
  souvent vers Sketcher ou PartDesign, ce qui retire l'observateur (`Deactivated()`) ; au retour,
  toutes les pièces en bois du document actif sont contrôlées. Les pièces encore à recalculer
  (`isTouched()`) sont ignorées jusqu'au recalcul suivant.
- **Atelier actif** : un observateur de documents (`slotRecomputedObject` sur les `ShapedPart`,
  posé tant que l'atelier est actif, comme `gui/drag/events.py`) note les pièces dont `DrawnBounds`
  diffère de `SourceBounds`. Fin d'édition : `slotResetEdit` de l'observateur de l'interface
  (`Gui.addDocumentObserver`, avec garde `hasattr` si la méthode manque) ; l'état d'édition se lit
  par `Gui.getDocument(doc.Name).getInEdit()`.
- **Reportée** tant qu'un objet est en édition, qu'un panneau de tâche est ouvert
  (`Gui.Control.activeDialog()`), qu'une transaction est en cours ou qu'un recalcul est en cours ;
  la proposition est lancée par minuterie Qt, qui revérifie ces conditions en tête de rappel.
- **Annuler / rétablir** : aucune proposition après `slotUndoDocument` / `slotRedoDocument`.
- **Initialisation de la référence** : avant toute proposition (observateur et commande), la
  référence des pièces réglées dont `SourceBounds` est absente ou invalide est écrite à l'état
  courant, et celle dont `SourceAxes` a changé est recalée (§ 4.1), sans panneau, dans une
  transaction « Initialiser les références » (aucune s'il n'y a rien à écrire). Sans cela, un
  dessin modifié avant la première référence ne serait jamais vu comme modifié.
- **Mémoire des propositions refusées** (« Annuler » du panneau, « Modifier son dessin »), par clé
  (document, `Name`, `DrawnBounds`), portée par l'atelier (un ensemble passé à l'observateur et à
  la commande : pas d'état global) et **gardée jusqu'à la fermeture du document**, à travers les
  activations de l'atelier (éditer un dessin passe par Sketcher ou PartDesign). Les refus des
  documents fermés sont oubliés à la fermeture, ou à la prochaine activation de l'atelier si le
  document a été fermé hors de l'atelier. Un dessin déjà vu ne déclenche rien seul, mais il est
  réparé avec son groupe dès qu'une pièce liée change à son tour (après « Modifier son dessin »,
  la proposition revient avec les deux pièces).
- **Document non actif** : la demande est gardée et reprise quand le document redevient actif
  (`slotActivateDocument`), sans minuterie.
- **Commande** « Réparer les assemblages » (`gui/commands/joint_repair.py`) : même interface, à
  tout moment, sur la sélection ou sur tout le document ; grisée avec sa raison (ADR 0052) si rien
  n'est à réparer.
- **API** : `api.repair_joints(parts=None, *, policy=None, apply=False)` renvoie
  les actions et les conflits ; `apply=True` les écrit.

## 8. Interface

Nouvelle interface : **3 maquettes à choisir** avant tout code (règle du projet), dans
`/mnt/project-files/reparer-assemblages/` :

- **A, choisie par jv (2026-11-29)** : panneau de tâche « Réparer les assemblages » (révision
  `maquette-A-v2.png`) : pièces modifiées et leurs écarts, règle de boucle demandée quand il le faut, liste des actions (déplacer, allonger, raccourcir), conflits
  en rouge avec leur raison et une liste de solutions, aperçu en direct (pièces touchées en surbrillance, comme ADR 0060).
  « OK » écrit ; « Laisser en l'état » accepte le dessin sans rien déplacer (transaction
  « Accepter le dessin », les assemblages défaits restent en erreur) ; « Annuler » ferme sans rien
  écrire (la proposition ne revient pas pour ce même dessin).
  **Choix des corrections** (jv, 2026-12-02, maquette B de
  `choix-corrections/maquettes-choix-corrections.png`) : une case par action, toutes cochées à
  l'ouverture. Une action décochée est grisée, reste listée et n'est pas écrite ; rien n'est
  résolu de nouveau, ce qu'elle devait réparer reste défait et s'affiche parmi les conflits
  (contrôle de l'aperçu). L'aperçu est refait à chaque case. Clé d'une action : nature, pièce,
  axe du repère de résolution (`action_key`, `features/joint_repair_skip.py`) ;
  `api.repair_joints(..., skipped=...)`. « OK » avec toutes les cases décochées accepte le dessin
  comme « Laisser en l'état ».
- **B Bandeau dans la vue 3D** : une ligne non bloquante ; « Réparer » applique la règle par défaut
  après avoir montré les actions en surbrillance ; Ctrl+Z annule ; détails dans la vue rapport.
- **C Fenêtre à la fin de l'édition** (comme ADR 0026) : fenêtre modale avec les actions et trois
  boutons « Réparer », « Garder l'intérieur », « Laisser en l'état ».

Dans les trois, rien n'est écrit sans que les actions aient été montrées. Icône de la commande :
jv demande des icônes plus travaillées (2026-11-29) ; 3 nouvelles propositions dans le style des
icônes de l'atelier (chêne isométrique, pastille bleue), `icones-v2/planche.png` : A (la pièce
revient au contact), B (clé sur l'assemblage), C (assemblage remis au contact), **choisie par jv**.

Textes : professionnels, concis (règle du 2026-11-25). Exemples :

- « « Tablette » a changé : 3 assemblages à réparer. »
- « Déplacer « Joue droite » de 10 mm (X). »
- « Recaler « Tablette » sur son dessin : 10 mm (-X). »
- « Allonger « Dessus » de 10 mm. »
- « « Plinthe » ne peut pas bouger : sa position suit une expression. »

## 9. Contraintes du projet

- **Nommage topologique (ADR 0056)** : aucun nom d'élément mémorisé ; faces désignées par leur
  sens (`X+`…) et lues sur la géométrie ; références = paires de points. Les liens des autres
  ateliers vers une face de la pièce usinée suivent par la carte des éléments, comme aujourd'hui.
- **Compatibilité (ADR 0007)** : le dessin (corps, esquisse) n'est jamais écrit ; seuls le
  `Placement` et les cotes des pièces de l'atelier le sont. Un objet d'un autre atelier attaché à
  une pièce suit par ses propres liens et n'entre pas dans le graphe. Observateurs posés seulement
  tant que l'atelier est actif ; aucune modification de FreeCAD.
- **Modularité (règle du 2026-11-25)** :
  - `kit/resolve/` : résolveur générique, **plus strict que `kit/config`** : ni FreeCAD, ni Qt, ni
    `freecad.menuiserie` (test unitaire dédié). Faces, liens avec écart, rigidités, valeurs
    imposées, bouts libres, `LoopPolicy`, conflits ; tolérances passées en paramètre. Réutilisable
    par tout atelier qui pose des blocs contre des blocs.
  - `core/joints` : `face_links` par stratégie (registre existant).
  - `features/joint_repair_graph.py` : lecture du document (liens, familles, blocages, repère de
    résolution) vers le modèle du kit.
  - `features/joint_repair.py` : écriture et contrôle (§ 4.8), messages.
  - `gui/joint_repair_watch.py` (observateur), `gui/commands/joint_repair.py` (commande),
    `gui/task_panels/joint_repair.py` (interface).
- **Règles FreeCAD** : seules `DrawnBounds` (et les cotes déjà admises) sont écrites par
  `execute()`, sur son propre objet ; rien d'autre pendant un recalcul ; une transaction par
  réparation ; fichiers sous 400 lignes.

## 10. Lots

| Lot | Contenu | Tests |
| --- | --- | --- |
| RA-a | `kit/resolve` : modèle, union-find à écarts, rigidités, bouts libres, `LoopPolicy`, bornes, conflits, ordre déterministe | unitaires : U1, U2 (deux règles), U3, tablette tenue d'un seul côté, soudure, boucles, conflits, bornes |
| RA-b | `DrawnBounds`, `SourceBounds`, `SourceBoundsAxes`, écarts, translation pure, quart de tour, copies | unitaires + intégration FreeCAD |
| RA-c | `face_links` par stratégie, graphe, repère de résolution, compensation, écriture et contrôle, `api.repair_joints` | intégration : U1 à U4, U8, U10, U13 |
| RA-d | Ensembles (plusieurs libérés, recalage, `touch_framed_joints`) et répétitions (familles, `update_joints`) | intégration : U5 à U7 |
| RA-e | Interface choisie, commande, icône, observateurs, report, mémoire des refus | vérifications GUI, scénarios QTest (ADR 0059) : retour depuis Sketcher, annuler/rétablir |

## 11. Limites connues

- Pièces en biais : soudées à leur partenaire, jamais allongées ; deux pièces modifiées qui ne
  sont pas d'équerre entre elles dans un même groupe sont un conflit.
- Contacts lus sur la boîte d'encombrement (ADR 0020) : une forme libre dont la face au contact
  est courbe garde l'avertissement existant.
- Pièces posées sans assemblage : elles ne bougent pas (jv, Q8).
- Familles sous « Suivre le redimensionnement » : conflit (Q10).
- La modification du dessin et la réparation sont deux entrées d'annulation : Ctrl+Z annule
  d'abord la réparation.
- Coût : `DrawnBounds` évite de relire les sources ; un `plan_error` par assemblage du groupe ; à
  mesurer sur un meuble réel (grille répétée de l'ADR 0045).

## 12. Réponses de jv (2026-11-29) et questions restantes

Réponses :

- **Q1 Déclenchement** : proposé automatiquement quand il y a quelque chose à réparer, plus la
  commande (« oui si besoin »).
- **Q3 Boucle** : aucune règle par défaut, la question est posée à l'utilisateur (§ 4.7, étape 7).
- **Compensation** (U4) : oui, les faces inchangées du dessin restent en place.
- **Q4 Répétition** : garder l'entraxe.
- **Q6 Conflit** : lister et proposer une solution (§ 4.7, tableau des conflits).
- **Maquette** : A. Icône : nouvelles propositions plus travaillées (§ 8).

Réponses du 2026-11-29, 22 h 52 (toutes les questions sont tranchées) :

- **Q2 Pièce tenue d'un seul côté** : elle suit (règle des bouts libres, § 4.7 étape 6).
- **Q3 bis Dessin seulement déplacé** : la pièce suit son dessin, ses partenaires aussi (U13).
- **Q5 Pièces de bois** : plus tard, avec le même résolveur.
- **Q7 Pièces à fleur sans contact** : gardées à fleur si possible.
- **Q8 Pièces posées sans assemblage** : elles ne bougent pas.
- **Q9 `ProfileThickness` changée dans le panneau** : proposition à la fermeture du panneau,
  seulement s'il y a quelque chose à corriger.
- **Q10 « Suivre le redimensionnement »** : conflit avec la solution « Décocher » dans ce jalon.
- **Q11 Coulisse** : le tiroir est déplacé pour garder le jeu du côté modifié.
- **Q12 Pièce sans assemblage dont le dessin grandit vers le bas** : elle suit son dessin (ses faces
  inchangées restent en place), sans panneau (message dans la vue rapport). Cela vaut aussi au contrôle de
  l'activation de l'atelier : le document ouvert est alors marqué modifié, et « Annuler » rend
  l'état d'avant (revue sécurité 2026-11-30).
- **Q13 Pièce « fixe »** : plus tard.
- **Q15 Icône** : C (assemblage remis au contact, pastille coche), `icones-v2/Menuiserie_RepairJoints-C.svg`.
