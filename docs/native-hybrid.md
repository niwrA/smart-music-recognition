# Mixed source-owned rhythm and notation projection

The ordinary slash screen optionally accepts a same-page native pitched event
read. Positive head, flag, dot, accidental, stem and beam membership must
partition the independently replayed physical region together with the slash,
rest and structural roles. Pitched beam groups require their complete ordered
stem membership in one staff; they cannot skip a rest or slash. Every staff
must have a full metrical timeline. No guessed pitched version of a slash is
created. Mixed pitch screening separately accounts for the complete accidental
inventory and applies the corroborated staff key to the pitched heads only.
Unknown paint, competing rhythmic glyphs and unresolved crossing/attachment
cases still abstain.

## Additional native symbol families

Rhythmic slash recognition distinguishes the positively identified filled and
open written families. The open slash requires an independent stem, exact
placement, a reviewed open-head identity and an undotted half-note duration;
a flag on an open slash is a conflict, not evidence for a shorter value.
Neither family is inferred from a remaining meter gap. Export preserves
the written MusicXML slash notehead fill and duration, and independent
XML replay rejects a changed fill attribute. These are unpitched attacks;
the bridge does not define playback.

Chord-label parsing may receive document-local, explicitly reviewed
embedded accidental glyph identities in addition to the ordinary text-font
and slash roles. The complete bounded chord grammar and fenced lane still
have to match. An isolated glyph, an unknown font, or an accidental outside
a valid label does not become a chord annotation.

Fermatas with positive identity can be associated with an independently
placed note or slash anchor when the staff-relative geometry is unique.
Competing anchors remain unresolved. This establishes annotation ownership,
not fermata duration or export of ornament semantics.

The frozen glyph profile continues to reject training-page evaluation by
default. Its separate `match_partition` method explicitly declares disjoint
source occurrence IDs for same-page post-review application; this is a
within-page experiment, never a later-page holdout. Automatic learning
without reviewed positive identity is not enabled.

An optional adjacent-bar overlap proof is limited to glyph paint with one
independently claimed owner in touching consecutive fences of the same
staff group. The receiving cell may account for the foreign paint but may
not borrow the musical event. Separate replay confirmation is required.
Cross-bar paths still require independent spanning evidence.

## Explicit group evidence

A tuplet has a written value and an elapsed duration. The `TupletGroup`
contract retains a distinct reviewed numeral glyph, actual/normal counts,
ordered source event membership, bracket visibility and review provenance.
`propose_tuplet_group` tests a source-derived contiguous beam/bracket run
against the numeral position and equal written values. It cannot infer a
numeral from meter mismatch. The current bounded contract allows nonnested
same-staff groups of two through nine written subdivisions. Unequal values
require an independently reviewed subdivision unit, and the sum of written
values must equal the actual count times that unit. The separate
`native_tuplets` reader associates frozen numeral identity
examples (including reviewed digit value) with complete primary-beam groups
using source-local staff, scope, center and gap geometry. It also proposes
pairs of filled L-shaped bracket halves with matching slope, hook direction,
thickness, numeral gap, and ordered event/stem endpoints. Independently placed ordinary rests can participate; full recognized glyph boundaries supplement stem and left-head anchors. Competing numeral, bracket or event ownership abstains. Mixed stem directions can belong to one bracket only when both endpoint distances are tight and all recognized member glyphs lie on its inward side. A bracket candidate
can retain unequal written values and a different event count; it does not
establish metrical timing or a uniquely reviewed ratio. The ordinary rhythm
screen refuses recognized or competing tuplet labels. No automatic raster
numeral recognition or nested groups are claimed. Explicitly reviewed
mixed-value groups can be exported using a normal-type unit and exact rational
timing; the bracket detector alone never establishes this review.

The separate `screen_native_tuplet_measure` requires exclusive positive
bracket proposals, exact complete region replay and all rhythmic glyphs and
beam memberships. It narrows absence-based written values only with positive
source membership and full regional accounting. It searches supplied ratio
options and valid subdivision units using rational arithmetic; capacity may
eliminate hypotheses but cannot establish a numeral or add a ratio. Multiple
complete paths or budget exhaustion abstain. Parallel staves must each have
a complete timeline with compatible onset geometry. The separate accidental
inventory check and `from_tuplet_candidate` adapter require independent
pitch and source review before conditional hybrid export. This screen is
limited to nonnested, paired-bracket groups and one voice per staff.

