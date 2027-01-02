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
and a unique containing measure. Consecutive repeated hyphen glyphs are
retained as one inter-syllable relation, with each distinct glyph assigned
to its own containing measure. If any glyph in the run has uncertain
placement, the entire separator relation remains unresolved. A hyphen at the edge of a system or next
to unresolved text stays unexplained.

`lyric_scope_claims` provides source glyph claim candidates for exact
regional replay. These are annotation claims only: they cannot establish
a note, pitch, duration, lyric verse, word boundary, melisma, or voice.
The reader additionally proposes a syllabic classification only when both
neighboring group relations are observed: begin, middle, end or single.
At uncertain boundaries it leaves that field absent, including at the
start and end of the observed line. This is a geometric hypothesis, not a
linguistic analysis.

For already screened hybrid measures, `attach_native_lyric_tokens` binds
literal tokens only to an exact set of pitched source head IDs, with a
separate list of unresolved tokens. A chord receives a lyric on its
primary note only; rests, rhythmic slashes and ambiguous attachments
cannot receive lyrics. The measure guard checks exclusive source glyph
ownership and the XML verifier replays literal text, optional syllabic
classification, note association and existing timing independently.
MusicXML and MXL use this same validated payload. No verse, melisma,
inferred text or missing measure is synthesized.

Exact replay and independent musical checks are still required before
accepting a measure; source ink coverage is not a transcription accuracy
metric. Lyrics can be incomplete even in a valid exported measure;
missing lyric annotations are not an assertion that the source has none.

The current implementation handles a single reviewed, below-staff line
with one embedded font and upright native PDF glyphs. It does not support
multiple verses, handwriting, raster text, arbitrary typography, cross-page
syllabic continuation or absent Unicode mappings. Synthetic unit tests
exercise source, page, role, alignment, separator and ownership boundaries.
