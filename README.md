# Menuiserie — atelier FreeCAD

Atelier (workbench) FreeCAD pour concevoir des meubles et ouvrages de menuiserie de façon
paramétrique : pièces de bois réelles, assemblages classiques et liste de débit automatique.

> **Statut : en développement (jalon J4 – ensembles et gabarit Caisson).** La pièce de bois
> paramétrique se crée depuis la barre d'outils ou la console Python, et se modifie dans son panneau de tâche
> ou dans l'éditeur de propriétés ; elle s'affiche avec la texture de son matériau quand la
> bibliothèque en fournit une.

## Fonctionnalités prévues

| Jalon | Contenu |
|---|---|
| J0 | Fondations : atelier chargeable, CI, outillage qualité |
| J1 | Pièce de bois paramétrique, bibliothèque d'essences et de panneaux |
| J2 | Liste de débit (tableau FreeCAD, export CSV et PDF, numérotation des repères) |
| J3 | Assemblages : tenon-mortaise, rainure-languette, tourillons |
| J4 | Ensembles (cotes et onglet **Ensemble**), mi-bois, queue d'aronde, onglet, gabarit de caisson |
| J5 | Plans TechDraw, traductions, publication dans l'Addon Manager |

## Prérequis

- FreeCAD **26.3** ou plus récent.

## Installation (développement)

Clonez le dépôt dans le dossier `Mod` de votre profil FreeCAD, puis redémarrez FreeCAD :

| Système | Dossier `Mod` |
|---|---|
| Linux | `~/.local/share/FreeCAD/Mod/` |
| macOS | `~/Library/Application Support/FreeCAD/Mod/` |
| Windows | `%APPDATA%\FreeCAD\Mod\` |

```sh
git clone https://github.com/jvmenthon/freecad-menuiserie.git <dossier Mod>/Menuiserie
```

L'atelier **Menuiserie** apparaît alors dans la liste des ateliers.

Depuis FreeCAD 26.3, un fichier ne recharge que les modules situés dans un dossier `Mod` (ou
installés par le gestionnaire d'extensions) : un atelier ajouté par `PYTHONPATH` ou `pip` ne
retrouverait pas ses pièces à la réouverture d'un fichier.

## Pièce de bois (barre d'outils)

Dans l'atelier **Menuiserie**, la commande **Pièce de bois** (barre d'outils ou menu
*Menuiserie*) crée une planche de chêne de 800 × 200 × 22 mm et ouvre son panneau de tâche :
repère, type et matériau, sens du fil, cotes finies (avec unités : `80 cm`, `2'`), épaisseurs
standard du matériau en un clic et surcotes de débit. Chaque modification est visible
aussitôt ; **OK** crée une seule entrée d'annulation, **Annuler** ne laisse rien. Un
double-clic sur une pièce rouvre le panneau ; une cote pilotée par une expression y reste
pilotée.

## Poser une pièce contre une autre

Avant de lancer **Pièce de bois**, sélectionnez dans la vue 3D une à trois **faces, arêtes ou
sommets** (pièces de bois, pièces d'un ensemble ou d'un Std Part, objets d'un autre atelier :
Part, PartDesign, esquisse…). La nouvelle pièce apparaît en aperçu semi-transparent **contre** ces
éléments, du côté extérieur de la matière, et le groupe *Rotation* du panneau les cite
(« Contre : Face3 de « Côté gauche » »). Rien de ce que vous avez sélectionné n'est modifié ni
désélectionné.

- **Une face** : la pièce est posée à plat sur la face, par le coin le plus proche du point où vous
  avez cliqué, vers l'intérieur de la face.
- **Une arête** : la pièce s'appuie sur la face voisine la plus tournée vers vous, une de ses
  arêtes confondue avec l'arête choisie.
