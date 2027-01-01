# Bounded rhythmic-slash grammar

A rhythmic slash is not a pitched note. The placement reader supplies a
candidate tied to one physical staff, region, stem, and document; the written
family must additionally be reviewed. This experiment separates notation
identity from elapsed time and makes no assumption about a sounding chord.

The independent region replay must account for every operation. Known
structural rules and separately reviewed nonrhythmic glyphs may be excluded,
but unknown paint and competing rhythmic identities are not discarded.
Typed ordinary-text chord/dynamic label candidates can establish local
nonrhythmic text membership when their complete glyph sets are observed
within a fenced annotation lane. A tuplet number cannot be excluded as a
nonrhythmic glyph.

An ordinary filled slash without an unresolved mark has a quarter-note
duration; uniquely attached flag evidence permits eighth, sixteenth, or
thirty-second durations. Independently placed ordinary rests may participate.
A whole-rest glyph can fill an entire staff measure only when it is the
sole event in that staff. The explicit meter checks the resulting timeline
rather than completing it with invented events. Candidates retain their
source identifiers, staff, scope, stem direction and flag evidence.

The entire physical part-measure is replayed jointly, including multi-staff
parts with companion rests; each declared staff must consume the full
meter, and slash onsets across staves must be geometrically compatible.
Slash heads are also independently eligible first-body anchors for
continuation signature fences. Their close, positive-gap articulation
anchors compete with ordinary pitched anchors rather than claiming the
same mark twice.

## Notation-only MusicXML projection

The separate `slash_rhythm_musicxml_bytes` projection requires explicit
review of a candidate excerpt and fixed part, staff, key, clef and meter
context. It writes staff-local unpitched slash noteheads, measured rests,
written types, stem directions, and exact voice/staff cursor transitions.
Display step and octave are solely middle-line display coordinates, never
a sounding pitch. No MIDI instrument mapping or pitched placeholder is
generated. A zero-dynamics hint discourages playback, but receiving
applications may ignore it. The file explicitly labels itself a
notation-only rhythmic excerpt and omits other annotations. An independent
XML cursor reader checks the projection against the candidate events.

The existing strict pitched exporter and its independent guard remain
unchanged. This is not a complete score converter or guaranteed silent
playback. Slash dots and beams, ambiguous attachments, multiple voices per staff and
unsupported slash families require further work. The separate [hybrid reader
and reviewed projection](native-hybrid.md) can accommodate ordinary pitched
notes alongside slashes, with explicitly reviewed tuplet notation. Private scores, reference files and transcriptions are not
included in this repository.
