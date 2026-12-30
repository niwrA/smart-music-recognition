# Native note-event candidates

The native PDF event layer combines preferred embedded head identities,
staff/ledger placements, unique shared-stem memberships, independently
supported beam bands, and glyph relations. A shared stem counts as one
rhythmic event regardless of chord size. Unplaced or conflicting heads and
unconsumed relations are returned separately. Source glyph IDs, stem IDs and
paint-operation beam IDs retain their separate namespaces.

Written rhythm is not elapsed time. The ordinary-duration hypothesis domain
is whole through thirty-second notes, with zero or one augmentation dot.
A whole head or stemmed open head contributes a base value; a preferred
flag contributes its written value; a primary/secondary full beam establishes
a lower bound on beam levels, not the absence of additional levels or hooks.
Unflagged filled stems retain all supported ordinary filled-note durations.
No detected dot means both undotted and single-dot alternatives remain
open. For a chord, a positive single dot on every head supports a dotted
candidate; partial or competing dots abstain. Flag/beam conflicts, invalid
beam membership and overlapping beam claims block duration candidates.

The per-head spelled pitch may have an unknown alteration. A unique
explicitly attached accidental can set that head's alteration; conflicting
attachments or contradictory pinned pitch evidence abstain. Native ordered key signatures and measure-local accidental state are available
through the explicitly scoped `native_pitch` API. Grace notes, ties, tuplets,
cross-staff and shared-head multi-voice events remain unresolved.

`native_monophonic_candidates` enumerates ordinary duration combinations
using exact quarter-note fractions and a supplied capacity. The caller must
independently confirm a complete, correctly ordered, single-voice measure
of notes/chords/rests in the supported grammar (no missing events/rests, tuplets or
graces). The search never inserts a rest, changes event membership or pads a
measure. Beam members must be contiguous and complete within this scope.
Independent event-scoped rhythm coverage can narrow the options when all
flags, beams, hooks and/or dots have been accounted for. Absence of a match
is not coverage, and a conflicting event is never repaired by coverage.
A unique bounded candidate is not an OMR correctness assertion. Ambiguous,
empty and truncated searches are explicit results.

Native rest placements are available separately from head placement. A
reviewed half/quarter/eighth/sixteenth/thirty-second glyph must have one
staff and independently confirmed event-body/measure interval. Missing
dot evidence keeps both undotted and single-dot alternatives. A whole-rest glyph can become a full-measure rest only with independently
reviewed sole-event scope and capacity. Multimeasure rest semantics remain
unresolved; the solver does not invent a rest to fill a measure.

These are experimental APIs; they are not yet a full-score transcription or
MusicXML exporter. Synthetic fixtures test chord membership, pitch and mark
conflicts, bounded duration alternatives, source fences and measure search.
