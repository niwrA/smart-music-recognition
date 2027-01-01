# Smart Music Recognition

An open research project for reliable optical music recognition (OMR) from printed music, aiming for accurate unattended conversion into MusicXML.

The approach is **prediction-driven and evidence-based**: musical knowledge guides where to look and which interpretations to test. Visual evidence remains authoritative; musical plausibility alone must never silently rewrite an unusual score.

## Current status (experimental)

The initial implementation finds five-line staff regions in rendered pages, groups visibly connected staves into systems, proposes contiguous document sections by system size, proposes barlines and filled notehead locations, and reports original image coordinates and template-match scores. A local opening reader now searches the predicted clef region at the staff start, proposes G/F clefs and stacked 4/4, then searches for stem-supported filled heads after the observed header. It retains unresolved prefix ink and later head hypotheses. The CLI does NOT yet determine musical durations, pitches, key signatures, other meters/clefs, accidentals, voices, rests or export MusicXML. It is not a replacement for existing OMR applications yet.

### Experimental library components

The library now also contains independently testable research modules:

- Bounded monophonic measure decoding with separate visual and musical scores, and filled-head/stem/flag evidence.
- Score-local filled-head adaptation using independent prefix consensus and frozen training boundaries.
- A versioned 62-symbol dictionary (1.8) and document-scoped recognition profiles, including unresolved competing identities.
- Generic hollow-head hypotheses and geometric transfer from filled to hollow/whole notehead families. A reviewed hollow exemplar can refine a provisional outline model for subsequent searches.
- Bounded ledger-line recovery over shared inter-staff space, preserving competing staff assignments. Conventional rectangular half/whole rest hypotheses with explicit whole-measure context for duration decoding.
- Conventional quarter, eighth and sixteenth rest hypotheses from parametric shapes, with a shared hook family and competing duration alternatives.
- Experimental sequential measure reader: bounded non-staff ink regions, context-ranked note/rest searches, residual ink checks, explicit unresolved regions and rhythmic backtracking. The caller must confirm measure boundaries and monophonic capacity.
- Bidirectional isolated filled-head stems/flags, mixed one/two beam groups with partial hooks, isolated-note staccato/tenuto/accent, single augmentation dots and sharp/flat/natural hypotheses. A provisional search-experience counter can prioritize previously observed families without omitting competitors.
- Relational arc and conventional triplet candidates, multiple event markings and independent note centres inside wide ink regions. Ordered sharp/flat header hypotheses and clef-relative pitch mapping with explicit key/accidental scope. An event-level comparator accepts authorized, explicitly aligned MusicXML references.