- **Un sommet** : un coin de la pièce sur le sommet, dans le quart d'espace libre.
- **Deux ou trois éléments** : la pièce touche tous les éléments. Deux faces en vis-à-vis
  (l'intérieur de deux joues) étirent la longueur de la pièce à l'écart entre elles, sans jamais
  changer l'épaisseur ; vous pouvez ensuite saisir la cote que vous voulez, votre saisie
  l'emporte. Un élément qui n'est pas d'équerre avec le premier est ignoré, avec un message.
- Les boutons **X**, **Y**, **Z** font tourner la pièce d'un quart de tour autour de l'axe du
  document sans la détacher de ce qu'elle touche. Contre une face inclinée, ils tournent autour des
  axes de cette face (sa normale et ses arêtes) : limite connue, utilisez Std Transform pour un
  autre axe.
- Si le premier élément est dans un Std Part, la pièce y est créée (même s'il est tourné ou
  déplacé) ; vu à travers un lien, la pièce reste à côté de la copie. Si c'est un membre d'un
  ensemble, la case **Ajouter à l'ensemble « … »** est cochée : la pièce suit ensuite les cotes
  de l'ensemble ; décochez-la pour la laisser à part.

La pièce ne garde aucun lien avec ce qu'elle touche : si l'élément bouge ensuite, elle ne le suit
pas (passez par l'ensemble pour un meuble paramétrique). La sélection se fait **avant** de lancer
la commande. Les éléments d'un même objet sont pris dans l'ordre de FreeCAD, qui regroupe les
sélections par objet.

## Déplacer une pièce à la souris

Quand l'atelier **Menuiserie** est actif, cliquez une pièce (brute, usinée ou assemblage) : trois
**flèches** apparaissent en son centre, selon **ses** axes (X rouge, Y vert, Z bleu ; une pièce
tournée a des flèches tournées). Tirez une flèche : la pièce suit la souris le long de cet axe
seulement. Un Ctrl+Z annule le glissement (« Déplacer la pièce »). Seul le clic gauche **sur une
flèche** est pris : sélection, cadre de sélection, rotation et zoom de la vue restent à FreeCAD,
quel que soit le style de navigation. Plusieurs pièces sélectionnées : pas de flèches.

- **Aimant** : à moins de 10 pixels d'une face, d'une arête ou d'un sommet d'une pièce voisine
  (de l'atelier ou de tout autre objet Part), la face de la pièce vient s'y coller (contact) ou
  s'y aligner (affleurement) et le guide s'allume en rose. **Maj** enfoncée coupe l'aimant.
- **Échap** pendant le glissement ramène la pièce là où elle était au début du geste.
- **Panneau de la pièce ouvert** (création ou double-clic) : les flèches sont sur la pièce du
  panneau et des **poignées** orange apparaissent au milieu des bouts et des rives : tirez-en
  une pour changer la longueur ou la largeur, la face opposée ne bouge pas. Une pièce en **massif**
  a deux poignées de plus (dessus et dessous) pour l'épaisseur ; l'épaisseur d'un panneau
  (contreplaqué, MDF, mélaminé) vient de la bibliothèque, sans poignée. Les champs du panneau suivent la souris et tout reste dans la transaction du
  panneau : « Annuler » ramène la pièce à son état d'avant le panneau.
- **Pièce d'un ensemble** : l'ensemble est relié au relâchement, sans changer ses options. Une
  formule de l'utilisateur sur une position retire la flèche de cet axe ; une pièce verrouillée
  (« Cotes fixes ») n'a pas de poignées. Un déplacement ne change
  ni la cote de l'ensemble ni une épaisseur : il n'est jamais refusé pour une rangée bloquée. Une
  épaisseur tirée est gardée et la rangée se recalcule, comme une épaisseur saisie dans le panneau.
- Un assemblage qui ne touche plus ses pièces après le glissement est gardé, avec un
  avertissement dans la vue rapport.

Le glissement ne crée aucun lien : une pièce posée à la souris ne suit pas sa voisine si celle-ci
bouge (passez par l'ensemble). Recette : `docs/recette/souris-et-distances.md`.

## Assembler deux pièces

Une commande qui attend une sélection est grisée tant que la sélection ne convient pas :
laissez la souris sur son bouton, la dernière ligne de l'infobulle (« Prérequis : deux pièces
sélectionnées… ») dit quoi sélectionner.

Sélectionnez deux pièces (dans l'arbre ou la vue 3D), puis **Tenon-mortaise**,
**Rainure-languette**, **Feuillure**, **Tourillons**, **Mi-bois**, **Queue d'aronde**,
**Onglet** ou **Collage** (barre d'outils ou menu *Menuiserie*).
L'atelier devine quelle pièce reçoit la mortaise (la traverse dont le bout touche le montant
porte le tenon) et ouvre le panneau de l'assemblage : pièces reliées, bouton **Inverser** pour
échanger leurs rôles, et un champ par paramètre. Une cote cochée **Auto** suit les pièces
(proportions de menuisier, valeur effective affichée) ; décochez-la pour saisir une valeur fixe.
Chaque pièce assemblée devient une « pièce usinée » (tenons ajoutés, mortaises creusées), sa
pièce brute rangée dessous dans l'arbre. Un double-clic sur un assemblage rouvre son panneau,
un double-clic sur une pièce usinée ouvre celui de sa brute.
Pour un **Onglet**, dessinez les deux pièces à leur longueur hors tout (de pointe longue à pointe
longue), qui se chevauchent au coin : la coupe passe par le coin extérieur et le coin intérieur
(45° pour deux largeurs égales) et le panneau affiche les angles de coupe.
Un **Collage** relie deux pièces qui se touchent par une face (au moins 100 mm²), sans usinage :
les pièces et la liste de débit sont inchangées ; si les pièces s'écartent, l'assemblage est défait
(**Réparer les assemblages**).

## Vérifier l'assemblage

**Vérifier l'assemblage** (barre *Assemblages* ou menu *Menuiserie*) cherche les pièces qui se
traversent, celles qui se touchent sans assemblage et celles que rien ne tient. Avec une
sélection, ses pièces sont vérifiées contre tout le document ; sans sélection, tout le document.
Le résultat reste affiché dans un tableau sous la vue 3D, qui ne bloque aucune commande : une ligne
par problème (**Collision**, **Collision malgré un assemblage**, **Contact sans assemblage**,
**Non tenue**, **Dans le vide**), avec les pièces, la mesure (volume commun, surface de contact,
écart) et les actions possibles. Un clic sur une ligne sélectionne ses pièces et dessine dans la
vue 3D le volume commun en rouge et la face de contact en orange (rien n'est écrit dans le
document) ; un double-clic centre la vue sur elles.

- **Assembler…** propose les types d'assemblage pour les deux pièces ; **Coller** crée directement
  un Collage entre elles (une entrée d'annulation) ; **Rapprocher…** déplace ou agrandit une pièce
  à 20 mm ou moins jusqu'au contact.
- Le tableau se refait seul après chaque recalcul du document tant qu'il est ouvert ;
  **Revérifier** le refait à la demande, **Annuler** arrête un calcul long.
- Chaque document garde son rapport ; le tableau montre celui du document actif.
- Les seuils sont réglables dans *Édition > Préférences > Menuiserie*, groupe **Vérification de
  l'assemblage** (affichez les réglages avancés) : tolérance de contact (0,01 mm), volume minimal
  d'une collision (1 mm³), surface minimale d'un contact (100 mm²) et écart maximal de
  **Rapprocher…** (20 mm). Ils sont relus à chaque vérification ; les valeurs par défaut
  conviennent à la plupart des projets.
- Depuis un script : `api.check_interferences(doc)` (lecture seule, rapport `InterferenceReport`).

## Percer et découper une pièce

Sélectionnez une ou plusieurs pièces de bois (brutes ou usinées), puis **Percer** (trou, trou lamé,
trou fraisé) ou **Découper** (lumière à l'une des huit formes, encoche, découpe de bord, rainure
arrêtée, coin), dans la barre d'outils et le menu *Usinages*. Un seul panneau règle le type, la
forme (vignettes), les cotes, la face (Parement, Contre-parement, Chant 1 et 2, Bout 1 et 2), la
position (du début, centre ou fin de la face, expressions permises), la profondeur ou
« Débouchant » et la série (ligne, grille, préréglage système 32), avec un aperçu en direct dans
la vue 3D ; une cote refusée s'affiche dans le panneau et grise **OK**. **OK** valide en une seule
entrée d'annulation, **Annuler** ne change rien. Un double-clic sur un usinage rouvre son panneau.
Le bouton ⌖ à côté d'une cote la fait **se référer à une autre pièce ou à un ensemble** : cliquez une
face, une pièce (Alt + clic : l'ensemble qui la contient) ou sélectionnez un ensemble ; la position se
mesure alors depuis le début, le milieu ou la fin de cette pièce (« = Étagère : milieu + 5 mm »), la
longueur ou la largeur d'une forme prend sa taille plus un jeu (« = Montant : taille + 1 mm »), et
l'usinage suit la pièce quand elle bouge ou change de taille. ✕ détache. Une pièce supprimée laisse
la dernière valeur et un avertissement ; une pièce qui dépend de la pièce usinée est refusée.

Un perçage ou une découpe d'une pièce seule (trou, trou lamé ou fraisé, lumière, encoche, rainure
arrêtée, coin) est un objet **Usinage**, rangé sous la pièce usinée de sa pièce dans l'arbre ; une
série (ligne, grille, système 32) reste un seul objet. La face se désigne par un code du repère de
la pièce (`Face.Z_POS` : parement ; `Face.Y_POS` : chant ; `Face.X_POS` : bout) et la position par
une cote ancrée au début, au centre ou à la fin de la face (« à 50 mm de la fin » reste à 50 mm
quand la pièce s'allonge) ; un décalage accepte une expression FreeCAD. Profondeur 0 : débouchant.
Un usinage impossible (entièrement hors de la pièce après un changement de cotes) est signalé dans
la vue rapport et la pièce est calculée sans lui. Depuis un script : `api.make_drilling(piece,
api.Drilling(...))` et `api.make_cutout(piece, api.Cutout(...))` (une transaction annulable chacun),
`api.set_machining` et `api.remove_machining`.

### Empreinte d'une pièce traversante

Pour qu'un montant, un tube ou une traverse passe à travers une étagère, sélectionnez **la pièce à
découper puis la ou les pièces traversantes** (ou la seule pièce à découper), puis **Empreinte**
(rubrique *Usinages*). Le panneau a trois étapes numérotées : ① la pièce à découper, ② les pièces
traversantes (avec une seule pièce sélectionnée, cliquez la pièce traversante dans la vue 3D ;
Ctrl + clic en ajoute une autre, la pastille ✕ la retire), ③ les réglages : le **jeu** tout autour
(0,5 mm par défaut) et la profondeur (**Débouchant**, ou une profondeur mesurée depuis la face du
côté de la pièce traversante). Le trou prend la **forme réelle** de la pièce traversante, jeu compris (un
montant de 45 x 45 donne un trou de 46 x 46 ; une pièce penchée, tournée, ronde ou profilée laisse
son empreinte exacte, jamais sa boîte d'encombrement) ; il **suit** la pièce traversante quand
elle bouge ou change de cotes, et elle n'est pas touchée. Deux pièces qui ne se touchent plus, ou une
pièce traversante supprimée : un avertissement dans la vue rapport, jamais une erreur. Une pièce
traversante qui dépend de la pièce découpée, ou la pièce découpée elle-même, est refusée. Le plan
de la pièce écrit « empreinte de Montant gauche, jeu 0,5 » et le débit compte les empreintes. Depuis
un script : `api.make_footprint(etagere, [montant], gap=0.5, depth=0)` et `api.set_footprint`.

### Découper d'après une esquisse

Dans **Découper**, la vignette **Esquisse** découpe le contour fermé d'une esquisse Sketcher posée
sur une face de la pièce (rosace, forme libre). Trois façons de l'obtenir : choisir une esquisse
du document dans la liste ; **Nouvelle esquisse sur cette face**, qui crée une esquisse rattachée à
la face choisie de la pièce (brute), valide le panneau et l'ouvre pour la dessiner ; ou en poser une
vous-même (Sketcher, rattachement à une face). Son plan doit être **parallèle à une face de la
pièce** (à 1° près) : la face est déduite de l'endroit où se trouve l'esquisse, sinon un message
l'explique. Tous les contours doivent être **fermés** ; un contour dans un autre est un **îlot** de
matière. La profondeur se règle comme ailleurs (**Débouchant** ou une profondeur depuis la face).
Les **cotes nommées** de l'esquisse (donnez un nom à une cote dans Sketcher) sont montrées dans le
panneau et se règlent là ; la pièce suit l'esquisse quand on la modifie. Esquisse supprimée, vide,
ouverte ou qui n'est plus parallèle à la face : un avertissement dans la vue rapport, la pièce est
calculée sans cette découpe, jamais une erreur. Le plan de la pièce écrit « découpe d'après
esquisse Rosace, prof. 10 (Parement) » et le débit compte « 1 découpe par esquisse ». Depuis un
script : `api.make_sketch_cut(planche, esquisse, depth=10)`, `api.set_sketch_cut`,
`api.sketch_datums` et `api.set_sketch_datum(decoupe, "largeur", 150)`, `api.new_sketch_on_face`.
Limite : « Nouvelle esquisse » ne sert pas pour une pièce en bois de forme libre (posez l'esquisse
vous-même sur sa face) ; une face oblique ou courbe d'une telle pièce n'est pas prise en charge.

### Modifier le contour d'une pièce dans la vue 3D

La commande **Contour** (rubrique « Usinages », avec la pièce sélectionnée) ouvre le panneau
« Contour — Étagère 2 » (le nom de la pièce) : la pièce reçoit un contour à quatre coins (la pièce entière, rien n'est
enlevé) dont chaque point est une poignée carrée dans la vue 3D, avec toutes les cotes du contour
affichées. **Glissez un point** pour le déplacer dans la face (il s'aimante au millimètre, aux bords,
au milieu et aux autres points), **double-cliquez sur une arête** pour y ajouter un point, **Suppr**
retire le point actif, **Échap** annule le geste en cours. Le point actif (en orange) se règle aussi
dans le panneau : « Le long (u) » et « En travers (v) » par une référence (Début, Milieu, Fin) et une
valeur (« à 30 mm de la fin » reste vrai quand la pièce s'allonge), et un « Rayon » qui arrondit le
sommet (arc). La matière **hors du contour** est enlevée sur toute l'épaisseur, **dans la boîte de la
pièce seulement** : un tenon qui dépasse n'est jamais touché, et les points ne sortent pas de la
pièce (pour l'agrandir, changez ses cotes ; le contour suit). Un contour qui se recoupe est refusé
(message, dernière forme valide gardée). Sur le parement ou le contre-parement seulement. Le plan de
la pièce écrit « contour à 5 points (Parement) » ; le débit garde la brute. Double-clic sur l'usinage
Contour : le panneau revient. Depuis un script : `api.make_contour(planche, api.ContourCut(points))`
(`ContourPoint` : cotes ancrées et rayon), `api.set_contour`, `api.machining_contour`.
Limite : la cote d'un côté se saisit dans le panneau (un clic sur la cote dans la vue y donne le
focus au champ du point) ; pas de poignée d'arête.

## Définir une distance

Sélectionnez **deux éléments** (face, arête ou sommet) de **deux objets différents**, dans la vue
3D ou dans l'arbre, puis **Définir une distance** (clic droit, menu ou barre d'outils
*Menuiserie*). Le panneau donne la distance actuelle et un champ **Distance** (unités et calculs
de FreeCAD : `320 mm`, `300 mm + 20 mm`) : la pièce déplacée suit la saisie dans la vue 3D. Par
défaut la pièce du **second** élément choisi bouge ; **Inverser** déplace l'autre. Seules les
pièces de l'atelier bougent : un objet d'un autre atelier sert de référence. Les éléments doivent
être parallèles (faces, arêtes droites) ; entre deux sommets, la liste **Direction** mesure en
ligne droite ou sur l'axe X, Y ou Z. Une pièce d'un ensemble reste reliée à lui ; un axe piloté
par une formule de l'utilisateur est refusé. **OK** valide en une seule entrée d'annulation,
**Annuler** ne change rien. Depuis un script : `api.set_distance(a, b, 320)` avec deux
`api.PickedElement(objet, "Face3")`.

Pour deux pièces d'un **même ensemble**, la case **Garder cette distance** (cochée par défaut ;
grisée, avec la raison en infobulle, si la distance ne peut pas être gardée) crée un objet
`Distance` dans le groupe de l'ensemble : quand l'ensemble change de cote, les pièces gardent
cette distance au lieu de la proportion d'origine. Double-clic sur la Distance dans l'arbre pour
changer sa valeur ; décochez la case puis **OK** pour ne plus la garder. Une rangée bloquée par
la distance est refusée avec le bouton **Ne plus garder et appliquer**. Depuis un script :
`api.set_distance(a, b, 320, keep=True)`.

## Modifier un ensemble

Sélectionnez les pièces à regrouper, puis **Ensemble** : l'atelier crée un ensemble (largeur,
profondeur, hauteur de la boîte qui contient les pièces) et relie chaque pièce à ses cotes par
des expressions FreeCAD ordinaires, visibles dans l'éditeur de propriétés. Par défaut, toute
distance entre une face et le bord de l'ensemble de son côté est **fixe** : la pièce suit ce
bord quand la cote change. Un double-clic sur l'ensemble ouvre son panneau : les trois cotes,
la liste des pièces (colonne **Suit** : étirée, déplacée, proportion, fixe, formule) et, pour
la pièce choisie, son mode (**Reste en place** ou **Proportion**) et ses six distances aux
bords avec une case **fixe** à décocher là où elle doit rester en place. Une cote qui
casserait une pièce ou un assemblage est refusée dans le panneau (dans l'éditeur de
propriétés, elle est appliquée avec un avertissement et reste annulable). Vos propres formules
sont toujours gardées. **Ajouter à l'ensemble** et **Retirer de l'ensemble** changent ses
pièces ; après une retouche à la main (plateau passé de 30 à 40 mm), **Relier les pièces**
recalcule les expressions. Pour déplacer, tourner ou dupliquer l'ensemble, rangez l'ensemble et
ses pièces dans un **Std Part**, puis utilisez **App::Link**.

Depuis la console Python, `api.set_edge_distance(piece, "Left", 10)` règle la distance entre
une face de la pièce et ce bord de l'ensemble, comme le champ du panneau.

## Gabarit Caisson

Le bouton **Caisson** ouvre un panneau de paramètres (dimensions, épaisseurs, feuillure du fond,
étagères, assemblage des côtés) avec aperçu dans la vue 3D, puis crée côtés, dessus, dessous,
fond, étagères et assemblages. Le résultat est un **ensemble ordinaire** : il se modifie par le
même panneau (double-clic) et ne se régénère jamais depuis le gabarit, qui ne sert qu'à le
construire (voir l'ADR 0010).

## Liste de débit

**Liste de débit** écrit dans le document une feuille de calcul « Liste de débit » et l'ouvre
dans un onglet : une ligne par groupe de pièces identiques (repère, quantité, cotes finies et
de débit, matériau, fil, volume, masse), puis les totaux par matériau et par épaisseur de débit et les tourillons en
fournitures. Les tenons et queues d'aronde sont **compris** dans la longueur de débit ; une
pièce vue par un `App::Link` compte une fois de plus. La liste couvre les objets
**sélectionnés** (pièces, ensemble, Std Part), sinon tout le document. La liste est
**vivante** : la commande crée aussi un objet « Mise à jour de la liste de débit » qui réécrit
la feuille à chaque recalcul du document (cote modifiée, pièce ajoutée ou supprimée, tenon
changé) ; Annuler restaure feuille et pièces ensemble. Supprimer cet objet arrête la mise à
jour, relancer la commande la rétablit. Les colonnes que vous ajoutez à droite de la colonne O
sont gardées, et la feuille reste une feuille FreeCAD ordinaire, lisible sans l'atelier.
**Aperçu de la liste de débit** ouvre, avant tout export, une fenêtre qui montre la liste telle
qu'elle sera exportée, avec la **miniature** isométrique de la pièce à chaque ligne (tenons et
queues d'aronde visibles) et les boutons « Exporter en PDF… », « Exporter en CSV… » ; le PDF
contient les mêmes miniatures. **Exporter la liste de débit (CSV)…** enregistre la même liste dans un fichier CSV (UTF-8 avec BOM).
Le **format se choisit dans la boîte d'enregistrement** : *français* (point-virgule, virgule
décimale, ouvert directement par Excel ou LibreOffice en français) ou *international* (virgule,
point décimal). Le format français est proposé d'abord quand FreeCAD est en français ; ensuite
le dernier choix est retenu. Depuis la console : `api.export_cut_list_csv(doc, "debit.csv",
dialect=api.FRENCH_CSV)`. Avant la liste, l'aperçu et les exports, si des pièces n'ont pas de repère, une boîte propose de **numéroter automatiquement**, de **continuer** sans repère ou d'**annuler**.
**Exporter la liste de débit (PDF)…** produit un PDF prêt à imprimer (A4 paysage, marges de
10 mm : titre, date, portée, tableau, totaux, fournitures et avertissements). **Numéroter les
repères** donne un repère `M1`, `M2`… à chaque groupe de pièces identiques qui n'en a pas (les
repères existants ne changent pas, le libellé de la pièce suit le repère) ; Annuler le retire en
une fois. Ces commandes portent sur la sélection, sinon sur tout le document. Depuis la
console : `api.make_cut_list(doc)`, `api.export_cut_list_csv(doc, "debit.csv")`,
`api.export_cut_list_pdf(doc, "debit.pdf")` (demande l'interface de FreeCAD : Qt dessine le
PDF) et `api.number_marks(doc)`.

## Pièce de bois (console Python)

```python
from freecad.menuiserie.api import make_wood_part

planche = make_wood_part(800, 200, 22, "chene")  # longueur, largeur, épaisseur finies en mm
planche.Length = 1000  # ou depuis l'éditeur de propriétés
planche.Material = "Hêtre"  # masse volumique, catégorie, fil et surcotes suivent
```

La pièce est un parallélépipède : longueur selon X, largeur selon Y, épaisseur selon Z, dans
son repère local ; on l'oriente avec `Placement`. Elle garde l'identifiant, la catégorie et la
masse volumique de son matériau : un plan ouvert sur une autre machine reste exact. Pour pouvoir
annuler une création depuis un script, encadrez-la par `doc.openTransaction(…)` et
`doc.commitTransaction()`.

## Ajouter une essence

L'atelier lit, en plus de sa bibliothèque intégrée (`freecad/menuiserie/data/materiaux.json`), un
fichier personnel qu'il ne crée ni ne modifie jamais :

| Système | Fichier (dossier de données utilisateur de FreeCAD) |
|---|---|
| Linux | `~/.local/share/FreeCAD/Menuiserie/materiaux.json` |
| macOS | `~/Library/Application Support/FreeCAD/Menuiserie/materiaux.json` |
| Windows | `%APPDATA%\FreeCAD\Menuiserie\materiaux.json` |

Selon la version de FreeCAD, ce dossier peut être versionné (par exemple `…/FreeCAD/v1-1/`) :
`FreeCAD.getUserAppDataDir()` dans la console Python donne le bon. Pour utiliser un autre
fichier (bibliothèque partagée), renseignez le paramètre `UserLibraryPath` de
`BaseApp/Preferences/Mod/Menuiserie` :

```python
FreeCAD.ParamGet("User parameter:BaseApp/Preferences/Mod/Menuiserie").SetString(
    "UserLibraryPath", "/chemin/vers/materiaux.json"
)
```

Exemple complet (format 1, encodage UTF-8) :

```json
{
  "format": 1,
  "materials": [
    {
      "id": "erable",
      "kind": "solid",
      "name": {"fr": "Érable", "en": "Maple"},
      "density": 650,
      "thicknesses": [22, 27, 34],
      "color": "#E8D2A8"
    },
    {
      "id": "cp-chene",
      "kind": "plywood",
      "name": "Contreplaqué plaqué chêne",
      "density": 680,
      "thicknesses": [10, 15, 19],
      "color": "#C49A6C",
      "has_grain": true
    }
  ]
}
```

- `id` : identifiant stable (minuscules sans accent, chiffres, tirets), enregistré dans les plans ;
  un `id` de la bibliothèque intégrée **remplace** entièrement ce matériau.
- `kind` : `solid` (massif), `plywood` (contreplaqué), `mdf` ou `melamine`.
- `name` : libellé français, ou libellés par langue ; il doit être unique.
- `density` : masse volumique en kg/m³ (50 à 2000) ; `thicknesses` : épaisseurs standard en mm
  (0,1 à 300) ; `color` : couleur d'affichage `#RRGGBB` ; `has_grain` (facultatif) : fil du bois ;
  `rough_thicknesses` (facultatif, massif) : épaisseurs de **brut** du commerce en mm (mêmes
  bornes que `thicknesses`) : la liste de débit arrondit l'épaisseur de débit à la plus petite
  épaisseur de brut qui couvre l'épaisseur finie + 3 mm de rabotage au moins
  ([ADR 0015](docs/adr/0015-epaisseurs-de-brut.md)). Sans ce champ, pas d'arrondi.

Le fichier est lu une fois par session ; après l'avoir modifié, relancez FreeCAD ou exécutez
`from freecad.menuiserie.features.library import reload_library; reload_library()`. Une entrée
invalide est ignorée seule et signalée dans la vue rapport ; les pièces déjà créées gardent
leurs valeurs.

## Ajouter une texture

Un matériau peut afficher une image (veinage, décor) à la place de sa couleur. Ajoutez à son
entrée une clé `texture` :

```json
{
  "id": "noyer-noir",
  "kind": "solid",
  "name": "Noyer noir",
  "density": 610,
  "thicknesses": [22, 27],
  "color": "#4A3326",
  "texture": {"image": "textures/noyer-noir.jpg", "size": [600, 200]}
}
```

- `image` : chemin **relatif** au dossier du fichier `materiaux.json` (séparateur `/`, sans
  `..`), qui doit y rester (un lien symbolique qui en sort est refusé) ; image **PNG** ou
  **JPEG** (`.png`, `.jpg`, `.jpeg`), de **16 Mio** et **4 096 pixels** de côté au plus (un
  JPEG progressif compte au plus 100 balayages).
- `size` : largeur et hauteur **réelles**, en mm (10 à 10 000), couvertes par l'image : une
  image de 600 × 200 mm couvre 600 mm de pièce, quelle que soit sa taille, et se répète au-delà.
- **Sens du fil = largeur de l'image** : orientez la photo pour que le veinage soit horizontal.
  Sur la pièce, il suit la propriété `GrainDirection` (longueur, largeur ; « sans fil » comme
  longueur).

L'image n'est jamais enregistrée dans le plan (`.FCStd`) : elle est relue dans la bibliothèque
à l'ouverture. Sur une machine qui ne l'a pas, ou si elle est absente, illisible ou trop grande,
la pièce garde la couleur `color` du matériau (un avertissement par image dans la vue rapport).
Les textures affichées en même temps occupent au plus 256 Mio d'images décodées (environ cinq
images de 4 096 × 4 096 pixels) ; au-delà, les pièces suivantes gardent leur couleur.
Les faces en bois de bout montrent une bande étirée de l'image ; une pièce sélectionnée ou
survolée s'affiche unie, sans sa texture, le temps de la sélection. Après avoir modifié la
bibliothèque, `reload_library()` puis un nouveau choix de matériau, ou la réouverture du plan,
mettent l'affichage à jour.

## Contribuer

Voir [CONTRIBUTING.md](CONTRIBUTING.md). Les décisions d'architecture sont consignées dans
[docs/adr](docs/adr).

## Licence

[LGPL-2.1-or-later](LICENSE), comme FreeCAD.
