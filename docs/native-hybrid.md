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

## Explicit group evidence

A tuplet has a written value and an elapsed duration. The `TupletGroup`
contract retains a distinct reviewed numeral glyph, actual/normal counts,
ordered source event membership, bracket visibility and review provenance.
`propose_tuplet_group` tests a source-derived contiguous beam/bracket run
against the numeral position and equal written values. It cannot infer a
numeral from meter mismatch. The current bounded contract allows nonnested
same-staff equal-value groups of two through nine actual events. It does not
read numeral shapes automatically or establish bracket/beam membership from
raster input. Mixed-value, nested, and ambiguous groups abstain.

## Complete declared matrix, bounded notation subset

`from_slash_candidate` adapts a unique source-screened slash or mixed rhythm
with exact independently reviewed pitched-head mappings. `from_pitched_measure`
adapts the existing strict reviewed pitched model when there is one voice per
staff and no graces. `HybridMeasure` can also be constructed from independently
reviewed physical observations, including explicit tuplet membership; the
caller is responsible for complete positive geometric membership in that path.

`hybrid_musicxml_bytes` requires fixed key/meter/clef context per part, the
explicit ordered part and measure matrix, one physical document, and exact
physical staff bindings. Every declared staff must consume the complete meter;
no omitted or unrepresented cells are padded. Physical glyphs cannot belong to
multiple parts or bars. The declared part bars must align physically. XML
contains rational elapsed durations, written types, separate unpitched slash
heads, and explicit time-modification/group start/stop for reviewed tuplets.
The serialized XML is independently replayed for staff, voice, chord, pitch,
written duration, elapsed duration, tuplet and slash semantics. MXL is verified
against the exact generated payload. This is a separate reviewed subset, not a
replacement for the stricter general pitched exporter: multi-voice staff,
graces, changing context, ties/slurs, beam engraving, annotations, pickups and
full document completeness remain outside this bridge. Silent playback is a
hint only. A complete *declared* matrix is not a claim that the original score
is fully recognized.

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
