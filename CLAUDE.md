# Atelier FreeCAD « Menuiserie »

Workbench FreeCAD (≥ 26.3) de menuiserie paramétrique. Langue du projet : français
(docs, messages utilisateur, commits) ; identifiants de code en anglais.

- Règles de code, FreeCAD et git : voir `CONTRIBUTING.md` (à respecter strictement).
- Décisions d'architecture : `docs/adr/`. Toute décision structurante passe par un nouvel ADR.
- Rôles : `.claude/agents/` (architecte → dev → testeur ∥ sécurité → reviewer). La revue des PR
  est faite par les agents Claude (critères : `docs/revue/`) : corriger chaque point par sévérité,
  puis CI verte.
  Seul un humain fusionne.
- Vérifications avant toute PR :
  `ruff check . && ruff format --check . && mypy freecad tests && pylint freecad tests tools && pytest tests/unit`
