# Reviewed hybrid onset correspondence

This diagnostic uses already reviewed hybrid events, separately from automatic page-level peer-clock derivation. It never certifies visual coverage or authorizes export. All chord heads, rests, attached glyphs and tuplet numerals require exclusive, positive, document/page-local identity within their physical part fence. Ordinary rests must agree with the written rest family and dot; a full-measure rest is separately scoped. Voice order must agree with source geometry. Chord spread is bounded in staff-space units.

A peer attack close to more than one target attack is ambiguous, not a vote. Abstention distinguishes ambiguous correspondence, conflicting peer onsets and insufficient independent parts. A preference requires distinct corroborated onsets, no contradictions for the selected path, and positive contradictions for every rival. Candidate paths must preserve source membership and non-timing interpretation, including pitch, accidental, rest, stem, lyric and tuplet-group identity. This does not resolve source roles by meter alone.

The fixed-context XML readback additionally checks the generated score/part/measure envelope, rejecting unmodelled instrument declarations and playback-affecting structural mutations. This is a strict generated subset, not a general MusicXML schema or external import validator.

Original synthetic regression: 132 tests passed across 16 focused modules, including 11 onset tests and 19 native export-guard tests. No private scores were available for raw-byte evaluation in this run. Full current-tree regression and external import/playback were not run. No new held-out coverage or parity claim is made.
