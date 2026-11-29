# Réparer les assemblages après la modification d'une pièce en bois

- Statut : **étude** (aucun code), à valider par jv
- Date : 2026-11-29
- ADR : [0074 — Réparer les assemblages défaits par la modification d'une pièce en bois](../adr/0074-reparer-les-assemblages.md)
- ADR liés : [0006](../adr/0006-piece-brute-et-piece-usinee.md),
  [0007](../adr/0007-compatibilite-avec-les-autres-ateliers.md),
  [0014](../adr/0014-assemblages-par-superposition-au-contact.md),
  [0016](../adr/0016-assemblages-au-contact-entre-pieces-qui-se-chevauchent.md),
  [0019](../adr/0019-rangees-epaisseurs-fixes-et-partage-au-prorata.md),
  [0020](../adr/0020-piece-en-bois-enveloppe-d-un-corps.md),
  [0026](../adr/0026-assemblage-defait-par-un-deplacement.md),
  [0043](../adr/0043-repetition-objet-de-cotes-et-copies-liees.md),
  [0044](../adr/0044-repetition-d-ensembles-et-liaisons-des-copies.md),
  [0050](../adr/0050-repetition-des-pieces-en-bois.md),
  [0054](../adr/0054-assemblage-entre-std-parts-imbriques.md),
  [0056](../adr/0056-nommage-topologique-freecad-1-1.md),
  [0058](../adr/0058-coplanarite-pendant-les-deplacements.md),
  [0060](../adr/0060-epaisseur-qui-defait-un-assemblage.md),
  [0065](../adr/0065-boites-toujours-recalees.md),
  [0069](../adr/0069-configuration-de-l-atelier-modules-et-dossier.md)

## 1. Demande

jv, 2026-11-29 : « En cas de modification d'une pièce convertie, il est possible que certains
assemblages soient cassés. Je veux un résolveur qui va permettre de déplacer les autres pièces liées
à l'assemblage. Les pièces répétées doivent aussi se mettre à jour. Cette fonctionnalité est
complexe : fais une étude approfondie avant de te lancer. »

Une **pièce convertie** est une pièce en bois (`ShapedPart`, ADR 0020) : l'enveloppe d'un corps
PartDesign, d'une esquisse ou d'une forme importée. On la modifie hors de l'atelier, en éditant
son dessin (Sketcher, PartDesign) ; l'atelier ne voit le changement qu'au recalcul.

## 2. Ce qui se passe aujourd'hui

Vérifié dans le code de `main` (4af5f60).

1. **La pièce glisse du côté bas du dessin.** `ShapedPart.execute` relit la source et
   `shaped_frame.local_form` place le **coin minimal** de l'encombrement à l'origine du repère de
   la pièce. Si le dessin grandit vers le bas d'un axe (esquisse allongée vers la gauche), la pièce
   grandit à l'écran vers le **haut** de l'axe : les faces que l'utilisateur n'a pas touchées dans
   son dessin bougent dans le meuble. Rien ne mémorise l'encombrement d'avant.
2. **Les assemblages ne sont pas réparés.** Ils se calculent sur la boîte d'encombrement (ADR 0020,
   point 7). Selon l'écart :
   - le contact est perdu ou la superposition devient impossible : `plan_for` lève `ValueError`,
     l'assemblage passe en erreur, la pièce usinée garde sa forme d'avant (ADR 0026, point 7) ;
   - l'assemblage reste faisable mais change de sens sans le dire : tenon plus long ou plus court,
     superposition plus profonde (ADR 0016), feuillure qui ne prend plus toute la rive.
3. **Les copies changent toutes.** Une copie de répétition d'une pièce en bois lie le même `Source`
   (ADR 0050) : elles changent avec l'original, leurs assemblages recopiés aussi, sans
   avertissement de répétition.
4. **Membre d'un ensemble** : `execute` avertit seulement (`_DRAWN_SIZE_CHANGED`) ; les voisines
   gardent leurs constantes figées (ADR 0019).
