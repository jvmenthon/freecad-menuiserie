# SPDX-License-Identifier: LGPL-2.1-or-later
"""Lance un scénario QTest dans FreeCAD et quitte avec son code de retour (CI).

    SCENARIO=tests.qtest.scenario_queue_aronde RAPPORT_QTEST=rapport.txt \\
        xvfb-run -a freecad tests/qtest/lanceur.py

Par rapport au mode test de FreeCAD (``freecad -t <module>``, pratique à la main) :

- le rapport ``unittest`` est écrit dans le fichier ``RAPPORT_QTEST`` au fil de l'eau : la sortie
  standard de FreeCAD est une console tamponnée, perdue si le processus plante ;
- une erreur d'import du scénario donne un rapport et le code 1, pas une boîte de dialogue ;
- un test sauté fait échouer le scénario ;
- le processus quitte par ``os._exit`` : l'arrêt normal de FreeCAD détruit les enveloppes PySide
  des widgets après leurs objets C++ et plante parfois (SIGSEGV dans
  ``Shiboken::BindingManager``), ce qui ferait échouer un scénario réussi.
"""

import os
import traceback
import unittest


def nettoyer() -> None:
    """Supprime les dossiers temporaires des vérifications d'interface utilisées par le scénario."""
    try:
        from tests.gui.temporaire import nettoyer as supprimer
    except ImportError:  # le scénario n'a pas pu non plus l'importer : rien à supprimer
        return
    supprimer()


def main() -> int:
    scenario, chemin = os.environ.get("SCENARIO"), os.environ.get("RAPPORT_QTEST")
    if not scenario or not chemin:
        return 2  # variables absentes : sortir plutôt que laisser FreeCAD ouvert
    with open(chemin, "w", encoding="utf-8", buffering=1) as rapport:
        try:
            suite = unittest.defaultTestLoader.loadTestsFromName(scenario)
            resultat = unittest.TextTestRunner(stream=rapport, verbosity=2).run(suite)
        except Exception:
            rapport.write(traceback.format_exc())
            return 1
        # Un test sauté n'est jamais un succès : les étapes d'un scénario ne sont sautées qu'après
        # un échec, et un ``skipTest`` posé à tort ferait passer un scénario sans l'exécuter.
        reussi = resultat.wasSuccessful() and resultat.testsRun and not resultat.skipped
        return 0 if reussi else 1


# Pas de garde ``__name__`` : FreeCAD exécute ce fichier, il n'est jamais importé.
code = main()
nettoyer()  # dossiers temporaires des vérifications : os._exit ne passe pas par atexit
os._exit(code)
