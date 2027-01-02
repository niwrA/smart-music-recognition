# Source-bound straight connectors and timing-equivalence classes

## Straight stroke candidates

A directionless rule box cannot distinguish rising and falling connectors.
`native_strokes.read_straight_strokes` retains the exact PDF byte digest,
page, canonical paint ordinal, directed endpoint pair, page-space width
and standard cap for direct dark solid single-segment stroke-only paths.
Its bounded source reader abstains on compound/curved/fill-only paint,
dashed or zero-width paths, unsupported transforms, page geometry,
explicit clipping and unverified or nonneutral extended graphics state.
It counts rejected and nested paint operations so later source ordinals
remain aligned with the independent native PDF inventory. Width is scaled
once at actual paint time, not when the PDF `w` operator was encountered.
The candidate is not a statement of raster ink coverage.

Use the source reader alongside the existing native geometry readers:

```python
strokes = dict(read_straight_strokes(pdf, page_numbers=[page]))[page]
arc_sources = PeerArcSources(paths, heads, staves, strokes)
spans = propose_peer_notation_spans(scopes, event_read, matches, arc_sources,
    rule_members=replay.rule_members, placements=placements)
```

Add only these positive proposals to the per-scope coverage requests,
perform independent replay, and pass the same native geometry to
`review_timing_from_page`. `propose_peer_linear_spans` re-derives thin
diagonal note-to-note links using signed endpoints and measured staff
spacing, exact same-source head placements, unique independently assigned
native events and physical same-staff, contiguous same-part scope geometry.
Potential intervening unplaced/ambiguous heads and slash heads veto a
connector. Structural, stem, ledger, beam and bracket competitors are
reserved before a proposal is considered; positive competing annotation
families cannot share a source. The bounding envelope conservatively
covers standard square caps. The role remains `unresolved-linear-connection`,
not glissando/portamento semantics or a played duration.

A connector can explain a written-clock paint atom only after independent
replay observes exactly the same complete `S` operation, with identical
single canonical member, in **every and only** proposed region. Compound,
foreign, missing, nonstroke or unaccounted paint remains unresolved. Source
coverage and annotation role are separate from pitch, rhythm and export.

## Elapsed equivalence is not written-notation uniqueness

`TimingReview.equivalence` groups the indices of complete candidate paths
that remain after positive peer contradictions by:

- exact elapsed-duration vector;
- exact written-duration vector;
- written notation (written vector plus the tuplet ratio, unit, physical
  member identities and bracket state).

The `elapsed_unique` property is descriptive of the bounded surviving
hypotheses; `peer_supported_elapsed_unique` additionally requires the
configured minimum of corroborated independent attacks. The existing
`status` and `preferred_index` contract does not change. An elapsed class
may contain multiple written interpretations, and a lack of contradictions
without enough independent agreements does not select any of them. Empty
survivor sets are not unique; truncated inputs retain their existing refusal.
No class or timing selection establishes full-region semantic closure or
export eligibility.

## Original synthetic checks

The tests create local PDF paths (including transforms, directional strokes,
clipped, nested, compound and unsupported paint, neutral/nonneutral graphics
state, and exact independent replay in two adjoining crops). They verify
positive local and cross-bar connector clock restoration, source identity,
physical placement, competing rhythmic/structural roles and atomic replay
abstention. Proportional timing fixtures demonstrate that two independently
corroborated paths can have one elapsed class while retaining two different
written tuplet interpretations. All-contradicted and insufficient-peer cases
remain unresolved; no source-specific music or protected test data is included.
