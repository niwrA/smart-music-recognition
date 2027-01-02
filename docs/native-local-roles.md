# Local role-only replay

A complete measure replay is deliberately required for independent peer clocks.
However a local rhythmic neighborhood can contain a positively identified
notation symbol whose exact annotation owner (staff, event, lane) is still
unresolved. Its **non-rhythmic identity** and its **ownership** are different
questions.

The experimental `native_local_roles` module separates those questions:

1. Start with an independently defined bounded crop and its original region
   request and paint inventory. This module does not infer a crop or assert
   that it encloses an event's entire rhythmic neighborhood.
2. Re-match every member of an unexplained atomic text operation against an
   earlier-page frozen, same-document glyph profile at the relevant staff
   spacing. Only positively reviewed engraved dynamic characters or ligatures
   can be considered; generic text, a conflicting label, missing geometry,
   a different scale, a glyph wholly outside the crop or a mixed/unknown compound
   operation abstains.
3. Exclude every glyph reserved by an event, accidental, flag, dot, rest,
   unresolved event relation or tuplet numeral. Extend only the exact atomic
   text members, leaving every original accepted source claim unchanged.
4. Independently replay the extended request. Require the exact same document,
   page, pixel-aligned crop, scale, atomic inventory and structural rule accounting. Report
   the newly explained operations, any residuals, and explicitly flag operations
   whose reviewed glyph envelope crosses the crop. These are complete atomic
   identities, but only their locally observed paint is explained. A complete local
   diagnostic requires an exact pixel match and no unresolved operations.

The result is a diagnostic of local non-rhythmic paint only. It does not emit
modified events, issue `RhythmCoverage`, change a glyph match, attach a dynamic,
establish full event-neighborhood coverage, close a measure, admit a peer
clock or approve MusicXML export. Partial progress remains unresolved.
A downstream rhythm-hypothesis refinement would additionally need validated
local group boundaries, complete positive event and rest membership, and
independent evidence that the crop contains all potentially relevant flags,
beams, dots and neighboring events. This is separate from recognizing dynamic
identity.

The initial tests use original synthetic inventories to check exact role
extension, atom integrity, reserved rhythmic members, earlier-page identity
provenance, changed/stale replays and residual pixels. These tests are not
a score-accuracy benchmark.
