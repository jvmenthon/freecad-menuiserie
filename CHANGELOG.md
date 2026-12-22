# Changelog

Format : [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/), versions
[SemVer](https://semver.org/lang/fr/).

## [Non publié]

### Modifié

- Usinages, **cadenas des cotes calculées** (issue #317, demande de jv du 2026-12-22) : l'étiquette grise porte un cadenas fermé, et le panneau un bouton cadenas grisé ; un clic ne change rien, la cote redevient libre dès qu'une autre cote de l'axe est libérée. Au survol, une infobulle donne la valeur, l'égalité par les cotes fixées et la piste « Libérez une autre cote… ». Spécification § 3.2, ADR 0088.
- Usinages, **panneau et étiquettes cohérents** (issue #317, retour de jv du 2026-12-20 à 21 h 13 : « il faut que les étiquettes et panneaux soient cohérents ») : le champ de position de chaque axe montre la cote de l'étiquette définie de la vue 3D (du bord de la pièce au bord de la forme du côté de « Du début » ou « De la fin » ; au centre si « Coter depuis le centre » est cochée ; « Milieu » : distance du centre de la forme au milieu de la face), au même arrondi. Taper dans le champ (mm, %, fraction) est taper sur l'étiquette : même point posé, même expression relative, mêmes cotes fixées, mêmes refus ; une position tapée dans le panneau garde donc son bord (limite levée). Changer la liste « Du début / Milieu / De la fin » choisit l'étiquette définie sans déplacer la forme ; la case change en même temps étiquettes et champs ; le cadenas du champ est celui de l'étiquette. Source unique : la boîte de la forme (`core/machining/panel_position.py`). Spécification § 3.6, § 6 point 10.
- Usinages, cadenas des cotes (issue #317, maquette C choisie par jv le 2026-12-18) : le cadenas blanc est dans la partie colorée de l'étiquette ; fermé pour une cote fixée, **ouvert et estompé** pour une cote libre, fermé et inactif pour une cote calculée. Un clic sur le cadenas ouvert fixe la cote à sa valeur actuelle sans la retaper (transaction annulable) ; même bouton ouvert ou fermé à droite du champ du panneau. Spécification § 3.2, ADR 0088.
- Usinages, **jamais surcontraint** (issue #317, règle de jv du 2026-12-18) : sur chaque axe de la face (début, fin, taille de la forme), au plus deux cotes sont fixées depuis le bord (une seule des deux positions depuis le centre et pour un perçage) ; la troisième est calculée (grise, cadenas inactif) et suit la pièce. Début et fin fixés : la taille est une expression native sur la brute, retirée à la libération. Fixer une troisième cote est refusé avec un message façon contrainte redondante du Sketcher. Spécification § 3.5, ADR 0088.

- Usinages, **poignées de côté** (issue #317, retour de jv du 2026-12-20 à 11 h 36) : « si la cote de positionnement est fixée mais pas la taille, je dois pouvoir modifier la taille à la souris ou la cote opposée ». Un côté n'est plus grisé dès que la taille **ou** la position de son axe est fixée, mais seulement si le tirer changerait forcément une cote fixée : début fixé, taille et fin libres, tirer la fin (ou taper sa cote) change la taille, le début reste ; depuis le centre, centre fixé et taille libre, la taille change symétriquement autour du centre ; taille fixée : côtés grisés, la forme glisse. Les cotes fixées ne bougent jamais. Décision pure dans `core/machining/axis_rule.py` (`AxisRule.pull`, `can_slide`), infobulle des poignées grisées précisée. Spécification § 3.5 et § 6, ADR 0088.

### Corrigé

- Usinages, forme tournée (issue #317, retour de jv du 2026-12-18) : les cotes de **longueur et de largeur** de la forme ne disparaissent plus quand elle est tournée. Elles mesurent la forme avant rotation (`ShapeLength`, `ShapeWidth`), le long de ses côtés tournés (lignes parallèles, écartées comme avant, traits de rappel jusqu'aux bouts du côté), et se cliquent et se tapent ; une part (« 1/3 », « 50 % ») aussi. Pas de poignée de côté sur une forme tournée. Spécification § 3.4.
- Usinages, cotes de la vue 3D (issue #317, retour de jv du 2026-12-18) : **une cote de position tapée sur un bord garde ce bord**. Depuis le bord, le bord de la forme du côté de l'étiquette devient le point posé (`ShapeAnchor` `u-`, `u+`, `v-`, `v+` ou coin) et le décalage stocké est la valeur tapée ; depuis le centre, l'axe repasse au centre. Un changement de taille (panneau, souris, propriété) garde donc le bord, l'expression d'une cote relative n'a plus de constante (`Part.Length * 1 / 3`), tirer le côté opposé au bord fixé ne le déplace pas ; la poignée de déplacement et les cotes depuis le centre suivent le centre de la boîte. Perçage, forme tournée et origine décalée : décalage d'avant. Spécification § 2.5, ADR 0088.
- Faux tenons et biscuits : un décalage d'épaisseur qui laisse moins de 2 mm de matière d'un côté de la mortaise est refusé par « Décalage de … mm trop grand », avec le décalage maximal dans chaque sens ; le message « Pièces trop minces » ne vient plus que si la mortaise ne tient pas même centrée (audit des tests des assemblages, 2026-12-21).
- Tourillons, faux tenons et biscuits : une distance au bord saisie plus grande que la moitié du contact est refusée avec le maximum (« Distance au bord de 200 mm trop grande pour un contact de 300 mm : 150 mm au plus ») ; avant, un seul tourillon était mis au milieu sans rien dire. La distance saisie est un minimum : un tourillon seul au milieu qui la respecte reste accepté ; la distance automatique des tourillons est bornée à la moitié du contact, si bien que la valeur affichée, recopiée quand « Auto » est décoché, reste acceptée. Un document existant dont la distance saisie est trop grande affiche son assemblage comme défait, avec ce message. Gabarits « Caisson » et « Fermer le caisson » à tourillons très peu profonds (par exemple 40 mm avec un fond de 17 mm, ou moins de 32 mm en 18 mm d'épaisseur) : la distance au bord qu'ils posent (2 Ø, et au moins fond + 1 Ø pour rester devant le fond) dépasse la moitié du contact ; l'assemblage est désormais refusé au lieu d'un tourillon seul au milieu, posé sans rien dire, qui pouvait entamer la feuillure du fond.
- Queue d'aronde et tourillons en biais : les refus « une queue ne laisse aucune matière » et « Un tourillon sortirait de la face » donnent l'angle des pièces et conseillent de redresser la pièce (pas pour une pièce d'aplomb seulement pivotée sur la face, dont le message reste sans angle) ; la limite réelle dépend des proportions des pièces et arrive souvent avant la borne de 70°. Le test de la borne de 70° de la queue d'aronde, dont les pièces se chevauchaient à tout angle, est remplacé par un test sur des pièces bien posées.
- Mi-bois entre pièces en biais : deux pièces qui se croisent à plus de 70° de l'équerre (moins de 20° l'une de l'autre) sont refusées avec un message qui donne l'écart et la borne, comme l'onglet (spécification S1, précisée : la borne est vérifiée par chaque assemblage) ; elles étaient acceptées sans borne (trouvé par l'audit des tests des assemblages).
- Liste de débit : un perçage LR32 sans tablette (aucun taquet) ne donne plus l'avertissement « Entrée de débit invalide : quantité = 0 » ; un assemblage qui n'apporte aucune pièce n'a pas de ligne de fourniture (trouvé par l'audit des tests des assemblages).
- Textures du bois perdues sous FreeCAD 26.3 quand une face est survolée ou sélectionnée (toute la pièce devenait unie) : FreeCAD 26.3 coupe alors l'unité de texture 0 de la forme ; la texture de l'atelier passe sur l'unité 1 (ADR 0086). La face survolée ou sélectionnée est teintée de la couleur de surbrillance, texture visible. Projection posée aussi sur l'unité 0 (sinon Coin plante au clic et en transparence). Pièce texturée sélectionnée entière (arbre, commande) : voile de la couleur de sélection sur le bois, transparent à 60 % comme une pièce en édition (une face sélectionnée seule garde le rendu de FreeCAD), arêtes gardées en trait noir. Scénario QTest `scenario_textures_selection` qui mesure le rendu.
- Pièce de bois créée contre une face à arête biaise (pièce dessinée non rectangulaire) : le repère de la face, calé sur son rectangle englobant en biais, est redressé sur les axes de la pièce qui la porte. La pièce se dresse contre la face le long de l'arête la plus proche du clic, au lieu de partir à plat, en biais et hors de la face, réduite à 0,1 mm.
- Taille initiale d'une nouvelle pièce : une pièce déjà chevauchée au départ (montant au même endroit) n'empêche plus l'arrêt à la planche suivante ; la longueur s'arrête à l'intersection au lieu de garder sa valeur par défaut. Pour une pièce posée perpendiculairement à une face, seule la longueur est limitée : la largeur reste la longueur du chant suivi.

### Modifié

- « Réparer les assemblages » (ADR 0074 amendé, spécification U16) : une pièce en bois assemblée dont seul un bout libre a bougé n'ouvre plus un panneau vide ; elle est compensée et sa référence recalée sans panneau, en une entrée d'annulation. Si ce recalage rend un assemblage impossible (tourillons sur un bout raccourci), rien n'est écrit et le panneau s'ouvre avec le conflit et sa solution.
- Scénario QTest `scenario_piece_depuis_un_corps` (test_4) stabilisé : le panneau vide ci-dessus s'ouvrait par minuterie pendant l'étape suivante ; le scénario attend le contrôle à l'étape qui allonge le corps, et `double_cliquer` attend l'ouverture du panneau.
- Forme d'usinage modifiable dans la vue 3D (PR #300) :
  - Mineurs fv1 à fv12 de `docs/corrections-mineures.md` : `explain` partagé (`features/i18n`), `make_shape_tool` à paramètres nommés, alias `Values` exporté par `core.machining` ; cote tapée négative ou non finie refusée avec un message, `from_center` en lecture seule ; caméra tournée une fois par face et un seul rappel par geste ; `FaceHandles` en classe abstraite ; `_shape_editor.py` allégé (`_shape_layout.py`), `edge_finish.py` scindé (`edge_finish_profiles.py`) et sorti de la liste héritée ; infobulle de « Coter depuis le centre » réduite à la cotation, gestes dans l'aide du panneau ; étiquettes de cote bornées à la vue, posées au-delà du bout de leur ligne sans place libre, et cercles des poignées exclus de leur zone de clic ; doublures de tests partagées dans `aides_freecad.py` ; `scale` obligatoire des flèches et traits de cote.
  - Angle tapé hors de ±360° refusé avec un message ; caméra retenue seulement si elle a vraiment tourné ; étiquette sans place libre posée là où elle touche le moins, au-delà du bout de sa ligne à égalité. Étiquette restée sans place libre posée avant les autres, qui glissent sur leur ligne (la cote de largeur ne cache plus la cote du haut d'une forme agrandie, retour de jv du 2026-12-18).
  - Panneau « Structure » : perçages, découpes et empreintes rangés sous leur pièce, ligne repliée, avec l'icône de leur commande (demande de jv du 2026-12-18) ; ils ne vont plus sous « Autres objets de l'atelier ». Une ligne d'usinage ne se glisse pas et ne reçoit pas de dépôt ; son double-clic ouvre son panneau. Revue du 2026-12-18 : usinages d'une copie de répétition sous sa copie ; seuls les usinages de l'atelier du document sont lus dans `Machinings` (fichier abîmé sans effet sur l'arbre) ; re-pose des étiquettes plafonnée (`MAX_RESPREAD`) et essayée pour chaque étiquette sans place ; vérification d'interface de la ligne d'usinage ; ADR 0046 complété. Revue finale : usinage listé par deux pièces montré une seule fois, sous-type d'icône `cutout` explicite, `DRAGGABLE_KINDS` / `NO_DROP_KINDS` sortis dans `core/structure/kinds.py`.
  - Poignées, cotes et flèches projetées avec la matrice relue pendant le rendu de la vue (sonde de l'incrustation, `core/render_frame.py`) : sous Windows, `getPointOnScreen` de FreeCAD 26.3 s'écartait de l'image dessinée.
  - Clics sur les étiquettes de cote, les poignées et les points du contour lus comme le glissement : point de la face sous le curseur (`core/machining/_local_pixels.py`), sans projection vers l'écran ; vérifié sur le PC de jv. Scénario des usinages qui attend la fin de l'animation de la caméra. Conversion apprise du clic retirée (le calcul de `gui/view_pixels.py` donnait le même pixel).

- Découpes et perçages, scénarios QTest des panneaux corrigés : les rappels faibles des panneaux (`weak_callback`) recevaient la valeur du signal Qt (`valueChanged(double)`) et la passaient à des méthodes sans argument (`TypeError` dans la vue rapport, champs Jeu, cotes nommées et décalage sans effet) ; nouvelle `weak_slot` qui l'ignore. Les étapes `test_10` et suivantes des scénarios Usinages et Contour passaient avant `test_1` (ordre alphabétique) : numéros à deux chiffres. La commande Contour entre dans le scénario d'activation.

- Découpes et perçages, empreinte sur la **forme réelle** de la pièce traversante (ADR 0083, jv 2026-12-09) : une pièce en biais, tournée, ronde (cylindre dessiné) ou profilée laisse son empreinte exacte, plus celle de sa boîte d'encombrement (même grief que la feuillure en diagonale de l'ADR 0077). La forme brute de la pièce traversante, posée par les placements globaux, est agrandie du jeu par `makeOffsetShape` (angles vifs, repli jonction « arc », puis boîte agrandie avec avertissement), limitée à la couche en mode profondeur, et retirée par la pièce usinée comme solide FreeCAD déjà calculé (`NativeSolid` de `features/solids.py`, étiqueté ADR 0056 ; non hachable, donc sans cache de forme). « Se touchent encore » se juge sur la forme (`common`), plus sur la boîte. Le calcul pur sur les boîtes reste le repli (`footprint_limits` expose les bornes). Tests unitaires (forme simulée) et d'intégration (pièce tournée de 30° : volume vérifié par `common` ; cylindre : trou rond ; pièce en L dont seule la boîte touche).

- Version minimale : FreeCAD 26.3 (ADR 0084, remplace l'ADR 0023) ; la CI ne teste plus que FreeCAD 26.3 et le code propre à FreeCAD 1.1 est retiré.
- Compatibilité FreeCAD 26.3 (ADR 0082) : un panneau de tâche par document, comme FreeCAD : les commandes ne sont grisées que si un panneau est ouvert dans le document actif, et chaque panneau s'affiche, se ferme et solde sa transaction dans son propre document (module `gui/task_control`, registre des panneaux par document). Scripts de test sans l'atelier : FreeCAD importé en premier (26.3 retire de `__main__` les modules importés avant lui).
- Mineurs de `docs/corrections-mineures.md` (revue de la PR #303) : e11 `guide_container` ne traverse plus qu'un Std Part propre à l'ensemble (un `App::Part` de l'utilisateur reste opaque pour l'aimant) ; p7 l'avertissement de matière manquante d'un assemblage n'est plus répété à chaque recalcul (une fois par pourcentage, mémoire vidée à la fermeture du dernier document) ; c3 une famille de profil inconnue relue d'un fichier est signalée dans la vue rapport avant d'être remplacée par un chanfrein ; c4 demi-rond documenté (quart de rond B = A, une arête à la fois, spécification) et testé ; M5 tenté puis annulé (une pièce sortie de l'ensemble n'était plus reconnue dans les liaisons de ses voisines : suppression et retrait d'ensemble cassés), il reste dans `docs/corrections-mineures.md` ; e12 docstring de `end_furniture_drag` corrigée (« Déverrouiller et appliquer » n'existe que dans le panneau). m8 reste : ticket FreeCAD introuvable.
- Revue de la PR #303 (audit du 2026-12-06), CI (sécurité M1, m3, m4) : le commentaire de `projet.yml` dit la vérité (la protection de `PROJECT_TOKEN` n'est effective que si l'Environment `projet` n'autorise que `main` et si le secret de dépôt est supprimé : réglage à faire par un humain) ; `captures.yml` refuse les noms de capture hors `^[a-z0-9][a-z0-9-]*\.png$` et plus de 50 Mio au total, et documente la perte possible d'une publication en file d'attente.
- Revue de la PR #303 (audit du 2026-12-06), tests (testeur mineurs 1, 2, 3, 4, 6 ; sécurité m1, m2, m8) : `in_transaction` abandonne aussi quand la validation échoue, `FakeDoc` modélise `HasPendingTransaction` ; bornes entières 32 bits du kit en valeurs littérales ; l'ordre des refus de `create_shaped_part` est testé ; le garde des sauts de la CI limite chaque exception à ses fichiers (`ALLOWED_SKIPS`) et ne traite plus un `xfail` comme un saut ; le saut conditionnel de `test_partenaire_membre_d_ensemble` devient une assertion ; le détecteur de `QMessageBox` voit les alias.
- Revue de la PR #303 (audit du 2026-12-06), vocabulaire et doublons (R5, R6, R7, testeur 7 et 8) : `test_glossaire` lit aussi les textes de `translate` / `translated` et interdit « joint » et « nomenclature » (infobulles des mortaises à plat, README, commentaires et docstrings corrigés) ; « Plan de l'ensemble » n'est plus écrit qu'une fois (`drawing_title.TITLE`, repris par la page, la transaction, le panneau et le cartouche). Le garde de `ensure_view_provider` reste local à `gui/` (`gui → _api` serait une dépendance inversée) ; les `if App.GuiUp` devant `attach` de `_api/` évitent aussi les recherches de pièces usinées sans interface, ils restent. Barres d'outils : l'hypothèse sur l'état enregistré est dite non vérifiée et sa recette manuelle est écrite (`docs/recette/barres-d-outils-scenarios-manuels.md`).
- Revue de la PR #303 (audit du 2026-12-06), crochets et caches : les crochets `restored` des proxys sont isolés (un inscrit qui lève ne coupe plus les suivants, l'erreur est consignée ; sécurité m7) ; `hooks.reset_registries` et `hooks.isolated_registries` pour les tests, exception à « pas d'état global » écrite dans l'ADR 0081 et dans le tableau des patterns de `CONTRIBUTING.md` (R2) ; test du nombre d'inscrits par crochet et de l'absence d'inscription sans FreeCAD (testeur M1) ; les caches de formes sont aussi vidés en quittant l'atelier quand aucun document n'est ouvert (sécurité m6) ; citation de l'ADR 0007 corrigée dans l'ADR 0046 (R4).
- Revue de la PR #303 (audit du 2026-12-06), répétition et glissement : une copie par glissement au-delà de 20 000 mm est refusée dans la vue rapport au lieu de lever une `RepeatError` dans la boucle de Qt (R1) ; un document enregistré avant les bornes du pas (0,1 mm) et de la longueur (20 000 mm) est relu sans refus : la valeur utilisée hors bornes est ramenée à la borne avec un avertissement (`stored_params`, `core.repeat.clamp_grid`), donc « décocher Suivre le redimensionnement » ne lève plus (R3, `docs/specs/repetition.md`) ; `DragSession.abort` ne lève plus jamais, quelle que soit l'exception de la restauration, et la consigne dans la vue rapport (testeur M2).
- Doublons et code mort (audit du 2026-12-06, lot E, p5, b2) : `create_shaped_part` ne lit plus la source qu'une fois (`_created`, `_refuse_converted`, mêmes refus dans le même ordre) ; `NoticeKind.NOT_SQUARE` (plus produit depuis AB-d) est retiré avec les lignes de spécification qui la citaient (`Follow.NOT_SQUARE` reste).
- Interface (audit du 2026-12-06, lot E, J5, J7, J10, J11) : l'exception à la saisie en fin de frappe du panneau de la pièce en bois est écrite dans `CONTRIBUTING.md` (ADR 0060) ; le menu contextuel d'une copie liée ouvre « Modifier la répétition » directement (la commande n'existe qu'après l'activation de l'atelier) ; une seule lecture de la scène 3D (`gui/camera.scene_graph`, qui attrape aussi `NameError`) remplace trois copies, dont une sans garde ; la lecture et l'écriture des choix mémorisés (panneau « Structure » fermé, dessin des chants, format de CSV) passent par `features/interface_settings.py` (`gui/structure_preferences.py` supprimé).
- Api et caches (audit du 2026-12-06, lot E, F4, F7) : un seul helper `_api/_views.attach` pose les ViewProviders (interface chargée, `ViewObject` présent, pas de double pose) au lieu de onze copies ; les caches de formes usinées et de plans d'assemblage sont vidés à la fermeture du dernier document (`gui/cache_release.py`, observateur posé à l'activation de l'atelier).
- Graphe d'import de `features/` acyclique (audit du 2026-12-06, lot E, F2, F3, F10, p3, p4, ADR 0081) : les proxys de base (`MaterialProxy`, `Furniture`, `Repeat`, `Distance`, `JointFeature`) appellent un registre de crochets (`features/hooks.py`) où `furniture_hooks`, `repeat_hooks`, `machined_hooks` et `shaped_hooks` inscrivent leurs règles dès l'import de `features/` (aussi en `freecadcmd`) ; plus aucun import différé entre modules de `features/` (`repeat_kind`, `joints/touch`, `picked_furniture`, `wood_material_restore`) ; `onChanged`, `unsetupObject` et la fin de `onDocumentRestored` de `WoodPart` et `ShapedPart` remontés dans `MaterialProxy` ; une erreur inattendue à l'initialisation de la référence du dessin est écrite dans la vue rapport au lieu d'être avalée. Test AST `tests/unit/test_graphe_features.py`.
- Modularité de `core/` (audit du 2026-12-06, lot E, m2 à m9, m11 à m13, J12, e15) : `core/targets.py` (repère, faces, arêtes, sommets, quarts de tour) partagé par `snap`, `distance`, `align`, `magnet`, `shaped` et `furniture` sans dépendre de tout `snap` ; `Box.corners()` remplace sept boucles de coins ; table commune des tolérances `core/tolerances.py` (mêmes valeurs effectives) ; `core/intervals.py` et `count_for` pour le recouvrement d'intervalles et le nombre de tourillons ou mortaises ; chaque type d'assemblage fournit ses lignes de note de plan (`note_lines` de ses valeurs effectives, `core/drawing` ne connaît plus `dovetail`, `dowels` ni `miter`) ; griffes d'aronde `PinSpan` (bords explicites, plus d'égalité entre flottants) ; `Ring` exige une normale unitaire ; `kit/config` borne `max_length` à `MAX_TEXT_LENGTH` et les entiers à 32 bits (`OverflowError` d'écriture devenu `SettingError`) ; `Throttle` déplacé dans `core/throttle.py` ; modules `structure_*` de `core/` regroupés dans `core/structure/` (`core.structure.tree`, `actions`…, sans module de compatibilité) ; docstring de `core/` réécrite ; fixture commune `tests/conftest.py` qui remet `defer_with(None)` ; tests de non-régression de ces points.
- Modularité, code mort (audit du 2026-12-06, lot E, m1, F9, J8, al1) : suppression des fonctions sans appelant de production, de leurs tests et de leurs entrées `__all__` : `face_center` (copiée dans le test d'alignement), `broken_edge_cut`, `faces_covering`, `rank_of`, `report_following`, `follow_params`, `bind_follow`, `copy_expressions`, `with_csv_suffix`, `reload_catalog`, `DisplayLayers.look_of` ; les tests de suivi des répétitions et de leurs expressions passent par les fonctions réellement utilisées. `chosen_values` (scénario QTest d'échange) et `turned_in_place` (référence des tests de rotation) restent.
- Panneau « Structure » lié à l'atelier actif (audit du 2026-12-06, lot F, J1 et S10, ADR 0046 amendé, jv : masquer) : en quittant l'atelier, le dock est masqué sans compter pour une fermeture de l'utilisateur et ses observateurs App, Gui et sélection sont retirés ; au retour, il se rouvre s'il était ouvert et non fermé par l'utilisateur. Finition des chants (mineur c2) : en création, la suppression d'une pièce de la liste la retire de l'aperçu et ferme le panneau s'il n'en reste aucune.
- Corrections CI des lots A à D (audit du 2026-12-06) : la transaction d'une macro n'est plus devinée : `transaction=True` (défaut) ouvre toujours celle de la fonction, `transaction=False` laisse celle de l'appelant (ADR 0079 corrigé), `in_transaction(own=None)` reprend `not doc.HasPendingTransaction` ; une pièce usinée dont l'assemblage est défait dès sa création garde la forme brute de l'hôte (ADR 0077) ; le contrôle des sauts de la CI admet aussi le saut documenté du dessin du PDF ; le job de publication des captures extrait la branche par défaut avec `actions/checkout` (jeton géré par l'action, plus de `::add-mask::`) ; tests d'intégration corrigés (biais, Std Part, ensemble tourné, profils, repères).
- Textes et boîtes de dialogue (audit du 2026-12-06, lot C, ADR 0080, `docs/glossaire.md`) : l'extension ajoutée à un nom saisi (`.csv`, `.pdf`) ne contourne plus la question « Le fichier existe déjà » (export CSV et PDF de la liste de débit, PDF des plans, bouton « Parcourir » du panneau d'export, `completed_target`) ; toutes les boîtes de message passent par la fabrique en texte brut `kit.config.message_box.plain_box` (un libellé de document comme `<b>…</b>` n'est plus lu comme du HTML ; un test interdit `QMessageBox(` ailleurs) et `near_gap` cite les libellés par `quoted_value` ; les motifs de refus du fichier des dimensions et les noms d'arêtes et de faces cités dans les messages sont traduisibles ; deux messages de la vue rapport et une `ValueError` de l'API passent par des gabarits traduits ; le paquet `kit` marque lui-même ses textes (`kit.config.TEXTS`), l'atelier ne les recopie plus ; barres d'outils et menu reçoivent la chaîne source `QT_TRANSLATE_NOOP("Workbench", …)` (FreeCAD les traduit) ; glossaire : « ensemble » remplace « ouvrage » et « meuble » dans les textes (commande « Plan de l'ensemble »), « pièce de bois » (`WoodPart`) et « pièce en bois » (`ShapedPart`) restent deux objets distincts ; icône de la finition des chants renommée `Menuiserie_EdgeFinish.svg`.
- Transactions et bornes (audit du 2026-12-06, lot B, ADR 0079) : gestionnaire unique `features/transactions.py` (`in_transaction`, abandon sur toute `BaseException`, transaction de la macro jamais coupée) qui remplace les sept copies ; retours arrière manuels alignés sur `BaseException`. `make_cut_list`, `number_marks`, `make_overall_drawing`, `make_part_drawings` et `make_exploded_drawing` reçoivent `transaction: bool = True` (comme `make_repeat`). Glissement : Échap ou abandon d'un geste dont la pièce a disparu abandonne toujours la transaction du geste et ne lève plus dans le gestionnaire d'erreur. Panneaux de tâche : la transaction est soldée même si une étape annexe de la fermeture échoue. Panneau « Structure » : `run_in_transaction` s'appuie sur `refusable_transaction`. Répétition : pas et longueur bornés de 0,1 à 20 000 mm (`RepeatError` au lieu d'un `OverflowError` avec 1e-200 et 1e200) ; distance saisie d'une « Distance » bornée de 0 à 20 000 mm ; la copie par glissement exige un déplacement d'au moins 0,1 mm.
- CI et dépôt (audit du 2026-12-06, lot A) : dossier parasite `--help/` supprimé ; `tools/generer_icones.py` et `tools/generer_gabarits.py` passent par `argparse` ; tests d'intégration sans marqueur ou sans `importorskip` avant les imports FreeCAD corrigés (les 8 tests d'assemblage entre Std Part ne tournaient jamais) ; test unitaire qui exige le marqueur et refuse tout fichier suivi dont un composant de chemin commence par « - » ; `timeout-minutes` sur chaque job ; bandit étend sa recherche à `tools` ; bandit et semgrep épinglés dans `.github/securite/` (suivis par Dependabot) ; publication des captures durcie (jeton hors URL, PNG vérifiés, reprise du push, concurrence commune, commentaires d'autres auteurs ignorés) ; Environment `projet` pour `PROJECT_TOKEN` ; couverture unitaire avec `fail_under = 71` ; job d'intégration sur la dernière version de FreeCAD de conda-forge, non bloquant.
- Tests fiables (audit du 2026-12-06, lot D) : les tests d'intégration importent normalement les modules de l'atelier (seuls FreeCAD, Part, Sketcher, TechDraw sont sautés si absents) ; en CI, la variable `MENUISERIE_REFUSER_SKIPS` fait échouer tout test ou module sauté (`tests/integration/controle_skips.py`, sauf le saut documenté de TechDraw) et la couverture de `features/` est rapportée sans seuil ; tests d'intégration de `limit_initial_size`, de la migration des anciens assemblages (liens globaux, `Frames`), de l'avertissement d'un profil sur un assemblage, de Ctrl+Z / Ctrl+Y d'un ensemble et d'un geste, de la réouverture d'un sous-ensemble déplacé ou tourné et d'un sous-sous-ensemble ; vérifications d'interface de Ctrl+Z après un anneau, des anneaux dans un conteneur tourné et de « Annuler » après un geste et une saisie d'angle ; deux tests à double issue rendus déterministes ; noms générés (`WoodPart001`…) lus sur les objets ; garde-fou de couches étendu à `_api` et `api` ; tests aux limites de `MAX_MENU_LABEL`, `MIN_AXIS_SLOPE` et `MAX_OBLIQUE_DEG` ; la fenêtre « Assemblage défait » est testée par son comportement ; QTest consigne la cause d'un glissement raté et refuse les tests sautés ; dossiers temporaires des vérifications d'interface supprimés ; décorateur `defaut_connu` inutilisé retiré.
- Répétition (ADR 0078) : quand sa dernière copie disparaît (supprimée, ou dissociée parce que la pièce d'origine est supprimée), la répétition est supprimée aussi ; dans l'interface, juste après, dans sa propre entrée d'annulation « Supprimer la répétition vide » (FreeCAD supprime sur une liste lue d'avance). Un objet qui la citait est signalé. Réduire le nombre ou changer la grille ne la supprime jamais.
- « Répéter » : à l'ouverture, tant qu'aucune butée n'est choisie, l'aperçu propose une copie parallèle à l'original, à 800 mm (d'une face à la même face), le long de l'axe de son épaisseur ; « OK » la valide telle quelle. La distance se règle dans Préférences > Menuiserie > « Pièces neuves » > « Distance d'une copie » (`RepeatCopyDistance`). Le premier clic dans la vue 3D reste le choix de la butée et remplace la copie proposée.
- Assemblage défait sans erreur FreeCAD (ADR 0077, jv 2026-12-02) : un assemblage devenu impossible (pièces qui ne se touchent plus, tenon trop long…) n'est plus un échec de recalcul. Plus de trace Python, d'erreur dans la vue rapport ni de notification de FreeCAD : ses pièces rapportées sont retirées et sa raison est gardée dans la propriété masquée `Undone`. Il reste signalé par l'atelier : triangle rouge sur son icône dans l'arbre et dans le panneau Structure (raison en infobulle), conflits de « Réparer les assemblages », panneaux d'ensemble et de répétition, glissement. `api.joint_problem` donne la raison (vide s'il tient). Les vraies erreurs (bogue, pièces modifiées par un script) restent des erreurs FreeCAD.
- Revue des PR : la revue GitHub Copilot est retirée, la revue est faite par les agents Claude (testeur et sécurité, puis reviewer). Les consignes de Copilot deviennent les critères de revue communs `docs/revue/criteres-de-revue.md` et `docs/revue/revue-python-freecad.md`, cités par les agents, le modèle de PR, `CONTRIBUTING.md` et `CLAUDE.md`.
- Panneau « Structure » : une ligne choisie sélectionne aussi son objet dans l'arbre natif (onglet « Modèle »), qui déplie ses parents pour la montrer. L'objet est sélectionné par son chemin depuis le conteneur extérieur (Std Part), comme un clic dans la vue 3D ; le panneau « Plans des pièces » coche toujours la pièce choisie.
- Panneau « Structure » (ADR 0075) : « Supprimer » (menu ou touche Suppr) sur un ensemble le supprime avec toutes ses pièces, ses sous-ensembles, leurs pièces usinées, profils, assemblages, Distances et Std Parts, sans fenêtre et d'un seul Ctrl+Z. Une pièce du dehors assemblée à l'ensemble reste à sa place (l'assemblage part) ; un sous-ensemble supprimé seul laisse son parent relié et recalé ; les copies d'un ensemble source restent, dissociées. Ailleurs (pièces, arbre natif) rien ne change. API `delete_furniture`.
- Tests d'assemblages (audit des tests du 2026-12) : les propriétés transverses (persistance, annuler/rétablir, pièce usinée, pièce en bois, liste de débit et fournitures, répétition, assemblage défait par déplacement, Std Part distincts) sont parcourues sur les **douze** types de `JointKind` (`MONTAGES`, `tests/integration/types_assemblages.py`) et non plus sur huit montages ; `test_registre_montages.py` échoue si un type n'a pas de montage ; les exclusions sont des tables `{type: raison}` vérifiées.
- Tests d'assemblages qui ne prouvaient rien (audit des tests du 2026-12) : annuler une modification vérifie que valeur et géométrie ont changé avant l'annulation (contact long pour tourillons et faux tenons) ; entraxe maximal : nombres exacts sur contact de 400 mm et erreur de recalcul vérifiée pour 5 et 1001 ; volumes exacts des assemblages en biais (booléennes du plan, `rel=1e-6`) et des plans du registre (`test_plans_du_registre.py`, douze types) ; refus de biais, pieds et coulisses vérifiés par leur gabarit ; rainure-languette dans les choix d'épaisseur ; plus de `skip`, de test toujours vrai ni d'égalité flottante exacte.
- Tests d'assemblages renommés selon ce qu'ils vérifient : `test_aronde_relachement.py` devient `test_assemblage_defait_relachement.py` (il utilisait des tourillons) ; garde-fous du scénario QTest S9 vérifiés type par type.
- Tests d'assemblages complétés (audit des tests du 2026-12, lots A à C) : jeux, longueurs, décalages et bornes des paramètres (`test_assemblages_jeux_et_bornes.py`) ; bornes de 70° et refus des faux tenons et biscuits en biais (`test_biais_bornes.py`) ; suivi des pièces (feuillure, rainure, mi-bois et onglet en contact), formes courbes, invitée plus large que l'hôte ; coulisses, pieds et taquets LR32 en détail ; interface des douze types (panneau, formulaires, transactions, scénario QTest S9 avec la coulisse) ; noms d'usinage et notes de plan, volumes exacts des planches face contre face, réparation des assemblages (ADR 0074) pour les types autres que le tenon-mortaise.

### Ajouté

- Cotes en pourcentage ou en fraction (issue #317, lot C-a, `docs/specs/cotes-relatives-et-contraintes.md`) : dans un champ de cote du panneau « Percer » / « Découper » ou dans le champ posé sur une étiquette de la vue 3D, « 50 % », « 33,3% », « 1/3 », « 2 / 3 » (entiers, dénominateur de 1 à 100) posent une **expression native de FreeCAD** sur la cote (`UOffset = Part003.Length * 1 / 3`, nom interne de la brute) : l'usinage suit la pièce quand elle s'allonge. La fraction vaut pour la cote où on l'a tapée (du début, de la fin ; depuis le milieu la référence passe à « du début » ; depuis le bord de la forme, sa demi-étendue est ajoutée en mm). Positions sur u et v, longueur et largeur d'une forme ; refus avec un message pour un diamètre, un rayon, un angle, une profondeur, une cote qui suit une autre pièce et toute part hors de 0 à 100 %. Le champ garde la valeur en mm (icône ƒx native), une ligne grise dit « = 1/3 de la longueur », l'étiquette 3D affiche « 1/3 » ou « 50 % ». Un nombre tapé ou tiré à la souris retire l'expression (`write_values`), poser une référence retire la part de la position. API : `set_machining_relative`, `clear_machining_relative`, `machining_relative`. Cœur pur `core/machining/relative.py`.
- Cotes fixées d'un usinage et cadenas (issue #317, lot C-b, ADR 0088, demande de jv du 2026-12-18) : propriété `FixedDimensions` en lecture seule (`PartMachining.Version` 6, migration : liste vide, toutes les cotes libres) qui garde les cotes tapées, d'un préréglage, en expression ou référencées ; une cote fixée ne change plus à la souris (la forme ne glisse que sur ses axes libres, poignées de taille, de rotation et points du contour grisés avec infobulle) ; petit cadenas fermé à gauche de la valeur des étiquettes 3D (formes et contour) et à droite du champ du panneau : un clic le libère (expression retirée en gardant la valeur ; une référence à une autre pièce se détache d'abord), dans une transaction annulable. API : `set_machining(..., fixed=…)`, `release_machining_dimension`, `machining_constraint` (`.fixed`, `.free`).
- Indicateur « Entièrement contraint » / « Sous-contraint : n cotes libres » (issue #317, lot C-c, maquette A) : ligne en tête des panneaux Percer, Découper et Contour (texte vert, ou lien qui fait clignoter les cotes libres dans la vue 3D ; l'info-bulle les liste) ; vue 3D : étiquettes des cotes libres à leurs couleurs d'origine (axe), poignées grises des points dont u et v sont fixés, forme et contour à la couleur « entièrement contraint » du Sketcher (préférence `FullyConstrainedColor` de FreeCAD, vert par défaut) quand tout est fixé.
- Découpes et perçages, lot U-a (#293, ADR 0083) : paquet `core/machining` en Python pur (sans FreeCAD ni `WoodPart`) : faces du repère local (`"X+"`…`"Z-"`, axes u et v par une table), cotes ancrées (début, centre, fin + décalage), perçages (trou, trou lamé, trou fraisé ; débouchant qui suit l'épaisseur, fond plat ou pointe de foret à 118°), séries en ligne, en grille et préréglage système 32, bornes de la spécification (1 000 éléments, Ø ≥ 1 mm, profondeur ≤ épaisseur traversée, entraxe ≥ diamètre + 2 mm), usinage entièrement hors de la pièce refusé ; diamètres ≤ 200 mm (valeur par défaut du lamage et de la fraisure comprise), décalages, marges et pas ≤ 10 000 mm, nombre d'éléments entier, écart fraisure - trou ≥ 0,1 mm. Nouveau solide `Cone` (tronc de cône) dans les plans d'usinage, converti par `Part.makeCone` et lu par le plan de pièce comme un perçage.
- Découpes et perçages, lot U-b (#294, ADR 0083) : `core/machining` calcule les découpes d'une pièce (`cutout_solids`, sur le modèle de `drilling_solids`). Registre de formes extensible (une stratégie par forme) : rectangle (rayon d'angle, 0 = vif), rond, oblong, triangle (décalage du sommet, variante rectangle), polygone régulier de 3 à 12 côtés (cercle circonscrit ou cote sur plats), segment de disque (corde et flèche, ou rayon et angle), secteur et demi-rond, polygone par points avec rayon facultatif à chaque sommet ; contours plans exacts (segments et arcs), point d'ancrage (centre, origine, milieu d'un côté ou coin de la boîte englobante) et rotation libre ; cotes de 1 mm à 10 000 mm, rayon d'angle 0 ou au moins 0,1 mm. Familles : lumière (forme, profondeur ou débouchant), encoche (coin ou bord, rayon d'angle intérieur), découpe de bord, rainure arrêtée (distances aux bouts, 0 = filante, bouts droits ou ronds), coin (pan coupé à deux distances ou arrondi, coins choisis) ; séries en ligne et en grille pour les découpes comme pour les perçages (l'entraxe se mesure sur l'encombrement de la forme sur chaque axe). Encoche, découpe de bord et coin sont bornés à la boîte de la brute (découpe exacte des arcs par le rectangle de la face) : un tenon rapporté qui dépasse n'est jamais coupé. Le contour plan extrudé `Extrusion` devient un solide des plans d'usinage : converti en solide `Part` (face de segments et d'arcs exacts, `features/solids.py`), pris en compte par l'assemblage prolongé et par le plan de pièce.
- Découpes et perçages, lot U-c (#296, ADR 0083) : objet **Usinage** (`PartMachining`, `Part::FeaturePython`, type `Menuiserie::PartMachining`, libellé « Usinage », chemin `features/part_machining.py` figé, `Version` 1), un par perçage ou découpe, série comprise, lié à la pièce brute (`Part`), forme vide ; `execute()` ne vérifie que les bornes : un usinage impossible (valeur refusée, entièrement hors de la pièce) est signalé dans la vue rapport et la pièce usinée est calculée sans lui, jamais en erreur. Propriétés persistées (groupes Usinage, Position, Trou, Forme, Encoche, Rainure, Coin, Série) : `Family` (`hole`, `counterbore`, `countersink`, `opening`, `notch`, `edge_cut`, `groove`, `corner`), `Face` (`"X+"` à `"Z-"`), `Depth` (0 : débouchant), `UReference` / `UOffset` et `VReference` / `VOffset` (début, centre, fin + décalage signé, expressions permises), `Diameter`, `Pointed`, `CounterboreDiameter`, `CounterboreDepth`, `CountersinkDiameter`, `CountersinkAngle`, `ShapeKind` et `Shape…` (ancre, rotation, cotes, `ShapePoints`), `Notch…`, `Groove…`, `CornerKind`, `Corner…`, `Corners`, `SeriesKind`, `SeriesDirection`, `CountU`, `StepU`, `MarginStartU`, `MarginEndU` et leurs équivalents en V. La conversion propriétés ↔ description (`Drilling`, `Cutout`) est pure et testée sans FreeCAD (`core/machining/_properties.py` : `description_from_values`, `values_from_description`, `description_solids`, `PROPERTY_DEFAULTS`, `PROPERTY_CHOICES`). Pièce usinée en `Version` 3 : propriété `Machinings` (lecture seule, vide à la migration depuis la version 2 ou 1), ordre brute − bande − profils − chants coupés, + ajouts − enlèvements des assemblages − usinages (un perçage traverse aussi un tenon rapporté ; encoche, découpe de bord et coin restent bornés à la boîte de la brute), 500 usinages au plus par pièce, graphe sans cycle (brute → usinage → pièce usinée), solides d'usinage étiquetés dans la carte des éléments (nouveau groupe d'étiquettes, celles des autres groupes ne changent pas, ADR 0056). `solids.ExtraTools` regroupe les retraits de la forme usinée (`machined_shape` et le cache en dépendent). Supprimer la pièce usinée supprime ses usinages ; le dernier usinage supprimé retire la pièce usinée. API : `make_drilling(piece, Drilling)` et `make_cutout(piece, Cutout)` (une transaction annulable, refus avant toute création), `set_machining`, `remove_machining`, `machinings_of`, et les descriptions de `core/machining` (`Drilling`, `Cutout`, `Face`, `Anchored`, `system32`…). Pas encore de commande ni de panneau (lot U-d) ; icône provisoire.
- Découpes et perçages, lot U-d (#297, ADR 0083) : commandes **Percer** (trou, trou lamé, trou fraisé, séries) et **Découper** (lumière à huit formes, encoche, découpe de bord, rainure arrêtée, coin), dans une nouvelle rubrique « Usinages » de la barre d'outils et du menu (après les assemblages), actives dès qu'une pièce de bois, brute ou usinée, est sélectionnée (un usinage par pièce, une seule transaction). Un seul panneau de tâche (maquette A de jv), paramétré par le mode : type, vignettes de forme (esquisse et empreinte grisées : lots U-f et U-i), cotes nommées, face (Parement, Contre-parement, Chant 1 et 2, Bout 1 et 2), cote ancrée sur u et v (du début, centre, de la fin + décalage, expressions acceptées), profondeur ou « Débouchant », série (aucune, ligne, grille) et bouton « Système 32 », bouton ⌖ de référence présent mais grisé (lot U-b2). Aperçu en direct : l'usinage est l'objet réel, dans la transaction du panneau, la pièce en transparence ; une saisie refusée s'affiche dans le panneau et grise « OK » ; « OK » = une entrée d'annulation (API `make_drilling`, `make_cutout`, `set_machining`), « Annuler » ne laisse rien. Un double-clic sur un usinage rouvre le panneau (`ViewProviderPartMachining` devient un `PanelEditing`). Logique du formulaire en Python pur dans `core/machining` (`_form`, `_form_layout`, `_form_values` : champs par famille et forme, valeurs de départ, changement de famille et de forme, lecture des points, préréglage système 32). Icônes choisies par jv, générées par `tools/icones_usinages.py` (Percer B, Découper H) : `Menuiserie_Drill.svg` et `Menuiserie_Cutout.svg`, aussi icônes de l'objet Usinage dans l'arbre selon sa famille. Tests : unitaires (logique du formulaire, analyse statique des commandes et du panneau), scénario QTest `scenario_usinages`, activation des commandes, captures `panneau-percer.png` et `panneau-decouper.png`. Pas dans ce lot : axes u et v dessinés dans la vue, face et position prises sur le clic, point d'ancrage de la forme, références à une autre pièce (U-b2) ; le panneau « Structure » ne liste pas les profils sous leur pièce, ni donc les usinages.
- Découpes et perçages, lot U-e (#298, ADR 0083) : plan de pièce et liste de débit. Chaque usinage de la pièce seule (objet « Usinage ») devient une ligne du tableau des usinages du plan de pièce, en mots de menuisier et sur sa face nommée (Parement, Contre-parement, Chant 1 et 2, Bout 1 et 2) : « 4 trous Ø 5 prof. 12, pas 32 (Parement) », « trou lamé Ø 8 / Ø 16 × 3 débouchant (Parement) », « lumière rectangle 100 × 50 débouchante (Parement) », « encoche 40 × 20 au coin débouchante (Parement) », « rainure arrêtée 8 × 8 (Chant 1) », « 4 coins arrondis R 20 (Parement) ». Un trou lamé ou fraisé (plusieurs formes) et une série font une seule ligne ; la position d'un usinage seul et le pas d'une répartition entre marges sont écrits avec les cotes de la pièce ; le libellé de l'usinage n'est écrit que s'il a été changé. Un usinage impossible est ignoré. Les vues montrent toujours les solides par la forme de la pièce usinée. Texte pur dans `core/machining` (`machining_text`, `tooling_kind`, `element_count`, `ToolingKind`) et `core/drawing` (`tooling_line`), traduit mot à mot. Liste de débit : la colonne « Remarque » (liste, HTML, PDF, CSV et feuille) donne le résumé « usinages : 8 trous, 1 lumière » (nouveau `MachiningCount` sur `CutEntry` et `CutLine`) ; deux pièces de mêmes cotes mais d'usinages différents ne sont plus regroupées, le débit reste celui de la brute. Pas de cotes de position sur les vues (la chaîne de cotes de détail ne sert que le plan d'ouvrage).
- Découpes et perçages, panneau Percer / Découper plus compact : il tient dans la zone des tâches (~ 330 px) au lieu de la déborder (champs, ⌖ et liste Face n'étaient plus visibles). Vignettes de forme sur 4 colonnes sans trou (Esquisse et Empreinte, grisées, se partagent la dernière ligne), précisions (« 0 = isocèle »…) sous leur champ, listes de largeur fixe, position sur deux lignes par axe (référence et décalage sous le libellé) et profondeur sur deux lignes ; le bouton radio de la profondeur a son libellé « Profondeur ». Lumière neuve centrée sur u et v (vérifié par un test). Capture « Découper » : le scénario laissait le triangle par défaut à 0 mm du début, donc coupé par le bord (encoche d'allure rectangulaire) ; il pose désormais un triangle de 160 x 80 mm à 100 mm du début, entièrement sur la planche.
- Découpes et perçages, lot U-b2 (#295, ADR 0083) : références à une autre pièce ou à un ensemble. Le bouton ⌖ à côté d'une cote active la désignation dans la vue 3D (face d'une pièce, pièce entière, Alt + clic pour l'ensemble qui la contient, ensemble ou Std Part sélectionné dans l'arbre) ; la cote devient « = <pièce> : début / milieu / fin (+ décalage) » (position) ou « = <pièce> : taille (+ jeu) » (longueur et largeur d'une forme), ✕ la détache. Nouvelles propriétés de l'objet Usinage (`Version` 2, ajoutées vides à la réouverture d'un usinage de version 1, sans perte) : `PositionLinkU`, `PositionLinkV`, `LengthLink`, `WidthLink` (`App::PropertyLinkSubGlobal` vers la pièce brute ou l'ensemble, code de face local comme sous-élément, jamais un numéro), `LengthGap`, `WidthGap` (jeux) et `ReferenceCache` (dernière valeur lue, caché). Un ensemble n'est lu que par ses cotes et le `Placement` de son Std Part, jamais par la forme de ses membres ; une pièce usinée est lue par sa brute. Refusés : la pièce usinée elle-même, ce qui n'est ni pièce ni ensemble, une pièce d'un autre document et une pièce qui dépend de l'usinage ou de la pièce usinée (boucle). Une référence perdue (pièce supprimée, face inconnue, cotes invalides, boucle apparue après coup) garde sa dernière valeur et avertit (vue rapport, légende rouge du panneau) sans bloquer le recalcul. Calcul pur dans `core/machining/_reference.py` (intervalle de la référence dans le repère de la face usinée, cote ancrée mesurée sur cet intervalle, taille + jeu, face lue sur une normale, texte de la dernière valeur) ; lecture du document dans `features/part_machining_refs.py`. API : `set_machining_reference`, `clear_machining_reference`, `machining_reference`, `Slot`. Observateur de sélection commun `gui/selection_picker.py` (patron de méthode, partagé avec la désignation des arêtes). Tests unitaires purs, avec FreeCAD simulé (suivi, perte, boucle, ensemble, ancien document), intégration FreeCAD et scénario QTest. Pas dans ce lot : copie des références par « Reprendre les usinages » (Répéter), empreinte (U-i) ; déplacer le Std Part d'un ensemble référencé depuis une pièce extérieure ne relance le calcul qu'au recalcul forcé (spécification § 5 bis).
- Découpes et perçages, lot U-i (ADR 0083) : commande **Empreinte** (rubrique « Usinages », après Percer et Découper), active dès qu'une pièce de bois est sélectionnée (deux pièces ou plus : la première est découpée, les autres la traversent ; une seule : la pièce traversante se désigne dans la vue 3D). Nouvelle famille `footprint` de l'objet Usinage (pas de nouvel objet) : `PartMachining` passe en `Version` 3 (migration depuis la version 2, propriétés ajoutées vides) avec `ThroughParts` (`App::PropertyLinkListGlobal` vers les pièces brutes traversantes : une liste, car une empreinte peut en avoir plusieurs, globale comme les références du lot U-b2 pour qu'une pièce rangée dans un autre Std Part reste liée), `FootprintGap` (jeu, 0,5 mm par défaut), `Depth` (0 : débouchant) et `ThroughCount` (masquée : nombre de pièces posées, pour avertir qu'une pièce supprimée manque). Calcul : la découpe est l'intersection de la **boîte** de chaque pièce traversante (placements globaux, dans le repère de la pièce à découper), grossie du jeu sur ses six faces, avec la pièce à découper ; elle suit la pièce traversante qui bouge, grossit ou penche, et ne la touche pas (elle n'est pas liée à sa pièce usinée : aucune boucle quand deux pièces s'empreintent). Calcul pur dans `core/machining/_footprint.py` (polyèdres convexes, profondeur depuis la face du côté de la pièce traversante, pièce qui ne touche plus signalée), lecture du document dans `features/part_machining_footprint.py`. Pièce traversante qui ne touche plus, supprimée ou en boucle : avertissement dans la vue rapport, jamais une erreur ; la pièce à découper elle-même, une boucle, un ensemble, une pièce d'un autre document et plus de vingt pièces sont refusés. Panneau (maquette F de jv, « Pièce à découper » / « Pièces traversantes ») en trois étapes numérotées : pièce à découper, pièces traversantes (clic dans la vue 3D, Ctrl + clic pour en ajouter, ✕ pour retirer), jeu et profondeur ; aperçu en direct, une entrée d'annulation. API `make_footprint(part, through_parts, gap=0.5, depth=0)`, `set_footprint`, `through_parts`. Plan de pièce « empreinte de Montant gauche, jeu 0,5 » et résumé du débit (« 1 empreinte »). Icône Empreinte G générée par `tools/icones_usinages.py` (`Menuiserie_Footprint.svg`, aussi icône de l'objet dans l'arbre). La vignette grisée « Empreinte » du panneau Découper est retirée (elle avait sa propre commande). Tests : unitaires (calcul pur, objet avec FreeCAD simulé, analyse statique), intégration (volume enlevé, pièce traversante déplacée, qui ne touche plus, réouverture, migration v2 vers v3), scénario QTest `scenario_empreinte`, capture `panneau-empreinte.png`. Limite du lot, levée ensuite : voir « Empreinte sur la forme réelle ».
- Découpes et perçages, lot U-f (#299, ADR 0083) : **découpe libre par esquisse**. La vignette « Esquisse » du panneau Découper (grisée jusqu'ici) choisit la nouvelle famille `sketch` de l'objet Usinage : le contour fermé d'une esquisse Sketcher posée sur une face de la pièce est extrudé sur la profondeur ou de part en part, dans le repère de la face ; un fil dans un autre est un îlot de matière (`FaceMakerBullseye`). `PartMachining` passe en `Version` 4 (migration depuis la version 3, propriété ajoutée vide) avec `Sketch` (`App::PropertyLinkGlobal` vers une `Sketcher::SketchObject`, lien sur l'esquisse entière, aucun numéro de face ou d'élément). L'esquisse est posée par l'utilisateur : son plan doit être parallèle à une face de la pièce (1° près), la face en est déduite (du côté où elle se trouve, `Z+` au milieu), sinon refus clair ; la position le long de la normale ne compte pas (projection sur la face). Esquisse perdue, vide, ouverte, qui a tourné ou aux contours qui se croisent : avertissement dans la vue rapport et usinage ignoré, jamais une erreur de recalcul ; une esquisse d'un autre document ou qui dépend de la pièce usinée (boucle) est refusée. Les cotes nommées de l'esquisse (contraintes pilotantes avec nom : distance, rayon, diamètre, angle) sont montrées dans le panneau, en mm ou en degrés, et réglées par `setDatum`. Bouton « Nouvelle esquisse sur cette face » : esquisse vide rattachée (`Support` ou `AttachmentSupport`, `MapMode` « FlatFace ») à la face de la brute, liée à l'usinage, panneau validé en une entrée d'annulation puis esquisse ouverte en édition (pièce en bois de forme libre : refus, voir plus bas). Le solide passe par le chemin « solide FreeCAD déjà calculé » (`NativeSolid`, voir « Empreinte sur la forme réelle »), étiqueté ADR 0056. API : `make_sketch_cut`, `set_sketch_cut`, `clear_machining_sketch`, `machining_sketch`, `sketch_datums`, `set_sketch_datum`, `new_sketch_on_face`, `sketch_face`, `SketchCut`, `SketchDatum`. Plan de pièce « découpe d'après esquisse Rosace, prof. 10 (Parement) » ; résumé du débit « 1 découpe par esquisse ». Calcul pur dans `core/machining/_sketch_cut.py` (face déduite du plan, étendue de l'extrusion, nature des cotes), lecture de l'esquisse dans `features/part_machining_sketch.py` et `part_machining_sketch_edit.py`, panneau dans `gui/task_panels/machining_sketch*.py`. Tests : unitaires purs et avec FreeCAD simulé, intégration FreeCAD (rectangle, rond, îlot, profondeur, contre-parement, esquisse modifiée, cote nommée, esquisse supprimée, vide, ouverte, en biais, boucle, esquisse neuve, annulation, réouverture, migration v3 vers v4), scénario QTest `scenario_esquisse`. Faces natives des pièces en bois : une esquisse rattachée à une face native plane d'une pièce dessinée découpe cette pièce si son plan est parallèle à une face de l'enveloppe ; restent (spécification § 4.5) : face usinée native oblique ou courbe, références de position et de taille vers une face native, « Nouvelle esquisse » sur une pièce dessinée, esquisse oblique à l'enveloppe.
- Découpes et perçages, lot U-g (#302, ADR 0083 décision 7) : **contour modifiable de la pièce dans la vue 3D** (maquette C de jv). Commande **Contour** (rubrique « Usinages », après Empreinte), active avec une pièce de bois sélectionnée ; **sans icône neuve** : celle de « Découper » (barre, menu et arbre ; une nouvelle icône demanderait trois propositions et le choix de jv), `TransactionCommand.ICON` permet de partager une icône. Nouvelle famille `contour` de l'objet Usinage (pas de nouvel objet) : un polygone de 3 à 64 points (u, v) **ancrés** (début, milieu ou fin de chaque axe, « à 30 mm de la fin » reste vrai quand la pièce s'allonge) et un rayon d'arrondi par sommet (arcs), sur le parement ou le contre-parement seulement (pas sur les chants). Initialisé aux quatre coins de la face : la pièce entière, rien n'est enlevé. La matière **hors du contour** est enlevée sur toute l'épaisseur, **bornée à la boîte de la brute** (la boîte moins le prisme du contour, à 0,01 mm près hors des deux grandes faces) : un tenon rapporté qui dépasse n'est jamais touché, et les points restent dans le rectangle de la face (pour agrandir la pièce, on change ses cotes, les points ancrés suivent). `PartMachining` passe en `Version` 5 (migration depuis la version 4, propriété ajoutée vide) : `ContourAnchors` (`App::PropertyStringList`, un `u:v` par point, `start`, `center` ou `end`) ; les décalages et rayons réutilisent `ShapePoints`, la face `Face`. Validation en `core` pur (`ContourCut`, `check_contour` : face, nombre de points, points dans la brute, contour simple par `core/machining/_contour.py` et `_clip.py`, rayon) ; un contour impossible est signalé dans la vue rapport et la pièce est calculée sans lui, jamais une erreur de recalcul. Poignées en Coin3D dans un module réutilisable `gui/contour_handles.py` (incrustation commune `Overlay` des flèches et poignées, filtre d'évènements de l'application posé le temps de l'édition, ADR 0021) : poignées carrées aux points (le point actif en orange), **toutes les cotes du contour** affichées en permanence (longueur de chaque côté, position ancrée du point actif avec ses lignes de cote), glisser un point = déplacement dans le plan de la face, aimanté au millimètre, aux bords, au milieu et aux autres points, Échap annule le geste, double-clic sur une arête ajoute un point, Suppr retire le point actif (jamais sous 3 points). Un geste qui rendrait le contour impossible (côtés qui se recoupent, point hors de la brute) est refusé : message dans le panneau, dernière forme valide gardée. Toute la géométrie est en fonctions pures testées de `core/machining` (`_contour_edit.py` : rayon de la souris coupé par le plan de la face, aimantation, arête la plus proche, insertion, suppression, déplacement qui garde les ancrages, cotes ; `_contour_editor.py` : contrôleur des gestes, la vue 3D n'est connue que par l'interface `Screen`). Panneau « Contour — Étagère 2 » : le point actif (« Point N »), « Le long (u) » et « En travers (v) » par une référence (Début, Milieu, Fin ; changer de référence garde la position) et une valeur, « Rayon », l'aide des gestes ; aperçu en direct, une entrée d'annulation. Double-clic sur l'usinage Contour (arbre ou vue 3D) : le panneau revient prérempli ; la commande sur une pièce qui a déjà un contour le rouvre. Plan de pièce « contour à 5 points (Parement) », résumé du débit « 1 contour » ; le débit garde la brute. API : `make_contour`, `set_contour`, `machining_contour`, `contour_machining`, `ContourCut`, `ContourPoint`. Tests : unitaires purs (géométrie, validation, aimantation, insertion et suppression, contrôleur avec une vue simulée, objet avec FreeCAD simulé, analyse statique de la commande), intégration FreeCAD (volume enlevé, biseau, arrondi, contre-parement, points ancrés sur une pièce allongée, tenon intact, refus, annulation, réouverture, migration v4 vers v5), scénario QTest `scenario_contour`, capture CI `panneau-contour.png`. Restes : la cote d'un côté ou d'un point se saisit dans le panneau (un clic sur la cote de la vue donne le focus au champ du point), pas dans le texte Coin3D lui-même ; pas de poignée d'arête ni de cintre (Ctrl + glisser), les arcs se font par le rayon des sommets ; lignes de cote pleines (Coin3D sans pointillés) ; un glissement de souris en 3D n'est pas rejoué hors écran (le contrôleur l'est).
- Réparer les assemblages : chaque action du panneau a sa case (jv, 2026-12-02, maquette B), toutes cochées à l'ouverture. Une action décochée est grisée, n'est ni montrée dans l'aperçu ni écrite par « OK », et l'assemblage qu'elle devait réparer s'affiche parmi les conflits. API : `repair_joints(..., skipped=...)` et `action_key` ; module `features/joint_repair_skip`.
- Réparer les assemblages, lot RA-e (ADR 0074) : interface. Commande `Menuiserie_RepairJoints` (« Réparer les assemblages », icône, barre et menu « Assemblages », grisée sans dessin modifié avec son prérequis dans l'infobulle) qui agit sur la sélection ou tout le document. Panneau `RepairTaskPanel` : pièces modifiées (écart, côté, « et ses N copies »), règle de boucle à choisir (aucune cochée, OK inactif jusque-là), liste des actions, conflits en rouge avec liste de solutions (« Laisser défait » par défaut), aperçu en direct dans la transaction du panneau (pièces touchées teintées, rejoué à chaque changement), « Laisser en l'état » (`accept_drawing`), Annuler (rien d'écrit, refus mémorisé) ; « Modifier son dessin » ferme le panneau et sélectionne la pièce (le dessin n'est pas reproposé aussitôt). Textes resserrés (« Recaler « T » sur son dessin », « elle suit son dessin », cause nommée quand une pièce ne peut pas bouger) et titre « Règle à appliquer ». Observateur `RepairWatch` (une instance, posée à l'activation de l'atelier et retirée à sa désactivation) : contrôle à l'activation, après recalcul d'une pièce en bois et à la sortie d'édition, reporté tant qu'un corps est en édition, qu'un dialogue, une transaction ou un recalcul est en cours ; rien après Annuler/Rétablir ; refus mémorisés par (document, nom, `DrawnBounds`), portés par l'atelier et gardés jusqu'à la fermeture du document, à travers les activations (retour de Sketcher ou PartDesign) ; demande d'un document non actif gardée et reprise à son activation ; référence absente (fichier ancien) ou recalée au contrôle, sans panneau (`settle_references`, transaction « Initialiser les références ») ; pièce modifiée sans assemblage : compensation seule, sans panneau, avec un message dans la vue rapport. Modules `features/joint_repair_check` et `joint_repair_summary` (sans écriture). Tests : vérifications GUI, intégration, scénario QTest `scenario_reparer_assemblages`, capture du panneau.
- Réparer les assemblages, lot RA-d (ADR 0074) : ensembles et répétitions. Les ensembles qui ont un membre dans le groupe réparé, et leurs parents, sont libérés : liaisons mises de côté (`FurnitureFreedom`, `MemberFreedom` pour un seul), membres traités comme des pièces seules (`Locked` : rigides sur leurs cotes fixes), puis boîtes recalées et membres reliés (ADR 0065) et `touch_framed_joints` pour chaque Std Part recalé ; si un ensemble ne peut pas être relié, la transaction est abandonnée (`ValueError` traduite). Un ensemble copie ou piloté par une formule (« Suivre le redimensionnement », ou lu par sa copie) reste bloqué avec un conflit « Libérer aussi cet ensemble ». `thickness_common.blocker` (et `follow_plan`, `follow_thickness`) reçoit une collection d'ensembles libres au lieu d'un seul. Distances gardées : liens de faces avec l'écart mesuré, les deux pièces entrent dans le groupe. Répétitions à pas fixe : chaque copie est liée à sa source sur tous les axes (`family_links`), seule la source est écrite, les copies suivent par leurs expressions ; une copie assemblée à la pièce modifiée impose l'écart à sa source ; assemblages recopiés remis à jour par `update_joints` avant le recalcul et le contrôle ; un pas qui ferait chevaucher les copies est un conflit. Répétition sous « Suivre le redimensionnement » sur l'axe résolu : conflit, solution « Décocher » (le pas reste celui d'avant). Solutions écrites : « Dissocier la répétition » (`features/repeat_dissociate`, partagé avec `api.dissociate`), « Libérer aussi cet ensemble », « Décocher Suivre le redimensionnement » ; « Modifier son dessin » n'écrit rien (interface au lot RA-e). `RepairOutcome.created` donne les assemblages recopiés créés. `SUPPORTED_SOLUTIONS` est supprimé : toutes les solutions sont acceptées.
- Réparer les assemblages, lot RA-c (ADR 0074) : pièces seules (ensembles et copies de répétition : conflits expliqués, traités au lot RA-d). Chaque stratégie de `core/joints` déclare ses liens de faces (`face_links`, faces désignées par leur sens `+X`, `-Z`… : contact ou face d'entrée pour tenon-mortaise, languette, tourillons, lamellos, queue d'aronde, feuillure et mi-bois ; faces extérieures à fleur pour l'onglet ; jeu gardé pour la coulisse ; aucun lien pour taquets et pieds) et `coplanar_links` donne les liens facultatifs « à fleur ». `features/joint_repair` : `plan_repair` (sans écriture : actions, conflits avec raison traduite et solutions proposées, choix de la règle de boucle requis tant qu'elle n'est pas donnée), `apply_repair` (une transaction « Réparer les assemblages » : compensation du `Placement` de la pièce modifiée pour que les faces inchangées du dessin restent en place, déplacements et allongements ramenés dans le repère du conteneur de chaque pièce, recalcul dans la transaction, contrôle de chaque assemblage du groupe, références mises à jour ; solutions écrites : retirer l'expression, supprimer l'assemblage) et `accept_drawing` (« Laisser en l'état », transaction « Accepter le dessin »). Le graphe (`joint_repair_graph`) choisit le repère de la première pièce modifiée, rapporte les autres pièces par permutation signée de leurs axes, soude les pièces en biais, lit les contacts sur l'état d'avant la modification et bloque les positions par expression. Une pièce modifiée sans assemblage ne reçoit que sa compensation. API : `repair_joints(parts=None, *, policy=None, apply=False)`, `LoopPolicy`, `SolutionKind`, `RepairOutcome`. Pas encore d'interface ni d'observateur (lot RA-e).
- Réparer les assemblages, lot RA-b (ADR 0074) : la pièce en bois garde l'état de référence de son dessin. Trois propriétés masquées en lecture seule, ajoutées aux anciens documents sans changer `Version` : `DrawnBounds` (coins min et max de l'encombrement du dessin dans le repère de `SourceAxes`, écrite par `execute()` seulement si elle change : exception de l'ADR 0020 étendue dans CONTRIBUTING), `SourceBounds` (la référence) et `SourceBoundsAxes` (ses axes). Logique pure dans `core/drawn_bounds` (validation, écarts par face, tolérance de contact, rotation exacte d'un quart de tour) et lecture, acceptation et recalage dans `features/drawn_reference` ; référence initialisée à la conversion, à la création d'une copie de répétition et à sa dissociation ; une copie liée suit l'état de sa source. Aucun comportement visible : le résolveur et l'interface viennent dans les lots suivants.
- Réparer les assemblages, lot RA-a (ADR 0074) : résolveur générique `kit/resolve` en Python pur (aucun import de FreeCAD, de Qt ni de `freecad.menuiserie` hors de lui, vérifié par un test). Faces, liens avec écart gardé (obligatoires ou facultatifs « à fleur »), soudures, rigidités, blocages et écarts imposés ; union-find à écarts relatifs déterministe ; résolution axe par axe avec conflit attribué au premier lien, bouts libres qui suivent, règle de boucle `LoopPolicy` (choix requis tant qu'elle est `None`), bornes des cotes ; résultat en actions `Move`, `Resize` et `Conflict`. Pas encore branché sur le document (lots suivants).
- Configuration de l'atelier, lot CA-b (#148, ADR 0031 et 0069) : page « Menuiserie » dans Édition > Préférences (maquette B de jv) : recherche d'un réglage, case « Afficher les réglages avancés », un groupe repliable par groupe du catalogue (replié : « (N réglages, M modifiés) »), un éditeur par réglage selon sa nature (case, nombre avec bornes et unité, liste, texte, dossier), valeur par défaut en gris, libellé en gras si modifié, case « Dernier utilisé », « Rétablir » par ligne et « Rétablir tout » ; les valeurs ne sont écrites qu'à « OK » et « Appliquer ». Les réglages sont lus à la création : cotes, matériau et surcotes d'une pièce neuve, arête cassée sur les pièces neuves (pièce de bois, pièce en bois, pièces des gabarits ; pas les copies ni les répétitions), profil et cote proposés par la finition des chants, jeux, débouchant, languette, angle d'aronde et taille libre des faux tenons des assemblages neufs. « Dernier utilisé » retient les valeurs de la dernière pièce, du dernier assemblage ou du dernier profil validé. Sans réglage modifié, rien ne change.
- Commande « Fermer le caisson » (#267, ADR 0064) : à partir d'une pièce rectangulaire sélectionnée (le dessous ou le dessus), crée les côtés, la pièce opposée, le fond et, au choix, l'avant, avec un seul assemblage pour les coins (aucun, tourillons, queues d'aronde, onglet, feuillure) et un pour le fond mince (feuillure, rainure, aucun). La pièce de départ n'est ni recréée, ni déplacée, ni redimensionnée. Panneau avec schéma isométrique cliquable pour activer ou non chaque élément, bouton « Tourner l'avant », aperçu en direct, choix impossibles grisés avec leur raison en infobulle ; une seule entrée d'annulation « Fermer le caisson » ; résultat dans un ensemble « Caisson » (sous-ensemble de l'ensemble de la pièce de départ s'il y en a un). Si l'ancre est supprimée pendant le panneau, l'aperçu est retiré et la transaction validée (jamais abandonnée : l'abandon plante FreeCAD 26.3). Barre d'outils, menu contextuel d'une pièce, icône `Menuiserie_CloseCarcass`, API `make_closed_carcass` et `closing_params`.

- Configuration de l'atelier, lot CA-c, module d'échange (ADR 0072) : module générique `kit/config/exchange` (export et import JSON versionné `{"format": 1, "settings": …, "dimensions": …}`, lecture stricte : 64 Kio, JSON strict sans NaN ni clé en double, valeurs bornées par le catalogue, fichier refusé en entier au premier défaut, clés inconnues ignorées et signalées, aperçu des changements) et `features/settings_exchange.py` (`export_workshop`, `load_workshop`, fichier `atelier.json` du dossier de l'atelier).
- Configuration de l'atelier, lots CA-c et CA-d, interface (ADR 0072, maquette A de jv) : dans le groupe « Stockage » de la page « Menuiserie », la ligne « Réglages de l'atelier » avec « Exporter… » (écrit les réglages et dimensions enregistrés dans `atelier.json` ; les modifications non enregistrées de la page ne sont pas exportées, le message le rappelle) et « Importer… » (fenêtre d'aperçu « Importer les réglages de l'atelier » : case, groupe, réglage, valeur actuelle et importée, bandeau des réglages inconnus ignorés ; « Reprendre la sélection » reprend les lignes cochées dans les champs de la page, écrites seulement à OK ou Appliquer ; un fichier refusé ne change rien). Nouveau groupe « Épaisseurs et formats » : résumé (« 3 épaisseurs, 1 format ») et « Modifier… », fenêtre d'édition de `dimensions.json` (épaisseurs personnelles en arbre par matériau, formats de l'atelier en gris, ajout borné et suppression des valeurs personnelles, ADR 0073), écrite à OK ou Appliquer ; « Rétablir tout » n'y touche pas.
- Configuration de l'atelier, lot CA-d, reste des réglages (ADR 0072, spécification § 7) : sens du fil d'une pièce neuve (groupe « Pièces neuves » : automatique, longueur ou largeur ; sans effet sur une pièce sans fil) ; groupe « Taquets » : pas, diamètre et profondeur des trous d'un nouveau perçage LR32 ; groupe « Gabarits » : largeur, profondeur, hauteur, épaisseur des panneaux, épaisseur du fond et feuillure du fond proposées à l'ouverture du formulaire du caisson ; groupe « Liste de débit » : préfixe des repères (« M » par défaut) et dossier d'export du CSV et du PDF (vide : dossier du document) ; groupe « Plans cotés » : format de feuille proposé (A3 par défaut) ; groupe « Affichage » : pas de rotation aimanté (15°, de 1° à 90°) et ouverture automatique du panneau Structure. Les réglages qui influencent un document sont copiés dans l'objet à sa création (sens du fil, taquets, préfixe des repères) : changer un réglage ne modifie aucun objet existant, et les gabarits gardent leurs propres choix. Les réglages d'interface (pas de rotation, panneau Structure, dossier d'export) sont lus au moment de l'usage. « Dernier utilisé » pour les taquets, le caisson et le format des plans. Sans réglage modifié, rien ne change. Le cartouche préféré n'est pas réglable : l'atelier utilise toujours son propre gabarit (voir la spécification).

### Corrigé

- Assemblage défait (pièces qui ne se touchent plus, tourillons qui ne tiennent plus…) : ses pièces rapportées sont retirées au lieu de rester affichées à leur ancienne place (jv, 2026-12-02 : tourillon resté en l'air après « Réparer les assemblages »). Elles reviennent quand l'assemblage redevient possible.
- Panneau « Structure » : les éléments cassés sont signalés (jv, 2026-12-01, maquette A). Un triangle rouge « attention » se pose en coin de l'icône d'un objet en erreur (assemblage dont les pièces ne se touchent plus, pièce dont la source est refusée) ou d'une pièce en bois dont le dessin attend « Réparer les assemblages » ; l'infobulle donne le message d'erreur et, s'il y a une pièce à réparer, le remède. Les lignes qui en contiennent (ensemble, « Assemblages (N) ») portent aussi le triangle, avec « N éléments à corriger », pour rester visibles repliées. Le panneau se rafraîchit à la fin de chaque recalcul. Modules `core/structure_alerts`, `features/structure_alerts`.
- Réparer les assemblages, revue Copilot : une pièce obligatoirement rigide n'est plus jamais redimensionnée quand ses deux faces reçoivent des écarts différents (le conflit reste) ; les cotes obtenues sont bornées strictement, comme au recalcul de la pièce (0,095 mm pour un minimum de 0,1 mm est refusé) ; une compensation qui déplace une voisine (Distance gardée) passe par le panneau au lieu d'être appliquée sans lui. Les liens d'une copie à sa source ne comptent plus comme des appuis : une tablette répétée tenue d'un seul côté suit la joue au lieu d'être raccourcie. Sous « Suivre le redimensionnement », l'axe bloqué de la famille n'est jamais écrit avant « Décocher » (ni déplacement ni allongement). Une réparation de pièces de plusieurs documents est refusée avant tout plan.
- Réparer les assemblages, fichier d'avant la PR (jv, 2026-12-01) : l'esquisse modifiée dans Sketcher n'était pas vue comme modifiée (bouton grisé, rien de proposé à la fermeture), car la référence du dessin était prise au premier contrôle de l'atelier, après la modification. La référence absente est désormais initialisée à l'ouverture du document, au dessin enregistré (`shaped_part.initialize_reference`). L'avertissement « cotes dessinées changées » renvoie à « Réparer les assemblages » au lieu de « Relier les pièces ».
- Pièce en bois dont l'esquisse ou le corps est ouvert en édition (Sketcher, PartDesign) : elle garde sa forme, sans erreur, pendant l'édition (corps momentanément à plusieurs solides) et se recalcule à la fermeture, dans la même transaction que l'édition (« Annuler » rend aussi sa forme d'avant). Le ViewProvider de la pièce dit si sa source est en édition (contrat `SourceEditGate`) ; une seule attente par document, quel que soit le nombre de pièces ou de copies, dont l'observateur n'est posé que le temps de l'édition (`gui/source_edit.py`).
- Répéter un ensemble qui contient une pièce en bois ne déplace plus l'original et sa source dans le Std Part de la dernière copie (ADR 0076) : le lien `Source` d'une pièce en bois est global (migration à la réouverture des anciens documents) ; ranger une pièce en bois dans un ensemble ou l'en sortir range toujours sa source avec elle, sauf si une autre pièce rangée là la lie (copie).
- Configuration de l'atelier, revues testeur et sécurité de la PR #281 (ADR 0069) : pas minimal des taquets porté à 7 mm (diamètre automatique + paroi) ; relation pas/diamètre vérifiée à l'import (fichier refusé) et à l'enregistrement de la page (paire non écrite, message) par un contrôle croisé générique du catalogue ; préfixe des repères limité à 8 caractères ; textes venus d'un fichier affichés en texte brut, raccourcis et sans caractères de contrôle ; droits du fichier conservés à l'écriture atomique ; export non sérialisable signalé par `ExchangeError` ; `apply_workshop` supprimé (non utilisé par l'interface).

### Modifié

- Tourillons, faux tenons et lamellos (#280, ADR 0070) : le nombre n'est plus configurable, il est toujours calculé d'après l'entraxe maximal. La propriété `Count` et le champ « Nombre » sont remplacés par `MaxSpacing` (« Entraxe maximal », en mm ; 0 : 128 mm pour les tourillons, 150 mm pour les faux tenons et les lamellos ; de 10 à 1 000 mm). Le panneau affiche sous les champs le nombre obtenu (« 4 tourillons, entraxe 120 mm »). L'entraxe est copié du réglage « Entraxe maximal des tourillons » (nouveau : « Entraxe maximal des lamellos et faux tenons », 150 mm) à la création de l'assemblage : changer le réglage ne touche que les assemblages créés ensuite, « Dernier utilisé » le retient. Les gabarits gardent l'entraxe habituel. Un ancien fichier reçoit `MaxSpacing` à l'ouverture (128 ou 150 mm), son `Count` est supprimé et le nombre peut changer s'il avait été saisi à la main. Les faux tenons et les lamellos réduisent désormais le nombre quand l'entraxe est plus petit qu'une mortaise (comme les tourillons) au lieu de refuser l'assemblage : le nombre peut changer sur un ancien fichier (accepté : pas de reprise des anciens fichiers).

### Corrigé

- Rotation à la souris au-delà d'un tour : le secteur de l'anneau ne reste plus entièrement bleu, il montre le reste du dernier tour, vide à un tour exact (l'angle écrit garde le total).
- Déplacer une pièce dont un assemblage la cite par deux liens (par exemple une copie dissociée), puis accepter de supprimer les assemblages défaits, ne lève plus « TypeError: argument 1 must be str, not None » : chaque assemblage n'est proposé et supprimé qu'une fois.
- Copier, répéter, déplacer une pièce d'un ensemble qui contient des pièces en bois, changer une épaisseur ou relier ses pièces, n'affiche plus l'avertissement « cote dessinée : modifiez le dessin » : rien n'est redimensionné. L'avertissement reste à l'entrée dans l'ensemble et au redimensionnement.
- Gabarit « Caisson » (commande « Caisson » et API) : l'épaisseur des panneaux et celle du fond sont refusées sous 0,1 mm, le minimum de toute pièce, avec un message qui cite ce minimum. Avant, 0,01 mm était accepté par le gabarit puis refusé à la création des pièces. Le reste du comportement ne change pas (#267, revue).

### Ajouté (outillage)

- Modules génériques `kit/config/import_model` (lignes d'aperçu et sélection, sans Qt), `page_import` (fenêtre d'aperçu), `page_exchange` et `page_dialogs` (boutons et dialogues remplaçables), `page_extra` et `ExtraRow` (ligne d'atelier ajoutée à la page), `SettingsPage.set_pending` et `has_pending` ; `features/dimensions_edit.py`, `gui/dimensions_dialog.py`, `gui/dimensions_row.py` côté atelier. Scénarios QTest `scenario_page_echange` et `scenario_page_menuiserie`.
- Module générique `kit/config/page` (page de préférences Qt d'après un catalogue, `page_model` pour la logique sans Qt) et scénario QTest `scenario_page_reglages`. `test_config_kit.py` est scindé par module testé.
- Revue des PR par GitHub Copilot : consignes de revue dans `.github/copilot-instructions.md` (contexte du projet, classement bloquant / majeur / mineur, tests, sécurité, compatibilité) et `.github/instructions/freecad-python.instructions.md` (règles et pièges FreeCAD pour le code Python). Le modèle de PR et `CONTRIBUTING.md` renvoient à cette revue.
- Preuve de concept de tests d'interface avec QTest (#263, ADR 0059) : un scénario complet (deux pièces, rotation, queue d'aronde) est joué au clavier et à la souris dans le vrai FreeCAD par son mode test, sous `xvfb-run` dans la CI. Voir `docs/tests-gui-qtest.md`.
- Scénarios QTest de priorité 1 (#263) : annuler et rétablir de bout en bout, enregistrer puis rouvrir, annulation de chaque panneau (bouton et Échap), modification d'une pièce déjà assemblée, saisies hostiles au clavier, document fermé avec un panneau ouvert, suppression (assemblage, pièce assemblée, ensemble avec son contenu). La CI joue chaque module `tests/qtest/scenario_*.py` dans son propre FreeCAD par `tests/qtest/lanceur.py`.
- Scénarios QTest de priorité 2 et 3 (#265) : cadre et liste de débit (aperçu, export CSV), chaque type d'assemblage, assemblages en biais, ensemble, répétition, rotation au panneau, « Aligner deux faces » et distance gardée, quincaillerie d'un caisson, pièce en bois depuis un corps, panneau « Structure » (menu contextuel, glisser-déposer), passage par les ateliers Part et TechDraw, activation des commandes selon la sélection, deux documents en alternance. Les aides refusent désormais un geste sur un widget masqué, grisé ou en lecture seule.

### Modifié

- Épaisseur d'un panneau (contreplaqué, MDF, mélaminé) à la souris (jv, 2026-11-26 et 2026-11-29, ADR 0021 et 0073) : le panneau d'une pièce ouvert, ses deux poignées d'épaisseur apparaissent aussi, et l'épaisseur tirée saute à l'épaisseur listée la plus proche (celles du matériau et ses épaisseurs personnelles), sans descendre sous la plus petite ni dépasser la plus grande ; Maj enfoncée, elle n'est plus limitée à la liste. La saisie au clavier dans le panneau reste libre. « Agrandir jusqu'au contact » n'agrandit pas l'épaisseur d'un panneau.
- Pas des poignées de taille (jv, 2026-11-29, ADR 0073) : une cote tirée à la souris avance de 1 mm, réglable dans les Préférences (« Pas des poignées de taille », groupe Affichage), sauf quand la face s'aimante à une pièce voisine.
- Épaisseurs personnelles rangées par matériau (jv, 2026-11-29, ADR 0073, remplace le point 2 de l'ADR 0028) : le menu des épaisseurs d'une pièce ne propose que celles de son matériau, « Ajouter une épaisseur… » ajoute à ce matériau, et la fenêtre « Épaisseurs et formats personnels » des Préférences les montre en arbre, un nœud par matériau (maquette B). `dimensions.json` passe au format 2 ; les épaisseurs d'un ancien fichier ou d'un ancien export, communes à tous les matériaux, sont ignorées (les formats sont gardés).

- Épaisseur d'une pièce assemblée qui défait un assemblage (queue d'aronde plus à fleur, par exemple) : le panneau de la pièce affiche sous les cotes un encadré « Où ajouter les N mm ? » (vers l'intérieur, la pièce reste à fleur ; vers l'extérieur en allongeant l'autre pièce ; revenir à l'ancienne épaisseur). Un choix impossible (copie de répétition, membre d'un autre ensemble, pièce en bois, expression) est grisé avec sa raison ; si aucun ne tient (frappe en cours, épaisseur trop mince), rien n'est écrit et « OK » est inactif. Quand l'épaisseur ne défait aucun assemblage, l'encadré propose aussi l'épaisseur telle que saisie, en tête, nommée par son côté (« Vers l'extérieur » sur le côté d'un caisson, par exemple). Une pièce d'ensemble assemblée a les mêmes choix : l'ensemble est relié d'après le résultat (boîte recalée sur ses membres). À la souris, la face tirée décide : l'autre pièce à fleur s'allonge en direct, ou la poignée s'arrête si elle ne peut pas ; c'est vrai aussi pour une pièce d'ensemble assemblée tirée vers l'extérieur, et la boîte de l'ensemble suit (ADR 0060).

- Boîte d'un ensemble toujours recalée sur ses membres, sous-ensembles compris (ADR 0065, jv) : après une épaisseur choisie dans l'encadré, un sous-ensemble déplacé, une pièce déplacée à la souris, ou une pièce qui entre dans un ensemble, en sort ou en change, la boîte de l'ensemble puis celles de ses parents épousent exactement leurs membres. Pour un sous-ensemble, son Std Part avance et ses pièces reculent d'autant : rien ne bouge à l'écran. Elle n'a jamais de marge : une marge donnée à la main disparaît au geste suivant (sauf pour un ensemble dont une cote est pilotée par une formule). Si l'ensemble ne peut pas être relié, boîtes, positions et liaisons reviennent.

- Std Part d'un ensemble supprimé en gardant son contenu (« Non ») : l'objet ensemble est supprimé aussi, juste après, dans sa propre entrée d'annulation ; les pièces gardent leur place (ADR 0061, remplace ce point de l'ADR 0038).

- Poignées de taille redessinées en **étiquettes de cote** (ADR 0068, maquette K choisie par jv) : une seule étiquette par cote, à la couleur de son axe, avec le nom court de la cote (« Long. », « Larg. », « Ép. ») et sa valeur, mise à jour pendant qu'on tire. Elle est reliée à la face tournée vers la caméra ; chaque face a un rond peint à la couleur exacte de son étiquette, avec une petite double flèche dans la direction de son axe, et décalé du milieu de la face pour ne pas tomber sur les flèches de déplacement (les deux ronds d'un axe restent alignés). Une étiquette ne couvre ni un rond, ni une flèche, ni une autre étiquette. Au survol, la face qui va bouger s'allume. Un clic sur une étiquette met le curseur dans le champ de sa cote du panneau, valeur sélectionnée : il n'y a plus qu'à taper le nombre (glisser depuis l'étiquette tire toujours la poignée). Même dessin pour une pièce et pour un ensemble (fin des cubes et des doubles flèches). Une poignée **impossible** n'est plus cachée : elle est grisée, avec un cadenas, et son infobulle dit pourquoi (pièce en bois, « Cotes fixes », épaisseur d'un panneau, formule sur la cote ou sur la position) et comment faire ; un clic dessus ne fait rien. En interne : `gui/drag/geometry.py` devient `drawing.py`, le rayon de la souris et le point des poignées passent dans `core/magnet` (ADR 0021, point 2), et une traduction fautive retombe sur le texte français au lieu de lever.
- Répétition (ADR 0067, demande de jv) : « Dissocier la répétition » demande d'abord confirmation (« Annuler » par défaut, ou « Dissocier »), depuis la barre d'outils, le menu ou le panneau « Structure ».
- Répétition (ADR 0067, demande de jv) : « Dissocier la copie » devient « Dissocier la répétition ». Depuis la répétition ou n'importe laquelle de ses copies (y compris la pièce usinée d'une copie assemblée ou un membre d'un ensemble copie), toutes les copies gardent leurs valeurs et deviennent des pièces libres, avec leurs assemblages, puis la répétition est supprimée, en une seule annulation. Avant, seule la copie choisie était détachée, sans rien de visible à l'écran. Nouvelle icône (maquette 1 choisie par jv) : les tasseaux de « Répéter » et une pastille rouge au maillon coupé.
- Répétition : les copies sont nommées « Barreau (2) », « Barreau (3) »… au lieu de « Barreau 2 » (ADR 0067). Une copie d'un document plus ancien prend le nouveau nom quand son rang change ; un nom changé à la main est gardé.
- Pièce en bois : la marque du sens du fil, montrée avec le repère tant que le panneau est ouvert, est redessinée en double flèche évidée orange à tige en tirets (le signe ↔ des plans de débit : le fil n'a pas de sens). Elle est posée sur la face du dessus, le long de la plus longue bande de bois dans le sens du fil, centrée dans cette bande, avec une marge de 10 % à chaque bout et une taille qui suit la largeur de la bande. Avant, elle suivait l'encombrement et pouvait flotter hors du bois sur une pièce convertie qui n'est pas une boîte (en L, en biais, percée). La même flèche s'affiche aussi dans le panneau d'une pièce en bois ordinaire (sans le trièdre, que ce panneau montre déjà) : un seul code de repère, `part_axes`, sert aux deux panneaux.
- « Aligner deux faces » : les boutons « Centrer sur X, Y, Z » sont remplacés par une grille « Parallèle et aligner sur » (ADR 0066). Sur chaque axe X, Y, Z : un bouton « // » rend le grand côté de la pièce parallèle à cet axe (un seul axe à la fois), puis début, centre ou fin la place au même bord ou au même centre que l'autre face le long de cet axe. Aligner ne fait plus tourner la pièce sans « // ». La ligne de l'axe qui traverse les faces est grisée, avec une infobulle (au lieu d'un bouton sans effet). `api.align_faces` prend `layout={"parallel": "X", "X": "start", "Y": "center"}` à la place de `centered="XYZ"`.

- Coplanarité dans le panneau « Répéter » (ADR 0058, demande de jv) : le cadre des faces au ras est tracé dès l'ouverture d'une répétition existante ; les flèches des champs « Pas » et « Longueur » (et la molette, les touches haut et bas) s'arrêtent sur la valeur qui met une copie au ras d'une voisine quand elle est franchie à moins de 1 mm (voisine à 20 : 17,2 ; 18,2 ; 19,2 → 20 ; 21,2). Une valeur saisie au clavier n'est jamais modifiée.

- Pièce usinée : sa forme a désormais une carte des éléments (nommage topologique de FreeCAD 1.1, ADR 0056). Un lien d'un autre atelier vers une de ses faces ou arêtes (cote TechDraw, esquisse attachée, Assembly) suit l'élément quand on ajoute, modifie ou retire un assemblage, au lieu de garder un numéro qui peut viser un autre élément. Tests d'intégration `test_nommage_topologique`.

- Liste de débit, aperçu et exports CSV et PDF : quand des pièces n'ont pas de repère, une boîte d'avertissement propose de les numéroter automatiquement, de continuer sans repère ou d'annuler. Nouvelle fonction `api.count_unmarked_parts` (lecture seule).
- « Exporter la liste de débit (CSV)… » : le format (français : « ; » et virgule décimale, ou international) se choisit dans la boîte d'enregistrement, par un filtre à chaque format. Le français est présélectionné quand FreeCAD est en français, puis le dernier choix est retenu dans les préférences (issue #223).
- Ensemble : une cote que remplissent seules des pièces à plat (cadre à plat, planches empilées) change leur épaisseur, au prorata quand elles sont plusieurs (22 + 18 mm dans 40 mm deviennent 27,5 + 22,5 mm dans 50 mm) ; avant, la cote était refusée. Une pièce verrouillée, dessinée ou copie liée bloque toujours la rangée (#265, ADR 0062).
- Panneau « Structure » : la touche F2 renomme la ligne choisie, comme dans l'arbre de FreeCAD ; c'est l'entrée « Renommer » du menu contextuel, avec les mêmes refus (#265).
- L'infobulle des commandes qui attendent une sélection (assemblages, quincaillerie, ensembles, répétition, « Définir une distance », « Convertir en pièce en bois ») se termine par une ligne « Prérequis : … » qui dit quoi sélectionner, que le bouton soit grisé ou non (issue #221, ADR 0052).

### Corrigé

- « Dissocier la copie » restait grisée sur une copie assemblée : elle est affichée et choisie par sa pièce usinée, que la commande ne reconnaissait pas. La pièce usinée compte désormais pour sa copie (comme dans « Modifier la répétition »).
- Panneau « Répéter » : plus d'erreur « Internal C++ object (QLabel) already deleted » quand FreeCAD ferme le panneau pendant une mise à jour de l'aperçu.
- Répétition : un assemblage posé à la main sur une copie (queue d'aronde de la copie avec d'autres pièces, par exemple) ne suit pas la copie quand le nombre ou le pas change ; il devenait en erreur (« Les pièces se chevauchent… ») sans explication. La répétition le signale désormais, dans le panneau et dans la vue rapport, en nommant les assemblages et le remède : assembler la pièce d'origine, « Recopier les assemblages » le recrée sur chaque copie. Ces assemblages ne sont jamais supprimés.
- « Ajouter à l'ensemble » : une pièce ajoutée alors qu'elle dépasse de la boîte de l'ensemble l'agrandit jusqu'à la contenir (#265, ADR 0049 ; la boîte n'est jamais réduite) ; avant, la boîte gardait ses cotes sans rien signaler.
- Panneau de l'ensemble : une cote qui ne laisse plus la place à un assemblage ou à une quincaillerie (perçage au pas de 32 mm sur un côté devenu trop petit) est refusée sous les cotes, avec l'explication, et « OK » reste inactif jusqu'à une cote qui convient ; avant, seule la vue rapport le disait (#265).
- Libellé d'une quincaillerie posée sur une seule pièce : « Pieds : Dessous » au lieu de « Pieds : Dessous Dessous » (#265).
- Perçage au pas de 32 mm : le refus d'un côté trop petit dit « un rang de trous » et non « 1 rangs » (#265).
- Panneaux de tâche : après une erreur de recalcul pendant la saisie (valeur en cours refusée par un assemblage, par exemple « 3 » avant « 300 »), le panneau suivant ne s'ouvrait parfois pas (double-clic sans effet, `TypeError` sur `kindCombo` dans la vue rapport, environ une fois sur dix). La trace de la dernière erreur gardait en vie le panneau fermé et les enveloppes PySide de ses widgets ; ses cadres sont vidés avant d'ouvrir un panneau (`gui/error_frames.py`). Trouvé par le scénario QTest `scenario_modifier_piece_assemblee` en CI.
- Queue d'aronde : une largeur de griffe saisie sous 0,1 mm est refusée avec un message (« Griffes trop étroites »), au lieu d'être acceptée jusqu'à 0,001 mm.
- Fermer un document pendant qu'un panneau de création (pièce en bois, assemblage) est ouvert n'écrit plus d'erreur « Unknown document » dans la vue rapport : l'affichage d'un document déjà fermé est ignoré (trouvé par le scénario QTest `scenario_document_ferme`).
- Panneau « Structure » : supprimer la pièce brute d'une pièce déjà assemblée ne provoque plus d'erreur (`TypeError`) à chaque rafraîchissement du panneau ; la pièce usinée restante garde sa ligne (trouvé par le scénario QTest `scenario_suppression`, test d'intégration `test_brute_supprimee_la_piece_usinee_reste_dans_l_arbre`).
- Queue d'aronde : faute dans le message « pièce trop étroite » (« une angle » devient « un angle »).
- Compatibilité FreeCAD 1.1 : la boîte « repères manquants » de la liste de débit utilise `exec()` (`exec_()` est obsolète en PySide6).
- Compatibilité FreeCAD 1.1 : `positioned` reconnaît les éléments d'origine (`App::Plane`, `App::Line`, `App::Point` cités par l'`App::Origin`) sans le type `App::OriginFeature`, supprimé en 1.1. Sans cela, ces éléments, rangés dans le groupe du Std Part, auraient été « remis en place » en écrivant leur `Placement` quand un Std Part est déplacé.
- Panneau « Structure » : régression de #208, la transparence de sélection (50 %, bleu clair) n'apparaissait plus pendant une tâche. Elle est de nouveau posée dès le clic de ligne, en même temps que la transparence d'édition (60 %) de la pièce éditée, les deux indépendantes (l'édition prime sur le même objet). Elle est écrite dans la transaction du panneau puis retirée avant sa validation ou son abandon : aucune teinte dans l'historique d'annulation (Ctrl+Z/Ctrl+Y) ni dans le fichier, y compris enregistré pendant la tâche ; une tâche d'un autre atelier garde la pose différée (ADR 0046). Ctrl+Z / Ctrl+Y rejouent la valeur d'affichage du moment : elle est corrigée après coup (`slotRedoDocument`). Limite : un calque d'édition reposé par un enregistrement pendant la tâche est écrit dans la transaction (comportement antérieur inchangé).
- Fusion de `main` (répétition de pièces et d'ensembles, ADR 0043 et 0044, ensemble à la souris) dans le jalon du panneau « Structure » : les deux comportements sont gardés. La teinte des pièces d'origine du panneau « Répéter » passe par les calques d'affichage (`ORIGIN_LOOK`, repose après une transaction abandonnée), `release_furniture` et `release_repeat_links` vivent dans `features/furniture_detach.py`, le panneau montre les copies comme des pièces et l'objet Répétition sous « Autres objets de l'atelier » en attendant le lecteur de répétitions (m5).
- Panneau « Structure » : les pieds, coulisses, LR32, faux tenons, assemblages et Distances dont les pièces sont hors ensemble (ou dans des ensembles sans ensemble commun) n'apparaissaient nulle part, car ils n'étaient lus que sous un ensemble. Ils forment désormais un nœud replié « Assemblages (N) » à la racine (menu, suppression, renommage, double-clic, sélection et icônes comme sous un ensemble) ; tout autre objet de l'atelier encore invisible est montré sous « Autres objets de l'atelier (N) ». Invariant testé : tout objet de l'atelier est dans l'arbre, une seule fois (ADR 0046).

### Retiré

- Menu « Épaisseurs standard » du panneau d'une pièce : le sous-menu « Formats de panneau » (et « Ajouter un format… ») est retiré, ce menu ne propose plus que des épaisseurs (jv, 2026-11-26, ADR 0028 modifié). Les formats enregistrés restent dans `dimensions.json`.
- Sélection par ensemble dans la vue 3D et « drill down » (ADR 0048, abandonné à la demande de jv le 2026-11-13) : un clic dans la vue 3D sélectionne de nouveau la pièce touchée, le double-clic ne descend ni ne remonte plus dans les ensembles (il ouvre toujours le panneau de la pièce, ADR 0018). Les cotes du parent à l'enveloppe (ADR 0049) sont conservées.

### Ajouté

- Plans cotés (issue #153, ADR 0053) : commande « Plan de l'ouvrage » (barre « Plans ») qui crée ou refait une page TechDraw standard : face, coupe verticale (A-A, à droite) et coupe horizontale (B-B, dessous) au milieu du meuble, et perspective, centrées au-dessus du cartouche à la plus grande échelle normalisée qui tient sur la feuille, trois cotes hors tout qui suivent le modèle, cartouche rempli (ouvrage, matériau, échelle, date, auteur ; client et numéro de devis facultatifs, gardés à la relance). Format et sens de la feuille réglables dans la configuration (`DrawingPageFormat`, `DrawingPageOrientation`, A3 paysage par défaut ; auteur `DrawingAuthor`) et dans le panneau. Gabarits de page de l'atelier (A4 à A0, paysage et portrait, cartouche en français) générés par `tools/generer_gabarits.py` dans `resources/templates`, un gabarit ISO de TechDraw à défaut ; rien n'est installé dans FreeCAD ni aucune préférence de TechDraw modifiée ; une page modifiée à la main est conservée. « Exporter le plan (PDF)… » écrit la page sélectionnée par TechDraw (écriture atomique). Script : `make_overall_drawing(doc, objets, DrawingOptions(...))`. Commande « Plans de pièce » (lot P-c) : une page par pièce distincte (même matériau, mêmes cotes, mêmes usinages), dessinée dans son repère (face, chant, bout, perspective) avec longueur, largeur et épaisseur cotées, tableau des usinages lus dans les plans des assemblages (perçages avec diamètre, enlèvements et ajouts avec leur taille, face d'entrée, profondeur, position depuis le coin bas gauche de la face) et quantité au cartouche ; script `make_part_drawings(doc, objets)`. Commande « Vue éclatée » : page TechDraw avec la perspective de l'ouvrage dont chaque pièce s'écarte du centre (forme éclatée dans un `Part::Feature` masqué, refaite à chaque relance) ; script `make_exploded_drawing(doc, objets)`.
- Finition des chants, lot CH-a (#5, ADR 0029) : règles pures des profils d'arête (12 arêtes par
  code local, chanfrein, quart de rond, arête cassée, gorge, demi-rond, bec-de-corbin, doucine) et
  section balayée `Extrusion`.
- Finition des chants, lot CH-b (#5, ADR 0029) : objet `EdgeProfile`, propriété `Finishes` de la pièce
  usinée (modèle 2, migration sans perte), profils soustraits avant les assemblages, avertissement
  « le profil touche l'assemblage X », fonctions `add_edge_profile`, `remove_edge_profile` et
  `edge_profiles_of` de l'API.
- Profils d'arête sur toute pièce dessinée (#5, ADR 0063, maquette A choisie par jv) : une pièce
  en bois tirée d'un corps PartDesign, même en L, en biais ou percée, reçoit un profil sur ses
  arêtes droites. Les arêtes sont désignées par leur nom FreeCAD (`EdgeRefs`, lien suivi par le
  nommage topologique) : le profil suit son arête quand l'esquisse change. Chanfrein, quart de
  rond et gorge à tout angle saillant de 30° à 150° ; demi-rond, bec-de-corbin et doucine à angle
  droit. Arête rentrante, courbe ou entre faces courbes refusée avec sa raison ; pièce sans noms
  d'éléments stables (primitive, forme importée) refusée. Une arête perdue (coupée en deux par une
  modification du corps) est signalée dans la vue rapport et le panneau sans bloquer la pièce
  usinée. Panneau : un clic sur une face prend tout son contour, un clic sur une arête prend ses
  arêtes tangentes (Alt+clic : elle seule), second clic pour retirer ; une ligne par arête de sa
  propre couleur, la même dans la vue 3D, avec longueur et angle, et une croix rouge qui la retire
  seule. Profil en modèle 2 (`EdgeRefs` vide à la migration ; une version plus ancienne de
  l'atelier refuse un profil enregistré en modèle 2) ; `api.add_edge_profile` accepte des noms
  `"Edge7"`. Noms relus dans un document bornés (64 arêtes, sans doublon).
- Finition des chants, lot CH-c (#5) : commande « Finition des chants » et panneau (famille, cote A,
  arêtes choisies d'après la face, l'arête ou le sommet sélectionné, cote B
  seulement si la famille la demande, arête cassée = quart de rond 1 mm par défaut),
  aperçu en direct, modification au double-clic sur le profil, `set_edge_profile` dans l'API.
  Une pièce en bois à forme dessinée est acceptée quand sa forme est une boîte (jugée sur
  l'encombrement exact : une copie ou un corps dessiné de biais n'est plus refusé).
  La commande est active sans sélection (on désigne pièces, faces ou arêtes dans la vue 3D).
  Liste « Pièces concernées » : une carte par pièce (couleur, nom, nombre d'arêtes, croix), un
  profil par pièce dans une seule entrée d'annulation, arêtes choisies sur un patron déplié ou
  une boîte en perspective (faces cachées hachurées « cachée »), bascule mémorisée ; arêtes
  choisies mises en valeur dans la vue 3D à la couleur de chaque pièce (incrustation, rien dans
  le document).
- Coplanarité (ADR 0058, demande de jv) : pendant un glissement par une flèche (déplacement ou copie Ctrl), une face qui arrive au ras d'une face d'un autre meuble s'y aimante et les deux faces s'allument en magenta, comme l'aimantation ; une poignée montre aussi les faces au ras. Dans le panneau « Répéter », les faces des copies au ras d'une pièce voisine sont tracées à chaque saisie : on voit quand le pas est le bon. Maj coupe l'aimant comme avant.
- Commande « Aligner deux faces » (clic droit sur deux faces de deux objets) : un panneau aligne la seconde pièce en direct, avec la position automatique (au ras ou face contre face, la plus petite rotation), au ras, face contre face ou d'équerre, un décalage sur les trois axes de la face de référence, un déplacement libre ou sur un seul axe (X, Y ou Z, sans rotation), trois boutons « Centrer sur X, Y, Z » (les trois d'un coup confondent les centres des deux faces ; la pièce est aussi rendue parallèle à l'autre), un bouton « Inverser » (échange la pièce pilotée et la pilotante) et « Annuler » qui remet tout en place. Nouvelle fonction `api.align_faces(first, second, mode="auto", offset=(0, 0, 0), axis=None, centered="")` (ADR 0054).
- Répétition des pièces en bois à forme libre (ADR 0050) : une pièce convertie depuis un corps FreeCAD (`ShapedPart`) se répète seule ou dans un ensemble. La copie est une `ShapedPart` qui lie le même corps (jamais copié ni modifié) ; `SourceAxes`, `ProfileThickness`, matériau, fil, surcotes et `Placement` suivent la source par expression, `SolidIndex` et `SolidSignature` sont copiés par valeur, `Length`, `Width` et `Thickness` restent des sorties du recalcul, sans expression. Dissociation, suppression, assemblages, ensembles et liste de débit comme pour une pièce de bois ; la commande « Convertir » ignore les copies liées (`converted_part_of`). Tests unitaires et d'intégration (`test_repetition_pieces_en_bois`).
- Cotes du parent à l'enveloppe de ses membres (ADR 0049) : après un déplacement ou une rotation
  d'un sous-ensemble, et dès la création d'un ensemble autour d'un ensemble tourné, la boîte de
  l'ensemble de plus haut niveau est exactement l'enveloppe de ses membres, sans marge (rotation
  comprise, copies d'une répétition comprises), sans rien déplacer ; elle grandit ou rétrécit. Un parent dont une
  répétition « Suivre le redimensionnement » ou une formule lit les cotes n'est pas recalé.

- Panneau « Structure » et répétitions (ADR 0046 lot 4 complet, ADR 0043 et 0044, solde m5) : le vrai lecteur (`features/structure_repetitions.py`) remplace le point d'extension vide. Une répétition est une ligne « <nom> ×N » dépliable en ses copies, à la racine ou dans l'ensemble de sa source ; les copies ne sont plus montrées comme pièces ordinaires (aucun doublon) ; une copie d'ensemble (ensemble complet avec Std Part) porte son contenu sous sa ligne, ses membres copiés y restent et son Std Part n'est jamais montré. Double-clic sur la répétition ou une copie : « Modifier la répétition » (aussi pour une copie d'ensemble). Menu : « Modifier la répétition », « Renommer » (la répétition aussi, `api.rename`), « Dissocier la copie » (une transaction), « Supprimer » ; une copie ou une répétition ne se glisse pas, ne se range pas et ne reçoit aucun dépôt. Sélectionner la répétition met toutes ses copies en transparence (une copie d'ensemble : toutes ses pièces). Tests unitaires (`test_structure_repetitions`), d'intégration avec de vraies répétitions de pièces et d'ensembles et de contrôle d'interface (`verifications_structure_repetition`).
- Panneau « Structure », revue finale (ADR 0046) : « Inverser » compte comme une modification de la tâche (le filtre ne tient plus « lecture seule » pour du calculé : un clic de ligne n'abandonne plus la transaction et le double-clic propose la boîte) ; la transaction n'est abandonnée qu'à l'ouverture du panneau. La transparence de sélection n'est ni posée ni retirée tant qu'une transaction est ouverte : elle est différée à la fermeture de la tâche (aucune teinte enregistrée dans l'historique d'annulation ni dans le fichier). Un objet supprimé reçoit son origine avant l'oubli (Ctrl+Z ne le recrée plus teinté) ; une erreur d'un objet à l'enregistrement n'interrompt plus la restauration des autres ; un enregistrement échoué est réparé à la demande suivante ; clés `(document, nom)`. Couleurs partagées dans `core/colors`, `verbatim_text` tronque les libellés démesurés, `choose` du panneau est un paramètre, `PartsPreview` exige ses calques. Limite documentée : fichiers de récupération automatique. Mineurs soldés : icônes mises en cache (`reset_icons`), ensembles d'un cycle de fichier abîmé gardés comme racines (`core/structure_roots`), notifications des documents non actifs ignorées, `build_structure(source, extras, titles)` sans `joints_title`, vérification du garde « ensemble d'accueil supprimé », tests de câblage lisant le source remplacés par les contrôles GUI, fichiers de test de plus de 400 lignes scindés. Reste dans `docs/corrections-mineures.md` : S7 (mesure sur 1 000 objets).
- Panneau « Structure » : cliquer une ligne rend sa pièce (un ensemble : toutes ses pièces ; un assemblage ou une quincaillerie : ses deux pièces) transparente et teintée de bleu clair (50 %), d'une autre couleur que la transparence de la tâche en cours (60 %, couleur d'origine). Les deux coexistent sur des calques indépendants (`core/display_layers`, `gui/display_layers`) qui retiennent l'état d'origine une fois : l'édition l'emporte sur le même objet, aucun calque ne restaure ni n'écrase l'autre, et rien d'éphémère n'est enregistré (écriture hors transaction, origine rendue avant l'enregistrement du document, objet supprimé et document fermé oubliés, rendu à la désélection, au masquage du panneau et à la fermeture de la tâche). Les flèches de déplacement et anneaux de rotation s'activent avec une ligne choisie comme avec une sélection en 3D (contrôlé, aucun changement nécessaire). Double-clic sur une ligne pendant une tâche de l'atelier : sans modification elle est fermée puis la pièce s'ouvre ; avec des modifications, une boîte propose « Appliquer les modifications », « Annuler les modifications » ou de poursuivre (Échap) ; une tâche d'un autre atelier est refusée avec un message (`core/task_switch`, `core/document_state`, ADR 0046).
- Panneau « Structure » : un nœud replié « Quincaillerie (N) » sépare des « Assemblages (N) » les objets du commerce de l'ADR 0033 (pieds, coulisses, LR32 ; tourillons, faux tenons et biscuits restent des assemblages), sous chaque ensemble et à la racine pour ceux sans ensemble ; tenon-mortaise, rainure-languette, feuillure, mi-bois, queue d'aronde, onglet, tourillons, faux tenons, biscuits et Distances restent des assemblages. Table pure `core/structure_hardware.py`. Chaque ligne a l'icône de son type précis (celle de la commande de l'assemblage, la Distance, la pièce en forme) ; nouvelle icône « Quincaillerie » générée par `tools/generer_icones.py`. Mêmes actions que les assemblages (sélection, double-clic, suppression, renommage, pas de glisser).
- Panneau « Structure » : une icône sur chaque ligne selon son genre (ensemble, pièce, assemblage et groupe « Assemblages », répétition, liste de débit, autre objet), avec les icônes de l'atelier ; deux nouvelles icônes (Répétition, Autre objet) générées par `tools/generer_icones.py`. Le panneau s'ouvre par défaut à l'activation de l'atelier (en onglet avec la vue combinée, sans prendre le focus), sauf si l'utilisateur l'a fermé : le choix est mémorisé dans les préférences de l'atelier. Pas d'icône distincte pour la pièce en forme ni pour la Distance (le genre de ligne ne les distingue pas).
- Panneau « Structure » : une pièce assemblée à une pièce qui reste ailleurs n'est plus refusée mais rangée à l'endroit cohérent le plus proche, et le panneau dit où elle est allée (ADR 0046, décision de jv). FreeCAD range toute la fermeture de liens dans le Std Part d'arrivée, donc deux pièces assemblées restent dans le même ensemble : déposer P (assemblée à Q, dans A) sur un sous-ensemble S de A la laisse dans A ; déposer P et Q ensemble les met dans S ; déposer P sur A alors que Q est dans S de A la met dans S ; créer un sous-ensemble avec P seule ne crée rien (P reste dans A, refus expliqué), avec d'autres pièces il ne reçoit qu'elles. Le refus ne reste que sans rangement cohérent (autre branche). Un seul critère pur (`core/assembly_scope.destination`), partagé par `decide_drop`, `decide_create` et l'api (`add_to_furniture`, `make_furniture`, qui renvoient l'avertissement).
- Panneau « Structure » sur `main` (ADR 0046, ADR 0038) : le panneau repose sur le Std Part par ensemble. Ranger dans un ensemble, sortir de l'ensemble et créer un sous-ensemble passent par `adopt`, `leave` et `check_assembled` (les pièces changent de Std Part sans bouger, Ctrl+Z rétablit tout, y compris sous FreeCAD 1.1.3 : les propriétés de membre sont gardées, état d'« orphelin »). Critère unique de l'assemblage vers l'extérieur (`core/assembly_scope`) partagé par les décisions du panneau et le contrôle de l'api : les deux pièces assemblées doivent se retrouver dans le même ensemble (FreeCAD range la fermeture de liens dans le Std Part) ; voir l'entrée « parent le plus proche » ci-dessus. « Renommer » passe par la nouvelle `api.rename` (contrôle, refus traduit, brute d'une pièce usinée). La commande « Retirer de l'ensemble » garde les propriétés de membre comme « Sortir » du panneau. `gui/` n'importe plus `shiboken6` (signal `destroyed` de l'arbre, test d'interdiction).
- Panneau « Structure » (ADR 0046, lot 4) : la liste de débit est une ligne (son tableur n'apparaît pas) ; les objets d'autres ateliers sont repliés sous « Autres objets (N) », en lecture seule (on peut les sélectionner, jamais les ouvrir, renommer, ranger ni supprimer d'ici ; un dépôt dessus est refusé) ; sont montrés les seuls objets de premier niveau (rien ne dépend d'eux) qui ne contiennent ni ne lisent aucun objet de l'atelier, hors Origines : Body, esquisses, Std Part et opérandes restent cachés. Une répétition s'affiche en une ligne « <nom> ×N » dépliable en ses copies, qui ne sont plus à plat, ne se glissent pas hors d'elle et ne reçoivent aucun dépôt ; l'objet Répétition (ADR 0043) n'étant pas dans cette branche, la lecture passe par un point d'extension (`features/structure_repetitions.py`, lecteur vide pour l'instant : aucune ligne « ×N » tant que le type n'existe pas). Aucune modification de l'arbre natif ni du document.
- Panneau « Structure » (ADR 0046, lot 3) : menu contextuel (Ouvrir, Renommer, Ajouter à l'ensemble, Sortir de l'ensemble, Créer un ensemble ou un sous-ensemble depuis la sélection, Supprimer ; les entrées impossibles sont grisées, la raison en infobulle) et glisser-déposer d'une pièce ou d'un sous-ensemble sur un ensemble (le ranger), sur le vide ou une pièce hors ensemble (le sortir). Tout passe par l'api de l'atelier (`add_to_furniture`, `remove_from_furniture`, `make_furniture`, ADR 0037) en une seule transaction annulable d'un Ctrl+Z ; « Supprimer » lance la suppression de FreeCAD, donc les mêmes fenêtres que l'arbre natif (fenêtre « assemblage lié », `onDelete` de l'ensemble). Un dépôt refusé est expliqué et ne change rien : pièce assemblée à une pièce qui ne partirait pas avec elle (ADR 0026), cycle d'ensembles, élément absent du document actif, panneau de tâche ouvert. Décisions pures dans `core/structure_actions.py` et `core/structure_menu.py`, lecture du document dans `features/structure_facts.py`. L'arbre natif n'est pas modifié et le document ne reçoit aucun objet en dehors des effets de l'api. Api : `add_to_furniture(..., move=True)` (changer d'ensemble) et `remove_from_furniture(..., keep_properties=True)` (sortir) gardent les propriétés de membre au lieu de les retirer puis recréer, ce que FreeCAD 1.1 n'annule pas correctement ; la création d'un sous-ensemble depuis des membres (ADR 0037) fait de même, et `remove_from_furniture` sans option est inchangé.
- Panneau « Structure » (ADR 0046, lot 2) : il se rafraîchit seul quand le document change (notifications regroupées, arbre inchangé non reconstruit, état déplié conservé), la sélection est synchronisée dans les deux sens avec FreeCAD (arbre natif et vue 3D ; la brute compte pour sa pièce usinée, pas de rétroaction) et le double-clic ouvre le même panneau de tâche que l'arbre natif. Les observateurs ne sont posés que tant que le panneau est visible. Logique pure dans `core/structure_sync.py`. Toujours en lecture seule du modèle (menu contextuel et glisser-déposer : lot 3).
- Panneau ancré « Structure » en lecture seule (ADR 0046, lot 1) et commande « Structure » (thème « Vue ») : un nœud par ensemble (sous-ensembles en enfants), ses pièces (la brute et la pièce usinée forment une ligne), un nœud replié « Assemblages (N) » (assemblages, quincaillerie, Distances) et les pièces hors ensemble à la racine. L'arbre de FreeCAD n'est pas modifié et le document ne reçoit aucun objet. Modèle d'arbre pur dans `core/structure_tree.py`.
- Répétition jusqu'à une butée (ADR 0047, accepté) : dans les modes « nombre sur une longueur » et « pas sur une longueur », la longueur de chaque axe peut être calculée jusqu'à une face, un sommet ou une pièce entière choisis dans la vue 3D (bouton « Butée… » par axe, une butée par axe en grille) ; la longueur suit la butée déplacée ou redimensionnée, une butée supprimée laisse la dernière longueur avec un avertissement. Nouvelle case « Déduire l'épaisseur de la pièce » pour tous les modes sur une longueur (cochée par défaut, comme avant : la dernière copie arrive à fleur ; décochée : elle commence à la fin de la longueur). API `Stop`, `stops=` et `deduct_thickness`.
- Répétition en grille X × Y × Z (ADR 0045, proposé) : un seul mode de saisie, une ligne par axe (nombre, pas ou longueur, sens), 4 × 3 sur X et Y = 11 copies, 100 copies au plus au total ; chaque copie est repérée par sa cellule (`RepeatCell`), de sorte que changer le nombre ou le pas d'un axe garde les copies et leurs assemblages ; assemblages par cellule, ensembles en grille, « Suivre le redimensionnement » axe par axe, chevauchement par axe puis pour la grille, panneau à trois lignes X, Y, Z avec aperçu de toutes les copies ; la répétition à un axe reste valable.
- Répétition d'un ensemble et Std Part (ADR 0044, fusion avec l'ADR 0038) : une copie d'ensemble a son
  propre Std Part, créé comme celui d'un ensemble neuf et rangé dans le conteneur de celui de la
  source (dans celui de la copie du parent pour un sous-ensemble, règle `carried`) ; ses membres
  copiés y entrent à la même place que dans la source, son `Placement` suit celui du Std Part de la
  source (Base + pas, rotation) : déplacer ou tourner la source à la souris entraîne les copies.
  Dissocier laisse à la copie son Std Part ; réduire le nombre, supprimer la copie ou la source
  dans l'interface ne laisse pas de Std Part orphelin (`release_furniture`) ; `Source`, `Repeat`,
  `RepeatSource` et `RepeatJoint` deviennent des liens globaux.
- Répétition : la commande « Répéter » accepte aussi les ensembles ; une répétition créée par script reçoit son icône et son double-clic.
- Répétition (lot R-d) : Ctrl + glisser une flèche copie la pièce (copie liée, un pas = la distance du glissement) et ouvre aussitôt « Modifier la répétition » ; Échap annule ; Maj coupe toujours l'aimantation.
- Répétition : ensembles (lot R-b3, ADR 0044). Les copies d'une pièce membre entrent dans l'ensemble avec les mêmes options ; la case « Suivre le redimensionnement » répartit les copies sur la cote de l'ensemble ; un ensemble ou un caisson se répète avec tous ses membres et ses assemblages, et se dissocie en bloc.
- Répétition de pièces (ADR 0043, lot R-c) : commandes « Répéter », « Modifier la répétition » et « Dissocier la copie », panneau avec aperçu en direct des copies dans la vue 3D, avertissement de chevauchement, refus affichés, icône et double-clic de l'objet Répétition, nouvelles icônes ; le bouton « OK » du panneau d'assemblage se grise enfin quand l'assemblage est en erreur.
- Répétition (ADR 0043, lot R-b2) : assemblages recopiés quand `CopyJoints` est vrai (modifiable par `edit_repeat`) : entre les copies homologues si les deux pièces sont répétées, entre la copie et la pièce fixe sinon (une traverse reçoit un tenon par copie), ignorés si aucune pièce n'est répétée, non recopiés s'ils sont impossibles (voir « Corrigé ») ; paramètres de chaque assemblage enfant en expressions sur ceux de l'origine, lecture seule, lien `RepeatJoint` ; copie ajoutée ou retirée, dissociation de la copie ou suppression de l'origine suivent. Une pièce usinée choisie comme source répète sa pièce brute.
- Répétition (ADR 0043, lot R-b1) : objet `Repeat` (sans forme) et copies liées de **pièces de bois** par expressions natives (cotes, matériau, sens du fil, surcotes, placement + k pas), API `make_repeat`, `edit_repeat` (ajoute ou retire les dernières copies), `dissociate` et `repeat_of`, chacune en un bloc annulable ; supprimer la répétition ou la source dissocie les copies. Pas encore d'assemblages, d'ensembles ni de commande (lots R-b2 et R-c).
- Répétition (ADR 0043, lot R-a) : calcul pur de la répétition linéaire dans `core/repeat/` (nombre et pas, nombre sur une longueur, pas sur une longueur, inversion, bornes à 100 copies, chevauchement signalé) ; cercle et trajet réservés. Pas encore d'objet ni de commande.
- Ensemble à la souris, vue 3D et panneau (EN-c et EN-d, ADR 0038) : un ensemble sélectionné seul
  dans l'arbre (ou dont le panneau est ouvert) est dessiné en transparence avec six doubles flèches
  de face (taille, aimant de 10 px sur les voisines, cote et message de refus près de la souris,
  aperçu des brutes à 10 Hz au plus), trois flèches de déplacement et trois anneaux de rotation
  (15°, Maj libre, angle affiché), en transactions « Redimensionner l'ensemble », « Déplacer
  l'ensemble » et « Tourner l'ensemble » (un Ctrl+Z, Échap, transaction du panneau s'il est
  ouvert). La session de glissement passe par une abstraction `Target` (pièce, ensemble) sans
  changer le comportement des pièces. Sans Std Part propre : ni flèches ni anneaux, faces avant,
  gauche et basse refusées avec la raison. Le panneau de l'ensemble a trois champs d'angle
  (-360 à 360, forme canonique en fin de saisie, grisés avec infobulle si l'ensemble est lié par
  son parent ou sans Std Part propre), relit cotes et angles après un geste, et la case « Cotes
  fixes » d'un sous-ensemble (Q7).
- Ensemble à la souris, règles et écriture (EN-a et EN-b, ADR 0038) : `core/furniture` donne la
  disposition d'une boîte d'ensemble (`furniture_layout` : six poignées de face, trois flèches
  au centre, trois anneaux, réutilisant `core/magnet` et `core/rotation`) et `resized_box` (face
  opposée fixe, cote minimale 0,1 mm). `features/furniture_drag` écrit le geste : `begin_furniture_drag`
  (Memento), `resize_furniture_to` (cotes absolues par le chemin du panneau, brutes seules
  recalculées, arrêt à la dernière valeur permise avec message en cas de refus), `move_furniture_by`,
  `rotate_furniture_by` et `rotate_furniture_to` (`Placement` du Std Part, rotation autour du
  centre de la boîte), `restore` (Échap) et `end_furniture_drag` (recalcul complet, avertissements,
  liaison du parent pour un sous-ensemble). Sans Std Part propre, déplacement et rotation sont
  refusés. Façade : `api.move_furniture` et `api.rotate_furniture`. « Cotes fixes » d'un
  sous-ensemble : lecture par les liaisons vérifiée et testée (Q7).
- Std Part d'ensemble (EN-e, ADR 0038) : chaque ensemble, gabarit Caisson compris, est rangé à sa
  création dans un Std Part (`App::Part`, « {ensemble} (Std Part) ») avec ses pièces, pièces
  usinées, assemblages et Distances, sans rien déplacer à l'écran ; une pièce ajoutée y entre, une
  pièce retirée en sort à la même position (une pièce assemblée à un membre qui reste garde le
  Std Part). Un sous-ensemble a son propre Std Part, rangé dans celui du parent : son `Origin`
  vaut (0, 0, 0), le parent lie le `Placement.Base` de ce Std Part. Pas de reprise des anciens
  documents. Essai sur FreeCAD 1.1 dans l'ADR 0038.
- Panneau d'assemblage : le bouton « Inverser » reste visible mais grisé, avec une infobulle qui explique pourquoi, quand l'inversion n'a pas de sens (mi-bois, onglet, tourillons, faux tenons, biscuits) ou que les rôles échangés rendraient l'assemblage impossible (ex. tenon-mortaise en biais : l'infobulle donne la raison).
- Perçage LR32 : un seul objet perce le côté et le montant opposé en miroir (`GuestPart`, case « Montant opposé aussi », cochée par défaut) : un réglage change les deux côtés ; la tablette ne s'aimante plus que sur le dessus des taquets (plus sur le haut du trou).
- Perçage LR32 : taquets ronds (tige et saillie d'un tenant) ; rangs du montant opposé aux mêmes hauteurs que ceux du côté (tablette de niveau même si les montants ne partent pas du même bas) ; un assemblage ajouté ou retiré après le perçage sur le côté ou le montant opposé recalcule le perçage (et suit les pièces ajoutées depuis).
- Double-clic dans la vue 3D : plus d'erreur « Internal C++ object already deleted » quand la zone d'affichage vient d'être détruite (clic ignoré).
- Panneau d'assemblage : « OK » est grisé et refusé (message) tant que l'assemblage est en erreur ; « Annuler » reste possible.
- Entrées utilisateur : le pas du perçage est refusé sous diamètre + 2 mm (saisir un pas à la main pouvait figer FreeCAD), tout plan d'usinage est plafonné à 1000 formes, et les champs des panneaux d'assemblage s'appliquent en fin de saisie. Nouvelle norme « Entrées utilisateur » dans `CONTRIBUTING.md`.
- Perçage LR32 : en déplaçant une tablette, son dessous s'aimante sur le dessus de taquet de n'importe quel rang de trous (et plus seulement sur l'ancien taquet) ; le taquet suit la tablette.
- Perçage LR32 : la commande perce la face et la zone (entre deux pièces assemblées au côté) où l'on a cliqué (propriété « Hauteur de la zone percée », 0 : la plus grande zone) ; le bouton « Inverser » du panneau perce l'autre face.
- Faux tenons et biscuits en automatique : le premier et le dernier sont à 50 mm des bords (au milieu sur un contact plus court) et à 150 mm au plus l'un de l'autre, comme l'usage courant (avant : jusqu'au bord, une mortaise tous les 60 mm). La liste devient « Taille standard » (sans la marque) et l'entrée « Automatique » indique la taille choisie ; elle se masque avec la case « Taille personnalisée ».
- Perçage LR32 : la face percée est la face intérieure (contre laquelle sont posées des pièces), les trous s'arrêtent aux pièces assemblées au côté (fond, dessus) avec 64 mm de marge, un taquet est posé sous chaque tablette libre, et le déplacement d'une tablette s'aimante entre son dessous et le dessus plat du taquet. Un réglage « Auto » à 0 ne refuse plus les pieds ni le perçage.
- **Perçage LR32** (`make_shelf_pins`, commande « Perçage LR32 et taquets », une seule pièce : un côté de caisson debout) : deux colonnes de trous de 5 mm au pas de 32 mm, à 37 mm des bords et 64 mm du haut et du bas, autant de rangs que le côté en reçoit ; les **taquets de tablette** (acier) sont posés dans un rang au choix (rang du milieu par défaut) et comptés dans la liste de débit. Références génériques `taquet-tablette-5` et `taquet-tablette-8`.
- Faux tenons et biscuits : les planches qui se touchent **face contre face** sont acceptées (le plus long côté du contact porte la longueur de la mortaise), en plus du bout et du chant.
- Faux tenons et biscuits rangés avec les assemblages. **Faux tenons** : mortaise à bouts demi-ronds comme les Domino de Festool, taille choisie dans la liste Festool (4 x 20 à 10 x 50 mm, ou « Automatique », par défaut) ; la case « Taille personnalisée » masque la liste et montre les cotes à saisir. **Biscuits** : forme de lamelle Lamello, taille choisie dans la liste (n° 0, 10, 20 ou « Automatique »), sans taille personnalisée. Dans l'API, `size=` choisit la taille ; `reference=` en tire la taille ; des cotes données (`thickness`, `along`, `total_depth`) passent un faux tenon en taille personnalisée.
- Barre d'outils et menu de l'atelier regroupés par thème : Pièces, Assemblages, Quincaillerie, Ensembles, Liste de débit (une barre d'outils chacun, séparés par un trait dans le menu). Icônes des faux tenons, des biscuits et des coulisses redessinées (la pièce seule, sans planches), et celle des pieds.
- Quincaillerie, lots Q-e (pieds) et Q-f (coulisses) (#159, ADR 0033) : **pieds de caisson
  réglables** (`make_foot`, une seule pièce : grille de pieds sous un panneau couché, logements de
  tige percés, embase et tige rapportées) et **coulisses de tiroir à billes** (`make_drawer_slide`,
  entre un côté de caisson et un côté de tiroir face à face avec un jeu : longueur du commerce de
  250 à 600 mm, hauteur réglée, avant-trous au pas de 32 mm dans les deux côtés). Références
  génériques au catalogue (`pied-caisson-m10-50`, `coulisse-billes-450`…), commandes, icônes et
  décompte dans la liste de débit. Les pieds ont une matière, plastique (par défaut : vissé, sans tige ni perçage, vis non modélisées) ou bois (tige percée dans le panneau), qui colore le pied et figure dans la liste de débit. Charnières à cuvette et vis restent à faire. Une coulisse se pose même si les côtés se touchent ou se chevauchent ; une fenêtre propose alors de réduire le tiroir ou d'élargir le meuble du jeu qui manque (`api.slide_shortfall`, `api.make_room_for_slide`).
- Quincaillerie, lots Q-c et Q-d (#159, ADR 0033) : deux nouveaux assemblages, **faux tenons**
  (type Domino) et **biscuits**, avec une mortaise plate dans chaque pièce, taille du commerce
  choisie automatiquement d'après le contact (au plus un tiers de l'épaisseur), nombre,
  décalage et jeu de fond réglables, commandes, icônes et fabriques `make_loose_tenons` et
  `make_biscuits`. Le paramètre `reference` des fabriques `make_dowels`, `make_loose_tenons` et
  `make_biscuits` prend l'identifiant d'une référence du catalogue (ex. `domino-8x50`) et fixe
  les cotes du commerce. La liste de débit compte les faux tenons et les biscuits (taille et
  largeur) avec les tourillons ; l'en-tête « Diamètre (mm) » du CSV devient « Diamètre ou
  épaisseur (mm) ».
- Quincaillerie, lots Q-a et Q-b (#159, ADR 0033) : catalogue de références du commerce en JSON
  strict (`quincaillerie.json`, format 1), lu avec les mêmes garde-fous que les matériaux,
  entrées invalides ignorées une à une avec anomalie, sources fusionnées par identifiant (la plus
  proche de l'utilisateur l'emporte), familles génériques et cotes bornées. Catalogue intégré
  minimal saisi à la main : tourillons, faux tenons Domino, biscuits Lamello, vis à bois,
  charnière à cuvette et coulisse génériques. Aucun accès réseau.
- Pièces proches à l'assemblage (demande de jv, 2026-11-07, ADR 0039) : si les deux pièces
  sélectionnées ne se touchent pas mais sont écartées de 20 mm au plus, une fenêtre propose de
  déplacer une pièce jusqu'au contact, de l'agrandir jusqu'au contact ou d'annuler ; le
  rapprochement et l'assemblage forment une seule entrée d'annulation (`api.closing_options`,
  `api.close_gap`).
- Taille initiale d'une nouvelle pièce limitée par les collisions (demande de jv, 2026-11-07) : à
  l'ouverture du panneau « Nouvelle pièce de bois », longueur, largeur puis épaisseur sont ramenées
  au jeu libre avant les autres pièces de bois ; ensuite la saisie n'est jamais limitée.
- Assemblages entre pièces en biais (#114, ADR 0024) : tenon-mortaise et rainure-languette entre
  deux pièces dont l'angle n'est pas un multiple de 90° (70° au plus, angles composés compris),
  épaulement sur la face de l'hôte, référence du tenon au choix (pièce à tenon, pièce mortaisée,
  mi-angle), coupes en biais et long point dans la liste de débit, pièces en biais suivies par
  translation dans un ensemble. Les autres assemblages refusent encore le biais (#78).
- Assemblages en biais, suite (#78, ADR 0034) : feuillure, mi-bois (pièces tournées autour de
  l'épaisseur), onglet (cadre non rectangulaire), tourillons et queue d'aronde acceptent le biais.
- Pièce créée contre une face (#136, demande de jv, 2026-11-01) : si une seule face d'une pièce de
  bois est sélectionnée au lancement de « Pièce de bois », la nouvelle pièce est perpendiculaire à
  la pièce qui porte la face, avec sa largeur et son épaisseur ; tout reste modifiable dans le
  panneau. Contre une grande face ou un chant, la longueur part de la face ; contre une extrémité,
  elle suit l'épaisseur de l'autre pièce (angle droit). Sans effet pour plusieurs
  éléments, une arête, un sommet, une face courbe ou oblique, ou un objet d'un autre atelier.
- Queue d'aronde, queues sur la pièce hôte (#85, demande de jv, 2026-10-23) : case « Queues sur la
  pièce hôte » (propriété `TailsOnHost`) pour choisir quelle pièce porte les queues sans changer
  les pièces ni leurs rôles. L'invitée est alors prolongée de ses griffes jusqu'à l'angle et
  l'hôte les perd : aucun recouvrement, même matière que dans l'autre sens. Les flancs
  se rétrécissent sur l'épaisseur de l'invitée.
- Épaisseurs et formats de panneaux personnels (#71, demande de jv, 2026-10-22, ADR 0028) : le
  menu « Épaisseurs standard » du panneau d'une pièce propose les épaisseurs ajoutées par
  l'utilisateur et « Ajouter une épaisseur… » ; pour un panneau, un sous-menu « Formats de
  panneau » (2500 x 1250, 2440 x 1220, 3050 x 1525 et les formats ajoutés par « Ajouter un
  format… ») règle longueur et largeur. Les valeurs sont enregistrées dans `dimensions.json`, à
  côté de la bibliothèque personnelle de matériaux, donc disponibles dans tous les projets ; une
  épaisseur ajoutée ne déclenche plus l'avertissement « hors standard ».
- Matériau de toute une armoire en une fois (#77, demande de jv, 2026-10-22) : le panneau de
  l'ensemble a une ligne « Matériau de toutes les pièces » (liste de la bibliothèque et bouton
  « Appliquer ») ; `api.set_furniture_material(ensemble, id)` fait de même par script. Les
  pièces des sous-ensembles sont comprises ; une pièce dont le matériau suit une expression, ou
  qui vient d'un document plus récent, est laissée telle quelle avec un avertissement. Un matériau
  inconnu ne change rien ; tout est annulable en une entrée « Modifier l'ensemble ».
- Pièce en édition en transparence (demande de jv, 2026-11-01) : tant que le panneau d'une pièce
  de bois ou d'une pièce en bois (convertie) est ouvert, en création comme en modification, la
  pièce s'affiche en semi-transparence ; sa transparence d'origine est rétablie à toute fermeture
  (« OK », « Annuler », document fermé, pièce supprimée, Édition > Annuler). Une pièce qui a des
  assemblages devient transparente sous sa forme usinée, la seule visible.

### Modifié

- Performance de la répétition en grille (4 × 2 × 4 : 31 copies, 929 objets ; sans interface, création 8,1 s → 1,8 s, recalcul après changement de cote 3,8 s → 0,5 s) : cache borné des formes usinées et des plans d'assemblage (clé exacte, les copies ont les mêmes cotes et enlèvements dans leur repère que la source), forme d'un assemblage non réaffectée quand il a seulement été déplacé, libellés uniques interrogés au document (`getObjectsByLabel`) au lieu de relire tous les objets à chaque création. Aucun changement de résultat ni de conception.
- Interne : `core/joints/shelf_pins` et `core/joints/slots` deviennent des paquets (`_params`, `_strategy`, même interface, ADR 0040) ; `MIN_WALL_MM` partagé, `timber_blanks_around` dans `machined_part`, valeurs de coulisse et de perçage typées au lieu de `type: ignore`.

### Corrigé

- Répétition : un assemblage impossible n'est plus recopié (décision de jv). Une pièce assemblée à
  une pièce B plus courte que la répétition recevait pour les copies hors de B un assemblage qui
  échouait au recalcul (« Les pièces ne se touchent pas », trace `pyException`). La faisabilité est
  vérifiée avant la création, avec les calculs du recalcul ; chaque édition de la répétition
  supprime l'enfant devenu impossible et crée celui qui est redevenu possible (un enfant dissocié ne
  revient pas) ; les grilles et les ensembles suivent la même règle ; le nombre d'assemblages non
  recopiés est signalé dans la vue rapport et dans le panneau. Limite : un recalcul seul (source
  déplacée après coup) ne crée ni ne supprime rien.
- Répétition : double-clic sur une copie (pièce ou ensemble) et menu contextuel ouvrent « Modifier la répétition » ; un assemblage ou un membre ajouté à la source après coup est copié dans toutes les copies ; une répétition de pièces d'un conteneur `App::Part` est rangée dans ce conteneur (axe du conteneur) et les pièces de conteneurs différents sont refusées ; « Dissocier » accepte un ensemble copie et l'un de ses membres ; « Modifier » une répétition sans source est refusé avec un message ; « Inverser » est grisé sur un assemblage copié ; la copie par glissement se fait avec Ctrl.
- Ensemble d'ensembles : sélectionner les Std Parts de deux ensembles dans l'arbre active de
  nouveau la commande « Ensemble » (le Std Part compte pour l'ensemble qu'il porte, ADR 0038) ; le
  lien `Furniture` d'un membre devient `App::PropertyLinkGlobal` (un sous-ensemble cite son parent
  rangé dans le Std Part du dessus : plus d'avertissement « lien hors de portée » à chaque
  recalcul), recréé sans perte à la réouverture d'un document plus ancien.

- Relecture de fin de jalon « Ensemble à la souris » (ADR 0038) : un ensemble déjà tourné puis rangé
  dans un parent ne se décale plus au recalcul (l'`Origin` passe tournée dans la `Base` du Std
  Part) ; `remove_from_furniture` renvoie les avertissements de sortie (« reste dans son Std Part »)
  et la suppression de l'ensemble les écrit dans la vue rapport ; supprimer à la main le Std Part
  d'un ensemble laisse les pièces en place (décalage reporté dans leurs `Placement` et l'`Origin`,
  ou, Std Part tourné, liaisons retirées avec avertissement) ; supprimer l'ensemble supprime son Std
  Part vide, ou le signale s'il contient encore des objets ; la source d'une pièce en bois (corps,
  esquisse) rangée avec elle garde sa place globale à l'entrée et à la sortie d'un Std Part tourné
  et ne rend plus le Std Part « impropre » (rotation refusée) ; seul le Std Part d'un
  sous-ensemble membre est accepté dans le Std Part propre d'un ensemble (pas un `App::Part` de
  l'utilisateur) ; une pièce libre liée à un membre (assemblage, Distance, formule) rangée avec lui
  est signalée ; le Std Part sélectionné dans l'arbre cible l'ensemble qu'il porte ; son libellé
  suit le renommage de l'ensemble. `furniture_entry` regroupe les entrées et sorties du Std Part.
- Une pièce membre d'un ensemble est aimantée quand on la déplace ou la redimensionne à la souris
  (flèche et poignée) : les guides étaient lus dans `Document.RootObjects`, qui exclut les objets
  cités par une expression ; les Std Parts d'ensemble sont transparents pour l'aimant.
- Assemblage dans l'ensemble (demande de jv, 2026-11-01) : l'assemblage de deux pièces d'un même
  ensemble se range sous l'ensemble le plus proche qui les contient (sous-ensembles compris) dans
  l'arbre, dès sa création.
- Queue d'aronde inversée (demande de jv, 2026-11-01) : le nombre de queues et la largeur des
  griffes automatiques se règlent sur la plus mince des deux pièces ; inverser l'assemblage ne les
  change plus.
- Épaisseur d'une pièce tirée à la souris (demande de jv, 2026-11-01) : ce n'est pas un
  déplacement, les assemblages sont recalculés sans proposer de les supprimer ; un assemblage
  devenu impossible est signalé par un avertissement.
- Tourillons (demande de jv, 2026-11-01) : par défaut la longueur est celle du commerce adaptée à
  la plus mince des deux pièces (raccourcie par 5 mm au besoin), plus de refus « trop profond ».

- Épaisseur d'une pièce assemblée (#133, demande de jv, 2026-11-01) : modifier l'épaisseur d'une
  pièce isolée (panneau ou éditeur de propriétés) ne défait plus les assemblages posés sur sa face
  haute (tenon dans la mortaise de cette face) : les pièces qui s'y appuient, avec celles qui leur
  sont assemblées, suivent la face du même écart. Une pièce membre d'un ensemble, dont la position
  est pilotée par une expression ou assemblée aussi ailleurs reste en place, avec un message dans la
  vue rapport. Les cotes des assemblages sont recalculées ; une cote devenue impossible reste
  signalée par l'assemblage.

- Suppression d'une pièce usinée qui porte des assemblages (demande de jv, 2026-11-01) : au lieu
  du seul message « supprimez-les d'abord » dans la vue rapport, une fenêtre « Menuiserie :
  assemblage lié » propose « Annuler » (défaut, Échap) ou « Supprimer la pièce et l'assemblage »
  (« les assemblages »), qui supprime les assemblages liés, la pièce usinée et sa brute (retirée
  d'abord de son ensemble si elle en est membre) en une seule transaction annulable ; les pièces
  voisines restent, brutes réaffichées. Sans assemblage, rien ne change ; l'API
  `remove_machined_part` garde son refus.

- Rotation, champs d'angle du panneau (demande de jv, 2026-10-30) : les trois champs acceptent de
  -360 à 360 (Y au-delà de 90° compris) ; la pièce tourne comme saisi, puis les trois angles sont
  recalculés à la fin de la saisie en la forme canonique (X et Z dans [-180, 180], Y dans
  [-90, 90]), à orientation identique.

- Rotation par un anneau (demande de jv, 2026-10-30) : l'aimant de 15° vise l'angle **obtenu** de
  la pièce autour de l'axe de l'anneau et non le seul angle parcouru ; une pièce à 7,3° revient
  d'équerre en la tirant par l'anneau. Maj : toujours libre, au dixième de degré.
- Revue de fin de jalon « Rotation » (#117) : un anneau n'est plus proposé quand son rayon à
  l'écran est inférieur à 16 pixels (pièce dézoomée), et la tolérance de saisie de 8 pixels se
  mesure sur l'ellipse projetée ; un glissement qui prend le relais d'une saisie d'angle la
  contrôle (ADR 0026) au lieu de l'abandonner ;
  `snapped_angle` refuse un quotient qui déborde (`ValueError`) ; `rotate_to` refuse un angle hors
  de [-360, 360] et tient compte des liaisons mises de côté. Recette
  `docs/recette/rotation-scenarios-manuels.md`.

### Modifié
- Panneau d'assemblage (demande de jv, critère E8 de
  [la spécification](docs/specs/J3-assemblages.md)) : tant qu'il est ouvert, à la création comme à
  la modification, les deux pièces de l'assemblage (pièce usinée, sinon brute) s'affichent à 60 %
  de transparence pour voir l'usinage (tenon, mortaise, queues…) à l'intérieur ; la transparence
  d'origine est rétablie exactement à la fermeture, quelle qu'en soit la cause, sans entrée
  d'annulation ni modification globale.
- Glisser une pièce à la souris, poignées de taille (demande de jv) : chaque poignée est dessinée
  en petit cube plein orange au bout d'une tige, comme dans les logiciels de CAO, au lieu d'une
  double flèche qu'on confondait avec les flèches de déplacement ; taille constante à l'écran,
  couleur, zone de saisie et comportement inchangés.
- Fin de la dette technique de J4 (issue #40) : `tools/generer_icones.py` (dessins des ensembles,
  de la distance, des rotations et de la pièce en bois déplacés dans `tools/icones_ensembles.py`),
  `tests/gui/verifications_panneau.py` et `verifications_panneau_assemblage.py` ramenés sous
  400 lignes (nouveaux modules `*_expressions` et `*_fermeture`), sans changement de
  comportement : icônes identiques, mêmes vérifications dans le même ordre.
- Refactoring sans changement visible (revue de code du 2026-11-01) : `api.py` devient une
  façade qui réexporte le paquet privé `_api/` (même API publique) ; `gui/drag/session.py` découpé
  en `session.py`, `states.py` (machine à états du glisser) et `parts.py` ; un seul module de
  calcul vectoriel `core/vectors.py` et opérateurs `+`, `-`, `scaled()` sur `Vec3` (corrections
  mineures m2 et p2) ; drapeau de synchronisation commun (`SyncingProxy`) et socle des
  ViewProviders sans géométrie (`NoGeometryView`). Plus aucun module de `freecad/` au-delà de
  400 lignes.

### Ajouté
- Rotation libre d'une pièce, lot RO-c ([ADR 0025](docs/adr/0025-rotation-libre-d-une-piece.md),
  critères C1 à C6) : le groupe « Rotation » du panneau de la pièce de bois porte, sous les trois
  boutons de quart de tour, trois champs d'angle « Autour de X / Y / Z » (degrés, de -180 à 180,
  une décimale) qui montrent les angles du `Placement`. Une saisie tourne la pièce autour de son
  centre et la vue 3D suit (aperçu de la seule brute, 30 fois par seconde au plus) ; en fin de
  saisie, les assemblages sont contrôlés et le document recalculé comme au relâchement d'un
  glissement (fenêtre « Assemblage défait », « Annuler » remet l'angle d'avant la saisie). Les
  boutons de quart de tour et les glissements relisent les champs ; une position pilotée par un
  ensemble ou une formule grise les champs (infobulle explicative) ; en création, une saisie
  d'angle arrête l'accrochage, les boutons le gardent. Vérifications hors écran
  (`tests/gui/verifications_panneau_rotation.py`) et capture `panneau-rotation.png` (pièce tournée
  de 15°).
- Rotation libre d'une pièce, lot RO-d ([ADR 0025](docs/adr/0025-rotation-libre-d-une-piece.md),
  critères D1 à D7) : trois anneaux (X rouge, Y vert, Z bleu) autour de la pièce sélectionnée
  seule, dessinés par l'incrustation de la vue 3D avec ses flèches et invisibles pour la
  sélection ; survol = anneau épaissi ; un clic gauche sur un anneau (le seul évènement pris)
  fait tourner la pièce autour de son centre, par un nouvel état `Rotating` de la session de
  glissement (`gui/drag/session.py`, `rings.py`). L'angle s'aimante tous les 15° (libre, au
  dixième, avec Maj), s'écrit près de la souris (« 37,5° ») et le secteur parcouru est dessiné
  en transparence ; il s'ajoute sur plusieurs tours. Hors panneau, transaction « Tourner la
  pièce » (un Ctrl+Z) ; panneau ouvert, celle du panneau, qui relit ses champs ; Échap ramène la
  pièce au début ; au relâchement, `end_rotation` propose Annuler / Supprimer si un assemblage est
  défait ([ADR 0026](docs/adr/0026-assemblage-defait-par-un-deplacement.md)). Un anneau vu par la
  tranche n'est pas proposé ; une pièce pilotée par une expression (membre d'ensemble, formule)
  n'a pas d'anneau. Dans un conteneur, les anneaux suivent ses axes. `core/rotation.plane_point`
  devient public.
- Rotation libre d'une pièce, lot RO-b ([ADR 0025](docs/adr/0025-rotation-libre-d-une-piece.md),
  critères B1 à B5) : `features/part_rotate.py` écrit la rotation dans le `Placement` de la brute,
  autour de son centre et sans recalcul du document : `rotate_to` (angles X, Y, Z absolus),
  `rotate_by` (geste à la souris par rapport au `DragMemento`, rien ne s'accumule, Échap par
  `restore`) et `end_rotation` (même chemin que `end_drag` : Distances, assemblages défaits,
  un recalcul) ; refusée sans rien écrire si une expression pilote le `Placement`. Le quart de
  tour en modification s'appuie sur `turned_about`, à l'identique. Rien n'est encore visible dans
  l'interface (lots RO-c et RO-d).
- Rotation libre d'une pièce, lot RO-a ([ADR 0025](docs/adr/0025-rotation-libre-d-une-piece.md),
  critères A1 à A5) : paquet pur `core/rotation/` (angles X, Y, Z du `Placement`, rotation autour
  d'un axe fixe du document par le centre de la brute, aimantation de l'angle à 15° ou au dixième,
  anneaux de rotation et angle parcouru), sans FreeCAD ni Qt ; rien n'est encore visible dans
  l'interface (lots RO-b à RO-d).
- Pièce en bois dans un ensemble, lot PD-f ([ADR 0020](docs/adr/0020-piece-en-bois-enveloppe-d-un-corps.md),
  décision 8 ; critères F1 à F4) : `make_furniture`, `add_to_furniture` et toute l'API des
  ensembles acceptent une pièce en bois ; elle suit l'ensemble par son `Placement` (expressions
  natives), ses trois cotes sont toujours fixes (mécanisme des cotes bloquées de l'ADR 0019) : une
  règle qui voudrait l'étirer la déplace et avertit « cote dessinée : modifiez le dessin » ; aucune
  expression n'est posée sur la source ni sur `Length` / `Width` / `Thickness` ; une rangée bloquée
  par elle est refusée sans proposer de la déverrouiller. Dans le panneau de l'ensemble, la case
  « Cotes fixes » est cochée et grisée avec une infobulle ; les poignées de la souris ne
  s'appliquent pas à une pièce en bois. Quand le dessin d'une pièce en bois membre d'un ensemble
  change ses cotes, elle avertit : relancez « Relier les pièces » pour que les voisines suivent.
- Assemblages avec une pièce en bois, lot PD-e (critères E1 à E6 de
  [la spécification](docs/specs/piece-en-bois.md), [ADR 0006](docs/adr/0006-piece-brute-et-piece-usinee.md)
  complété par l'[ADR 0020](docs/adr/0020-piece-en-bois-enveloppe-d-un-corps.md)) : les sept types
  d'assemblages acceptent une pièce en bois comme hôte ou invitée, avec une pièce de bois ou une
  autre pièce en bois ; le plan d'usinage reste calculé sur la boîte d'encombrement, la pièce
  usinée part de la forme dessinée (les pièces de bois gardent leur forme actuelle) ; si plus de
  5 % de la matière à usiner manque (face courbe, vide), l'assemblage avertit sans refuser ; le
  tenon d'une pièce en bois est compté dans la liste de débit.
- Pièce en bois, commande, panneau et vue, lot PD-d ([ADR 0020](docs/adr/0020-piece-en-bois-enveloppe-d-un-corps.md),
  critères D1 à D6) : commande « Convertir en pièce en bois » (une pièce par source sélectionnée,
  une transaction, refus listés, accrochage contre les éléments choisis en plus), panneau (repère
  et quarts de tour, encombrement en direct, matériau, fil, rotation, surcotes, épaisseur du
  profil, « Modifier le dessin »), trièdre L / l / e et flèche du fil dans la vue, texture et
  couleur du matériau, source rangée sous la pièce dans l'arbre, icônes générées.
- Liste de débit des pièces en bois, lot PD-c (critères C1 à C5 de
  [la spécification](docs/specs/piece-en-bois.md)) : la collecte lit les pièces en bois (document,
  sélection, conteneur, lien) et la liste vivante suit le corps ; cotes finies = encombrement,
  volume et masse = bois à acheter ; la remarque porte « forme » et la miniature l'encombrement ;
  deux pièces de même forme sont regroupées « 2 × », jamais avec une pièce de bois de mêmes cotes ;
  la numérotation des repères les traite comme les pièces de bois.
- Pièce en bois à forme libre, lot PD-b ([ADR 0020](docs/adr/0020-piece-en-bois-enveloppe-d-un-corps.md)) :
  `make_shaped_part` / `make_shaped_parts` convertissent un corps PartDesign, une forme Part, une
  esquisse fermée ou une forme importée en pièce de bois (`Menuiserie::ShapedPart`) aux cotes
  mesurées sur le dessin, sans toucher à la source ; le matériau est partagé avec `WoodPart`.
- Glisser une pièce à la souris, poignées lisibles (demande de jv du 2026-10-26) : chaque
  poignée est dessinée en double flèche orange dans l'axe de la cote qu'elle change, avec un
  point de saisie au centre, au lieu d'un simple carré.
- Glisser une pièce à la souris, épaisseur du massif (demande de jv du 2026-10-26, amende la
  décision Q4 de l'issue #65,
  [ADR 0021](docs/adr/0021-deplacement-a-la-souris-avec-aimantation.md)) : une pièce en massif
  a deux poignées de plus (dessus et dessous) pour changer son épaisseur, soit six ; un panneau
  (contreplaqué, MDF, mélaminé) garde quatre poignées. Dans un ensemble, l'épaisseur tirée est
  gardée et la rangée recalculée au relâchement, comme une épaisseur saisie dans le panneau ;
  Échap la rétablit.
- Définir une distance, commande et panneau (lot DI-b de l'issue #65,
  [ADR 0022](docs/adr/0022-distance-entre-deux-pieces.md), critères E1 à E6) : commande
  `Menuiserie_SetDistance` (menu, barre d'outils, icône, menu contextuel de la vue 3D et de
  l'arborescence) active avec deux éléments de deux objets ; panneau « Entre … et … », distance
  actuelle, champ Distance (unités et calculs), pièce déplacée suivant la saisie en direct,
  bouton Inverser, liste Direction pour deux sommets ; « OK » en une transaction, « Annuler »
  sans effet ; refus expliqués (aucune pièce de l'atelier, éléments non parallèles, arête
  courbe, axe piloté par une formule). `api.set_distance(a, b, value, *, moving, axis)`
  déplace une pièce de l'atelier (la brute ; membre d'ensemble relié ensuite).
- Distance gardée dans un ensemble (lot DI-c de l'issue #65,
  [ADR 0022](docs/adr/0022-distance-entre-deux-pieces.md), critères F1 à F8) : case « Garder cette
  distance » du panneau (cochée par défaut, grisée avec la raison hors ensemble) ; nouvel objet
  `Distance` (`Value`, `PieceA`/`PieceB`, face, axe), rangé dans le groupe de l'ensemble et
  libellé « Distance : A – B », que les expressions des pièces citent (`Distance.Value`). Règles
  pures de `core/furniture` (`KeptGap`, règles 1 bis et 4.2 bis) : la distance reste constante
  quand l'ensemble change ; une rangée bloquée par la distance est refusée (« Ne plus garder et
  appliquer »). Suppression de la Distance ou d'une pièce, copie, annulation et réouverture
  sans l'atelier ; double-clic sur la Distance pour changer sa valeur ; glisser une pièce le
  long de l'axe d'une Distance met sa valeur à jour (B6). `api.set_distance(..., keep=True)`.
- Glisser une pièce à la souris, règles pures (lot SM-a de l'issue #65,
  [ADR 0021](docs/adr/0021-deplacement-a-la-souris-avec-aimantation.md), critères A1 à A8) : nouveau
  paquet `core/magnet/` sans FreeCAD ni Qt (flèches de la pièce, point de l'axe le plus proche du
  rayon de la souris, aimantation par axe sur plans, droites et sommets voisins avec contact ou
  affleurement, redimensionnement borné à 1 mm sans poignée d'épaisseur, saisie des flèches et
  poignées en pixels, tolérance en mm). Pas encore d'interface : elle vient avec les lots suivants.
- Glisser une pièce à la souris, guides et écriture (lot SM-b de l'issue #65, critères B1 à B7) :
  `features/magnet_guides.py` lit les faces planes, arêtes droites et sommets des objets visibles
  du conteneur (tout atelier, au plus 5 000, les plus proches d'abord) dans le repère de la pièce ;
  `features/part_drag.py` déplace et redimensionne la brute sans recalcul du document, met de côté
  les liaisons de l'atelier d'un membre d'ensemble, restaure (Échap) ou relie tout l'ensemble au
  relâchement, refuse les axes pilotés par une formule de l'utilisateur et les poignées d'une pièce
  verrouillée, et avertit d'un assemblage qui ne touche plus. Pas encore d'interface (lot SM-c).
- Glisser une pièce à la souris, interface (lot SM-c de l'issue #65, critères C1 à C8,
  [ADR 0021](docs/adr/0021-deplacement-a-la-souris-avec-aimantation.md)) : atelier actif, la pièce
  sélectionnée seule reçoit trois flèches selon ses axes (80 pixels, X rouge, Y vert, Z bleu) ;
  tirer une flèche déplace la pièce le long de l'axe, aimantée (10 pixels) sur les faces, arêtes et
  sommets voisins avec le guide en surbrillance, Maj coupe l'aimant, Échap annule le geste. Hors
  panneau : transaction « Déplacer la pièce » (un Ctrl+Z) ; panneau de la pièce ouvert : quatre
  poignées L/l, champs qui suivent, tout dans la transaction du panneau. Nouveau paquet
  `gui/drag/` (session à états, filtre d'application et observateur de sélection posés par
  `Activated` et retirés par `Deactivated`, incrustation Coin), `wood_part_drag.py`. Le filtre ne
  consomme que le clic gauche sur une flèche ou une poignée. Recette manuelle :
  `docs/recette/souris-et-distances.md`.
- Ensembles : épaisseurs vivantes, partage au prorata et pièces verrouillées (demande de jv,
  recette J4 / J6, [ADR 0019](docs/adr/0019-rangees-epaisseurs-fixes-et-partage-au-prorata.md),
  spécification `docs/specs/ensembles-epaisseurs-fixes.md`). Un membre ne se règle plus que sur
  les pièces en vis-à-vis (sa **rangée**) : les épaisseurs des pièces restent fixes et sont citées par leurs liaisons
  (`<<Joue gauche>>.Thickness`), changer l'épaisseur d'une joue décale le voile et change sa
  longueur ; les écarts entre pièces se partagent au prorata de leur longueur ; les écarts au bord
  gardent leur distance fixe, ou absorbent (mode `Stay`). Nouvelle option de membre `Locked`
  (« Cotes fixes », propriété `App::PropertyBool`) : une pièce verrouillée ne change plus de
  cotes ; si plus aucune pièce d'une rangée ne peut s'adapter, la cote de l'ensemble ou
  l'épaisseur est refusée (`BlockedRowError` dans `core`, `LockedPiecesError.members` dans
  `api`) avec les pièces à déverrouiller. `api.set_member_options(locked=)`,
  `api.unlock_and_resize`, `api.unlock_and_set_thickness`, `core.furniture.check_thickness`,
  `Follow.LOCKED`. Une épaisseur ou une cote saisie dans l'éditeur de propriétés est appliquée,
  avec un avertissement si la rangée est bloquée (règle Q4).
- Ensembles, interface (ADR 0019, critères G1 à G4) : le panneau de l'ensemble a une case
  **Cotes fixes** pour la pièce choisie, à côté de sa position (elle relie tout l'ensemble, une
  seule annulation, aperçu aussitôt). Une cote refusée par une rangée bloquée affiche le refus,
  une case à cocher par pièce verrouillée (cochées par défaut) et le bouton **Déverrouiller et
  appliquer** ; **OK** reste grisé tant que le refus dure. Le panneau de la pièce de bois contrôle
  l'épaisseur d'une pièce membre d'un ensemble avant de l'écrire et montre le même refus, les
  mêmes cases et le même bouton (composant partagé `gui/task_panels/unlock_widgets.py`).
  Recette manuelle : `docs/recette/ensembles-epaisseurs-scenarios-manuels.md`.
- Distance entre deux éléments, règles pures (issue #65, lot DI-a,
  [ADR 0022](docs/adr/0022-distance-entre-deux-pieces.md)) : `core/distance/` mesure la distance
  de deux faces, arêtes ou sommets (`measure`, neuf paires), refuse les éléments non parallèles
  (`DistanceError`), calcule la translation qui amène la distance à une valeur (`moved_by`) et
  l'axe d'ensemble correspondant (`ensemble_axis`).

### Sécurité
- Relecture sécurité du jalon « Pièce en bois » (issue #73, spec § 4.9) : une source compte au plus
  256 solides, une forme de diagonale démesurée ou non finie n'est pas maillée, et le contrôle de
  matière des assemblages (E3) ne bloque jamais un assemblage (volume dégénéré, échec du noyau) et
  ne lance aucune booléenne sur une forme de plus de 5 000 faces.

### Corrigé
- Assemblage défait par un déplacement ([ADR 0026](docs/adr/0026-assemblage-defait-par-un-deplacement.md),
  B7 de l'ADR 0021 modifié) : au relâchement d'un glissement, d'une distance définie ou d'une
  rotation du panneau, si des assemblages ne tiennent plus (essayés avant tout recalcul), une
  fenêtre propose « Annuler le déplacement » (Échap ou fermeture aussi) ou « Supprimer
  l'assemblage » / « Supprimer les assemblages » (noms listés, avec leurs pièces usinées, une seule
  transaction annulable) ; plus de trace Python. La commande d'assemblage essaie l'assemblage
  avant son premier recalcul (mot-clé `check` des fabriques `api.make_…`) : entre pièces qui ne
  sont pas d'équerre, un seul refus, sans trace, rien de créé. La pièce usinée ne répète plus
  l'erreur de son assemblage impossible.
- Recette de jv du jalon « Pièce en bois » (FreeCAD 1.1.4, issue #73) : le cadre violet de l'aimant
  reste sur la face voisine pendant le glissement (il suivait la pièce) ; nouvelle icône
  « Convertir en pièce en bois » (corps PartDesign, flèche, planche) ; la miniature de la liste de
  débit montre la forme de la pièce en bois et non sa boîte L x l x e ; le message d'un assemblage
  impossible n'est plus chaîné deux fois dans la trace de FreeCAD, et la pièce usinée n'est plus
  recalculée à chaque image d'une poignée tant que son assemblage ne tient plus ; le panneau de la
  pièce en bois garde les flèches de glissement à la souris (le panneau ouvert à la conversion les
  masquait).

### Modifié
- Feuillure filante dans le sens de la pièce logée (vérification de jv du 2026-10-28,
  [ADR 0027](docs/adr/0027-sens-de-la-feuillure-filante.md)) : la feuillure est prolongée sur
  l'axe X ou Y de l'hôte où la pièce logée l'occupe, et non plus toujours sur sa longueur ; un
  logement d'étagère en travers d'une joue n'amincit plus toute la joue. Une pièce posée contre
  un chant ou un bout est prolongée de sa propre épaisseur (au lieu de la moitié de l'hôte).
- Relecture du jalon « souris et distances » (issue #65,
  [ADR 0021](docs/adr/0021-deplacement-a-la-souris-avec-aimantation.md), note du 2026-10-25) : le
  glissement n'est plus jamais refusé pour une rangée bloquée (il ne change ni la cote de
  l'ensemble ni une épaisseur) ; le code mort de ce refus est supprimé. Une Distance gardée dont
  la `Value` porte une formule de l'utilisateur rend son axe non glissable (même message que
  pour une position à formule). `magnet` refuse des axes hors {0, 1, 2} et `handle_at` un curseur
  ou un rayon non fini (`ValueError`) ; la zone MDI est gardée en cache par le filtre de souris.
  La spécification suit le code (liens cachés, double-clic dans l'arborescence, distance nulle
  refusée, chiffres de F3, second observateur de documents).
- Ensembles (ADR 0019), suite à la CI d'intégration : une pièce qui cite sa propre épaisseur
  l'écrit `Thickness` (comme FreeCAD la réécrit) ; les citations d'épaisseur ne forment jamais
  de cycle entre pièces (le terme qui fermerait un cycle est figé en constante) ; les écarts
  entre pièces restent rigides quand la rangée a une pièce libre (« seules les pièces sont
  modifiées » : un caisson entre deux joues absorbe seul la différence).
- Ensembles (ADR 0019) : `set_member_options` relie désormais **tout** l'ensemble (un réglage peut
  changer la rangée des autres pièces), comme `set_edge_distance` ; les liaisons changent de
  forme (épaisseurs vivantes, pièces au prorata, pièce qui garde sa place citée par son
  épaisseur) : « Relier les pièces » met à jour un document existant (pas de migration).
  `core.furniture` : `Anchor` et `Edge.anchor` supprimés, `FollowRule` redéfini (position et cote
  affines par axe), `bindings_for(label, members, rules, ...)`, `follow_summary(member, rules)`,
  `predict(new, members, rules, thicknesses)`.
- FreeCAD **1.1** minimum ([ADR 0023](docs/adr/0023-freecad-1-1-minimum.md), demande de jv) :
  `freecadmin` passe à 1.1.0 dans `package.xml`, la CI ne teste plus FreeCAD 1.0. Python ≥ 3.10
  et la compatibilité Qt 5 / Qt 6 sont inchangés.
- API de l'ensemble ([ADR 0017](docs/adr/0017-avertissements-renvoyes-par-l-api-des-ensembles.md),
  accepté, issue #40) : `resize_furniture` renvoie ses avertissements traduits (jusqu'ici
  seulement écrits dans la vue rapport) et `remove_from_furniture` un tuple vide, comme les autres
  fonctions de l'ensemble. `api.py` regroupé par famille, un seul `__all__`.
- Dette technique de fin J4 (issue #40), sans changement visible : lecture des expressions
  partagée (`expressions_of`, `expression_of`, `has_expression`, `placement_expression` dans
  `features/freecad_types.py`) ; socle des commandes (`TransactionCommand`, refus) dans
  `gui/commands/base.py`, les commandes de l'ensemble n'examinent que la sélection à chaque
  rafraîchissement (`accepts` / `apply`) ; panneau du Caisson sur le socle des panneaux
  (`TransactionTaskPanel`) ; moteur des icônes dans `tools/icones_svg.py` ; cas limites du
  panneau de la pièce de bois répartis en quatre modules.
- Liste de débit, épaisseurs standards de brut (demande de jv, recette J2, spécification J2
  § 10.4, [ADR 0015](docs/adr/0015-epaisseurs-de-brut.md)) : la bibliothèque de matériaux accepte
  un champ facultatif `rough_thicknesses` (épaisseurs de brut du commerce, en mm), renseigné pour
  les huit massifs intégrés (feuillus 27 à 100 mm, résineux 18 à 100 mm). L'épaisseur de débit
  d'une pièce massive devient la plus petite épaisseur de brut supérieure ou égale à l'épaisseur
  finie + max(surcote + ajouts d'épaisseur, 3 mm de rabotage) : 18 mm de chêne sont débités en
  27 mm. Volume, masse, surface et totaux suivent ; les totaux sont par épaisseur de plot. Au-delà
  du plus gros brut, l'épaisseur demandée est gardée et un avertissement par ligne
  (`ROUGH_THICKNESS_OVER_STANDARD`) propose de commander ou de contrecoller. Sans le champ
  (panneaux, bibliothèque personnelle ancienne) : calcul inchangé. `Material.rough_thicknesses`,
  `normalized_rough_thicknesses`, `CutEntry.rough_thicknesses`, `MIN_PLANING_MM`. La géométrie
  des pièces ne change pas.
- Liste de débit (demande de jv, 2026-10-22) : les totaux sont faits **par matériau et par
  épaisseur de débit** (« Totaux par matériau et épaisseur », colonne « Épaisseur de débit
  (mm) » ; `MaterialTotal.thickness`) ; la surface de débit (m²) est donnée pour tous les
  matériaux, massif compris (`MaterialTotal.area_m2` n'est plus `None`). Icônes d'export : l'extension « CSV » ou « PDF » remplace
  la flèche.
- Liste de débit, réponses de jv (J2e, spécification J2 § 10) : le repère n'entre plus dans la clé
  de regroupement (matériau, cotes finies, ajouts, surcotes, fil) ; `CutLine.mark` devient
  `CutLine.marks` (repères distincts non vides, ordre naturel), affichés « M1, M3 » ou « — »
  (`display_mark`) ; lignes triées par premier repère, sans repère en dernier. Un même repère
  porté par deux lignes différentes reste signalé (`REPEATED_MARK`). Le CSV par défaut est
  international (`,`, point décimal, UTF-8 avec BOM, CRLF) : `to_csv` et
  `api.export_cut_list_csv(doc, path, objects=None, dialect=INTERNATIONAL_CSV)` acceptent aussi
  `FRENCH_CSV` (`;`, virgule décimale).

### Ajouté
- Pièce en bois, lot PD-a (issue #73, ADR 0020) : paquet `core/shaped/` en Python pur, repère et
  encombrement d'une forme dessinée (`Axes`, `principal_axes`, `ordered`, `turned_axes`,
  `measure_points`, `ShapeSample` avec plafonds de taille, `ShapeSignature`, contrôle de la
  matière manquante à 5 %). Pas encore d'objet ni de commande.
- Tenon, languette, tourillons et queue d'aronde entre pièces qui se chevauchent (ADR 0016,
  demande de jv) : l'invitée dessinée hors tout est raccourcie jusqu'au contact, par la face où
  elle entre dans l'hôte ; sa pièce usinée perd cette partie avant de recevoir ses ajouts
  (`JointPlan.guest_trims`). Le contact reste accepté.
- Liste de débit d'une pièce dessinée hors tout et raccourcie par un assemblage (ADR 0016,
  demande de jv) : cote finie = brute moins les parties retirées, tenon compté en ajout (une
  traverse de 340 sur un montant de 60 : 280 + 40, au lieu de la brute de 340).
- Panneau du mi-bois et de l'onglet sans bouton « Inverser » : leurs deux rôles sont symétriques
  (demande de jv ; `JointFeature.INVERTIBLE`).
- Présentation soignée de la liste de débit (aperçu et PDF, demande de jv « un affichage plus
  élégant ») : teintes de bois (en-têtes brun foncé, titres brun doré), une ligne sur deux
  teintée, total général mis en avant, nombres alignés à droite jusque dans les en-têtes, plus
  aucun mot coupé au milieu (« Longueu-r ») ; le PDF est réduit à la largeur de la page (plus de
  colonne coupée à droite), répète l'en-tête du tableau et numérote ses pages « n / total ».
- Aperçu de la liste de débit et miniatures (demande de jv, recette J2, spécification J2 § 10.3) :
  commande `Menuiserie_CutListPreview` « Aperçu de la liste de débit » (barre d'outils, menu,
  icône générée) qui ouvre une fenêtre non modale montrant le document du PDF, avec les boutons
  « Actualiser », « Exporter en PDF… », « Exporter en CSV… » et « Fermer ». Chaque ligne a la
  **miniature isométrique** de la forme usinée de la première pièce du groupe (tenons, queues
  d'aronde visibles ; boîte de débit si la forme n'est pas utilisable), à la couleur du matériau.
  La projection est faite sans rendu 3D ni écran (`features/cutlist_thumbnail.py`, dessin SVG pur
  dans `core/cutlist/_thumbnail.py`) ; `to_html(…, thumbnails=)` ajoute la colonne « Miniature »
  (images `data:`, aucune ressource externe) ; le PDF contient les miniatures ;
  `api.cut_list_html(doc, objects)` ; `CutLine.source`.
- Export PDF et numérotation des repères (J2g, critères P2 et N1 de la spécification J2 § 10) :
  commandes `Menuiserie_CutListPdf` « Exporter la liste de débit (PDF)… » (boîte
  d'enregistrement, nom proposé « <document> - liste de débit.pdf », A4 paysage, marges 10 mm,
  titre, date, portée, tableau, totaux, fournitures et avertissements) et `Menuiserie_NumberMarks`
  « Numéroter les repères » (sélection sinon document, une transaction, bilan dans la barre
  d'état), ajoutées à la barre d'outils et au menu ; icônes générées par
  `tools/generer_icones.py`. `api.export_cut_list_pdf(doc, path, objects=None)` : extension `.pdf`
  imposée, mêmes refus et même écriture atomique que le CSV (`features/cutlist_export.py` :
  `validated_path(path, suffix)`, `replace_atomically`, `pdf_html`) ; le dessin
  (`QTextDocument` et `QPdfWriter` du PySide de FreeCAD) est dans `gui/cutlist_pdf.py` car Qt
  exige l'interface : sans elle, l'api refuse avec une `ValueError` traduite. Recette J2 :
  PDF, numérotation et ouverture du CSV international dans Excel en français.
- Liste de débit vivante (J2f, ADR 0013, critères V1 à V4 et N1 de la spécification J2) :
  `api.make_cut_list(doc, objects=None)` crée, en plus de la feuille, un objet
  `Menuiserie::CutList` (`App::FeaturePython`, « Mise à jour de la liste de débit ») qui réécrit
  la feuille à chaque recalcul du document : cote modifiée, tenon ou ensemble changé, pièce,
  lien ou assemblage ajouté ou supprimé. Il porte `Sheet` (`App::PropertyLink`), `Scope`
  (`PropertyLinkListHidden`, vide = tout le document) et `Sources` (objets lus au dernier calcul,
  `App::PropertyLinkList` : un lien « caché » n'entre pas dans le graphe de dépendances, voir
  l'addendum de l'ADR 0013) ; `mustExecute` voit les ajouts et suppressions. La feuille reste un
  `Spreadsheet::Sheet` ordinaire sans proxy, colonnes `P` et au-delà conservées, lisible dans un
  document ouvert sans l'atelier (l'objet y est signalé sans proxy). Annuler restaure feuille et
  pièces ; nul ne dépend de l'objet (aucun cycle, rien de « Touched » après un recalcul) ;
  supprimer l'objet ou la feuille arrête la mise à jour, relancer la commande la rétablit. La
  date de la feuille et l'infobulle de la commande le disent. Un ViewProvider minimal
  (`ViewProviderCutList`, icône de la commande) laisse supprimer une pièce lue sans l'avertissement
  « objets référencés » de FreeCAD.
- `api.number_marks(doc, objects=None, prefix="M")` : donne un repère `M<n>` à chaque groupe de
  pièces sans repère (ensemble puis cotes décroissantes, premier numéro libre, pièces déjà
  repérées ou au repère piloté par une expression inchangées), en une transaction « Numéroter les
  repères » ; le libellé suit le repère et la liste vivante est à jour. La commande vient avec J2g.
- Commandes de la liste de débit (J2d, ADR 0012, liste rendue vivante par J2f) : **Liste de
  débit** crée ou met à jour la feuille et l'ouvre dans un onglet ; **Exporter la liste de débit (CSV)…** ouvre la boîte
  d'enregistrement (nom proposé « <document> - liste de débit.csv » à côté du document, sinon
  dans le dossier personnel, « .csv » ajouté si absent), confirme dans la barre d'état et
  affiche un refus dans la boîte d'avertissement des assemblages. Portée : objets sélectionnés
  (sans doublon) sinon tout le document ; le document est recalculé avant le calcul s'il
  contient des objets à recalculer ; la sélection n'est jamais modifiée. Boutons dans la barre
  d'outils et le menu après les ensembles, grisés pendant un panneau de tâche. Icônes
  `Menuiserie_CutList.svg` et `Menuiserie_CutListExport.svg` (renommée, générée par
  `tools/generer_icones.py`), vérifications d'interface hors écran, recette
  `docs/recette/J2-scenarios-manuels.md`, section « Liste de débit » du README et feuille dans
  les captures.
- Liste de débit, HTML et numérotation pures (J2e) : `core.cutlist.to_html(cut_list, translate,
  title, scope, date)` produit un document HTML autonome (titre, date, portée, tableau aux mêmes
  colonnes que la feuille, totaux, fournitures, avertissements ; tout texte échappé, aucun script
  ni ressource externe, CSS inline pour l'A4 paysage, nombres au format international), base de
  l'export PDF (J2g). `core.cutlist.assign_marks(entries, prefix="M", used=())` calcule, sans rien
  modifier, le repère `M<n>` libre de chaque groupe de pièces sans repère (ensemble puis cotes
  décroissantes, repères `M<n>` existants sautés) ; l'écriture dans le document viendra en J2f.
- Liste de débit dans le document (J2c, ADR 0012) : `api.make_cut_list(doc, objects=None)` crée ou
  met à jour la feuille `Spreadsheet::Sheet` « Liste de débit » (nom interne `MenuiserieCutList`,
  retrouvée par sa propriété masquée `MenuiserieCutList` même renommée, aucun proxy, une seule
  transaction), `api.export_cut_list_csv(doc, path, objects=None)` écrit le CSV français (extension
  `.csv` imposée, dossier existant, écriture atomique ; dialecte international par défaut depuis
  J2e) et `api.cut_list_of(doc, objects=None)`
  renvoie la `CutList` sans toucher au document. La collecte (`features/cutlist_collect.py`,
  `cutlist_parts.py`) compte une ligne par pièce brute (une pièce usinée est comptée par sa
  brute), lit la sélection (pièces, ensembles, Std Part, groupes), suit les `App::Link` (une
  occurrence de plus par lien, fois `ElementCount`, liens imbriqués compris) et ajoute aux cotes
  de débit les tenons, languettes et queues (étendue de la forme usinée dans le repère de la
  brute, retraits ignorés) ; les tourillons effectifs sont listés en fournitures. Une pièce
  d'une version plus récente est listée avec le matériau « ? », une pièce aux cotes invalides est
  ignorée avec un avertissement qui la nomme ; une forme usinée absente ou invalide donne des
  ajouts nuls et un avertissement. La feuille (`features/cutlist_sheet.py`) écrit titre, date,
  portée, tableau (colonnes A à O), totaux, fournitures et avertissements, uniquement en valeurs
  littérales (jamais de formule), garde les cellules de la colonne P et au-delà, et n'était
  recalculée qu'à la demande (remplacé par la liste vivante de J2f). `core.cutlist.table_sections` expose les blocs du tableau, communs au
  CSV et à la feuille. Les commandes et la recette arrivent avec J2d.
- Liste de débit, calcul pur (J2b, ADR 0012) : `core/cutlist/` (`CutEntry`, `build_cut_list`,
  `CutList`, `to_csv`) regroupe les pièces identiques (repère, matériau, cotes finies, ajouts
  d'assemblage, surcotes, fil ; repère retiré de la clé par J2e), les trie (repère en ordre naturel « M2 » avant « M10 », sans repère
  en dernier), calcule cotes de débit (finies + ajouts + surcotes), volumes, masses, totaux par
  matériau (surface des panneaux), fournitures (tourillons) et avertissements (repère réutilisé,
  pièces sans repère). Export CSV au dialecte `FRENCH_CSV` (international par
  défaut depuis J2e) (`;`, virgule décimale, UTF-8 avec BOM,
  CRLF), en-têtes traduisibles, injection de formule neutralisée. `Notice` des avertissements
  déplacée dans `core/notice.py`, commune aux ensembles et à la liste de débit.
- Feuillure, mi-bois et onglet entre pièces au contact (ADR 0014, demande de jv) : l'invitée est
  prolongée jusque dans l'hôte (feuillure : nouvelle propriété `Depth`, 0 = moitié de l'hôte
  traversé ; mi-bois et onglet : à travers l'hôte), la superposition reste acceptée. La liste de
  débit compte ce prolongement comme un ajout de l'invitée (longueur ou épaisseur de débit).
- Accrochage à la sélection (J6d, ADR 0011) : les faces, arêtes et sommets sélectionnés avant
  **Pièce de bois** (pièces de bois, Std Part, `App::Link`, objets d'autres ateliers) reçoivent la
  nouvelle pièce, en aperçu et en direct ; le panneau cite « Contre : … » et signale les éléments
  ignorés ou non touchés. Deux faces en vis-à-vis étirent la longueur (orientation de départ
  choisie par `initial_orientation` pour une tablette entre deux joues), la saisie du menuisier
  l'emporte ensuite. La pièce est créée dans le Std Part du premier élément (`placement` exprimé
  dans son repère), et une case **Ajouter à l'ensemble** (cochée) l'ajoute à l'ensemble de
  l'élément touché dans la même transaction. Les boutons X, Y, Z tournent autour des axes du
  document (axes du repère d'appui contre une face inclinée). Le sens du fil s'affiche en direct.
  `features/picked.py`, `snap_geometry.py`, `snap_targets.py`, `gui/selection.py`. Aucun objet
  sélectionné n'est modifié, aucun observateur installé.
- Aperçu et rotation de la pièce (J6c, ADR 0011) : en création, la pièce est affichée à 60 % de
  transparence tant que le panneau est ouvert (`PreviewStyle`, rétablie à « OK », rien n'est
  enregistré) ; trois boutons **X**, **Y**, **Z** (groupe « Position », icônes
  `Menuiserie_RotateX/Y/Z` générées) font tourner la pièce d'un quart de tour autour de l'axe du
  document : elle reste accrochée en création, tourne sur place (centre fixe) en modification,
  et le fil tourne avec elle ; boutons inactifs si une expression pilote sa position (membre
  d'un ensemble). `features/placement.py` (`to_placement`, `local_placement`,
  `add_to_container`, `SnapSession`, `snap_part`, `rotate_part`). Les cotes restent modifiables
  et la saisie l'emporte sur l'étirement de l'accrochage. Recette : `docs/recette/J6-scenarios-manuels.md`.
- Supprimer un assemblage ne montre plus l'avertissement « Les objets référencés suivants
  pourraient s'endommager » pour ses pièces usinées (`canDelete` de leur ViewProvider), qui sont
  recalculées sans la coupe.
- Nom d'un assemblage « {type} : {pièce hôte} {pièce invitée} » (par ex. « Tenon-mortaise : M1 T1 »),
  mis à jour quand une des deux pièces change de repère ou de nom ; doublons « (2) »
  (`features/joint_names.py`).
- Nom de la pièce = repère (J6b, ADR 0011) : `core/naming.py` (`label_for_mark`,
  `mark_from_label`, suffixe « M1 (2) » pour les doublons) ; le libellé suit le repère (panneau,
  éditeur de propriétés, script, expression) et inversement (renommage dans l'arborescence, de la
  brute ou de l'usinée) par `onBeforeChangeLabel` et `allowDuplicateLabel` de `WoodPart` et
  `MachinedPart` ; la pièce usinée s'appelle « {repère} (usinée) » ; une nouvelle pièce prend le
  libellé de son repère. Aucune synchronisation à la réouverture, en annulant ni en rétablissant :
  les documents existants ne sont renommés qu'à la première modification. Repère piloté par une
  expression : avertissement, le libellé revient à celui du repère. Aucune préférence de FreeCAD
  modifiée. Infobulle de `Mark` complétée.
- Géométrie de l'accrochage (J6a, ADR 0011), sans FreeCAD : `core/snap/` (`Frame`, `FaceTarget`,
  `EdgeTarget`, `VertexTarget`, `Orientation`, `Turn`, `snap`, `turned_in_place`,
  `tangent_frame`). Une pièce se pose contre une face, une arête ou un sommet (coin sur le coin,
  à plat sur la face d'appui) ; deux ou trois éléments la font toucher chacun, et deux faces en
  vis-à-vis étirent la longueur ou la largeur (jamais l'épaisseur) ; les boutons X, Y, Z
  (24 orientations) la gardent accrochée ; refus doux par avis (`ThicknessGap`, `GapOutOfRange`,
  `NotSquare`, `TooMany`, `Conflict`).
- Refus d'une commande (ajout à un ensemble, assemblage…) affiché aussi dans une boîte
  d'avertissement non modale, en plus de la barre d'état et de la vue rapport (recette J4, 2.4).
- Interface de l'ensemble (J4c) : commandes **Ensemble**, **Ajouter à l'ensemble**,
  **Retirer de l'ensemble** et **Relier les pièces** (une entrée d'annulation chacune, icônes
  générées) ; `ViewProviderFurniture` (membres, sous-ensembles et assemblages internes rangés
  sous l'ensemble, liaisons et propriétés de membre retirées à la suppression) ; panneau de
  tâche (cotes, membres avec leur position et ce qu'ils font quand une cote change, six
  distances aux bords et cases « fixe » du membre choisi, « Relier les pièces », refus et
  avertissements) ; `set_edge_distance` dans l'api ; scène des captures avec un ensemble.
- Gabarit « Caisson » (J4d, ADR 0010) : `core/templates/` (`PieceSpec`, `JointSpec`, `Layout`,
  `CarcassParams`, `carcass_layout`), constructeur unique `features/templates.py`,
  `make_carcass` (côtés, dessus, dessous, fond en feuillure, étagères, tourillons et un ensemble
  « Caisson » dont les options « fixe » sont données par le gabarit), commande **Caisson** avec
  panneau de paramètres et aperçu, une seule entrée d'annulation.
- Règles de suivi des ensembles (`core/furniture/`, J4a, ADR 0009), sans FreeCAD : étendue des
  membres et distance de chaque face au bord de son côté, options « fixe » par défaut (Q7 : la
  pièce bouge par défaut, toute distance est fixe ; « non fixe » au choix), règles de suivi
  (distance fixe, `Stay`, `Proportional`, épaisseur jamais étirée), expressions FreeCAD des
  liaisons (`<<Bureau>>.Depth - 40 mm`, positions relatives à `<<Bureau>>.Origin`), formules de
  l'utilisateur respectées, aperçu et refus d'un redimensionnement (pièce trop petite,
  assemblage qui perdrait son contact), sous-ensembles et refus d'un cycle d'ensembles.
- Ensemble dans le document (J4b′, ADR 0008 et 0009) : objet `Menuiserie::Furniture` (cotes
  `Width`, `Depth`, `Height`, `Origin`, `Template`, `Version`), propriétés de membre
  (`Furniture`, `PositionMode`, `FixedLeft` … `FixedTop`, `FurnitureBindings`) et liaisons par
  expressions natives ; `make_furniture`, `add_to_furniture`, `remove_from_furniture`,
  `set_member_options`, `rebind_furniture`, `resize_furniture` et `furniture_of`. Options
  changées dans l'éditeur de propriétés reliant le seul membre modifié, cote qui casse une
  pièce appliquée avec un avertissement, sous-ensembles, formules de l'utilisateur et
  contraintes de l'atelier Assembly respectées, liaisons reconnues après un renommage ou une
  copie, réouverture contrôlée ; déplacer une pièce usinée dont la brute est placée par une
  expression est refusé avec un message.
- Assemblage d'onglet (J4g) : stratégie `MiterStrategy` (deux pièces d'angle dessinées à leur
  longueur hors tout, qui se chevauchent au coin ; coupe du coin extérieur au coin intérieur,
  45° pour deux largeurs égales, enlèvement seulement), objet `Menuiserie::Miter` sans propriété
  propre, `make_miter`, commande **Onglet** et son icône, panneau générique qui affiche les
  angles de coupe.
- Queue d'aronde traversante (J4f) : solide `Prism` (polygone plan extrudé), stratégie
  `DovetailStrategy` (queues ajoutées au bout de la pièce à queues, logements traversants dans la
  pièce à griffes ; 3 queues environ par largeur de trois épaisseurs, griffes du tiers de
  l'épaisseur, angle des flancs de 10° par défaut, 30° au plus, en degrés), objet `Menuiserie::Dovetail`
  (`TailCount`, `PinWidth`, `Angle` en `App::PropertyAngle`), `make_dovetail(angle=…)`, commande
  **Queue d'aronde** et panneau générique (champ en degrés) ; une ancienne propriété `Slope`
  rouverte est convertie en `Angle`.
- Assemblage à mi-bois (J4e) : stratégie `HalfLapStrategy` (deux pièces de même épaisseur, à
  fleur, qui se chevauchent ; entaille de l'hôte par-dessus, de l'invitée par-dessous, profondeur
  automatique à la moitié de l'épaisseur), objet `Menuiserie::HalfLap` (`Depth`, `FlipSide`),
  `make_half_lap`, commande **Mi-bois** et panneau générique.
- Contrôles qualité : détection du code dupliqué (pylint) et limites de complexité (ruff) en CI ;
  grille « Conception et design patterns » pour l'architecte, le dev et le reviewer.
- Squelette de l'atelier : `package.xml`, enregistrement du workbench, icône.
- Outillage qualité : ruff, mypy, pytest, bandit, pre-commit.
- CI GitHub Actions : lint, typage, tests unitaires, tests d'intégration et test de chargement
  dans l'interface sur FreeCAD 1.0 et 1.1, analyse de sécurité (Bandit, Semgrep, gitleaks, CodeQL si public).
  Actions épinglées par SHA et tenues à jour par Dependabot.
- Définition des agents architecte, dev, testeur, sécurité et reviewer.
- ADR 0001 : structure de l'atelier.
- Bibliothèque de matériaux (`core/materials/`, J1a) : lecture sûre des fichiers JSON
  (format 1, 1 Mio maximum, `NaN`/`Infinity` refusés, BOM UTF-8 toléré), validation de chaque
  entrée avec anomalies traduisibles, fusion du fichier utilisateur par identifiant, indépendante
  de l'ordre des remplacements ; libellés normalisés en NFC ; `Material` et `LibraryIssue`
  hachables.
- Texture facultative des matériaux (`texture` : image relative au fichier de bibliothèque et
  taille réelle couverte en mm, `Material.texture`) ; la couleur reste le rendu de secours.
- Bibliothèque intégrée `data/materiaux.json` : 8 essences massives, 2 contreplaqués, MDF et
  mélaminé blanc.
- Les matériaux intégrés affichent leur photo (textures CC0 de `data/textures/`, taille réelle
  couverte d'après `SOURCES.md`).
- Modèle pur de la pièce de bois (`core/part_model.py`) : cotes finies (0,1 à 20 000 mm) et
  surcotes bornées, sens du fil, volume, masse, cotes de débit, épaisseurs standard et règles de
  changement de matériau ; la cote refusée est citée exactement dans le message.
- Marqueur de traduction `QT_TRANSLATE_NOOP` utilisable sans Qt (`core/i18n.py`).
- Pièce de bois paramétrique (J1b) : objet `WoodPart` (`Part::FeaturePython`, ADR 0003) aux
  cotes finies, avec matériau choisi dans la bibliothèque (identifiant, catégorie et masse
  volumique enregistrés dans le document), sens du fil, repère et surcotes de débit ; migration
  par `Version`, annuler / rétablir, recalcul en console (`freecadcmd`). La migration déduit
  les propriétés recréées du matériau de la pièce et aboutit même avec une bibliothèque vide
  (avertissement) ; un document créé par une version plus récente de l'atelier est signalé.
  Une cote ≤ 0 calculée par une expression met la pièce en erreur, sans exception.
- Commande **Pièce de bois** (`Menuiserie_WoodPart`, J1c) dans la barre d'outils et le menu
  Menuiserie : crée une planche de chêne 800 × 200 × 22 et ouvre son panneau de tâche ; inactive
  sans document ou si un panneau est déjà ouvert.
- Panneau de tâche de la pièce de bois (création et double-clic) : repère, filtre par type,
  matériau, sens du fil (libellés traduits), cotes finies et surcotes avec unités, épaisseurs
  standard en un clic, avertissement non bloquant pour un panneau d'épaisseur hors standard ;
  aperçu immédiat, « OK » = une entrée d'annulation (« Créer » ou « Modifier une pièce de
  bois »), « Annuler » ne laisse rien ; les cotes pilotées par une expression le restent.
- `core.part_model.is_nonstandard_panel_thickness()` : règle de l'avertissement d'épaisseur.
- Mémoire du sens du fil (exigence de jv, ADR 0005, C10) : propriété masquée
  `PreferredGrainDirection` (`Length` ou `Width`), enregistrée et annulable, mise à jour par
  chaque choix de `Length` ou `Width` ; en revenant à un matériau avec fil (panneau, éditeur de
  propriétés, `set_material`), la pièce reprend ce sens au lieu de `Length`.
- Fil masqué pour un matériau sans fil (exigence de jv, C11) : `GrainDirection` masquée dans
  l'éditeur de propriétés et ligne « Sens du fil » masquée dans le panneau ; le mode suit
  l'annulation et la réouverture. `features.wood_part.shows_grain()`.
- `core.part_model.remembered_grain()` et `core.part_model.material_has_grain()`.
- Capture `panneau.png` (panneau de tâche ouvert) publiée dans les PR ; vérifications
  d'interface hors écran de la commande et du panneau ; scénarios de recette manuelle J1c
  (`docs/recette/`).
- Façade `freecad.menuiserie.api.make_wood_part()` pour la console et les scripts ; les
  arguments sont validés avant de créer un document.
- Affichage de la pièce : icône de la pièce de bois et couleur du matériau, enregistrée dans la
  propriété de vue `MaterialColor`.
- Textures des matériaux dans la vue 3D (J1d, ADR 0004) : image du matériau affichée à
  l'échelle réelle et dans le sens du fil de la pièce (`GrainDirection`), sur FreeCAD 1.0 et 1.1,
  par des nœuds Coin propres à l'atelier ; image PNG ou JPEG décodée par Qt (décodeur imposé par
  l'extension, 16 Mio et 4 096 pixels au plus), partagée par toutes les pièces, jamais
  enregistrée dans le document ; couleur `MaterialColor` en secours, avec un seul avertissement
  par image. README : section « Ajouter une texture ». Captures de PR : texture de test
  quadrillée tous les 100 mm et gros plan `texture.png`.
- Bibliothèque vue de FreeCAD (`features/library.py`) : fichier utilisateur
  `<données utilisateur>/Menuiserie/materiaux.json` ou paramètre `UserLibraryPath`, lecture une
  fois par session (`reload_library()`), anomalies traduites dans la vue rapport.
- README : création d'une pièce depuis la console, section « Ajouter une essence ».
- Jeu d'icônes SVG 64 px pour l'atelier et les commandes prévues (pièce de bois, panneau,
  essences, liste de débit et export, assemblages, caisson), produit par
  `tools/generer_icones.py`.
- Géométrie pure des assemblages (`core/geometry.py`, J3a) : transformations rigides lues sur
  `Placement.toMatrix()`, axes relatifs de deux pièces d'équerre, classement contact /
  chevauchement / pièces séparées (tolérance 0,01 mm).
- Stratégies d'assemblage (`core/joints/`, J3a) : tenon-mortaise, rainure-languette et feuillure
  derrière un protocole commun et un registre figé ; proportions automatiques de menuisier
  (0 = automatique), plan d'usinage (tenon et languette ajoutés, mortaise, rainure et feuillure
  enlevées), refus par messages traduisibles ; paramètres immuables validés (dont ceux des
  tourillons) ; rôles hôte / invitée devinés d'après la position des pièces.
- Tenon-mortaise dans le document (J3b, ADR 0006) : `make_mortise_tenon(hôte, invitée, **params)`
  relie deux pièces de bois (ou leurs pièces usinées) ; chaque pièce assemblée a une **pièce
  usinée** (`Menuiserie::MachinedPart` : brute plus tenons, moins mortaises), la brute est
  masquée dessous. Tenons et mortaises suivent les cotes, la position et les expressions des
  pièces en un seul recalcul ; paramètres réglables dans l'éditeur de propriétés (0 =
  automatique) ; déplacer une pièce usinée déplace sa brute ; erreurs traduites dans l'état de
  l'objet, jamais de forme partielle ; réouverture contrôlée (`Version` 1), annuler / rétablir,
  `remove_machined_part`, `machined_part_of`, `blank_of`. Pièces usinées utilisables par
  `Part::Cut`, TechDraw et l'export STEP, et lisibles sans l'atelier (ADR 0007).
- Rainure-languette, feuillure et tourillons dans le document (J3c) : `make_tongue_groove`,
  `make_rabbet` et `make_dowels` (objets `Menuiserie::TongueGroove`, `Menuiserie::Rabbet` et
  `Menuiserie::Dowels`, mêmes règles de réouverture et d'annulation que le tenon-mortaise).
  Tourillons automatiques de menuisier : Ø 6, 8, 10 ou 12 mm sans dépasser la moitié de
  l'épaisseur (22 mm → Ø 10 x 40), à deux diamètres du bord, entraxe de 128 mm au plus ; leur
  nombre suit la longueur du contact ; la forme de l'assemblage montre les tourillons, les deux
  pièces usinées sont percées (jeu de fond de 1 mm, 3 mm de fond au moins).
- Commandes d'assemblage (J3d) dans la barre d'outils et le menu Menuiserie : **Tenon-mortaise**,
  **Rainure-languette**, **Feuillure**, **Tourillons** (base commune `JointCommand`), actives
  pour deux pièces distinctes sélectionnées (brutes ou usinées) et sans panneau ouvert ; rôles
  devinés d'après la position des pièces (ordre de sélection si c'est ambigu) ; une entrée
  d'annulation « Créer un assemblage … ». Un refus de la fabrique (pièces de deux conteneurs…)
  est affiché dans la barre d'état et la vue rapport.
- Affichage de la pièce usinée (`ViewProviderMachinedPart`) : icône de la pièce de bois,
  couleur et texture de sa brute (suivent le matériau et le fil), brute rangée dessous dans
  l'arbre ; le double-clic ouvre le panneau de la brute avec aperçu en direct ; suppression
  refusée tant qu'elle porte des assemblages, sinon la brute réapparaît. Assemblages
  (`ViewProviderJoint`) : icône de leur type, couleur hêtre. ViewProviders posés par l'api.
- Captures de PR : un cadre assemblé par quatre tenons-mortaises à côté du caisson, et le
  panneau d'un tenon-mortaise (`panneau-assemblage.png`).
- Panneau de tâche des assemblages (J3e), commun aux quatre types et construit d'après la
  description de leurs paramètres : pièces reliées, bouton **Inverser** (échange hôte et
  invitée), un champ par paramètre avec case **Auto** pour les cotes automatiques (le champ
  montre alors la valeur effective). Ouvert par les commandes d'assemblage (**Annuler** ne laisse
  ni assemblage ni pièce usinée, les brutes réapparaissent) et par double-clic sur un assemblage
  (entrée « Modifier un assemblage »). Aperçu en direct, erreur d'assemblage affichée dans le
  panneau, paramètre piloté par une expression jamais écrit.

### Modifié
- Panneau de la pièce de bois (J6c) : ordre des groupes **Identification** (repère / nom, premier
  champ du panneau), **Dimensions finies**, **Matériau**, puis **Rotation** (ancien groupe
  « Position », renommé, `objectName` `rotationGroup`) ; l'ordre des propriétés dans l'éditeur de
  propriétés de FreeCAD (ordre de création) est inchangé.
- `core/snap` (J6c, Q1 de jv) : `Turn` devient `X`, `Y`, `Z` (au lieu de `PIVOT` et `TILT`) ;
  `Orientation` porte l'une des 24 rotations d'une boîte ; `turned_in_place` tourne autour des
  axes du document.
- Panneau de la pièce de bois : ordre des groupes **Identification** (repère / nom, premier
  champ), **Dimensions finies**, **Matériau**, puis **Rotation** (ancien « Position ») ; l'ordre des propriétés dans l'éditeur de propriétés
  de FreeCAD (ordre de création) est inchangé.
- `core/snap` : `Turn` devient `X`, `Y`, `Z` (au lieu de `PIVOT` et `TILT`) ; `Orientation`
  porte l'une des 24 rotations d'une boîte ; `turned_in_place` tourne autour des axes du
  document.
- Panneaux de tâche : transactions, fermeture forcée et surveillance du document dans un socle
  commun (`gui/task_panels/base.py`, `ObjectTaskPanel`) partagé par la pièce de bois et les
  assemblages. L'aperçu de la pièce de bois ne recalcule plus les pages TechDraw ni les objets
  d'autres documents.
- `core/contact.py` : classement contact / chevauchement / pièces séparées sorti de
  `core/geometry.py` (limite de 400 lignes par module), sans changement de comportement.
- Apparence d'une pièce (texture et couleur) extraite du ViewProvider de la pièce de bois dans
  `gui/part_appearance.py` (`PartAppearance`), partagée avec la pièce usinée ; l'aperçu du
  panneau de la pièce recalcule aussi ses assemblages et sa pièce usinée.
- `features/schema.py` : ajout, contrôle de type, `Version` et modes d'édition des propriétés
  décrits par des `PropertySpec`, partagés par la pièce de bois, la pièce usinée et les
  assemblages (refactorisation sans changement de comportement).
- **Modèle de la pièce en version 2** (`MODEL_VERSION`) : migration 1 → 2 à la réouverture
  (ajout de `PreferredGrainDirection` d'après `GrainDirection`, `Length` pour une pièce sans
  fil) ; un document de version 2 ouvert par un atelier plus ancien est signalé comme plus
  récent.
- `core.part_model.grain_after_material_change(new, current, preferred=LENGTH)` : nouveau
  paramètre `preferred` (sens mémorisé repris quand le fil valait `NONE`) ; `NONE` refusé
  (`ValueError`).
- Filtre « Type » du panneau : un type qui exclut le matériau de la pièce applique le premier
  matériau de ce type, fil mémorisé et surcotes selon A7 (Q4 tranchée, C12).
- Bibliothèque de matériaux découpée en paquet `core/materials/` : façade à l'API publique figée
  (`__all__`) et modules privés (messages, modèle, anomalies, entrée, analyse, lecture, fusion) ;
  aides de validation partagées dans `core/_validation.py`, qui ne sont plus exposées par
  `core.materials` (`quoted_value`, `to_finite_float`) ; `quoted_value` est publique dans
  `core/text.py`.
- `Material(...)` et `Texture(...)` valident et normalisent tous leurs champs à la construction,
  avec les bornes de la lecture JSON (`ValueError` citant le champ).
- Épaisseur standard minimale d'un matériau : 0,1 mm (au lieu de « supérieure à 0 »), la plus
  petite cote d'une pièce : une bibliothèque qui déclare une épaisseur plus fine voit l'entrée
  rejetée.
- `features/wood_part.py` découpé (#11) : `wood_part_schema.py` (propriétés, énumérations,
  valeurs par défaut, modes d'édition) et `wood_part_restore.py` (contrôles de la réouverture) ;
  chemin de `WoodPart` inchangé. Alias de type et modes d'édition partagés dans
  `features/freecad_types.py`, `translated()` déplacée de `features/library.py` vers
  `features/i18n.py` ; bibliothèque lue une fois par réouverture d'une pièce.
- Suites de la revue de code J3, sans changement de comportement ni de document : type des
  paramètres d'assemblage déclaré par `PARAMS`, bases communes `StatelessProxy` (proxys) et
  `PanelEditing` (ViewProviders), aides partagées des panneaux (`UpdateGuard`,
  `expression_of`, `aborted_on_error`, `panel_title`) et de la vue rapport (`report_warning`),
  bornes du nombre de tourillons lues dans la propriété ; code mort retiré (`to_host`,
  `to_guest`, `TextureCache.usable`, `BudgetedCache.clear`, `JOINT_CLASSES`).

### Corrigé
- Robustesse de la pièce de bois (issue #13, J2a) : `record_of` et `set_material` lèvent
  `UnsupportedPartError` (message traduit) au lieu de `KeyError` pour une catégorie ou un sens du
  fil inconnus ; une pièce d'un document plus récent (`Version` > `MODEL_VERSION`) a son
  `Material` en lecture seule, `onChanged` n'en suit plus le choix et le panneau de tâche
  l'ouvre avec le type et le matériau inactifs et un message ; la réparation d'un `MaterialId`
  d'un type inattendu retrouve le matériau d'après le libellé `Material` (`find_by_name`) avant
  de prendre le matériau par défaut. Docstrings de `wood_part_restore` et `apply_editor_modes`,
  ADR 0003 (§ Limite : propriété d'un type inattendu supprimée même sur un document plus récent).
- Pièce accrochée à une seule arête (J6) : elle reprend la rotation de l'objet sélectionné au lieu
  d'être tournée d'un quart de tour quand l'arête suit la largeur (`source_orientation`).
- Revue finale de J6 : copier-coller, Std Dupliquer et fusion de documents ne donnent plus deux
  pièces (ni deux pièces usinées) de même libellé : la copie de « M1 » s'appelle « M1 (2) » et sa
  pièce usinée « M1 (2) (usinée) », repère inchangé ; une réouverture ordinaire et une annulation
  n'écrivent rien (spécification J6, L5 bis).
- Accrochage : un vecteur de norme nulle (arête de longueur nulle) lève une `ValueError` rattrapée
  par l'accrochage au lieu d'une `ZeroDivisionError`.
- Panneau de la pièce de bois : ensemble supprimé pendant que le panneau est ouvert, « OK »
  affiche le message de refus (pièce créée hors de l'ensemble) et rétablit la transparence ; les
  boutons X, Y, Z mettent aussitôt à jour la ligne « Contre » et les notices.
- Panneau de la brute ouvert depuis sa pièce usinée puis fermé par FreeCAD (brute supprimée,
  Édition > Annuler) : le mode édition est quitté même si la pièce usinée a perdu sa brute.
- Réouverture d'un document où une propriété de la pièce a un type inattendu (par exemple
  `Category` en texte) : la propriété est recréée avec sa valeur par défaut, avec
  avertissement, au lieu de faire échouer `record_of` (#11).
- Document créé par une version plus récente de l'atelier : une valeur d'énumération inconnue
  est gardée (avertissement) au lieu d'être remplacée, donc perdue à l'enregistrement (#11).
- `record_of(...).density` arrondie à 6 décimales : 710 au lieu de 709,9999999999999 après
  réouverture (#11).
- Panneau de la pièce de bois (J1c-1, J1c-2) : un double-clic sur une pièce pendant qu'un
  panneau est ouvert est refusé, au lieu de fermer le panneau en validant ses modifications.
- Panneau (J1c-4, J1c-5) : la pièce supprimée (Édition > Supprimer, console) ferme le panneau ;
  Édition > Annuler pendant le panneau le ferme et quitte le mode édition, au lieu de laisser
  des modifications hors transaction.
- « OK » ou « Annuler » sans modification juste après Édition > Annuler (J1c-6) : plus
  d'entrée « Modifier une pièce de bois » parasite, la pile « Rétablir » est conservée.
- Repère, matériau ou sens du fil pilotés par une expression (J1c-7 à J1c-9, C6) : champ
  inactif, jamais écrit par le panneau, filtre « Type » compris.
- Bibliothèque de matériaux vide : la commande « Pièce de bois » est inactive et, lancée
  quand même, affiche un message traduit au lieu d'une trace d'exception.
- Avertissement d'épaisseur hors standard affiché en texte brut (`textFormat` PlainText).
- Pièce d'un assemblage modifiée par un script (défaut D1, J3) : `HostPart` et `GuestPart` sont
  en lecture seule dans l'éditeur de propriétés (l'inversion reste possible par « Inverser ») ;
  modifiées quand même, l'assemblage passe en erreur avec un message traduit (supprimer puis
  recréer l'assemblage) au lieu de rester valide sans usiner les pièces.

### Sécurité
- Liste de débit, relecture de sécurité de fin de J2 : collecte bornée à 20 000 visites
  (`MAX_VISITS`, liens multiples imbriqués : 2^n chemins) avec l'avertissement « liste tronquée »,
  et quantités plafonnées à 1 000 000 (`MAX_QUANTITY`, avertissement) contre les
  `ElementCount` géants et l'`OverflowError` des totaux ; `Sheet` n'est réécrite que si c'est une
  feuille marquée `MenuiserieCutList` du même document (sinon avertissement dans la vue
  rapport) ; `mustExecute` faux pour un document plus récent que l'atelier ; export CSV
  tolérant aux substitutions isolées (`errors="replace"`) ; nouveau fichier exporté en
  `0o666 & ~umask` (umask lu dans `/proc/self/status`, sinon `os.umask` rétabli aussitôt) ;
  chemins échappés dans les messages du PDF et de la barre d'état, `fsync` du PDF temporaire
  avant remplacement, `validated_path` documente qu'un lien symbolique est remplacé.
- Panneau des assemblages (audit de sécurité J3) : libellés des pièces hôte et invitée en texte
  brut, libellé de l'assemblage cité tronqué et échappé dans le titre.
- Tourillons automatiques plafonnés à 50 (`MAX_DOWEL_COUNT`), même sur un très long contact
  (20 m), comme le nombre saisi.
- Fermer le document pendant le panneau de création faisait planter FreeCAD 1.0 (J1c-3, audit
  B1) : le panneau est désormais fermé avec le document et la commande redevient active.
- Une exception à l'ouverture du panneau (création ou modification) ne laisse plus ni pièce ni
  transaction ouverte : le panneau est construit avant d'être affiché et la transaction est
  abandonnée avant de propager l'exception (audit A1).
- Bibliothèque de matériaux : lecture par un seul descripteur (`os.open` non bloquant, `fstat`,
  lecture bornée), clés JSON en double refusées, libellés sans caractère invisible, bidi, de
  contrôle ou demi-substitut, clés inconnues citées tronquées et échappées, au plus 200 anomalies
  par chargement, chemins de texture confinés au dossier du fichier de bibliothèque.
- Réouverture d'un document : libellé de la pièce, `MaterialId` et valeurs inconnues cités
  tronqués et échappés dans la vue rapport ; listes canoniques de `Category` et
  `GrainDirection` rétablies (valeur inconnue remplacée, avec avertissement) ; `Version` d'un
  type inattendu traitée comme un ancien fichier ; `ShapeAppearance` vide toléré.
- CI : dossier utilisateur FreeCAD temporaire pour les tests d'intégration.
- Images de texture (audit de sécurité J1d) : fichier ouvert une seule fois et décodé en mémoire
  (`core/texture_file.py` : confinement au dossier de la bibliothèque revérifié à chaque
  ouverture, `O_NOFOLLOW`, `O_NONBLOCK`, contrôle par `fstat`, lecture bornée), sans réouverture
  par le nom. JPEG de plus de 100 balayages refusé avant décodage (un JPEG
  progressif aux milliers de balayages vides figeait l'interface) ; PNG dont les données
  décompressées dépassent la taille de l'image annoncée refusé (bombe de décompression), sans
  décompresser au-delà ; mémoire des textures bornée à 256 Mio d'images décodées vivantes, y
  compris celles encore affichées, et nœud partagé par les liens physiques d'une même image ;
  chemin de l'image cité entier et échappé dans les avertissements.
