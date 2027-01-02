# Native system layout, instrument ownership and reference alignment

The native layout layer separates three concepts that should not be conflated:

- A system spans multiple staves when a narrow left-edge rule connects them.
- A part is a uniquely supported staff group with a centered ordinary-text
  label and, for multiple staves, independent spanning interior bar evidence.
  A shared string-family barline does not override separately centered labels.
- A physical measure interval has an ordinal independent of any engraved
  measure number, pickup convention, or another recognizer's XML numbering.

`margin_labels` extracts and joins native text words from explicitly selected
ordinary embedded font resources. No score-specific instrument dictionary is
needed to group the text. Text-font selection, alias review and reference part
mapping remain caller decisions. Music glyphs, including braces, do not become
part labels. `analyze_native_layout` enumerates bounded possible labeled groups
and accepts only a unique exhaustive tiling; missing labels, conflicts and
unsupported group sizes remain unresolved. Unlabeled one- and two-staff systems
may be anonymous layout candidates, not named instrument identifications.

Bar grids use intersection of independently visible full-height vertical
rules, requiring crossing evidence for multi-staff systems. An isolated
full-height stem is not a new measure; double/thick final rules retain the
individual source IDs. This is a geometric candidate, not an absolute
completeness guarantee: hidden or separately timed staves, missing connectors,
coincident non-bar rules, polymeter, irregular staff layouts and absent native
text may require a separate interpretation. Single-staff bars have weaker
corroboration.

`FrozenPartProfile` transfers reviewed names, abbreviations, part IDs and
staff cardinalities from an anchor system. It refuses incompatible spelling,
order, count or group structure rather than silently shifting the following
parts. `bind_layout` creates the existing explicit physical staff ownership
fence. `inventory_head_ownership` can establish provisional part/measure
identity even with competing staff positions inside the same part; ambiguity
across parts, systems or measures is never resolved by the comparator.

`physical_measure_ordinals` and `align_reference_ordinals` align independently
observed physical intervals to unique reference measure IDs in document order.
Reference pitch and rhythm are never used to find an offset. Equal counts are
necessary but insufficient to prove global alignment; compare printed
system-start numbers and independent structural anchors, especially if
potential split/merged intervals could compensate.

## Reproducible checks and private evidence

Run `PYTHONPATH=src python -m unittest discover -s tests -p test_native_layout.py`.
Original fixtures cover labeled string groups versus multi-staff instruments,
missing names, anonymous systems, double bar edges, isolated stem rejection,
part identity/alias transfer, source-level ambiguity, ordinal alignment and
count/pitch disagreement screening. No private scores are included.

Local authorized score tests:

- Orchestral PDF: 14 systems/pages, 18 staves each, 13 named parts per
  system (including five separately labeled two-staff parts). All 75 physical
  measure intervals agree in count with each of 13 reference XML parts.
  The first page contains seven physical intervals; the next printed system
  begins with measure 7. Subsequent printed numbers agree with the physical
  interval sequence using this one-measure numbering difference. This
  independently supports the previously tested excerpt's alignment.
- Piano PDF: 18 two-staff systems over four pages; 94 physical intervals
  match the sole reference part's measure count. Instrument name is not
  asserted from an anonymous pair.
- Orchestral notehead inventory using four reviewed page-one glyph identities:
  3,742 recognized heads, 3,723 with candidate part and measure, 19 unresolved.
  These numbers describe supported glyph candidates, not recall or precision.
  Across five two-staff parts, 336/375 part-measure notehead counts match the
  reference. On subsequent pages, 310/340 part-measure written diatonic pitch
  multisets match the reference using prior-page calibrated opening clefs.
  Accidentals, onsets, durations, chord structure, grace status and ties are
  not evaluated by that metric.
- The reported cross-instrument reference issue was screened, not proven:
  neither opposite-sign count disagreement nor a matching excess written
  pitch among the destination/reference and missing source memberships
  identified the reported migration in those five parts. Such diagnostics
  may miss migration combined with other errors; coincident pitches can
  cause ambiguous matches. Independently reviewing a piano measure with
  a six-head discrepancy did confirm 13 visible pitched heads versus seven
  reference pitched heads. The source includes a small grace group and
  two stacked open-head chords. The subsequent [native ornaments increment](native-ornaments.md)
  supports reviewed grace and whole-stack interpretation and export; unattended
  ornament recognition remains open.

These are layout and candidate-inventory comparisons against another OMR
export, not proof of complete recognition accuracy. No score excerpt,
reference XML, derived score image, or private input is committed.

## Engraved group bracket endpoints

The experimental `native_group_brackets` reader recognizes positively
reviewed upper and lower tip glyphs only when their physical envelopes
meet a unique vertical bracket shaft and align with actual staff endpoints
at the system opening. The shaft must be outside the staff body, with
bounded width and exact vertical attachment. The reader rejects missing,
competing or misplaced tips and strokes. A bracket can span multiple
separately owned instruments: it does not change established part labels,
staff bindings or voice assignments. Only visible tip glyphs are claimed
in their endpoint staffs' first measure scopes for exact regional replay.
No shaft or other opening ink is silently cleared.
