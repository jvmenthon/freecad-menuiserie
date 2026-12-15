# SPDX-License-Identifier: LGPL-2.1-or-later
"""Base des assemblages du document (Template Method) et lecture de leurs pièces brutes.

:class:`JointFeature` fixe le squelette commun : propriétés ``HostPart``, ``GuestPart`` et
``Version``, ``execute`` (plan d'usinage de la stratégie de ``core``), réouverture et
sérialisation. Chaque type fournit ``KIND``, ``TYPE``, ``PROPERTIES`` et ``PARAMS`` (type des
paramètres de ``core``, lus par :meth:`JointFeature.params`).
Les paramètres de ``core`` (``tenon_thickness``) s'écrivent dans des propriétés aux noms en
CamelCase (``TenonThickness``) : :func:`property_name`. Contrat de persistance (ADR 0003) :
chemins des modules, noms des classes et des propriétés figés.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import fields
from typing import Any, ClassVar, Final, TypeVar

from freecad.menuiserie.core.geometry import PlacedBlock
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.joints import JointError, JointKind, JointPlan, strategy_for
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features import schema
from freecad.menuiserie.features.assigned_shape import AssignedShape
from freecad.menuiserie.features.freecad_types import (
    READ_ONLY,
    DocumentObject,
    StatelessProxy,
    proxy_is,
)
from freecad.menuiserie.features.hooks import JOINTS
from freecad.menuiserie.features.i18n import report_warning, translated, translated_errors
from freecad.menuiserie.features.joint_material import check_joint_material
from freecad.menuiserie.features.joints import hardware_reference as refs
from freecad.menuiserie.features.joints.footprint import footprint_of
from freecad.menuiserie.features.joints.frames import placement_in_frame_of
from freecad.menuiserie.features.joints.link_migration import migrate_links
from freecad.menuiserie.features.joints.plan_cache import cached_plan
from freecad.menuiserie.features.joints.undone import prepare_undone, record_undone
from freecad.menuiserie.features.schema import PropertySpec, version_spec
from freecad.menuiserie.features.shaped_part import is_timber
from freecad.menuiserie.features.solids import inserts_shape, rigid_transform
from freecad.menuiserie.features.wood_part_record import dimensions_of

__all__ = [
    "COMMON_PROPERTIES",
    "GRAIN_WARNING_DEG",
    "OBLIQUE_REFERENCE_SPEC",
    "OBLIQUE_SUMMARY",
    "OBLIQUE_SUMMARY_IF",
    "JointFeature",
    "inverted_error",
    "is_joint",
    "params_from",
    "parts_mismatch",
    "placed_blank",
    "plan_for",
    "property_name",
    "resolved_for",
    "write_params",
]

MODEL_VERSION: Final = 1
SPACING_MODEL_VERSION: Final = 2  # MaxSpacing remplace Count (ADR 0070)
NOUN: Final = QT_TRANSLATE_NOOP("Menuiserie", "Assemblage")
P = TypeVar("P")

_MISSING_PART: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Assemblage incomplet : une des deux pièces a été supprimée."
)
_NOT_A_WOOD_PART: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "« {label} » n'est pas une pièce de bois ni une pièce en bois."
)
_PARTS_MISMATCH: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Les pièces de l'assemblage « {label} » ne correspondent plus à ses pièces usinées : "
    "supprimez l'assemblage puis recréez-le.",
)

# Ligne du panneau des assemblages qui savent le biais (ADR 0024) : valeurs de ``resolve``.
OBLIQUE_SUMMARY: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Biais de {oblique}° entre les pièces. Coupe du bout de l'invitée : {cut_angle}° "
    "d'angle de coupe, {blade_tilt}° d'inclinaison de lame.",
)
OBLIQUE_SUMMARY_IF: Final = ("oblique",)

OBLIQUE_REFERENCE_SPEC: Final = PropertySpec(
    "ObliqueReference",
    "App::PropertyEnumeration",
    "Biais",
    QT_TRANSLATE_NOOP(
        "App::Property",
        "Entre pièces en biais : pièce de référence du tenon. Pièce à tenon (défaut) : le tenon "
        "suit le fil de l'invitée, la mortaise est inclinée. Pièce mortaisée : mortaise d'équerre "
        "à la face de l'hôte, tenon incliné. Mi-angle : chacune reçoit la moitié du biais.",
    ),
    default="TenonPiece",
    label=QT_TRANSLATE_NOOP("Menuiserie", "Référence du tenon"),
    choices=(
        ("TenonPiece", QT_TRANSLATE_NOOP("Menuiserie", "Pièce à tenon")),
        ("MortisedPiece", QT_TRANSLATE_NOOP("Menuiserie", "Pièce mortaisée")),
        ("HalfAngle", QT_TRANSLATE_NOOP("Menuiserie", "Mi-angle")),
    ),
    visible_if="oblique",
)
GRAIN_WARNING_DEG: Final = 20.0  # tenon qui s'écarte du fil au-delà : avertissement (E4)
_CROSS_GRAIN: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Assemblage « {joint} » : le tenon s'écarte de {angle}° du fil de la pièce, il sera fragile "
    "(fil tranché). Choisissez la pièce à tenon comme référence.",
)

COMMON_PROPERTIES: Final = (
    PropertySpec(
        "HostPart",
        "App::PropertyLinkGlobal",
        "Assemblage",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Pièce qui reçoit l'assemblage : mortaise, rainure, feuillure, ou premier côté percé.",
        ),
        mode=READ_ONLY,
    ),
    PropertySpec(
        "GuestPart",
        "App::PropertyLinkGlobal",
        "Assemblage",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Pièce qui porte le tenon ou la languette, se loge dans la feuillure, ou second "
            "côté percé.",
        ),
        mode=READ_ONLY,
    ),
    version_spec(
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Version du modèle de données de l'assemblage, utilisée pour migrer les anciens "
            "fichiers.",
        ),
        MODEL_VERSION,
    ),
)


class JointFeature(StatelessProxy):
    """Proxy commun des assemblages (Template Method). Sans état : tout est dans les
    propriétés de l'objet."""

    KIND: ClassVar[JointKind]
    TYPE: ClassVar[str]
    OBJECT_NAME: ClassVar[str]  # nom interne des objets créés (ADR 0007 : ni « Joint » nu)
    LABEL: ClassVar[str]  # libellé par défaut, gabarit traduisible
    VERSION: ClassVar[int] = MODEL_VERSION
    # Propriétés d'anciens fichiers que le type n'a plus : supprimées à la réouverture.
    OBSOLETE_PROPERTIES: ClassVar[tuple[str, ...]] = ()
    PROPERTIES: ClassVar[tuple[PropertySpec, ...]] = ()
    PARAMS: ClassVar[type]  # objet valeur des paramètres de ``core`` (``MortiseTenonParams``…)
    # Valeurs effectives affichées par le panneau (J3e) hors des champs : gabarit traduisible
    # rempli avec les champs numériques de ``resolve`` (« {host_angle} »), vide : rien.
    SUMMARY: ClassVar[str] = ""
    # Champs de ``resolve`` dont l'un au moins doit être non nul pour afficher ``SUMMARY``
    # (vide : toujours affiché) : le biais n'apparaît pas entre pièces d'équerre.
    SUMMARY_IF: ClassVar[tuple[str, ...]] = ()
    # Faux quand l'inversion n'a pas de sens (rôles symétriques) : bouton « Inverser » grisé
    # avec une infobulle qui explique pourquoi (demande de jv).
    INVERTIBLE: ClassVar[bool] = True
    # Explication affichée en infobulle du bouton « Inverser » grisé quand ``INVERTIBLE`` est faux
    # (vide : pas de bouton, ex. une seule pièce).
    INVERT_DISABLED_TIP: ClassVar[str] = ""
    INVERT_TIP: ClassVar[str] = ""  # infobulle du bouton « Inverser » (vide : échange des rôles)

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """Refuse dès l'import un type d'assemblage sans ``PARAMS`` (sinon : erreur au recalcul)."""
        super().__init_subclass__(**kwargs)
        if not isinstance(getattr(cls, "PARAMS", None), type):
            raise TypeError(f"{cls.__name__}.PARAMS doit être le type de ses paramètres")

    def __init__(self, obj: DocumentObject) -> None:
        """Ajoute les propriétés communes puis celles du type, à leurs valeurs par défaut."""
        obj.Proxy = self
        schema.add_missing_properties(obj, self.specs(), choices=self.choices())
        obj.Version = self.VERSION
        schema.apply_editor_modes(obj, self.specs())
        prepare_undone(obj)

    @classmethod
    def specs(cls) -> tuple[PropertySpec, ...]:
        """Propriétés communes puis propres au type."""
        return COMMON_PROPERTIES + cls.PROPERTIES + refs.hardware_reference_specs(cls.KIND)

    @classmethod
    def choices(cls) -> dict[str, list[str]]:
        """Listes des propriétés énumérées du type (identifiants stables, ADR 0003)."""
        return {
            spec.name: [identifier for identifier, _ in spec.choices]
            for spec in cls.specs()
            if spec.choices
        }

    def invert(self, obj: DocumentObject) -> None:
        """« Inverser » du panneau : la pièce hôte devient l'invitée et inversement."""
        obj.HostPart, obj.GuestPart = obj.GuestPart, obj.HostPart

    def invert_error(self, obj: DocumentObject) -> str | None:
        """Message traduit si les rôles échangés rendraient l'assemblage impossible, ``None``
        sinon ; ne modifie rien (panneau : « Inverser » grisé avec cette explication)."""
        return inverted_error(obj)

    def part_joints_changed(self, obj: DocumentObject) -> None:
        """Un assemblage a été ajouté à une de ses pièces ou retiré ; rien par défaut (le
        perçage LR32, qui dépend des assemblages voisins, se fait recalculer)."""

    def params(self, obj: DocumentObject) -> Any:
        """Paramètres de ``core`` (objet valeur ``PARAMS`` du type) lus dans les propriétés."""
        return params_from(obj, self.PARAMS)

    def execute(self, obj: DocumentObject) -> None:
        """Forme = pièces rapportées du plan, au ``Placement`` de l'hôte ; avertit si une pièce
        en bois n'a pas la matière à usiner (E3). Assemblage impossible : défait, sans erreur
        FreeCAD (ADR 0077) ; sa raison traduite va dans ``Undone``. ``ValueError`` traduite si
        ses pièces ne sont plus celles de ses pièces usinées (``HostPart`` ou ``GuestPart``
        modifiée par un script). Défait ou en erreur, ses pièces rapportées sont retirées (un
        tourillon ne reste pas affiché à son ancienne place)."""
        try:
            plan = plan_for(obj)
        except ValueError as error:
            self._drop_inserts(obj)
            record_undone(obj, str(error))
            return
        except TypeError:
            self._drop_inserts(obj)
            raise
        record_undone(obj, "")
        try:
            _check_machined_parts(obj)
        except ValueError:
            self._drop_inserts(obj)
            raise
        check_joint_material(obj, plan)
        _warn_cross_grain(obj)
        assigned: AssignedShape = self.__dict__.setdefault("_assigned", AssignedShape())
        if not assigned.is_current(obj, plan.inserts):  # sinon l'assemblage a seulement bougé
            obj.Shape = inserts_shape(plan.inserts)
            assigned.remember(plan.inserts, obj.Shape)
        obj.Placement = obj.HostPart.Placement

    def onChanged(self, obj: DocumentObject, prop: str) -> None:
        """Cote de la référence de quincaillerie changée à la main : la référence est effacée."""
        refs.drop_outdated_reference(obj, prop, self.KIND, property_name)

    def _drop_inserts(self, obj: DocumentObject) -> None:
        """Pièces rapportées retirées (forme vide) ; la forme suivante sera réécrite."""
        self.__dict__.pop("_assigned", None)
        if not obj.Shape.isNull():
            obj.Shape = inserts_shape(())

    def _remove_obsolete(self, obj: DocumentObject) -> None:
        """Propriétés retirées du modèle (ex. ``Count``, ADR 0070) : effacées seulement d'un objet
        d'une version antérieure et si leur type est un entier, jamais celles d'un autre addon."""
        props = obj.PropertiesList
        for name in self.OBSOLETE_PROPERTIES if schema.is_older(obj, self.VERSION) else ():
            if name in props and obj.getTypeIdOfProperty(name).startswith("App::PropertyInteger"):
                obj.removeProperty(name)

    def onDocumentRestored(self, obj: DocumentObject) -> None:
        """Version et types des propriétés contrôlés, migration, modes d'édition (ADR 0003)."""
        migrate_links(obj, COMMON_PROPERTIES[:2])  # ADR 0054
        self._remove_obsolete(obj)
        schema.restore_schema(obj, self.specs(), self.VERSION, NOUN, self.choices())
        prepare_undone(obj)  # ADR 0077 : ajoutée aux anciens assemblages
        for name, choices in self.choices().items():
            if name in obj.PropertiesList and obj.getEnumerationsOfProperty(name) != choices:
                current = getattr(obj, name)
                setattr(obj, name, choices)
                setattr(obj, name, current if current in choices else choices[0])
        JOINTS.restored.run(obj)  # enfant d'une répétition : paramètres en lecture seule (R-b2)

    def unsetupObject(self, obj: DocumentObject) -> None:
        """Assemblage supprimé (même transaction) : ses enfants de répétition sont dissociés."""
        JOINTS.removed.run(obj)


