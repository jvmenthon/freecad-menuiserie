# SPDX-License-Identifier: LGPL-2.1-or-later
"""Traduction, côté ``features/``, des gabarits français de l'atelier.

Les gabarits (marqués par ``QT_TRANSLATE_NOOP`` dans ``core/`` ou ``features/``) sont traduits
par ``App.Qt.translate``, disponible sans interface : aucun import de Qt ici. Les messages de
la vue rapport portent le préfixe « Menuiserie : » (:func:`console_text`).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager

import FreeCAD as App

from freecad.menuiserie.core.edges import FACE_NAMES
from freecad.menuiserie.core.i18n import CONTEXT, TemplatedError

__all__ = [
    "console_text",
    "edge_text",
    "explain",
    "face_text",
    "format_text",
    "report_error",
    "report_warning",
    "templated_message",
    "translate_text",
    "translated",
    "translated_errors",
]


def translated(template: str, params: Mapping[str, str] | None = None) -> str:
    """Gabarit français traduit (contexte « Menuiserie »), puis rempli avec ``params``. Une
    traduction fautive (accolade seule, champ inconnu) retombe sur le gabarit français."""
    text: str = App.Qt.translate(CONTEXT, template)
    try:
        return text.format_map(params or {})
    except (KeyError, IndexError, ValueError):
        return template.format_map(params or {})


def format_text(text: str, **values: object) -> str:
    """``text`` dont chaque ``{nom}`` est remplacé par ``values["nom"]`` (sans ``str.format`` :
    un texte traduit ne doit pas pouvoir lever d'erreur de format)."""
    for name, value in values.items():
        text = text.replace("{" + name + "}", str(value))
    return text


def translate_text(text: str) -> str:
    """Gabarit français traduit (contexte « Menuiserie »), sans le remplir : pour les gabarits
    de ``core`` que l'appelant remplit lui-même (``to_csv``, ``additions_remark``)."""
    translated_text: str = App.Qt.translate(CONTEXT, text)
    return translated_text


def face_text(name: str) -> str:
    """Nom de face (``FACE_NAMES`` : « dessus », « avant »…) traduit."""
    return translated(name)


def edge_text(name: str) -> str:
    """Nom d'arête de boîte (« dessus-avant ») dont chaque face est traduite ; tout autre nom
    (rang d'une arête native : « n° 7 », déjà traduit) est rendu tel quel."""
    parts = name.split("-")
    if len(parts) == 2 and all(part in FACE_NAMES.values() for part in parts):
        return "-".join(face_text(part) for part in parts)
    return name


def explain(error: Exception) -> str:
    """Texte (traduit) d'un refus : erreur de calcul de ``core`` ou ``ValueError`` du document."""
    return templated_message(error) if isinstance(error, TemplatedError) else str(error)


def templated_message(error: TemplatedError) -> str:
    """Message traduit d'une erreur de ``core`` ; le champ cité (``{field}``), lui-même un
    gabarit traduisible ou un nom de propriété, est traduit aussi, ainsi que le motif
    (``{reason}``, gabarit ``reason_template`` rempli par les autres paramètres)."""
    params = dict(error.params)
    if "field" in params:
        params["field"] = translated(params["field"])
    if "edge" in params:  # nom d'arête (« dessus-avant ») et faces citées : traduits aussi
        params["edge"] = edge_text(params["edge"])
    for key in ("first_face", "second_face"):
        if key in params:
            params[key] = face_text(params[key])
    if "reason_template" in params:  # motif de refus : gabarit traduit, rempli par les paramètres
        params["reason"] = translated(params["reason_template"], params)
    return translated(error.template, params)


@contextmanager
def translated_errors() -> Iterator[None]:
    """Les erreurs de ``core`` (gabarits ``TemplatedError``) deviennent des ``ValueError`` au
    message traduit. L'erreur d'origine n'est pas chaînée (``from None``) : FreeCAD imprime la
    trace d'une exception levée par ``execute()`` avec ses causes, et le même message (gabarit
    puis texte traduit) y paraîtrait deux fois."""
    try:
        yield
    except TemplatedError as error:
        raise ValueError(templated_message(error)) from None


def console_text(message: str) -> str:
    """Ligne de la vue rapport : ``message`` précédé de « Menuiserie : »."""
    return f"Menuiserie : {message}\n"


def report_error(message: str) -> None:
    """Erreur dans la vue rapport (``App.Console`` lu à l'appel : remplaçable)."""
    App.Console.PrintError(console_text(message))


def report_warning(message: str) -> None:
    """Avertissement dans la vue rapport (``App.Console`` lu à l'appel : remplaçable)."""
    App.Console.PrintWarning(console_text(message))
