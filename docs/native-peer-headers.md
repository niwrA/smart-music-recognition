# Positive opening-header paint in independent peer clocks

The peer reader previously accounted for independently recognized event,
structural and auxiliary roles but did not admit positive opening clef or
key-signature roles. A complete visual replay could consequently still
abstain at instrument-measure openings.

`native_peer_headers.propose_peer_header_roles` uses the independently
placed native heads, staff lattices, physical part/measure scopes and
earlier-page reviewed clef placement references. It re-derives opening
clefs rather than trusting a caller's accepted-member list. A candidate
must precede a uniquely validated pitched event in its own first physical
measure. The separate continuation-header grammar can add a nonempty
conventional key-signature run when aligned glyphs agree in at least
three distinct instrument parts of the same system. The first head must
be separated from the last key glyph by more than 1.55 staff spaces;
an existing or unresolved competing event relation vetoes a header
claim. Multiple staffs of one instrument cannot supply independent votes.

`confirmed_header_members` then requires exact source membership in
independently replayed, accounted text-paint operations in the declared
owning region. All key-group atoms must be observed; at least three
independent supporting parts must retain confirmed key groups. A clef
can survive independently when a key is unresolved, but a text-showing
operation that jointly draws the clef and rejected key remains atomic.
An unknown or foreign operation member cannot be removed by a header
claim. Crossings continue to be independently screened.

The optional `clef_references=` input to `review_timing_from_page`
activates these roles; it also requires independent
`PeerAttachmentSources`. It changes neither the event hypotheses nor
the time capacity, meter, pitch, voice, playback or export requirements.
No absence of a signature or meter is inferred. Rest-only and unsupported
opening variants may still abstain. A provisional clock preference is
not an export approval.

## Controlled tests

Original synthetic source inventories cover opening clefs with and
without key signatures, positive restoration of independent peer
clocks, competing clef identity, same-page calibration, incomplete key
replay, unknown glyphs in an atomic text operation, key/event-accidental
competition, and multiple staves failing to count as separate parts.
The tests also require clef/key text-showing groups to remain indivisible.

Run:

```sh
PYTHONPATH=src python -m unittest discover -s tests -p test_native_peer_headers.py -v
```

## Local authorized-score feasibility diagnostic

The private orchestral PDF and separate converter transcription were
available with verified original-file digests. A later source page
(selected before this run's calibration, not asserted to be previously
unseen in this project) was assessed independently of the converter.
Twenty-two source-local glyph identities and two clef-placement
references were frozen from visually inspected earlier-page isolated
glyphs at the modal engraving size. Layout independently identified
13 parts, 18 physical staffs and 91 part-measure regions. The bounded
reader found 15 opening-header proposals and 15 proposed signature
glyphs; exact regional replay at scale 2 confirmed all 30 header atoms
as separate header-only paint operations in 11 owning regions. This
used 332 renders out of the replay budget.

The complete positive-claim pass accounted for 1,790 of 2,298 regional
operation incidences, with 10 locally complete mask candidates. This is
a bounded exploratory page diagnostic with its own frozen prerequisites,
not comparable to the prior whole-score coverage figures. No score,
transcription, source digest, source-specific glyph identifier, crop,
or private diagnostic script is included here.

The first-bar timing check used the same independently replayed
inventory, conditional on the previously source-reviewed opening
meter, with and without the new header roles. Both versions stopped
seven single-staff targets on unresolved rhythmic membership and left
one ambiguous target unresolved after 12 incomplete-visual peer
attempts. No new independent peer clock or timing preference was
established there. The additional 30 operations establish positive
source accounting, not event accuracy, whole-score export coverage,
or parity with PlayScore 2. Further work should identify the specific
remaining rhythmic and visual blockers rather than relax these guards.
