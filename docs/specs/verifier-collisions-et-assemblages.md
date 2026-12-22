# Vérifier les collisions et les assemblages manquants

- Statut : **validée** (jv, 2026-12-16 : Q2 à Q6). Choix de jv (2026-12-15 et 16) :
  panneau **maquette B** (tableau ancré) ; icône **B** (loupe) ; Q7 (pas de « Pièce libre ») ;
  Q8 (groupe principal par la hiérarchie de Structure, puis boîte englobante) ; Q1 (nouvel
  assemblage « Collage », sans usinage)
- Date : 2026-12-10
- Issue : #307
- Demande de jv (2026-12-10) : « un outil qui permette de valider si deux pièces sont en
  collision (il manque alors un assemblage, une découpe) et s'il manque des assemblages (deux
  pièces qui se touchent sans assemblage) »
- ADR : [0085 — Vérification des collisions et des contacts](../adr/0085-verification-des-collisions-et-des-contacts.md) (accepté)
- ADR liés : [0006](../adr/0006-piece-brute-et-piece-usinee.md) (pièce usinée),
  [0007](../adr/0007-compatibilite-avec-les-autres-ateliers.md) (compatibilité),
  [0024](../adr/0024-assemblages-entre-pieces-en-biais.md) (contact en biais),
  [0044](../adr/0044-repetition-d-ensembles-et-liaisons-des-copies.md) (copies),
  [0046](../adr/0046-arbre-simplifie-mode-simple.md) (Structure),
  [0069](../adr/0069-configuration-de-l-atelier-modules-et-dossier.md) (configuration),
  [0074](../adr/0074-reparer-les-assemblages.md) (réparer), [0077](../adr/0077-assemblage-defait-sans-erreur-freecad.md)
  (assemblage défait), [0082](../adr/0082-panneau-de-tache-par-document.md) (panneau par
  document), 0083 (usinages d'une pièce, Empreinte : PR #300, pas encore fusionnée),
  [0084](../adr/0084-freecad-26-3-minimum.md) (FreeCAD 26.3)

## Besoin

Avant de lancer le débit, le menuisier veut savoir si son modèle est cohérent :

1. **Collision** : deux pièces occupent le même volume. En atelier, c'est impossible : il manque
   un assemblage (tenon, feuillure…), une découpe (Empreinte, ADR 0083) ou une cote est fausse.
2. **Contact sans assemblage** : deux pièces se touchent par une face sans assemblage déclaré.
   Le meuble ne tiendra pas, ou l'assemblage oublié manquera au débit et aux plans.
3. **Pièce dans le vide ou non tenue** (jv, 2026-12-15 : « vérifier les pièces qui sont dans le
   vide ou pas tenues par un assemblage ») : une pièce ne touche rien, ou un groupe de pièces
   n'est relié au reste du meuble par aucun assemblage.

## Définitions

| Terme | Définition (valeurs par défaut réglables, voir « Réglages ») |
| --- | --- |
| Pièce vérifiée | Forme **affichée** d'une pièce de l'atelier : pièce usinée si elle existe, sinon pièce de bois brute ; pièce en bois (`ShapedPart`) ; copie de répétition (`App::Link`), à sa position globale. |
| Exclu | Quincaillerie (pieds, coulisses, taquets…), pièces rapportées des assemblages (tourillons, lamellos, faux tenons), objets d'autres ateliers (Q4), brute remplacée par sa pièce usinée, pièce marquée « Ne pas vérifier ». |
| Collision | Volume commun des deux formes > **1 mm³** et sa plus petite dimension > **0,01 mm** (`CONTACT_TOLERANCE_MM`) : écarte les faux positifs d'arrondi sur des faces jointives. |
| Contact | Pas de collision, distance entre les formes ≤ **0,01 mm**, et surface de contact ≥ **100 mm²**. Un contact sur une arête ou un point (surface nulle) est ignoré. |
| Contact déclaré | Les deux pièces sont reliées par un assemblage de l'atelier (même défait), Collage compris (Q1), ou une Empreinte (ADR 0083). |
| Contact sans assemblage | Contact non déclaré. |
| Liaison | Ce qui tient deux pièces ensemble : assemblage de l'atelier **qui tient** (pas défait), quincaillerie qui relie deux pièces (coulisses), Empreinte. Le Collage est un assemblage : il tient. Les pieds, qui ne portent qu'une pièce, n'en sont pas. |
| Meuble physique | Groupe de pièces reliées de proche en proche par des contacts, collisions ou liaisons (composante connexe). |
| Pièce dans le vide | Pièce sans contact, collision ni liaison avec une autre pièce, dans un document qui en compte au moins deux. Toujours signalée (Q7, jv 2026-12-15 : pas de « Pièce libre » pour le moment). |
| Jeu | Écart voulu entre deux pièces (porte à 2 mm du caisson, tiroir à 12,5 mm des joues, tenon plus fin que sa mortaise). Un jeu n'est ni un contact ni une collision. Une pièce avec jeu est tenue si une liaison la relie au meuble (assemblage, coulisses, plus tard charnières), quel que soit l'écart ; sans liaison, elle est « dans le vide » et l'écart est affiché (« à 2 mm de Joue gauche »). Le jeu intérieur d'un assemblage (tenon dans sa mortaise) est déjà dans sa forme usinée : rien n'est signalé. |
| Pièce non tenue | Dans un meuble physique, pièce ou groupe de pièces qui n'est pas relié par des liaisons au **groupe principal** : celui qui est **le plus haut dans la hiérarchie du panneau Structure** (le moins profond : pièce d'un ensemble avant pièce d'un de ses sous-ensembles) ; à égalité de niveau, celui dont la **boîte englobante** globale est la plus grande (volume) (Q8, jv 2026-12-15). |

### Natures signalées

| Nature | Cas | Proposition |
| --- | --- | --- |
| Collision | volume commun, pas d'assemblage entre les deux pièces | « Assembler… » ou « Empreinte… » |
| Collision malgré un assemblage | volume commun alors qu'un assemblage les relie (tenon plus long que la mortaise, assemblage défait…) | « Modifier l'assemblage » (hors du tableau) ; s'il est défait, « Réparer les assemblages » (ADR 0074) |
| Contact sans assemblage | contact non déclaré | « Coller » (crée un Collage sur la paire) ou « Assembler… » |
| Pièce dans le vide | aucune autre pièce ne la touche ni ne la tient ; la distance à la plus proche est donnée | « Assembler… » (types grisés tant que les pièces ne se touchent pas, sauf ceux qu'un rapprochement de 20 mm au plus rend possibles), ou « Rapprocher… » si elle est à moins de 20 mm (fenêtre Déplacer / Agrandir de l'ADR 0039) |
| Pièce non tenue | elle touche le meuble, mais aucune liaison ne la relie au groupe principal ; un groupe (tiroir de 4 pièces) est une seule ligne | « Assembler… » sur le contact qui la relie au groupe principal ; si un assemblage défait la touche, « Réparer les assemblages » (seul, s'il n'y a aucun contact sans assemblage) |

## Portée (Q2)

- Avec une sélection (pièces, ensembles, répétitions) : paires dont **au moins une** pièce est
  dans la sélection (on vérifie une pièce contre tout le document).
- Sans sélection : tout le document actif.
- Case « Uniquement la sélection » du tableau : **cochée**, la vérification porte sur la sélection ;
  **décochée**, sur tout le document. La règle Q2 donne le choix par défaut à l'ouverture : la case
  est cochée s'il y a une sélection au lancement de la commande, décochée sinon. La cocher ou la
  décocher refait la vérification (cochée sans sélection : la portée de la vérification précédente
  est reprise, sinon la case revient décochée avec un message dans la barre d'état) ; elle reflète
  toujours la portée du rapport affiché.
- Plafond : le **document entier** est refusé au-delà de 5 000 pièces (`MAX_CHECKED_PARTS`), avec
  un message qui invite à vérifier une sélection ; une sélection n'est pas plafonnée.
- Pièces de Std Parts différents comparées à leur position globale ([ADR 0054](../adr/0054-assemblage-entre-std-parts-imbriques.md)).
- Copies de répétition : une paire répétée à l'identique sur N copies est **une seule ligne**
  « et N copies » (les assemblages recopiés comptent pour chaque copie, ADR 0044). Il en va de
  même pour les lignes « Non tenue » et « Dans le vide » : deux groupes sont des copies quand ils
  ont la même nature, le même multi-ensemble d'origines de pièces (la pièce répétée dont chaque
  pièce est une copie) et les mêmes contacts rattachés (nature, origines et mesures à 0,001 près) ;
  la ligne gardée est celle de la première copie par identifiant (pour « Dans le vide », l'écart
  affiché est le sien). La portée s'applique avant le regroupement.

## Résultat

1. **Rapport** dans un **tableau ancré sous la vue 3D** (maquette B choisie par jv le 2026-12-15),
   non modal : il reste ouvert pendant que l'on assemble ou modifie les pièces. Quatre colonnes :
   **Nature** (pastille rouge, orange ou violette, et libellé), **Pièces** (les deux pièces d'une
   paire, ou les pièces du groupe), **Détail** (la mesure : volume commun et ses dimensions
   L × l × e, surface de contact, écart à la pièce la plus proche ; « assemblage défait, à
   réparer » ; « et N copies ») et **Action** (un lien par action proposée). En tête : résumé,
   case « Uniquement la sélection » (voir Portée), barre de progression et « Annuler » pendant le
   calcul, « Revérifier ». Un contact rattaché à une ligne « Non tenue » est rangé dessous, en
   retrait. Résumé en tête (« 2 collisions, 3 contacts sans assemblage ») ; « Aucun problème
   trouvé » sinon. Les libellés des pièces sont affichés en texte brut (jamais lus comme du HTML).
2. **Mise en évidence dans la vue 3D** de la ligne choisie : les autres pièces en transparence
   (comme Structure, ADR 0046), le volume commun en **rouge**, la face de contact en **orange**.
   Nœuds Coin temporaires : rien n'est écrit dans le document, aucune entrée d'annulation,
   tout est retiré à la fermeture du tableau, du document, ou au changement de ligne.
3. **Actions** de la ligne choisie :
   - « Assembler… » : sélectionne les deux pièces et ouvre le choix du type d'assemblage
     (commandes existantes, rien de nouveau dans le calcul des assemblages). Un type
     impossible entre les deux pièces, aux positions et cotes actuelles et avec les paramètres
     par défaut (rôles dans un sens ou dans l'autre), reste dans le menu mais **grisé**, la
     raison en infobulle ; le calcul ne crée ni ne modifie rien. Pièces proches (écart de
     20 mm au plus, ADR 0039) : un type impossible tel quel mais réalisable après Déplacer ou
     Agrandir reste **actif**, avec l'infobulle « Les pièces seront d'abord rapprochées. » ; la
     commande propose alors le rapprochement puis assemble, en une seule annulation (un
     rapprochement choisi qui ne convient pas au type est refusé avec sa raison). Au-delà, des
     pièces écartées ne proposent aucun type ;
   - « Empreinte… » (collision) : ouvre la commande Empreinte (ADR 0083) sur la paire ;
   - « Réparer les assemblages » (assemblage défait : « Collision malgré un assemblage » ou
     « Non tenue ») : sélectionne la paire et lance la commande Menuiserie_RepairJoints
     (ADR 0074) ; si elle n'a rien à réparer, le refus est expliqué ;
   - « Coller » (contact) : crée directement un assemblage Collage sur la paire (une entrée
     d'annulation, comme toute création d'assemblage) ;
   - double-clic : centre la vue sur la paire.
   Après une action et à chaque recalcul pendant que le tableau est ouvert, la vérification
   est refaite après une **pause** des recalculs (300 ms sans nouveau recalcul : un glissement ne
   la relance pas à chaque pas), mesures gardées en cache : seules les paires modifiées sont
   recalculées. Une action qui ouvre un menu ou une fenêtre modale reporte la mise à jour du
   tableau à sa fin (le menu a pour parent le panneau ancré, pas le bouton cliqué). Une erreur
   d'action est écrite dans la vue rapport et signalée par un message traduit.
4. **Pièces non tenues** : calculées après les contacts, sur le graphe des pièces (arêtes = liaisons),
   sans calcul géométrique supplémentaire. Une pièce non tenue a souvent aussi un « contact sans
   assemblage » : la ligne « non tenue » est gardée, le contact est rangé dessous pour ne pas
   compter deux fois le même problème. **Assemblage défait** (ADR 0077) : il ne relie pas, donc la
   pièce qu'il devrait tenir est « non tenue » et la ligne porte « assemblage défait, à réparer »
   avec l'action « Réparer les assemblages » ; si ces pièces se chevauchent, la ligne « Collision
   malgré un assemblage » (à réparer elle aussi) signale déjà ce même défaut : la pièce n'a alors
   **pas** de ligne « non tenue » en plus, sauf si elle a un autre problème (un contact sans
   assemblage rattaché). Libellés de nature dans le tableau : « Collision »,
   « Collision malgré un assemblage », « Contact sans assemblage », « Non tenue », « Dans le vide »
   (maquette B). Le résumé compte les occurrences (une ligne « et 3 copies » compte 4, pour une paire
   comme pour un groupe) ; un groupe non tenu compte pour un.
5. **API** pour les scripts et autres ateliers : `api.check_interferences(doc, objects=None,
   settings=None) -> InterferenceReport` (lecture seule).

## Réglages (configuration de l'atelier, ADR 0069)

Tolérance de contact (0,01 mm), volume minimal de collision (1 mm³), surface minimale de
contact (100 mm²) et écart de « Rapprocher… » (20 mm : une pièce dans le vide plus proche que
cet écart est rapprochable). Les valeurs par défaut suffisent : la page les range dans « Avancé ».
Elles sont relues à chaque vérification. La surface minimale de contact est **aussi** celle de
l'assemblage Collage (un seul seuil, une seule constante `MIN_CONTACT_AREA_MM2`) : « Coller »,
proposé pour tout contact signalé, ne crée jamais un Collage défait.

## Performance

- **Pré-filtre par boîtes englobantes** globales élargies de la tolérance, triées sur un axe
  (balayage et élagage, « sweep and prune ») : O(n log n + k), k paires candidates.
- **Chemin rapide sans OCC** pour deux planches brutes sans usinage (d'équerre ou en biais) :
  `core.contact.relation` existant (contact, chevauchement, écart) donne la réponse exacte.
- **Calcul OCC** (`common`, `distToShape`, faces coplanaires) seulement pour les pièces usinées,
  pièces en bois et formes quelconques.
- **Cache** par paire (identité des formes `isPartner` et placements) : revérifier après une
  modification ne recalcule que les paires touchées.
- **Lecture incrémentale** : le document n'est pas lu d'un bloc avant le premier paquet ; sa
  lecture (une étape par objet) est consommée par les mêmes paquets que les mesures, donc la
  progression et l'annulation fonctionnent aussi pendant la lecture. Annuler, ou lancer une
  nouvelle vérification, ferme explicitement le calcul précédent.
- Objectif : 500 pièces en moins de 2 s sur un PC courant, hors formes très complexes ; une barre
  de progression et le bouton « Annuler » apparaissent dans le tableau pendant le calcul (par
  paquets dans la boucle Qt, sans fil d'exécution : OCC et le document ne sont pas sûrs entre
  fils). Plafond : voir Portée.

## Contraintes

- FreeCAD 26.3 minimum (ADR 0084). Le tableau est un panneau ancré (`QDockWidget`) unique,
  **pas un panneau de tâche** : il ne grise aucune commande et n'ouvre aucune transaction. Il
  garde un rapport par document (ADR 0082) et affiche celui du document actif ; changer de
  document change le rapport affiché et retire la mise en évidence de l'ancien document ;
  fermer un document efface son rapport. Fermé par défaut, ouvert par la commande ; sa place
  est mémorisée par FreeCAD comme celle des autres panneaux ancrés.
- Modularité : `core/interference/` sans FreeCAD (`model`, `candidates`, `classify`, `blocks`
  (chemin rapide), `copies`, `holding` (graphe des liaisons), `report`, `rows`, `text`,
  `results`, `inputs`, `measurer`, `engine`, `settings`, `depths`) ; `features/` : `interference`
  (point d'entrée, plafond), `interference_read` (lecture par étapes), `interference_occ` (calculs
  OCC derrière un protocole remplaçable par un faux en test), `interference_highlight`,
  `interference_settings` (seuils lus dans la configuration) et `settings_interference` (leur
  catalogue) ; `gui/` : `interference_dock` (le `QDockWidget`, `show_panel`, `suspend`,
  `resume`), `interference_panel` (le contenu), `interference_table`, `interference_runner`
  (paquets et regroupement des demandes), `interference_watch` (observateur de documents),
  `interference_actions`, `interference_highlight`, `commands/interference.py` ; `_api/interference.py`.
  Le cœur est réutilisable dans un autre atelier.
- Compatibilité (ADR 0007) : aucune modification globale, aucun objet ajouté au document pour
  la vérification ; seules les actions (« Coller », « Assembler… ») créent des objets, par les
  commandes d'assemblage existantes ; le Collage, la réparation et « Rapprocher… » passent par leurs
  commandes et l'api existantes.
- Textes GUI professionnels, concis, clairs.

## Assemblage « Collage » (Q1, jv 2026-12-15 : « ajouter le simple collage dans les assemblages »)

Nouveau type d'assemblage de l'atelier, pour deux pièces simplement collées face contre face
(chant contre joue, pièces contrecollées), sans usinage. Spécifié en détail dans sa
sous-issue #311 ; l'essentiel :

- Même modèle que les autres assemblages (`JointFeature`, ADR 0006) : `JointKind.GLUE`
  (« Glue »), proxy `Menuiserie::Glue`, commande `Menuiserie_Glue` (« Collage ») dans la barre
  « Assemblages », nom « Collage : {hôte} {invitée} ».
- **Plan d'usinage vide** : aucune pièce usinée créée pour lui seul, forme de l'assemblage vide,
  liste de débit et cotes des pièces inchangées.
- **Faisable si les pièces se touchent** par une face (surface ≥ surface minimale de contact de la
  configuration de l'atelier, 100 mm² par défaut, la même que pour la vérification) ; sinon
  **défait** sans erreur FreeCAD (ADR 0077, « Les pièces ne se touchent pas »), réparable
  (ADR 0074), comme les autres. Fonctionne en biais (contact de `core.contact.relation`).
- Suit les pièces (glissement, répétition, copies) comme les autres assemblages ; rangé sous
  « Assemblages » dans Structure ; panneau de tâche minimal (les deux pièces, la face de contact
  en surbrillance, aucun réglage) ; plans : pas de cote d'usinage.
- Icône : **G** choisie par jv le 2026-12-16 (planche sur chant, cordon de colle orange sur la
  tranche, petit bidon renversé ; moteur `tools/icones_svg.py`, source
  `/mnt/project-files/verification-collisions/icones_collage_3.py`).

## Questions à jv

| | Question | Recommandation ★ | Autre choix |
| --- | --- | --- | --- |
| Q1 | Contact sans assemblage voulu, sans usinage | **tranché (jv, 2026-12-15) : nouvel assemblage « Collage »** (section « Assemblage Collage ») | — |
| Q2 | Portée | **tranché (jv, 2026-12-16)** : la sélection si des éléments sont sélectionnés, sinon tout le document | — |
| Q3 | Déclenchement | **tranché (jv, 2026-12-16)** : commande ; revérification auto tant que le tableau est ouvert | — |
| Q4 | Solides d'autres ateliers (Part, PartDesign) | **tranché (jv, 2026-12-16)** : exclus | — |
| Q5 | Seuils par défaut | **tranché (jv, 2026-12-16)** : 0,01 mm, 1 mm³, 100 mm², paramétrables (configuration de l'atelier) | — |
| Q6 | Quincaillerie | **tranché (jv, 2026-12-16)** : exclue des collisions et contacts ; les coulisses comptent comme liaison | — |
| Q7 | Pièce isolée voulue | **tranché (jv, 2026-12-15) : pas pour le moment**, toujours signalée | — |
| Q8 | Groupe principal d'un meuble | **tranché (jv, 2026-12-15)** : le plus haut dans la hiérarchie de Structure ; au même niveau, la plus grande boîte englobante | — |

## Lots prévus

- **GL** (avant IC-c) : assemblage « Collage » (core, feature, commande, icône, panneau, tests).

- **IC-a** `core/interference/` : candidats (balayage et élagage), classement, regroupement des
  copies, graphe des liaisons (meubles physiques, groupe principal, pièces non tenues), modèle
  du rapport ; tests unitaires.
- **IC-b** `features/interference.py` + API : formes affichées, exclusions, contacts déclarés,
  calculs OCC, cache ; tests d'intégration (cadre tenon-mortaise sans collision ; planches qui se
  croisent ; contact oublié ; copies ; Std Parts imbriqués ; 500 pièces < 2 s).
- **IC-c** tableau ancré, commande, icône, mise en évidence 3D, action « Coller » ; tests QTest ;
  captures.
- **IC-d** réglages dans la configuration de l'atelier, traductions, doc utilisateur.

## Critères d'acceptation (extraits)

| # | Critère |
| --- | --- |
| V1 | Cadre tenon-mortaise et tourillons complet : « Aucun problème trouvé ». |
| V2 | Deux planches qui se croisent sans assemblage : une collision, volume et dimensions justes. |
| V3 | Caisson assemblé, étagère posée entre les deux joues sans assemblage : une ligne « Non tenue » (Étagère) qui porte ses deux contacts sans assemblage, chacun avec « Coller ». Sans aucun assemblage dans le document, chaque pièce hors du groupe principal est « non tenue » avec ses contacts. |
| V4 | Faces jointives à 1e-7 mm près, ou contact sur une arête : rien de signalé. |
| V5 | Pieds, coulisses, tourillons et solides d'autres ateliers ignorés (Q4, Q6). |
| V6 | Répétition de 4 étagères sans assemblage : une ligne « et 3 copies » (paires comme lignes « Non tenue » et « Dans le vide ») ; le résumé compte les occurrences (4). 500 pièces en copies : moins de lignes, mais 499 occurrences non tenues. |
| V7 | Mise en évidence retirée à la fermeture du tableau ou du document, ou au changement de document actif ; aucun objet ajouté, aucune entrée d'annulation (sauf les actions qui créent un assemblage). |
| V8 | 500 pièces : vérification < 2 s (intégration, mesurée en CI à titre indicatif). |
| V10 | Étagère à 3 mm de la joue, sans autre contact : « Pièce dans le vide », à 3 mm de « Joue gauche », « Rapprocher… » proposé. |
| V11 | Tiroir de 4 pièces assemblées entre elles, posé dans le caisson sans coulisse ni assemblage : une ligne « non tenue » pour le groupe ; avec des coulisses : rien. |
| V12 | Deux meubles séparés dans le document : chacun a son groupe principal, aucun n'est « dans le vide ». |
| V13 | Assemblage défait sur un contact : « Non tenue » avec « Réparer les assemblages ». Assemblage défait sur des pièces qui se chevauchent : une seule ligne « Collision malgré un assemblage » (à réparer), pas de « Non tenue » en plus. |
| V14 | Case « Uniquement la sélection » : cochée avec une sélection, décochée sans ; la changer refait la vérification sur la sélection ou le document. Plus de 5 000 pièces sans sélection : refus traduit qui invite à choisir une sélection. |
| V9 | Tableau ouvert : aucune commande grisée ; deux documents vérifiés gardent chacun leur rapport, affiché selon le document actif (ADR 0082). |
