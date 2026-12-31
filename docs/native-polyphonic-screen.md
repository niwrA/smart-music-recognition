# Source-complete ordinary polyphonic screening

The existing ordinary screen reconstructs one independent full voice per
physical staff. The new `screen_native_polyphony` tests one or two such
voices independently on each staff and then checks their shared horizontal
onset geometry across the complete physical part-measure region. No new
semantic ownership is inferred.

## Search and evidence

The exact regional paint replay and complete rhythmic source membership
checks are reused from the ordinary screen. Every independently grouped
source event participates exactly once; a chord consumes one duration.
The search names voices by first appearance to remove arbitrary global
voice-label permutations. It enumerates distinct duration, onset and
event-to-voice assignments without ranking by stem direction. Conventional
opposed stems can support a modestly displaced same-onset geometry.
Distant notes cannot be made simultaneous merely to balance durations.

Each voice begins at zero, advances by exact rational event durations,
and must consume the supplied measure capacity. Beamed predecessor
relationships require exact contiguous timing in the same voice.
Suffix duration bounds, finite node/path limits and a finite joint staff
combination budget keep the search deterministic and bounded. Truncation
is explicit and never evidence of uniqueness. No blank rests, partial
voice padding, tuplets, grace interpretation, shared-head duplication,
cross-staff reassignment or more than two voices per staff is inferred.

A separately supplied isolated unmarked whole-head stack can be read
as a conventional chord rather than several sequential whole notes.
This is a **conditional grouping**, not proof that the voices are
written as one chord: the result retains the source group and its
provisional basis. Competing or multiple accent attachments, adjacent
displaced stacks, unresolved head placement and conflicting durations
block this regrouping. The grouping does not remove any physical head
or mark. The caller must explicitly supply checked competing-stack
evidence.

## Pitch interpretation

`screen_native_polyphonic_pitch` uses reconstructed rational onsets to
evaluate accidentals once per physical staff and simultaneous onset.
Different voices contribute their heads to the same accidental-state
context, without merging their actual rhythmic events. A simultaneous
repeated spelled pitch slot is ambiguous under this bounded model and
abstains rather than allowing arbitrary voice order to decide
accidental state. The same independent source accidental inventory and
key-signature fence checks apply as in the ordinary screen.

## Provisional score projection

`project_polyphonic_candidate` bridges a unique conditional rhythm and
pitch reading into the existing part-measure model. It validates source
head identities, effective pitch spelling, exact per-voice cursors and
physical instrument/staff ownership. Voice labels remain candidate-local,
not established continuity identities across measures. The output is
always marked geometry-provisional, and the strict resolved MusicXML
exporter continues to refuse it without independent review.

## Validation and limitations

Original synthetic tests cover exact simultaneous voices, voice-label
symmetry, true assignment ambiguity, beam continuity, no hidden rest
padding, distant onset rejection, truncation, whole-stack source
membership, competing accent evidence and simultaneous pitch context.
All candidates remain conditional on the supplied ordinary duration,
key, meter, grouping and ownership evidence. They are not confirmed
MusicXML or playback events. Broader polyphonic notation and a general
end-to-end score conversion remain open. Private source materials and
score-specific benchmark details are kept outside the public tree.
