# Embedded dynamic ligatures and rhythmic slash evidence

## Dynamics

An ordinary text OCR candidate cannot interpret a private-use engraved
ligature reliably. Transfer each reviewed dynamic identity (such as
`dynamic.mp`) using the existing frozen embedded-glyph profile, with
exact document/font/character identity, scale tolerance, and later-page
evaluation. Do not equate private-use code points with semantic labels.

`embedded_dynamic_candidates` requires a preferred reviewed match, a
positive ink box, staff-relative dimensions, and full containment in an
independently fenced lane. `propose_annotation_spans` can accept these as
local or same-part spanning candidates on contiguous lanes. The specific
written dynamic label survives in the span role. Competing source roles
abstain; the existing exact atomic paint replay is still required. A
dynamic is not a notehead, augmentation mark, or duration. No velocity
mapping, playback decision, exact event onset, or unconditional staff
assignment is implied. Export of dynamic directions is future work.

## Rhythmic slashes

A rhythmic slash head is not a pitched oval head and must not be used
to infer a pitch from its staff position. `read_native_slashes` tests
reviewed slash identities for central staff placement and independently
observed stem attachment to a slash corner, rather than the oval
head-centre attachment rule. It requires a unique physical part, measure,
staff and stem. Structural rules, stems already owned by ordinary notes,
ambiguous scope and competing slash stems do not establish ownership.

This placement reader supplies positive placement evidence only: neither duration nor pitch is
inferred, and no slash is entered into the ordinary pitched event model. The separate [slash rhythm](native-slash-rhythm.md) screen can now derive bounded ordinary slash/rest timing and a provisional notation-only projection.
The ordinary rhythm screen explicitly abstains on local slash glyph
evidence even if the visual inventory is complete. Future work must extend the bounded unpitched rhythm grammar to beams, dots, tuplets and mixed pitched/slash parts; distinguish slash notation, repeat
signs and grace strokes rather than substituting pitched notes.

Both components are experimental native-PDF evidence readers, not raster
recognizers. Reviewed identities, score data and benchmark outputs are
not included in the repository. Synthetic tests cover positive and
negative boundary, identity and stem cases.
