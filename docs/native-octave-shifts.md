# Native octave-shift evidence

An octave line is not merely decorative text: it changes the sounding
octave of the covered written notes. A line may continue across several
systems, with a different marker at the beginning of each continuation.

The experimental `native_octave_shifts` API uses explicitly reviewed,
document-local glyph keys for a start label and an ordered continuation
label, a confirmed part-local staff lane, and a reviewed octave direction.
It then tests held-out pages using actual stroke endpoint, width and dash
metadata, separate note-group anchors and normalized staff geometry.
A short solid horizontal line is admitted only with a unique terminal
hook or as a pending fragment at the right staff edge. An open fragment
requires a following continuation to become part of a complete chain.

The reader retains physical glyph, line and hook IDs, the selected start
note group, the source staff and the candidate horizontal interval.
`resolve_octave_chains` requires an explicitly consecutive page/system
sequence with an observed start followed by continuations until an observed
terminal hook. Missing or unexpected continuation, competing fragments,
and a parenthesized label without a start remain unresolved.

`octave_pitch_candidates` keeps written pitch and proposed sounding pitch
separate. It only projects independently spelled and anchored heads inside
resolved segments, preserving pitch spelling and accidental. It does not
assert that notes outside resolved lines are untransposed.

The experimental `native_octave_ink` component permits conditional replay
of a complete source chain's atomic label, line and hook in precisely
the observed measure regions. It requires the owned start head, rejects
competing source claims, allows only the owned part or its immediate
neighbor in the shift direction, and verifies the exact operations in a
second replay. This changes neither event ownership nor written pitch.

The `HybridPart.octave_spans` export contract requires a reviewed
complete start-to-hook chain, consecutive measures, explicit start/end
coverage, exact affected head inventory, independent pitch spelling,
and unambiguous single-voice attachment. It refuses overlapping or
incomplete spans and unspelled or omitted affected heads. MusicXML
stores sounding pitch; the staff-specific octave-shift direction
indicates how it is displaced for printing. The independent XML verifier
checks the directions, staff, placement in the event stream and pitch
against the reviewed plan. See the [MusicXML octave-shift definition](https://www.w3.org/2021/06/musicxml40/musicxml-reference/elements/octave-shift/).

A positively identified line alone does not establish a complete playable
passage: written rhythm, pitch, voice, accidental state and attachment
must also be independently resolved. The current reader is bounded to
reviewed one-glyph starts and ordered continuation glyphs, thin native
strokes and one staff lane per profile; scans or arbitrary engraving
conventions are not covered by this experiment.
