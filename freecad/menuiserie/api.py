# SPDX-License-Identifier: LGPL-2.1-or-later
"""Façade publique de l'atelier pour les scripts et la console Python de FreeCAD.

Exemple (console) ::

    from freecad.menuiserie.api import make_wood_part

    planche = make_wood_part(800, 200, 22, "chene")
    planche.Length = 1000

Pièce en bois, forme dessinée avec Sketcher / PartDesign (PD-b) ::

    from freecad.menuiserie.api import make_shaped_part, reset_shaped_axes

    pied = make_shaped_part(corps, "chene", mark="P1")  # corps : PartDesign::Body
    pied.Length  # cotes d'encombrement, en lecture seule, qui suivent le dessin

Assemblage (J3) ::

    from freecad.menuiserie.api import make_mortise_tenon

    assemblage = make_mortise_tenon(montant, traverse, tenon_thickness=8)

Ensemble (J4) ::

    from freecad.menuiserie.api import make_furniture, resize_furniture

    bureau, avertissements = make_furniture([plateau, joue_g, joue_d, voile], label="Bureau")
    avertissements = resize_furniture(bureau, depth=800)

Fermer le caisson autour d'une pièce existante, le dessous ou le dessus (ADR 0064) ::

    from freecad.menuiserie.api import ClosingJoinery, make_closed_carcass

    caisson, avertissements = make_closed_carcass(dessous, height=720, joinery=ClosingJoinery.MITER)

Répétition (R-b1) ::

    from freecad.menuiserie.api import RepeatParams, dissociate, edit_repeat, make_repeat

    lames = make_repeat([lame], RepeatParams(count=9, step=120, axis="Y"))
    edit_repeat(lames, RepeatParams(count=12, step=100, axis="Y"))
    dissociate(copie)  # la copie devient une pièce libre

Répétition en grille X x Y x Z (ADR 0045) : un seul mode de saisie, une ligne par axe ; le nombre
d'un axe est celui de ses éléments, original compris (1 : axe inactif) ::

    from freecad.menuiserie.api import AxisRepeat, RepeatAxis, RepeatParams, make_repeat

    grille = RepeatParams(
        grid=(AxisRepeat(RepeatAxis.X, 4, 100.0), AxisRepeat(RepeatAxis.Y, 3, 150.0))
    )
    make_repeat([barreau], grille)  # 4 x 3 = 11 copies en plus de l'original

Répétition jusqu'à une butée (ADR 0047) : en « nombre sur une longueur » ou « pas sur une
longueur », la longueur de l'axe est la distance à une face (``Stop(piece, "Face3")``), un sommet
(``"Vertex2"``) ou une pièce entière (``Stop(piece)``) ; elle suit la butée. ``deduct_thickness``
faux : la dernière copie commence à la butée au lieu de s'y arrêter ::

    from freecad.menuiserie.api import SpacingMode, Stop

    params = RepeatParams(
        spacing=SpacingMode.COUNT_ON_SPAN, grid=(AxisRepeat(RepeatAxis.X, 5, span=1.0),)
    )
    make_repeat([barreau], params, stops={RepeatAxis.X: Stop(montant, "Face3")})

Réparer les assemblages après la modification d'une pièce en bois (ADR 0074) ::

    from freecad.menuiserie.api import LoopPolicy, action_key, repair_joints

    bilan = repair_joints()  # propose : actions et conflits, rien n'est écrit
    bilan = repair_joints(policy=LoopPolicy.KEEP_OUTSIDE, apply=True)  # une seule transaction
    laissees = {action_key(bilan.actions[0])}  # actions à ne pas écrire
    repair_joints(apply=True, skipped=laissees)

Perçages et découpes d'une pièce (ADR 0083) : un objet « Usinage » par perçage ou découpe, série
comprise, rangé sous la pièce usinée ; les cotes sont ancrées au début, au centre ou à la fin de la
face (codes du repère local de la pièce : ``Face.Z_POS`` est le parement) ::

    from freecad.menuiserie.api import (
        Anchor, Anchored, Cutout, Drilling, Face, HoleParams, Series, SeriesKind, Spacing,
        make_cutout, make_drilling, system32,
    )

    percage = make_drilling(
        planche,
        Drilling(
            face=Face.Z_POS,
            u=Anchored(Anchor.START, 50.0),
            params=HoleParams(diameter=8.0, depth=12.0),
            series=Series(SeriesKind.LINE, u=Spacing(count=4, step=64.0)),
        ),
    )
    make_drilling(planche, system32(Face.Y_POS, count=8))  # ligne système 32
    lumiere = make_cutout(planche, Cutout())  # lumière 100 x 50 débouchante, centrée

Empreinte d'une ou de plusieurs pièces traversantes (jeu 0,5 mm tout autour par défaut, profondeur
0 : débouchant) ; elle suit les pièces traversantes, qui ne sont pas touchées ::

    from freecad.menuiserie.api import make_footprint, set_footprint

    empreinte = make_footprint(etagere, [montant_gauche], gap=0.5)
    set_footprint(empreinte, through_parts=[montant_gauche, montant_droit], gap=1.0)

Liste de débit (J2) ::

    from freecad.menuiserie.api import export_cut_list_csv, make_cut_list

    feuille = make_cut_list(doc)  # feuille « Liste de débit », réécrite à chaque recalcul
    export_cut_list_csv(doc, "/chemin/debit.csv", objects=[caisson])

Plan de l'ouvrage (issue #153, ADR 0053) : page TechDraw standard, quatre vues et cotes hors tout ::

    from freecad.menuiserie.api import DrawingOptions, make_overall_drawing

    page = make_overall_drawing(doc, [bureau])  # format de la configuration (A3 paysage)
    make_overall_drawing(doc, [bureau], DrawingOptions(page_format="A4", client="Dupont"))

Façade seule : le code est dans le paquet privé ``_api/`` (``wood``, ``joints``, ``furniture``,
``cutlist``, ``drawing``, ``repair``), les seuls modules hors de ``gui/`` autorisés à importer
``gui/``, et seulement quand l'interface est chargée (``App.GuiUp``) : ils fonctionnent aussi
dans ``freecadcmd``.
"""

