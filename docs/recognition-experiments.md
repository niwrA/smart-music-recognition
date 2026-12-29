# Predictive and adaptive recognition experiments

These are independently testable library APIs. They do not alter the CLI
manifest or imply a complete PDF-to-MusicXML conversion.

## Context and visual hypotheses

- `measure_evidence.py` proposes evidence from filled heads and nearby stem
  and flag shapes. `predictive.py` explores alternative monophonic paths
  within a caller-confirmed measure capacity. Musical plausibility must not
  override strong visual contradictions; missing events remain unresolved.
- `adaptive.py` and `auto_seed.py` search a local prefix for independent
  agreeing filled-head examples, then freeze the training region. The
  adaptive result supplements the generic detector. Ambiguous consensus
  abstains; no self-training from later inference.
- `symbol_dictionary.py` defines a vocabulary (version 1.6, 43 symbol
  types) and actual detector maturity. `recognition_profile.py` keeps
  typed, source-region evidence in a document/engraving/size scope.
  Encountering a candidate is not the same as verification or learning a
  usable template. `profile_reader.py` requests adaptation only when useful.
- `hollow_heads.py` uses generic ring, white interior and stem evidence.
  `head_family.py` instead fits outer ellipse proportions and tilt to
  distinct filled-head observations; it predicts independently variable inner
  geometry. Whole heads have a related but distinct geometry. Staff and likely
  ledger rows are marked unobservable rather than replaced with invented ink.
  A reviewed hollow example can fit a provisional model with angular radial
  thickness. Three agreeing examples support consensus, not verification.
- `head_reader.py` exposes bounded head search and an adapter that records
  geometric family evidence in the recognition profile. The predicted bounding
  box is not a measured contour. Stemless candidates retain alternatives.

The scope and independent training/evaluation regions are caller
responsibilities. The current detector works with printed raster imagery
and a limited half-space lattice. It is not a font/engraver identification
system. It can still miss notes far above or below staff crop boundaries, especially
in grand-staff notation. Broader symbol coverage, voice assignment, full rhythmic
decoding and MusicXML export still require implementation.
The monophonic measure decoder must not be used to force polyphonic material
into one voice.

