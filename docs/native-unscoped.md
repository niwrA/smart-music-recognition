# Independent replay of unscoped frame paint

A complete regional mask is not evidence that the union of the regions covers the source. `BatchReplay.unscoped_operation_candidates` is the set of stream operations not observed in any regional inventory: it can include fully clipped paint and omit a path that crosses an unscoped gap while also appearing in a region. It is not a verified residual inventory.

Opt in to exact complement replay:

```python
batch = replay.audit_regions(requests, identify_unscoped=True)
residuals = collect_page_residuals(
    batch.regions,
    unscoped=batch.unscoped_replay,
    glyphs=glyphs,
    paths=paths,
    rule_members=replay.rule_members,
)
queue = rank_residual_groups(residuals)
```

The complement is the pixelwise inverse of the union of all region slices within the independently verified shared frame. The search bisects the entire direct paint stream, rendering each group with its original graphics state; alpha isolation preserves white and coincident paint. The final replay of identified operations must reproduce every original complement pixel exactly. The opt-in search shares the existing render budget and raises `UnsupportedReplay` if it cannot complete. A budget failure is not an empty inventory.

The resulting `UnscopedReplay` retains exact document, page, frame, scale and region fences, the independently observed operations, the IDs also present inside a region, and separate alpha/ink pixel counts. `None` means not requested. An empty inventory in a successful proof applies only to the audited frame. It says nothing about a cropped-away part of the page, musical correctness, or the meaning of an operation.

The residual scheduler adds a reserved `@unscoped-frame` unresolved incidence for each observed outside operation. A source accounted inside a region remains partially accounted, not a second source or an inferred instrument owner. A source not accounted anywhere is scheduled as wholly unexplained. Source provenance and atomic member exclusivity are rechecked when independently collected residual batches are ranked together; page-local ordinal reuse across pages remains valid. These are review diagnostics, not automatic export eligibility or source classification. Text, titles, decoration, and legitimate spanning notation may all require different semantic treatment.

## Controlled regression

Original synthetic PDF streams test a spanning path through a gap, fully clipped operations, white paint, two coincident independent paint operations, an empty complement, a cropped frame with no outside paint, mismatched source/fence evidence, cross-batch aliases, and render-budget exhaustion. In the first fixture, four distinct operations actually paint outside the local fence: one also accounted inside and three wholly unexplained. The clipped sixth source operation is not in the complement inventory. In the disjoint-fence fixture the previous unused-stream candidate list is empty, while independent replay identifies one shared path crossing the gap. These cases measure source accounting, not event recognition, export accuracy, or parity with an external engine.

No private scores, transcriptions or derived images are used in these fixtures. No new held-out real-score coverage or PlayScore 2 comparison is established by this increment.