def _warn_cross_grain(joint: DocumentObject) -> None:
    """Avertit si le tenon s'écarte du fil de l'invitée de plus de ``GRAIN_WARNING_DEG`` (E4)."""
    if OBLIQUE_REFERENCE_SPEC.name not in joint.PropertiesList:
        return
    angle = getattr(resolved_for(joint), "grain_angle", 0.0)
    if angle > GRAIN_WARNING_DEG:
        params = {"joint": quoted_value(joint.Label), "angle": str(round(angle))}
        report_warning(translated(_CROSS_GRAIN, params))


def is_joint(obj: object) -> bool:
    """Vrai si ``obj`` est un assemblage de l'atelier (faux pour un objet supprimé)."""
    return proxy_is(obj, JointFeature)


def parts_mismatch(joint: DocumentObject) -> ValueError:
    """Erreur traduite : les pièces de ``joint`` ne correspondent plus à ses pièces usinées."""
    return ValueError(translated(_PARTS_MISMATCH, {"label": quoted_value(joint.Label)}))


def _check_machined_parts(joint: DocumentObject) -> None:
    """``ValueError`` traduite si les brutes des pièces usinées qui listent ``joint`` dans leurs
    ``Joints`` ne sont pas exactement ``HostPart`` et ``GuestPart``."""
    parts = (joint.HostPart, joint.GuestPart)
    bases = [
        parent.Base
        for parent in joint.InList
        if hasattr(parent, "Base") and joint in getattr(parent, "Joints", ())
    ]
    if any(base not in parts for base in bases) or any(part not in bases for part in parts):
        raise parts_mismatch(joint)


