# Native vector clef and beam context (experimental)

The reviewed shape dictionary can now supply opening clef candidates.
A matching outline is not enough: a `ClefReference` also records its
independently reviewed staff-relative vertical placement. This matters for
C-clefs, whose reference line changes the assigned pitch. G/treble,
F/bass, C/alto and C/tenor mappings are supported; a placement must match
the reviewed example and its source provenance. The matcher retains
multiple possible opening interpretations and abstains when a recognized
opening-region glyph is unresolved. A recognized later clef shape acts
as a propagation barrier, even if its identity is unresolved.

The candidate opening context can annotate already placed noteheads with
letter and octave, leaving accidental alteration unknown. Existing caller-
supplied pitch evidence is not overwritten. No unrecognized clef change,
octave transposition, key signature, staff identity or musical pitch is
inferred merely from the opening match.

The beam channel recognizes one closed straight four-corner filled band
with plausible slope and thickness in staff-relative coordinates. It
requires at least two unique filled-head stem endpoints on the same
staff, direction and supplied measure interval. The band's horizontal
ends must agree with the outer stems. Thin hairpins, self-crossing
polygons, unsupported curved geometry and single-stem hooks abstain.
Supported parallel secondary bands retain their own source path IDs and
the actual subset of stems covered. Their positive evidence indicates
shorter values than a single beam, but absence of a beam or secondary
band does **not** determine a note's duration.

The original paint operation is retained even when a move-only subpath
does not draw ink. Those non-drawing moves do not alter template bounds or
contour fingerprints.

## Boundaries

This is not yet a complete vector measure reader. Unsupported clefs,
clef changes, flags, hooks, higher-order beams, augmentation dots,
accidentals, rests, tuplets, simultaneous voice assignment, and
cross-staff beams require separate channels. No whole-measure completion
or MusicXML parity is claimed. Native shape and staff-position hypotheses
remain distinct from musical interpretation.

Original tests cover G/F/C clef placement, explicit alto/tenor pitch
mapping, unknown and conflicting openings, detected change barriers,
positive full and secondary beam links, both stem directions, thin and
self-crossing negative shapes, and open-head rejection.
