# Independent real-score validation

## Goal

Measure whether Smart Music Recognition (SMR) is at least as accurate
and usable as PlayScore 2, not whether the two outputs are identical.
PlayScore 2 is a comparator, never an authoritative transcription.
Matching two wrong answers is not success. Generated geometric tests
are development/regression exercises, not a parity estimate.

## Staged comparisons

1. Freeze the engine revision and the PlayScore export. Register the
   authorized source document, page/system/part/measure scope, expected
   notation families, and inclusion/exclusion rules before examining
   the SMR predictions. Keep source PDF, crops, reference MusicXML,
   manual transcriptions and note-level results in private evaluation
   storage, not this public repository.
2. Select a fresh systematic or stratified sample from previously
   unused regions, including simple monophonic measures, accidentals
   and rests, polyphonic piano, chords, and complex rhythms. Sample
   across different engraving software, scores, scan qualities and
   instruments when authorized documents are available. Report missing
   families and insufficient independent documents explicitly.
3. Establish a manual reference from the visible score **before**
   reviewing either output. Mark unclear source notation as uncertain;
   obtain a second human review for disputed cases. Identify the
   source part/measure and map the voice labels independently of
   recognition performance. Do not select the best matching reference
   alignment from the predictions. Previously tuned regions remain a
   development regression set, not a fresh validation set.
4. Evaluate both engines against the same manual reference. Measure
   supplied-context recognition separately from the end-to-end task
   (automatic layout, staff/part/measure/header, voice/notation and
   MusicXML extraction). A supplied barline, clef or key is not
   automatic recognition. Log failed parsing, unsupported notation,
   unaligned intervals, and unresolved/truncated candidates rather
   than silently dropping difficult cases.
5. For differences, distinguish SMR-only error, PlayScore-only error,
   shared error, both correct, and genuinely uncertain source. Use
   tuning failures to improve the engine only after freezing/reporting
   the evaluation; require a new held-out sample for subsequent
   performance claims.

## Metrics

- Exact pitch spelling, written duration, onset, staff, voice identity,
  chord head set, and explicit rests; count exact events and unmatched
  reference/predicted events. Voice labels are arbitrary identifiers:
  use the independently reviewed mapping, not a best-fit permutation.
- Report note-head membership and voice-agnostic exact events separately
  so a wrong chord grouping or voice does not disappear in a note count.
- Report missing and additional notes/events, unknown pitches, incorrect
  accidentals, ties, rhythms, articulations and other marks separately
  when their manual references and implementation support exist.
- Report clean exact measures, candidate correctness, coverage,
  abstention/unresolved rate, false-clean rate, excluded cases and
  reasons. An exact candidate accompanied by unexplained ink is not
  clean. Abstention is not an exact result for the end-to-end denominator.
- Aggregate by family, document and engine, including sample sizes and
  uncertainty. For user-facing accuracy, also measure corrections needed
  per page and time to produce usable MusicXML; do not infer those from
  synthetic exact-event rates.

The existing monophonic comparator is supplemented by
`polyphonic_evaluation.py`, which compares exact onset/duration/staff/
voice and pitch-set multisets. It does not perform reference alignment,
automatic SMR MusicXML export, tie/mark equivalence, or adjudication.
An unmatched exact-event pair is not necessarily a substitution.
The parser preserves explicit rests and rejects unsupported grace,
microtonal and unequal-duration chord contexts rather than silently
normalizing them. Unknown pitch alterations cannot match.

## Current baseline and next gate

Earlier private development checks on the supplied score reached
46/46 exact pitch+duration events on the original manually labeled
sample after tuning (the earlier PlayScore comparison on that sample
was also 46/46), and 20/20 on an additional sample after tuning.
These 66 events are **not independent held-out evidence**. Some
intervals still had unresolved image evidence. Only aggregate counts
are public.

Once the current piano coverage checkpoint is stable, first conduct
a fresh authorized-score comparison even if some features remain
unsupported. Report its coverage honestly rather than waiting for
every possible symbol. Expand to new independently labeled documents
and a representative end-to-end corpus before claiming parity.
No numerical equivalence margin or usability threshold is assumed;
review these against the user's practical correction workload.
