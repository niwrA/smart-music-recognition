"""Versioned notation vocabulary and qualitative geometry expectations.

Definitions are original recognition knowledge, not glyph artwork, font
templates, musical passages or a claim that every type has a detector.
"""
from dataclasses import dataclass
from types import MappingProxyType

DICTIONARY_VERSION = "1.8"


@dataclass(frozen=True)
class SymbolDefinition:
    id: str
    family: str
    role: str
    geometry: str
    expected_context: tuple[str, ...]
    recognition: str = "planned"
    adaptation: str = "planned"


def _symbol(id, family, role, geometry, context, recognition="planned", adaptation="planned"):
    return SymbolDefinition(id,family,role,geometry,tuple(context),recognition,adaptation)


DEFINITIONS = (
    _symbol("clef.g","clef","pitch-reference","Tall loop crosses staff; ascender and lower tail",("staff-opening","clef-change"),"opening-hypothesis"),
    _symbol("clef.f","clef","pitch-reference","Upper-staff curl and separated dot pair",("staff-opening","clef-change"),"opening-hypothesis"),
    _symbol("clef.c","clef","pitch-reference","Symmetrical lobes centred on reference line",("staff-opening","clef-change")),
    _symbol("notehead.filled","notehead","pitch-and-duration-component","Compact dark oval; stem or other structural support",("event","chord","cue","grace"),"head-hypothesis","consensus-shape"),
    _symbol("notehead.open","notehead","pitch-and-duration-component","Hollow rounded contour",("event","chord","cue"),"hollow-head-hypothesis"),
    _symbol("notehead.whole","notehead","pitch-and-duration-component","Open wider contour; normally no stem",("event","chord"),"hollow-head-hypothesis"),
    _symbol("notehead.slash","notehead","unpitched-written-rhythm","Diagonal rhythmic slash, possibly stemmed; not a pitched head",("event","rhythmic-notation"),"reviewed-native-identity"),
    _symbol("notehead.slash.open","notehead","unpitched-written-rhythm","Hollow diagonal rhythmic slash, stemmed half-note family",("event","rhythmic-notation"),"reviewed-native-identity"),
    _symbol("stem","rhythm","duration-component","Thin vertical stroke attached to head",("notehead","chord"),"support-only"),
    _symbol("flag.eighth","rhythm","duration-component","One curved appendage at free stem end",("stem",),"bidirectional-stem-hypothesis"),
    _symbol("flag.sixteenth","rhythm","duration-component","Two appendages at free stem end",("stem",)),
    _symbol("flag.thirty_second","rhythm","duration-component","Three appendages at free stem end",("stem",)),
    _symbol("beam","rhythm","duration-component","Thick line joining stem ends; count and slope matter",("multiple-stems",),"linked-and-hook-beam-hypothesis"),
    _symbol("dot.augmentation","rhythm","duration-modifier","Small dot to right of event; staff-relative location",("notehead","rest"),"isolated-note-mark-hypothesis"),
    _symbol("rest.whole","rest","silent-duration","Small block suspended from a staff line",("event","measure"),"block-rest-hypothesis"),
    _symbol("rest.half","rest","silent-duration","Small block resting on a staff line",("event",),"block-rest-hypothesis"),
    _symbol("rest.quarter","rest","silent-duration","Angular descending stroke with hooked lower region",("event",),"short-rest-hypothesis"),
    _symbol("rest.eighth","rest","silent-duration","Small upper hook and descending diagonal stem",("event",),"short-rest-hypothesis"),
    _symbol("rest.sixteenth","rest","silent-duration","Two hooks and descending diagonal stem",("event",),"short-rest-hypothesis"),
    _symbol("rest.thirty_second","rest","silent-duration","Three hooks and descending diagonal stem",("event",)),
    _symbol("rest.multimeasure","rest","silent-duration","Horizontal block/bar with count text",("measure",)),
    _symbol("accidental.sharp","accidental","pitch-modifier","Two near-vertical and two crossing strokes",("key-signature","before-notehead"),"parametric-sharp-family-hypothesis","reviewed-fit-refinement"),
    _symbol("accidental.flat","accidental","pitch-modifier","Tall upright and rounded lower lobe",("key-signature","before-notehead"),"isolated-note-mark-hypothesis"),
    _symbol("accidental.natural","accidental","pitch-modifier","Two offset uprights joined by short strokes",("key-signature","before-notehead"),"isolated-note-mark-hypothesis"),
    _symbol("accidental.double_sharp","accidental","pitch-modifier","Cross-shaped glyph with widened ends",("before-notehead",)),
    _symbol("accidental.double_flat","accidental","pitch-modifier","Two adjacent flat shapes",("before-notehead",)),
    _symbol("key.signature","key","pitch-context","Ordered sharp or flat glyphs in the header",("after-clef","before-meter"),"ordered-key-hypothesis"),
    _symbol("meter.4_4","meter","meter-hypothesis","Two vertically aligned digit-four forms",("after-clef","after-key-signature","meter-change"),"opening-hypothesis"),
    _symbol("meter.digit","meter","meter-component","Digit geometry; placement in numerator or denominator",("meter",)),
    _symbol("meter.common","meter","meter-hypothesis","Open C-like form centred on staff",("after-clef","after-key-signature","meter-change")),
    _symbol("meter.cut","meter","meter-hypothesis","Common-time form crossed by vertical stroke",("after-clef","after-key-signature","meter-change")),
    _symbol("barline.single","structure","measure-boundary","Vertical stroke spanning staff; distinguish stems",("measure-boundary",),"geometry-hypothesis"),
    _symbol("barline.double","structure","section-boundary","Two adjacent vertical strokes",("measure-boundary",)),
    _symbol("barline.repeat","structure","repeat-boundary","Paired dots beside vertical strokes",("measure-boundary",)),
    _symbol("structure.bracket.top","structure","system-group-endpoint","Engraved upper bracket tip adjoining vertical group shaft",("system-opening","group-bracket"),"reviewed-native-identity"),
    _symbol("structure.bracket.bottom","structure","system-group-endpoint","Engraved lower bracket tip adjoining vertical group shaft",("system-opening","group-bracket"),"reviewed-native-identity"),
    _symbol("ledger.line","structure","pitch-reference","Short horizontal stroke beyond staff",("notehead",),"ledger-chain-hypothesis"),
    _symbol("tie","connection","sustain","Arc between same-pitch events",("notehead","next-event"),"arc-identity-alternative"),
    _symbol("slur","connection","phrasing","Arc spanning events; compare tie alternatives",("multiple-events",),"arc-identity-alternative"),
    _symbol("tuplet.number","rhythm","grouping","Digit or digits adjacent to group/bracket",("rhythmic-group",),"bounded-triplet-hypothesis"),
    _symbol("articulation.staccato","articulation","performance-modifier","Small dot above or below head",("notehead",),"isolated-note-mark-hypothesis"),
    _symbol("articulation.accent","articulation","performance-modifier","Wedge above or below event",("event",),"isolated-note-mark-hypothesis"),
    _symbol("articulation.tenuto","articulation","performance-modifier","Short horizontal stroke above or below event",("event",),"isolated-note-mark-hypothesis"),
    _symbol("ornament.fermata","ornament","performance-modifier","Arc enclosing central dot",("event","rest","barline")),
    _symbol("ornament.trill","ornament","performance-modifier","Letter-like mark with possible wavy continuation",("event",)),
    _symbol("dynamic.text","expression","volume-modifier","Character group above or below staff",("event","staff")),
    *(_symbol("dynamic."+label,"expression","volume-modifier",
              "Reviewed engraved dynamic character or ligature",
              ("event","staff","annotation-lane"),"reviewed-native-identity")
      for label in ("p","pp","ppp","pppp","f","ff","fff","ffff","mp","mf","sf","sfz","sfp","fp","rfz")),
    _symbol("expression.hairpin","expression","volume-modifier","Two diverging/converging lines",("multiple-events",)),
)

DICTIONARY = MappingProxyType({d.id:d for d in DEFINITIONS})
if len(DICTIONARY)!=len(DEFINITIONS):
    raise RuntimeError("duplicate symbol identity")


def definition(symbol_id):
    return DICTIONARY[symbol_id]


def by_family(family):
    return tuple(d for d in DEFINITIONS if d.family==family)


def competing_symbols(a,b):
    """True for alternative identities of substantially overlapping ink.

    Composite and component symbols are deliberately not exclusive merely
    because their regions overlap (e.g. a head and stem or meter and digit).
    """
    if a==b:return False
    da,db=definition(a),definition(b)
    if {da.family,db.family}<={"notehead","rest"}:return True
    if da.family==db.family and da.family in ("clef","accidental","rest"):
        return True
    if da.family==db.family=="meter" and da.role==db.role=="meter-hypothesis":return True
    if a.startswith("barline.") and b.startswith("barline."):return True
    if a.startswith("flag.") and b.startswith("flag."):return True
    if {a,b}=={"dot.augmentation","articulation.staccato"}:return True
    return False
