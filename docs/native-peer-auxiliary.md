# Positive auxiliary paint roles for independent written clocks

The peer-part timing diagnostic must account for source marks before treating
absence of flags, beams or augmentation dots as useful negative evidence.
An independently complete pixel mask is not enough: each observed atomic
operation must also have a positive source role. A ledger line, articulation,
or dynamic is not a rhythmic event and must not be used to manufacture a
duration, fill a voice or resolve an otherwise unassigned mark.

## Source contract

`PeerAttachmentSources` contains the complete same-page native head placement
matrix, the independent five-line staff geometry and exact page rules. The
existing glyph matches, physical part/measure scopes, event reads and bracket
placements are supplied separately. The implementation verifies the head
matrix against the current matches, validates the staff lattice against the
page rules, and requires positive event membership to agree with the unique
physical head placement, staff step and stem evidence. Source rule aliases
must refer to independent atomic paint identities.

`derive_peer_auxiliary_roles` produces explicit proposed source roles:

- **Conventional ledger:** re-run the bounded horizontal ledger search at
  every required intervening staff-lattice level. Require the exact rule
  sequence, a single canonical stroke per level, unique owner staff and bar,
  and no competing structural, stem, beam or bracket role. Multiple supported
  heads may account for one physical ledger in the same staff/bar. A missing
  intervening rule, an unmatched or ambiguous head, a second competing stroke
  or a role conflict abstains. Extended displaced-whole-head ledger geometry
  needs its separate contract and is not admitted by this narrower reader.
- **Attached articulation:** use the independent source-level articulation
  reader over all native event geometries. Require an exact positive glyph
  identity, unique event attachment, valid anchor head placement, and no
  nearby unresolved/competing head evidence. Staccato is never interchangeable
  with an augmentation dot. This does not assign a playback duration, accent
  strength, hold time or velocity.
- **Engraved dynamic:** an exact preferred dynamic identity must be wholly
  inside one independently fenced nonstaff annotation lane. Competing lanes,
  staff-internal geometry, missing identity and competing rhythmic membership
  do not authorize a claim. No dynamic interpretation is inserted into the
  written clock.

Each proposed record carries document, page, physical scope, canonical source
member, geometric bounds, semantic role, and anchor head identities when
applicable. Match status and geometry are not calibrated accuracy estimates.

## Replay and clocks

Use `auxiliary_scope_claims` to include only the proposed owned roles in the
first regional visual replay requests. For overlaps, pass the same
`attachment_sources` to `propose_peer_timing_overlaps`, extend visual requests
and independently replay, then use the exact confirmed crossing read and
source inputs in `review_timing_from_page`.

The reviewer re-derives the roles rather than accepting a free-form list of
paint IDs. A positive role must occur in the correct region's independent
inventory, and a peer clock still requires exact full accounting of every
atomic source, no unresolved crossings, unique staff-local written capacity,
and compatible positive timing evidence. Foreign ink is not promoted to local
musical membership. No source pixels or inventory operations are removed.
Role evidence does not establish pitch, playback articulation, expression,
general polyphony, tie semantics, or export eligibility.

## Controlled verification

Original synthetic cases exercise complete ledger and annotation roles,
missing intervening ledger levels, conflicting strokes and structural/rhythmic
aliases, incomplete placement evidence, rhythmic alternatives to articulations,
nearby unresolved heads, absent/competing dynamic lanes, absent independent
inventory members, and the exact two-pass foreign-overlap contract. Compare
with the same inputs without the auxiliary roles: the extra paint must remain
unresolved. Run:

```sh
PYTHONPATH=src python -m unittest discover -s tests -p test_native_peer_auxiliary.py -v
PYTHONPATH=src python -m unittest discover -s tests -p test_native_peer_clocks.py -v
```

For prospective evaluation, freeze the recognition profile before selecting a
new evaluation region and compare the same source replay and musical hypotheses
with and without these positive roles. Report visual accounting, conditional
written-clock eligibility and independently checked recognition correctness
separately. An increase in recognized roles or complete masks is not by itself
an increase in musical accuracy.

## Local and spanning hairpins

Use the complete native paint paths, head placements and physical staff
lattices in the existing `PeerArcSources` input. The combined
`propose_peer_notation_spans` reader now derives exclusive arc and closed
hairpin sources for the first regional replay. A hairpin may be wholly local
or cross consecutive measures of one physically owned part.

The bounded seven-vertex filled chevron must have appropriate aperture,
thickness, aspect ratio and a consistent closing geometry. Each
participating scope must have an independently fenced annotation lane with
the standard bar inset, valid vertical margins outside every physical
staff lattice, and no competing lane. The reader does not use arbitrary
region inclusion as evidence of a hairpin. Competing structural, ledger,
stem, beam or bracket source identities veto the span.

Apply `spanning_scope_claims` during the initial replay and supply the
same native geometry to the page-clock reviewer. It re-derives the
exclusive spans and checks actual atomic membership, including replay
in every region of a same-part crossing; unaccounted parts of compound
operations and cross-part crossings still block. This is purely written
clock source accounting, not an assignment of expression to particular
notes, dynamic curves, playback or export completeness.

Rhythmic slash glyphs (including competing slash identities) also prevent
nearby ordinary articulations from receiving an unjustified positive
attachment. Slash rhythm itself must be resolved by its distinct reader;
it is not a nonrhythmic annotation.

Original synthetic tests cover local clock recovery, incomplete paint replay,
unexplained compound membership, malformed wedges, absent or invalid lanes,
competing source roles, and contiguous versus disconnected part lanes. Run:

```sh
PYTHONPATH=src python -m unittest discover -s tests -p test_native_peer_hairpins.py -v
```

Evaluate a fixed glyph profile on the same regions before and after the
span reader. Report complete masks, distinct and repeated peer-clock
candidates, positive target preferences and source-reviewed event accuracy
as separate quantities.
