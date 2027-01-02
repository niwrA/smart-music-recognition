# Native pitch and rest context

A confirmed header interval includes the entire key-signature region
and excludes the clef, meter and event body. `read_native_signature`
accepts an ordered sharp or flat sequence with compatible clef-relative
pitch classes and observed glyph geometry. Unknown or mixed marks,
unresolved geometry, unusual order and cancellation signatures abstain.
An empty region is evidence of zero fifths only when the caller
independently confirms complete region coverage. This API does not
automatically find or certify the header boundary.

`apply_native_accidental_state` operates on a caller-confirmed ordered
single-staff measure with complete accidental evidence. A known signature
provides the default per letter; an explicit mark overrides the specific
letter and octave until the bar ends. Unknown signature means unknown
alteration, not natural. Conflicting explicit accidentals invalidate the
affected state; an accidental with unresolved pitch invalidates unknown
prior state across the measure. A later unambiguous explicit mark can
restore a particular coordinate. The caller must handle ties, onset
simultaneity, cross-staff voices and changes in signature separately.

`read_native_rests` accepts independently recognized ordinary rest glyphs
and explicit ordered per-staff event-body intervals with measure IDs.
A uniquely placed half, quarter, eighth, sixteenth, or thirty-second
rest becomes a separate event with its glyph and interval provenance.
Unknown/ambiguous labels or placement remain unresolved. A uniquely placed whole-rest glyph may be interpreted using supplied measure
capacity only when sole-event full-measure coverage has been independently
confirmed. Multimeasure rest interpretation and rest-dot attachment are not
yet resolved. Rest
events can be included alongside note/chord events in the bounded exact
monophonic duration search; source identity is exclusive across both.

Neither negative accidental evidence nor missing rhythmic marks is inferred
from an incomplete profile. The public tests use original synthetic
fixtures; real-score evaluation requires separately authorized inputs.
