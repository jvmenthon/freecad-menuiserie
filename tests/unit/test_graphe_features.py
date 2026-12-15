# SPDX-License-Identifier: LGPL-2.1-or-later
"""Graphe d'import de ``features/`` (ADR 0081, audit du 2026-12-06, F2, p3, p4).

Analyse statique (sans FreeCAD) : le graphe des imports de tête entre modules de ``features/``
est acyclique, et un import interne différé (dans une fonction) n'est admis que s'il figure dans
la liste blanche documentée, avec sa raison. Un cycle se règle en descendant le prédicat dans un
module de bas niveau ou en inscrivant une règle dans un crochet (:mod:`.hooks`), pas en
retardant l'import.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from pathlib import Path

from tests.unit.aides import ROOT

PACKAGE = "freecad.menuiserie.features"
HOOKS = f"{PACKAGE}.hooks"
FEATURES = ROOT / "freecad" / "menuiserie" / "features"
# Imports internes différés admis : (module, module importé) -> raison.
DEFERRED_ALLOWED: dict[tuple[str, str], str] = {}


def module_name(path: Path) -> str:
    relative = path.relative_to(ROOT).with_suffix("")
    parts = relative.parts[:-1] if relative.name == "__init__" else relative.parts
    return ".".join(parts)


def all_modules() -> dict[str, Path]:
    return {
        module_name(path): path
        for path in sorted(FEATURES.rglob("*.py"))
        if "__pycache__" not in path.parts
    }


def is_type_checking(node: ast.AST) -> bool:
    """``if TYPE_CHECKING:`` : import de typage seulement, sans effet à l'exécution."""
    return isinstance(node, ast.If) and "TYPE_CHECKING" in ast.unparse(node.test)


def import_nodes(tree: ast.AST, *, deferred: bool) -> Iterator[ast.stmt]:
    """Imports de tête (``deferred=False``) ou imports dans une fonction (``deferred=True``)."""

    def walk(node: ast.AST, inside_function: bool) -> Iterator[ast.stmt]:
        for child in ast.iter_child_nodes(node):
            if is_type_checking(child):
                continue
            if isinstance(child, (ast.Import, ast.ImportFrom)):
                if inside_function == deferred:
                    yield child
            else:
                nested = inside_function or isinstance(
                    child, (ast.FunctionDef, ast.AsyncFunctionDef)
                )
                yield from walk(child, nested)

    return walk(tree, False)


def targets(node: ast.stmt, modules: dict[str, Path]) -> set[str]:
    """Modules de ``features/`` (hors paquet racine) importés par ``node``."""
    names: set[str] = set()
    if isinstance(node, ast.Import):
        names.update(alias.name for alias in node.names)
    elif isinstance(node, ast.ImportFrom) and node.module:
        names.add(node.module)
        names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return {name for name in names if name in modules and name != PACKAGE}


def graph(*, deferred: bool) -> dict[str, set[tuple[str, int]]]:
    modules = all_modules()
    edges: dict[str, set[tuple[str, int]]] = {}
    for name, path in modules.items():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in import_nodes(tree, deferred=deferred):
            for target in targets(node, modules):
                edges.setdefault(name, set()).add((target, node.lineno))
    return edges


def find_cycle(edges: dict[str, set[tuple[str, int]]]) -> list[str] | None:
    done: set[str] = set()

    def visit(node: str, stack: list[str]) -> list[str] | None:
        if node in stack:
            return [*stack[stack.index(node) :], node]
        if node in done:
            return None
        for target in sorted(t for t, _ in edges.get(node, ())):
            if (cycle := visit(target, [*stack, node])) is not None:
                return cycle
        done.add(node)
        return None

    for start in sorted(edges):
        if (cycle := visit(start, [])) is not None:
            return cycle
    return None


def test_graphe_d_import_de_features_acyclique() -> None:
    cycle = find_cycle(graph(deferred=False))
    assert cycle is None, "cycle d'import : " + " -> ".join(cycle or [])


def test_aucun_import_interne_differe_hors_liste_blanche() -> None:
    found = {
        (source, target)
        for source, edges in graph(deferred=True).items()
        for target, _line in edges
    }
    assert found - set(DEFERRED_ALLOWED) == set()


def test_liste_blanche_sans_entree_inutile() -> None:
    found = {
        (source, target)
        for source, edges in graph(deferred=True).items()
        for target, _line in edges
    }
    assert set(DEFERRED_ALLOWED) <= found


def test_seul_le_paquet_importe_les_modules_de_crochets() -> None:
    """Racine de composition unique : ``features/__init__.py`` seul importe ``*_hooks``."""
    registrars = {name for name in all_modules() if name.endswith("_hooks") and name != HOOKS}
    importers = {
        source
        for source, edges in {**graph(deferred=False), **graph(deferred=True)}.items()
        for target, _line in edges
        if target in registrars and source != PACKAGE
    }
    assert importers == set()