def property_name(field_name: str) -> str:
    """Nom de la propriété d'un paramètre de ``core`` : ``tenon_thickness`` → ``TenonThickness``."""
    return "".join(word.capitalize() for word in field_name.split("_"))


def write_params(obj: DocumentObject, params: object) -> None:
    """Écrit chaque paramètre de ``params`` (objet valeur de ``core``) dans sa propriété."""
    for item in fields(params):  # type: ignore[arg-type]
        if not item.metadata.get("joint_derived"):  # champ dérivé : pas de propriété
            setattr(obj, property_name(item.name), getattr(params, item.name))


def params_from(obj: DocumentObject, params_type: Callable[..., P]) -> P:
    """Objet valeur ``params_type`` lu dans les propriétés de ``obj`` (``Quantity`` en mm) ;
    une valeur refusée lève ``JointError`` qui cite le nom de la propriété."""
    values = {}
    for item in fields(params_type):  # type: ignore[arg-type]
        if item.metadata.get("joint_derived"):  # fourni par l'assemblage (voisines du document)
            continue
        value = getattr(obj, property_name(item.name))
        values[item.name] = getattr(value, "Value", value)
    try:
        return params_type(**values)
    except JointError as error:
        renamed = dict(error.params)
        renamed["field"] = property_name(renamed.get("field", ""))
        raise JointError(error.template, renamed) from error


