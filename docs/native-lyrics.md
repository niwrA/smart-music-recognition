# Native PDF lyric candidates

The experimental `native_lyrics` API learns a document-local lyric lane
from explicitly reviewed letters on an earlier page. The profile records
the exact source digest, font object, training page, source glyph IDs,
part identity, staff index, staff-relative baseline and normalized text
size. It does not learn a text corpus, infer lyrics from a tune, or use
a comparator transcription.

On later pages of that document, the reader searches the expected lane
with bounded scale and position variation, separates literal glyph groups
by outline gaps and visible hyphens, and checks their horizontal alignment
against independently obtained ordinary note-group anchors. It abstains
on ambiguous attachments, competing baselines or font roles, and requires
multiple aligned tokens. Physical measure ownership is retained. A
hyphen is attributed only when it has supported tokens on both sides
and a unique containing measure. A hyphen at the edge of a system or next
to unresolved text stays unexplained.

`lyric_scope_claims` provides source glyph claim candidates for exact
regional replay. These are annotation claims only: they cannot establish
a note, pitch, duration, lyric verse, word boundary, melisma, or voice.
They do not yet create MusicXML lyric elements. Exact replay and independent
musical checks are still required before accepting a measure; source ink
coverage is not a transcription accuracy metric.

The current implementation handles a single reviewed, below-staff line
with one embedded font and upright native PDF glyphs. It does not support
multiple verses, handwriting, raster text, arbitrary typography, cross-page
syllabic continuation or absent Unicode mappings. Synthetic unit tests
exercise source, page, role, alignment, separator and ownership boundaries.
