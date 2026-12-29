# Recognition research contract

## Initial pipeline

1. Render an authorized page or accept a raster image.
2. Locate approximately equally spaced long horizontal lines in groups of five; derive staff coordinates and spacing.
3. Recover the dominant horizontal extent of the five lines, excluding disconnected braces and glyphs; compare adjacent staff-start connectors to propose systems. Retain position and coverage of the candidate connector. If connector evidence is intermediate or the systems have different sizes, mark the page ambiguous.
4. Group successive pages with the same unambiguous system cardinality into tentative document sections; never infer instrument identity or score completeness merely from cardinality.
5. Propose long vertical barline candidates. Coalesce nearby double-bar constituents but preserve raw positions.
6. Locate the first printed symbols in the staff-specific coordinate frame (see below).
7. Search the half-space pitch lattice for filled-head shape matches. Retain the match score and source coordinates.

Current limitations: long-line projection assumes a largely aligned staff with substantial page-width coverage. It misses rotated, short or irregular staves. Crop boundaries may truncate cross-staff symbols or annotations. The prototype is sensitive to resolution and font. Barlines may be confused with stems, and noteheads with other glyphs. The left-connector grouping assumes conventional connected system starts; disconnected orchestral systems, cue staves, through-cutting marks, inconsistent staff counts, title changes without geometry changes and unusual engraving may be ambiguous or misgrouped. Cardinality cannot distinguish consecutive instruments with identical staff counts. No instrument labels or measure continuity are inferred yet. It does not interpret actual pitch or duration. These limitations are not claims of accuracy.

## Initial predictive opening reader

The local reader is independent of the legacy full-staff candidate detector.
It implements a small ordered search, not yet a beam-search decoder:

1. Anchor on the common horizontal span of the staff lines, with the detected staff spacing as unit length.
2. Within about four staff spaces of that anchor, test expected clef hypotheses using shape and position. A G-clef needs upper and lower extensions and a broad central loop; an F-clef needs an upper-staff body and two separated dots at the expected vertical positions. Staff-line masking and a separate upper-staff dot search avoid confounding dynamics with the clef. Ambiguity or absence stops this search instead of guessing an inherited clef.
3. Starting at the observed right edge of the clef, probe the expected header region for stacked 4/4, using digit geometry rather than a score-derived glyph template. Record the observed symbol extent. This deliberately does not solve key signatures or arbitrary meters, or assume a missing signature means a particular key or meter.
4. Predict the next search region from the observed header edge. Search at full notehead scale on the half-space lattice in a bounded window, retain ordered shape hypotheses with their independent stem support, and identify the earliest stem-supported head candidate.
5. Preserve meaningful ink before that candidate as unresolved prefix evidence; it might be a rest, grace note, accidental, annotation or another symbol. No head is promoted to a decoded note or first rhythmic event. An unresolved candidate must be reconsidered as additional symbol classes become supported.

Coordinates are half-open pixel bounding boxes relative to the input page.
The opening reader stores the actual search extent, the clef alternatives, meter
hypothesis, prefix evidence and head hypotheses. The heuristic tests and match
scores are not calibrated probabilities. There is no implicit across-system
inheritance yet: a downstream state must distinguish independently observed,
inherited and unknown clef/key/meter.

### Development evaluation

The synthetic fixtures test two clef geometries, multiple staff scales and
offsets, stacked 4/4, nearby markings, unknown signs, and missing clefs/heads. A separate conflicting-hypothesis decision-policy test verifies that competing clefs stop the downstream search.
A private, authorized printed-score development input (20 pages, 201 staff
openings across individual-part and ensemble layouts) yielded **201/201** clef
candidate labels matching expected staff layout (102 G, 99 F) and **12/12**
expected printed initial 4/4 signatures, with no extra 4/4 candidates on this
input. The first-pass clef coverage was 198/201; three nearby-dynamic cases guided
refinement. This is a tuned development sample, not a held-out accuracy estimate;
the instrument/staff pattern and first-system meter locations are the comparison
reference, not independently annotated complete symbol ground truth.

The local filled-head search returned a stem-supported candidate for 181/201
openings (42 without and 139 with unresolved preceding ink); 20 did not return
one within the searched range. These are counts of candidates, **not first-note
accuracy**. In the source, small grace notes, full-bar rests, ledger positions,
and other markings can cause omissions or ambiguous prefix evidence. A genuine
first-event metric needs independently labelled onset symbols, including rests
and ornaments. No private source, crop, glyph template, reference notes or
transcription is included in this repository.

## Proposed predictive decoder

A state tracks staff and clef, key/time signatures, bar position, current voices and rhythmic position, evidence already explained, and alternative interpretations. A replaceable knowledge provider ranks next-event candidates, subject to hard notation constraints and soft musical priors. Candidate-specific visual searches look for noteheads, stems, beams, rests, accidentals, ties and associated signs. Search should preserve alternatives and support backtracking. The resulting evidence graph should be distinct from canonical symbolic notation.

## Evaluation

Use independently verified ground truth, stable input hashes, disjoint tuning / validation / held-out sets, and original synthetic fixtures with exact labels. Compare note pitch, onset, duration, voice, accidental, chord, rest, articulation, structural and complete-measure accuracy, plus time and human correction effort. Compare different engravings of the same passage as a consistency test, not independent generalization evidence. Use the user's established converter as a practical baseline when authorized. Never claim parity before measurement.

Long-term: direct PDF glyph/geometry evidence; multi-staff alignment; constrained decoding with model candidates; synthetic training; independent render-back verification; MusicXML export.

## Portable recognition core and consumer projections (design direction)

The recognition algorithm and its evidence/notation model should be developed
once, independently of any consumer's UI, PDF renderer or programming
language. The Python research implementation remains the executable reference
while the contract and performance requirements are established; a production
runtime or port is not yet selected.

The proposed boundary is a versioned, deterministic request/result contract:

- Input: authorized page raster(s) or documented digital/PDF geometry, source
  coordinate system and dimensions, optional explicit context, recognition
  options and resource limits. PDF rendering and file access are host adapters.
- Output: source-coordinate evidence, candidate alternatives, document/staff
  and measure identities, exact rational onset/duration, canonical events,
  voice/chord/beam relationships, confidence diagnostics and unresolved regions.
  Recognition evidence, provisional notation, and exported MusicXML remain
  separate. A missing capability or incomplete result must not silently become
  a complete transcription.
- Language-neutral schema and original conformance fixtures with stable expected
  semantic results. Version the contract and dictionary/profiles independently;
  validate compatible inputs and retain original coordinates across transforms.
  Test output equivalence, resource limits, determinism and numeric tolerances
  across runtimes before claiming portability.

Future projections requested by the project owner:

1. .NET/C# NuGet package that exposes typed contract and invocation APIs to
   Smart Musician Studio and other .NET consumers.
2. TypeScript library providing typed request/result APIs usable by web clients,
   including Tango Arranger; do not duplicate recognition heuristics in it.
3. WebAssembly build for portable/local browser execution, with host-controlled
   memory/time bounds and worker-friendly integration where appropriate.

A native or WebAssembly-compatible shared core, native binding, local process,
or service adapter can be evaluated against the common contract. The choice
depends on measured accuracy, CPU/memory, deployment and dependency portability;
do not assume current scientific Python dependencies can be packaged unchanged
for every runtime. These are distribution/architecture requirements, not
implemented packages or a commitment to a specific implementation language.
