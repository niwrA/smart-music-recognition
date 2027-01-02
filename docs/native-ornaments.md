# Native grace groups, whole-note stacks and parallel voices

This increment separates graphical size, source grouping, metrical time and
performance/engraving semantics. A small head is not necessarily a grace note
(cues and reduced-size notation exist), and a whole-note head has no stem to
establish chord membership.

## Candidate generation

- `native_ornaments.propose_whole_stacks` groups independently placed
  unstemmed whole-head glyphs at a common x-coordinate on the same physical
  staff and measure. Duplicate steps remain unresolved. Adjacent stacks with
  closely touching horizontal bounds and a diatonic second at the boundary
  retain a separate displacement relation. They may form one displaced chord,
  two simultaneous voices, or other notation; geometry does not choose.
- `assemble_native_events(..., whole_groups=...)` admits explicit reviewed
  memberships and retains their reference. Cross-staff/measure, stemmed,
  duplicate-source or duplicate-step groups are rejected.
- `propose_grace_groups` uses an independently calibrated normal head em
  height, exact small head membership, common stem, positive flag relation,
  nearby diagonal stroke geometry at the stem tip, and a prospective
  following regular head on the same physical staff/measure. It preserves
  the ratio, scale reference, slash/flag sources and possible anchor.
  A slashed-grace candidate is not automatic confirmation. Other small
  events remain unresolved; the stroke's bounding geometry does not establish
  its exact direction or absence of other marks.
- `propose_displaced_onsets` retains ordinary near-x columns and explicitly
  bounded adjacent-stack simultaneity alternatives. It is not a resolved
  voice assignment and never maximizes matching reference or measure fit.
  A merge cannot jump an intervening timed column.

## Reviewed rhythmic interpretation and export

`resolve_ornamented_parallel` requires each observed small-event candidate
to receive a reviewed grace link or explicit reviewed ordinary/cue decision.
Unreviewed candidates stop decoding rather than becoming timed notes by
default. Its underlying native voice decoder accepts reviewed grace links
and optional source-event voice constraints with provenance. The source and
anchor must share part, staff, system and measure; grace must precede its
timed anchor, and source heads cannot also occur as timed notes. A grace
chord retains its written value, pitches, and slash evidence while consuming
**zero metrical time**. Performance time allocation, beamed grace groups,
after-grace, turns, trills, cues and general arbitrary cross-staff voice
inference are not solved. Unknown pitch and incomplete timelines still
prevent export.

MusicXML/MXL emit explicit grace elements before their anchor, with chord
membership, voice, staff and written note type, but no ordinary duration.
The reference parser and comparator now distinguish grace status, zero-time
onset, written value, slash and order. Explicit steal-time/make-time
performance semantics and terminal graces without an anchor are refused.
Reference agreement is not a correctness claim. Multiple indistinguishable
voices remain ambiguous unless independently constrained; voice identity
must never be assigned to a different instrument.

## Tests and private source review

Run `PYTHONPATH=src python -m unittest discover -s tests -p test_native_ornaments.py`.
Original fixtures exercise adjacent whole stacks, source-exclusive chord
membership, smaller head calibration, independent stem/flag/slash evidence,
small-note abstention, zero-time grace chords, explicit parallel voices,
MusicXML round-trip and bounded simultaneous onset alternatives.

On the locally authorized orchestral PDF, the candidate whole-head scan
found 110 stacks, including 23 multi-head stacks containing 73 heads,
three adjacent-stack relations and 19 unresolved whole-head candidates.
These are proposal counts, not measured precision/recall.

The previously reviewed piano discrepancy was revisited. Native source
evidence produced two four-head whole stacks, one four-head small slashed
eighth-note chord (head scale ~0.619 of normal, independently supported
flag and slash) and one regular lower-staff note. All 13 pitched source
heads and two visible rests were retained. The geometry proposed both
sequential and displaced-simultaneous onset layouts. With visually reviewed
stack membership, grace link, mark coverage, accidental/key context, onset
columns and separate whole-stack voice constraints, the decoder produced
a complete candidate with three exact four-quarter timelines:
nine timed pitched heads, four grace heads, two rests. Both private MusicXML
and MXL round-tripped identically under the semantic comparator. The earlier
external OMR reference contained seven pitched heads, not thirteen.

This is a reviewed local interpretation, not a fully unattended recognition
result or proof of the unique engraving interpretation. It does not export
the source's accents, dynamics, chord text or faithful engraving. The source,
reference, transcriptions and derived images are not public test fixtures.

The subsequent [native voice evidence increment](native-voice-evidence.md)
proposes and ranks separate/merged chord alternatives from independent
accent and stem evidence, without automatically marking them exportable.
