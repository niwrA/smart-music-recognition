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
- `symbol_dictionary.py` defines a vocabulary (version 1.2, 42 symbol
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
in grand-staff notation. Additional symbol types, dot/beam/accidental detection, voice assignment,
full rhythmic decoding and MusicXML export still require implementation.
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

All 87 tests passed on the development machine before publication of this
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
retain whole and half possibilities. No automatic measure boundaries, arbitrary
meters, dotted rhythm, beams, down-stem filled notes, chords, articulations,
accidentals, or voice assignment are established. The reader is not wired into
the CLI. Next steps: support connected/beamed and more common event structures,
improve mark classification, then independent annotated benchmark and end-to-end
evaluation.
