# Joined annotation lanes, source-complete pitch and parallel staffs

A physical crop boundary is not always a musical boundary. A hairpin may
span several bars, while an unexplained note that touches two instrument
regions must not be assigned to either part merely because it overlaps.

## Same-part annotation spans

`native_spanning_annotations` joins only contiguous measures of the same
physical staff group, system and part, retaining the shared vertical
annotation lane and outer horizontal margins. Bounded filled and paired
stroke hairpins, chord labels and dynamic labels must have positive
geometry/text evidence across the barline. Competing source roles abstain.

The entire atomic source operation must be independently present and
accounted for in each affected region, and every member must belong to
one positive annotation span. The raw crossing inventory is retained;
only this explicitly supported same-part crossing is excluded from the
rhythm blocker list. Cross-part and cross-system crossings are never
cleared by this mechanism. Unknown curves, stems, beams, noteheads,
lyrics and unsupported marks remain unresolved.

## Joint source membership and musical interpretation

The exact physical part-measure replay is checked jointly. All positively
identified rhythmic source glyphs must be exhausted exactly once by
the proposed events, with no unresolved rhythmic identities, beams or
source memberships. Whole-measure rests resolve only when they are the
sole event on their respective physical staff under a supplied capacity.

The existing single-staff screen and the new parallel-staff screen
then use bounded rational duration solving, one ordinary voice per
staff. Every staff consumes the entire supplied capacity. Pitched
onsets on different staves are checked for contradictory horizontal
order or excessive displacement at the same time. Neither additional
voices on a staff nor cross-staff note redistribution are inferred.
No synthetic sub-replay or inserted rests are used.

`native_pitch_screen` separately requires exact accidental membership:
recognized accidentals must belong to a uniquely attached event or the
first-bar signature fence, not both. Each event's explicit accidental
identity agrees with its source. Key state is taken from the positive
same-page staff-local signature candidate and accidental state is
applied per staff in source order. No default key, cross-bar tie carry,
chromatic normalization or missing-symbol imputation is introduced.
A rest-only screen does not imply a verified key or pitch.

Passing a screen is conditional on the visual interpretation, capacity
and signature hypotheses. It is not approval for unattended MusicXML.
General polyphony, ties, grace/tuplet interpretation, meter changes,
cross-staff voices and notational expression remain open.

## Diagnostic corpus

The same authorized 14-page score, 13 parts, 75 physical measure
intervals and 975 independently replayed regions were used. The existing
first-page document-local and scale-reviewed profile was frozen again;
4/4 capacity was visually reviewed independently of the converter.
Reference comparison occurred only after candidate generation.

| Visual diagnostic | Previous | Span pass |
| --- | ---: | ---: |
| Accounted operation incidences | 22,633 | 22,709 |
| Total operation incidences | 26,825 | 26,825 |
| Locally complete visual candidates | 147 | 151 |
| Residual pixels | 429,571 | 396,939 |

38 same-part source crossings were explained by positive spanning
annotation candidates, leaving 226 unresolved crossings across the
14 pages. No cross-part crossing was waived. 76 regions gained
accounted incidences, none lost them or lost previous completeness.

The 884 held-out regions include 544 single-staff and 340 multi-staff
regions. The single-staff rhythm screen passes 91/544, versus 89 in
the previous scale-reviewed experiment. 78 are pitched regions and
13 contain only rests. All 91 agree with the converter in onsets,
durations, chord sizes, rest status and (where notes are present)
spelled pitch including effective alterations. This comparison is
not an independently verified ground-truth accuracy estimate.

The joint multi-staff screen passes 53/340 regions, including 45
pitched regions and eight rest-only regions. All 53 agree with the
reference on effective spelled pitches, onsets, durations, rest
status, chord member counts and physical staff membership. The other
287 abstain (217 incomplete visual coverage, 69 unresolved crossings,
one unresolved staff-rhythm solution). Voice labels, ties, lyrics,
articulations, expressive markings and layout are not included in
this comparison.

Combined, 144/884 held-out regions pass the restricted musical screen
and all 144 agree with the reference on the measured properties
(123 pitched and 21 rest-only). This is selective coverage, not
whole-score accuracy. The reference itself is not ground truth and
the document has participated in prior exploratory calibration.

Next: discriminate recognized nonrhythmic spanning curves and
straight-rule roles from musical source crossings, and resolve
same-staff polyphony without weakening the part ownership guard.
The source PDFs, references, derived imagery and score-specific
diagnostics remain outside the public repository.

## Extended filled hairpins

The filled-vector reader accepts a width of up to 56 staff spaces for a
long engraved hairpin, independently of measure width. The entire shape
must remain within a positively fenced annotation lane. The original
seven-vertex topology, symmetry, thickness, open-end and apex checks
remain mandatory; longer horizontal strokes, partial paths and irregular
filled wedges do not become annotation claims merely because of length.
