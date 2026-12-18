# ADR 0046 — Panneau « Structure » : arbre simplifié pour les débutants

- Statut : **accepté** (jv, 2026-11-10 : panneau séparé retenu, « go » pour le développement)
- Date : 2026-11-10
- ADR liés : [0007 — Compatibilité avec les autres ateliers](0007-compatibilite-avec-les-autres-ateliers.md),
  [0008 — Ensemble, objet de cotes](0008-ensemble-objet-de-cotes.md),
  [0038 — Ensemble à la souris](0038-ensemble-a-la-souris.md) (Std Part par ensemble),
  [0037 — Sous-ensemble depuis des membres](0037-sous-ensemble-depuis-des-membres.md),
  [0043 — Répétition, objet de cotes et copies liées](0043-repetition-objet-de-cotes-et-copies-liees.md),
  [0044 — Répétition d'ensembles et liaisons des copies](0044-repetition-d-ensembles-et-liaisons-des-copies.md)

## Contexte

L'arbre de FreeCAD est trop chargé pour un débutant. Sur deux caissons répétés ×3, jv voit plus
de 100 lignes une fois tout déplié : Ensemble > Std Part > pièces usinées (brute en enfant), huit
assemblages à plat par caisson, une Origine par ensemble, des copies de répétition qui sont des
Std Part complets, un objet « Répétition » à la racine, un tableur par liste de débit. Les noms
(« (usinée) », « (Std Part) », « Caisson001 ») sont techniques.

## Options étudiées

1. **Masquer et regrouper dans l'arbre natif** (`ShowInTree`, `claimChildren`, dossier
   « Assemblages »). Prototype sur FreeCAD 1.1.4 (2026-11-09) : faisable, mais l'Ensemble et le
   Std Part ne se fusionnent à l'écran que si les **deux** réglages sont combinés, et il reste
   quatre défauts : supprimer l'Ensemble laisse ses objets à la racine ; le Std Part masqué
   réapparaît après un double-clic ou une copie ; le glisser-déposer est refusé par FreeCAD dans un
   groupe réclamé ; les copies de répétition doivent être masquées à leur tour. Elle ajoute aussi
   un objet-dossier au document. Rejetée.
2. **Fusionner Ensemble et Std Part en un objet** : ramène la référence cyclique de l'ADR 0008
   (un conteneur dépend de ses enfants, qui lisent ses cotes). Rejetée.
3. **Panneau « Structure » séparé**, à côté de l'arbre natif. **Retenue.**

## Décision

1. Un **panneau ancré** (dock Qt) « Structure », ouvert par une commande de l'atelier, montre
   l'arbre simplifié du document actif. L'arbre natif de FreeCAD n'est **ni modifié ni masqué** :
   le mode « expert » est simplement l'arbre natif, toujours présent.
