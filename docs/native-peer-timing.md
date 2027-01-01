# Independent peer-part timing — parallel-staff sources and abstention

## Scope

The existing peer-clock diagnostic uses a uniquely decoded peer timeline to
corroborate a candidate onset elsewhere within the same physical measure. This
increment extends independent peers from single-staff parts to complete
parallel-staff parts. It does not infer general polyphony, cross-staff voice
membership, pitches, tempo, performance timing, or export eligibility.

Each staff must independently satisfy the exact ordinary or bracket-tuplet
rhythm screen, consuming the complete declared capacity with positive visual
source membership. The part-level timeline then checks exclusive head, rest,
mark, stem and beam sources across its staves and compatible positive onset
geometry. A multi-staff instrument counts as one peer part, not multiple
independent votes. A fragment of a multi-staff part cannot substitute for the
whole. No preference inferred by peer consensus may be reused as a peer clock.

A second guard rejects an ambiguous horizontal correspondence when the same
peer attack is within tolerance of two target event columns. A visually
compatible but non-exclusive pairing provides no contradiction to any target
candidate. The returned status remains diagnostic, not permission to export.

## Controlled regression

Original synthetic tests cover ordinary and bracket-tuplet multi-staff peers,
counting a complete two-staff instrument once, removing a separate instrument,
missing a staff's events, internally inconsistent staff timing, and a close
pair of target attacks that cannot both be assigned to one peer onset. These
fixtures are not score excerpts. Run:

```sh
PYTHONPATH=src python -m unittest discover -s tests -p test_native_peer_clocks.py -v
PYTHONPATH=src python -m unittest discover -s tests -p test_native_timing_consensus.py -v
```

## Independent non-training-page feasibility experiment

A private, user-authorized orchestral PDF was evaluated locally. A glyph
identity profile was frozen using 23 visually reviewed identities from the
first page; for each identity, the modal training-page display scale was
selected, rather than automatically taking the first (which may be a small
header or cue). A later page was selected before the experiment. No external
recognizer's notes were used to choose the candidates or resolve the clocks.
The page is disjoint from this run's calibration; it is not asserted to be
historically unseen in prior research iterations.

- Independent layout: 13 parts, 18 physical staffs, 6 physical bars; 78
  part-measure source regions. The native recognizer proposed 276 uniquely
  placed regular-size head candidates, 263 note events, 55 ordinary rest
  events, and 20 bracket placements. These are counts of candidates, not
  measurements of correctness or recall.
- Shared exact paint replay at scale 2 used 305 renders. Only 1 of 78 regions
  achieved a complete-mask *candidate*; 77 retained unexplained/unsupported
  source ink. A complete mask is necessary, not sufficient, for a peer clock.
- The first physical bar was excluded from the timing diagnostic because of
  header context. There were 40 single-staff target scopes. The independent
  review abstained on 28 due to nonstructural crossing operations, obtained
  nine provisional unique local rhythm candidates (not verified recognition),
  left two ambiguous and one truncated. The two ambiguous cases tried 24
  peer parts: 16 had incomplete visual accounting and eight had unresolved
  crossings. No peer-supported preference was established on this page.

This negative result is part of the research evidence: improving the number
of independent peer staff clocks alone is insufficient until the recognition
and ownership pipeline can account for spanning and local auxiliary notation.
Avoid loosening these checks just to achieve a larger apparent coverage figure.
Prioritize compatible source-confirmed overlap reconciliation, positive
annotation and ledger roles, then evaluate on an independently frozen
held-out set with source-reviewed events, including cases in which peers
cannot corroborate the target. No score, reference transcription, excerpts,
PDF hashes or private source identifiers are included here. No new claim of
PlayScore 2 parity or full-score export/playback reliability is supported.
