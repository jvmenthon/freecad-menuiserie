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
b03d929 « PartGui: remap per-part face colors in Coin », toujours présent sur `main` le
2026-12-10) : `overrideMaterialBinding` prend désormais le relais dès qu'une face est survolée ou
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

Option 3. Le groupe du switch `MenuiserieTexture` devient : `SoTextureUnit` (unité 1),
`SoTextureCoordinatePlane`, `SoTexture2` partagé (absent quand la texture est masquée), puis
`SoTextureUnit` (unité 0). Le `SoSwitch` et le `SoGroup` ne sauvegardent pas l'état de Coin :
l'unité 0 est rétablie pour que les nœuds de texture placés après par FreeCAD (apparence native)
restent sur leur unité.

## Conséquences

- La texture reste affichée au survol et à la sélection ; la face survolée ou sélectionnée est
  teintée de la couleur de surbrillance de FreeCAD (modèle `MODULATE` sur cette couleur) au lieu
  d'être unie, ce qui garde la face repérable.
- Les arêtes et les sommets de FreeCAD ne coupent eux aussi que l'unité 0 : leur couleur est
  modulée par la texture comme les faces. Arêtes sombres et surbrillance restent lisibles
  (couleur foncée × bois clair).
- Vérifié par un rendu réel : scénario QTest `scenario_textures_selection` (softpipe en CI), qui
  mesure l'écart de luminosité d'une texture rayée sans sélection, face survolée, face
  sélectionnée et pièce sélectionnée, avec un témoin uni. La structure du switch est vérifiée par
  `tests/gui/verifier_atelier.py` (unités 1 puis 0).
- Si FreeCAD corrige `SoBrepFaceSet`, l'unité 1 reste valable ; revenir à l'unité 0 n'apporterait
  rien.