- Recovery of independently supported stemmed hollow heads in wide ink regions, including next to a beam group; unexplained expression ink remains visible.
- Chord-aware exact-rational rhythmic inference with one cursor per supplied voice, bounded backtracking, explicit onset groups and separate image recovery for supported isolated chords. Experimental two-voice recovery from the image proposes alternative near-x onset groups and uses bounded stem-direction priors, then checks exact parallel rhythmic cursors. Isolated quarter/half notes, shared-stem quarter chords and displaced block/short-rest hypotheses. A secondary voice can have provisional partial coverage, anchored to a simultaneous onset in the full voice; unnotated boundary spans are not rests. Independent same-staff primary/secondary beam chains can link specific stems across intervening events in the other voice, constraining their common voice and exact rhythmic succession. Shared-stem chord nodes, including bounded filled-head displaced seconds, can participate in beam chains, and an isolated shared head can retain two opposing stems with independently supported unflagged or beamed durations. Beams spanning rests, general cross-staff voice inference, shared heads within chord stacks, isolated flagged shared heads and arbitrary three-plus-voice notation remain unsupported.
- Experimental direct vector evidence: detect five-line staff lattices and candidate spanning barlines from dark filled rectangles or stroked rules in native PDF coordinates. Optional pdfplumber adapter; explicit staff-pair selection. See [vector evidence](docs/vector-evidence.md).
- Experimental native PDF paint-shape profiles: preserve compound paths and fill rules, compare reviewed shapes in staff-space units on held-out pages, and retain conflicting labels and source provenance. See [native vector shapes](docs/vector-shapes.md).
- Experimental native vector head placement: resolve staff-relative steps with independent ledger-line rules, including bounded wider ledger strokes explained by adjacent displaced whole-note heads, optional explicit clef and boundary mappings, separate stem evidence and partial shared-stem groups. See [vector head placement](docs/vector-notes.md).
- Experimental native vector clef and beam context: reviewed clef placement, candidate diatonic pitches, independently supported full primary and parallel secondary beam links with source provenance. See [vector clef and rhythm context](docs/vector-context-rhythm.md).
- Experimental embedded-PDF glyph evidence: exact document/font-resource/character identity, reviewed labels and size-scoped transfer, reviewed or explicit-Identity TrueType outline bounds and shared staff/stem geometry. See [embedded glyphs](docs/glyph-evidence.md).
- Experimental native glyph relations: conservative flag-to-stem and accidental/dot-to-head attachments, confirmed event intervals, unique complete shared-stem chord-dot matching, evidence-gated displaced whole-head accidental reach, frozen reviewed attachment-anchor adaptation and embedded clef context. See [glyph relations](docs/glyph-relations.md).
- Experimental native note events: combine unique stem/chord groups, pitch and explicit accidentals with bounded flag/beam/dot rhythm alternatives; exact monophonic duration search in explicitly confirmed measures, scoped native rests, ordered key signatures, measure-local accidental state and independently scoped rhythmic-mark coverage. See [native note events](docs/native-events.md).
- Independent fixed-context native export checks for physical bar/staff completeness, exact MusicXML semantic readback and compressed MXL container integrity. See [native score pipeline](docs/native-pipeline.md#independent-native-export-guard).
- Experimental ownership-fenced native score pipeline: regional residual/inventory coverage, automatic provisional staff openings, exact parallel voice decoding within explicit instrument boundaries, strict MusicXML/MXL projection of a resolved declared score matrix, and aligned part-aware reference comparison. See [native score pipeline](docs/native-pipeline.md). The CLI remains a candidate reader, not an unattended converter.
- Experimental native system and part layout: centered instrument label evidence separates multi-staff parts from shared ensemble barlines, reviewed identity aliases transfer across systems, consensus bar grids retain physical measure ordinals, paired engraved group brackets are recognized without merging instruments, and head ownership/pitch inventory comparisons screen reference disagreements. See [native layout](docs/native-layout.md).
- Experimental native whole-head stack and slashed grace-group candidates, reviewed source-exclusive chord grouping and zero-metrical-time grace links, adjacent-stack onset alternatives, explicit parallel voice constraints and MusicXML/MXL grace round-trip. See [native ornaments](docs/native-ornaments.md).
- Experimental native evidence-ranked voice plans: whole-stack accent attachments, opposite-side accents and vertical partition candidates, bounded displaced-chord/parallel alternatives, source-specific stem-role and reviewed measure-continuity priors. See [native voice evidence](docs/native-voice-evidence.md). Ranked readings remain provisional.
- Experimental independent direct-PDF paint inventory and exact regional replay, with source-bound event coverage candidates and conservative text/hairpin annotation candidates. See [native PDF inventory](docs/native-pdf-inventory.md).
- Experimental reviewed hybrid score projection with positive mixed filled/open-slash and pitched source membership, rest-aware bracketed tuplets with exact-duration two-voice candidates, sparse score assembly, cross-part onset evidence, bounded candidate review and explicitly disjoint glyph identity application, exact physical part/staff/bar fences and independent XML/MXL readback. See [native hybrid rhythm and export](docs/native-hybrid.md).
- Experimental bounded multi-staff slash/rest timing with exact source accounting, explicit written-family review, independently checked notation-only MusicXML projection and no fabricated pitch. See [native slash rhythm](docs/native-slash-rhythm.md).
- Experimental reviewed embedded dynamic ligature identities and same-part lane spans; independent rhythmic slash corner-stem placement with no invented pitch or duration. See [engraved dynamics and rhythmic slashes](docs/native-engraved-dynamics-and-slashes.md).
- Experimental exclusive source ownership at cross-part boundaries, with independently confirmed visual replay and separate local musical membership. See [native owned overlap](docs/native-owned-overlap.md).
- Experimental source-complete one/two-voice native polyphonic screening, exact beam continuity, conditional isolated aligned or shared-wide-ledger displaced whole-note chord grouping and simultaneous-onset pitch context. See [native polyphonic screen](docs/native-polyphonic-screen.md).
- Experimental native straight note-to-note connection candidates and exclusive annotation source roles. See [native linear connections](docs/native-linear-connections.md).
- Experimental native octave-line recognition using reviewed start/continuation glyphs, actual dashed strokes and terminal hooks; complete cross-system chains yield separate sounding-pitch candidates, can be exported as reviewed staff-specific MusicXML octave-shift directions, and cannot be clipped by sparse-matrix selection. See [native octave shifts](docs/native-octave-shifts.md).
- Experimental native lyric lane recognition from reviewed earlier-page text geometry and unique note-group alignment; literal tokens and repeated physical separator glyphs remain distinct from rhythmic evidence, with bounded MusicXML/MXL lyric export. See [native lyrics](docs/native-lyrics.md).
- Experimental native filled arc ribbon recognition including bounded long and steep curves and inward head-edge anchors, uniquely anchored same-part note endpoints, replay-confirmed candidate boundary fragments across consecutive systems, and retained tie/slur alternatives; conditional voice and pitch interpretation without automatic playback ties. See [native arcs](docs/native-arcs.md).
- Experimental same-part spanning annotation evidence, including local paired-stroke and extended closed-vector hairpins, joint multi-staff ordinary-rhythm screens and staff-local effective pitch/accidental parity. See [annotation, pitch and parallel staffs](docs/native-annotation-pitch-parallel.md).
- Experimental aligned continuation-header fences and exact regional single-staff ordinary-rhythm screening. See [continuation and rhythm](docs/native-continuation-rhythm.md).
- Experimental residual-led native recognition: independently inventoried source groups, document-local articulation attachment candidates and visual whole-rest claims without inferred duration. See [native residuals](docs/native-residuals.md).
- Experimental page-shared exact replay, automatic physical part/measure and annotation-lane proposals, geometric slash and text-font role candidates, and coverage-aware parity diagnostics. See [native page coverage](docs/native-page-coverage.md).
- Experimental native-pixel capture matching: estimate feasible line-width, blur and contrast combinations from independent calibration regions, then compare competing forward-rendered head shapes without inventing image detail. See [capture-model experiment](docs/capture-model.md).
- Experimental local staff geometry: track five-line observations across overlapping windows, extend well-supported traces using predicted staff height and spacing, and create a reversible staff-local rectified raster. Designed for moderate skew, curvature, varying spacing and paper shadows; not a full perspective correction or symbol recognizer.
- Scoped continuation headers can inherit an earlier explicit meter without inventing a repeated glyph, including systems that start with independently supported hollow notes or rests. An ordered stem-and-bowl geometry channel tests tightly spaced flat signatures without discarding unknown header ink. Grand-staff continuation takes separate caller-established contexts for the two staves. Shared-stem filled chord evidence remains separate from monophonic decoding.
- Automatic explicit-4/4 staff candidate reading with geometric barline boundaries and connected grand-staff boundary corroboration. Independent monophonic staff candidates and separate chord/two-voice recovery traces; a bounded cross-staff primary/secondary full-beam candidate retains a single voice across both staves and can recognize an independent outward-stem quarter/half-note accompaniment on one staff. Unresolved evidence is not silently cleared.
- Three parametric sharp families (compact and two engraved variants), with an optional frozen, reviewed fit profile that searches finer shapes only when generic visual evidence is weak or competing.

These modules are experimental Python APIs, not yet integrated into the CLI's transcription path. They do not establish pitch, duration or complete score accuracy. See [recognition experiments](docs/recognition-experiments.md) for reproduction and limits.

## Run locally

Requires Python 3.10+ and, for PDF input, Poppler's `pdftoppm` on your PATH.

```sh
python -m venv .venv
# Activate the virtual environment appropriate for your OS.
pip install -e .
smr path/to/authorized-score.pdf output --dpi 240
smr path/to/authorized-page.png output --skip-staff-spaces 6
smr path/to/authorized-scan.png geometry-output --trace-staff-geometry --normalized-spacing 12
python -m unittest discover -s tests -v
```

The output contains a JSON manifest (schema version 3) and staff images cropped from the input. Page layouts retain visual connector evidence, staff spans and tentative system membership; document section candidates group adjacent pages with matching system sizes. These are geometric candidates, not verified instrument identities or complete score boundaries. Uncertain connections and mixed system sizes are reported explicitly. Each staff record includes an automatic `opening` result, independent of the legacy raw-head search hint `--skip-staff-spaces`. The opening reader searches locally using observed staff spacing and clef/meter bounds, without a manually supplied header offset. All labels remain hypotheses, not a verified interpretation. A first filled head is not necessarily the first musical event; ambiguous/missing clefs stop the opening search, and unresolved preceding ink is reported rather than silently skipped.

See [local staff geometry](docs/staff-geometry.md). The optional geometry mode writes a separate staff-geometry v1 manifest with original line observations and rectified staff-local raster coordinates, plus reversible mapping parameters. It does not run the clean-page opening reader or merge adjacent staves into systems. Upsampling cannot recover missing source detail.

## Research goals

- Recover digital PDF evidence without unnecessarily rasterizing it where extraction is authorized.
- Predict possible next events from an explicit state: clef, meter, rhythmic position, voices and preceding evidence.
- Search for the shapes and relationships predicted by each hypothesis, retain alternatives, and reconsider earlier decisions.
- Improve staff-relative coordinate transforms for perspective-distorted scans and photos, and integrate the experimental local geometry reader with the recognition pipeline.
- Align evidence across parts and systems, distinguish notation constraints from genre priors, and keep source provenance.
- Evaluate against independent, verified reference transcriptions and established converters, with held-out data and per-symbol metrics. See [validation plan](docs/validation-plan.md). The polyphonic comparator accepts explicitly mapped MusicXML voice labels, exact onsets and durations, staff-specific heads, chords and rests.
- Provide interchangeable recognition and musical-knowledge components for other applications; support local CPU inference first. Design a versioned, language-neutral recognition contract with future .NET/NuGet, TypeScript and WebAssembly projections (not yet implemented).

See [architecture and evaluation notes](docs/research.md). Development planning is managed separately in Capability Studio; there is no portable workspace or task-board folder in this repository.

## Data policy and contribution

Only original synthetic fixtures and material explicitly authorized for public redistribution may be committed. Keep private evaluation inputs, purchased scores, derived crops and reference transcriptions outside Git. Rights to train a model and rights to redistribute its training samples are separate considerations.

Dependencies and model weights must have reviewed, compatible licenses before public distribution. Contributions should include independently verifiable test cases and report actual versus expected outcomes, including known failures.

Licensed under Apache-2.0.

The independent native export guard rejects physical staffs claimed by multiple owners, including different parts, before XML readback. The experimental `paired_adjudication` helper scores explicitly aligned, independently reviewed part-measure events against two recognition outputs, counting both-correct, each-only-correct, neither-correct, and unmatched extras separately. Unknown pitches never match, and duplicate events preserve multiplicity. This is exact semantic comparison, not automatic alignment, visual adjudication, or proof of full-score parity. Original synthetic tests exercise staff ownership, voice, chord, rest and unresolved-pitch cases.

Residual scheduling prioritizes distinct wholly unexplained paint operations before regional incidences; partially accounted operations remain explicit overlap-review candidates, not automatically owned symbols. The independent fixed-context MusicXML guard now rejects unresolved source membership, duplicate source members, undeclared voices and orphaned grace anchors before projection can omit them. These are conservative scheduling and export checks, not new recognition coverage.

Residual collection now rejects duplicate atomic member identities or aliases between distinct paint operations, even when the operations occur in separate regions or one is already accounted for. Opaque operations with no member identities remain distinct unresolved sources. The fixed-context native export readback checks the generated element order, cardinality and supported attributes before comparing notes and cursor timing; duplicate durations/voices, unmodelled transposition and playback-affecting note or grace attributes cannot silently pass. This strict generated subset is not a general MusicXML schema validator or an import/playback test.

Native scope replay now requires independent, unique regional inventories and complete requested-scope coverage before excluding cross-part or cross-measure ownership conflicts. Disjoint groups cannot alias the same part ID or reverse physical staff numbering. The bounded polyphonic tuplet search rejects a numeral reused as any chord head, rest, accidental, flag or dot, and bracket paint reused as a beam; these hypotheses remain unresolved rather than becoming timed candidates. Fixed-context export checks page-local head/rest exclusivity across the whole score, not only within one measure. These synthetic regressions strengthen source and grammar integrity; no new real-score coverage or PlayScore parity is established.

The provisional native timing consensus can distinguish bounded single-staff rhythmic alternatives using independently reviewed peer-part attack clocks before pitch decoding. It requires exclusive physical ownership, exact measure capacity and positive contradictions of every competing path; missing or conflicting evidence preserves uncertainty. This diagnostic preference is not an export eligibility decision. Mixed-value tuplet readback additionally checks the generated MusicXML note and time-modification structure, including rest membership and notation attributes.
