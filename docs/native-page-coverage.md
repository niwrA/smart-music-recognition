# Page-shared native replay and physical measure fences

## Goal

Separate physical instrument/measure ownership, symbol identity, local
visual completeness, and musical correctness. Musical feasibility must not
make overlooked material disappear. A complete visual candidate is not
a complete MusicXML score.

## Automatic region proposals

`propose_measure_scopes` tiles each resolved system using its independently
corroborated bar grid and part bindings. Vertical fences lie halfway between
neighboring parts; the first/last part uses a bounded outer margin. Internal
multi-staff gaps and guarded outer gaps yield annotation-lane proposals.
Known staff lines and shared barline sources are structural claims, not
instrument-owned notes. Ambiguous notehead placement is never accepted
simply because the note appears closest to a part. Heads with unique
placement can contribute positive glyph, stem and ledger evidence;
nonconflicting native events and uniquely placed rests contribute positive
mark/beam source claims. Missing marks are not inferred by these adapters.

`audit_source_crossings` reports nonstructural operations intersecting
multiple scopes. The scope status explicitly separates local visual
completeness from cross-part or cross-measure ambiguity. A crossing can
be a legitimate tie or expression, not automatically a misplaced note.
Areas outside all fences remain outside the scope of any certificate;
the batch result exposes unscoped paint/ink pixel totals and operation
candidates (which may include invisible operations).

## Annotation recognition

Ordinary text-font roles are proposed from diverse decoded characters
rather than names of engraving software. A slash-shaped private-use glyph
is recognized from its exact embedded TrueType program digest and narrow,
ascending parallelogram contour, not a guessed Unicode assignment.
Only a valid chord label in an appropriate lane can use this candidate.
Extended chord modifiers, slash bass and common ordinary-text dynamics
have bounded grammars. Hairpin templates cover a filled chevron and
two separately sourced diagonal strokes with unique symmetric attachment.
Text-role and expression candidates remain provisional; many engraving
families, lyrics, ornaments and symbols still require further readers.

## Page-shared exact alpha inventory

`PdfPaintReplay.audit_regions` uses one canonical raster frame at a fixed
resolution. A direct clip render can produce different antialiasing even
with a guard band, so all shared tests use the same frame and slice its
pixel grid. The original, serialized full replay and suppressed replay
are checked before the batch test.

1. Independent parser hints (text placement and path geometry) suggest
   intersecting operations. Optional source glyph-outline hints refine
   this schedule, without using recognition labels.
2. Independently render the complement of each region's predicted
   inventory. Only zero alpha establishes that the excluded sources
   cannot contribute to that region. A failed hint falls back to local
   source bisection on the canonical frame.
3. Group operations by region incidence so each shared test has at most
   one predicted source per region. The proven-zero complement makes
   shared alpha tests attributable to that single source.
4. Reconstruct each region from discovered operations, require exact
   pixel equality, and separately render accepted semantic operations
   when some operations remain unclaimed.

Overlapping coincident and white painters remain separate sources.
Inventory discovery is independent of semantic claims; synthetic tests
deliberately exclude overlapping painters and check fallback. This
algorithm reduces renderer calls substantially, but canonical frame
memory, repeated content parsing and renderer cost still matter.

## Reference comparison

`compare_coverage_parity` joins explicitly aligned candidate head counts,
written-pitch membership and visual completeness statuses. Missing
audits and partial pitch lists are explicit; no reference fitting or
automatic reassignment occurs. Agreement is not ground truth or full
rhythmic/voice parity. Visual disagreements are source-review candidates.

## Initial authorized corpus check

One full orchestral score: 14 pages, 13 named parts, 75 physical measure
intervals. Existing first-page glyph calibration and reviewed part
aliases transfer to later pages; the annotation lane/text/slash roles
are proposed automatically. A first pass using structural, placed-head
and annotation candidates inventoried all 975 part-measure regions.
It found 26,825 regional operation incidences (not distinct page
operations), accounting for 18,355. Nine regions were locally complete
visual candidates; others remained unresolved. There were 111
cross-part and 153 cross-measure source-crossing candidates. No spatial
hint fallback was needed in this corpus. 3,828 renders across all pages
(mean 3.93 per region, including shared setup) versus 286 renders for
one earlier individually inventoried difficult crop; this compares
renderer-call counts, not measured wall-clock speedup.

Diagnostic count agreement with the supplied reference: 878/975
part-measures overall, 816/884 held-out after first-page calibration.
Written diatonic pitch membership agrees on 813/884 held-out
part-measures, with 19 unresolved source head assignments separately
reported across the score. Counts/pitches do not include duration,
accidental-state, grace-order, voice or articulation parity. A separate
screen for opposite-part written-pitch surplus did not isolate a
bandoneon-to-piano migration in the supplied reference; absence of a
candidate does not prove that the reported error never occurred.

A second pass using positive native events, rest/beam/mark claims and
ordinary text-dynamic candidates accounted for 20,381/26,825 regional
operation incidences, with 20 local complete candidates and 513,317
residual pixels (down from 743,795 in the first pass). It used 3,817
renders and no spatial fallback. These are candidate claims, not
validated musical semantics. Cross-scope safety is an additional gate.

The difficult piano region was independently fenced at 45 operations,
of which the first pass claimed 37; a positive native event/mark pass
increased to 42/45 with 141 residual pixels. This pass did not use
hand-labeled semantic roles from that target region. Prior source glyph
calibration is still used. The remaining excluded source evidence
prevents an unattended completeness certificate.

No private score, reference, derived image, musical sequence, or local
benchmark program containing document-specific anchors is committed.