from __future__ import annotations

from freecad.menuiserie._api.cutlist import (
    count_unmarked_parts,
    cut_list_html,
    cut_list_of,
    export_cut_list_csv,
    export_cut_list_pdf,
    make_cut_list,
    number_marks,
)
from freecad.menuiserie._api.drawing import (
    DrawingOptions,
    make_exploded_drawing,
    make_overall_drawing,
    make_part_drawings,
)
from freecad.menuiserie._api.edges import (
    add_edge_profile,
    edge_profiles_of,
    remove_edge_profile,
    set_edge_profile,
)
from freecad.menuiserie._api.furniture import (
    add_to_furniture,
    align_faces,
    delete_furniture,
    furniture_of,
    make_carcass,
    make_closed_carcass,
    make_furniture,
    move_furniture,
    rebind_furniture,
    remove_from_furniture,
    rename,
    resize_furniture,
    rotate_furniture,
    set_distance,
    set_edge_distance,
    set_furniture_material,
    set_member_options,
    unlock_and_resize,
    unlock_and_set_thickness,
)
from freecad.menuiserie._api.joints import (
    close_gap,
    closing_options,
    make_biscuits,
    make_dovetail,
    make_dowels,
    make_drawer_slide,
    make_foot,
    make_half_lap,
    make_loose_tenons,
    make_miter,
    make_mortise_tenon,
    make_rabbet,
    make_room_for_slide,
    make_shelf_pins,
    make_tongue_groove,
    slide_shortfall,
)
from freecad.menuiserie._api.machining import (
    MachiningReference,
    clear_machining_reference,
    machining_reference,
    machinings_of,
    make_cutout,
    make_drilling,
    make_footprint,
    remove_machining,
    set_footprint,
    set_machining,
    set_machining_reference,
    through_parts,
)
from freecad.menuiserie._api.machining_contour import (
    contour_machining,
    machining_contour,
    make_contour,
    set_contour,
)
from freecad.menuiserie._api.machining_sketch import (
    clear_machining_sketch,
    machining_sketch,
    make_sketch_cut,
    new_sketch_on_face,
    set_sketch_cut,
    set_sketch_datum,
    sketch_datums,
    sketch_face,
)
from freecad.menuiserie._api.repair import repair_joints
from freecad.menuiserie._api.repeat import dissociate, edit_repeat, make_repeat, repeat_of
from freecad.menuiserie._api.wood import (
    make_shaped_part,
    make_shaped_parts,
    make_wood_part,
    reset_shaped_axes,
)
from freecad.menuiserie.core.cutlist import FRENCH_CSV, INTERNATIONAL_CSV
from freecad.menuiserie.core.drawing import Orientation
from freecad.menuiserie.core.machining import (
    Anchor,
    Anchored,
    ArcMode,
    ContourCut,
    ContourPoint,
    Corner,
    CornerKind,
    CornerParams,
    Cutout,
    CutoutFamily,
    Drilling,
    Face,
    Footprint,
    GrooveParams,
    HoleFamily,
    HoleParams,
    NotchParams,
    NotchSide,
    Series,
    SeriesDirection,
    SeriesKind,
    ShapeAnchor,
    ShapeKind,
    ShapeParams,
    SketchCut,
    SketchDatum,
    Slot,
    Spacing,
    Vertex,
    system32,
)
from freecad.menuiserie.core.repeat import (
    AxisRepeat,
    RepeatAxis,
    RepeatMode,
    RepeatParams,
    SpacingMode,
)
from freecad.menuiserie.core.templates.carcass import CarcassJoinery, CarcassParams
from freecad.menuiserie.core.templates.closing_params import (
    BackJoinery,
    ClosingJoinery,
    ClosingParams,
    ClosingRole,
)
from freecad.menuiserie.core.templates.closing_params import Element as ClosingElement
from freecad.menuiserie.features.closing import closing_params
from freecad.menuiserie.features.furniture_bindings import LockedPiecesError
from freecad.menuiserie.features.joint_repair_model import RepairOutcome, SolutionKind
from freecad.menuiserie.features.joint_repair_skip import action_key
from freecad.menuiserie.features.joints.feasible import joint_problem
from freecad.menuiserie.features.machined_part import (
    blank_of,
    is_machined_part,
    machined_part_of,
    remove_machined_part,
)
from freecad.menuiserie.features.picked import PickedElement
from freecad.menuiserie.features.repeat_stop import Stop
from freecad.menuiserie.features.shaped_part import is_shaped_part, is_timber
from freecad.menuiserie.kit.resolve import LoopPolicy