5. **Mécanismes existants à réutiliser** :

   | Besoin | Existant |
   | --- | --- |
   | Pièces qui suivent une face, de proche en proche, avec les raisons de blocage | #133 : `features/thickness_follow.py` (`follow_plan`, `FollowPlan`), `thickness_common.blocker`, `attached` |
   | Allonger une voisine à fleur | ADR 0060 : `thickness_common.extend_part`, `core/thickness_side.flush_extension` |
   | Faisabilité d'un assemblage sans recalcul, sans trace | ADR 0026 : `drag_joints.broken_joints`, `joints/feasible.plan_error` |
   | Membres d'un ensemble libérés puis reliés, boîtes recalées | ADR 0060 pt 5, ADR 0065 : `thickness_member.MemberFreedom`, `furniture_reframe.reframe_all` |
   | Pièces de Std Part différents | ADR 0054 : `joints/frames.direction_in_frame_of`, `touch_framed_joints` |
   | Assemblages des copies remis à jour | ADR 0043 : `repeat_joints.update_joints` |

   Ces mécanismes traitent **une** face qui bouge, sur une pièce de bois dont l'atelier écrit
   lui-même l'épaisseur. Le résolveur les généralise : plusieurs faces, plusieurs pièces modifiées
   à la fois (l'original et ses copies), changement venu du dessin.

## 3. Cas d'usage

Notation : pièce **modifiée** = pièce en bois dont le dessin a changé ; **partenaire** = pièce
assemblée à elle ; Δ = déplacement d'une face le long de sa normale.

| # | Situation | Résultat attendu |
| --- | --- | --- |
| U1 | Tablette convertie, dans les rainures de deux joues, allongée de 10 mm à droite dans son esquisse | La joue droite s'écarte de 10 mm ; le dessus et le fond, assemblés aux deux joues, s'allongent de 10 mm ; la joue gauche ne bouge pas |
| U2 | Joue convertie épaissie de 8 mm vers l'intérieur | Tablettes, dessus et fond raccourcis de 8 mm (cotes extérieures gardées) ; ou, au choix, le reste du caisson poussé de 8 mm (intérieur gardé) |
| U3 | Pied tourné (forme libre) raccourci de 20 mm par le haut | Le plateau posé dessus descend de 20 mm, avec les traverses qui lui sont assemblées ; les tenons des traverses glissent dans les mortaises des pieds, qui restent faisables |
| U4 | Le dessin grandit vers le bas d'un axe (vers la gauche) | La face droite de la pièce reste où elle était ; la pièce grandit vers la gauche, comme dans son dessin ; les partenaires de la face gauche suivent |
| U5 | Barreau converti répété 6 fois (répétition linéaire), son corps est raccourci | Les 6 barreaux changent (même corps) ; la traverse commune suit une fois ; les assemblages recopiés sont remis à jour |
| U6 | Tablette ordinaire répétée, assemblée à une joue convertie qui s'épaissit | La tablette source est raccourcie ; ses copies suivent par leurs expressions (jamais écrites) |
| U7 | Membre converti d'un ensemble (caisson du bureau) | Liaisons de l'ensemble mises de côté, pièces déplacées ou allongées, boîte de l'ensemble recalée sur ses membres (ADR 0065) puis membres reliés |
| U8 | Tiroir (Std Part) dont la façade convertie change, assemblée à un côté du caisson (autre Std Part) | Mêmes déplacements, exprimés dans le repère du conteneur de chaque pièce (ADR 0054) |
| U9 | Une pièce devrait bouger mais ne le peut pas (position par expression, copie dont la source ne peut pas suivre, autre pièce en bois à allonger, membre d'un autre ensemble) | Rien n'est écrit pour son groupe ; le conflit est listé avec sa raison ; l'utilisateur choisit |
| U10 | Le dessin change sans changer l'encombrement (perçage, chanfrein, congé) | Rien à réparer, aucun panneau |
| U11 | Le dessin est modifié atelier inactif, ou le document rouvert plus tard | La réparation est proposée au retour dans l'atelier |
| U12 | Le repère de la pièce est tourné d'un quart de tour (`SourceAxes`) | Hors du résolveur : la référence est remise à l'état courant, aucun déplacement |

## 4. Principe

Le résolveur ne cherche pas à « rendre faisable » un assemblage : il **rend la relation qu'avaient
les pièces** avant la modification. Pour chaque assemblage de la pièce modifiée, il sait par quelle
face de son ancienne boîte le partenaire la touchait ; si cette face a bougé de Δ, le partenaire
doit suivre de Δ, ou s'allonger de Δ s'il est retenu ailleurs. Les écarts d'origine (contact,
superposition, profondeur du tenon) sont gardés.

### 4.1 État de référence

Nouvelle propriété de la pièce en bois, **`SourceBounds`** (`App::PropertyVectorList`, masquée,
lecture seule) : coins minimal et maximal de l'encombrement du dessin, dans le repère de la source
tourné par `SourceAxes` (avant la translation de `local_form`). Elle n'est **pas** écrite par
`execute()` : seulement à la conversion, par le résolveur (après réparation ou « Laisser en
l'état ») et quand `SourceAxes` change (U12). Elle survit donc à plusieurs recalculs, à
l'enregistrement et à la réouverture.

- Écart de chaque face : face basse `Δ⁻ = min_nouveau − min_référence`, face haute
  `Δ⁺ = max_nouveau − max_référence`, sur chacun des trois axes de la pièce.
- Pièce modifiée : au moins un écart au-delà de `CONTACT_TOLERANCE_MM`.
- Migration : `ShapedPart.Version` 1 → 2 ; à la réouverture d'un document ancien, `SourceBounds`
  est initialisée à l'état courant (un changement fait avant la mise à jour n'est pas réparable).

### 4.2 Compensation du côté du dessin (U4)

La première action sur une pièce modifiée est de **déplacer son `Placement` de `Δ⁻`** (dans son
repère) : la face basse va là où le dessin l'a mise, les faces inchangées du dessin restent en
place. C'est le résolveur qui l'écrit, pas `execute()` (une seule transaction, annulable, mêmes
règles de blocage que les autres pièces). Une copie de répétition n'est pas écrite : elle suit le
`Placement` de sa source.

### 4.3 Graphe

- **Nœuds** : pièces brutes de l'atelier (pièce de bois, pièce en bois). Les pièces usinées, les
  quincailleries et les objets d'autres ateliers n'en sont pas.
- **Arêtes « contact »** : un assemblage (`HostPart`, `GuestPart`) donne, sur l'axe normal au
  contact, une égalité entre une face de l'hôte et une face de l'invitée (codes de face locaux
  `X-`, `X+`, `Y-`… comme les codes d'arête de l'ADR 0029, jamais un numéro de face). Le contact est
  lu sur la **boîte de référence** de la pièce modifiée et la boîte actuelle du partenaire (qui n'a
  pas bougé). Une Distance gardée (`distance_keep`, ADR 0022) donne une égalité de même nature.
- **Arêtes « famille »** : une copie de répétition liée est attachée à sa source sur tous ses axes
  (mêmes écarts) : on n'écrit que la source.
- **Rigidité** d'une pièce sur un axe (face basse et face haute du même écart) :

  | Pièce | Rigide sur |
  | --- | --- |
  | Pièce en bois (cotes du dessin) | les trois axes (hors écarts imposés par son dessin) |
  | Pièce de bois | son épaisseur toujours (le brut ne s'allonge pas en épaisseur) ; sa longueur et sa largeur sauf cote pilotée par une expression ou cote fixe d'un membre (`Locked`) |
  | Pièce en biais par rapport à la pièce modifiée (ADR 0024) | les trois axes (elle ne peut que se déplacer) |

- **Pièces bloquées** (écart nul imposé sur toutes leurs faces) : raisons de
  `thickness_common.blocker` (position pilotée par une expression, membre d'un **autre** ensemble)
  plus une copie dont la source ne peut pas bouger.

### 4.4 Résolution, axe par axe

Les pièces de l'atelier sont presque toujours d'équerre : le problème se découpe en trois
problèmes à une dimension, sur les axes de la pièce modifiée. Sur chaque axe :

1. Chaque face (pièce, bas/haut) est un élément d'une **partition avec valeurs** (union-find).
2. Faces de la pièce modifiée : écart imposé (§ 4.1).
3. Arêtes « contact » et « famille » de cet axe : les deux faces sont réunies (même écart).
4. Rigidités obligatoires (tableau) : faces basse et haute réunies.
5. Pièces bloquées : écart nul imposé.
6. Deux valeurs différentes dans une même classe = **conflit** : l'assemblage ou la pièce qui l'a
   provoqué est noté, avec sa raison ; tout le groupe concerné est laissé tel quel.
7. **Choix d'une boucle** (U1, U2) : une pièce de bois libre dont les deux bouts sont dans des
   classes encore sans valeur peut se déplacer (réunir ses bouts) ou s'allonger (les laisser
   séparés). Règle par défaut proposée ★ : **garder les cotes extérieures** : on n'ajoute pas de
   rigidité facultative, les classes sans valeur prennent un écart nul, et les pièces retenues des
   deux côtés s'allongent ou se raccourcissent. Règle « garder l'intérieur » (au choix dans le
   panneau) : rigidités facultatives ajoutées, de la plus proche de la pièce modifiée à la plus
   éloignée (ordre du parcours en largeur, puis nom), tant qu'elles ne créent pas de conflit.
8. Résultat par pièce : déplacement = écart de la face basse ; allongement = écart haute − basse.

Le résultat est une liste d'**actions** : `Move(pièce, vecteur)`, `Resize(pièce, cote, écart,
côté)`, `Conflict(assemblage ou pièce, raison)`. Il est vérifié avant toute écriture : chaque
assemblage touché est essayé par `plan_error` sur la géométrie projetée (comme ADR 0060, point 2) ;
un assemblage encore impossible (tenon qui sort de la mortaise après un glissement, U3) devient un
conflit. Aucune rotation n'est jamais écrite.

Exemple U1 (tablette T allongée de +10 à droite, joues G et D, dessus S) sur X : T⁻ = 0, T⁺ = +10 ;
contacts T⁺ ~ D⁻, T⁻ ~ G⁺, S⁺ ~ D⁻, S⁻ ~ G⁺ ; D rigide en X (épaisseur) → D⁺ = +10 ; G rigide →
G⁻ = G⁺ = 0 ; S⁻ = 0, S⁺ = +10 → S s'allonge de 10. Joue D déplacée de +10, dessus allongé de 10.

### 4.5 Écriture

Une seule transaction « Réparer les assemblages », puis un recalcul :

1. Membres d'ensembles concernés : liaisons mises de côté (`MemberFreedom`, ADR 0060 pt 5).
2. Compensation des pièces modifiées (§ 4.2), puis `Move` et `Resize` (`shift_part`,
   `extend_part`), chaque vecteur ramené dans le repère du conteneur de la pièce
   (`direction_in_frame_of`, ADR 0054), sans réaction de `onChanged`.
3. Ensembles : boîtes recalées et membres reliés (`MemberFreedom.finish`, ADR 0065). Si un ensemble
   ne peut pas être relié, tout est rendu et la réparation est refusée avec la raison.
4. Répétitions concernées : `update_joints` (assemblages recopiés impossibles supprimés, possibles
   créés, comme « Modifier la répétition »).
5. `SourceBounds` des pièces modifiées mise à l'état courant.
6. Assemblages de Std Part différents touchés (`touch_framed_joints`), recalcul.

## 5. Répétitions

- **Pièce modifiée répétée (U5)** : l'original et ses copies sont tous modifiés (même corps). La
  famille les réunit : on résout une fois, on écrit l'original ; les copies suivent par leur
  `Placement` en expression. Les partenaires communs reçoivent le même écart de chaque copie (pas
  de conflit) ; un partenaire propre à une copie (copie assemblée à la main) est traité comme les
  autres.
- **Partenaire répété (U6)** : la source porte l'écart ; ses copies suivent par expression. Si une
  copie est assemblée à la pièce modifiée et pas sa source, la source est quand même déplacée (la
  famille l'impose), ce qui peut toucher ses propres assemblages : ils entrent dans la résolution.
- **Pas de la répétition** : quand la cote de la source change le long de l'axe de répétition, le
  pas fixe est gardé ★ (ADR 0043, entraxe inchangé, l'espace entre copies varie) ; un
  chevauchement des copies devient un conflit. « Suivre le redimensionnement » recalcule déjà le
  pas par expression (ADR 0044). Alternative : garder l'espace (pas + écart) — question Q4.
- **Assemblages recopiés** : remis à jour après la réparation (§ 4.5, étape 4).
- **Répétition jusqu'à une butée** (ADR 0047) : la butée est un lien vers une face (nom suivi par
  la carte des éléments, ADR 0056) ; le nombre de copies ne change qu'à « Modifier la
  répétition », comme aujourd'hui.

## 6. Ensembles et Std Parts

- Un membre est piloté par les expressions de son ensemble (ADR 0009) : on ne l'écrit qu'après
  `MemberFreedom` (point 4.5). Un membre `Locked` est rigide ; un membre d'un ensemble qui n'est pas
  concerné par la réparation reste bloqué.
- La boîte de l'ensemble suit ses membres (ADR 0065) ; les ensembles parents aussi.
- Un sous-ensemble dont tous les membres reçoivent le même déplacement reste un sous-ensemble : le
  recalage de sa boîte et de son Std Part est celui de l'ADR 0065.
- Assemblages entre Std Parts : vecteurs ramenés dans le repère du conteneur de chaque pièce
  (ADR 0054) ; un Std Part n'est jamais déplacé par le résolveur.

## 7. Quand le résolveur se déclenche

- **Détection** : un observateur de documents, posé tant que l'atelier est actif (comme
  `gui/drag/events.py`), note après chaque recalcul (`slotRecomputedDocument`) les pièces en bois
  dont l'encombrement diffère de `SourceBounds`. Même contrôle à l'activation de l'atelier et à
  l'ouverture d'un document (U11).
- **Pas pendant l'édition** : tant qu'un objet est en édition (`Gui.ActiveDocument.getInEdit()`,
  esquisse ou corps ouvert), rien ne s'affiche ; la proposition vient à la fermeture de l'édition,
  une fois par changement.
- **Pas pendant le recalcul** : la réparation est lancée après (minuterie Qt à 0 ms), jamais dans
  l'observateur ; un drapeau évite qu'elle se relance sur son propre recalcul.
- **Commande** « Réparer les assemblages » : même panneau, à tout moment (sur la sélection, ou sur
  toutes les pièces modifiées du document) ; grisée avec sa raison (ADR 0052) si rien n'est à
  réparer.
- **API** : `api.repair_joints(parts=None, policy="keep_outside")` renvoie les actions et les
  conflits ; `apply=True` les écrit (scripts, tests).

## 8. Interface

Nouvelle interface : **3 maquettes à choisir** avant tout code (règle du projet), dans
`/mnt/project-files/reparer-assemblages/` :

- **A ★ Panneau « Réparer les assemblages »** (panneau de tâche, à droite) : pièces modifiées avec
  leurs écarts, choix « Garder les cotes extérieures » / « Garder l'intérieur », liste des actions
  (déplacer, allonger, raccourcir), conflits en rouge avec leur raison, aperçu en direct (pièces
  touchées en surbrillance, comme ADR 0060) ; « OK » écrit, « Laisser en l'état » accepte le dessin
  sans rien déplacer (les assemblages défaits restent en erreur), « Annuler » ferme sans rien noter
  (la proposition reviendra).
- **B Bandeau dans la vue 3D** : une ligne non bloquante « 3 assemblages défaits par « Tablette ».
  Réparer · Détails · Laisser » ; « Réparer » applique la règle par défaut, Ctrl+Z annule ; les
  détails vont dans la vue rapport.
- **C Fenêtre au retour** (comme ADR 0026) : fenêtre modale avec les actions listées et trois
  boutons « Réparer », « Réparer en gardant l'intérieur », « Laisser en l'état ».

Icône de la commande : 3 propositions dans la même planche (`icones.png`) ; B ★ (clé sur un
assemblage), la plus lisible à 16 px.

Textes : professionnels, concis (règle du 2026-11-25). Exemples :

- « « Tablette » a changé : 3 assemblages à réparer. »
- « Déplacer « Joue droite » de 10 mm (X). »
- « Allonger « Dessus » de 10 mm. »
- « « Joue gauche » ne peut pas bouger : sa position suit une expression. »

## 9. Contraintes du projet

- **Nommage topologique (ADR 0056)** : le résolveur ne mémorise aucun nom d'élément ; il désigne
  les faces de la boîte par leur sens (`X+`…), lues sur la géométrie. `SourceBounds` est une paire
  de points. Les liens des autres ateliers vers une face de la pièce usinée (cote TechDraw,
  esquisse attachée) suivent par la carte des éléments, comme aujourd'hui.
- **Compatibilité (ADR 0007)** : le dessin (corps, esquisse) n'est jamais écrit ; seuls le
  `Placement` et les cotes des pièces de l'atelier le sont. Un objet d'un autre atelier attaché à
  une pièce suit par ses propres liens ; il n'entre pas dans le graphe. Observateur posé seulement
  tant que l'atelier est actif, aucune modification de FreeCAD.
- **Modularité (règle du 2026-11-25)** :
  - `kit/resolve/` : résolveur générique en Python pur (faces, égalités, rigidités, valeurs
    imposées, règle de boucle, conflits) ; aucun import de FreeCAD ni de `freecad.menuiserie` hors
    `kit` (test unitaire, comme `kit/config`). Réutilisable par tout atelier qui pose des blocs
    contre des blocs.
  - `features/joint_repair_graph.py` : lecture du document (assemblages, Distances, familles,
    blocages) vers le modèle du kit.
  - `features/joint_repair.py` : contrôle `plan_error`, écriture (§ 4.5), messages.
  - `gui/joint_repair_watch.py` (observateur) et `gui/task_panels/joint_repair.py` (panneau).
- **Règles FreeCAD** : rien n'est écrit pendant un recalcul ni dans `execute()` ; une transaction
  par réparation ; fichiers sous 400 lignes.

## 10. Lots

| Lot | Contenu | Tests |
| --- | --- | --- |
| RA-a | `kit/resolve` : modèle, union-find à valeurs, rigidités, règle de boucle, conflits | unitaires (U1, U2, U3, U9, boucles, conflits) |
| RA-b | `SourceBounds`, migration `Version` 2, écarts par face, détection | unitaires + intégration FreeCAD |
| RA-c | Graphe et écriture : pièces seules, compensation, Std Parts, contrôle `plan_error`, `api.repair_joints` | intégration (U1 à U4, U8, U10) |
| RA-d | Ensembles (`MemberFreedom`, recalage) et répétitions (familles, `update_joints`) | intégration (U5 à U7) |
| RA-e | Interface choisie, commande, icône, observateur | vérifications GUI, scénarios QTest (ADR 0059) |

## 11. Limites connues

- Pièces en biais : déplacées seulement, jamais allongées ; deux pièces modifiées qui ne sont pas
  d'équerre entre elles dans un même groupe sont un conflit.
- Les contacts sont ceux de la boîte d'encombrement (ADR 0020) : une forme libre dont la face au
  contact est courbe garde l'avertissement existant.
- Une pièce posée contre une autre **sans assemblage** ne suit pas (question Q6).
- La modification du dessin et la réparation sont deux entrées d'annulation : Ctrl+Z annule
  d'abord la réparation.
- Coût : un parcours du graphe et un `plan_error` par assemblage touché ; à mesurer sur un meuble
  réel (grille répétée de l'ADR 0045).

## 12. Questions pour jv

★ = recommandation.

- **Q1 Déclenchement** : (a) ★ proposé automatiquement à la fin de l'édition du dessin (panneau ou
  bandeau selon la maquette), plus la commande ; (b) commande seulement ; (c) réparation
  automatique sans rien demander.
- **Q2 Règle par défaut dans une boucle** (U1, U2) : (a) ★ garder les cotes extérieures (les
  pièces retenues des deux côtés s'allongent ou se raccourcissent) ; (b) garder l'intérieur (les
  pièces sont poussées, le meuble grandit). L'autre règle reste au choix dans le panneau.
- **Q3 Compensation du côté du dessin** (U4) : (a) ★ oui, les faces inchangées du dessin restent
  en place ; (b) non, garder le coin bas fixe comme aujourd'hui.
- **Q4 Pas d'une répétition** quand la cote de la source change sur son axe : (a) ★ garder le pas
  (entraxe) ; (b) garder l'espace entre les copies.
- **Q5 Pièces de bois** (cote changée par l'éditeur de propriétés, une expression, un tableur) :
  (a) ★ plus tard, avec le même résolveur ; (b) dès ce jalon.
- **Q6 Pièces posées sans assemblage** : (a) ★ ne suivent pas (seuls les assemblages et les
  Distances gardées comptent) ; (b) suivent aussi si elles touchent la face qui bouge.
- **Q7 Pièce « fixe »** (propriété pour dire qu'une pièce ne doit jamais bouger, un montant fixé
  au mur par exemple) : (a) ★ plus tard ; (b) dès ce jalon.
- **Q8 Maquette** : A ★, B ou C ; icône A, B ★ ou C.
