# Continuation-header consensus and regional rhythm screen

## Header boundary

The first measure of a continuation system has a distinct problem: key
signature glyphs must not be assigned to notes as ordinary accidentals.
Earlier event-body intervals excluded that measure altogether.

`native_header_consensus` tests a conventional nonempty key signature
immediately after a uniquely placed clef. It reuses clef-specific ordered
signature grammar, bounds the glyph gaps in staff spaces, and requires
the entire signature sequence to agree with several independently
recognized staves in the same system. The first independently placed
head/rest must lie after the proposed key. Unknown prefix glyphs,
explicit meter marks, close competing prefix material, unsupported
signatures or insufficient peer support abstain.

A positive signature source may be accounted visually and a provisional
first-bar event interval proposed after it. This is not a negative
evidence certificate: missing glyphs, unknown font resources, cautionary
signatures, unreviewed paint shapes and uncommon notation can still
invalidate the hypothesis. Blank keys and meters remain unknown; there
is no assumption of uniform key across transposing instruments or of
meter continuity.

## Narrow rhythm screen

`native_rhythm_screen` tests an ordinary single-staff, single-voice
interpretation with explicitly supplied measure capacity. It requires a
complete exact regional replay, no nonstructural source crossing, and
exclusive membership of all positively identified rhythmic glyphs.
Unknown music glyphs, unconsumed rhythmic sources, missing positive
stems/beam members, or unplaced events abstain. A sole whole-rest glyph
can provisionally consume the supplied capacity; no missing rest is
inserted. Independent replay narrows missing flag/beam/dot hypotheses,
then exact rational duration search tests the proposed event order.

A passing screen is **not** an exportable measure attestation or
independently proven monophony. All visual glyph classifications and
attachments remain provisional. Multi-staff parts, parallel voices,
tuplets, grace groups, ties, unknown annotation classifications,
multi-measure rests and meter changes require separate interpretations.
The screen does not determine sounding pitch or accidental carry.

## Authorized corpus check

The same 14-page score, 13 parts, 75 physical measure intervals and 975
part-measure regions used for earlier native replay research were
retained. A continuation signature fence was proposed for 212/234
held-out staves (pages 2–14). No reference converter result informed
the boundary. The first page remains a reviewed training page and was
not re-read.

| Visual diagnostic | Previous | Header pass |
| --- | ---: | ---: |
| Accounted operation incidences | 21,696 | 22,179 |
| Total operation incidences | 26,825 | 26,825 |
| Locally complete visual candidates | 103 | 103 |
| Residual pixels | 467,134 | 434,111 |

167 physical regions gained accounted incidences; none lost previously
accounted incidences or completeness. These are aggregate accounting
results, not recognition accuracy.

For the rhythm screen, the opening 4/4 meter was visually reviewed
from the authorized source; all held-out measures were screened
conditionally under that capacity, not by inspecting reference durations.
The independent reference was only consulted after recognition.

Of 884 held-out part-measure regions, 340 belong to multi-staff parts
outside this screen. Among the remaining 544, 254 abstained because
of source crossings, 243 because visual coverage was incomplete, and
47 passed the ordinary single-voice screen. All 47 agreed with the
supplied converter reference on event onsets, durations, note/rest
membership and chord sizes (47/47 accepted, 47/544 eligible-layout
coverage). There is no pitch, articulation, full-voice, or MusicXML
parity claim; the reference itself may contain mistakes. The
conditional meter hypothesis and the narrow accepted subset limit
generalization. The next step is to extend the same source-coverage
discipline to multi-staff and multi-voice candidates and to assess
pitch spelling/accidental state independently.

## Scale coverage diagnostic

A frequent residual glyph had an identified source-local shape but no
scale-compatible profile match. Investigation of the training page
found the reviewed exemplar belonged to a smaller engraving size
(about 3.05 em units per staff space versus about 4.01 in the regular
size). The same first page contained the regular-size glyph, which
was separately visually reviewed as a staccato mark. A second frozen
profile added this reviewed scale exemplar without relaxing its
tolerance or learning from the converter. This diagnostic was
motivated by the earlier held-out residuals, so the resulting
transfer check is exploratory, not a fresh untouched final test.

The scale-reviewed pass recovered all 454 incidences of this particular
previously unmatched key on the later pages, without changing its
attachment geometry gates. Total accounted incidences increased to
22,633/26,825; locally complete visual candidates increased to 147 and
residual pixels fell to 429,571. 129 regions gained accounted
incidences; no region lost them. 89/544 single-staff regions now pass
the narrow rhythm screen, with 89/89 timing/rest/chord-size agreement
against the supplied reference. The other 455 single-staff regions
still abstain (254 crossings, 201 incomplete visual accounting).
This additional diagnostic pass is not an independent accuracy
estimate. No complete score export is implied.

Priority: classify legitimate same-part spanning annotations versus
unresolved ownership crossings without relaxing cross-part fences;
extend rhythm screen to parallel staff/voice candidates; compare
effective pitch and accidentals before producing an unattended export.

All score-specific glyph IDs, source data, and private diagnostic
programs remain outside the public repository.
