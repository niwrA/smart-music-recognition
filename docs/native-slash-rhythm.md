# Bounded rhythmic-slash grammar

The rhythmic slash is not a pitched note. The placement reader supplies a
candidate tied to one physical staff, region, stem, and document; the written
family must additionally be reviewed. This experiment separates notation
identity from elapsed time and makes no assumption about a sounding chord.

The independent region replay must account for every operation. Known
structural rules and separately reviewed nonrhythmic glyphs may be excluded,
but unknown paint and competing rhythmic identities are not discarded.
An ordinary filled slash without an unresolved mark has a quarter-note
duration; uniquely attached flag evidence permits eighth, sixteenth, or
thirty-second durations. Independently placed ordinary rests may participate.
The explicit meter checks the resulting timeline rather than completing it
with invented events. Candidates retain their source identifiers and scope.

The screen is deliberately limited to a single-staff, single-voice region.
Dots, beams, tuplets, ambiguous attachments, multi-staff combinations,
additional paint and unsupported slash families require further work.
It is not a semantic acceptance certificate or a MusicXML exporter:
a pitched placeholder or percussion instrument would fabricate playback.
The existing strict pitched exporter is unchanged.

Validation: sixteen isolated synthetic contract tests cover positive timing,
explicit rests, wrong source ownership, incomplete replay, missing and
competing marks, unknown paint, unsupported rhythm, and meter disagreement.
The full repository suite and integration against real replay remain
necessary. Private score data, reference files and transcriptions are not
included in this repository.
