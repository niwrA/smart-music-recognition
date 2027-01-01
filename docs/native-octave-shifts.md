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

This is a research component, not yet integrated with measure acceptance
or MusicXML octave-shift direction export. Do not clear any visual source
residual or alter an accepted measure merely because a line candidate has
been found. Cross-part ink ownership, grace-note start boundaries, end
attachment, independent pitch validation and the written/sounding export
contract still require review. The current reader is bounded to the
reviewed one-glyph starts and ordered continuation glyphs, thin native
strokes and one staff lane per profile; scans or arbitrary engraving
conventions are not covered by this experiment.
