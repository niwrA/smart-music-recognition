# Native filled arc evidence

A drawn curve can be meaningful without a settled musical interpretation.
The native arc reader provides positive local evidence for a thin curved
ribbon and its endpoints, rather than treating an unexplained crossing as
noise or prematurely emitting a tie or slur.

## Evidence and bounds

The current native shape family is a closed fill consisting of two
opposed cubic Bézier edges and short connecting caps. In staff-space
coordinates it checks width (1.65–40 spaces), cap length, control-point
separation, monotone horizontal progression, a consistent one-sided bend
and sampled positive perpendicular ribbon thickness. These exploratory
bounds are not a calibrated classifier or a universal engraving model.
Curves with other path encodings, crossing edges, broad contours, or
unattached termini remain unexplained.

The reader checks the local staff size for the shape and both note
attachments. Each endpoint must be near a preferred source head, on the
concave side of the ribbon, with a bounded vertical gap. It retains
source head, staff and measure identities for every plausible endpoint
placement. Competing placements abstain even if only one combination
would form a same-staff link. Only a uniquely placed pair on the same
staff, system and part, in contiguous physical measures with compatible
regional bounds, supplies an unresolved-arc visual claim. The independent
paint replay and atomic crossing rules still apply. Cross-part and
cross-system crossings are not waived.

Same diatonic step and no intervening physical staff head yield tie and
slur alternatives; other links retain a provisional slur alternative.
These are not semantic assertions. Effective pitch, voice, succession,
accidental carry, chord-specific ties, continuation across systems and
phrasing are not resolved by this component. It does not emit MusicXML
tie/slur elements or modify playback. Visual coverage is not semantic
completeness.

## Conditional voice interpretation

`native_arc_semantics` adds a separate stage after positive source
membership, ordinary rhythm screening and effective pitch screening.
It requires every intervening physical measure on the same staff and
part, the same source document and complete replay, and the linked arc
operation in each participating region.

Consecutive events in the same ordinary voice with identical spelled
effective pitch favor a tie but retain a same-pitch slur alternative.
Different note spelling or a gap between events yields a slur-only
candidate under the ordinary-voice assumption. The voice evidence can
refine the earlier purely geometric distinction when, for example,
intervening horizontal positions belong to the same onset.

At adjacent barlines, a key-signature alteration at the right endpoint
can differ from the left note's effective accidental. If there is no
explicit right-end mark or pinned alteration, a conditional tie
alternative retains the left pitch at that endpoint, alongside a slur
alternative with the ordinary right pitch. Neither changes the written
events or accidental state. Competing tie links suppress any preference;
downstream arcs affected by an unresolved carry abstain until a joint
chain can be resolved.

These are ordered musical hypotheses, not confirmed semantic labels.
No MusicXML or playback tie is emitted automatically. Unsupported
multi-voice, cross-system and incomplete source cases remain open.

## Validation and limitations

Original synthetic tests exercise a closed thin ribbon, unique
same-staff endpoints, ambiguity between a tie and a slur, cross-part
abstention, competing endpoint placement and unanchored curves.

This component remains experimental. Validation on authorized private
materials must be recorded separately from the public source tree. No
score-specific benchmark results, source locations, score contents or
derived artifacts belong in this documentation.

Next: broaden shape families, distinguish additional straight-rule
annotation roles, resolve joint arc chains and extend independently
verified voice coverage without weakening source ownership.