The separate `screen_native_polyphonic_tuplets` shares the complete replay
guard, then searches up to two independently complete voices per staff. The
positive bracket member subset must already be known; it remains a contiguous
chain in one exact voice cursor even if another voice interleaves horizontally.
Written and elapsed values remain separate, and complete candidates are
checked for cross-staff onset compatibility. This is a rhythm candidate only:
automatic ambiguous overlapping bracket membership is not established by
this search. Opt-in bracket subset proposals require independent opposing
stems at the same onset column and tight positive glyph geometry; a rest or
solitary opposing event cannot be discarded to make a duration fit.

The bounded hybrid adapter accepts the unique document-bound ordinary or
tuplet polyphonic candidate after independent pitch review. Written values
and group ratios must reconstruct every candidate onset and elapsed duration
exactly. Each staff-local voice has a complete independent cursor; group
membership cannot cross a voice. MusicXML voices keep stable staff-derived
identifiers and explicit backups, and the independent readback checks every
voice, chord, rest and tuplet marker. The sparse candidate matrix inspector
reports missing part-measure cells and contiguous fully represented runs;
export requires a complete declared matrix or an explicitly selected complete
run. Missing cells are never replaced with guessed or silent notes.

## Complete declared matrix, bounded notation subset

`from_slash_candidate` adapts a unique source-screened slash or mixed rhythm
with exact independently reviewed pitched-head mappings. `from_pitched_measure`
adapts the existing strict reviewed pitched model when there is one voice per
staff and no graces. `HybridMeasure` can also be constructed from independently
reviewed physical observations, including explicit tuplet membership; the
caller is responsible for complete positive geometric membership in that path.

`hybrid_musicxml_bytes` requires fixed key/meter/clef context per part, the
explicit ordered part and measure matrix, one physical document, and exact
physical staff bindings. Every declared staff voice must consume the complete meter;
no omitted or unrepresented cells are padded. Physical glyphs cannot belong to
multiple parts or bars. The declared part bars must align physically. XML
contains rational elapsed durations, written types, separate unpitched slash
heads, and explicit time-modification/group start/stop for reviewed tuplets.
The serialized XML is independently replayed for staff, voice, chord, pitch,
written duration, elapsed duration, tuplet and slash semantics. MXL is verified
against the exact generated payload. This is a separate reviewed subset, not a
replacement for the stricter general pitched exporter: cross-staff voice,
graces, changing context, ties/slurs, beam engraving, annotations, pickups and
full document completeness remain outside this bridge. Silent playback is a
hint only. A complete *declared* matrix is not a claim that the original score
is fully recognized.

## Peer onset evidence

`audit_parallel_onsets` independently checks a screened hybrid measure against
other parts in the same exact physical bar. Only source-bound pitched and
slash attacks vote. At least two distinct other parts must corroborate the
same exact fractional onset within the explicit staff-space tolerance;
conflicting nearby columns, rests and missing attacks do not vote. Different
documents, physical bars, overlapping staff ownership and reused glyphs
are rejected. This is diagnostic evidence, not a calibrated probability.

`review_parallel_candidates` can propose a conditional preference among
bounded hypotheses covering the same source cell and glyphs: one hypothesis
must have multiple positive agreements, no peer contradictions, and all
rivals must have positive contradictions. The method retains every audit,
does not substitute pitches or add notes, and cannot resolve missing source
membership or ambiguous notation on its own. It is not automatically
invoked by the exporter. It cannot replace independent source review.

## Validation

Original synthetic fixtures exercise mixed slash/pitched/rest timing, whole
staff rests, chords, exact thirds and fifths, explicit tuplet proposals and
negative controls for missing numerals, wrong source ownership, omitted staffs,
misaligned bars and mutated XML. A private held-out score is used separately;
no private musical material or reference transcriptions are included here.

A synthetic mixed matrix was also passed to Tango Arranger's actual
`parseMusicXmlDetailed` source at commit `b1eb3bfa5f6d182e8c34dc9d2a4dd10cd9b1472d`
using a Node XML-DOM compatibility bridge. It preserved the four pitched notes,
separate slash attack, fractional timing (pitched events rounded by the importer
to six decimals), staff assignment and part count without warnings. This tests
the parser, not a real browser, consumer MXL upload flow, rendered output or
playback. Those remain open.

A separate original two-voice tuplet fixture was passed through the same Tango Arranger parser bridge. It preserved both MusicXML voice identifiers, exact staff identity and independently reconstructed simultaneous and fractional note timings (the importer rounds to six decimals). Browser rendering and actual MXL upload remain untested.
