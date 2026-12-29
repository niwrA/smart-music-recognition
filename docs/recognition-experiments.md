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
- `symbol_dictionary.py` defines a vocabulary (version 1.1, 42 symbol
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
system. It can miss notes far above or below staff crop boundaries, especially
in grand-staff notation. Rest/dot/beam/accidental detection, voice assignment,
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

All 65 tests passed on the development machine before publication of this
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

Next: staff ownership and ledger-line evidence, rest hypotheses and
context-guided search; then independent annotated benchmark and end-to-end
evaluation.
