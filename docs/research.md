# Recognition research contract

## Initial pipeline

1. Render an authorized page or accept a raster image.
2. Locate approximately equally spaced long horizontal lines in groups of five; derive staff coordinates and spacing.
3. Recover the dominant horizontal extent of the five lines, excluding disconnected braces and glyphs; compare adjacent staff-start connectors to propose systems. Retain position and coverage of the candidate connector. If connector evidence is intermediate or the systems have different sizes, mark the page ambiguous.
4. Group successive pages with the same unambiguous system cardinality into tentative document sections; never infer instrument identity or score completeness merely from cardinality.
5. Propose long vertical barline candidates. Coalesce nearby double-bar constituents but preserve raw positions.
6. Search the half-space pitch lattice for filled-head shape matches. Retain the match score and source coordinates.

Current limitations: long-line projection assumes a largely aligned staff with substantial page-width coverage. It misses rotated, short or irregular staves. Crop boundaries may truncate cross-staff symbols or annotations. The prototype is sensitive to resolution and font. Barlines may be confused with stems, and noteheads with other glyphs. The left-connector grouping assumes conventional connected system starts; disconnected orchestral systems, cue staves, through-cutting marks, inconsistent staff counts, title changes without geometry changes and unusual engraving may be ambiguous or misgrouped. Cardinality cannot distinguish consecutive instruments with identical staff counts. No instrument labels or measure continuity are inferred yet. It does not interpret actual pitch or duration. These limitations are not claims of accuracy.

## Proposed predictive decoder

A state tracks staff and clef, key/time signatures, bar position, current voices and rhythmic position, evidence already explained, and alternative interpretations. A replaceable knowledge provider ranks next-event candidates, subject to hard notation constraints and soft musical priors. Candidate-specific visual searches look for noteheads, stems, beams, rests, accidentals, ties and associated signs. Search should preserve alternatives and support backtracking. The resulting evidence graph should be distinct from canonical symbolic notation.

## Evaluation

Use independently verified ground truth, stable input hashes, disjoint tuning / validation / held-out sets, and original synthetic fixtures with exact labels. Compare note pitch, onset, duration, voice, accidental, chord, rest, articulation, structural and complete-measure accuracy, plus time and human correction effort. Compare different engravings of the same passage as a consistency test, not independent generalization evidence. Use the user's established converter as a practical baseline when authorized. Never claim parity before measurement.

Long-term: direct PDF glyph/geometry evidence; multi-staff alignment; constrained decoding with model candidates; synthetic training; independent render-back verification; MusicXML export.
