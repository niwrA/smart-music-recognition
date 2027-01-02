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