2. **Contenu** (lecture seule du document, aucun objet créé) :
   - un nœud par **Ensemble** (le Std Part de l'atelier et son Origine ne sont pas montrés ;
     un sous-ensemble est un nœud enfant) ;
   - sous chaque ensemble, ses **pièces** (la brute et la pièce usinée forment une seule ligne) ;
   - un nœud replié **« Assemblages (N) »** (assemblages taillés dans le bois et Distances) et un
     nœud replié **« Quincaillerie (N) »** (objets du commerce : voir « Quincaillerie » ci-dessous) ;
   - une répétition (objet `Repeat`, ADR 0043) est une seule ligne **« <nom> ×N »** dépliable en
     ses copies de premier niveau, à la racine ou dans l'ensemble de sa source. Une copie de pièce
     est une ligne ; une copie d'ensemble (ADR 0044 : ensemble complet avec son Std Part, jamais
     montré) est une ligne qui porte son contenu (pièces, assemblages), dont les copies des
     membres (copies « internes » de la même répétition) ; aucune copie n'est montrée une
     seconde fois comme pièce ordinaire (`features/structure_repetitions.py`, lecteur réel) ;
   - la liste de débit est une ligne (son tableur n'apparaît pas) ; les sources des pièces en
     forme (Body, esquisse) ne sont pas montrées.
3. **Synchronisation** : le panneau se met à jour quand le document change (observateur de
   document, regroupé pour ne pas recalculer à chaque propriété) ; sélectionner une ligne
   sélectionne l'objet dans FreeCAD (et la 3D), et inversement (observateur de sélection).
   Double-clic : même panneau de tâche que dans l'arbre natif.
4. **Actions** : menu contextuel (supprimer avec la fenêtre « assemblage lié » existante,
   renommer, ajouter au sous-ensemble) et **glisser-déposer** (voulu par jv) : déposer une pièce
   sur un ensemble l'y range, comme la commande de l'ADR 0037 ; refus expliqué si la pièce porte
   un assemblage vers l'extérieur (ADR 0026). Toute action passe par l'api de l'atelier, avec une
   transaction. Depuis l'[ADR 0075](0075-ensemble-supprime-avec-ses-pieces.md), « Supprimer »
   sur un ensemble le supprime avec toutes ses pièces, sans fenêtre, en une transaction.
5. **Vocabulaire** : le panneau utilise les mots du débutant (« pièce », « assemblage », « ×3 »),
   sans « (usinée) » ni « Std Part ». Les noms internes et les libellés de l'arbre natif ne
   changent pas ici ; leur revue est un lot suivant (jv : « on changera les noms plus tard »).
6. **Aucune donnée ajoutée au document** : le panneau ne crée ni objet, ni propriété, ni dossier.
   Un fichier s'ouvre identique avec ou sans l'atelier.

## Compatibilité avec les autres addons

Aucun objet de FreeCAD n'est masqué, réclamé ou modifié : les Std Part, `App::Link`, Assembly,
TechDraw et l'export STEP voient le document tel quel (ADR 0007). Le panneau ne montre que les
objets de l'atelier ; les objets des autres ateliers apparaissent sous « Autres objets » (replié)
ou ne sont pas montrés, au choix du lot 1.

## Conséquences

- Un composant d'interface à maintenir (rafraîchissement, sélection), dans `gui/`. **Le cœur et
  `features/` ont changé aussi** (la première version de cet ADR disait le contraire) :
  - `add_members(…, move=True)` : des objets déjà membres d'un autre ensemble en sortent
    (`detach_members(…, keep_properties=True)` puis `leave`, ADR 0038) et entrent dans le nouvel
    ensemble par `adopt` ; `build_furniture` fait de même pour un sous-ensemble créé depuis des
    membres (ADR 0037) ;
  - `detach_members(objects, keep_properties=False)` et `remove_members(…, keep_properties=…)` :
    l'option garde les propriétés de membre (voir « État d'orphelin ») ;
  - le contrôle de conteneur d'un membre qui change d'ensemble compare les conteneurs hors Std
    Parts d'ensemble (`outer_container`) ;
  - `check_assembled` suit le critère pur `core/assembly_scope` (voir ci-dessous) ;
  - `features/furniture_resize.py` (contrôle puis écriture des cotes d'un ensemble) est celui de
    l'ADR 0038 ; `furniture_children` (enfants d'un ensemble dans l'arbre) a quitté le
    ViewProvider pour `features/furniture_view.py`, car le panneau et l'arbre natif le partagent ;
  - `api.rename(obj, name)` : « Renommer » du panneau passe par l'api (contrôle
    `decide_rename`, `ValueError` traduite, brute d'une pièce usinée), comme toute écriture.
- **Assemblage vers l'extérieur et « parent le plus proche »** (décision de jv ; critère unique,
  `core/assembly_scope`, partagé par `decide_drop`, `decide_create` et l'api `add_members` /
  `build_furniture`). FreeCAD range toute la fermeture de liens d'une pièce dans le Std Part
  d'arrivée (essai de l'ADR 0038, confirmé par la CI) : deux pièces assemblées doivent donc être
  dans le même ensemble (ou toutes deux hors de tout ensemble). Au lieu de refuser, quand
  l'endroit demandé séparerait un assemblage, la pièce P (avec les pièces qui lui sont assemblées
  parmi celles qu'on déplace) va à l'endroit cohérent le plus proche, et le panneau dit où elle est
  allée :
  - P assemblée à Q, Q dans A, P déposée sur un sous-ensemble S de A : P **reste dans A**, avec Q ;
    rien n'est rangé dans S et le message l'explique ;
  - P et Q (et toutes les pièces liées entre elles) déposées ensemble sur S : elles vont toutes dans
    S, sans message ;
  - P déposée sur A alors que Q est dans un sous-ensemble S de A : P va dans **S**, comme Q ;
  - P assemblée à Q hors de tout ensemble : P reste (ou passe) hors ensemble avec Q ;
  - création d'un sous-ensemble avec P seule, assemblée à Q dans A : rien à créer, P reste dans A
    (refus expliqué) ; avec d'autres pièces libres de tout assemblage, le sous-ensemble ne reçoit
    qu'elles et P reste dans A (avertissement) ; P et Q choisies ensemble forment le sous-ensemble ;
  - **refus** seulement s'il n'existe aucun rangement cohérent : l'autre pièce est dans une autre
    branche (autre ensemble de plus haut niveau) ou deux exigences se contredisent.
  Règle : l'endroit cohérent est l'ensemble de la pièce qui reste, s'il est dans la même branche
  que l'endroit demandé (un ensemble commun existe). Une pièce assemblée à une pièce hors ensemble
  est rangée avec elle par l'api (avertissement, ADR 0038) ; le panneau, lui, la laisse hors
  ensemble.
