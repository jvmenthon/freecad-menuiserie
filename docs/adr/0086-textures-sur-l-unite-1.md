# ADR 0086 — Textures de l'atelier sur l'unité de texture 1 (FreeCAD 26.3)

- Statut : **proposé**
- Date : 2026-12-10
- ADR liés : [0004 — Rendu des textures](0004-rendu-des-textures.md) (complété),
  [0084 — FreeCAD 26.3 minimum](0084-freecad-26-3-minimum.md)

## Contexte

jv, 2026-12-10 : « avec la nouvelle version, les faces perdent leur textures au survol et à la
sélection ». Sous FreeCAD 26.3, survoler ou sélectionner une face d'une pièce texturée rend
toute la pièce unie (blanc de base du modèle `MODULATE`, ADR 0004).

Cause, lue dans les sources de FreeCAD 26.3 (`src/Mod/Part/Gui/SoBrepFaceSet.cpp`, commit amont
b03d929 « PartGui: remap per-part face colors in Coin », présent sur `main` à la date de
rédaction) : `overrideMaterialBinding` prend désormais le relais dès qu'une face est survolée ou
sélectionnée (`ctx->isHighlighted()` ou sélection non vide) et appelle
`SoTextureEnabledElement::set(state, this, false)` pour toute la forme. Sous FreeCAD 1.1, ce
chemin n'était pris qu'avec de la transparence ou des couleurs par face, et le survol d'une face
était dessiné par une passe séparée qui laissait la texture en place.

`SoTextureEnabledElement` ne désactive que l'**unité de texture 0** de Coin ; les autres unités
(`SoMultiTextureEnabledElement`) restent actives.

## Options

1. **Attendre une correction de FreeCAD** : la pièce reste unie au survol et à la sélection
   jusqu'à une version corrigée.
2. **Forcer FreeCAD à dessiner survol et sélection par passes séparées** (liaison de matériau
   que `overrideMaterialBinding` refuse) : avertissement de Coin à chaque session et liaison
   incohérente avec la seule couleur diffuse de la pièce.
3. **Placer la texture de l'atelier sur l'unité 1** (`SoTextureUnit`), là où le switch
   `MenuiserieTexture` est déjà (avant `SwitchNode`, ADR 0004, décision 1).

## Décision

Option 3. Le groupe du switch `MenuiserieTexture` devient : `SoTextureCoordinatePlane` (unité
0), `SoTextureUnit` (unité 1), le même `SoTextureCoordinatePlane` (unité 1), `SoTexture2`
partagé (absent quand la texture est masquée), puis `SoTextureUnit` (unité 0).

La projection reste aussi sur l'unité 0 à cause d'un défaut de Coin 4.0
(`SoTextureCoordinateBundle::get`) : quand Coin calcule les primitives d'une forme
(`generatePrimitives` : pick de la souris, rendu trié de la transparence, pièce en édition), il
lit la fonction de coordonnées de l'unité 0 dès qu'une unité active utilise une fonction ; sans
fonction sur l'unité 0, appel d'un pointeur nul et plantage de FreeCAD (constaté en CI à
l'ouverture du panneau d'une pièce, pile `SoIndexedFaceSet::generatePrimitives`).

Le `SoSwitch` et le `SoGroup` ne sauvegardent pas l'état de Coin : l'unité 0 est rétablie pour
que les nœuds de texture placés après par FreeCAD (apparence native) restent sur leur unité.

### Voile de sélection d'une pièce entière (jv, 2026-12-11)

jv a demandé un voile de couleur sur le bois plutôt que le bois multiplié par la couleur de
sélection, avec la même transparence que le reste (choix « Voile de couleur sur le bois », puis
« Voile sur la pièce entière »). Pour une face survolée ou sélectionnée, c'est impossible depuis
l'atelier : `SoBrepFaceSet` remplace lui-même la couleur de la face, et l'atelier ne peut que
multiplier le bois par elle. Pour une pièce sélectionnée entière (arbre, commande) :