def placed_blank(
    obj: DocumentObject | None,
    with_footprint: bool = False,
    *,
    frame_of: DocumentObject | None = None,
) -> PlacedBlock:
    """Pièce brute vue par ``core`` (cotes et placement, et contour réel si ``with_footprint``) ;
    placement dans le repère du conteneur de ``frame_of`` si elle est donnée (ADR 0054) ;
    ``ValueError`` traduite si elle manque ou n'est pas une pièce de bois,
    ``InvalidDimensionsError`` si une cote est invalide."""
    if obj is None:
        raise ValueError(translated(_MISSING_PART))
    if not is_timber(obj):
        raise ValueError(translated(_NOT_A_WOOD_PART, {"label": quoted_value(obj.Label)}))
    footprint = footprint_of(obj) if with_footprint else None
    placement = obj.Placement if frame_of is None else placement_in_frame_of(obj, frame_of)
    return PlacedBlock(dimensions_of(obj), rigid_transform(placement), footprint)


def _inputs(joint: DocumentObject) -> tuple[Any, PlacedBlock, PlacedBlock, Any]:
    """Stratégie, brutes (hôte, invitée) et paramètres de l'assemblage ``joint``."""
    proxy: JointFeature = joint.Proxy
    host = placed_blank(joint.HostPart, proxy.KIND is JointKind.FOOT)
    guest = placed_blank(joint.GuestPart, frame_of=joint.HostPart)
    return strategy_for(proxy.KIND), host, guest, proxy.params(joint)


def plan_for(joint: DocumentObject) -> JointPlan:
    """Plan d'usinage de l'assemblage ``joint`` (``ValueError`` traduite s'il est impossible)."""
    with translated_errors():
        strategy, host, guest, params = _inputs(joint)
        plan = cached_plan(strategy, host, guest, params)
    return plan


def inverted_error(joint: DocumentObject) -> str | None:
    """Message traduit si ``joint`` serait impossible rôles échangés, ``None`` sinon."""
    try:
        with translated_errors():
            strategy, host, guest, params = _inputs(joint)
            strategy.plan(guest, host, params)
    except ValueError as error:
        return str(error)
    return None


def resolved_for(joint: DocumentObject) -> object:
    """Valeurs effectives (automatiques résolues) de l'assemblage, pour le panneau (J3e)."""
    with translated_errors():
        strategy, host, guest, params = _inputs(joint)
        values: object = strategy.resolve(host, guest, params)
    return values