- **État d'orphelin.** FreeCAD 1.1.3 ne rétablit pas, à Ctrl+Z, une propriété dynamique retirée
  puis recréée dans la même transaction. Changer d'ensemble, sortir et créer un sous-ensemble ne
  retirent donc plus les propriétés de membre : seuls le lien `Furniture` (remis à zéro) et les
  liaisons sont retirés. Une pièce sortie par le panneau garde ses propriétés de membre
  (`PositionMode`, `Fixed…`, `Locked`, `FurnitureBindings` vide) sans ensemble ; c'est l'état
  qu'a déjà une pièce dont l'ensemble est supprimé. Il est inoffensif (`furniture_of` rend
  `None`, la pièce est « hors ensemble » partout), `add_to_furniture` et `make_furniture`
  réécrivent ces propriétés à l'entrée suivante, et le fichier s'enregistre et se rouvre à
  l'identique. La commande native « Retirer de l'ensemble » est alignée sur le panneau
  (`keep_properties=True`) : un seul comportement, sans nettoyage à la réouverture. Seule la
  suppression d'un ensemble (`remove_members` sans option) retire encore les propriétés.
- Les quatre défauts du prototype disparaissent : plus de masquage à réappliquer, la suppression
  d'un ensemble ne dépend plus de l'affichage, le glisser-déposer est du code de l'atelier.
- Compatible avec ADR 0008 (l'Ensemble n'est toujours pas un conteneur) et ADR 0038 : le Std Part
  et son Origine ne sont jamais des lignes du panneau, ni « Autres objets », ni ensemble.
- Qt : `gui/` n'importe que `from PySide import …` (ADR 0023, Qt 5 compatible) ; l'existence de
  l'arbre Qt se suit par son signal `destroyed`, pas par `shiboken` (un test l'interdit).
- **Icônes et ouverture par défaut.** Chaque ligne porte l'icône de son genre
  (`core/structure_icons`, icônes de l'atelier réutilisées ; « Répétition » et « Autre objet »
  ajoutées au générateur) ; un fichier absent donne une ligne sans icône. Le panneau s'ouvre seul à
  l'activation de l'atelier, en onglet avec la vue combinée et sans prendre le premier plan, tant
  que l'utilisateur ne l'a pas fermé (réglage `StructureClosedByUser` des préférences de l'atelier,
  pas dans le document) ; la commande et l'ouverture par défaut partagent `show_panel`.
- **Complétude** (correctif). Tout objet de l'atelier apparaît exactement une fois dans le panneau.
  Les assemblages, quincaillerie (pieds, coulisses, LR32, tenons…) et Distances qu'aucun ensemble
  ne range (pièce hors ensemble, pièces d'ensembles sans ensemble commun) forment un nœud replié
  « Assemblages (N) » à la racine (`StructureSource.loose_joints`) ; tout objet de l'atelier encore
  invisible va sous « Autres objets de l'atelier (N) » (`StructureExtras.workshop_objects`) plutôt
  que d'être perdu. Mêmes actions et icônes que sous un ensemble.
- **Quincaillerie** (demande de jv, ADR 0033). Sont de la quincaillerie les objets du commerce
  posés entre les pièces : pieds, coulisses, taquets LR32 (`core/structure_hardware.HARDWARE_KINDS`).
  Tourillons, faux tenons et biscuits, bien posés depuis le catalogue de l'ADR 0033, restent sous
  « Assemblages » avec le tenon-mortaise, la rainure-languette, la feuillure, le mi-bois, la queue
  d'aronde, l'onglet et les Distances (jv, 2026-11-11 : « je préfère dans assemblage »). Genres de
  ligne `HARDWARE` et `HARDWARE_ITEM`, mêmes actions que `JOINT` ; sous un ensemble comme à la
  racine pour les objets libres.
- **Icônes par type.** `StructureNode.subtype` (valeur de `JointKind`, « distance », « shaped »)
  choisit l'icône (`core/structure_icons.ICON_BY_SUBTYPE`) : chaque assemblage a l'icône de sa
  commande, la Distance et la pièce en forme celles de leur objet. Seule « Quincaillerie »
  (`Menuiserie_Hardware.svg`) a été ajoutée au générateur ; un type inconnu retombe sur l'icône du
  genre, un fichier absent sur l'absence d'icône.
- L'arbre natif reste complet : le débutant peut le voir à côté ; on peut proposer d'ouvrir le
  panneau en onglet de la vue combinée.

## Panneau lié à l'atelier actif (audit du 2026-12-06, J1 et S10 ; décision de jv : masquer)

Le dock n'est pas permanent : il suit l'atelier actif, conformément à l'ADR 0007 § 3 (« pas d'observateur
global permanent (`App`/`Gui`) hors de la durée d'une opération de l'atelier, et toujours retiré
ensuite »). L'exception « observateurs posés tant que le panneau
est visible » reste vraie, mais le panneau n'est plus visible hors de l'atelier.

