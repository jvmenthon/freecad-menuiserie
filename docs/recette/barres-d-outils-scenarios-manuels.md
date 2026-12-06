# Barres d'outils : traduction et état enregistré (revue de la PR #303, R7)

À faire à la première traduction ajoutée dans `resources/translations/` (aucune à ce jour), dans
FreeCAD 1.1, atelier Menuiserie actif :

1. Déplacer la barre « Menuiserie : Pièces » (ou la masquer), fermer FreeCAD, le rouvrir : la
   position et la visibilité sont conservées.
2. Changer la langue de l'interface (Édition > Préférences > Général), redémarrer : le titre de
   chaque barre est traduit, et la position et la visibilité de l'étape 1 sont toujours
   conservées (l'état est gardé sous la chaîne source, sinon le test
   `tests/unit/test_barres_d_outils.py` et le commentaire de `init_gui.py` sont à corriger).
3. Les huit barres gardent des titres distincts après traduction.
