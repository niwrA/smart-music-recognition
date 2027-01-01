# Native vector head placement (experimental)

The vector shape profile reports reviewed shape preferences with native PDF
paint-operation provenance. Placement uses a separate evidence channel:
independently detected staff lattices and dark, axis-aligned PDF rules.

For each preferred filled/open/whole head, estimate the centre from the
control-point bounds. Evaluate **each** horizontally compatible staff and
its nearest half-space pitch lattice position. Accept a position only if
its residual is within a bounded staff-relative tolerance; for ledger notes
require actual short horizontal rules at every intervening ledger line.
Preserve zero, one or multiple supported staff positions. Do not select a
staff merely because it is closest.

When a caller supplies a confirmed supported clef, the lattice step maps
to a letter and octave. The accidental alteration remains unknown; this
is not an assertion of key or sounding pitch.

Stem evidence requires a separate narrow vertical rule of plausible length,
touching the appropriate head edge and extending sufficiently far in the
corresponding direction. Longer rules require separate evidence of a head at
the head-side terminal, on the same unique staff and measure interval. Rules
intersecting another staff are excluded from this same-staff channel.
Full-height staff-aligned rules and independently
identified spanning barlines are excluded. Explicit supplied measure
boundaries permit interval assignment, and boundary-adjacent shapes cannot
receive a stem attachment under that interval. Multiple attachments remain
alternatives. A whole-notehead preference does not receive stem evidence.
An unattached displaced second may receive opposite-side evidence only when
the same physical rule is independently supported by an adjacent lattice
step on the same staff and measure, with the same head family. The actual
touching rule and anchor paint IDs remain explicit. No cascading anchors
or automatic resolution of competing stems is performed.

The shared-stem pass groups distinct steps only where all heads have unique
staff and stem evidence, the same native rule, direction and measure.
A rule with competing staff/attachment assignments stays unresolved.
These groups are **partial** observations, not proof of complete chord
membership or rhythmic simultaneity: unsupported displaced heads, unrecognized shapes,
and short stem portions may be absent.

## Limits

Geometry is a candidate channel, not a complete score decoder. Stem rules
that are not available as supported axis-aligned primitives, cross-staff
notation, arbitrary displaced clusters, short stem portions, beam and flag counts,
dots, accidentals, rests, clef identification, repeat semantics and voice
assignment are not inferred by this module. Unsupported or missed geometry
must not be treated as silence or a stemless duration. Musical context
can later constrain alternatives, but not supply missing visual evidence.

Original geometry tests cover explicit clef mapping, ledger chains,
competing neighboring staves, chord relationships, long terminal-anchored
stems, displaced seconds and barline rejection.
Real-score development audits must be separate from public fixtures;
evaluate both correctly placed and missed or incorrectly assigned heads,
rather than treating coverage within a template-matched subset as recall.

## Extended ledger strokes on displaced whole heads

Ordinary ledger lines retain their original width bound. An extended
line is admitted for a specific head only when exactly two distinct
preferred whole-head envelopes on adjacent staff steps jointly explain
the complete stroke, including both ends and their staff-relative
margin. Both heads must have the same independently established physical
measure and must require the line in their ledger chains. Head widths,
near-touching displaced columns, thickness and exact ledger ordinate
are bounded. Each head still has to satisfy every required ledger
level, and competing staff placements remain alternatives. This is
physical note-placement evidence, not an automatic chord or voice
interpretation.
