# Native residual-led recognition

The independent PDF paint inventory is useful not only as a completeness
gate but also to direct recognition work toward the most consequential
unexplained evidence. The experimental `native_residuals` module groups the
unclaimed operations from multiple independently replayed regions. It
counts distinct page operations separately from unexplained region
incidences and reports partially accounted sources. Multi-glyph text
operations retain their whole ordered member identity; an unmapped
member cannot disappear merely because it shares a text operation with
a known glyph. Glyph keys are document/font-resource-local. Filled paths
are grouped by topology and operator, not interpreted as musical symbols.

## Placed articulations and visual rest claims

`native_articulations` proposes exclusive note groups from positively
placed stem events and whole-note stacks. Predicted head-side and
stem-tip locations are compared to independently recognized glyphs at
staff-relative size and distance. Competing groups, repeated same-side
copies and missing placements are unresolved, not settled by proximity
alone. A staccato mark must be independently identified as such and pass
a round-dot geometry check; an augmentation dot is not repurposed as an
articulation. A tenuto or accent candidate must likewise have independent
identity evidence. The module does not yet infer voice, perform joint
search over unresolved event groups, or write articulation semantics to
MusicXML. Omitted unresolved groups may hide competing attachments.

A uniquely placed whole-rest glyph can explain its visual operation
through `visual_rest_scope_claims` without becoming a rhythmic event.
A whole-rest symbol does not by itself establish the measure capacity,
voice or multimeasure-rest interpretation. The existing separately
reviewed rhythmic resolution remains required.

## Evaluation design

An authorized 14-page orchestral PDF and supplied converter reference
were used privately. The previous positive-event pass accounted for
20,381/26,825 regional operation incidences. On pages 2–14, its
unexplained inventory contained 5,593 regional incidences, corresponding
to 5,385 distinct page operations. Repeated accent glyphs (943 incidences)
and round-dot staccato candidates (828 incidences) made up about 32%
of that backlog. This is a prioritization count, not a measured error
rate. The two round-dot glyph identities were calibrated from geometry
and context on page 1; semantic meaning was not inferred from private
Unicode code points. Page 1 is excluded from transfer evaluation.
No output from the reference converter was used to learn these
attachments. The same regional fences and independent replay were
retained for comparison.

Synthetic tests exercise mixed glyph/path inventories, overlapping scope
counts, unique stem/head-side attachment, duplicate and competing
attachments, chord grouping, source identity and visual whole-rest
claims without duration. Source documents and document-specific
calibration programs are kept private.

### Held-out transfer and full-score coverage

The subsequent articulation/visual-rest pass retained all 975 physical
regions and 26,825 independently observed operation incidences. Results:

| Diagnostic (all pages) | Previous | New |
| --- | ---: | ---: |
| Accounted regional operation incidences | 20,381 | 21,696 |
| Locally complete visual candidates | 20 | 103 |
| Unexplained pixels | 513,317 | 467,134 |
| Replay renders | 3,817 | 3,734 |

On held-out pages, 816 accent and 374 staccato attachment candidates
passed the unique-anchor gates. Remaining unexplained incidences fell
from 5,593 to 4,278 (4,081 distinct operations); 657 regions gained
accounted incidences, and none lost accounted incidences or prior local
completeness. The hard piano region was unchanged at 42/45 operations.
All differences are visual accounting candidates, not independently
verified articulation, rhythmic or MusicXML accuracy. The unchanged
first page still requires opening/event recognition. Future work
targets the dominant remaining source groups, disputed attachments,
joint rhythm/voice decoding and independent note/event-level parity.