- un `SoSwitch` `MenuiserieVeil` contenant un `SoTextureCombine` est placé dans le groupe, avant
  la texture de l'unité 1 (placé après, le nœud de texture remplace le mélange). Opération
  `INTERPOLATE` : couleur de sélection × opacité + bois × (1 − opacité) ; l'alpha du fragment
  est gardé (transparence de la pièce) ;
- opacité = 1 − `EDIT_TRANSPARENCY` / 100 : le voile est transparent à 60 %, comme une pièce en
  édition ; couleur = préférence `View/SelectionColor` de FreeCAD (bleu 0, 171, 255 par défaut
  en 26.3) ;
- un observateur de sélection (`gui/selection_veil.py`, posé à l'activation de l'atelier et
  retiré à sa désactivation, ADR 0007) allume le voile des pièces sélectionnées sans
  sous-élément et l'éteint des autres ; logique pure dans `core/selection_veil.py`.

Le bois voilé n'est pas ombré (le mélange ne reprend pas l'éclairage) tant que la pièce est
sélectionnée ; une face sélectionnée seule garde le rendu de FreeCAD.

### Arêtes noires d'une pièce sélectionnée (jv, 2026-12-14)

jv veut que les arêtes d'une pièce sélectionnée restent en trait noir. Sélectionnée entière,
une forme de FreeCAD 26.3 trace ses arêtes dans la couleur de sélection (`SoBrepEdgeSet`,
couleur posée directement dans l'état Coin, sans nœud modifiable), et le voile de l'unité 1
les teintait aussi. Pendant le voile, un second tracé des arêtes (`gui/plain_edges.py`) est
activé juste après le jeu d'arêtes de FreeCAD, dans son séparateur : mêmes indices (champs
connectés), donc même matériau et même style (`LineColor`, `LineWidth`) ; profondeur `LEQUAL`
pour recouvrir le tracé de la sélection ; unité 1 coupée (texture sans image) pour échapper au
voile ; il a son propre séparateur (rien ne déborde sur les nœuds suivants). Il est inséré au
premier voile (les modes d'affichage ne sont pas encore construits quand le ViewProvider est
rattaché) et contrôlé à chaque voile : si FreeCAD a reconstruit ses arêtes, il est détaché
(champs déconnectés) puis rattaché. La surbrillance au survol, tracée après dans les chemins
différés de FreeCAD, reste visible.

## Conséquences

- La texture reste affichée au survol et à la sélection ; la face survolée ou sélectionnée est
  teintée de la couleur de surbrillance de FreeCAD (modèle `MODULATE` sur cette couleur) au lieu
  d'être unie, ce qui garde la face repérable.
- Les arêtes et les sommets de FreeCAD ne coupent eux aussi que l'unité 0 : leur couleur est
  modulée par la texture comme les faces. Arêtes sombres et surbrillance restent lisibles
  (couleur foncée × bois clair).
- Pièce sélectionnée entière : voile de la couleur de sélection, bois visible mais non ombré,
  arêtes dans leur couleur (noir par défaut) ; atelier quitté : plus de voile (observateur
  retiré, voiles posés éteints).
- Vérifié par un rendu réel : scénario QTest `scenario_textures_selection` (softpipe en CI), qui
  mesure l'écart de luminosité d'une texture rayée sans sélection, face survolée, face
  sélectionnée, pièce sélectionnée (voile mesuré par sa teinte, retiré avec la sélection), pièce
  en édition et pièce transparente, avec un témoin uni, et clique (pick) sur la pièce
  texturée. Le rendu mesuré est celui de softpipe (Mesa logiciel) : sur une carte graphique
  réelle, l'aspect est à confirmer à la main dans FreeCAD 26.3. La structure du switch est
  vérifiée par
  `tests/gui/verifier_atelier.py` (unités 1 puis
  0, projection sur les deux).
- Si FreeCAD corrige `SoBrepFaceSet`, l'unité 1 reste valable ; revenir à l'unité 0 n'apporterait
  rien.