__all__ = [
    "FRENCH_CSV",
    "INTERNATIONAL_CSV",
    "Anchor",
    "Anchored",
    "ArcMode",
    "AxisRepeat",
    "BackJoinery",
    "CarcassJoinery",
    "CarcassParams",
    "ClosingElement",
    "ClosingJoinery",
    "ClosingParams",
    "ClosingRole",
    "ContourCut",
    "ContourPoint",
    "Corner",
    "CornerKind",
    "CornerParams",
    "Cutout",
    "CutoutFamily",
    "DrawingOptions",
    "Drilling",
    "Face",
    "Footprint",
    "GrooveParams",
    "HoleFamily",
    "HoleParams",
    "LockedPiecesError",
    "LoopPolicy",
    "MachiningReference",
    "NotchParams",
    "NotchSide",
    "Orientation",
    "PickedElement",
    "RepairOutcome",
    "RepeatAxis",
    "RepeatMode",
    "RepeatParams",
    "Series",
    "SeriesDirection",
    "SeriesKind",
    "ShapeAnchor",
    "ShapeKind",
    "ShapeParams",
    "SketchCut",
    "SketchDatum",
    "Slot",
    "SolutionKind",
    "Spacing",
    "SpacingMode",
    "Stop",
    "Vertex",
    "action_key",
    "add_edge_profile",
    "add_to_furniture",
    "align_faces",
    "blank_of",
    "clear_machining_reference",
    "clear_machining_sketch",
    "close_gap",
    "closing_options",
    "closing_params",
    "contour_machining",
    "count_unmarked_parts",
    "cut_list_html",
    "cut_list_of",
    "delete_furniture",
    "dissociate",
    "edge_profiles_of",
    "edit_repeat",
    "export_cut_list_csv",
    "export_cut_list_pdf",
    "furniture_of",
    "is_machined_part",
    "is_shaped_part",
    "is_timber",
    "joint_problem",
    "machined_part_of",
    "machining_contour",
    "machining_reference",
    "machining_sketch",
    "machinings_of",
    "make_biscuits",
    "make_carcass",
    "make_closed_carcass",
    "make_contour",
    "make_cut_list",
    "make_cutout",
    "make_dovetail",
    "make_dowels",
    "make_drawer_slide",
    "make_drilling",
    "make_exploded_drawing",
    "make_foot",
    "make_footprint",
    "make_furniture",
    "make_half_lap",
    "make_loose_tenons",
    "make_miter",
    "make_mortise_tenon",
    "make_overall_drawing",
    "make_part_drawings",
    "make_rabbet",
    "make_repeat",
    "make_room_for_slide",
    "make_shaped_part",
    "make_shaped_parts",
    "make_shelf_pins",
    "make_sketch_cut",
    "make_tongue_groove",
    "make_wood_part",
    "move_furniture",
    "new_sketch_on_face",
    "number_marks",
    "rebind_furniture",
    "remove_edge_profile",
    "remove_from_furniture",
    "remove_machined_part",
    "remove_machining",
    "rename",
    "repair_joints",
    "repeat_of",
    "reset_shaped_axes",
    "resize_furniture",
    "rotate_furniture",
    "set_contour",
    "set_distance",
    "set_edge_distance",
    "set_edge_profile",
    "set_footprint",
    "set_furniture_material",
    "set_machining",
    "set_machining_reference",
    "set_member_options",
    "set_sketch_cut",
    "set_sketch_datum",
    "sketch_datums",
    "sketch_face",
    "slide_shortfall",
    "system32",
    "through_parts",
    "unlock_and_resize",
    "unlock_and_set_thickness",
]
