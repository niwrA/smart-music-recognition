# Ownership-fenced native score pipeline

This experimental integration connects five previously separate problems. It
does not yet implement unattended PDF-to-MusicXML conversion.

1. `native_coverage.audit_ink_coverage` compares an independently rendered
   observed region to an independently constructed accepted-operation mask.
   It retains every residual component, unsupported pixel and unresolved
   source ID. `audit_box_coverage` provides a coarse regional diagnostic,
   including operations without known coordinates. Only exact aligned
   masks with a complete source inventory can yield a coverage candidate.
   A caller must establish event-specific scope before using this for
   negative rhythmic-mark evidence. Automatic isolated operation mask
   generation and exhaustive semantic inventory construction are still open.
2. `native_opening.propose_native_opening` uses a unique clef and the first
   supported body glyph to propose boundaries, ordered key-signature
   evidence and explicit recognized meters. It retains alternative splits
   for nearby body accidentals. Absence of a meter or key glyph is not
   evidence of 4/4 or zero fifths. Inherited context is a separate decision.
   Meter digits, text overlays and unknown leading events remain open.
3. `native_score.StaffOwnership` binds a physical page staff to one named
   part and part-relative staff, with provenance. The native parallel
   adapter calls the rational voice decoder inside a single bound part;
   a rhythm hypothesis cannot switch instrument. It consumes all provided
   sources once, checks complete beam membership and requires independent
   voice/staff capacities. Automatic onset grouping is provisional and
   ambiguous distances abstain. A reviewed complete scope and ordered columns
   are currently necessary for export; arbitrary cross-staff voice inference
   and shared physical heads between voices remain open.
4. `native_export.write_native_score` writes MusicXML or compressed MXL
   for a declared complete part/measure matrix, with exact durations, chord
   membership, voices, backups, staff and clef identity, rests, key and meter.
   Rejects incomplete matrices, inconsistent physical staff ownership,
   reused source glyphs, unknown pitches, unresolved voice gaps, unsupported
   written durations and pickups. Fixed clef/key/meter only. Ties, tuplets,
   beams as engraving instructions, articulations, dynamics, slurs, and
   faithful engraving/layout are not exported by this increment. Full-score
   coverage is not established by the export API itself.
5. `native_parity.compare_aligned_files` compares explicitly mapped XML/MXL
   part and measure pairs; voice labels may be mapped independently. Compare
   exact events and note memberships, and separately count exact pitch/onset/
   duration matches with and without instrument identity. A difference is
   a cross-part disagreement candidate, not proof of a specific migrated
   glyph (coincident pitches can occur). Never optimize alignment or choose
   reference interpretations by agreement. Review disagreements against
   the source rather than treating another OMR system as ground truth.

## Reproduction and evidence

Run `PYTHONPATH=src python -m unittest discover -s tests -p test_native_pipeline.py`.
Original fixtures exercise parallel independent timelines, part ownership
rejection, XML/MXL round-trip, explicit part/measure alignment, residual
ink and inventory completeness, and key/body accidental ambiguity.

Private authorized material was used only locally. On a held-out page
with a page-one frozen glyph profile, a sampled orchestral set of eight
staff openings yielded seven unique expected key candidates, one unresolved;
a piano set of eight yielded four unique expected candidates, two ambiguous
and two unresolved. No automatic meter was asserted in these continuation
systems. On the orchestral page, a separately established physical staff
map assigned 88 candidate heads to four accordion-family parts and 58 to
the piano; these are not recall estimates.

In a local, manually scoped excerpt from two orchestral monophonic staves,
the XML/MXL projection produced ten reviewed measures. The comparator
exposed a one-measure numbering mismatch with the reference. Under a
provisional offset of one, all ten measures (34 events including rests)
matched the reference after an explicit single-voice label map.
This is an alignment-sensitive diagnostic, not a held-out parity claim:
the offset requires independent whole-score confirmation. The score,
reference, and transcribed excerpts are not public fixtures. The real
piano parallel-voice coverage and the reported cross-instrument reference
error still need independent source-level verification. No aggregate
PlayScore-level accuracy is implied.

The subsequent [native layout increment](native-layout.md) independently
corroborates the physical measure alignment and introduces instrument labels,
part-profile transfer, and full-document candidate inventory audits.

The [native ornaments increment](native-ornaments.md) additionally supports
reviewed grace-to-anchor links, whole-head stacks and explicit parallel voice
constraints, with grace-aware MusicXML/MXL projection and comparison.

## Independent native export guard

The fixed-context exporter now requires a shared physical bar sequence
across the declared parts, rejects reused or reversed physical measure
identities, and checks reverse ownership (one physical staff per
part-relative staff in a given system). Each declared staff must contain
a timed event, including an explicit rest if applicable. This is a
conservative single-source-score scope: separate source part files and
legitimately empty cross-staff regions require an explicit richer scope
contract rather than invented notes or rests.

The generated MusicXML is independently parsed before return. The guard
reconstructs the exact rational time cursor, validates backups and
written durations, and compares ordered pitches, chord membership,
rests, voice and staff, explicit accidentals, grace events, clefs,
key, meter, and the part/measure matrix with the source-owned model.
MXL is assembled in memory and checked for the stored mimetype,
container rootfile, ZIP integrity and identical XML bytes before
writing. These checks are against the declared resolved input, not a
claim that the source was read completely, or that a third-party player
has successfully imported it.

Run the original synthetic contract and mutation tests with
`PYTHONPATH=src python -m unittest discover -s tests -p test_native_export_guard.py`.
The guard does not change recognition thresholds or infer slash
durations, tuplets or ties. It deliberately refuses unsupported
source scopes. Real-score semantic and external importer verification
remain separate research gates.