- **`Deactivated`** (hook `_hooks`, `structure_panel.suspend`) : le dock est **masqué** sans appeler
  `remember_closed` (ce n'est pas l'utilisateur qui le ferme) et ses observateurs App, Gui et
  `Gui.Selection` sont retirés explicitement (`StructureSync.detach`, dans un `finally` : le retrait
  est tenté même si le masquage échoue ; `visibilityChanged` les retirerait déjà, mais le retrait
  ne dépend pas d'un signal). Le dock est noté « suspendu » (propriété Qt `menuiserieSuspended`)
  s'il n'était pas fermé par l'utilisateur.
- **`Activated`** (`structure_panel.resume`, `core/structure_autostart.should_resume`) : un dock
  suspendu est rouvert sans prendre le premier plan (observateurs reposés par `show_panel`), sauf si
  l'utilisateur l'a fermé depuis (réglage `StructureClosedByUser`). Un dock fermé par l'utilisateur
  (croix, qui mémorise le choix) reste fermé après un aller-retour d'atelier. À la première
  activation, `open_by_default` crée le dock comme avant.
- Chaque crochet est tenté même si un autre échoue (`_attempt_all`).
- Tests : `tests/unit/test_structure_atelier_actif.py`, vérification `verifier_structure_atelier_actif`
  (`tests/gui`) et scénario QTest `scenario_dock_structure_atelier` (Part activé : dock masqué,
  observateurs retirés ; retour : dock rouvert ; dock fermé par l'utilisateur : reste fermé).

## Sélection et tâche en cours

Demande de jv : cliquer une ligne rend l'objet transparent « comme en cas de modification, mais
d'une autre couleur » ; double-cliquer une autre ligne pendant une tâche règle d'abord la tâche.

- **Deux calques d'affichage indépendants** (`core/display_layers`, `gui/display_layers`). La
  transparence de la tâche en cours (« édition », 60 %, couleur d'origine, ADR 0011) et celle de la
  ligne sélectionnée (« sélection », 50 %, teinte bleu clair `SELECTION_TINT`, le bois n'étant
  jamais bleu) sont deux calques d'une même pile par objet. L'état d'origine (transparence et
  couleur diffuse) est retenu **une fois**, au premier calque posé, et n'est rendu qu'au retrait du
  dernier : aucun calque ne restaure ni n'écrase l'autre. Si l'objet porte les deux, l'édition
  l'emporte visuellement (priorité). `PartsPreview` (édition) passe par le même gestionnaire
  (`DISPLAY`, cache explicite et réinitialisable). Une propriété modifiée par un tiers pendant un
  calque devient la nouvelle origine, jamais écrasée par l'ancienne valeur.
- **Étendue** (`core/structure_highlight`, `features/highlight_targets`) : une pièce, ses
  objets affichés (la pièce usinée à la place de sa brute) ; un ensemble, toutes ses pièces et
  celles de ses sous-ensembles ; un assemblage ou une quincaillerie, ses deux pièces. Les nœuds
  repliés, la liste de débit et les objets d'autres ateliers ne mettent rien en évidence.
  Seul le choix d'une ligne par l'utilisateur rend transparent : une sélection faite dans l'arbre natif ou la 3D ne change aucun affichage, et reprise par le panneau elle retire la transparence du choix précédent.
- **Sorties.** Les propriétés du ViewObject sont enregistrées dans le fichier et dans la
  transaction ouverte (revue finale) :
  (1) le calque d'édition est posé à l'ouverture du panneau, la transaction d'une modification
  (encore vide à cet instant seulement) étant refermée puis rouverte : « OK » sans changement ne
  laisse aucune entrée d'annulation ; la transaction n'est **jamais** abandonnée ailleurs (rien ne
  dit alors qu'elle est vide) ;
  (2) le calque de **sélection** n'est **plus différé** pendant une tâche de l'atelier (régression
  de la revue finale, #208 : la ligne choisie pendant une tâche n'apparaissait qu'à sa fermeture,
  alors que la pièce éditée garde sa transparence d'édition **et** la ligne la sienne, les deux
  simultanément). Il est écrit **tout de suite** dans la transaction du panneau (visible pendant la
  tâche), puis **retiré avant que le panneau valide ou abandonne sa transaction**
  (`DisplayLayers.withdraw`, appelé par `_finish` et par la fermeture forcée) : l'origine y est
  restaurée, donc la valeur enregistrée dans la transaction est l'origine et ni Ctrl+Y ni le
  fichier ne rejouent de teinte (défaut M1). La demande est alors rejouée par `flush`, transaction
  close, si la ligne est toujours choisie. Choix par rapport à une surcharge de scène Coin : on
  garde un seul chemin d'écriture testé (même mécanique que l'édition, mêmes garanties à
  l'enregistrement, aucun nœud Coin à tenir à jour ni à détruire, source de SIGSEGV connus), au prix
  de l'écriture transitoire dans la transaction. Seul le calque **écrit pendant la tâche** est retiré
  ainsi ; un calque posé **avant** elle n'est pas écrit dans la transaction, donc son retrait
  (désélection pendant la tâche) attend la fin de celle-ci (jamais enregistré). Une modification
  que rien n'a changée (`has_changes` faux) dont la transaction a reçu un calque est abandonnée au
  lieu d'être validée : « OK » ne laisse aucune entrée d'annulation vide. **Rejeu par Ctrl+Z / Ctrl+Y** : FreeCAD rejoue, pour toute propriété touchée dans une transaction, la valeur du moment (mesuré en CI) ; les objets écrits dans la transaction sont donc mémorisés (`_tainted`) et, après chaque annulation ou rétablissement (`slotUndoDocument`, `slotRedoDocument`, observateur gardé tant qu'ils existent), le calque voulu (ou l'origine) est réécrit hors transaction. La pose finale du calque se fait après le recalcul de fermeture, qui peut rétablir la couleur d'une pièce usinée. Dans une transaction que
  l'atelier ne maîtrise pas (tâche d'un autre atelier, commande ; `gui/task_panels/active` ne
  désigne aucun panneau), la demande reste mémorisée et jouée à la fin (`deferrable`) ;
  (3) l'origine est rendue avant tout enregistrement du document (`slotStartSaveDocument`, chaque
  objet isolément : une erreur est écrite dans le rapport sans interrompre les autres) et les
  calques reposés après (`slotFinishSaveDocument`) ; si l'enregistrement échoue, la demande
  suivante réécrit le calque (`_already_shown` exige l'écriture faite) ;
  (4) objet supprimé : son origine lui est rendue avant l'oubli (la transaction de suppression garde
  son ViewObject, Ctrl+Z ne le recrée pas teinté) ; document fermé : calque oublié ;
  (5) calque de sélection retiré à la désélection, au masquage ou à la destruction du panneau ;
  calque d'édition à toute fermeture de la tâche. L'observateur de document n'existe que tant
  qu'un calque existe (ADR 0007), son retrait est différé hors de la notification en cours.
  **Limite connue** : les fichiers de récupération automatique de FreeCAD ne passent pas par
  `slotStartSaveDocument` ; une récupération après plantage peut contenir la teinte de la ligne
  choisie à cet instant (un calque ne survit pas à la fermeture normale).
  **Exception documentée** : `gui/view_providers/wood_part.py` dit que le ViewProvider écrit la
  couleur diffuse ; `gui/display_layers` en est l'unique autre écrivain, et toujours temporaire.
- **Déplacer et tourner à la souris** depuis une ligne : les flèches et anneaux (ADR 0038, #65,
  #117) suivent `Gui.Selection` par un observateur ; le panneau écrit dans cette sélection, ils
  s'activent donc déjà comme pour une sélection faite en 3D, avec les mêmes conditions (un seul
  objet sélectionné, aucune tâche ouverte). Aucun branchement n'a été nécessaire ; le calque de
  sélection est un affichage sans lien avec leurs nœuds Coin ni leurs transactions. Contrôlé par
  `tests/gui/verifications_structure_selection.py`.
- **Double-clic pendant une tâche** (`core/task_switch`, `gui/structure_switch`). Le panneau de
  l'atelier ouvert s'inscrit dans `gui/task_panels/active` (FreeCAD ne rend pas le panneau Python) :
  une tâche non inscrite est d'un autre atelier et le double-clic est refusé avec un message. Sinon :
  sans modification, la tâche est fermée comme « Annuler » (rien n'est écrit) puis la pièce s'ouvre ;
  avec des modifications, une boîte (texte brut) propose « Appliquer les modifications » (« OK » de la
  tâche, puis la pièce), « Annuler les modifications » (« Annuler » de la tâche : rien n'est
  conservé, aucune entrée d'annulation, puis la pièce) ou « Poursuivre la tâche en cours » (Échap et
  fermeture de la boîte valent ce bouton : on reste sur la tâche). Une tâche de création est toujours
  traitée comme modifiée (« Annuler » supprimerait l'objet). Si « OK » est refusé (erreur à
  corriger), on reste sur la tâche.
- **Détecter « modifié ».** FreeCAD n'indique pas si la transaction ouverte est vide. Le panneau
  prend à son ouverture une photo des propriétés saisies de tous les objets (`features/document_snapshot`,
  filtre pur `core/document_state` : ni `Output`, ni `Transient`, ni forme, ni proxy, ni visibilité ; « lecture seule » est un simple mode d'éditeur et des panneaux écrivent de telles propriétés, par exemple « Inverser » sur HostPart et GuestPart)
  et la compare au seul double-clic (jamais à un clic de ligne) : lecture seule, la transaction et Ctrl+Z ne sont pas touchés, un
  recalcul n'est pas une modification.

## Usinages sous leur pièce (demande de jv du 2026-12-18)

Les usinages (perçages, découpes, empreintes : objets `PartMachining`, ADR 0083) sont rangés
sous la ligne de leur pièce, comme dans l'arbre natif, au lieu d'aller sous « Autres objets de
l'atelier ». La ligne de la pièce (ou de la copie de répétition qui les porte) est alors
**repliée**, pour garder l'arbre court. Chaque usinage a l'icône de sa commande (Percer,
Découper, Empreinte). Une ligne d'usinage ne se glisse pas et ne reçoit pas de dépôt ; elle se
sélectionne, s'ouvre (double-clic : son panneau) et se supprime comme dans l'arbre natif. Sa
sélection ne met rien en évidence dans la vue : l'usinage n'a pas de forme propre (la ligne de la
pièce montre la pièce usinée).

Seuls les usinages de l'atelier appartenant au document sont lus dans `Machinings`, une fois
chacun : un fichier abîmé (objet supprimé, d'un autre atelier, homonyme d'un autre document) ne
range rien de plus sous la pièce et ne fait pas échouer l'arbre (revue sécurité du 2026-12-18).

## Lots proposés

1. Panneau « Structure » en lecture seule (ensembles, pièces, « Assemblages (N) ») et commande
   d'ouverture.
2. Rafraîchissement et sélection synchronisés avec FreeCAD (arbre natif, 3D), double-clic.
3. Menu contextuel et glisser-déposer.
4. Répétition (« ×N »), liste de débit, objets d'autres ateliers. **Lot complet** : la ligne
   « <nom> ×N » et ses copies lisent l'objet Répétition de l'ADR 0043 ; double-clic sur la
   répétition ou une copie = « Modifier la répétition » (pièce ou ensemble copie) ; menu : Modifier
   la répétition, Renommer (la répétition aussi), Dissocier la copie (`api.dissociate`, une
   transaction ; « Dissocier la répétition » depuis l'ADR 0067), Supprimer ; une copie ou une répétition ne se glisse pas, ne se range pas et ne
   reçoit aucun dépôt ; sélectionner la répétition met toutes ses copies en transparence (calque de
   sélection ; une copie d'ensemble : toutes ses pièces) ; icône `Menuiserie_Repeat.svg`.
5. Noms et vocabulaire (arbre natif compris), à décider avec jv.