## Reproduction on original generated fixtures

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
PYTHONPATH=src python tests/evaluate_predictive.py
PYTHONPATH=src python tests/evaluate_adaptive.py
PYTHONPATH=src python tests/evaluate_auto_seed.py
PYTHONPATH=src python tests/evaluate_mixed_shapes.py
```

152 regression tests passed on the development machine before publication of this
experiment, including the original project tests. Tests cover multiple
geometric staff sizes, conflicting hypotheses, abstention, evidence scope,
independent training and test regions, and reviewed exemplar calibration.
These are synthetic regression checks, not independent score accuracy
or parity with commercial tools. Private development score inputs, reference
transcriptions, images, learned source geometry and source-specific scripts
are deliberately excluded.

## Research inspiration

- Epshtein, Ofek and Wexler (2010), [Detecting Text in Natural Scenes with
  Stroke Width Transform](https://www.microsoft.com/en-us/research/publication/detecting-text-in-natural-scenes-with-stroke-width-transform/).
  Inspires local stroke width analysis; the current method is not SWT.
- [Alicia Fornés, master's thesis, chapter 4](https://pages.cvc.uab.es/afornes/publi/AFornes_Master.pdf#page=80).
  Discusses hollow-to-filled contour reconstruction and contextual reasoning.
- [Shatri and Fazekas, Optical Music Recognition review](https://qmro.qmul.ac.uk/xmlui/bitstream/handle/123456789/67582/Shatri%20Optical%20Music%20Recognition%202020%20Accepted.pdf).
  Motivates treating line interference explicitly rather than assuming
  removed staff lines leave an undamaged glyph.

## Shared staff gaps and block-rest family

- `ledger_search.py`: a bounded extension can search through the neighboring
  staff gap but not enter the adjacent five-line body. It checks each required
  ledger level, retaining line coverage and lateral support. Competing staff
  or staff-step hypotheses are grouped, never silently resolved by proximity.
  Conventional searches remain unchanged. The extension covers hollow heads,
  not all outside-staff symbols. Caller supplies neighboring staves and
  requested horizontal intervals.
- `block_rests.py`: shared rectangular geometry, observed above/below the
  middle/second-from-top staff line in conventional single-voice placement.
  Checks connected rectangular ink, contiguous edges and free-side whitespace.
  The candidate's visible geometry is recorded separately from duration.
  A whole-rest-shaped glyph may represent a measure of different duration;
  the decoder adapter offers that reading only with explicitly supplied
  measure capacity and a separately established whole-bar rest context.
  Shifted voice rests, other rest types, dotted rests, and multi-measure rest
  bars are outside scope. The decoder adapter uses eighth-note units; the
  caller groups competing event observations and confirms monophonic capacity.

Original fixtures cover a high ledger note across a geometric midpoint,
missing ledger-chain evidence, competing ownership, and both block-rest shapes
at three staff sizes. Further tests verify whole-measure semantics and
profile recording. No end-to-end automatic measure recognition is claimed.

## Short-rest family

The bounded conventional-position detector tests an original angular quarter-rest
model and a shared diagonal-stem model with one or two curved hooks for eighth
and sixteenth rests. A small bank of width, height and stroke variants is matched
against observable ink; extended staff-line rows are excluded from evidence.
Both expected foreground support and the proportion of explained local ink are
required. Competing symbol identities remain available; the decoder adapter
requires overlapping source boxes before treating them as one event. Profile
observations record predicted bounds, not measured glyph geometry. Scores are
heuristics rather than probabilities. The detector assumes conventional central
rest placement; overlapping voices, dots and more hooks are not yet handled.

Independent original geometric fixtures at three staff sizes exercise the
three rest types, negative controls, bounded search, profile recording and
duration alternatives. This is not a measured real-score accuracy result.

## Future: staff-relative scan and photo distortion

The prediction model should not assume straight, equally spaced horizontal
staff lines. Track the five line trajectories jointly as functions of position,
estimate local spacing, tangent and confidence, and interpolate staff-relative
vertical coordinates between adjacent lines. A local coordinate map can also
account for horizontal scale, shear and rotation when there is sufficient
evidence. For page-wide perspective, use a global mapping first; for curved
paper or local deformation, refine using staff trajectories. Staff lines are
a strong vertical reference but do not alone identify arbitrary horizontal warp.

Two equivalent strategies are worth testing: normalize only the candidate
patch into staff coordinates, or warp the predicted symbol into source
coordinates and test it directly. Keep transform evidence and its uncertainty
separate from symbol and musical evidence. Preserve original pixel coordinates
and inverse mappings for audit; avoid silent geometric corrections in
low-confidence regions. Use the same recognition profile in normalized
coordinates, with tests for known synthetic rotation, anisotropic scale,
perspective and smooth curvature, plus independent authorized scanned pages.
Compare recognition with and without correction before adopting it.

Current detectors assume approximately horizontal staffs; this is a design
direction, not implemented distortion support.

## Sequential context-guided measure reader

`measure_reader.read_measure` combines the generic visual modules on an explicit
single-staff, single-voice interval and confirmed measure capacity (in eighth-note
units). It identifies bounded non-staff ink regions in reading order. At each
region, exact remaining capacities from all feasible non-skipped prefix
interpretations determine which detector families are examined first.
It retains each family's source evidence and all distinct supported rhythmic
alternatives, and runs the existing bounded decoder over the combined lattice.
An exhausted rhythm frontier does not stop the search: extra or contradictory
visual evidence remains visible in the trace.

This is a deliberately conservative integration step. All four detector families
are still evaluated per isolated region, so reordered search is not yet a speedup.
Regions containing several distinct centres or note steps, connected wide ink,
or unsupported filled-head evidence are not silently reduced to a single event.
A coarse outside-envelope ink check can flag unrecognized markings at the same
horizontal position; it is not glyph-level segmentation and can miss marks
inside envelopes. Staff-line rows and ink outside the observation band are not
evaluated. The result retains both the decoder status and the stricter image
evidence status. A mathematically full measure is not necessarily a correct
reading. Whole-bar silence requires explicit caller context and visible evidence.

Original fixtures cover mixed filled/hollow notes and rests, different scales,
fractional rhythmic capacity, weak-flag reconsideration, explicit whole-bar
semantics, unknown ink, extra events and connected regions. Stemless open heads
retain whole and half possibilities. The initial reader did not support
beams, down-stem filled notes, dotted rhythm, articulations or accidentals.
Those have limited subsequent extensions below. No automatic measure boundaries,
chords or voice assignment are established; the reader is not wired into the CLI.

## Bidirectional stems, uniform beams and event-relative marks

- Stem search is shared in head-to-tip coordinates, with the conventional
  stem side and flag region mapped back into original pixels. Ambiguous
  multiple stems are unresolved. Only isolated quarter/eighth duration
  alternatives are modeled; multiple flags are not yet classified.
- Continuous one/two beam groups are recognized by independently supported
  same-direction stems and thick connected stripes spanning each adjacent
  pair, not by black pixels at the expected rhythm alone. The reader proposes
  one duration per supported head and checks residual group ink. It only
  currently tests wide connected regions; partial/mixed beams, grace notes,
  cross-staff groups and markings in beam groups remain unsupported.
- Isolated-note marks are searched in non-staff ink outside note support
  envelopes. Staccato/tenuto/accent candidates depend on shape and relative
  position. The dot to the right of a note uses predicted staff position
  and modifies duration by the exact factor 3/2. Single dots only; dotted
  rests, multi-dotted notes, and crowded/shared marks are not covered.
- Sharp/flat/natural models are original geometry, compared in a bounded
  left-of-head region, excluding unobservable staff rows. Both visible model
  support and explained ink are required. Ambiguous matches remain unresolved.
  A strongly supported preceding accidental can explain a competing stemless
  hollow-head fragment, retained separately in the source evidence trace.
  No key-signature interpretation or double accidentals are established.
- The measure reader now returns a provisional family search-experience
  counter, which the caller may reuse in the same engraving context.
  Rhythmic feasibility ranks families first; previous uniquely supported
  local family observations break ties. This is not a calibrated probability
  or a style prior. No alternative family is skipped and no change is made to
  musical scores; no speedup is claimed. The mark search does avoid expensive
  accidental templates where there is no relevant residual ink.
- The reader defaults to 32 decoder paths per rhythmic position instead of 12
  (overrideable), reducing premature pruning in short measures.

The regression suite includes original tests at multiple staff sizes and in
both stem directions, disconnected beam rejection, unknown/dotted mark
position, accidental versus hollow-lobe competition and unchanged semantic
hypotheses under different family search ordering. These experiments do not
establish score-wide accuracy. Next: improve connected-group and marker
coverage, label independent authorized real-score references, then automatic
measure boundaries, pitch/voice assignment and MusicXML export.


## Relational recognition, pitch context and aligned evaluation

- The beam model now tests each secondary connection independently of the
  continuous primary beam. A full link attaches to both stems; a partial
  hook must be attached to a particular stem and have bounded extent.
  Record per-stem beam counts and each secondary edge. A single group may
  contain eighth and sixteenth events. Third/staggered/mixed-voice and
  cross-staff beams remain outside scope.
- `relations.py` predicts a thin curved path between independently observed
  notehead anchors. It searches only bounded neighboring anchors and requires
  visible foreground/empty-space support across the path. Equal-step
  adjacent notes yield competing tie/slur identities; unequal steps offer
  slur only. No sustained note or pitch is invented. Same staff step does
  not itself establish equal sounding pitch. Connection alternatives remain
  unresolved in measure status, not silently emitted as a tie.
- Conventional triplet detection requires a visible original-model digit
  three and a predicted group bracket or an independently supported matching
  beam. A bare digit is insufficient. Exactly three associated note
  observations are transformed by 2/3 using rational durations. Other ratios,
  nested or cross-bar tuplets and tied-note duration merging are not modeled.
- Wide projection regions can preserve independently supported distinct note
  centres even when no beam or arc is found. Group and mark envelopes are
  checked jointly against remaining ink. Per-head mark neighborhoods overlap
  so a nearby accidental is not cut at a midpoint; competing ownership
  is unresolved. Existing note envelope masking is relaxed for a neighboring
  accidental search when the previous note's flag envelope overlaps it.
  The original source image is unchanged. Marking coverage remains partial.
- `pitch_context.py` maps integer staff steps to spelled pitches using
  supported G/F clefs. Explicit measure accidentals override a supplied key
  signature. Unknown written alteration stays unknown; a blank bounded
  signature region is only a candidate, not an asserted key or tonality.
  Ordered sharps/flats are tested against both shape and pitch-class
  sequence. The header reader recognizes a supported sequence before a
  printed stacked 4/4; inherited signatures, clef changes, cancellations,
  and other meters still need contextual integration. Caller supplies
  confirmed contexts for pitch interpretation. Cross-bar ties and
  transposing instrument semantics are not implemented.
- `evaluation.py` reads an explicitly aligned, caller-authorized
  score-partwise MusicXML measure and staff/voice stream. A deterministic
  sequence alignment counts exact event matches, spelled pitch (including
  rest identity), duration, substitutions, insertions, deletions, and
  unknown pitches. It does not retrieve music or automatically choose
  reference alignments. Chords/grace notes and ambiguous streams are rejected.
  The comparator excludes articulation, tie/slur identity, polyphony and
  source positioning; exact event matches do not establish full notation
  accuracy. Independently labeled references must remain separate from
  development/tuning inputs. Private score data and audit scripts are not
  committed.

All new fixtures are original geometric examples. Relation and pitch
modules remain bounded experimental APIs, not a fully automatic
PDF-to-MusicXML pipeline.


## Sharp morphology and reviewed fit refinement

Sharp crossbar thickness, tilt and separation are independent of vertical
stroke lengths and stagger. The generic bank tests compact, engraved and
lighter engraved families against both observed ink and available white
space, using the same acceptance thresholds as the previous matcher.
It retains flat and natural competitors. A winning mark records the
original model family, normalized fit parameters and search channel;
these parameters are model fits, not physical measurements or calibrated
probabilities.

`sharp_profile.py` supports a separate optional reviewed-fit consensus.
Three distinct source regions with externally reviewed agreeing fits
from one engraving scope and a frozen source boundary are required.
The learner abstains on duplicates, inconsistent parameters or training
regions beyond that boundary. The reader may search a narrow refinement
grid only on later regions of the same scope and comparable staff size,
and only after weak or competing generic evidence. Generic competitors
and the existing ink thresholds remain in force. Profile evidence does
not supply missing ink or alter pitch rules.

Original tests cover compact and heavier crossbars, multiple scales,
competing marks, frozen scope, review-region identity, improvement of a
weak match on a separate synthetic image, and a blank negative control.
The profile is explicitly opt-in: automatic reliable review, persistence
and transfer between scoring applications remain future research.


## Recovery of independent hollow evidence

A projected ink window is a search region, not a semantic object. A
stem-supported hollow candidate can survive a wide window containing an
unknown expression or connector, provided no separate competing filled-head
candidate is unexplained. The remaining ink still blocks clean status.

A validated beam group can account for only part of a wide window. If its
support envelope leaves material residual ink, the reader searches for
independently validated stemmed rings beyond the beam extent. Recovered
centres must be horizontally separated from the beam and each other.
The beam-derived observations and their durations are preserved; an unrelated
hollow observation cannot be interpreted as part of a beam triplet.

The decoder's evidence threshold does not change. For an already accepted
hollow ring with independently verified stem support, the heuristic utility
is the maximum of the original ring utility and an 80/20 combination of
ring utility and the conservative stem support floor (0.78). Stem support
cannot create a hollow candidate or substitute for ring evidence. These
utilities are not probabilities; this weighting needs wider validation.

Original fixtures cover unknown wide expression ink, a beam adjacent to
an independent hollow event, an unknown stroke with no missing event, and
a thinner ring with separately verified stem support. Rhythmic capacity
does not invent a missing event, and residual ink is still reported.


## Automatic explicit-header staff candidates and grand-staff pairing

`staff_reader.py` combines unique treble/bass and ordered key candidates
with explicit stacked 4/4 and full-height barline geometry. It searches
the intervals between candidate boundaries, retaining unexplained strokes
and trailing unbounded regions. A tall vertical stroke with substantial
continuation outside the staff is ambiguous rather than an automatic split.
Pickups, repeats, mid-staff key/meter/clef changes, other meters and
complete logical score identity are not implemented here. Scoped continuation
headers are described below.

For two connected staves, independently detected matching boundary
coordinates and visible continuous ink across their gap corroborate extended
barlines. Missing, mismatched and unconnected boundaries remain unresolved.
The two rhythmic decodings are independent: equal x positions do not prove
equal onsets. Chords, cross-staff beams, same-staff concurrent voices and
pedal notation require a different semantic layer. A paired candidate is not
a claim that the instrument is piano or that all voices have been recognized.

Run the original reproducible benchmark:

```sh
PYTHONPATH=src:tests python tests/evaluate_staff_reader.py
```

On the development machine, the deterministic benchmark generated eight
single staves (176 events, 48 intervals) and four two-staff systems
(176 events, 48 staff intervals). All 352 pitch-duration events and all
96 boundary positions matched the generator's truth; no insertions or
deletions; four paired candidates. The fixture families are deliberately
limited to supported visual notation (explicit 4/4 in every header, blank
key, quarter and half notes and one voice per staff). They use separate
seeds but share geometry with development fixtures. These numbers measure
integration, not real-score accuracy. Negative tests separately check
missing meter, mismatched or disconnected boundaries, chords and overlapping
voices; an independent rhythm case tests different event counts per staff.

### Piano research direction

Retain visual heads, shared stems, beam links and staff-relative coordinates
as an evidence graph before assigning musical identity. A musical state
should support a set of concurrent voices, each with its own exact rhythmic
cursor, and chord events sharing a cursor position. Assign pitches from the
appropriate clef/staff while keeping cross-staff alternatives. The relation
between a staff's graphic placement and logical voice is not one-to-one.
Use synchronized barline boundaries and voice capacity as constraints,
not a reason to synthesize missing notes. Evaluate onset, spelled pitch,
duration, chord membership and voice assignment separately; permit voice
label permutations when comparing equivalent voice identities.


## Scoped continuation headers and shared-stem chords

`continuation.py` retains the source identity of the last explicitly
recognized supported meter, under a caller-established logical-staff scope.
A fresh explicit header takes precedence. With no repeated meter the new
staff must have a supported visible clef and stem-supported first filled head,
and the preceding signature must match the earlier key. A zero-fifths
candidate permits only small horizontal non-key fragments near that head;
their boxes remain recorded and all their pixels stay in the measure window.
Unknown tall shapes, conflicting signatures and mismatched scopes abstain.
An inherited meter is semantic provenance, not fabricated image coordinates.
`read_staff_sequence` propagates only through complete staff candidates;
an unresolved staff breaks continuation. Part identity across page/system
boundaries remains an upstream problem. Openings with only rests, hollow
or grace notes and non-4/4 meter require further work.

`chords.py` groups independently scored filled heads at approximately the
same horizontal position, checks distinct staff steps, a conventional
unflagged outer stem and an almost continuous shared stem across all heads.
It retains each original head, stem tip/coverage and supporting boxes as a
common quarter-duration hypothesis. An independently supported opposing
stem beyond the outermost head prevents a chord proposal. This narrow
baseline handles same-side filled heads separated by thirds or wider;
seconds, flags/beams, hollow chords, accidentals and cross-staff voice
assignment remain unsupported. The staff reader searches for these chord
candidates after unresolved monophonic measures, preserves the evidence
separately, and does not flatten the chord into successive events or clear
the unresolved status. Candidate stem coverage is not a probability.
Original regression fixtures cover both stem directions, three scales,
two and three heads, opposing stems, disconnected heads, flagged stems,
single-note controls and preservation in the staff evidence trace. 


## Chord-aware rhythmic model and parallel voice cursors

`voice_model.py` introduces independent head coordinates (staff, staff step,
optional explicitly recognized accidental), chord/rest/note hypotheses,
and exact rational voice cursors. A chord has one duration independent
of its head count. The caller supplies the number and capacities of voices
and the candidate onset columns. A column constrains simultaneous
observations to the same exact onset; different columns must advance time.
The decoder never infers an onset from a numeric x-distance, invents a
rest, or pads a voice to its capacity. Optional eligible-voice constraints
are distinct from visual utility and soft priors.

The search considers alternative durations, assignments and unresolved
observations. It retains separate cursor states, visual and prior utility,
and source observation identities. Per-position beams, a global memory
bound and per-column branching cap limit computation. Truncation remains
explicit even if a complete candidate survives. Voice-label permutations
can be ambiguous; the model does not yet infer voice count, derive onset
columns from engraving, resolve cross-voice accidentals or export MusicXML.

`chord_measure.py` adapts supported isolated shared-stem chord windows from
the existing image trace into single-voice chord events. It only replaces
unresolved windows whose supported and unsupported filled-head centers
agree with the chord candidate; it retains all other unexplained ink and
does not consume competing marked events. It records individual staff
steps, one duration and a separate residual-ink status. Chord accidentals
and articulations remain unread. Staff measures retain this candidate
alongside the original monophonic trace; the monophonic staff status is
not silently upgraded.

Reproduce the deterministic semantic benchmark:

```sh
PYTHONPATH=src:tests python tests/evaluate_voice_model.py
```

The generated test covers 72 measures (24 one-voice, 48 two-voice),
494 events including 193 chords and 696 noteheads. Every measure provides
one higher-scoring incorrect duration alternative. With supplied onset
groups and eligible voices, the strongest interpretation matches all
494 events (voice, onset, duration, head identities); 71 complete
candidates and one candidate flagged for search truncation. No inserted
or deleted events. This tests semantic constraints and adapters, not
real-score visual recognition or automatic voice assignment. All music-like
fixtures are original notation exercises. No private source score data
or source-specific references are included.


## Two-voice onset grouping from notation

`voice_assignment.py` proposes independently stem-supported filled and hollow
heads, and shared-stem quarter chords. The initial grammar is limited to
unflagged quarter/half notes and quarter chords. The image must contain
opposing stems within .75 staff spaces before attempting two cursors.
The conventional upward-stem/upper-voice association is a bounded utility
prior, not an eligibility rule. Both voice assignments are evaluated.
Head/ring evidence and continuous stem support remain independently
inspectable; unexplained foreground ink blocks a clean result.

Distinct x-positions within .75 staff spaces generate competing merged and
separate onset columns (at most 32 layouts); an exact same-x group is a
candidate column, not proof of simultaneity. Exact rational voice cursors
determine feasible onsets, not proportional horizontal spacing. Competing
groupings and search truncation remain visible. There is no inferred rest
or automatic padding. The original model assumes exactly two full voices
with supplied equal capacities. The following experiment extends this with
rests and anchored partial coverage. Independent flags, overlapping/unison heads, cross-staff notes and arbitrary
crowded scores remain unsupported. The later directed-beam experiment extends
this with bounded primary/secondary beam chains. Stem direction is not a general voice identity
classifier. The staff reader triggers this additional recovery only when
the monophonic and isolated-chord readings fail and preserves the original
unresolved status alongside the parallel candidate. No MusicXML export is
implied.

Reproduce the original generated visual stress matrix:

```sh
PYTHONPATH=src:tests python tests/evaluate_voice_assignment.py
```

The matrix varies scale, horizontal displacement, pitch positions and
which voice has half notes. This is a geometric development benchmark
sharing fixture construction with the regression tests, not a held-out
font, scan, real-score or commercial converter comparison.

Result: 54 generated measures, 324/324 exact events (voice, onset,
duration and staff step), all 54 complete candidates, no failures or extra
events. The test matrix has only isolated quarter and half notes. The
decoder also accepts shared-stem quarter chord hypotheses, but the
matrix does not establish their visual recognition accuracy. The
negative controls in the regression suite retain unexplained ink and
abstain when no second voice is supported.

## Displaced rests and anchored partial voice coverage

The displaced-rest search is triggered by residual foreground ink outside
independently supported note/stem/chord envelopes. It checks the original
image, not an image manufactured by masking notes. Rectangular rest
attachments may occur at any of the five staff lines, and the original
short-rest family searches centres at half-space offsets within two staff
spaces of the middle line. Default monophonic detectors retain their
conventional placement bounds. Rest candidates intersecting note support
boxes are not independently consumed; overlapping rest proposals become
exclusive alternatives, with the strongest region preserved for residual
checks. More complex collisions and ledger-line rests remain unsupported.
Displacement supplies a bounded soft voice preference, while centrally
placed rests carry no directional preference. Whole/half/quarter/eighth/
sixteenth duration hypotheses are retained; only quarter and half rests
are measured in the visual matrix below. Opposing simultaneous note stems
are still required as separate evidence of two voices.

When no full-coverage interpretation accounts for every supported glyph,
the decoder can compare partial coverage in either voice. One voice
must still cover the whole measure, with the other voice's first event
anchored to a supported simultaneous onset. The secondary voice advances
contiguously; no internal gaps or invented rests are allowed. The
result distinguishes `partial-voice-candidate` and stores explicit
`UnnotatedBoundary` intervals, not a claim that the missing time is silent
or that engraving actually omits rests. Full-coverage interpretations
are retained as alternatives. Unexplained ink, candidate ambiguity, and
search truncation still limit acceptance. This is not arbitrary voice
entry, mid-measure reactivation or automatic voice-count inference.

Reproduce the generated visual stress matrix:

```sh
PYTHONPATH=src:tests python tests/evaluate_parallel_rests.py
```

The matrix varies scale, horizontal displacement, upper/lower rest
placement and leading/trailing partial coverage. Fixtures are original,
share geometry with development tests and are not held-out real music.

Result: 63 generated measures, 396/396 exact voice/onset/duration/staff-step
(or rest) events, zero extra events. All 36 explicit-rest measures were
complete candidates and all 27 partial-coverage measures were separately
labelled partial voice candidates. No failed matrix cases. Negative
controls reject an unanchored entry and an unexplained internal gap;
both possible primary voice roles and source observation orders are
covered by semantic tests. No real-score accuracy or PlayScore 2 parity
is established by this matrix.

## Independent directed beam chains in simultaneous voices

The existing monophonic beam validator can now accept a proposed chain
of specific independently supported stems. Candidate single-head stems
are grouped by direction only for the local connectivity search; nearby
heads in the opposite direction do not belong to a beam by proximity.
Each adjacent pair must have continuous, thick primary beam ink, with
independent tests for secondary links or hooks and a separating gap.
A failed link breaks the chain, and the complete chain must revalidate.
Tie-breaking between equally supported band offsets prefers the nominal
centre of the beam family rather than its outermost tested offset.

Each accepted beam member keeps its own duration, source coordinates, and
beam-group identity. The decoder requires consecutive members of a
physically validated group to remain in the same voice and to advance its
exact cursor without an internal gap. Voices themselves remain inferred:
direction is a bounded prior, not a hard voice label. Chord heads are not
treated as independent beamed notes. Support geometry is retained on the
group, not counted as independent evidence at every member.

For those measures, an all-evidence rhythmic prefix search can reject
split/merge configurations that cannot assign every observed event.
Infeasible prefixes are pruned only after an untruncated search; a complete
all-evidence path is preferred to dropping the observed notation.
When no such full-coverage path is found, the existing bounded
unresolved/partial-voice search is available. Search truncation is
reported rather than silently interpreted as certainty. This avoids
enumerating all 256 split/merge combinations for eight displaced
simultaneous pairs. It is not a general unbounded parser.

At larger raster sizes, the narrow space between double beams can mimic
a hollow notehead. A weak candidate without an enclosed hole can be
explained by an already validated beam only if its apparent stem agrees
with that group's stem position and all ink inside the candidate box
lies within that group's support geometry. The original candidate and
explaining group are retained in `explained_artifacts`; unexplained
ink or stronger ring evidence is not discarded.

The supported experiment covers same-staff one/two beam groups, including
mixed eighth and sixteenth durations, overlapping an independent
quarter/half-note or beamed voice. Beamed chords, isolated flags in this
polyphonic adapter, beam-over-rest groups, three-beam groups, cross-staff
beams, opposing-direction stems within the same beam, and arbitrary
crowded notation remain outside the supported grammar.

Reproduce the original generated development matrix:

```sh
PYTHONPATH=src:tests python tests/evaluate_parallel_beams.py
```

The matrix varies scale, horizontal displacement, placement of the fast
voice and rhythm in both voices. These original geometric exercises
share fixture construction with the regression tests; they are not a
held-out real-score or commercial converter benchmark.

Result: 72 generated measures, 936/936 exact voice/onset/duration/staff-step
events, zero extra events and 72 complete candidates. Twenty-four weak
non-enclosed ring proposals were explained by verified beam ink; their
original evidence remains available. Negative controls reject broken
links, voice switching within a beam group and time gaps between members.
No real-score or commercial converter accuracy is established.


## Beamed chord nodes and isolated shared heads

The earlier isolated-quarter chord detector remains available. The parallel
reader now uses a duration-neutral shared-stem relationship: same-side
filled heads separated by thirds or wider must independently match the
continuous stroke from an anchored stem tip to the farthest head.
The chord need not own every note at its x-position. Competing overlapping
ownership is retained as unresolved; an apparent opposite stem on an
inner head can be explained by another disjoint, independently supported
stack, rather than automatically discarding both chords.

One chord stem is one graph node, regardless of head count. The directed
beam validator assigns duration only after the actual primary/secondary
links are supported. Each emitted chord event retains its complete
head set, one duration and beam identity; its source observation ID
includes the anchor position and direction so independent same-onset
chords never collide. Unsupported flagged chords and failed beam chains
remain unresolved. The standalone monophonic chord adapter is unchanged.

The initial narrow shared-head case supported: an isolated head in a column
with two opposite, independently continuous unflagged stems on distinct
sides of that same head. A separate event is proposed for each stem,
while the physical head support is owned once. Exact onset grouping
requires two distinct voices. At that checkpoint, competing nearby heads, flagged/beamed
shared heads, displaced seconds and overlapping ownership remained
unsupported; no general multi-voice identity or chord-second recognition
is claimed. Filled-head shared unisons are tested, while hollow-head
shared unisons remain candidate-only and not benchmarked.

Reproduce the original generated visual matrix:

```sh
PYTHONPATH=src:tests python tests/evaluate_beamed_chords.py
```

Head memberships count each semantic voice/chord membership, not unique
printed glyphs. A complete event comparison checks voice, exact onset,
duration and the entire head set; a chord with the wrong head set counts
as incorrect. The original fixtures vary staff scale, x-offset, stem
direction, mixed beams, simultaneous chords and shared-head onset. These
are development exercises, not real-score accuracy or commercial parity.

The initial matrix identified six mixed chord-beam cases at a staff spacing
of 12 pixels where the broad beam-band probe touched both edges of an
actual white inter-beam gap. The separator test now samples a narrower
central white stripe between two independently supported beam bands; it
does not remove the separation requirement. Regression cases cover
both directions at that resolution and reject three-beam groups.

Final matrix: 84 generated measures, 1,032/1,032 exact events including
1,680/1,680 head memberships in exact event matches, zero extra events,
and 84 complete candidates. The 12 shared-head measures include all four
quarter-note onsets at three scales. The other 72 cases include beamed
chord stacks against half/quarter notes, mixed primary/secondary chord
beams and independent simultaneous chord stacks. All initial six
low-resolution abstentions were recovered by the more targeted gap probe.
No real-score or commercial converter accuracy is established.

## Independent beams on one shared notehead

A single printed filled head can serve two semantic events, even when
their written durations differ. The beam graph now keys a stem by its
head coordinates **and stem direction**. Only an isolated head with two
opposite, separately continuous stems on physically distinct sides can
enter opposing beam chains. Each validated chain supplies its own
duration; consuming one stem does not consume the other. The unlinked
stem remains eligible for an independently supported unflagged duration.
The two events have distinct observation IDs, retain shared-head
evidence and require compatible exact onset and voice timelines.
Residual coverage is the union of the image support, not a count of
semantic memberships.

An unvalidated flagged stem or rejected chain remains unresolved;
the reader must not use a valid duration from the other stem to repair it.
At that checkpoint this supported isolated filled heads, not arbitrary heads shared inside
chord stacks, isolated flags, displaced seconds or cross-staff beams.
Hollow-head shared unisons are not included in this benchmark.

Reproduce the original generated development matrix:

```sh
PYTHONPATH=src:tests python tests/evaluate_shared_beams.py
```

The matrix varies scale (12, 16, 24 pixels per staff space), voice
direction, common onset (first or interior), and single versus double
beam durations against quarter or eighth notes. Exact event comparison
checks voice, onset, duration and staff step; a separate check verifies
two distinct direction-specific observations on the shared physical head.
A deliberately broken shared beam must not yield a clean candidate.
These fixtures are not a held-out or commercial converter benchmark.

Final matrix: 48 generated measures, 768/768 exact events, zero extra
events, 48/48 confirmed shared-head pairs and 48 complete candidates.

## Displaced seconds and adjacent-note runs

For filled chords containing seconds, conventional engraving places
adjacent heads on alternating sides of their shared stem. The existing
same-side stack detector remains; a second physical relationship detector
matches independently detected heads to both sides of one continuous
stroke. The farthest head from the stem tip sits on the conventional side,
adjacent staff steps alternate sides going towards the tip, and a larger
interval resets the side. The nearest conventional head anchors the stem
tip so the local stem search is not clipped by unnecessarily long stems.

A displaced head does not shift the rhythmic column: compute the chord's
onset position from its ordinary-side heads only. The physical head set
then becomes one graph node whose duration is inferred from independent
beam evidence or the narrow unflagged-quarter grammar. Competing stems,
overlapping membership and unexplained ink are not resolved by duration
alone. A verified adjacent stack supersedes its same-stroke strict subset.

Low-resolution consecutive chords exposed a detection problem: a head
can score just below the normal .80 ellipse threshold because of adjacent
ink. A second .74 threshold search is gated by strong nearby head geometry.
A recovered weak peak must attach to the same continuous stem immediately
adjacent to a strong head on the opposite side, and the complete stack must
contain at least two initially strong peaks and one strong ordinary-side
head. This is a geometric heuristic, not a calibrated probability. The
global ordinary filled-head threshold is unchanged; weak peaks are not
added to the ordinary note detector.

Reproduce the original generated development matrix:

```sh
PYTHONPATH=src:tests python tests/evaluate_displaced_seconds.py
```

Isolated two- and three-head cases vary adjacent-step patterns and stem
direction; full-measure cases vary staff scale, relative x-displacement,
voice direction and beam grouping. Full event matches require exact voice,
onset, duration and the entire pitch set. Controls include opposing stems,
flagged quarters, and broken beams. The single-voice staff adapter also
retains a supported isolated displaced chord alongside the original
unresolved monophonic trace.

Limitations: not a general crowded-chord or shared-head ownership model;
hollow chords, arbitrary engraving-specific displacements, isolated
flagged chord duration, cross-staff beams, chord accidentals and other
marks remain future work. Geometric development fixtures are not
evidence of real-score or commercial converter parity.

Final matrix: 24/24 exact isolated chord geometries, 72 generated
two-voice measures, 936/936 exact events and 1,584/1,584 semantic head
memberships in exact event matches, zero extra events, and 72 complete
candidates. All three scales, both voice directions and all three relative
x offsets passed in the full-measure fixtures.

## Cross-staff primary beams: one voice, two pitch coordinate systems

The first cross-staff reader accepts a supplied adjacent pair of
comparable-scale staves, a common measure interval and capacity. The
ordinary staff-specific filled-head detector is still used within each
staff's own five lines; their pitch coordinates are retained as
`Head(staff, step)`. Ledger-line ownership is not solved here.

A separate inward-stem search uses the observed inter-staff space as
the expected endpoint region. It requires a continuous stroke attached
on the conventional side of a head, a unique narrow stroke column
group, a bounded length, and no competing outward stem. This avoids
assuming that a short cross-staff stem must occupy the normal
3.85-space stem-search window. The usual detector remains unchanged.

Adjacent stem tips are corrected towards the centre of a beam depending
on their opposing directions. Each link independently needs a thick,
continuous ink band in the gap and limited slope. Strong secondary-band
evidence on either side is rejected rather than silently interpreted
as an eighth note. Each retained chain must involve both staves and
keeps its original member coordinates, observed link coverage and
support boxes. The one-voice decoder assigns exact consecutive
rhythmic positions without treating a change of staff as a change of
voice. The whole pair, including the gap, is checked for residual ink;
missing or unrelated events cannot be repaired with invented rests.

The connected grand-staff reader retains these candidates separately
for matching confirmed barlines, supported explicit 4/4 headers and
gap ink. It does not replace the independently unresolved staff reads
or promote the entire grand staff to a clean score. Scope is limited
to measures consisting of cross-staff eighth groups, with inner-region
filled heads and stems reaching the gap. It does not yet support
independent accompaniment, mixed primary/secondary cross-staff beams,
cross-staff chords, ledger lines in the gap, flags, ties, accidentals
or general staff/voice/hand assignment.

Reproduce the original generated development matrix:

```sh
PYTHONPATH=src:tests python tests/evaluate_cross_staff.py
```

Tests vary spacing, staff gap, the ordering of staff membership,
modestly sloped beams and inner pitch steps. Exact event comparison
checks voice, onset, duration, staff and staff step. Negative controls
check orphan stems, unsupported double beams, unrelated ink, a
same-staff chain and incorrect capacity. A separate integrated test
supplies no measure boundaries and checks the automatically detected
header and barline pairing. These geometric exercises do not measure
real-score or PlayScore 2 parity.

Final matrix: 72 generated measures, 576/576 exact voice/onset/duration/
staff/step events, zero extra events, 144 independently linked cross-staff
groups and 72 complete candidates.

## Mixed cross-staff primary and secondary full links

A cross-staff stem can terminate at the outer edge of either primary or
secondary beam. For each adjacent pair, test both possible primary
centres relative to the independently observed stem tips. Require
continuous thick bands, a white separating stripe and actual attachment
to both stems. Test the secondary on either side of the primary.
Strong additional ink or three bands remain unsupported.

The chain resolver retains only geometrically consistent primary paths,
checks that each stem tip is accounted for by at least one incident
link, and accepts only when all retained paths agree on duration counts.
Equivalent stripe labels do not imply different durations. Capacity
does not select a duration or fill missing events. Each stem contributes
one or two beam levels, yielding exact eighth/sixteenth durations.
Full secondary links are supported; isolated secondary hooks and
mixed simultaneous independent accompaniment are still unresolved.

Original generated matrix:

```sh
PYTHONPATH=src:tests python tests/evaluate_cross_staff_mixed.py
```

96 measures, 1,152/1,152 exact voice/onset/duration/staff/step events,
zero extra events, 384/384 mixed groups and 96 complete candidates.
Three scales, two staff gaps, both secondary sides, both rhythmic
orders and four staff sequences (including slopes) were tested.
Earlier single-beam behavior, unsupported triple beams and broken
geometry remain regression controls. This is not a real-score metric.

The separate polyphonic comparison utility reads explicitly identified
MusicXML part/measure data with divisions, backups/forwards, notes, rests
and same-duration chord members, preserving separate voice and staff.
Compare exact full events, unmatched events, exact note memberships,
voice-agnostic matches and unknown-pitch events. Source scores and
manual labels remain private. See the independent validation plan.

## Independent accompaniment alongside cross-staff beams

A second rhythmic voice may remain on one staff while the first moves
between the staves. The cross-staff reader now independently recognizes
isolated filled and hollow heads on the outer half of each staff with
a continuous, unique, unflagged outward stem. A hollow head requires
independent ring and stem support; competing filled/hollow evidence
does not determine duration. An outward candidate with a second inward
stem remains unresolved. Source coordinates and support boxes are
retained separately from the beam group.

The two local decoded voice roles are cross-staff chain and accompaniment,
not hand or absolute part identity. A bounded onset search tests nearby
horizontal positions as co-onset or separate columns. Both voices must
advance exactly on their own rational cursors and consume the full
measure without fabricated rests. A missing accompaniment note,
ambiguous grouping, wrong capacity, unsupported geometry or residual
ink prevents a clean candidate. No global weakening of ordinary head
or stem thresholds is introduced.

The scope is deliberately limited to one independent accompaniment
staff, isolated quarter/half-note durations, outer-half pitch positions
and a continuous cross-staff beamed voice. Chords, flags, rests,
accompaniment beams, shared heads between these voices, simultaneous
accompaniment on both staves, ledger-gap and arbitrary voice ownership
remain unsupported. The connected grand-staff integration retains this
candidate beside the independent staff interpretations.

Reproduce the original generated development matrix:

```sh
PYTHONPATH=src:tests python tests/evaluate_cross_staff_accompaniment.py
```

The matrix varies scale, accompaniment staff, quarter/half duration,
horizontal offset and primary/mixed cross-staff beam groups. Separate
controls test missing notes and residual ink; an integration fixture
uses automatically detected headers and paired barline boundaries.
This is not a real-score parity estimate.

Final matrix: 72 generated measures, 936/936 exact events, including
216/216 accompaniment and 720/720 cross-staff events; zero additional
events and 72 complete candidates.
